"""
Setup Advantage Analysis: Holder vs Approacher at Objectives
=============================================================
Measures the advantage of "holding the high ground" - being set up first
vs having to approach into an established position.

Objectives analyzed:
- Baron
- Dragon (when one team has 3+ dragons - soul point)

Metrics:
- First arrival: Which team had 2+ players near pit first?
- Setup duration: How long did they hold before contest?
- Position stability: Low variance = holding, high variance = approaching
- Outcome: Good outcome rate for holder vs approacher
"""

import pandas as pd
import numpy as np
import json, glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from collections import defaultdict
from scipy import stats

# Constants
BARON_PIT = (5007, 10471)
DRAGON_PIT = (9866, 4414)
SETUP_RADIUS = 4000  # Considered "near" the pit
CONTEST_RADIUS = 3000
CONTEST_TIME = 20000  # 20s window
SETUP_THRESHOLD = 2  # Need 2+ players to be "set up"

def dist(x, y, pit):
    return ((x - pit[0])**2 + (y - pit[1])**2) ** 0.5

def get_team_from_players(player_list):
    if not player_list:
        return None
    for player in player_list:
        name = player.get('displayName', '') or player.get('summonerName', '')
        if name:
            parts = name.split()
            if len(parts) >= 2:
                return parts[0].upper()
    return None

def calculate_position_variance(positions_over_time):
    """Calculate how much a team's centroid moved - low = holding, high = approaching"""
    if len(positions_over_time) < 2:
        return 0

    centroids = []
    for pos_list in positions_over_time:
        if pos_list:
            cx = np.mean([p[0] for p in pos_list])
            cy = np.mean([p[1] for p in pos_list])
            centroids.append((cx, cy))

    if len(centroids) < 2:
        return 0

    # Calculate total distance traveled by centroid
    total_dist = 0
    for i in range(1, len(centroids)):
        dx = centroids[i][0] - centroids[i-1][0]
        dy = centroids[i][1] - centroids[i-1][1]
        total_dist += (dx**2 + dy**2)**0.5

    return total_dist

print("="*70)
print("SETUP ADVANTAGE ANALYSIS: HOLDER VS APPROACHER")
print("="*70)
print()
print("MEASURING:")
print("  - First arrival: Which team got to pit first (2+ players)")
print("  - Setup duration: How long holder was set up before approacher arrived")
print("  - Position stability: Movement variance (low = holding, high = approaching)")
print("  - Outcome correlation: Does setup advantage lead to good outcomes?")
print()

files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} files...', flush=True)

