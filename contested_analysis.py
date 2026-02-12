"""
Comprehensive Contested Objective Analysis
==========================================
Analyzes positioning vs gold for CONTESTED objectives only.

Analyses included:
1. Position vs Gold coefficients over time (contested only)
2. Gold deficit stratification (does 20s rule hold when behind?)
3. Team coordination (optimal # of players at objective)
4. Temporal trajectories (movement patterns leading to objective)
5. Fight outcome prediction (who wins the contest?)
"""

import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
import json, glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Constants
DRAGON_PIT = (9866, 4414)
BARON_PIT = (5007, 10471)
CONTEST_RADIUS = 2000
CONTEST_TIME = 15000  # ±15 seconds
OBJECTIVE_RADIUS = 3000  # for counting players near pit

def dist(x, y, pit):
    return ((x - pit[0])**2 + (y - pit[1])**2) ** 0.5

def get_pit(obj_type):
    if obj_type in ['baron', 'atakhan', 'herald']:
        return BARON_PIT
    return DRAGON_PIT

# Load all game data
files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} files...')

windows = [120, 90, 60, 45, 30, 25, 20, 15, 10, 5]
all_objectives = []

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0: print(f'  {fi+1}/{len(files)}...')

    states = {}  # gameTime -> state dict
    objectives = []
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

            # Track game states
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
                        'red_pos': red_pos,
                        'blue_gold': blue_gold,
                        'red_gold': red_gold
                    }

            # Track objectives
            if schema == 'epic_monster_kill':
                mt = e.get('monsterType', '').lower()
                obj_type = None

                if 'baron' in mt:
                    obj_type = 'baron'
                elif 'atakhan' in mt:
                    obj_type = 'atakhan'
                elif 'dragon' in mt:
                    obj_type = 'dragon_early' if gt < 20*60*1000 else 'dragon_late'
                elif 'herald' in mt:
                    obj_type = 'herald'

                if obj_type:
                    objectives.append({
                        'type': obj_type,
                        'time': gt,
                        'blue_took': e.get('killerTeamID') == 100,
                        'pit': get_pit(obj_type)
                    })

            # Track champion kills for contest detection
            if schema == 'champion_kill':
                pos = e.get('position', {})
                x, z = pos.get('x', 0), pos.get('z', 0)
                victim_team = 'blue' if e.get('victimID', 0) <= 5 else 'red'
                kills.append({'time': gt, 'x': x, 'y': z, 'victim_team': victim_team})

            # Track winner
            if schema == 'game_end':
                winner = 'blue' if e.get('winningTeam') == 100 else 'red'

    # Process each objective
    for obj in objectives:
        pit = obj['pit']

        # Check if contested (kill within radius and time window)
        contested = False
        kills_near = {'blue': 0, 'red': 0}
        for kill in kills:
            time_diff = kill['time'] - obj['time']
            if -CONTEST_TIME <= time_diff <= CONTEST_TIME:
                d = dist(kill['x'], kill['y'], pit)
                if d <= CONTEST_RADIUS:
                    contested = True
                    kills_near[kill['victim_team']] += 1

        if not contested:
            continue

        # Build row with all features
        row = {
            'type': obj['type'],
            'blue_took': 1 if obj['blue_took'] else 0,
            'blue_won_game': 1 if winner == 'blue' else 0,
            'blue_deaths': kills_near['blue'],
            'red_deaths': kills_near['red'],
            'fight_kd': kills_near['red'] - kills_near['blue'],  # positive = blue won fight
        }

        # Get state at objective time for gold deficit analysis
        if states:
            closest = min(states.keys(), key=lambda t: abs(t - obj['time']))
            if abs(closest - obj['time']) < 5000:
                s = states[closest]
                row['gold_at_obj'] = s['gold_diff']
                # Categorize gold state for taker
                if obj['blue_took']:
                    row['taker_gold_state'] = 'ahead' if s['gold_diff'] > 2000 else ('behind' if s['gold_diff'] < -2000 else 'even')
                else:
                    row['taker_gold_state'] = 'ahead' if s['gold_diff'] < -2000 else ('behind' if s['gold_diff'] > 2000 else 'even')

        # Extract features at each time window
        for w in windows:
            target = obj['time'] - w * 1000
            if target < 0:
                continue
            if not states:
                continue

            closest = min(states.keys(), key=lambda t: abs(t - target))
            if abs(closest - target) > 15000:
                continue

            s = states[closest]

            # Count players near pit
            blue_near = sum(1 for x, y in s['blue_pos'] if dist(x, y, pit) < OBJECTIVE_RADIUS)
            red_near = sum(1 for x, y in s['red_pos'] if dist(x, y, pit) < OBJECTIVE_RADIUS)

            # Position differential (positive = blue advantage)
            row[f'pos_{w}'] = blue_near - red_near
            row[f'gold_{w}'] = s['gold_diff']
            row[f'blue_players_{w}'] = blue_near
            row[f'red_players_{w}'] = red_near
            row[f'total_players_{w}'] = blue_near + red_near

            # Avg distance to pit
            blue_dists = [dist(x, y, pit) for x, y in s['blue_pos']]
            red_dists = [dist(x, y, pit) for x, y in s['red_pos']]
            row[f'blue_avg_dist_{w}'] = np.mean(blue_dists) if blue_dists else 0
            row[f'red_avg_dist_{w}'] = np.mean(red_dists) if red_dists else 0

        if any(f'pos_{w}' in row for w in windows):
            all_objectives.append(row)

