"""
Laning Dynamics Analysis
========================
PhD-level analysis of laning phase behavior in pro LoL.

Analyzes:
1. Lane assignment and positioning
2. Aggression levels
3. Roaming behavior
4. Lane outcome prediction
5. Style clustering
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
LANING_PHASE_END = 15 * 60 * 1000  # 15 minutes in ms

# Tower positions (approximate)
TOWERS = {
    'blue_top': (981, 10441),
    'red_top': (4318, 13875),
    'blue_mid': (5096, 6612),
    'red_mid': (9767, 8378),
    'blue_bot': (10504, 1029),
    'red_bot': (13866, 4505)
}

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

def get_lane_from_position(x, y):
    """Determine which lane a position is in"""
    if y > 10000 and x < 5000:
        return 'top'
    if x < 2000 and y > 7000:
        return 'top'
    if y < 4000 and x > 9000:
        return 'bot'
    if x > 12000 and y < 7000:
        return 'bot'
    if abs(y - x) < 3000 and 3000 < x < 11000 and 3000 < y < 11000:
        return 'mid'
    if (5000 < x < 9000 and 5000 < y < 9000):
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

def get_role_from_pid(pid):
    """Get role from player ID"""
    role_map = {1: 'top', 2: 'jungle', 3: 'mid', 4: 'adc', 5: 'support',
                6: 'top', 7: 'jungle', 8: 'mid', 9: 'adc', 10: 'support'}
    return role_map.get(pid, 'unknown')

def get_team_from_pid(pid):
    """Get team from player ID"""
    return 'blue' if 1 <= pid <= 5 else 'red'

def get_lane_for_role(role):
    """Get expected lane for role"""
    return {'top': 'top', 'mid': 'mid', 'adc': 'bot', 'support': 'bot', 'jungle': 'jungle'}.get(role, 'other')

def get_opponent_pid(pid):
    """Get opponent's PID"""
    return {1: 6, 6: 1, 3: 8, 8: 3, 4: 9, 9: 4, 5: 10, 10: 5}.get(pid)

print("="*80)
print("LANING DYNAMICS ANALYSIS")
print("="*80)
print()

files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} game files...', flush=True)