all_objectives = []

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0:
        print(f'  {fi+1}/{len(files)}...', flush=True)

    # Track game state
    states = {}  # time -> positions
    barons = []
    dragons = []  # All dragon kills with team dragon counts
    kills = []
    winner = None
    blue_team = None
    red_team = None

    # Track dragon counts
    blue_dragons = 0
    red_dragons = 0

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
                    blue_gold, red_gold = 0, 0
                    blue_pos, red_pos = [], []

                    for p in ps:
                        pid = p.get('participantID', 0)
                        gs = p.get('goldStats', {})
                        g = sum(gs.values()) if gs else p.get('currentGold', 0)
                        pos = p.get('position', {})
                        x, z = pos.get('x', 0), pos.get('z', 0)

                        if 1 <= pid <= 5:
                            blue_gold += g
                            blue_pos.append((x, z))
                        elif 6 <= pid <= 10:
                            red_gold += g
                            red_pos.append((x, z))

                    if blue_pos and red_pos:
                        states[gt] = {
                            'gold_diff': blue_gold - red_gold,
                            'blue_pos': blue_pos,
                            'red_pos': red_pos
                        }

                if schema == 'epic_monster_kill':
                    mt = e.get('monsterType', '').lower()
                    killer_team = e.get('killerTeamID')

                    if 'baron' in mt:
                        barons.append({
                            'time': gt,
                            'blue_took': killer_team == 100,
                            'pit': BARON_PIT,
                            'type': 'baron'
                        })

                    if 'dragon' in mt and 'elder' not in mt:
                        # Track dragon count
                        if killer_team == 100:
                            blue_dragons += 1
                        else:
                            red_dragons += 1

                        dragons.append({
                            'time': gt,
                            'blue_took': killer_team == 100,
                            'pit': DRAGON_PIT,
                            'type': 'dragon',
                            'blue_dragon_count': blue_dragons,
                            'red_dragon_count': red_dragons,
                            'soul_point': blue_dragons >= 3 or red_dragons >= 3
                        })

                if schema == 'champion_kill':
                    pos = e.get('position', {})
                    killer_id = e.get('killerID', 0)
                    kills.append({
                        'time': gt,
                        'x': pos.get('x', 0),
                        'y': pos.get('z', 0),
                        'blue_kill': 1 <= killer_id <= 5
                    })

                if schema == 'game_end':
                    winner = 1 if e.get('winningTeam') == 100 else 0
    except PermissionError:
        continue

    if not states or winner is None or blue_team is None:
        continue

    # Combine all objectives we want to analyze
    objectives_to_analyze = []

    # Add all barons
    for b in barons:
        objectives_to_analyze.append(b)

    # Add soul-point dragons (when one team has 3+)
    for d in dragons:
        if d['soul_point']:
            objectives_to_analyze.append(d)

    # Analyze each objective
    for obj in objectives_to_analyze:
        obj_time = obj['time']
        pit = obj['pit']
        obj_type = obj['type']

        # Count kills near objective
        blue_kills_near = 0
        red_kills_near = 0
        for kill in kills:
            if obj_time - CONTEST_TIME <= kill['time'] <= obj_time + 10000:
                if dist(kill['x'], kill['y'], pit) <= CONTEST_RADIUS:
                    if kill['blue_kill']:
                        blue_kills_near += 1
                    else:
                        red_kills_near += 1

        contested = (blue_kills_near + red_kills_near) >= 1
        if not contested:
            continue  # Skip uncontested objectives

        # === SETUP ADVANTAGE ANALYSIS ===
        # Look at 120s to 10s before objective
        time_points = sorted([t for t in states.keys() if obj_time - 120000 <= t <= obj_time - 10000])

        if len(time_points) < 5:
            continue

        # Find first arrival time (when team first had 2+ near pit)
        blue_first_arrival = None
        red_first_arrival = None
        blue_positions_over_time = []
        red_positions_over_time = []

        for t in time_points:
            s = states[t]
            blue_near = sum(1 for x, y in s['blue_pos'] if dist(x, y, pit) < SETUP_RADIUS)
            red_near = sum(1 for x, y in s['red_pos'] if dist(x, y, pit) < SETUP_RADIUS)

            if blue_near >= SETUP_THRESHOLD and blue_first_arrival is None:
                blue_first_arrival = t
            if red_near >= SETUP_THRESHOLD and red_first_arrival is None:
                red_first_arrival = t

            # Track positions for variance calculation
            blue_positions_over_time.append(s['blue_pos'])
            red_positions_over_time.append(s['red_pos'])

        # Skip if neither team arrived
        if blue_first_arrival is None and red_first_arrival is None:
            continue

        # Determine holder vs approacher
        if blue_first_arrival is not None and red_first_arrival is not None:
            if blue_first_arrival < red_first_arrival:
                holder = 'blue'
                setup_duration = (red_first_arrival - blue_first_arrival) / 1000  # seconds
            else:
                holder = 'red'
                setup_duration = (blue_first_arrival - red_first_arrival) / 1000
        elif blue_first_arrival is not None:
            holder = 'blue'
            setup_duration = (obj_time - blue_first_arrival) / 1000
        else:
            holder = 'red'
            setup_duration = (obj_time - red_first_arrival) / 1000

        # Calculate position variance (movement)
        blue_variance = calculate_position_variance(blue_positions_over_time)
        red_variance = calculate_position_variance(red_positions_over_time)

        # Get gold diff and positioning at 30s before
        target = obj_time - 30000
        closest = min(states.keys(), key=lambda t: abs(t - target)) if states else None
        if closest is None or abs(closest - target) > 10000:
            continue

        s = states[closest]
        gold_diff = s['gold_diff']
        blue_near_30s = sum(1 for x, y in s['blue_pos'] if dist(x, y, pit) < SETUP_RADIUS)
        red_near_30s = sum(1 for x, y in s['red_pos'] if dist(x, y, pit) < SETUP_RADIUS)

        # Kill differential
        kill_diff_blue = blue_kills_near - red_kills_near

        # Good outcome definition
        blue_got_obj = obj['blue_took']
        blue_good = (blue_got_obj and kill_diff_blue > -3) or (kill_diff_blue >= 3)
        red_good = (not blue_got_obj and kill_diff_blue < 3) or (kill_diff_blue <= -3)

        # Determine if holder got good outcome
        holder_good = blue_good if holder == 'blue' else red_good
        holder_got_obj = blue_got_obj if holder == 'blue' else not blue_got_obj

        # Additional dragon-specific info
        extra = {}
        if obj_type == 'dragon':
            extra['blue_dragon_count'] = obj['blue_dragon_count']
            extra['red_dragon_count'] = obj['red_dragon_count']
            # Who was on soul point?
            extra['blue_soul_point'] = obj['blue_dragon_count'] >= 3
            extra['red_soul_point'] = obj['red_dragon_count'] >= 3

        all_objectives.append({
            'type': obj_type,
            'holder': holder,
            'setup_duration': setup_duration,
            'blue_variance': blue_variance,
            'red_variance': red_variance,
            'holder_variance': blue_variance if holder == 'blue' else red_variance,
            'approacher_variance': red_variance if holder == 'blue' else blue_variance,
            'gold_diff': gold_diff,
            'holder_gold_advantage': gold_diff > 0 if holder == 'blue' else gold_diff < 0,
            'blue_near_30s': blue_near_30s,
            'red_near_30s': red_near_30s,
            'blue_kills': blue_kills_near,
            'red_kills': red_kills_near,
            'kill_diff': kill_diff_blue,
            'holder_good_outcome': holder_good,
            'holder_got_objective': holder_got_obj,
            'blue_team': blue_team,
            'red_team': red_team,
            'game_time': obj_time / 60000,
            **extra
        })

