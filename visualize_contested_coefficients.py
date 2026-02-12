"""
Visualize Position vs Gold Coefficients for CONTESTED Objectives
================================================================
Clean visualization comparing how position and gold importance changes
over the 120s -> 5s window before contested objectives.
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
DRAGON_PIT = (9866, 4414)
BARON_PIT = (5007, 10471)
CONTEST_RADIUS = 2000
CONTEST_TIME = 15000
OBJECTIVE_RADIUS = 3000

def dist(x, y, pit):
    return ((x - pit[0])**2 + (y - pit[1])**2) ** 0.5

def get_pit(obj_type):
    if obj_type in ['baron', 'atakhan', 'herald']:
        return BARON_PIT
    return DRAGON_PIT

windows = [120, 90, 60, 45, 30, 25, 20, 15, 10, 5]

print("Loading contested objectives...", flush=True)
files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} files...', flush=True)

all_objectives = []

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0:
        print(f'  {fi+1}/{len(files)}...', flush=True)

    states = {}
    objectives = []
    kills = []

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
                    states[gt] = {
                        'gold_diff': blue_gold - red_gold,
                        'blue_pos': blue_pos,
                        'red_pos': red_pos
                    }

            if schema == 'epic_monster_kill':
                mt = e.get('monsterType', '').lower()
                obj_type = None
                if 'baron' in mt:
                    obj_type = 'baron'
                elif 'atakhan' in mt:
                    obj_type = 'atakhan'
                elif 'dragon' in mt:
                    obj_type = 'dragon_late' if gt >= 20*60*1000 else 'dragon_early'
                elif 'herald' in mt:
                    obj_type = 'herald'

                if obj_type:
                    objectives.append({
                        'type': obj_type,
                        'time': gt,
                        'blue_took': e.get('killerTeamID') == 100,
                        'pit': get_pit(obj_type)
                    })

            if schema == 'champion_kill':
                pos = e.get('position', {})
                kills.append({
                    'time': gt,
                    'x': pos.get('x', 0),
                    'y': pos.get('z', 0)
                })

    # Process objectives
    for obj in objectives:
        pit = obj['pit']

        # Check if contested
        contested = False
        for kill in kills:
            time_diff = kill['time'] - obj['time']
            if -CONTEST_TIME <= time_diff <= CONTEST_TIME:
                if dist(kill['x'], kill['y'], pit) <= CONTEST_RADIUS:
                    contested = True
                    break

        if not contested:
            continue

        row = {
            'type': obj['type'],
            'blue_took': 1 if obj['blue_took'] else 0
        }

        for w in windows:
            target = obj['time'] - w * 1000
            if target < 0 or not states:
                continue

            closest = min(states.keys(), key=lambda t: abs(t - target))
            if abs(closest - target) > 15000:
                continue

            s = states[closest]
            blue_near = sum(1 for x, y in s['blue_pos'] if dist(x, y, pit) < OBJECTIVE_RADIUS)
            red_near = sum(1 for x, y in s['red_pos'] if dist(x, y, pit) < OBJECTIVE_RADIUS)

            row[f'pos_{w}'] = blue_near - red_near
            row[f'gold_{w}'] = s['gold_diff']

        if any(f'pos_{w}' in row for w in windows):
            all_objectives.append(row)

print(f'\nFound {len(all_objectives)} contested objectives')
df = pd.DataFrame(all_objectives)
print('\nBy type:')
print(df['type'].value_counts())

# Function to compute coefficients
def compute_coefficients(data, label):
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
        coefs.append({
            'sec': w,
            'pos': m.coef_[0][0],
            'gold': m.coef_[0][1],
            'n': len(v),
            'label': label
        })
    return pd.DataFrame(coefs)

# Compute for different subsets
print('\nComputing coefficients...', flush=True)

all_coefs = compute_coefficients(df, 'All Contested')
baron_coefs = compute_coefficients(df[df['type'] == 'baron'], 'Baron')
dragon_late_coefs = compute_coefficients(df[df['type'] == 'dragon_late'], 'Dragon Late')
high_stakes = df[df['type'].isin(['baron', 'dragon_late'])]
high_stakes_coefs = compute_coefficients(high_stakes, 'High Stakes (Baron + Dragon Late)')

# Print tables
print('\n' + '='*70)
print('COEFFICIENTS TABLE')
print('='*70)

for name, cdf in [('All Contested', all_coefs),
                   ('Baron Only', baron_coefs),
                   ('Dragon Late Only', dragon_late_coefs),
                   ('High Stakes', high_stakes_coefs)]:
    if len(cdf) > 0:
        print(f'\n{name}:')
        print(cdf[['sec', 'pos', 'gold', 'n']].to_string(index=False))

# Create visualization
print('\nGenerating visualizations...', flush=True)

fig, axes = plt.subplots(2, 2, figsize=(14, 12))

# Plot 1: All Contested
ax = axes[0, 0]
if len(all_coefs) > 0:
    ax.plot(all_coefs['sec'], all_coefs['pos'], 'b-o', lw=2, ms=8, label='Position')
    ax.plot(all_coefs['sec'], all_coefs['gold'], 'g-s', lw=2, ms=8, label='Gold')
    ax.axhline(0, color='gray', ls='--', alpha=0.5)
    ax.set_xlabel('Seconds Before Objective', fontsize=11)
    ax.set_ylabel('Standardized Coefficient', fontsize=11)
    ax.set_title(f'ALL CONTESTED OBJECTIVES (n={len(df)})', fontsize=12, fontweight='bold')
    ax.invert_xaxis()
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)

# Plot 2: Baron Only
ax = axes[0, 1]
if len(baron_coefs) > 0:
    ax.plot(baron_coefs['sec'], baron_coefs['pos'], 'b-o', lw=2, ms=8, label='Position')
    ax.plot(baron_coefs['sec'], baron_coefs['gold'], 'g-s', lw=2, ms=8, label='Gold')
    ax.axhline(0, color='gray', ls='--', alpha=0.5)
    ax.set_xlabel('Seconds Before Objective', fontsize=11)
    ax.set_ylabel('Standardized Coefficient', fontsize=11)
    n_baron = len(df[df['type'] == 'baron'])
    ax.set_title(f'CONTESTED BARON ONLY (n={n_baron})', fontsize=12, fontweight='bold')
    ax.invert_xaxis()
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)

    # Highlight that gold is near zero
    ax.fill_between(baron_coefs['sec'], -0.1, 0.1, alpha=0.2, color='green', label='Gold ≈ 0 zone')

# Plot 3: Dragon Late Only
ax = axes[1, 0]
if len(dragon_late_coefs) > 0:
    ax.plot(dragon_late_coefs['sec'], dragon_late_coefs['pos'], 'b-o', lw=2, ms=8, label='Position')
    ax.plot(dragon_late_coefs['sec'], dragon_late_coefs['gold'], 'g-s', lw=2, ms=8, label='Gold')
    ax.axhline(0, color='gray', ls='--', alpha=0.5)
    ax.set_xlabel('Seconds Before Objective', fontsize=11)
    ax.set_ylabel('Standardized Coefficient', fontsize=11)
    n_dragon = len(df[df['type'] == 'dragon_late'])
    ax.set_title(f'CONTESTED DRAGON LATE (n={n_dragon})', fontsize=12, fontweight='bold')
    ax.invert_xaxis()
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)

# Plot 4: High Stakes Combined
ax = axes[1, 1]
if len(high_stakes_coefs) > 0:
    ax.plot(high_stakes_coefs['sec'], high_stakes_coefs['pos'], 'b-o', lw=2, ms=8, label='Position')
    ax.plot(high_stakes_coefs['sec'], high_stakes_coefs['gold'], 'g-s', lw=2, ms=8, label='Gold')
    ax.axhline(0, color='gray', ls='--', alpha=0.5)
    ax.set_xlabel('Seconds Before Objective', fontsize=11)
    ax.set_ylabel('Standardized Coefficient', fontsize=11)
    ax.set_title(f'HIGH STAKES: Baron + Dragon Late (n={len(high_stakes)})', fontsize=12, fontweight='bold')
    ax.invert_xaxis()
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)

    # Add annotation for crossover point
    pos_vals = high_stakes_coefs['pos'].values
    gold_vals = high_stakes_coefs['gold'].values
    secs = high_stakes_coefs['sec'].values

    # Find where position exceeds gold
    for i in range(len(secs)-1, -1, -1):
        if pos_vals[i] > gold_vals[i]:
            ax.annotate(f'Position > Gold\nat ~{secs[i]}s',
                       xy=(secs[i], pos_vals[i]),
                       xytext=(secs[i]+20, pos_vals[i]+0.3),
                       fontsize=9, ha='center',
                       arrowprops=dict(arrowstyle='->', color='blue', alpha=0.7))
            break

plt.tight_layout()
plt.savefig('contested_coefficients_grid.png', dpi=150)
plt.close()
print('Saved: contested_coefficients_grid.png')

# Create single focused plot for high stakes
fig, ax = plt.subplots(figsize=(12, 7))

if len(high_stakes_coefs) > 0:
    ax.plot(high_stakes_coefs['sec'], high_stakes_coefs['pos'], 'b-o', lw=3, ms=10, label='Position (players near pit)')
    ax.plot(high_stakes_coefs['sec'], high_stakes_coefs['gold'], 'g-s', lw=3, ms=10, label='Gold Difference')
    ax.axhline(0, color='gray', ls='--', alpha=0.5)

    # Fill area between
    ax.fill_between(high_stakes_coefs['sec'],
                    high_stakes_coefs['pos'],
                    high_stakes_coefs['gold'],
                    alpha=0.2, color='blue',
                    where=high_stakes_coefs['pos'] > high_stakes_coefs['gold'],
                    label='Position Advantage')

    ax.set_xlabel('Seconds Before Objective', fontsize=14)
    ax.set_ylabel('Standardized Coefficient (Importance)', fontsize=14)
    ax.set_title('CONTESTED HIGH-STAKES OBJECTIVES\nPosition vs Gold Importance Over Time',
                 fontsize=16, fontweight='bold')
    ax.invert_xaxis()
    ax.legend(fontsize=12, loc='upper left')
    ax.grid(True, alpha=0.3)

    # Add key insight annotation
    ax.text(80, max(high_stakes_coefs['pos'])*0.8,
            'Key Finding:\nFor contested objectives,\nposition dominates gold\nin the final 45 seconds',
            fontsize=11, bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

plt.tight_layout()
plt.savefig('contested_coefficients_main.png', dpi=150)
plt.close()
print('Saved: contested_coefficients_main.png')

# Create Baron-specific plot highlighting gold ≈ 0
if len(baron_coefs) > 0:
    fig, ax = plt.subplots(figsize=(12, 7))

    ax.plot(baron_coefs['sec'], baron_coefs['pos'], 'b-o', lw=3, ms=10, label='Position')
    ax.plot(baron_coefs['sec'], baron_coefs['gold'], 'g-s', lw=3, ms=10, label='Gold')
    ax.axhline(0, color='gray', ls='--', alpha=0.5, lw=2)

    # Highlight gold ≈ 0 zone
    ax.axhspan(-0.15, 0.15, alpha=0.15, color='green')

    ax.set_xlabel('Seconds Before Objective', fontsize=14)
    ax.set_ylabel('Standardized Coefficient', fontsize=14)
    ax.set_title('CONTESTED BARON: Gold Coefficient ≈ ZERO\nOnly Position Matters!',
                 fontsize=16, fontweight='bold', color='darkblue')
    ax.invert_xaxis()
    ax.legend(fontsize=12)
    ax.grid(True, alpha=0.3)

    # Annotation
    ax.annotate('Gold stays near zero!\nPosition is everything.',
               xy=(30, baron_coefs[baron_coefs['sec']==30]['gold'].values[0] if 30 in baron_coefs['sec'].values else 0),
               xytext=(60, 0.5),
               fontsize=12, fontweight='bold', color='green',
               arrowprops=dict(arrowstyle='->', color='green', lw=2))

    plt.tight_layout()
    plt.savefig('contested_baron_gold_zero.png', dpi=150)
    plt.close()
    print('Saved: contested_baron_gold_zero.png')

# Save data
all_coefs.to_csv('contested_coefficients_all.csv', index=False)
if len(baron_coefs) > 0:
    baron_coefs.to_csv('contested_coefficients_baron.csv', index=False)
if len(high_stakes_coefs) > 0:
    high_stakes_coefs.to_csv('contested_coefficients_high_stakes.csv', index=False)

print('\n' + '='*70)
print('COMPLETE!')
print('='*70)
print('\nOutput files:')
print('  - contested_coefficients_grid.png: 4-panel comparison')
print('  - contested_coefficients_main.png: High-stakes focused')
print('  - contested_baron_gold_zero.png: Baron showing gold ≈ 0')
print('  - contested_coefficients_*.csv: Data files')
