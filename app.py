"""
PSL Match Predictor - Real Data Flask API
Model trained on 307 real Cricsheet PSL matches (2016-2025)
"""
from flask import Flask, request, jsonify, send_from_directory
import pickle, json, os
import pandas as pd
import numpy as np
from collections import defaultdict

app = Flask(__name__, static_folder='static')

with open('model.pkl', 'rb') as f:
    MODEL = pickle.load(f)
with open('metadata.json') as f:
    META = json.load(f)

# ---- Live rolling stats from all historical matches ----
# Re-parse all matches to get current team stats for PSL 11 prediction

VENUE_FEATURES = {
    'Dubai':      {'bat_friendly': 0.45, 'avg_score': 152, 'spin_assist': 0.75},
    'Lahore':     {'bat_friendly': 0.70, 'avg_score': 167, 'spin_assist': 0.40},
    'Karachi':    {'bat_friendly': 0.62, 'avg_score': 162, 'spin_assist': 0.50},
    'Sharjah':    {'bat_friendly': 0.38, 'avg_score': 145, 'spin_assist': 0.85},
    'Rawalpindi': {'bat_friendly': 0.74, 'avg_score': 172, 'spin_assist': 0.25},
    'Abu Dhabi':  {'bat_friendly': 0.42, 'avg_score': 149, 'spin_assist': 0.80},
    'Multan':     {'bat_friendly': 0.46, 'avg_score': 156, 'spin_assist': 0.68},
    'Peshawar':   {'bat_friendly': 0.55, 'avg_score': 158, 'spin_assist': 0.45},
    'Sialkot':    {'bat_friendly': 0.58, 'avg_score': 160, 'spin_assist': 0.48},
    'Hyderabad':  {'bat_friendly': 0.62, 'avg_score': 163, 'spin_assist': 0.52},
}

# Load pre-computed team stats (last-known state from historical data)
df = pd.read_csv('features.csv')
df = df.sort_values('date').reset_index(drop=True)

# Compute final stats per team from historical record
team_records = defaultdict(lambda: {'results': [], 'scores_bat': [], 'scores_con': []})

import glob
VENUE_MAP = {
    'Dubai International Cricket Stadium': 'Dubai',
    'Gaddafi Stadium, Lahore': 'Lahore', 'Gaddafi Stadium': 'Lahore',
    'National Stadium, Karachi': 'Karachi', 'National Stadium': 'Karachi',
    'Sharjah Cricket Stadium': 'Sharjah', 'Rawalpindi Cricket Stadium': 'Rawalpindi',
    'Sheikh Zayed Stadium, Abu Dhabi': 'Abu Dhabi', 'Sheikh Zayed Stadium': 'Abu Dhabi',
    'Multan Cricket Stadium': 'Multan', 'National Bank Cricket Arena': 'Karachi',
    'Pindi Cricket Stadium': 'Rawalpindi', 'Arbab Niaz Stadium': 'Peshawar',
}

for f in sorted(glob.glob('data/*.json')):
    try:
        with open(f) as fp: d = json.load(fp)
        info = d['info']
        if 'winner' not in info.get('outcome', {}): continue
        teams = info['teams']
        winner = info['outcome']['winner']
        for t in teams:
            team_records[t]['results'].append(int(winner == t))
        for inn in d.get('innings', []):
            runs = sum(b['runs']['total'] for ov in inn.get('overs',[]) for b in ov.get('deliveries',[]))
            t = inn['team']
            opp = [x for x in teams if x != t]
            team_records[t]['scores_bat'].append(runs)
            if opp: team_records[opp[0]]['scores_con'].append(runs)
    except: pass

# Compute team stats for prediction
TEAM_STATS = {}
for team, rec in team_records.items():
    r = rec['results']
    sb = rec['scores_bat']
    sc = rec['scores_con']
    n = len(r)
    TEAM_STATS[team] = {
        'form_last5': round(np.mean(r[-5:]) if r else 0.5, 3),
        'avg_bat_last5': round(np.mean(sb[-5:]) if sb else 150, 1),
        'avg_con_last5': round(np.mean(sc[-5:]) if sc else 150, 1),
        'nrr': round((np.mean(sb[-10:]) - np.mean(sc[-10:])) / 20 if sb and sc else 0, 3),
        'experience': n,
        'total_wins': sum(r),
        'win_rate': round(np.mean(r) if r else 0.5, 3),
    }