print(f'\nCollected {len(all_objectives)} contested objectives with setup data')

if len(all_objectives) < 10:
    print("Not enough data for analysis")
    exit()

df = pd.DataFrame(all_objectives)

# ==================== ANALYSIS ====================
print("\n" + "="*70)
print("RESULTS")
print("="*70)

# Overall setup advantage
print("\n--- OVERALL SETUP ADVANTAGE ---\n")
holder_good_rate = df['holder_good_outcome'].mean() * 100
holder_obj_rate = df['holder_got_objective'].mean() * 100
print(f"Total contested objectives: {len(df)}")
print(f"Holder good outcome rate: {holder_good_rate:.1f}%")
print(f"Holder secured objective: {holder_obj_rate:.1f}%")
print(f"Approacher good outcome rate: {100 - holder_good_rate:.1f}%")

# By objective type
print("\n--- BY OBJECTIVE TYPE ---\n")
for obj_type in df['type'].unique():
    sub = df[df['type'] == obj_type]
    holder_rate = sub['holder_good_outcome'].mean() * 100
    holder_obj = sub['holder_got_objective'].mean() * 100
    print(f"{obj_type.upper()} (n={len(sub)}):")
    print(f"  Holder good outcome: {holder_rate:.1f}%")
    print(f"  Holder secured objective: {holder_obj:.1f}%")
    print(f"  Approacher good outcome: {100 - holder_rate:.1f}%")
    print()

# Setup duration analysis
print("\n--- SETUP DURATION EFFECT ---\n")
df['setup_duration_bin'] = pd.cut(df['setup_duration'],
                                   bins=[0, 10, 20, 30, 60, float('inf')],
                                   labels=['0-10s', '10-20s', '20-30s', '30-60s', '60s+'])

