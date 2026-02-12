"""
Visualize Baron Flip Setups on Map
==================================
Key Question: Where IS the ahead team at 30-45 seconds before a flip happens?
They have time to get there, so what are they doing?

This script extracts actual x,y positions and visualizes them on a map representation.
"""

import pandas as pd
import numpy as np
import json, glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
from sklearn.cluster import KMeans
from collections import defaultdict

# LoL Map Constants (Summoner's Rift coordinates)
MAP_MIN = 0
MAP_MAX = 15000  # Approximate map size

# Key locations
BARON_PIT = (5007, 10471)
DRAGON_PIT = (9866, 4414)
BLUE_BASE = (500, 500)
RED_BASE = (14500, 14500)

# Lane approximate centers
TOP_LANE = [(1000, 14000), (2000, 13000), (3000, 12000), (4000, 11000), (5000, 10000)]
MID_LANE = [(2500, 2500), (5000, 5000), (7500, 7500), (10000, 10000), (12500, 12500)]
BOT_LANE = [(14000, 1000), (13000, 2000), (12000, 3000), (11000, 4000), (10000, 5000)]

# Map zones for classification
def get_map_zone(x, y):
    """Classify position into a map zone"""
    # Baron area
    if ((x - BARON_PIT[0])**2 + (y - BARON_PIT[1])**2)**0.5 < 3000:
        return 'Baron'
    # Dragon area
    if ((x - DRAGON_PIT[0])**2 + (y - DRAGON_PIT[1])**2)**0.5 < 3000:
        return 'Dragon'
    # Top side jungle (above mid, left of center)
    if y > 7500 and x < 7500:
        if y > 12000:
            return 'Top Lane'
        return 'Top Jungle'
    # Bot side jungle (below mid, right of center)
    if y < 7500 and x > 7500:
        if y < 3000:
            return 'Bot Lane'
        return 'Bot Jungle'
    # Mid lane corridor
    if abs(x - y) < 2000:
        return 'Mid Lane'
    # Blue side
    if x < 5000 and y < 5000:
        return 'Blue Base'
    # Red side
    if x > 10000 and y > 10000:
        return 'Red Base'
    # Neutral zones
    if y > 7500:
        return 'Top Side'
    return 'Bot Side'

def dist(x, y, pit):
    return ((x - pit[0])**2 + (y - pit[1])**2) ** 0.5

print("="*70)
print("BARON FLIP SETUP VISUALIZATION - WHERE IS THE AHEAD TEAM?")
print("="*70)
print()

# Load all games and extract Baron flip data with full positions
files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} files...', flush=True)

CONTEST_RADIUS = 2000
CONTEST_TIME = 15000
OBJECTIVE_RADIUS = 3000