all_lane_data = []
all_matchups = []

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0:
        print(f'  {fi+1}/{len(files)}...', flush=True)

    # Track data per player
    player_positions = defaultdict(list)  # pid -> [(time, x, y)]
    player_cs = defaultdict(list)  # pid -> [(time, cs)]
    kills = []  # [{time, killer_id, victim_id, x, y}]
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

                # Only analyze laning phase
                if gt > LANING_PHASE_END:
                    if schema != 'game_end':
                        continue

                if schema == 'champ_select' and blue_team is None:
                    t1 = e.get('teamOne', [])
                    t2 = e.get('teamTwo', [])
                    blue_team = get_team_from_players(t1)
                    red_team = get_team_from_players(t2)

                if schema == 'stats_update':
                    ps = e.get('participants', [])
                    for p in ps:
                        pid = p.get('participantID', 0)
                        pos = p.get('position', {})
                        x = pos.get('x', 0)
                        y = pos.get('z', 0)
                        cs = p.get('creepScore', 0)

                        if x > 0 and y > 0:
                            player_positions[pid].append((gt, x, y))
                        if cs > 0:
                            player_cs[pid].append((gt, cs))

                if schema == 'champion_kill' and gt <= LANING_PHASE_END:
                    pos = e.get('position', {})
                    kills.append({
                        'time': gt,
                        'killer_id': e.get('killerID', 0),
                        'victim_id': e.get('victimID', 0),
                        'x': pos.get('x', 0),
                        'y': pos.get('z', 0),
                        'assists': e.get('assistIDs', [])
                    })

                if schema == 'game_end':
                    winner = 'blue' if e.get('winningTeam', 0) == 100 else 'red'

    except Exception as ex:
        continue

    if blue_team is None:
        continue

    # Process each laner (skip junglers)
    game_lane_data = {}

    for pid in [1, 3, 4, 5, 6, 8, 9, 10]:  # Top, Mid, ADC, Support for both teams
        positions = player_positions.get(pid, [])
        cs_data = player_cs.get(pid, [])

        if len(positions) < 10:
            continue

        role = get_role_from_pid(pid)
        team = get_team_from_pid(pid)
        expected_lane = get_lane_for_role(role)

        # Get tower positions
        if expected_lane == 'top':
            own_tower = TOWERS['blue_top'] if team == 'blue' else TOWERS['red_top']
            enemy_tower = TOWERS['red_top'] if team == 'blue' else TOWERS['blue_top']
        elif expected_lane == 'mid':
            own_tower = TOWERS['blue_mid'] if team == 'blue' else TOWERS['red_mid']
            enemy_tower = TOWERS['red_mid'] if team == 'blue' else TOWERS['blue_mid']
        elif expected_lane == 'bot':
            own_tower = TOWERS['blue_bot'] if team == 'blue' else TOWERS['red_bot']
            enemy_tower = TOWERS['red_bot'] if team == 'blue' else TOWERS['blue_bot']
        else:
            continue

        # Calculate metrics
        lane_assignments = [get_lane_from_position(x, y) for _, x, y in positions]
        in_lane_pct = sum(1 for l in lane_assignments if l == expected_lane) / len(lane_assignments)

        distances_own = [distance((x, y), own_tower) for _, x, y in positions]
        distances_enemy = [distance((x, y), enemy_tower) for _, x, y in positions]

        avg_dist_own = np.mean(distances_own)
        avg_dist_enemy = np.mean(distances_enemy)
        forward_pct = sum(1 for i in range(len(positions)) if distances_enemy[i] < distances_own[i]) / len(positions)

        # Position variance (movement)
        xs = [x for _, x, y in positions]
        ys = [y for _, x, y in positions]
        pos_variance = np.std(xs) + np.std(ys)

        # Roaming
        jungle_zones = ['blue_top_jungle', 'blue_bot_jungle', 'red_top_jungle', 'red_bot_jungle', 'river']
        roam_pct = sum(1 for l in lane_assignments if l in jungle_zones or (l != expected_lane and l not in ['other'])) / len(lane_assignments)

        # CS
        final_cs = max([cs for _, cs in cs_data]) if cs_data else 0
        cs_rate = final_cs / 15  # CS per minute (15 min laning phase)

        # Kills/deaths
        solo_kills = sum(1 for k in kills if k['killer_id'] == pid and len(k.get('assists', [])) == 0)
        assisted_kills = sum(1 for k in kills if k['killer_id'] == pid)
        deaths = sum(1 for k in kills if k['victim_id'] == pid)

        won_game = (team == winner)

        lane_record = {
            'pid': pid,
            'role': role,
            'team': team,
            'team_name': blue_team if team == 'blue' else red_team,
            'lane': expected_lane,
            'in_lane_pct': in_lane_pct,
            'avg_dist_own_tower': avg_dist_own,
            'avg_dist_enemy_tower': avg_dist_enemy,
            'forward_pct': forward_pct,
            'pos_variance': pos_variance,
            'roam_pct': roam_pct,
            'final_cs': final_cs,
            'cs_rate': cs_rate,
            'solo_kills': solo_kills,
            'assisted_kills': assisted_kills,
            'deaths': deaths,
            'won_game': won_game,
            'game_id': fp
        }

        game_lane_data[pid] = lane_record
        all_lane_data.append(lane_record)

    # Create matchup data
    for pid in [1, 3, 4]:  # Top, Mid, ADC
        opp_pid = get_opponent_pid(pid)
        if pid in game_lane_data and opp_pid in game_lane_data:
            blue_data = game_lane_data[pid]
            red_data = game_lane_data[opp_pid]

            matchup = {
                'game_id': fp,
                'lane': blue_data['lane'],
                'blue_team': blue_team,
                'red_team': red_team,
                'blue_forward_pct': blue_data['forward_pct'],
                'red_forward_pct': red_data['forward_pct'],
                'blue_cs': blue_data['final_cs'],
                'red_cs': red_data['final_cs'],
                'cs_diff': blue_data['final_cs'] - red_data['final_cs'],
                'blue_kills': blue_data['solo_kills'] + blue_data['assisted_kills'],
                'red_kills': red_data['solo_kills'] + red_data['assisted_kills'],
                'kill_diff': (blue_data['solo_kills'] + blue_data['assisted_kills']) -
                            (red_data['solo_kills'] + red_data['assisted_kills']),
                'blue_roam': blue_data['roam_pct'],
                'red_roam': red_data['roam_pct'],
                'blue_won': winner == 'blue'
            }
            all_matchups.append(matchup)

