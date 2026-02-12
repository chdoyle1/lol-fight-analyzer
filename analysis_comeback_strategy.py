"""
Comeback Strategy Analysis: Aggression vs Baron Positioning
============================================================
Key Question: When behind, should you:
  A) Be aggressive, force plays early
  B) Play defensive, wait for Baron and use positioning to flip

Since contested Baron has gold coefficient ~0, the hypothesis is:
  Teams behind should wait for Baron and use superior positioning to flip it.

We will investigate:
1. Comeback paths - did teams come back via fights or Baron?
2. Baron flip success rate by gold deficit
3. Strategy comparison: aggressive vs defensive while behind
4. Optimal timing for Baron contests when behind
"""

import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import json, glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Constants
BARON_PIT = (5007, 10471)
DRAGON_PIT = (9866, 4414)
CONTEST_RADIUS = 2000
CONTEST_TIME = 15000
OBJECTIVE_RADIUS = 3000

def dist(x, y, pit):
    return ((x - pit[0])**2 + (y - pit[1])**2) ** 0.5

print("="*70)
print("COMEBACK STRATEGY ANALYSIS")
print("="*70)
print("\nQuestion: When behind, be aggressive or wait for Baron?")
print()

files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} files...', flush=True)

# Collect data about games where teams were behind
all_games = []
all_barons = []

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0:
        print(f'  {fi+1}/{len(files)}...', flush=True)

    states = {}  # gameTime -> state
    barons = []
    kills = []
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
                    # Calculate aggression
                    blue_agg = np.mean([(x + y) / 30000 for x, y in blue_pos])
                    red_agg = np.mean([1 - (x + y) / 30000 for x, y in red_pos])

                    # Distance to Baron
                    blue_baron_dist = np.mean([dist(x, y, BARON_PIT) for x, y in blue_pos])
                    red_baron_dist = np.mean([dist(x, y, BARON_PIT) for x, y in red_pos])

                    states[gt] = {
                        'gold_diff': blue_gold - red_gold,
                        'blue_agg': blue_agg,
                        'red_agg': red_agg,
                        'blue_baron_dist': blue_baron_dist,
                        'red_baron_dist': red_baron_dist,
                        'blue_pos': blue_pos,
                        'red_pos': red_pos
                    }

            if schema == 'epic_monster_kill':
                mt = e.get('monsterType', '').lower()
                if 'baron' in mt:
                    barons.append({
                        'time': gt,
                        'blue_took': e.get('killerTeamID') == 100
                    })

            if schema == 'champion_kill':
                killer_team = 100 if e.get('killerID', 0) <= 5 else 200
                kills.append({
                    'time': gt,
                    'blue_kill': killer_team == 100,
                    'pos': e.get('position', {})
                })

            if schema == 'game_end':
                winner = 1 if e.get('winningTeam') == 100 else 0

    if not states or winner is None:
        continue

    timestamps = sorted(states.keys())

    # Analyze game trajectory for each team's perspective
    for team in ['blue', 'red']:
        # Find periods where this team was behind
        behind_periods = []
        current_period = None

        for t in timestamps:
            s = states[t]
            gold_diff = s['gold_diff'] if team == 'blue' else -s['gold_diff']

            if gold_diff < -2000:  # Team is 2k+ behind
                if current_period is None:
                    current_period = {'start': t, 'min_deficit': gold_diff}
                else:
                    current_period['min_deficit'] = min(current_period['min_deficit'], gold_diff)
            else:
                if current_period is not None:
                    current_period['end'] = t
                    behind_periods.append(current_period)
                    current_period = None

        if current_period is not None:
            current_period['end'] = timestamps[-1]
            behind_periods.append(current_period)

        # For each behind period, calculate strategy metrics
        for period in behind_periods:
            period_states = [states[t] for t in timestamps
                           if period['start'] <= t <= period['end']]

            if len(period_states) < 30:  # Need at least 30 seconds
                continue

            # Calculate aggression while behind
            if team == 'blue':
                avg_agg = np.mean([s['blue_agg'] for s in period_states])
                avg_baron_dist = np.mean([s['blue_baron_dist'] for s in period_states])
                won = winner == 1
            else:
                avg_agg = np.mean([s['red_agg'] for s in period_states])
                avg_baron_dist = np.mean([s['red_baron_dist'] for s in period_states])
                won = winner == 0

            # Did they take Baron during/after this period?
            took_baron = False
            for baron in barons:
                if baron['time'] >= period['start']:
                    if (team == 'blue' and baron['blue_took']) or \
                       (team == 'red' and not baron['blue_took']):
                        took_baron = True
                        break

            # Count kills during period
            kills_while_behind = 0
            deaths_while_behind = 0
            for kill in kills:
                if period['start'] <= kill['time'] <= period['end']:
                    if (team == 'blue' and kill['blue_kill']) or \
                       (team == 'red' and not kill['blue_kill']):
                        kills_while_behind += 1
                    else:
                        deaths_while_behind += 1

            all_games.append({
                'team': team,
                'period_start': period['start'] / 60000,  # minutes
                'period_end': period['end'] / 60000,
                'duration': (period['end'] - period['start']) / 60000,
                'max_deficit': -period['min_deficit'],  # positive number
                'aggression': avg_agg,
                'baron_proximity': 1 / (avg_baron_dist + 1),  # higher = closer to baron
                'took_baron': took_baron,
                'kills_while_behind': kills_while_behind,
                'deaths_while_behind': deaths_while_behind,
                'kd_ratio': kills_while_behind / max(deaths_while_behind, 1),
                'won': won
            })

    # Also collect all Baron events with positioning context
    for baron in barons:
        # Get state 30s before Baron
        target = baron['time'] - 30000
        closest = min(states.keys(), key=lambda t: abs(t - target)) if states else None
        if closest is None or abs(closest - target) > 15000:
            continue

        s = states[closest]

        # Check if contested
        contested = False
        for kill in kills:
            if abs(kill['time'] - baron['time']) <= CONTEST_TIME:
                kpos = kill['pos']
                if dist(kpos.get('x', 0), kpos.get('z', 0), BARON_PIT) <= CONTEST_RADIUS:
                    contested = True
                    break

        # Calculate positioning
        blue_near = sum(1 for x, y in s['blue_pos'] if dist(x, y, BARON_PIT) < OBJECTIVE_RADIUS)
        red_near = sum(1 for x, y in s['red_pos'] if dist(x, y, BARON_PIT) < OBJECTIVE_RADIUS)

        all_barons.append({
            'time': baron['time'] / 60000,
            'blue_took': baron['blue_took'],
            'gold_diff': s['gold_diff'],
            'position_diff': blue_near - red_near,
            'contested': contested,
            'winner': winner
        })