all_baron_setups = []

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0:
        print(f'  {fi+1}/{len(files)}...', flush=True)

    states = {}
    barons = []
    kills = []
    winner = None

    try:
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
                            blue_pos.append((x, z, pid))  # Include player ID
                        elif 6 <= pid <= 10:
                            red_gold += g
                            red_pos.append((x, z, pid))

                    if blue_pos and red_pos:
                        states[gt] = {
                            'gold_diff': blue_gold - red_gold,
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
                    pos = e.get('position', {})
                    kills.append({
                        'time': gt,
                        'x': pos.get('x', 0),
                        'y': pos.get('z', 0),
                    })

                if schema == 'game_end':
                    winner = 1 if e.get('winningTeam') == 100 else 0
    except PermissionError:
        continue

    if not states or winner is None:
        continue

    # Analyze each Baron with full position data
    for baron in barons:
        # Check if contested
        contested = False
        for kill in kills:
            if abs(kill['time'] - baron['time']) <= CONTEST_TIME:
                if dist(kill['x'], kill['y'], BARON_PIT) <= CONTEST_RADIUS:
                    contested = True
                    break

        if not contested:
            continue

        # Get state at 30 seconds before Baron
        target = baron['time'] - 30000
        closest = min(states.keys(), key=lambda t: abs(t - target)) if states else None
        if closest is None or abs(closest - target) > 10000:
            continue

        s = states[closest]
        gold_diff = s['gold_diff']

        # Only analyze when there's significant gold difference (2k+)
        if abs(gold_diff) < 2000:
            continue

        # Determine ahead/behind team
        if gold_diff > 0:
            ahead_team = 'blue'
            ahead_pos = s['blue_pos']
            behind_pos = s['red_pos']
        else:
            ahead_team = 'red'
            ahead_pos = s['red_pos']
            behind_pos = s['blue_pos']

        # Did the behind team flip?
        if ahead_team == 'blue':
            is_flip = not baron['blue_took']
        else:
            is_flip = baron['blue_took']

        # Count players near pit
        ahead_near = sum(1 for x, y, _ in ahead_pos if dist(x, y, BARON_PIT) < OBJECTIVE_RADIUS)
        behind_near = sum(1 for x, y, _ in behind_pos if dist(x, y, BARON_PIT) < OBJECTIVE_RADIUS)

        # Classify zones for each player
        ahead_zones = [get_map_zone(x, y) for x, y, _ in ahead_pos]
        behind_zones = [get_map_zone(x, y) for x, y, _ in behind_pos]

        all_baron_setups.append({
            'is_flip': is_flip,
            'gold_diff': abs(gold_diff),
            'ahead_team': ahead_team,
            'ahead_near': ahead_near,
            'behind_near': behind_near,
            'ahead_positions': [(x, y) for x, y, _ in ahead_pos],
            'behind_positions': [(x, y) for x, y, _ in behind_pos],
            'ahead_zones': ahead_zones,
            'behind_zones': behind_zones,
            'game_time': baron['time'] / 60000,
            'file': fp
        })

print(f"\nCollected {len(all_baron_setups)} contested Barons with 2k+ gold diff")

# Separate flips and no-flips
flips = [s for s in all_baron_setups if s['is_flip']]
no_flips = [s for s in all_baron_setups if not s['is_flip']]

print(f"Flips: {len(flips)}, No-Flips: {len(no_flips)}")

# =============================================================================
# ANALYZE WHERE THE AHEAD TEAM IS
# =============================================================================
print('\n' + '='*70)
print('WHERE IS THE AHEAD TEAM AT -30s?')
print('='*70)

def count_zones(setups, key='ahead_zones'):
    zone_counts = defaultdict(int)
    for s in setups:
        for zone in s[key]:
            zone_counts[zone] += 1
    total = sum(zone_counts.values())
    return {k: (v, v/total*100) for k, v in sorted(zone_counts.items(), key=lambda x: -x[1])}

print("\nAHEAD TEAM POSITIONS WHEN FLIP HAPPENS:")
flip_zones = count_zones(flips, 'ahead_zones')
for zone, (count, pct) in flip_zones.items():
    print(f"  {zone:<15}: {count:>3} ({pct:>5.1f}%)")

print("\nAHEAD TEAM POSITIONS WHEN NO FLIP:")
no_flip_zones = count_zones(no_flips, 'ahead_zones')
for zone, (count, pct) in no_flip_zones.items():
    print(f"  {zone:<15}: {count:>3} ({pct:>5.1f}%)")

print("\n--- KEY DIFFERENCE ---")
print(f"{'Zone':<15} {'Flip %':>10} {'No-Flip %':>12} {'Diff':>10}")
print("-" * 50)
all_zones = set(flip_zones.keys()) | set(no_flip_zones.keys())
for zone in sorted(all_zones):
    flip_pct = flip_zones.get(zone, (0, 0))[1]
    no_flip_pct = no_flip_zones.get(zone, (0, 0))[1]
    diff = flip_pct - no_flip_pct
    if abs(diff) > 3:  # Show significant differences
        print(f"{zone:<15} {flip_pct:>9.1f}% {no_flip_pct:>11.1f}% {diff:>+9.1f}%")

# =============================================================================
# VISUALIZATION
# =============================================================================
print('\n' + '='*70)
print('GENERATING MAP VISUALIZATIONS')
print('='*70)

fig = plt.figure(figsize=(20, 16))

# Helper function to draw the map
def draw_map(ax, title):
    ax.set_xlim(0, 15000)
    ax.set_ylim(0, 15000)
    ax.set_aspect('equal')
    ax.set_facecolor('#2b3e2b')  # Dark green background

    # Draw bases
    ax.add_patch(Rectangle((0, 0), 3000, 3000, color='#1a4a8a', alpha=0.3, label='Blue Base'))
    ax.add_patch(Rectangle((12000, 12000), 3000, 3000, color='#8a1a1a', alpha=0.3, label='Red Base'))

    # Draw Baron pit
    baron_circle = Circle(BARON_PIT, OBJECTIVE_RADIUS, color='purple', alpha=0.3)
    ax.add_patch(baron_circle)
    ax.plot(*BARON_PIT, 'p', color='purple', markersize=15, label='Baron')
    ax.text(BARON_PIT[0], BARON_PIT[1]+500, 'BARON', ha='center', fontsize=10, color='white', fontweight='bold')

    # Draw Dragon pit
    dragon_circle = Circle(DRAGON_PIT, 2000, color='orange', alpha=0.2)
    ax.add_patch(dragon_circle)
    ax.plot(*DRAGON_PIT, 'D', color='orange', markersize=12, label='Dragon')

    # Draw lanes (rough approximation)
    lane_color = '#444444'
    # Top lane
    ax.plot([500, 1000, 3000, 4500], [14500, 14000, 12000, 10500], color=lane_color, lw=10, alpha=0.4)
    # Bot lane
    ax.plot([14500, 14000, 12000, 10500], [500, 1000, 3000, 4500], color=lane_color, lw=10, alpha=0.4)
    # Mid lane
    ax.plot([1500, 7500, 13500], [1500, 7500, 13500], color=lane_color, lw=10, alpha=0.4)

    ax.set_title(title, fontsize=14, fontweight='bold', color='white')
    ax.set_xlabel('X Position', color='white')
    ax.set_ylabel('Y Position', color='white')
    ax.tick_params(colors='white')

# Plot 1: All flip cases - ahead team positions
ax1 = fig.add_subplot(2, 2, 1)
draw_map(ax1, f'FLIP CASES (n={len(flips)}): Ahead Team at -30s')

ahead_x_flip = []
ahead_y_flip = []
for s in flips:
    for x, y in s['ahead_positions']:
        ahead_x_flip.append(x)
        ahead_y_flip.append(y)

if ahead_x_flip:
    ax1.scatter(ahead_x_flip, ahead_y_flip, c='yellow', s=60, alpha=0.6, edgecolors='black', label='Ahead Team')

# Plot 2: All no-flip cases - ahead team positions
ax2 = fig.add_subplot(2, 2, 2)
draw_map(ax2, f'NO-FLIP CASES (n={len(no_flips)}): Ahead Team at -30s')

ahead_x_no = []
ahead_y_no = []
for s in no_flips:
    for x, y in s['ahead_positions']:
        ahead_x_no.append(x)
        ahead_y_no.append(y)

if ahead_x_no:
    ax2.scatter(ahead_x_no, ahead_y_no, c='cyan', s=60, alpha=0.6, edgecolors='black', label='Ahead Team')

# Plot 3: Density comparison - heatmap style
ax3 = fig.add_subplot(2, 2, 3)
ax3.set_title('DENSITY DIFFERENCE: Where Ahead Team IS vs ISN\'T', fontsize=14, fontweight='bold')

if ahead_x_flip and ahead_x_no:
    # Create 2D histograms
    bins = np.linspace(0, 15000, 30)

    flip_hist, xedges, yedges = np.histogram2d(ahead_x_flip, ahead_y_flip, bins=bins)
    noflip_hist, _, _ = np.histogram2d(ahead_x_no, ahead_y_no, bins=bins)

    # Normalize
    flip_hist = flip_hist / len(flips) if len(flips) > 0 else flip_hist
    noflip_hist = noflip_hist / len(no_flips) if len(no_flips) > 0 else noflip_hist

    # Difference: positive = more in no-flip (defended), negative = fewer in flip (left open)
    diff_hist = noflip_hist - flip_hist

    im = ax3.imshow(diff_hist.T, origin='lower', extent=[0, 15000, 0, 15000],
                     cmap='RdBu', vmin=-0.3, vmax=0.3, aspect='auto')
    plt.colorbar(im, ax=ax3, label='Density Diff (NoFlip - Flip)')

    # Mark Baron
    ax3.plot(*BARON_PIT, 'p', color='purple', markersize=20)
    ax3.text(BARON_PIT[0], BARON_PIT[1]+800, 'BARON', ha='center', fontsize=12, color='black', fontweight='bold')

    ax3.set_xlabel('X Position')
    ax3.set_ylabel('Y Position')

    # Add annotation
    ax3.text(7500, 1000, 'RED = Ahead team present here in no-flip\nBLUE = Ahead team absent here in flip',
             ha='center', fontsize=10, style='italic',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))