duration_stats = df.groupby('setup_duration_bin').agg({
    'holder_good_outcome': ['mean', 'count']
}).round(3)
duration_stats.columns = ['good_rate', 'count']
print("Setup Duration -> Holder Good Outcome Rate:")
for idx, row in duration_stats.iterrows():
    print(f"  {idx}: {row['good_rate']*100:.1f}% (n={int(row['count'])})")

# Position stability analysis
print("\n--- POSITION STABILITY (Movement Variance) ---\n")
df['holder_stable'] = df['holder_variance'] < df['approacher_variance']
stable_good = df[df['holder_stable']]['holder_good_outcome'].mean() * 100
unstable_good = df[~df['holder_stable']]['holder_good_outcome'].mean() * 100
print(f"When holder is more stable (less movement):")
print(f"  Holder good outcome: {stable_good:.1f}% (n={df['holder_stable'].sum()})")
print(f"When holder moves more than approacher:")
print(f"  Holder good outcome: {unstable_good:.1f}% (n={(~df['holder_stable']).sum()})")

# Variance quartile analysis
print("\n--- HOLDER MOVEMENT (Low = Holding Position) ---\n")
df['holder_var_quartile'] = pd.qcut(df['holder_variance'], q=4, labels=['Q1-Still', 'Q2', 'Q3', 'Q4-Moving'])
var_stats = df.groupby('holder_var_quartile')['holder_good_outcome'].agg(['mean', 'count'])
print("Holder Movement Quartile -> Good Outcome:")
for idx, row in var_stats.iterrows():
    print(f"  {idx}: {row['mean']*100:.1f}% (n={int(row['count'])})")

# Gold advantage interaction
print("\n--- SETUP ADVANTAGE × GOLD ADVANTAGE ---\n")
ahead_holder = df[df['holder_gold_advantage']]['holder_good_outcome'].mean() * 100
behind_holder = df[~df['holder_gold_advantage']]['holder_good_outcome'].mean() * 100
print(f"Holder AHEAD in gold: {ahead_holder:.1f}% good outcomes (n={df['holder_gold_advantage'].sum()})")
print(f"Holder BEHIND in gold: {behind_holder:.1f}% good outcomes (n={(~df['holder_gold_advantage']).sum()})")

# Does setup advantage matter more when behind?
print("\n--- DOES SETUP MATTER MORE WHEN BEHIND? ---\n")
behind_df = df[~df['holder_gold_advantage']]
if len(behind_df) > 10:
    long_setup = behind_df[behind_df['setup_duration'] > behind_df['setup_duration'].median()]
    short_setup = behind_df[behind_df['setup_duration'] <= behind_df['setup_duration'].median()]
    print(f"When holder is BEHIND in gold:")
    print(f"  Long setup (>{behind_df['setup_duration'].median():.0f}s): {long_setup['holder_good_outcome'].mean()*100:.1f}% (n={len(long_setup)})")
    print(f"  Short setup: {short_setup['holder_good_outcome'].mean()*100:.1f}% (n={len(short_setup)})")

# Dragon-specific: Soul point dynamics
dragon_df = df[df['type'] == 'dragon']
if len(dragon_df) > 5:
    print("\n--- DRAGON SOUL POINT DYNAMICS ---\n")
    if 'blue_soul_point' in dragon_df.columns:
        # Check if holder was on soul point
        dragon_df = dragon_df.copy()
        dragon_df['holder_on_soul_point'] = dragon_df.apply(
            lambda r: r['blue_soul_point'] if r['holder'] == 'blue' else r['red_soul_point'], axis=1)

        soul_holder = dragon_df[dragon_df['holder_on_soul_point']]['holder_good_outcome'].mean() * 100
        non_soul_holder = dragon_df[~dragon_df['holder_on_soul_point']]['holder_good_outcome'].mean() * 100
        print(f"Holder is on SOUL POINT: {soul_holder:.1f}% good outcome (n={dragon_df['holder_on_soul_point'].sum()})")
        print(f"Approacher is on soul point: {non_soul_holder:.1f}% good outcome (n={(~dragon_df['holder_on_soul_point']).sum()})")

