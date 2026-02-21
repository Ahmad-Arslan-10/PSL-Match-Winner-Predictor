"""
Real PSL Feature Engineering Pipeline
Parses 307 real PSL matches from Cricsheet ball-by-ball JSON data.
Builds rich features from actual match history.
"""
import json, glob, os
import pandas as pd
import numpy as np
from collections import defaultdict

# ---- Venue normalization ----
VENUE_MAP = {
    'Dubai International Cricket Stadium': 'Dubai',
    'Gaddafi Stadium, Lahore': 'Lahore',
    'Gaddafi Stadium': 'Lahore',
    'National Stadium, Karachi': 'Karachi',
    'National Stadium': 'Karachi',
    'Sharjah Cricket Stadium': 'Sharjah',
    'Rawalpindi Cricket Stadium': 'Rawalpindi',
    'Sheikh Zayed Stadium, Abu Dhabi': 'Abu Dhabi',
    'Sheikh Zayed Stadium': 'Abu Dhabi',
    'Multan Cricket Stadium': 'Multan',
    'Multan Cricket Stadium, Multan': 'Multan',
    'Arbab Niaz Stadium': 'Peshawar',
    'National Bank Cricket Arena': 'Karachi',
    'Pindi Cricket Stadium': 'Rawalpindi',
}

VENUE_FEATURES = {
    'Dubai':      {'bat_friendly': 0.45, 'avg_score': 152, 'spin_assist': 0.75},
    'Lahore':     {'bat_friendly': 0.70, 'avg_score': 167, 'spin_assist': 0.40},
    'Karachi':    {'bat_friendly': 0.62, 'avg_score': 162, 'spin_assist': 0.50},
    'Sharjah':    {'bat_friendly': 0.38, 'avg_score': 145, 'spin_assist': 0.85},
    'Rawalpindi': {'bat_friendly': 0.74, 'avg_score': 172, 'spin_assist': 0.25},
    'Abu Dhabi':  {'bat_friendly': 0.42, 'avg_score': 149, 'spin_assist': 0.80},
    'Multan':     {'bat_friendly': 0.46, 'avg_score': 156, 'spin_assist': 0.68},
    'Peshawar':   {'bat_friendly': 0.55, 'avg_score': 158, 'spin_assist': 0.45},
}

def parse_match(filepath):
    with open(filepath) as f:
        d = json.load(f)
    info = d['info']
    outcome = info.get('outcome', {})
    if 'winner' not in outcome:
        return None  # No result

    teams = info['teams']
    team1, team2 = teams[0], teams[1]
    winner = outcome['winner']
    season = info.get('season', '?')
    raw_venue = info.get('venue', '')
    venue = VENUE_MAP.get(raw_venue, raw_venue.split(',')[0].strip())
    date = info['dates'][0]
    toss = info.get('toss', {})
    toss_winner = toss.get('winner', '')
    toss_decision = toss.get('decision', '')

    # Parse innings scores & wickets
    innings_data = []
    for inn in d.get('innings', []):
        inn_team = inn.get('team', '')
        runs = 0
        wickets = 0
        boundaries = 0
        dot_balls = 0
        sixes = 0
        extras = 0
        pp_runs = 0  # powerplay 0-5
        death_runs = 0  # overs 16-19
        all_deliveries = []

        for over_obj in inn.get('overs', []):
            over_num = over_obj['over']
            for ball in over_obj.get('deliveries', []):
                r = ball['runs']['total']
                br = ball['runs']['batter']
                ex = ball['runs'].get('extras', 0)
                runs += r
                extras += ex
                if 'wickets' in ball:
                    wickets += len(ball['wickets'])
                if br == 4: boundaries += 1
                if br == 6: sixes += 1; boundaries += 1
                if r == 0: dot_balls += 1
                if over_num < 6: pp_runs += r
                if over_num >= 16: death_runs += r
                all_deliveries.append(r)

        total_balls = len(all_deliveries)
        run_rate = runs / (total_balls / 6) if total_balls > 0 else 0

        innings_data.append({
            'team': inn_team,
            'runs': runs,
            'wickets': wickets,
            'boundaries': boundaries,
            'sixes': sixes,
            'dot_balls': dot_balls,
            'extras': extras,
            'pp_runs': pp_runs,
            'death_runs': death_runs,
            'total_balls': total_balls,
            'run_rate': round(run_rate, 2),
        })

    return {
        'file': os.path.basename(filepath),
        'date': date,
        'season': season,
        'team1': team1,
        'team2': team2,
        'winner': winner,
        'venue': venue,
        'toss_winner': toss_winner,
        'toss_decision': toss_decision,
        'team1_wins': int(winner == team1),
        'innings': innings_data,
    }

# Parse all files
files = sorted(glob.glob('data/*.json'))
matches = []
skipped = 0
for f in files:
    m = parse_match(f)
    if m: matches.append(m)
    else: skipped += 1

print(f"Parsed: {len(matches)} matches, skipped {skipped}")

# ---- Build rolling team statistics ----
# Process in date order to avoid data leakage
matches.sort(key=lambda x: x['date'])