# Plot 4: Summary statistics
ax4 = fig.add_subplot(2, 2, 4)
ax4.axis('off')

# Calculate average distances
flip_avg_dist = np.mean([dist(x, y, BARON_PIT) for s in flips for x, y in s['ahead_positions']]) if flips else 0
noflip_avg_dist = np.mean([dist(x, y, BARON_PIT) for s in no_flips for x, y in s['ahead_positions']]) if no_flips else 0

# Calculate percent at Baron
flip_at_baron = sum(1 for s in flips for x, y in s['ahead_positions'] if dist(x, y, BARON_PIT) < 3000)
flip_total = sum(len(s['ahead_positions']) for s in flips)
flip_pct_baron = flip_at_baron / flip_total * 100 if flip_total > 0 else 0

noflip_at_baron = sum(1 for s in no_flips for x, y in s['ahead_positions'] if dist(x, y, BARON_PIT) < 3000)
noflip_total = sum(len(s['ahead_positions']) for s in no_flips)
noflip_pct_baron = noflip_at_baron / noflip_total * 100 if noflip_total > 0 else 0

summary_text = f"""
KEY FINDINGS: WHERE IS THE AHEAD TEAM?
{'='*50}

WHEN FLIPS HAPPEN (n={len(flips)}):
  - Avg distance from Baron: {flip_avg_dist:.0f} units
  - % of players at Baron: {flip_pct_baron:.1f}%
  - Players near Baron avg: {np.mean([s['ahead_near'] for s in flips]):.1f}

WHEN NO FLIP (n={len(no_flips)}):
  - Avg distance from Baron: {noflip_avg_dist:.0f} units
  - % of players at Baron: {noflip_pct_baron:.1f}%
  - Players near Baron avg: {np.mean([s['ahead_near'] for s in no_flips]):.1f}

THE STORY:
{'='*50}
The ahead team averages {noflip_avg_dist - flip_avg_dist:.0f} units FURTHER
from Baron when they get flipped.

They have {noflip_pct_baron - flip_pct_baron:.1f}% FEWER players at Baron.

WHAT ARE THEY DOING INSTEAD?
{'='*50}
Top zones where ahead team is during FLIPS:
"""