# Statistical test: Chi-square for setup advantage
print("\n--- STATISTICAL SIGNIFICANCE ---\n")
# Is holder advantage significant?
holder_good = df['holder_good_outcome'].sum()
holder_bad = len(df) - holder_good
expected = len(df) / 2  # Under null hypothesis (50/50)
chi2 = ((holder_good - expected)**2 / expected) + ((holder_bad - expected)**2 / expected)
p_value = 1 - stats.chi2.cdf(chi2, df=1)
print(f"Chi-square test for holder advantage:")
print(f"  Holder good: {holder_good}/{len(df)} ({holder_good/len(df)*100:.1f}%)")
print(f"  Chi-square: {chi2:.2f}, p-value: {p_value:.4f}")
if p_value < 0.05:
    print(f"  >>> SIGNIFICANT at p<0.05")
else:
    print(f"  Not significant at p<0.05")

# Logistic regression
print("\n--- LOGISTIC REGRESSION: PREDICTING HOLDER SUCCESS ---\n")
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

# Prepare features
features = ['setup_duration', 'holder_variance', 'approacher_variance']
X = df[features].values
y = df['holder_good_outcome'].astype(int).values

if len(np.unique(y)) >= 2:
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    lr = LogisticRegression(max_iter=1000)
    lr.fit(X_scaled, y)

    print("Standardized Coefficients (effect per 1 SD):")
    for name, coef in zip(features, lr.coef_[0]):
        or_val = np.exp(coef)
        print(f"  {name:20s}: {coef:+.3f} (OR={or_val:.2f}x)")

    # Add gold and see if setup still matters
    print("\n--- CONTROLLING FOR GOLD ---\n")
    features2 = ['setup_duration', 'holder_variance', 'gold_diff']
    X2 = df[features2].copy()
    # Make gold_diff from holder's perspective
    X2['gold_diff'] = df.apply(lambda r: r['gold_diff'] if r['holder'] == 'blue' else -r['gold_diff'], axis=1)
    X2_scaled = scaler.fit_transform(X2.values)

    lr2 = LogisticRegression(max_iter=1000)
    lr2.fit(X2_scaled, y)

    print("Standardized Coefficients (controlling for gold):")
    for name, coef in zip(features2, lr2.coef_[0]):
        or_val = np.exp(coef)
        print(f"  {name:20s}: {coef:+.3f} (OR={or_val:.2f}x)")

# ==================== VISUALIZATION ====================
print("\n" + "="*70)
print("GENERATING VISUALIZATIONS")
print("="*70)

fig, axes = plt.subplots(2, 3, figsize=(15, 10))

# 1. Overall holder advantage
ax = axes[0, 0]
holder_rate = df['holder_good_outcome'].mean() * 100
approacher_rate = 100 - holder_rate
ax.bar(['Holder\n(Set up first)', 'Approacher\n(Arrived second)'],
       [holder_rate, approacher_rate], color=['#2ecc71', '#e74c3c'])
ax.set_ylabel('Good Outcome Rate (%)')
ax.set_title('Setup Advantage: Holder vs Approacher')
ax.set_ylim(0, 100)
for i, v in enumerate([holder_rate, approacher_rate]):
    ax.text(i, v + 2, f'{v:.1f}%', ha='center', fontweight='bold')

# 2. By objective type
ax = axes[0, 1]
types = df['type'].unique()
holder_rates = [df[df['type']==t]['holder_good_outcome'].mean()*100 for t in types]
x = np.arange(len(types))
ax.bar(x, holder_rates, color='#3498db')
ax.axhline(y=50, color='red', linestyle='--', alpha=0.7, label='50% baseline')
ax.set_xticks(x)
ax.set_xticklabels([t.upper() for t in types])
ax.set_ylabel('Holder Good Outcome Rate (%)')
ax.set_title('Setup Advantage by Objective Type')
ax.set_ylim(0, 100)
ax.legend()

