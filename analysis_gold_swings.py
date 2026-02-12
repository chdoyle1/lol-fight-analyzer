"""
Gold Swing Analysis: How Movement Predicts Economic Shifts
==========================================================
Questions:
1. When do big gold swings happen?
2. What positioning patterns precede gold swings?
3. Can we predict gold swings from movement?
"""

import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score
import json, glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Map zones
def get_zone(x, y):
    """Divide map into strategic zones."""
    # Map is 0-15000 on each axis
    # Blue base bottom-left, Red base top-right

    if x < 5000 and y < 5000:
        return 'blue_base'
    elif x > 10000 and y > 10000:
        return 'red_base'
    elif x < 5000 and y > 10000:
        return 'blue_topside'  # Blue's top jungle
    elif x > 10000 and y < 5000:
        return 'red_botside'  # Red's bot jungle
    elif 5000 <= x <= 10000 and 5000 <= y <= 10000:
        return 'river_mid'
    elif x < 7500 and y < 7500:
        return 'blue_jungle'
    elif x > 7500 and y > 7500:
        return 'red_jungle'
    elif y > x:
        return 'topside'
    else:
        return 'botside'

def get_team_zone_presence(positions, team):
    """Count players in each zone."""
    zones = {}
    for x, y in positions:
        z = get_zone(x, y)
        zones[z] = zones.get(z, 0) + 1
    return zones

print("="*70)
print("GOLD SWING ANALYSIS")
print("="*70)
print("\nLoading game data...", flush=True)

files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} files...', flush=True)

# Parameters
SWING_THRESHOLD = 1500  # Gold change to count as "swing"
LOOKBACK_WINDOW = 90  # Seconds to look back for positioning
MIN_GAME_TIME = 5 * 60 * 1000  # Start at 5 minutes

