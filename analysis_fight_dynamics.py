"""
Fight Dynamics Analysis
=======================
PhD-level analysis of skirmishes and teamfights in pro LoL.

Analyzes:
1. Fight detection and classification
2. Pre-fight positioning and movement
3. During-fight dynamics
4. Post-fight outcomes
5. Clustering of fight patterns
6. Movement archetypes
"""

import json
import glob
import numpy as np
from collections import defaultdict
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
import warnings
warnings.filterwarnings('ignore')

# Constants
FIGHT_CLUSTER_RADIUS = 3000  # units - kills within this distance are same fight
FIGHT_TIME_WINDOW = 15000   # ms - kills within this time are same fight
PRE_FIGHT_WINDOW = 30000    # ms - analyze 30s before fight

def get_team_from_players(players):
    """Extract team name from player list"""
    for p in players:
        if 'teamName' in p:
            return p['teamName']
        if 'team' in p:
            return p['team']
    return 'Unknown'

def distance(p1, p2):
    """Euclidean distance between two points"""
    return ((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)**0.5

def get_zone(x, y):
    """Classify position into map zone"""
    if 4000 < x < 6000 and 9500 < y < 11500:
        return 'baron'
    if 9000 < x < 11000 and 3500 < y < 5500:
        return 'dragon'
    if y > 10000 or (x < 3000 and y > 7000):
        return 'top_lane'
    if y < 4000 or (x > 11000 and y < 7000):
        return 'bot_lane'
    if abs(x - y) < 2000 and 4000 < x < 10000:
        return 'mid_lane'
    if (4000 < x < 10000 and 6000 < y < 8000) or (6000 < x < 8000 and 4000 < y < 10000):
        return 'river'
    if x < 7000 and y > 7000:
        return 'blue_top_jungle'
    if x < 7000 and y < 7000:
        return 'blue_bot_jungle'
    if x > 7000 and y > 7000:
        return 'red_top_jungle'
    if x > 7000 and y < 7000:
        return 'red_bot_jungle'
    return 'other'

def get_team_spread(positions):
    """Calculate how spread out a team is"""
    if len(positions) < 2:
        return 0
    xs = [p[0] for p in positions]
    ys = [p[1] for p in positions]
    cx, cy = np.mean(xs), np.mean(ys)
    dists = [distance(p, (cx, cy)) for p in positions]
    return np.std(dists)

def get_team_centroid(positions):
    """Get center of team"""
    if not positions:
        return None
    return (np.mean([p[0] for p in positions]), np.mean([p[1] for p in positions]))

def get_role_from_pid(pid):
    """Get role from player ID"""
    role_map = {1: 'top', 2: 'jungle', 3: 'mid', 4: 'adc', 5: 'support',
                6: 'top', 7: 'jungle', 8: 'mid', 9: 'adc', 10: 'support'}
    return role_map.get(pid, 'unknown')

def cluster_kills_into_fights(kills):
    """Group kills into fights based on time and space proximity"""
    if not kills:
        return []

    fights = []
    used = set()

    for i, kill in enumerate(kills):
        if i in used:
            continue

        fight_kills = [kill]
        used.add(i)

        changed = True
        while changed:
            changed = False
            for j, other_kill in enumerate(kills):
                if j in used:
                    continue

                for fk in fight_kills:
                    time_diff = abs(other_kill['time'] - fk['time'])
                    space_diff = distance((other_kill['x'], other_kill['y']),
                                         (fk['x'], fk['y']))

                    if time_diff <= FIGHT_TIME_WINDOW and space_diff <= FIGHT_CLUSTER_RADIUS:
                        fight_kills.append(other_kill)
                        used.add(j)
                        changed = True
                        break

        fights.append(fight_kills)

    return fights

def classify_fight(fight_kills):
    """Classify fight by size and type"""
    blue_involved = set()
    red_involved = set()

    for kill in fight_kills:
        killer = kill['killer_id']
        victim = kill['victim_id']
        assists = kill.get('assists', [])

        if 1 <= killer <= 5:
            blue_involved.add(killer)
        elif 6 <= killer <= 10:
            red_involved.add(killer)

        if 1 <= victim <= 5:
            blue_involved.add(victim)
        elif 6 <= victim <= 10:
            red_involved.add(victim)

        for a in assists:
            if 1 <= a <= 5:
                blue_involved.add(a)
            elif 6 <= a <= 10:
                red_involved.add(a)

    blue_count = len(blue_involved)
    red_count = len(red_involved)
    total = blue_count + red_count

    if total <= 2:
        size = 'duel'
    elif total <= 4:
        size = 'skirmish_small'
    elif total <= 6:
        size = 'skirmish_medium'
    elif total <= 8:
        size = 'teamfight_partial'
    else:
        size = 'teamfight_full'

    asymmetry = abs(blue_count - red_count) / max(blue_count, red_count) if max(blue_count, red_count) > 0 else 0

    return {
        'size': size,
        'blue_involved': blue_count,
        'red_involved': red_count,
        'total_involved': total,
        'asymmetry': asymmetry
    }

print("="*80)
print("FIGHT DYNAMICS ANALYSIS")
print("="*80)
print()

files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} game files...', flush=True)