print(f'\nCollected {len(all_games)} behind-periods')
print(f'Collected {len(all_barons)} Baron events')

df = pd.DataFrame(all_games)
baron_df = pd.DataFrame(all_barons)

# =============================================================================
# ANALYSIS 1: Do teams come back via fights or Baron?
# =============================================================================
print('\n' + '='*70)
print('ANALYSIS 1: How Do Teams Come Back?')
print('='*70)

comebacks = df[df['won'] == True]
losses = df[df['won'] == False]

print(f"\nPeriods where team was 2k+ behind:")
print(f"  Came back to win: {len(comebacks)} ({len(comebacks)/len(df)*100:.1f}%)")
print(f"  Lost: {len(losses)} ({len(losses)/len(df)*100:.1f}%)")

print(f"\nComeback teams vs Losing teams:")
print(f"  Avg aggression while behind:")
print(f"    Comeback: {comebacks['aggression'].mean():.3f}")
print(f"    Loss:     {losses['aggression'].mean():.3f}")
print(f"    Diff:     {comebacks['aggression'].mean() - losses['aggression'].mean():+.3f}")

print(f"\n  Took Baron after being behind:")
print(f"    Comeback: {comebacks['took_baron'].mean()*100:.1f}%")
print(f"    Loss:     {losses['took_baron'].mean()*100:.1f}%")

print(f"\n  K/D ratio while behind:")
print(f"    Comeback: {comebacks['kd_ratio'].mean():.2f}")
print(f"    Loss:     {losses['kd_ratio'].mean():.2f}")