all_windows = []

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0:
        print(f'  {fi+1}/{len(files)}...', flush=True)

    # Load game data into time-indexed structure
    states = {}  # gameTime -> state
    winner = None

    with open(fp, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                e = json.loads(line)
            except:
                continue

            schema = e.get('rfc461Schema', '')
            gt = e.get('gameTime', 0)

            if schema == 'stats_update':
                ps = e.get('participants', [])
                blue_gold, red_gold = 0, 0
                blue_pos, red_pos = [], []
                blue_kills, red_kills = 0, 0

                for p in ps:
                    pid = p.get('participantID', 0)
                    gs = p.get('goldStats', {})
                    g = sum(gs.values()) if gs else p.get('currentGold', 0)
                    pos = p.get('position', {})
                    x, z = pos.get('x', 0), pos.get('z', 0)
                    kills = p.get('kills', 0)

                    if 1 <= pid <= 5:
                        blue_gold += g
                        blue_pos.append((x, z))
                        blue_kills += kills
                    elif 6 <= pid <= 10:
                        red_gold += g
                        red_pos.append((x, z))
                        red_kills += kills

                if blue_pos and red_pos:
                    states[gt] = {
                        'gold_diff': blue_gold - red_gold,
                        'blue_gold': blue_gold,
                        'red_gold': red_gold,
                        'blue_pos': blue_pos,
                        'red_pos': red_pos,
                        'blue_kills': blue_kills,
                        'red_kills': red_kills
                    }

            if schema == 'game_end':
                winner = 1 if e.get('winningTeam') == 100 else 0

    if not states or winner is None:
        continue

    # Sort timestamps
    timestamps = sorted(states.keys())

    # Find gold swings (compare every minute)
    for i, t in enumerate(timestamps):
        if t < MIN_GAME_TIME:
            continue

        # Find state ~60s later
        future_t = None
        for ft in timestamps[i:]:
            if ft >= t + 60000:  # 60 seconds later
                future_t = ft
                break

        if future_t is None:
            continue

        current_state = states[t]
        future_state = states[future_t]

        gold_change = future_state['gold_diff'] - current_state['gold_diff']

        # Classify the outcome
        if gold_change > SWING_THRESHOLD:
            outcome = 'blue_swing'
            outcome_val = 1
        elif gold_change < -SWING_THRESHOLD:
            outcome = 'red_swing'
            outcome_val = -1
        else:
            outcome = 'stable'
            outcome_val = 0

        # Find state LOOKBACK_WINDOW seconds before current
        lookback_t = None
        for lt in reversed(timestamps[:i+1]):
            if lt <= t - LOOKBACK_WINDOW * 1000:
                lookback_t = lt
                break

        if lookback_t is None:
            continue

        lookback_state = states[lookback_t]

        # Extract positioning features at lookback time
        blue_pos = lookback_state['blue_pos']
        red_pos = lookback_state['red_pos']

        # Aggression (average position toward enemy)
        blue_aggression = np.mean([(x + y) / 30000 for x, y in blue_pos])
        red_aggression = np.mean([1 - (x + y) / 30000 for x, y in red_pos])

        # Spread (how grouped is the team)
        blue_spread = np.std([x for x, y in blue_pos]) + np.std([y for x, y in blue_pos])
        red_spread = np.std([x for x, y in red_pos]) + np.std([y for x, y in red_pos])

        # Zone presence
        blue_zones = get_team_zone_presence(blue_pos, 'blue')
        red_zones = get_team_zone_presence(red_pos, 'red')

        # River control
        blue_river = blue_zones.get('river_mid', 0)
        red_river = red_zones.get('river_mid', 0)

        # Enemy jungle invasion
        blue_in_red = blue_zones.get('red_jungle', 0) + blue_zones.get('red_base', 0)
        red_in_blue = red_zones.get('blue_jungle', 0) + red_zones.get('blue_base', 0)

        # Center of mass
        blue_com_x = np.mean([x for x, y in blue_pos])
        blue_com_y = np.mean([y for x, y in blue_pos])
        red_com_x = np.mean([x for x, y in red_pos])
        red_com_y = np.mean([y for x, y in red_pos])

        # Distance between team centers
        team_distance = np.sqrt((blue_com_x - red_com_x)**2 + (blue_com_y - red_com_y)**2)

        # Current state features
        current_gold_diff = current_state['gold_diff']
        current_kill_diff = current_state['blue_kills'] - current_state['red_kills']

        row = {
            'game_time': t / 60000,  # minutes
            'gold_change': gold_change,
            'outcome': outcome,
            'outcome_val': outcome_val,
            'is_swing': 1 if outcome != 'stable' else 0,
            'blue_swing': 1 if outcome == 'blue_swing' else 0,

            # Current state
            'current_gold_diff': current_gold_diff,
            'current_kill_diff': current_kill_diff,

            # Positioning features (at lookback time)
            'blue_aggression': blue_aggression,
            'red_aggression': red_aggression,
            'aggression_diff': blue_aggression - red_aggression,

            'blue_spread': blue_spread,
            'red_spread': red_spread,
            'spread_diff': blue_spread - red_spread,

            'blue_river': blue_river,
            'red_river': red_river,
            'river_control': blue_river - red_river,

            'blue_invasion': blue_in_red,
            'red_invasion': red_in_blue,
            'invasion_diff': blue_in_red - red_in_blue,

            'team_distance': team_distance,

            'blue_com_x': blue_com_x,
            'blue_com_y': blue_com_y,
            'red_com_x': red_com_x,
            'red_com_y': red_com_y,

            'winner': winner
        }

        all_windows.append(row)

print(f'\nCollected {len(all_windows)} analysis windows')
df = pd.DataFrame(all_windows)

# Summary stats
print('\n' + '='*70)
print('GOLD SWING STATISTICS')
print('='*70)

swing_counts = df['outcome'].value_counts()
print(f"\nOutcome distribution:")
for outcome, count in swing_counts.items():
    pct = count / len(df) * 100
    print(f"  {outcome}: {count} ({pct:.1f}%)")

print(f"\nAverage gold change: {df['gold_change'].mean():.0f}")
print(f"Std gold change: {df['gold_change'].std():.0f}")

# Analysis 1: What positioning precedes gold swings?
print('\n' + '='*70)
print('ANALYSIS 1: Positioning Before Gold Swings')
print('='*70)

swing_df = df[df['is_swing'] == 1]
stable_df = df[df['is_swing'] == 0]

print(f"\nComparing {len(swing_df)} swing windows vs {len(stable_df)} stable windows")

features_to_compare = [
    ('aggression_diff', 'Aggression Difference'),
    ('spread_diff', 'Spread Difference'),
    ('river_control', 'River Control'),
    ('invasion_diff', 'Invasion Difference'),
    ('team_distance', 'Team Distance'),
]

print("\nFeature means (90s before):")
print(f"{'Feature':<25} {'Swing':>12} {'Stable':>12} {'Diff':>12}")
print("-" * 55)
for feat, name in features_to_compare:
    swing_mean = swing_df[feat].mean()
    stable_mean = stable_df[feat].mean()
    diff = swing_mean - stable_mean
    print(f"{name:<25} {swing_mean:>12.3f} {stable_mean:>12.3f} {diff:>+12.3f}")

# Analysis 2: Can we predict gold swings?
print('\n' + '='*70)
print('ANALYSIS 2: Predicting Gold Swings')
print('='*70)

# Features for prediction
position_features = ['aggression_diff', 'spread_diff', 'river_control',
                     'invasion_diff', 'team_distance']
state_features = ['current_gold_diff', 'current_kill_diff']
all_features = position_features + state_features

X = df[all_features].values
y_swing = df['is_swing'].values
y_blue = df['blue_swing'].values

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# Model 1: Predict if ANY swing happens
print("\n1. Predicting ANY gold swing (|change| > 1.5k):")
rf_swing = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=42)
scores = cross_val_score(rf_swing, X_scaled, y_swing, cv=5)
print(f"   Accuracy: {scores.mean():.1%} (+/- {scores.std()*2:.1%})")
print(f"   Baseline (no swing): {(1 - df['is_swing'].mean()):.1%}")

