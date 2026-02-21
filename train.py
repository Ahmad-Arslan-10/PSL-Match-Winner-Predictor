"""
Train PSL predictor on real Cricsheet data.
Uses time-based train/test split to prevent data leakage.
"""
import pandas as pd
import numpy as np
import json, pickle, warnings
warnings.filterwarnings('ignore')

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, VotingClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import accuracy_score, roc_auc_score, classification_report, brier_score_loss
from sklearn.model_selection import cross_val_score, StratifiedKFold

df = pd.read_csv('features.csv')
df = df.sort_values('date').reset_index(drop=True)

FEATURES = [
    'toss_is_team1', 'toss_field',
    'form1_5', 'form2_5', 'form_diff',
    'avg_bat1', 'avg_bat2', 'avg_bat_diff',
    'avg_con1', 'avg_con2', 'batting_edge',
    'nrr1', 'nrr2', 'nrr_diff',
    'h2h_win_rate',
    'bat_friendly', 'avg_venue_score', 'spin_assist',
    'exp_diff',
]

# TIME-BASED SPLIT: train on first 80% of matches, test on last 20%
# This is the RIGHT way — no future leakage
split_idx = int(len(df) * 0.80)
train_df = df.iloc[:split_idx]
test_df  = df.iloc[split_idx:]

X_train = train_df[FEATURES].fillna(0.5)
y_train = train_df['team1_wins']
X_test  = test_df[FEATURES].fillna(0.5)
y_test  = test_df['team1_wins']

print(f"Train: {len(X_train)} matches ({train_df['date'].min()} – {train_df['date'].max()})")
print(f"Test:  {len(X_test)} matches ({test_df['date'].min()} – {test_df['date'].max()})")
print(f"Train win rate: {y_train.mean():.1%} | Test win rate: {y_test.mean():.1%}")

# ---- MODELS ----
models = {
    'Logistic Regression': Pipeline([
        ('scaler', StandardScaler()),
        ('clf', LogisticRegression(C=0.3, max_iter=1000, random_state=42))
    ]),
    'Random Forest': Pipeline([
        ('scaler', StandardScaler()),
        ('clf', RandomForestClassifier(n_estimators=300, max_depth=5, min_samples_leaf=8,
                                        max_features='sqrt', random_state=42))
    ]),
    'Gradient Boosting': Pipeline([
        ('scaler', StandardScaler()),
        ('clf', GradientBoostingClassifier(n_estimators=200, max_depth=3, learning_rate=0.04,
                                            subsample=0.8, min_samples_leaf=8, random_state=42))
    ]),
}

print("\n--- Model Comparison (5-fold CV on training data) ---")
best_name, best_auc, best_pipe = None, 0, None
results = {}

for name, pipe in models.items():
    cv = StratifiedKFold(n_splits=5, shuffle=False)  # No shuffle = respects time order
    cv_acc = cross_val_score(pipe, X_train, y_train, cv=cv, scoring='accuracy')
    cv_auc = cross_val_score(pipe, X_train, y_train, cv=cv, scoring='roc_auc')
    results[name] = {'cv_acc': cv_acc.mean(), 'cv_auc': cv_auc.mean(), 'pipe': pipe}
    print(f"  {name:25s} | Acc: {cv_acc.mean():.3f} ± {cv_acc.std():.3f} | AUC: {cv_auc.mean():.3f}")
    if cv_auc.mean() > best_auc:
        best_auc, best_name, best_pipe = cv_auc.mean(), name, pipe

# Ensemble: combine all three
ensemble = VotingClassifier(
    estimators=[(n, p) for n, p in models.items()],
    voting='soft'
)
cv_ens_acc = cross_val_score(ensemble, X_train, y_train, cv=StratifiedKFold(5, shuffle=False), scoring='accuracy')
cv_ens_auc = cross_val_score(ensemble, X_train, y_train, cv=StratifiedKFold(5, shuffle=False), scoring='roc_auc')
print(f"  {'Ensemble (soft vote)':25s} | Acc: {cv_ens_acc.mean():.3f} ± {cv_ens_acc.std():.3f} | AUC: {cv_ens_auc.mean():.3f}")

# Use ensemble as final model
print(f"\nFinal model: Ensemble (Logistic + RF + GBM)")
final_model = CalibratedClassifierCV(ensemble, cv=3, method='isotonic')
final_model.fit(X_train, y_train)

y_pred = final_model.predict(X_test)
y_prob = final_model.predict_proba(X_test)[:, 1]

test_acc  = accuracy_score(y_test, y_pred)
test_auc  = roc_auc_score(y_test, y_prob)
brier     = brier_score_loss(y_test, y_prob)

print(f"\n--- Test Set Results (last 20% of matches, time-based) ---")
print(f"  Accuracy  : {test_acc:.3f}  ({test_acc:.1%})")
print(f"  ROC-AUC   : {test_auc:.3f}")
print(f"  Brier Score: {brier:.3f}  (lower = better calibration, 0.25 = baseline)")
print()
print(classification_report(y_test, y_pred, target_names=['Team2 Wins','Team1 Wins']))

# Feature importances from Random Forest leg
rf_pipe = models['Random Forest']
rf_pipe.fit(X_train, y_train)
importances = rf_pipe.named_steps['clf'].feature_importances_
fi = sorted(zip(FEATURES, importances), key=lambda x: -x[1])
print("\nFeature Importances (Random Forest):")
for fname, imp in fi:
    bar = '█' * int(imp * 150)
    print(f"  {fname:22s} {imp:.3f}  {bar}")

# Save
with open('model.pkl', 'wb') as f:
    pickle.dump(final_model, f)

meta = {
    'algorithm': 'Ensemble (Logistic + RF + GBM), Isotonic Calibration',
    'features': FEATURES,
    'test_accuracy': round(test_acc, 4),
    'test_roc_auc': round(test_auc, 4),
    'brier_score': round(brier, 4),
    'train_matches': len(X_train),
    'test_matches': len(X_test),
    'total_matches': len(df),
    'seasons': '2016-2025 (real Cricsheet data)',
    'split': 'time-based (no data leakage)',
    'feature_importances': {f: round(float(i), 4) for f, i in fi},
}
with open('metadata.json', 'w') as f:
    json.dump(meta, f, indent=2)

print(f"\n✅ Model saved | Accuracy: {test_acc:.1%} | AUC: {test_auc:.3f} | Brier: {brier:.3f}")