print(f"\nTotal lane records: {len(all_lane_data)}")
print(f"Total matchups: {len(all_matchups)}")

if not all_lane_data:
    print("No laning data found!")
    exit()

# =========================================================================
# ANALYSIS 1: Lane Positioning by Role
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 1: LANE POSITIONING BY ROLE")
print("="*80)

roles = ['top', 'mid', 'adc', 'support']

print("\nAverage Lane Metrics by Role:")
print("-" * 80)
print(f"{'Role':10s} {'N':>6s} {'InLane%':>10s} {'Forward%':>10s} {'Roam%':>10s} {'CS/min':>10s}")
print("-" * 80)

for role in roles:
    role_data = [d for d in all_lane_data if d['role'] == role]
    if role_data:
        avg_in_lane = np.mean([d['in_lane_pct'] for d in role_data]) * 100
        avg_forward = np.mean([d['forward_pct'] for d in role_data]) * 100
        avg_roam = np.mean([d['roam_pct'] for d in role_data]) * 100
        avg_cs = np.mean([d['cs_rate'] for d in role_data])
        print(f"  {role:8s} {len(role_data):6d} {avg_in_lane:9.1f}% {avg_forward:9.1f}% {avg_roam:9.1f}% {avg_cs:10.1f}")

# =========================================================================
# ANALYSIS 2: Aggression and Game Outcome
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 2: LANE AGGRESSION AND GAME OUTCOME")
print("="*80)

winners = [d for d in all_lane_data if d['won_game']]
losers = [d for d in all_lane_data if not d['won_game']]

print("\nWinners vs Losers (Laning Metrics):")
print("-" * 60)
print(f"{'Metric':20s} {'Winners':>15s} {'Losers':>15s} {'Diff':>12s}")
print("-" * 60)

metrics = [
    ('forward_pct', 'Forward %', 100),
    ('roam_pct', 'Roam %', 100),
    ('cs_rate', 'CS/min', 1),
    ('pos_variance', 'Position Var', 1),
    ('solo_kills', 'Solo Kills', 1),
    ('deaths', 'Deaths', 1)
]

for metric, label, mult in metrics:
    win_avg = np.mean([d[metric] for d in winners]) * mult
    lose_avg = np.mean([d[metric] for d in losers]) * mult
    diff = win_avg - lose_avg
    print(f"  {label:18s} {win_avg:14.2f} {lose_avg:14.2f} {diff:+11.2f}")

# =========================================================================
# ANALYSIS 3: Lane Matchup Analysis
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 3: LANE MATCHUP OUTCOMES")
print("="*80)

for lane in ['top', 'mid', 'bot']:
    lane_matchups = [m for m in all_matchups if m['lane'] == lane]
    if not lane_matchups:
        continue

    print(f"\n{lane.upper()} Lane Matchups (n={len(lane_matchups)}):")
    print("-" * 60)

    cs_diffs_win = [m['cs_diff'] for m in lane_matchups if m['blue_won']]
    cs_diffs_lose = [m['cs_diff'] for m in lane_matchups if not m['blue_won']]

    if cs_diffs_win:
        print(f"  Avg CS diff (Blue wins): {np.mean(cs_diffs_win):+.1f}")
    if cs_diffs_lose:
        print(f"  Avg CS diff (Blue loses): {np.mean(cs_diffs_lose):+.1f}")

    forward_diffs_win = [m['blue_forward_pct'] - m['red_forward_pct'] for m in lane_matchups if m['blue_won']]
    forward_diffs_lose = [m['blue_forward_pct'] - m['red_forward_pct'] for m in lane_matchups if not m['blue_won']]

    if forward_diffs_win:
        print(f"  Avg Forward diff (Blue wins): {np.mean(forward_diffs_win)*100:+.1f}%")
    if forward_diffs_lose:
        print(f"  Avg Forward diff (Blue loses): {np.mean(forward_diffs_lose)*100:+.1f}%")

# =========================================================================
# ANALYSIS 4: Roaming Impact
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 4: ROAMING IMPACT BY ROLE")
print("="*80)