# 3. Setup duration effect
ax = axes[0, 2]
duration_means = df.groupby('setup_duration_bin')['holder_good_outcome'].mean() * 100
ax.bar(range(len(duration_means)), duration_means.values, color='#9b59b6')
ax.set_xticks(range(len(duration_means)))
ax.set_xticklabels(duration_means.index, rotation=45, ha='right')
ax.set_ylabel('Holder Good Outcome Rate (%)')
ax.set_title('Effect of Setup Duration')
ax.axhline(y=50, color='red', linestyle='--', alpha=0.7)

# 4. Position stability effect
ax = axes[1, 0]
stable_rate = df[df['holder_stable']]['holder_good_outcome'].mean() * 100
unstable_rate = df[~df['holder_stable']]['holder_good_outcome'].mean() * 100
ax.bar(['Holder Stable\n(Less Movement)', 'Holder Moving\n(More Movement)'],
       [stable_rate, unstable_rate], color=['#1abc9c', '#e67e22'])
ax.set_ylabel('Holder Good Outcome Rate (%)')
ax.set_title('Position Stability Effect')
ax.set_ylim(0, 100)
ax.axhline(y=50, color='red', linestyle='--', alpha=0.7)

# 5. Gold × Setup interaction
ax = axes[1, 1]
ahead_rate = df[df['holder_gold_advantage']]['holder_good_outcome'].mean() * 100
behind_rate = df[~df['holder_gold_advantage']]['holder_good_outcome'].mean() * 100
ax.bar(['Holder Ahead\nin Gold', 'Holder Behind\nin Gold'],
       [ahead_rate, behind_rate], color=['#27ae60', '#c0392b'])
ax.set_ylabel('Holder Good Outcome Rate (%)')
ax.set_title('Setup Advantage × Gold Advantage')
ax.set_ylim(0, 100)
ax.axhline(y=50, color='red', linestyle='--', alpha=0.7)

# 6. Movement variance distribution
ax = axes[1, 2]
ax.scatter(df['holder_variance'], df['approacher_variance'],
           c=df['holder_good_outcome'].map({True: 'green', False: 'red'}),
           alpha=0.6)
ax.plot([0, df['holder_variance'].max()], [0, df['holder_variance'].max()],
        'k--', alpha=0.3, label='Equal movement')
ax.set_xlabel('Holder Movement (Variance)')
ax.set_ylabel('Approacher Movement (Variance)')
ax.set_title('Movement Patterns\n(Green=Holder Good Outcome)')
ax.legend()

plt.tight_layout()
plt.savefig('setup_advantage_analysis.png', dpi=150, bbox_inches='tight')
print("Saved: setup_advantage_analysis.png")

# Summary
print("\n" + "="*70)
print("SUMMARY: SETUP ADVANTAGE")
print("="*70)
print()
print(f"Total contested objectives analyzed: {len(df)}")
print(f"  - Baron: {len(df[df['type']=='baron'])}")
print(f"  - Dragon (soul point): {len(df[df['type']=='dragon'])}")
print()
print("KEY FINDINGS:")
print(f"  1. Holder good outcome rate: {holder_good_rate:.1f}%")
print(f"  2. Approacher good outcome rate: {100-holder_good_rate:.1f}%")
print(f"  3. Setup advantage is {'SIGNIFICANT' if p_value < 0.05 else 'NOT significant'} (p={p_value:.4f})")
print()
print("INTERPRETATION:")
if holder_good_rate > 55:
    print("  >>> The team that sets up FIRST at an objective has a significant advantage.")
    print("  >>> Arriving second into an established position is harder.")
elif holder_good_rate < 45:
    print("  >>> Surprisingly, the APPROACHER has the advantage!")
    print("  >>> Setting up first may telegraph intentions, allowing counters.")
else:
    print("  >>> Setup advantage is minimal - execution matters more than arrival order.")