# H2H records
H2H = defaultdict(lambda: defaultdict(list))
for _, row in df.iterrows():
    H2H[row['team1']][row['team2']].append(row['team1_wins'])
    H2H[row['team2']][row['team1']].append(1 - row['team1_wins'])

ALL_TEAMS = list(TEAM_STATS.keys())
ALL_VENUES = list(VENUE_FEATURES.keys())
FEATURES = META['features']

def build_features(team1, team2, venue, toss_winner, toss_decision):
    s1 = TEAM_STATS.get(team1, {})
    s2 = TEAM_STATS.get(team2, {})
    vf = VENUE_FEATURES.get(venue, {'bat_friendly':0.55,'avg_score':158,'spin_assist':0.5})
    h2h_hist = H2H[team1][team2]
    h2h_rate = np.mean(h2h_hist) if h2h_hist else 0.5

    form1 = s1.get('form_last5', 0.5)
    form2 = s2.get('form_last5', 0.5)
    bat1  = s1.get('avg_bat_last5', 150)
    bat2  = s2.get('avg_bat_last5', 150)
    con1  = s1.get('avg_con_last5', 150)
    con2  = s2.get('avg_con_last5', 150)
    nrr1  = s1.get('nrr', 0)
    nrr2  = s2.get('nrr', 0)
    exp1  = s1.get('experience', 50)
    exp2  = s2.get('experience', 50)

    return {
        'toss_is_team1': int(toss_winner == team1),
        'toss_field': int(toss_decision == 'field'),
        'form1_5': form1,
        'form2_5': form2,
        'form_diff': round(form1 - form2, 3),
        'avg_bat1': bat1,
        'avg_bat2': bat2,
        'avg_bat_diff': round(bat1 - bat2, 1),
        'avg_con1': con1,
        'avg_con2': con2,
        'batting_edge': round((bat1 - con2) - (bat2 - con1), 2),
        'nrr1': nrr1,
        'nrr2': nrr2,
        'nrr_diff': round(nrr1 - nrr2, 3),
        'h2h_win_rate': round(h2h_rate, 3),
        'bat_friendly': vf['bat_friendly'],
        'avg_venue_score': vf['avg_score'],
        'spin_assist': vf['spin_assist'],
        'exp_diff': exp1 - exp2,
    }