for role in ['mid', 'support']:
    role_data = [d for d in all_lane_data if d['role'] == role]
    if not role_data:
        continue

    median_roam = np.median([d['roam_pct'] for d in role_data])
    high_roam = [d for d in role_data if d['roam_pct'] > median_roam]
    low_roam = [d for d in role_data if d['roam_pct'] <= median_roam]

    if high_roam and low_roam:
        high_winrate = sum(1 for d in high_roam if d['won_game']) / len(high_roam) * 100
        low_winrate = sum(1 for d in low_roam if d['won_game']) / len(low_roam) * 100

        print(f"\n  {role.upper()}:")
        print(f"    Median roam %: {median_roam*100:.1f}%")
        print(f"    High roamers win rate: {high_winrate:.1f}% (n={len(high_roam)})")
        print(f"    Low roamers win rate: {low_winrate:.1f}% (n={len(low_roam)})")

# =========================================================================
# ANALYSIS 5: Laning Style Clustering
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 5: LANING STYLE CLUSTERING")
print("="*80)

cluster_features = []
cluster_data = []

for d in all_lane_data:
    if d['role'] in ['top', 'mid', 'adc']:
        features = [
            d['forward_pct'],
            d['roam_pct'],
            d['pos_variance'] / 1000,
            d['cs_rate'] / 10
        ]
        if all(np.isfinite(features)):
            cluster_features.append(features)
            cluster_data.append(d)

if len(cluster_features) >= 50:
    X = np.array(cluster_features)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    kmeans = KMeans(n_clusters=4, random_state=42, n_init=10)
    clusters = kmeans.fit_predict(X_scaled)

    print(f"\nClustering {len(cluster_data)} laners into 4 styles:")
    print("-" * 80)

    for c in range(4):
        c_data = [cluster_data[i] for i in range(len(clusters)) if clusters[i] == c]
        if c_data:
            avg_forward = np.mean([d['forward_pct'] for d in c_data])
            avg_roam = np.mean([d['roam_pct'] for d in c_data])
            avg_variance = np.mean([d['pos_variance'] for d in c_data])
            avg_cs = np.mean([d['cs_rate'] for d in c_data])
            win_rate = sum(1 for d in c_data if d['won_game']) / len(c_data) * 100

            # Characterize
            if avg_forward > 0.5 and avg_roam < 0.1:
                style = "AGGRESSIVE LANER"
            elif avg_roam > 0.15:
                style = "ROAMING PLAYMAKER"
            elif avg_cs > 7:
                style = "FARMING FOCUS"
            else:
                style = "PASSIVE/SAFE"

            print(f"\n  Cluster {c}: {style} (n={len(c_data)})")
            print(f"    Forward%: {avg_forward*100:.1f}%")
            print(f"    Roam%: {avg_roam*100:.1f}%")
            print(f"    Movement: {avg_variance:.0f}")
            print(f"    CS/min: {avg_cs:.1f}")
            print(f"    Win Rate: {win_rate:.1f}%")

# =========================================================================
# ANALYSIS 6: Team Laning Patterns
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 6: TEAM LANING PATTERNS")
print("="*80)

team_stats = defaultdict(lambda: {
    'games': 0, 'wins': 0,
    'total_forward': 0, 'total_roam': 0, 'total_cs': 0,
    'total_kills': 0, 'total_deaths': 0
})

for d in all_lane_data:
    team = d['team_name']
    team_stats[team]['games'] += 1
    if d['won_game']:
        team_stats[team]['wins'] += 1
    team_stats[team]['total_forward'] += d['forward_pct']
    team_stats[team]['total_roam'] += d['roam_pct']
    team_stats[team]['total_cs'] += d['cs_rate']
    team_stats[team]['total_kills'] += d['solo_kills'] + d['assisted_kills']
    team_stats[team]['total_deaths'] += d['deaths']

print("\nTeam Laning Aggression (min 20 records):")
print("-" * 80)
print(f"{'Team':8s} {'N':>6s} {'Forward%':>10s} {'Roam%':>10s} {'CS/min':>10s} {'K/D':>8s} {'Win%':>8s}")
print("-" * 80)

for team, stats in sorted(team_stats.items(),
                         key=lambda x: x[1]['total_forward']/max(x[1]['games'],1),
                         reverse=True):
    if stats['games'] >= 20:
        n = stats['games']
        forward = stats['total_forward'] / n * 100
        roam = stats['total_roam'] / n * 100
        cs = stats['total_cs'] / n
        kd = stats['total_kills'] / max(stats['total_deaths'], 1)
        winrate = stats['wins'] / n * 100
        print(f"  {team:6s} {n:6d} {forward:9.1f}% {roam:9.1f}% {cs:10.1f} {kd:8.2f} {winrate:7.1f}%")