print(f'\nFound {len(all_objectives)} contested objectives')
df = pd.DataFrame(all_objectives)
print('\nBy type:')
print(df['type'].value_counts())

# ============================================================================
# ANALYSIS 1: Position vs Gold Coefficients (Contested Only)
# ============================================================================
print('\n' + '='*60)
print('ANALYSIS 1: Position vs Gold Over Time (Contested Only)')
print('='*60)

def run_coef_analysis(data, title, filename):
    """Run logistic regression and plot coefficients."""
    coefs = []
    for w in windows:
        pc, gc = f'pos_{w}', f'gold_{w}'
        if pc not in data.columns:
            continue
        v = data[[pc, gc, 'blue_took']].dropna()
        if len(v) < 20:
            continue
        X = v[[pc, gc]].values
        y = v['blue_took'].values
        X_s = StandardScaler().fit_transform(X)
        m = LogisticRegression(max_iter=1000).fit(X_s, y)
        coefs.append({'sec': w, 'pos': m.coef_[0][0], 'gold': m.coef_[0][1], 'n': len(v)})

    if not coefs:
        print(f'  Not enough data for {title}')
        return None

    cdf = pd.DataFrame(coefs)
    print(f'\n{title}:')
    print(cdf.to_string(index=False))

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(cdf['sec'], cdf['pos'], 'b-o', lw=2, ms=8, label='Position')
    ax.plot(cdf['sec'], cdf['gold'], 'g-s', lw=2, ms=8, label='Gold')
    ax.axhline(0, color='gray', ls='--', alpha=0.5)
    ax.set_xlabel('Seconds Before Objective', fontsize=12)
    ax.set_ylabel('Standardized Coefficient', fontsize=12)
    ax.set_title(f'{title}\n(n={len(data)} contested objectives)', fontsize=14)
    ax.invert_xaxis()
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(filename, dpi=150)
    plt.close()
    return cdf

# Overall contested
all_coefs = run_coef_analysis(df, 'All Contested Objectives', 'contested_all.png')

# By objective type
for obj_type in ['baron', 'dragon_late', 'herald', 'dragon_early']:
    subset = df[df['type'] == obj_type]
    if len(subset) >= 30:
        run_coef_analysis(subset, f'Contested {obj_type.upper()}', f'contested_{obj_type}.png')

# High-stakes: Baron + Dragon Late
high_stakes = df[df['type'].isin(['baron', 'dragon_late'])]
run_coef_analysis(high_stakes, 'Contested HIGH-STAKES (Baron + Late Dragon)', 'contested_high_stakes.png')

# ============================================================================
# ANALYSIS 2: Gold Deficit Stratification
# ============================================================================
print('\n' + '='*60)
print('ANALYSIS 2: Does the 20s Rule Hold When Behind?')
print('='*60)

if 'taker_gold_state' in df.columns:
    for state in ['ahead', 'even', 'behind']:
        subset = df[df['taker_gold_state'] == state]
        if len(subset) >= 20:
            run_coef_analysis(subset, f'Taker was {state.upper()} in gold', f'contested_gold_{state}.png')

# ============================================================================
# ANALYSIS 3: Team Coordination - Optimal Players at Objective
# ============================================================================
print('\n' + '='*60)
print('ANALYSIS 3: Team Coordination (Optimal Players at Objective)')
print('='*60)