# Model 2: Predict BLUE swing (given a swing happens)
print("\n2. Predicting WHICH team benefits (given swing happens):")
swing_only = df[df['is_swing'] == 1]
if len(swing_only) > 50:
    X_swing = swing_only[all_features].values
    y_blue_swing = swing_only['blue_swing'].values
    X_swing_scaled = scaler.fit_transform(X_swing)

    rf_who = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=42)
    scores_who = cross_val_score(rf_who, X_swing_scaled, y_blue_swing, cv=5)
    print(f"   Accuracy: {scores_who.mean():.1%} (+/- {scores_who.std()*2:.1%})")
    print(f"   Baseline (blue swing rate): {swing_only['blue_swing'].mean():.1%}")

# Model 3: Predict magnitude of gold change
print("\n3. Predicting gold change magnitude:")
rf_mag = RandomForestRegressor(n_estimators=100, max_depth=5, random_state=42)
rf_mag.fit(X_scaled, df['gold_change'].values)
y_pred = rf_mag.predict(X_scaled)
r2 = 1 - np.sum((df['gold_change'].values - y_pred)**2) / np.sum((df['gold_change'].values - df['gold_change'].mean())**2)
print(f"   R-squared: {r2:.3f}")

# Feature importance
print("\n4. Feature importance for predicting swings:")
rf_swing.fit(X_scaled, y_swing)
importances = list(zip(all_features, rf_swing.feature_importances_))
importances.sort(key=lambda x: -x[1])
for feat, imp in importances:
    print(f"   {feat}: {imp:.3f}")

# Analysis 3: Position features ONLY (excluding current state)
print('\n' + '='*70)
print('ANALYSIS 3: Position-Only Prediction (No Gold/Kill Info)')
print('='*70)

X_pos = df[position_features].values
X_pos_scaled = scaler.fit_transform(X_pos)

rf_pos = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=42)
scores_pos = cross_val_score(rf_pos, X_pos_scaled, y_swing, cv=5)
print(f"\nPredicting swing from POSITION ONLY:")
print(f"   Accuracy: {scores_pos.mean():.1%} (+/- {scores_pos.std()*2:.1%})")

rf_pos.fit(X_pos_scaled, y_swing)
print("\nPosition-only feature importance:")
importances_pos = list(zip(position_features, rf_pos.feature_importances_))
importances_pos.sort(key=lambda x: -x[1])
for feat, imp in importances_pos:
    print(f"   {feat}: {imp:.3f}")

# Analysis 4: Logistic regression for interpretability
print('\n' + '='*70)
print('ANALYSIS 4: Interpretable Coefficients')
print('='*70)