# Add top zones for flips
for i, (zone, (count, pct)) in enumerate(list(flip_zones.items())[:5]):
    summary_text += f"  {i+1}. {zone}: {pct:.1f}%\n"

summary_text += f"""
INTERPRETATION:
{'='*50}
45-30 seconds IS enough time to rotate to Baron.
The ahead team is choosing NOT to be there because:
- Split pushing for pressure
- Farming jungle camps
- Over-confident / greedy
- Poor vision / communication

>>> FLIPS ARE PUNISHMENT FOR GREED <<<
"""

ax4.text(0.05, 0.95, summary_text, transform=ax4.transAxes,
        fontsize=11, verticalalignment='top', fontfamily='monospace',
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))

plt.tight_layout()
plt.savefig('baron_flip_map_positions.png', dpi=150, facecolor='#1a1a1a', edgecolor='none')
plt.close()
print('\nSaved: baron_flip_map_positions.png')

# =============================================================================
# CLUSTERING SETUPS
# =============================================================================
print('\n' + '='*70)
print('CLUSTERING AHEAD TEAM SETUPS')
print('='*70)

# Create feature vectors for clustering
# Features: [avg_x, avg_y, spread, players_near_baron, players_bot_side]
def setup_features(setup):
    positions = setup['ahead_positions']
    xs = [x for x, y in positions]
    ys = [y for x, y in positions]

    avg_x = np.mean(xs)
    avg_y = np.mean(ys)
    spread = np.std(xs) + np.std(ys)
    near_baron = sum(1 for x, y in positions if dist(x, y, BARON_PIT) < 3000)
    bot_side = sum(1 for x, y in positions if y < 7500)

    return [avg_x / 15000, avg_y / 15000, spread / 10000, near_baron / 5, bot_side / 5]