# =============================================================================
# ANALYSIS 2: Baron Flip Success by Gold Deficit
# =============================================================================
print('\n' + '='*70)
print('ANALYSIS 2: Baron Flip Success by Gold Deficit')
print('='*70)

contested_barons = baron_df[baron_df['contested'] == True]
print(f"\nContested Barons: {len(contested_barons)}")

if len(contested_barons) > 20:
    for deficit_range, low, high in [('Even (+/-2k)', -2000, 2000),
                                      ('Slightly behind (2-5k)', -5000, -2000),
                                      ('Far behind (5k+)', -15000, -5000)]:
        subset = contested_barons[
            (contested_barons['gold_diff'] >= low) &
            (contested_barons['gold_diff'] < high)
        ]
        if len(subset) >= 5:
            blue_take_rate = subset['blue_took'].mean()
            # For "behind" we consider blue behind (negative gold_diff)
            print(f"\n  {deficit_range} (n={len(subset)}):")
            print(f"    Blue takes Baron: {blue_take_rate*100:.1f}%")

            # Position effect
            pos_won = subset[subset['blue_took'] == True]['position_diff'].mean() if subset['blue_took'].sum() > 0 else 0
            pos_lost = subset[subset['blue_took'] == False]['position_diff'].mean() if (~subset['blue_took']).sum() > 0 else 0
            print(f"    Avg position when took: {pos_won:+.1f}")
            print(f"    Avg position when lost: {pos_lost:+.1f}")

# =============================================================================
# ANALYSIS 3: Aggressive vs Defensive Strategy When Behind
# =============================================================================
print('\n' + '='*70)
print('ANALYSIS 3: Aggressive vs Defensive Strategy')
print('='*70)

# Split by aggression level
median_agg = df['aggression'].median()
aggressive_behind = df[df['aggression'] > median_agg]
defensive_behind = df[df['aggression'] <= median_agg]

print(f"\nWin rate by strategy when behind:")
print(f"  Aggressive (above median): {aggressive_behind['won'].mean()*100:.1f}% (n={len(aggressive_behind)})")
print(f"  Defensive (below median):  {defensive_behind['won'].mean()*100:.1f}% (n={len(defensive_behind)})")

# By deficit severity
print(f"\nBy deficit severity:")
for deficit, low, high in [('2-4k behind', 2000, 4000),
                            ('4-6k behind', 4000, 6000),
                            ('6k+ behind', 6000, 20000)]:
    subset = df[(df['max_deficit'] >= low) & (df['max_deficit'] < high)]
    if len(subset) < 20:
        continue

    agg_sub = subset[subset['aggression'] > median_agg]
    def_sub = subset[subset['aggression'] <= median_agg]

    print(f"\n  {deficit}:")
    if len(agg_sub) >= 5:
        print(f"    Aggressive: {agg_sub['won'].mean()*100:.1f}% win rate (n={len(agg_sub)})")
    if len(def_sub) >= 5:
        print(f"    Defensive:  {def_sub['won'].mean()*100:.1f}% win rate (n={len(def_sub)})")

# =============================================================================
# ANALYSIS 4: Baron-Focused Strategy
# =============================================================================
print('\n' + '='*70)
print('ANALYSIS 4: Baron-Focused Strategy When Behind')
print('='*70)

# Teams that took Baron after being behind
baron_takers = df[df['took_baron'] == True]
non_baron = df[df['took_baron'] == False]

print(f"\nTeams behind who took Baron: {len(baron_takers)}")
print(f"  Win rate: {baron_takers['won'].mean()*100:.1f}%")
print(f"\nTeams behind who didn't take Baron: {len(non_baron)}")
print(f"  Win rate: {non_baron['won'].mean()*100:.1f}%")

# Baron proximity while behind
median_prox = df['baron_proximity'].median()
baron_focused = df[df['baron_proximity'] > median_prox]
not_baron_focused = df[df['baron_proximity'] <= median_prox]

print(f"\nBy Baron proximity while behind:")
print(f"  Baron-focused (closer): {baron_focused['won'].mean()*100:.1f}% win rate (n={len(baron_focused)})")
print(f"  Not Baron-focused:      {not_baron_focused['won'].mean()*100:.1f}% win rate (n={len(not_baron_focused)})")