lr = LogisticRegression(max_iter=1000)
lr.fit(X_pos_scaled, y_swing)

print("\nLogistic regression coefficients (position -> swing probability):")
coefs = list(zip(position_features, lr.coef_[0]))
coefs.sort(key=lambda x: -abs(x[1]))
for feat, coef in coefs:
    direction = "+" if coef > 0 else "-"
    print(f"   {direction} {feat}: {coef:+.3f}")

# Analysis 5: By game phase
print('\n' + '='*70)
print('ANALYSIS 5: Gold Swings by Game Phase')
print('='*70)

for phase, start, end in [('Early (5-15)', 5, 15), ('Mid (15-25)', 15, 25), ('Late (25+)', 25, 50)]:
    phase_df = df[(df['game_time'] >= start) & (df['game_time'] < end)]
    if len(phase_df) < 100:
        continue

    swing_rate = phase_df['is_swing'].mean()
    blue_rate = phase_df[phase_df['is_swing']==1]['blue_swing'].mean() if phase_df['is_swing'].sum() > 0 else 0
    avg_change = phase_df['gold_change'].std()  # volatility

    print(f"\n{phase}:")
    print(f"   Swing rate: {swing_rate:.1%}")
    print(f"   Blue swing rate (given swing): {blue_rate:.1%}")
    print(f"   Gold volatility (std): {avg_change:.0f}")

# Visualization
print('\n' + '='*70)
print('GENERATING VISUALIZATIONS')
print('='*70)

fig, axes = plt.subplots(2, 2, figsize=(14, 10))

# Plot 1: Distribution of gold changes
ax = axes[0, 0]
ax.hist(df['gold_change'], bins=50, edgecolor='black', alpha=0.7)
ax.axvline(SWING_THRESHOLD, color='blue', ls='--', lw=2, label=f'+{SWING_THRESHOLD} (Blue swing)')
ax.axvline(-SWING_THRESHOLD, color='red', ls='--', lw=2, label=f'-{SWING_THRESHOLD} (Red swing)')
ax.set_xlabel('Gold Change (60s window)')
ax.set_ylabel('Frequency')
ax.set_title('Distribution of Gold Changes')
ax.legend()

# Plot 2: Aggression before swings
ax = axes[0, 1]
categories = ['Blue Swing', 'Stable', 'Red Swing']
agg_means = [
    df[df['outcome'] == 'blue_swing']['aggression_diff'].mean(),
    df[df['outcome'] == 'stable']['aggression_diff'].mean(),
    df[df['outcome'] == 'red_swing']['aggression_diff'].mean()
]
colors = ['blue', 'gray', 'red']
ax.bar(categories, agg_means, color=colors, alpha=0.7, edgecolor='black')
ax.axhline(0, color='black', ls='-', lw=0.5)
ax.set_ylabel('Aggression Difference (90s before)')
ax.set_title('Aggression Before Gold Swings')

# Plot 3: Team distance before swings
ax = axes[1, 0]
swing_df = df[df['is_swing'] == 1]
stable_df = df[df['is_swing'] == 0]
ax.hist(stable_df['team_distance'], bins=30, alpha=0.5, label='Stable', color='gray', density=True)
ax.hist(swing_df['team_distance'], bins=30, alpha=0.5, label='Swing', color='orange', density=True)
ax.set_xlabel('Team Distance (90s before)')
ax.set_ylabel('Density')
ax.set_title('Team Distance Before Gold Swings')
ax.legend()

# Plot 4: Feature importance
ax = axes[1, 1]
feat_names = [f[0].replace('_', '\n') for f in importances_pos]
feat_vals = [f[1] for f in importances_pos]
ax.barh(feat_names, feat_vals, color='steelblue', edgecolor='black')
ax.set_xlabel('Feature Importance')
ax.set_title('Position Features Predicting Gold Swings')

plt.tight_layout()
plt.savefig('gold_swings_analysis.png', dpi=150)
plt.close()
print('Saved: gold_swings_analysis.png')

# Save data
df.to_csv('gold_swings_data.csv', index=False)
print('Saved: gold_swings_data.csv')

print('\n' + '='*70)
print('COMPLETE!')
print('='*70)