# Rolling stats tracker per team
class TeamStats:
    def __init__(self):
        self.results = []       # 1=win, 0=loss
        self.scores = []        # runs scored
        self.conceded = []      # runs conceded
        self.pp_scored = []
        self.death_scored = []

    def win_rate(self, n=5):
        r = self.results[-n:] if len(self.results) >= n else self.results
        return np.mean(r) if r else 0.5

    def avg_score(self, n=5):
        s = self.scores[-n:] if len(self.scores) >= n else self.scores
        return np.mean(s) if s else 150

    def avg_conceded(self, n=5):
        s = self.conceded[-n:] if len(self.conceded) >= n else self.conceded
        return np.mean(s) if s else 150

    def nrr(self, n=10):
        sc = self.scores[-n:] if len(self.scores) >= n else self.scores
        co = self.conceded[-n:] if len(self.conceded) >= n else self.conceded
        if not sc or not co: return 0.0
        return (np.mean(sc) - np.mean(co)) / 20

team_stats = defaultdict(TeamStats)
h2h = defaultdict(lambda: defaultdict(list))  # h2h[t1][t2] = list of outcomes

rows = []

for m in matches:
    t1, t2 = m['team1'], m['team2']
    s1 = team_stats[t1]
    s2 = team_stats[t2]

    # --- EXTRACT FEATURES (from BEFORE this match) ---
    vf = VENUE_FEATURES.get(m['venue'], {'bat_friendly':0.55,'avg_score':158,'spin_assist':0.5})

    # Recent form
    form1 = s1.win_rate(5)
    form2 = s2.win_rate(5)

    # NRR proxy
    nrr1 = s1.nrr(10)
    nrr2 = s2.nrr(10)

    # Avg scores
    avg_bat1 = s1.avg_score(5)
    avg_bat2 = s2.avg_score(5)
    avg_con1 = s1.avg_conceded(5)
    avg_con2 = s2.avg_conceded(5)

    # H2H
    h2h_hist = h2h[t1][t2]
    h2h_rate = np.mean(h2h_hist) if h2h_hist else 0.5

    # Toss
    toss_is_team1 = int(m['toss_winner'] == t1)
    toss_field = int(m['toss_decision'] == 'field')

    # Season order proxy
    season_str = m['season']
    season_num = int(str(season_str)[:4]) - 2016

    # Total games played (experience)
    exp1 = len(s1.results)
    exp2 = len(s2.results)

    rows.append({
        'date': m['date'],
        'season': m['season'],
        'team1': t1,
        'team2': t2,
        'venue': m['venue'],
        'toss_is_team1': toss_is_team1,
        'toss_field': toss_field,

        # Form features
        'form1_5': round(form1, 3),
        'form2_5': round(form2, 3),
        'form_diff': round(form1 - form2, 3),

        # Scoring features
        'avg_bat1': round(avg_bat1, 1),
        'avg_bat2': round(avg_bat2, 1),
        'avg_bat_diff': round(avg_bat1 - avg_bat2, 1),
        'avg_con1': round(avg_con1, 1),
        'avg_con2': round(avg_con2, 1),
        'batting_edge': round((avg_bat1 - avg_con2) - (avg_bat2 - avg_con1), 2),

        # NRR
        'nrr1': round(nrr1, 3),
        'nrr2': round(nrr2, 3),
        'nrr_diff': round(nrr1 - nrr2, 3),

        # H2H
        'h2h_win_rate': round(h2h_rate, 3),

        # Venue
        'bat_friendly': vf['bat_friendly'],
        'avg_venue_score': vf['avg_score'],
        'spin_assist': vf['spin_assist'],

        # Experience
        'exp_diff': exp1 - exp2,

        # Target
        'team1_wins': m['team1_wins'],
    })

    # Update rolling stats AFTER logging features
    inn1 = next((i for i in m['innings'] if i['team'] == t1), None)
    inn2 = next((i for i in m['innings'] if i['team'] == t2), None)

    s1.results.append(m['team1_wins'])
    s2.results.append(1 - m['team1_wins'])
    if inn1: s1.scores.append(inn1['runs']); s1.conceded.append(inn2['runs'] if inn2 else 150)
    if inn2: s2.scores.append(inn2['runs']); s2.conceded.append(inn1['runs'] if inn1 else 150)

    h2h[t1][t2].append(m['team1_wins'])
    h2h[t2][t1].append(1 - m['team1_wins'])

df = pd.DataFrame(rows)
df.to_csv('features.csv', index=False)
print(f"\nFeature matrix: {df.shape}")
print(f"Team1 win rate: {df['team1_wins'].mean():.1%}")
print(f"\nFeature columns ({len([c for c in df.columns if c not in ['date','season','team1','team2','venue','team1_wins']])}):")
print([c for c in df.columns if c not in ['date','season','team1','team2','venue','team1_wins']])
print("\nSample row:")
print(df.iloc[50][['team1','team2','venue','form_diff','nrr_diff','h2h_win_rate','batting_edge','team1_wins']].to_string())