# =============================================================================
# ANALYSIS 5: Logistic Regression - What Predicts Comebacks?
# =============================================================================
print('\n' + '='*70)
print('ANALYSIS 5: What Predicts Comebacks? (Logistic Regression)')
print('='*70)

features = ['aggression', 'baron_proximity', 'max_deficit', 'kd_ratio', 'duration']
X = df[features].values
y = df['won'].values

# Handle any NaN/inf
mask = np.isfinite(X).all(axis=1)
X = X[mask]
y = y[mask]

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

lr = LogisticRegression(max_iter=1000)
lr.fit(X_scaled, y)

print("\nCoefficients (standardized) for predicting comeback:")
coefs = list(zip(features, lr.coef_[0]))
coefs.sort(key=lambda x: -abs(x[1]))
for feat, coef in coefs:
    direction = "+" if coef > 0 else "-"
    print(f"  {direction} {feat}: {coef:+.3f}")

# =============================================================================
# ANALYSIS 6: Optimal Strategy by Game State
# =============================================================================
print('\n' + '='*70)
print('ANALYSIS 6: Recommended Strategy by Game State')
print('='*70)

# By game time when behind
print("\nBy timing of being behind:")
for time_range, low, high in [('Early (5-15 min)', 5, 15),
                               ('Mid (15-25 min)', 15, 25),
                               ('Late (25+ min)', 25, 50)]:
    subset = df[(df['period_start'] >= low) & (df['period_start'] < high)]
    if len(subset) < 20:
        continue

    agg_sub = subset[subset['aggression'] > median_agg]
    def_sub = subset[subset['aggression'] <= median_agg]

    print(f"\n  {time_range}:")
    if len(agg_sub) >= 5 and len(def_sub) >= 5:
        agg_wr = agg_sub['won'].mean()
        def_wr = def_sub['won'].mean()
        print(f"    Aggressive: {agg_wr*100:.1f}% win rate")
        print(f"    Defensive:  {def_wr*100:.1f}% win rate")
        if agg_wr > def_wr + 0.05:
            print(f"    --> RECOMMEND: Be aggressive")
        elif def_wr > agg_wr + 0.05:
            print(f"    --> RECOMMEND: Play defensive")
        else:
            print(f"    --> No clear advantage")

# =============================================================================
# VISUALIZATION
# =============================================================================
print('\n' + '='*70)
print('GENERATING VISUALIZATIONS')
print('='*70)

fig, axes = plt.subplots(2, 2, figsize=(14, 10))

# Plot 1: Aggression vs Win Rate when behind
ax = axes[0, 0]
bins = pd.qcut(df['aggression'], q=5, duplicates='drop')
grouped = df.groupby(bins)['won'].mean()
ax.bar(range(len(grouped)), grouped.values, color='steelblue', edgecolor='black')
ax.set_xticks(range(len(grouped)))
ax.set_xticklabels(['Low', 'Med-Low', 'Med', 'Med-High', 'High'], fontsize=9)
ax.set_xlabel('Aggression Level While Behind')
ax.set_ylabel('Win Rate')
ax.set_title('Aggression vs Comeback Success')
ax.axhline(df['won'].mean(), color='red', ls='--', label=f'Avg: {df["won"].mean()*100:.1f}%')
ax.legend()

# Plot 2: Baron take rate vs Win rate
ax = axes[0, 1]
baron_groups = ['Took Baron', 'No Baron']
win_rates = [baron_takers['won'].mean(), non_baron['won'].mean()]
colors = ['forestgreen', 'gray']
ax.bar(baron_groups, win_rates, color=colors, edgecolor='black')
ax.set_ylabel('Win Rate')
ax.set_title('Comeback Rate: Baron Takers vs Others')
for i, v in enumerate(win_rates):
    ax.text(i, v + 0.02, f'{v*100:.1f}%', ha='center', fontsize=11, fontweight='bold')