# At 20 seconds before (the critical window)
if 'total_players_20' in df.columns and 'blue_players_20' in df.columns:
    coord_df = df[['type', 'blue_took', 'blue_players_20', 'red_players_20', 'total_players_20', 'fight_kd']].dropna()

    # Win rate by number of players committed (for taker)
    coord_df['taker_players'] = coord_df.apply(
        lambda r: r['blue_players_20'] if r['blue_took'] else r['red_players_20'], axis=1
    )

    print('\nObjective success rate by # of taker\'s players nearby at 20s:')
    for n in range(6):
        subset = coord_df[coord_df['taker_players'] == n]
        if len(subset) >= 5:
            # Fight outcome (positive fight_kd means blue won more kills)
            avg_kd = subset['fight_kd'].mean()
            print(f'  {n} players: n={len(subset)}, avg fight K/D diff: {avg_kd:+.2f}')

    # Visualize
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Left: Player count distribution
    ax = axes[0]
    coord_df['taker_players'].hist(bins=range(7), ax=ax, edgecolor='black', alpha=0.7)
    ax.set_xlabel('Players Near Pit at 20s')
    ax.set_ylabel('Count')
    ax.set_title('Distribution of Taker\'s Players at Objective')
    ax.set_xticks(range(6))

    # Right: Fight outcome by player count
    ax = axes[1]
    player_counts = range(6)
    outcomes = []
    sizes = []
    for n in player_counts:
        subset = coord_df[coord_df['taker_players'] == n]
        if len(subset) >= 3:
            outcomes.append(subset['fight_kd'].mean())
            sizes.append(len(subset))
        else:
            outcomes.append(np.nan)
            sizes.append(0)

    bars = ax.bar(player_counts, outcomes, color=['red' if o < 0 else 'green' for o in outcomes], alpha=0.7, edgecolor='black')
    ax.axhline(0, color='gray', ls='--')
    ax.set_xlabel('Taker\'s Players Near Pit at 20s')
    ax.set_ylabel('Avg Fight Kill Differential')
    ax.set_title('Fight Outcome by Team Commitment')
    ax.set_xticks(player_counts)

    # Add sample sizes
    for i, (o, s) in enumerate(zip(outcomes, sizes)):
        if s > 0 and not np.isnan(o):
            ax.annotate(f'n={s}', (i, o), ha='center', va='bottom' if o > 0 else 'top', fontsize=9)

    plt.tight_layout()
    plt.savefig('contested_coordination.png', dpi=150)
    plt.close()
    print('\nSaved: contested_coordination.png')

# ============================================================================
# ANALYSIS 4: Temporal Trajectories
# ============================================================================
print('\n' + '='*60)
print('ANALYSIS 4: Temporal Trajectories (How Teams Approach)')
print('='*60)

# Track average distance to pit over time for winning vs losing team
if 'blue_avg_dist_120' in df.columns:
    traj_windows = [w for w in windows if f'blue_avg_dist_{w}' in df.columns]

    # For high-stakes objectives
    hs = df[df['type'].isin(['baron', 'dragon_late'])].copy()

    if len(hs) >= 20:
        fig, ax = plt.subplots(figsize=(10, 6))

        # Taker's approach vs Non-taker's approach
        taker_dists = []
        nontaker_dists = []

        for w in traj_windows:
            taker_d = []
            nontaker_d = []
            for _, row in hs.iterrows():
                if row['blue_took']:
                    if f'blue_avg_dist_{w}' in row and not pd.isna(row[f'blue_avg_dist_{w}']):
                        taker_d.append(row[f'blue_avg_dist_{w}'])
                    if f'red_avg_dist_{w}' in row and not pd.isna(row[f'red_avg_dist_{w}']):
                        nontaker_d.append(row[f'red_avg_dist_{w}'])
                else:
                    if f'red_avg_dist_{w}' in row and not pd.isna(row[f'red_avg_dist_{w}']):
                        taker_d.append(row[f'red_avg_dist_{w}'])
                    if f'blue_avg_dist_{w}' in row and not pd.isna(row[f'blue_avg_dist_{w}']):
                        nontaker_d.append(row[f'blue_avg_dist_{w}'])

            taker_dists.append(np.mean(taker_d) if taker_d else np.nan)
            nontaker_dists.append(np.mean(nontaker_d) if nontaker_d else np.nan)

        ax.plot(traj_windows, taker_dists, 'g-o', lw=2, ms=8, label='Team that took objective')
        ax.plot(traj_windows, nontaker_dists, 'r-s', lw=2, ms=8, label='Team that lost objective')
        ax.set_xlabel('Seconds Before Objective', fontsize=12)
        ax.set_ylabel('Average Distance to Pit', fontsize=12)
        ax.set_title('Approach Trajectories: Winners vs Losers\n(High-Stakes Contested Objectives)', fontsize=14)
        ax.invert_xaxis()
        ax.legend(fontsize=11)
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig('contested_trajectories.png', dpi=150)
        plt.close()
        print('Saved: contested_trajectories.png')