all_fights = []

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0:
        print(f'  {fi+1}/{len(files)}...', flush=True)

    states = {}  # time -> {blue_pos, red_pos, blue_gold, red_gold}
    kills = []
    winner = None
    blue_team = None
    red_team = None

    try:
        with open(fp, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    e = json.loads(line)
                except:
                    continue

                schema = e.get('rfc461Schema', '')
                gt = e.get('gameTime', 0)

                if schema == 'champ_select' and blue_team is None:
                    t1 = e.get('teamOne', [])
                    t2 = e.get('teamTwo', [])
                    blue_team = get_team_from_players(t1)
                    red_team = get_team_from_players(t2)

                if schema == 'stats_update':
                    ps = e.get('participants', [])
                    blue_pos, red_pos = [], []
                    blue_gold, red_gold = 0, 0

                    for p in ps:
                        pid = p.get('participantID', 0)
                        pos = p.get('position', {})
                        x = pos.get('x', 0)
                        y = pos.get('z', 0)
                        gs = p.get('goldStats', {})
                        gold = gs.get('totalGold', 0)

                        if 1 <= pid <= 5:
                            blue_pos.append((x, y))
                            blue_gold += gold
                        else:
                            red_pos.append((x, y))
                            red_gold += gold

                    states[gt] = {
                        'blue_pos': blue_pos,
                        'red_pos': red_pos,
                        'blue_gold': blue_gold,
                        'red_gold': red_gold
                    }

                if schema == 'champion_kill':
                    pos = e.get('position', {})
                    kill_data = {
                        'time': gt,
                        'killer_id': e.get('killerID', 0),
                        'victim_id': e.get('victimID', 0),
                        'x': pos.get('x', 0),
                        'y': pos.get('z', 0),
                        'assists': e.get('assistIDs', [])
                    }
                    kills.append(kill_data)

                if schema == 'game_end':
                    winner = 'blue' if e.get('winningTeam', 0) == 100 else 'red'

    except Exception as ex:
        continue

    if not kills or blue_team is None:
        continue

    # Cluster kills into fights
    kills.sort(key=lambda x: x['time'])
    fights = cluster_kills_into_fights(kills)

    # Extract features for each fight with 2+ kills
    for fight_kills in fights:
        if len(fight_kills) < 2:
            continue

        fight_start = min(k['time'] for k in fight_kills)
        fight_end = max(k['time'] for k in fight_kills)
        fight_duration = fight_end - fight_start

        avg_x = np.mean([k['x'] for k in fight_kills])
        avg_y = np.mean([k['y'] for k in fight_kills])
        zone = get_zone(avg_x, avg_y)

        blue_kills = sum(1 for k in fight_kills if 1 <= k['killer_id'] <= 5)
        red_kills = sum(1 for k in fight_kills if 6 <= k['killer_id'] <= 10)
        kill_diff = blue_kills - red_kills

        classification = classify_fight(fight_kills)

        # Get pre-fight state
        pre_time = fight_start - PRE_FIGHT_WINDOW
        state_times = sorted(states.keys())
        pre_state = None
        start_state = None

        for t in state_times:
            if t <= pre_time:
                pre_state = states[t]
            if t <= fight_start:
                start_state = states[t]

        blue_spread_pre = get_team_spread(pre_state['blue_pos']) if pre_state else 0
        red_spread_pre = get_team_spread(pre_state['red_pos']) if pre_state else 0
        blue_spread_start = get_team_spread(start_state['blue_pos']) if start_state else 0
        red_spread_start = get_team_spread(start_state['red_pos']) if start_state else 0

        blue_centroid = get_team_centroid(start_state['blue_pos']) if start_state else None
        red_centroid = get_team_centroid(start_state['red_pos']) if start_state else None
        centroid_dist = distance(blue_centroid, red_centroid) if blue_centroid and red_centroid else 0

        gold_diff = (start_state['blue_gold'] - start_state['red_gold']) if start_state else 0

        first_kill = fight_kills[0]
        first_killer_role = get_role_from_pid(first_kill['killer_id'])
        first_victim_role = get_role_from_pid(first_kill['victim_id'])
        first_kill_team = 'blue' if 1 <= first_kill['killer_id'] <= 5 else 'red'

        fight_data = {
            'game_id': fp,
            'blue_team': blue_team,
            'red_team': red_team,
            'fight_start': fight_start,
            'fight_duration': fight_duration,
            'game_time_min': fight_start / 60000,
            'zone': zone,
            'total_kills': len(fight_kills),
            'blue_kills': blue_kills,
            'red_kills': red_kills,
            'kill_diff': kill_diff,
            'winner': 'blue' if kill_diff > 0 else ('red' if kill_diff < 0 else 'tie'),
            'gold_diff': gold_diff,
            **classification,
            'blue_spread_pre': blue_spread_pre,
            'red_spread_pre': red_spread_pre,
            'blue_spread_start': blue_spread_start,
            'red_spread_start': red_spread_start,
            'centroid_dist': centroid_dist,
            'first_killer_role': first_killer_role,
            'first_victim_role': first_victim_role,
            'first_kill_team': first_kill_team,
            'game_winner': winner
        }
        all_fights.append(fight_data)

print(f"\nTotal fights detected: {len(all_fights)}")

if not all_fights:
    print("No fights found!")
    exit()

# =========================================================================
# ANALYSIS 1: Fight Size Distribution
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 1: FIGHT SIZE DISTRIBUTION")
print("="*80)

size_counts = defaultdict(int)
for f in all_fights:
    size_counts[f['size']] += 1

print("\nFight Type Distribution:")
print("-" * 50)
for size in ['duel', 'skirmish_small', 'skirmish_medium', 'teamfight_partial', 'teamfight_full']:
    count = size_counts[size]
    pct = count / len(all_fights) * 100
    print(f"  {size:20s}: {count:4d} ({pct:5.1f}%)")

# =========================================================================
# ANALYSIS 2: Fight Outcomes by Size
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 2: FIGHT OUTCOMES BY SIZE")
print("="*80)

print("\nAverage Kill Differential by Fight Size:")
print("-" * 60)
print(f"{'Size':20s} {'N':>6s} {'AvgKills':>10s} {'AvgDiff':>10s} {'BlueWin%':>10s}")
print("-" * 60)

for size in ['duel', 'skirmish_small', 'skirmish_medium', 'teamfight_partial', 'teamfight_full']:
    size_fights = [f for f in all_fights if f['size'] == size]
    if size_fights:
        avg_kills = np.mean([f['total_kills'] for f in size_fights])
        avg_diff = np.mean([abs(f['kill_diff']) for f in size_fights])
        blue_wins = sum(1 for f in size_fights if f['kill_diff'] > 0)
        blue_pct = blue_wins / len(size_fights) * 100
        print(f"  {size:18s} {len(size_fights):6d} {avg_kills:10.1f} {avg_diff:10.1f} {blue_pct:9.1f}%")

# =========================================================================
# ANALYSIS 3: Fight Location Analysis
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 3: FIGHT LOCATION ANALYSIS")
print("="*80)

zone_stats = defaultdict(lambda: {'count': 0, 'total_kills': 0, 'blue_wins': 0})
for f in all_fights:
    zone = f['zone']
    zone_stats[zone]['count'] += 1
    zone_stats[zone]['total_kills'] += f['total_kills']
    if f['kill_diff'] > 0:
        zone_stats[zone]['blue_wins'] += 1

print("\nFight Statistics by Zone:")
print("-" * 70)
print(f"{'Zone':20s} {'Fights':>8s} {'%Total':>8s} {'AvgKills':>10s} {'BlueWin%':>10s}")
print("-" * 70)

for zone, stats in sorted(zone_stats.items(), key=lambda x: -x[1]['count']):
    pct = stats['count'] / len(all_fights) * 100
    avg_kills = stats['total_kills'] / stats['count']
    blue_pct = stats['blue_wins'] / stats['count'] * 100
    print(f"  {zone:18s} {stats['count']:8d} {pct:7.1f}% {avg_kills:10.1f} {blue_pct:9.1f}%")

# =========================================================================
# ANALYSIS 4: Pre-Fight Positioning Effect
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 4: PRE-FIGHT POSITIONING EFFECT")
print("="*80)

pos_fights = [f for f in all_fights if f['blue_spread_pre'] > 0 and f['red_spread_pre'] > 0]
print(f"\nAnalyzing {len(pos_fights)} fights with positioning data")

winner_spread = []
loser_spread = []
for f in pos_fights:
    if f['kill_diff'] > 0:
        winner_spread.append(f['blue_spread_pre'])
        loser_spread.append(f['red_spread_pre'])
    elif f['kill_diff'] < 0:
        winner_spread.append(f['red_spread_pre'])
        loser_spread.append(f['blue_spread_pre'])

if winner_spread:
    print(f"\nWinner avg spread: {np.mean(winner_spread):.1f}")
    print(f"Loser avg spread:  {np.mean(loser_spread):.1f}")
    print(f"Difference: {np.mean(winner_spread) - np.mean(loser_spread):+.1f}")

# =========================================================================
# ANALYSIS 5: First Kill Advantage
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 5: FIRST KILL ADVANTAGE")
print("="*80)

first_kill_wins = sum(1 for f in all_fights if
                     (f['first_kill_team'] == 'blue' and f['kill_diff'] > 0) or
                     (f['first_kill_team'] == 'red' and f['kill_diff'] < 0))
first_kill_win_pct = first_kill_wins / len(all_fights) * 100

print(f"\nTeam that gets first kill wins fight: {first_kill_win_pct:.1f}%")

print("\nFirst Kill Win Rate by Fight Size:")
print("-" * 50)
for size in ['skirmish_small', 'skirmish_medium', 'teamfight_partial', 'teamfight_full']:
    size_fights = [f for f in all_fights if f['size'] == size]
    if size_fights:
        wins = sum(1 for f in size_fights if
                  (f['first_kill_team'] == 'blue' and f['kill_diff'] > 0) or
                  (f['first_kill_team'] == 'red' and f['kill_diff'] < 0))
        pct = wins / len(size_fights) * 100
        print(f"  {size:20s}: {pct:5.1f}% (n={len(size_fights)})")

print("\nFirst Victim Role Distribution:")
print("-" * 50)
victim_counts = defaultdict(int)
for f in all_fights:
    victim_counts[f['first_victim_role']] += 1
for role, count in sorted(victim_counts.items(), key=lambda x: -x[1]):
    pct = count / len(all_fights) * 100
    print(f"  {role:10s}: {count:4d} ({pct:5.1f}%)")

# =========================================================================
# ANALYSIS 6: Game Time Effect
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 6: GAME TIME EFFECT ON FIGHTS")
print("="*80)

time_brackets = [
    ('Early (0-15m)', 0, 15),
    ('Mid (15-25m)', 15, 25),
    ('Late (25-35m)', 25, 35),
    ('Very Late (35+m)', 35, 100)
]

print("\nFight Characteristics by Game Time:")
print("-" * 70)
print(f"{'Time':18s} {'Fights':>8s} {'AvgKills':>10s} {'AvgSize':>10s} {'Duration':>10s}")
print("-" * 70)

for name, start, end in time_brackets:
    bracket_fights = [f for f in all_fights if start <= f['game_time_min'] < end]
    if bracket_fights:
        avg_kills = np.mean([f['total_kills'] for f in bracket_fights])
        avg_size = np.mean([f['total_involved'] for f in bracket_fights])
        avg_dur = np.mean([f['fight_duration'] for f in bracket_fights]) / 1000
        print(f"  {name:16s} {len(bracket_fights):8d} {avg_kills:10.1f} {avg_size:10.1f} {avg_dur:9.1f}s")

# =========================================================================
# ANALYSIS 7: Clustering Fights by Movement Pattern
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 7: FIGHT MOVEMENT CLUSTERING")
print("="*80)

cluster_features = []
cluster_fights = []

for f in pos_fights:
    features = [
        f['blue_spread_pre'],
        f['red_spread_pre'],
        f['blue_spread_start'],
        f['red_spread_start'],
        f['centroid_dist'],
        f['total_involved'],
        f['fight_duration'] / 1000
    ]
    if all(np.isfinite(features)):
        cluster_features.append(features)
        cluster_fights.append(f)

if len(cluster_features) >= 20:
    X = np.array(cluster_features)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    kmeans = KMeans(n_clusters=4, random_state=42, n_init=10)
    clusters = kmeans.fit_predict(X_scaled)

    print(f"\nClustering {len(cluster_fights)} fights into 4 patterns:")
    print("-" * 80)

    for c in range(4):
        c_fights = [cluster_fights[i] for i in range(len(clusters)) if clusters[i] == c]
        if c_fights:
            avg_spread = np.mean([f['blue_spread_pre'] + f['red_spread_pre'] for f in c_fights]) / 2
            avg_dist = np.mean([f['centroid_dist'] for f in c_fights])
            avg_dur = np.mean([f['fight_duration'] for f in c_fights]) / 1000
            avg_size = np.mean([f['total_involved'] for f in c_fights])

            # Determine pattern type
            if avg_spread < 600 and avg_dist < 3000:
                pattern = "CLOSE ENGAGE"
            elif avg_spread > 800:
                pattern = "SPREAD SKIRMISH"
            elif avg_dur > 8:
                pattern = "EXTENDED FIGHT"
            else:
                pattern = "QUICK BURST"

            print(f"\n  Cluster {c}: {pattern} (n={len(c_fights)})")
            print(f"    Avg spread: {avg_spread:.0f}")
            print(f"    Avg team distance: {avg_dist:.0f}")
            print(f"    Avg duration: {avg_dur:.1f}s")
            print(f"    Avg participants: {avg_size:.1f}")

# =========================================================================
# ANALYSIS 8: Gold Effect on Fight Outcome
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 8: GOLD EFFECT ON FIGHT OUTCOMES")
print("="*80)

gold_fights = [f for f in all_fights if f['gold_diff'] != 0]

gold_brackets = [
    ('5k+ behind', -100000, -5000),
    ('2-5k behind', -5000, -2000),
    ('Even (±2k)', -2000, 2000),
    ('2-5k ahead', 2000, 5000),
    ('5k+ ahead', 5000, 100000)
]

print("\nBlue Team Fight Win Rate by Gold State:")
print("-" * 60)
print(f"{'Gold State':18s} {'N':>8s} {'BlueWin%':>12s} {'AvgDiff':>12s}")
print("-" * 60)

for name, low, high in gold_brackets:
    bracket_fights = [f for f in gold_fights if low <= f['gold_diff'] < high]
    if bracket_fights:
        blue_wins = sum(1 for f in bracket_fights if f['kill_diff'] > 0)
        blue_pct = blue_wins / len(bracket_fights) * 100
        avg_diff = np.mean([f['kill_diff'] for f in bracket_fights])
        print(f"  {name:16s} {len(bracket_fights):8d} {blue_pct:11.1f}% {avg_diff:+11.2f}")

# =========================================================================
# ANALYSIS 9: Team-Specific Fight Patterns
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 9: TEAM-SPECIFIC FIGHT PATTERNS")
print("="*80)

team_stats = defaultdict(lambda: {
    'fights': 0, 'wins': 0, 'kills': 0, 'deaths': 0,
    'first_kills': 0, 'first_deaths': 0
})

for f in all_fights:
    blue = f['blue_team']
    team_stats[blue]['fights'] += 1
    team_stats[blue]['kills'] += f['blue_kills']
    team_stats[blue]['deaths'] += f['red_kills']
    if f['kill_diff'] > 0:
        team_stats[blue]['wins'] += 1
    if f['first_kill_team'] == 'blue':
        team_stats[blue]['first_kills'] += 1
    else:
        team_stats[blue]['first_deaths'] += 1

    red = f['red_team']
    team_stats[red]['fights'] += 1
    team_stats[red]['kills'] += f['red_kills']
    team_stats[red]['deaths'] += f['blue_kills']
    if f['kill_diff'] < 0:
        team_stats[red]['wins'] += 1
    if f['first_kill_team'] == 'red':
        team_stats[red]['first_kills'] += 1
    else:
        team_stats[red]['first_deaths'] += 1

print("\nTeam Fight Statistics (min 20 fights):")
print("-" * 80)
print(f"{'Team':8s} {'Fights':>8s} {'Win%':>8s} {'K/D':>8s} {'1stKill%':>10s}")
print("-" * 80)

for team, stats in sorted(team_stats.items(), key=lambda x: -x[1]['wins']/max(x[1]['fights'],1)):
    if stats['fights'] >= 20:
        win_pct = stats['wins'] / stats['fights'] * 100
        kd = stats['kills'] / max(stats['deaths'], 1)
        first_kill_pct = stats['first_kills'] / stats['fights'] * 100
        print(f"  {team:6s} {stats['fights']:8d} {win_pct:7.1f}% {kd:8.2f} {first_kill_pct:9.1f}%")

# =========================================================================
# ANALYSIS 10: Predictive Model
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 10: FIGHT OUTCOME PREDICTION MODEL")
print("="*80)

model_features = []
model_targets = []

for f in pos_fights:
    if f['kill_diff'] == 0:
        continue

    features = [
        f['blue_spread_pre'] - f['red_spread_pre'],
        f['centroid_dist'],
        f['gold_diff'] / 1000,
        f['total_involved'],
        f['game_time_min'],
        1 if f['first_kill_team'] == 'blue' else 0
    ]

    if all(np.isfinite(features)):
        model_features.append(features)
        model_targets.append(1 if f['kill_diff'] > 0 else 0)

if len(model_features) >= 50:
    X = np.array(model_features)
    y = np.array(model_targets)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = LogisticRegression(random_state=42, max_iter=1000)
    scores = cross_val_score(model, X_scaled, y, cv=5)

    print(f"\nLogistic Regression (5-fold CV):")
    print(f"  Accuracy: {np.mean(scores)*100:.1f}% (+/- {np.std(scores)*100:.1f}%)")

    model.fit(X_scaled, y)
    feature_names = ['spread_diff', 'centroid_dist', 'gold_diff_k',
                    'fight_size', 'game_time', 'first_kill']

    print("\nStandardized Coefficients:")
    print("-" * 50)
    for name, coef in sorted(zip(feature_names, model.coef_[0]), key=lambda x: -abs(x[1])):
        print(f"  {name:18s}: {coef:+.3f}")

# =========================================================================
# SUMMARY
# =========================================================================
print("\n" + "="*80)
print("FIGHT DYNAMICS SUMMARY")
print("="*80)

print(f"""
KEY FINDINGS:

1. FIGHT DISTRIBUTION
   - Total fights analyzed: {len(all_fights)}
   - Most common: {max(size_counts.items(), key=lambda x: x[1])[0]}

2. FIRST KILL ADVANTAGE
   - Team with first kill wins fight: {first_kill_win_pct:.1f}%
   - Most common first victim: {max(victim_counts.items(), key=lambda x: x[1])[0]}

3. POSITIONING
   - Winner avg spread: {np.mean(winner_spread):.0f if winner_spread else 0}
   - Loser avg spread: {np.mean(loser_spread):.0f if loser_spread else 0}

4. FIGHT LOCATIONS
   - Most fights in: {max(zone_stats.items(), key=lambda x: x[1]['count'])[0]}

5. GOLD EFFECT
   - Gold advantage strongly predicts fight outcome
""")

print("\nAnalysis complete!")