# Plot 3: Win rate by deficit severity and strategy
ax = axes[1, 0]
deficits = ['2-4k', '4-6k', '6k+']
deficit_ranges = [(2000, 4000), (4000, 6000), (6000, 20000)]
agg_rates = []
def_rates = []
for low, high in deficit_ranges:
    subset = df[(df['max_deficit'] >= low) & (df['max_deficit'] < high)]
    agg_sub = subset[subset['aggression'] > median_agg]
    def_sub = subset[subset['aggression'] <= median_agg]
    agg_rates.append(agg_sub['won'].mean() if len(agg_sub) >= 5 else 0)
    def_rates.append(def_sub['won'].mean() if len(def_sub) >= 5 else 0)

x = np.arange(len(deficits))
width = 0.35
ax.bar(x - width/2, agg_rates, width, label='Aggressive', color='orangered', edgecolor='black')
ax.bar(x + width/2, def_rates, width, label='Defensive', color='royalblue', edgecolor='black')
ax.set_xticks(x)
ax.set_xticklabels(deficits)
ax.set_xlabel('Gold Deficit')
ax.set_ylabel('Win Rate')
ax.set_title('Strategy Win Rate by Deficit Size')
ax.legend()

# Plot 4: Feature importance for comebacks
ax = axes[1, 1]
feat_names = [c[0].replace('_', '\n') for c in coefs]
feat_vals = [c[1] for c in coefs]
colors = ['green' if v > 0 else 'red' for v in feat_vals]
ax.barh(feat_names, feat_vals, color=colors, edgecolor='black')
ax.axvline(0, color='black', lw=0.5)
ax.set_xlabel('Coefficient (Standardized)')
ax.set_title('Factors Predicting Comeback Success')

plt.tight_layout()
plt.savefig('comeback_strategy_analysis.png', dpi=150)
plt.close()
print('Saved: comeback_strategy_analysis.png')

# Save data
df.to_csv('comeback_strategy_data.csv', index=False)
print('Saved: comeback_strategy_data.csv')

# =============================================================================
# SUMMARY
# =============================================================================
print('\n' + '='*70)
print('SUMMARY: OPTIMAL COMEBACK STRATEGY')
print('='*70)

print("""
Based on our analysis of teams that were 2k+ gold behind:

KEY FINDINGS:
""")

# Calculate the key metrics
agg_wr = aggressive_behind['won'].mean()
def_wr = defensive_behind['won'].mean()
baron_wr = baron_takers['won'].mean()
no_baron_wr = non_baron['won'].mean()

if agg_wr > def_wr:
    print(f"1. AGGRESSION: Being aggressive when behind has {agg_wr*100:.1f}% win rate")
    print(f"   vs defensive {def_wr*100:.1f}% - Aggressive is {(agg_wr-def_wr)*100:+.1f}% better")
else:
    print(f"1. AGGRESSION: Being defensive when behind has {def_wr*100:.1f}% win rate")
    print(f"   vs aggressive {agg_wr*100:.1f}% - Defensive is {(def_wr-agg_wr)*100:+.1f}% better")

print(f"\n2. BARON: Taking Baron after being behind: {baron_wr*100:.1f}% win rate")
print(f"   vs not taking Baron: {no_baron_wr*100:.1f}% - Baron is {(baron_wr-no_baron_wr)*100:+.1f}% better")

print(f"\n3. TOP COMEBACK PREDICTORS:")
for feat, coef in coefs[:3]:
    direction = "Higher" if coef > 0 else "Lower"
    print(f"   - {direction} {feat} -> more likely to comeback ({coef:+.3f})")

print("""
STRATEGIC RECOMMENDATION:
""")
if baron_wr > no_baron_wr + 0.1:
    print(">>> BARON IS KEY: Teams behind who secure Baron have significantly")
    print("    higher comeback rates. Since Baron positioning is independent of gold,")
    print("    teams should focus on setting up for Baron opportunities.")

if agg_wr > def_wr + 0.05:
    print("\n>>> AGGRESSION HELPS: Being aggressive while behind correlates with")
    print("    higher comeback rates. Don't play passive - look for picks and plays.")
elif def_wr > agg_wr + 0.05:
    print("\n>>> DEFENSIVE HELPS: Playing defensive while behind correlates with")
    print("    higher comeback rates. Don't force - wait for opponent mistakes.")

print("""
COMPLETE!
""")