# ============================================================================
# ANALYSIS 5: Fight Outcome Prediction
# ============================================================================
print('\n' + '='*60)
print('ANALYSIS 5: Predicting Fight Outcomes')
print('='*60)

# Can we predict who wins the objective based on positioning?
feature_cols = [c for c in df.columns if any(c.startswith(p) for p in ['pos_', 'gold_', 'blue_players_', 'red_players_'])]
feature_cols_20 = [c for c in feature_cols if '_20' in c or '_25' in c or '_30' in c]

if feature_cols_20:
    pred_df = df[feature_cols_20 + ['blue_took']].dropna()
    if len(pred_df) >= 50:
        X = pred_df[feature_cols_20].values
        y = pred_df['blue_took'].values

        # Random Forest for feature importance
        rf = RandomForestClassifier(n_estimators=100, random_state=42, max_depth=5)
        rf.fit(X, y)

        print(f'\nRandom Forest accuracy (predicting who takes objective): {rf.score(X, y):.1%}')
        print('\nFeature importance (20-30s window):')
        for feat, imp in sorted(zip(feature_cols_20, rf.feature_importances_), key=lambda x: -x[1])[:10]:
            print(f'  {feat}: {imp:.3f}')

# ============================================================================
# ANALYSIS 6: Comparison - Contested vs All (Original Analysis)
# ============================================================================
print('\n' + '='*60)
print('ANALYSIS 6: How Different is Contested vs All Objectives?')
print('='*60)

# Load original baron_atakhan results if available
try:
    orig = pd.read_csv('preobjective_baron_atakhan.csv')
    contested_hs = run_coef_analysis(high_stakes, 'High-Stakes Contested', 'temp.png')

    if contested_hs is not None and len(orig) > 0:
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))

        # Position comparison
        ax = axes[0]
        ax.plot(orig['sec'], orig['pos'], 'b--o', lw=2, ms=6, alpha=0.6, label='All objectives')
        ax.plot(contested_hs['sec'], contested_hs['pos'], 'b-o', lw=2, ms=8, label='Contested only')
        ax.axhline(0, color='gray', ls='--', alpha=0.5)
        ax.set_xlabel('Seconds Before Objective')
        ax.set_ylabel('Position Coefficient')
        ax.set_title('Position Importance: All vs Contested')
        ax.invert_xaxis()
        ax.legend()
        ax.grid(True, alpha=0.3)

        # Gold comparison
        ax = axes[1]
        ax.plot(orig['sec'], orig['gold'], 'g--s', lw=2, ms=6, alpha=0.6, label='All objectives')
        ax.plot(contested_hs['sec'], contested_hs['gold'], 'g-s', lw=2, ms=8, label='Contested only')
        ax.axhline(0, color='gray', ls='--', alpha=0.5)
        ax.set_xlabel('Seconds Before Objective')
        ax.set_ylabel('Gold Coefficient')
        ax.set_title('Gold Importance: All vs Contested')
        ax.invert_xaxis()
        ax.legend()
        ax.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig('contested_vs_all_comparison.png', dpi=150)
        plt.close()
        print('Saved: contested_vs_all_comparison.png')

        import os
        if os.path.exists('temp.png'):
            os.remove('temp.png')
except:
    print('  Could not load original analysis for comparison')

# Save full dataframe
df.to_csv('contested_objectives_data.csv', index=False)
print('\n' + '='*60)
print('COMPLETE!')
print('='*60)
print('\nOutput files:')
print('  - contested_all.png: All contested objectives')
print('  - contested_high_stakes.png: Baron + Late Dragon contested')
print('  - contested_baron.png, contested_dragon_late.png, etc.')
print('  - contested_gold_ahead/even/behind.png: Gold stratification')
print('  - contested_coordination.png: Team player analysis')
print('  - contested_trajectories.png: Approach patterns')
print('  - contested_vs_all_comparison.png: Contested vs all objectives')
print('  - contested_objectives_data.csv: Raw data')