@app.route('/api/predict', methods=['POST'])
def predict():
    data = request.json
    t1 = data.get('team1', '')
    t2 = data.get('team2', '')
    venue = data.get('venue', 'Lahore')
    toss = data.get('toss_winner', '')
    toss_dec = data.get('toss_decision', 'field')

    if not t1 or not t2 or t1 == t2:
        return jsonify({'error': 'Select two different teams'}), 400

    feats = build_features(t1, t2, venue, toss, toss_dec)
    X = pd.DataFrame([feats])[FEATURES].fillna(0.5)
    prob_t1 = float(MODEL.predict_proba(X)[0][1])
    prob_t2 = 1 - prob_t1
    winner = t1 if prob_t1 >= 0.5 else t2
    win_prob = prob_t1 if prob_t1 >= 0.5 else prob_t2

    s1 = TEAM_STATS.get(t1, {}); s2 = TEAM_STATS.get(t2, {})
    vf = VENUE_FEATURES.get(venue, {})
    h2h_hist = H2H[t1][t2]

    factors = []
    nrr_d = feats['nrr_diff']
    if abs(nrr_d) > 0.1:
        better = t1 if nrr_d > 0 else t2
        factors.append(f"Net Run Rate edge: {better} ({'+' if nrr_d > 0 else ''}{nrr_d:.2f} NRR differential)")

    be = feats['batting_edge']
    if abs(be) > 5:
        edge = t1 if be > 0 else t2
        factors.append(f"Batting vs bowling matchup favours {edge} (edge: {abs(be):.1f} runs)")

    fd = feats['form_diff']
    if abs(fd) > 0.2:
        better = t1 if fd > 0 else t2
        pct = int(abs(fd)*100)
        factors.append(f"Recent form: {better} won {pct}% more of last 5 matches")

    if h2h_hist:
        t1_h2h_wins = sum(h2h_hist)
        factors.append(f"Head-to-head: {t1} won {t1_h2h_wins}/{len(h2h_hist)} previous meetings vs {t2}")

    if feats['toss_is_team1'] and feats['toss_field'] and venue in ['Lahore','Karachi','Rawalpindi']:
        factors.append(f"Toss advantage: {t1} elected to field — dew-prone venue benefits chasing team")
    elif feats['toss_field'] == 0 and toss:
        toss_team = t1 if toss == t1 else t2
        factors.append(f"{toss_team} won toss and chose to bat first")

    if vf.get('spin_assist', 0) > 0.65:
        factors.append(f"Spin-friendly pitch at {venue} ({vf['spin_assist']:.0%} spin assist) — squad composition matters")
    elif vf.get('bat_friendly', 0) > 0.65:
        factors.append(f"Flat batting surface at {venue} — high-scoring match expected (~{vf['avg_score']} runs)")

    if not factors:
        factors.append("Very evenly matched — form, pitch, and match-day execution will decide it")

    confidence = 'High' if win_prob > 0.65 else ('Medium' if win_prob > 0.56 else 'Low')

    return jsonify({
        'team1': t1, 'team2': t2, 'winner': winner,
        'prob_team1': round(prob_t1, 4), 'prob_team2': round(prob_t2, 4),
        'winner_prob': round(win_prob, 4), 'confidence': confidence,
        'key_factors': factors,
        'team_stats': {
            t1: {k: round(float(v),3) if isinstance(v,float) else v for k,v in s1.items()},
            t2: {k: round(float(v),3) if isinstance(v,float) else v for k,v in s2.items()},
        },
        'h2h_summary': {'matches': len(h2h_hist), 'team1_wins': sum(h2h_hist)} if h2h_hist else None,
        'model_info': {
            'algorithm': META['algorithm'],
            'test_accuracy': META['test_accuracy'],
            'roc_auc': META['test_roc_auc'],
            'brier_score': META['brier_score'],
            'trained_on': f"{META['total_matches']} real PSL matches",
            'data_source': 'Cricsheet.org ball-by-ball data',
            'split': META['split'],
        }
    })

@app.route('/api/teams', methods=['GET'])
def get_teams():
    return jsonify([{'name': t, **stats} for t, stats in TEAM_STATS.items()])

@app.route('/api/venues', methods=['GET'])
def get_venues():
    return jsonify([{'name': k, **v} for k, v in VENUE_FEATURES.items()])

@app.route('/api/h2h', methods=['GET'])
def get_h2h():
    t1 = request.args.get('team1'); t2 = request.args.get('team2')
    if not t1 or not t2: return jsonify({'error': 'Provide team1 and team2'}), 400
    hist = H2H[t1][t2]
    return jsonify({
        'team1': t1, 'team2': t2,
        'matches': len(hist),
        'team1_wins': sum(hist),
        'team2_wins': len(hist) - sum(hist),
        'team1_win_rate': round(np.mean(hist) if hist else 0.5, 3)
    })

@app.route('/api/model-info', methods=['GET'])
def model_info():
    return jsonify(META)

@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    if path and os.path.exists(os.path.join(app.static_folder or 'static', path)):
        return send_from_directory(app.static_folder or 'static', path)
    return send_from_directory(app.static_folder or 'static', 'index.html')

if __name__ == '__main__':
    print("PSL Real Data Predictor API")
    print(f"   Trained on: {META['total_matches']} real PSL matches")
    print(f"   Accuracy: {META['test_accuracy']:.1%} | AUC: {META['test_roc_auc']:.3f}")
    print(f"   Teams tracked: {len(TEAM_STATS)}")
    app.run(debug=True, port=5000)