if len(flips) >= 5:
    flip_features = np.array([setup_features(s) for s in flips])

    # Cluster
    n_clusters = min(4, len(flips))
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    flip_clusters = kmeans.fit_predict(flip_features)

    print(f"\nClustered {len(flips)} flip setups into {n_clusters} patterns:")

    for c in range(n_clusters):
        cluster_setups = [flips[i] for i in range(len(flips)) if flip_clusters[i] == c]
        print(f"\n--- CLUSTER {c+1} ({len(cluster_setups)} cases) ---")

        # Average positions
        all_positions = [pos for s in cluster_setups for pos in s['ahead_positions']]
        avg_x = np.mean([x for x, y in all_positions])
        avg_y = np.mean([y for x, y in all_positions])

        print(f"  Avg position: ({avg_x:.0f}, {avg_y:.0f})")
        print(f"  Avg players near Baron: {np.mean([s['ahead_near'] for s in cluster_setups]):.1f}")

        # Zone breakdown
        zone_counts = defaultdict(int)
        for s in cluster_setups:
            for zone in s['ahead_zones']:
                zone_counts[zone] += 1

        print("  Top zones:")
        for zone, count in sorted(zone_counts.items(), key=lambda x: -x[1])[:3]:
            print(f"    - {zone}: {count}")

    # Visualize clusters
    fig, axes = plt.subplots(2, 2, figsize=(16, 16))

    colors = ['red', 'blue', 'green', 'orange']

    for c in range(n_clusters):
        ax = axes[c // 2, c % 2]
        draw_map(ax, f'Flip Pattern {c+1}')

        cluster_setups = [flips[i] for i in range(len(flips)) if flip_clusters[i] == c]

        for s in cluster_setups:
            for x, y in s['ahead_positions']:
                ax.scatter(x, y, c=colors[c], s=80, alpha=0.5, edgecolors='white')

        # Add cluster description
        all_positions = [pos for s in cluster_setups for pos in s['ahead_positions']]
        avg_near = np.mean([s['ahead_near'] for s in cluster_setups])

        ax.text(7500, 500, f'n={len(cluster_setups)}, avg near baron={avg_near:.1f}',
                ha='center', fontsize=12, color='white',
                bbox=dict(boxstyle='round', facecolor='black', alpha=0.7))

    plt.tight_layout()
    plt.savefig('baron_flip_clusters.png', dpi=150, facecolor='#1a1a1a')
    plt.close()
    print('\nSaved: baron_flip_clusters.png')

print('\n' + '='*70)
print('ANALYSIS COMPLETE!')
print('='*70)