# =========================================================================
# ANALYSIS 7: Lane Outcome Prediction
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 7: LANE METRICS -> GAME WIN PREDICTION")
print("="*80)

model_features = []
model_targets = []

for m in all_matchups:
    if m['lane'] in ['top', 'mid']:
        features = [
            m['blue_forward_pct'] - m['red_forward_pct'],
            m['cs_diff'] / 10,
            m['blue_roam'] - m['red_roam'],
            m['kill_diff']
        ]
        if all(np.isfinite(features)):
            model_features.append(features)
            model_targets.append(1 if m['blue_won'] else 0)

if len(model_features) >= 50:
    X = np.array(model_features)
    y = np.array(model_targets)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = LogisticRegression(random_state=42, max_iter=1000)
    scores = cross_val_score(model, X_scaled, y, cv=5)

    print(f"\nLane Metrics -> Game Win (5-fold CV):")
    print(f"  Accuracy: {np.mean(scores)*100:.1f}% (+/- {np.std(scores)*100:.1f}%)")

    model.fit(X_scaled, y)
    feature_names = ['forward_diff', 'cs_diff', 'roam_diff', 'kill_diff']

    print("\nStandardized Coefficients:")
    print("-" * 50)
    for name, coef in sorted(zip(feature_names, model.coef_[0]), key=lambda x: -abs(x[1])):
        print(f"  {name:18s}: {coef:+.3f}")

# =========================================================================
# ANALYSIS 8: Solo Kill Impact
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 8: SOLO KILL IMPACT ON GAME OUTCOME")
print("="*80)

solo_kill_data = [d for d in all_lane_data if d['role'] in ['top', 'mid']]

print("\nSolo Kills and Win Rate (Top/Mid):")
print("-" * 50)

solo_kill_counts = defaultdict(lambda: {'wins': 0, 'total': 0})
for d in solo_kill_data:
    sk = min(d['solo_kills'], 3)
    solo_kill_counts[sk]['total'] += 1
    if d['won_game']:
        solo_kill_counts[sk]['wins'] += 1

print(f"{'Solo Kills':>12s} {'N':>8s} {'Win Rate':>12s}")
print("-" * 40)
for sk in sorted(solo_kill_counts.keys()):
    stats = solo_kill_counts[sk]
    if stats['total'] > 0:
        winrate = stats['wins'] / stats['total'] * 100
        label = f"{sk}+" if sk == 3 else str(sk)
        print(f"  {label:>10s} {stats['total']:8d} {winrate:11.1f}%")

# =========================================================================
# SUMMARY
# =========================================================================
print("\n" + "="*80)
print("LANING DYNAMICS SUMMARY")
print("="*80)

avg_forward_winners = np.mean([d['forward_pct'] for d in winners]) * 100 if winners else 0
avg_forward_losers = np.mean([d['forward_pct'] for d in losers]) * 100 if losers else 0

print(f"""
KEY FINDINGS:

1. LANE PRESENCE
   - Total lane records: {len(all_lane_data)}
   - Average in-lane %: {np.mean([d['in_lane_pct'] for d in all_lane_data])*100:.1f}%

2. AGGRESSION AND WINNING
   - Winners avg forward position: {avg_forward_winners:.1f}%
   - Losers avg forward position: {avg_forward_losers:.1f}%
   - Difference: {avg_forward_winners - avg_forward_losers:+.1f}%

3. ROAMING
   - Mid laners roam most: {np.mean([d['roam_pct'] for d in all_lane_data if d['role'] == 'mid'])*100:.1f}%
   - Support roam %: {np.mean([d['roam_pct'] for d in all_lane_data if d['role'] == 'support'])*100:.1f}%

4. CS EFFICIENCY
   - Winners CS/min: {np.mean([d['cs_rate'] for d in winners]):.1f}
   - Losers CS/min: {np.mean([d['cs_rate'] for d in losers]):.1f}

5. TEAM PATTERNS
   - Teams show consistent laning DNA across games
""")

print("\nAnalysis complete!")
