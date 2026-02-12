"""
T1 Baron Analysis: How Does T1 Do Baron Compared to Other Teams?
================================================================
Compare T1's Baron setup patterns, success rates, and positioning to other LCK teams.
"""

import pandas as pd
import numpy as np
import json, glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from collections import defaultdict

# Constants
BARON_PIT = (5007, 10471)
CONTEST_RADIUS = 2000
CONTEST_TIME = 15000
OBJECTIVE_RADIUS = 3000

def dist(x, y, pit):
    return ((x - pit[0])**2 + (y - pit[1])**2) ** 0.5

def get_team_from_players(player_list):
    """Extract team abbreviation from player names"""
    if not player_list:
        return None
    # Get first player's display name
    for player in player_list:
        name = player.get('displayName', '') or player.get('summonerName', '')
        if name:
            # Team prefix is before the space
            parts = name.split()
            if len(parts) >= 2:
                return parts[0].upper()
    return None

print("="*70)
print("T1 BARON ANALYSIS: T1 vs OTHER LCK TEAMS")
print("="*70)
print()

files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} files...', flush=True)

# Collect Baron data with team info
all_barons = []

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0:
        print(f'  {fi+1}/{len(files)}...', flush=True)

    states = {}
    barons = []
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

                # Get team names from champ select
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

    if not states or winner is None or blue_team is None:
        continue

    # Analyze each Baron
    for baron in barons:
        # Check if contested
        contested = False
        for kill in kills:
            if abs(kill['time'] - baron['time']) <= CONTEST_TIME:
                if dist(kill['x'], kill['y'], BARON_PIT) <= CONTEST_RADIUS:
                    contested = True
                    break

        # Get state at 30 seconds before Baron
        target = baron['time'] - 30000
        closest = min(states.keys(), key=lambda t: abs(t - target)) if states else None
        if closest is None or abs(closest - target) > 10000:
            continue

        s = states[closest]
        gold_diff = s['gold_diff']

        # Calculate positioning metrics
        blue_dists = [dist(x, y, BARON_PIT) for x, y in s['blue_pos']]
        red_dists = [dist(x, y, BARON_PIT) for x, y in s['red_pos']]

        blue_near = sum(1 for d in blue_dists if d < OBJECTIVE_RADIUS)
        red_near = sum(1 for d in red_dists if d < OBJECTIVE_RADIUS)

        # Determine which team took and their stats
        if baron['blue_took']:
            taker_team = blue_team
            defender_team = red_team
            taker_near = blue_near
            defender_near = red_near
            taker_avg_dist = np.mean(blue_dists)
            defender_avg_dist = np.mean(red_dists)
            taker_ahead = gold_diff > 0
        else:
            taker_team = red_team
            defender_team = blue_team
            taker_near = red_near
            defender_near = blue_near
            taker_avg_dist = np.mean(red_dists)
            defender_avg_dist = np.mean(blue_dists)
            taker_ahead = gold_diff < 0

        all_barons.append({
            'blue_team': blue_team,
            'red_team': red_team,
            'taker_team': taker_team,
            'defender_team': defender_team,
            'contested': contested,
            'gold_diff': gold_diff,
            'taker_near': taker_near,
            'defender_near': defender_near,
            'taker_avg_dist': taker_avg_dist,
            'defender_avg_dist': defender_avg_dist,
            'taker_ahead': taker_ahead,
            'game_time': baron['time'] / 60000,
            'winner': winner,
            'blue_took': baron['blue_took'],
            'file': fp
        })

print(f'\nCollected {len(all_barons)} Baron events with team info')

df = pd.DataFrame(all_barons)

# Get all unique teams
all_teams = set(df['taker_team'].unique()) | set(df['defender_team'].unique())
all_teams = [t for t in all_teams if t is not None]
print(f"Teams found: {sorted(all_teams)}")

# =============================================================================
# OVERALL TEAM BARON STATS
# =============================================================================
print('\n' + '='*70)
print('BARON STATS BY TEAM')
print('='*70)

team_stats = []

for team in sorted(all_teams):
    # Games where team took Baron
    took = df[df['taker_team'] == team]
    # Games where team defended Baron
    defended = df[df['defender_team'] == team]
    # Contested Barons taken
    contested_took = took[took['contested'] == True]
    # Contested Barons defended
    contested_defended = defended[defended['contested'] == True]

    if len(took) == 0 and len(defended) == 0:
        continue

    # Win rate when taking Baron
    baron_win_rate = took[took['winner'] == took['blue_took'].astype(int)].shape[0] / len(took) if len(took) > 0 else 0

    stats = {
        'team': team,
        'barons_taken': len(took),
        'barons_contested': len(contested_took),
        'contested_defend': len(contested_defended),
        'avg_players_near': took['taker_near'].mean() if len(took) > 0 else 0,
        'avg_dist': took['taker_avg_dist'].mean() if len(took) > 0 else 0,
        'baron_win_rate': baron_win_rate,
        'pct_taken_ahead': (took['taker_ahead'].sum() / len(took) * 100) if len(took) > 0 else 0,
    }
    team_stats.append(stats)

team_df = pd.DataFrame(team_stats)
team_df = team_df.sort_values('barons_taken', ascending=False)

print(f"\n{'Team':<8} {'Taken':>6} {'Contest':>8} {'Near':>6} {'AvgDist':>8} {'WinRate':>8} {'%Ahead':>8}")
print("-" * 60)
for _, row in team_df.iterrows():
    print(f"{row['team']:<8} {row['barons_taken']:>6} {row['barons_contested']:>8} {row['avg_players_near']:>6.1f} {row['avg_dist']:>8.0f} {row['baron_win_rate']*100:>7.1f}% {row['pct_taken_ahead']:>7.1f}%")

# =============================================================================
# T1 DEEP DIVE
# =============================================================================
print('\n' + '='*70)
print('T1 DEEP DIVE')
print('='*70)

t1_barons = df[df['taker_team'] == 'T1']
other_barons = df[df['taker_team'] != 'T1']

if len(t1_barons) > 0:
    print(f"\nT1 Baron Takes: {len(t1_barons)}")
    print(f"Other Teams Baron Takes: {len(other_barons)}")

    print("\n--- T1 vs OTHER TEAMS ---")
    metrics = [
        ('Avg players near pit', 'taker_near'),
        ('Avg distance from pit', 'taker_avg_dist'),
        ('% taken when ahead', 'taker_ahead'),
    ]

    print(f"\n{'Metric':<30} {'T1':>12} {'Others':>12} {'Diff':>12}")
    print("-" * 70)
    for name, col in metrics:
        t1_val = t1_barons[col].mean()
        other_val = other_barons[col].mean()
        if col == 'taker_ahead':
            t1_val *= 100
            other_val *= 100
            diff = t1_val - other_val
            print(f"{name:<30} {t1_val:>11.1f}% {other_val:>11.1f}% {diff:>+11.1f}%")
        else:
            diff = t1_val - other_val
            print(f"{name:<30} {t1_val:>12.1f} {other_val:>12.1f} {diff:>+12.1f}")

    # T1 contested Baron analysis
    t1_contested = df[(df['taker_team'] == 'T1') | (df['defender_team'] == 'T1')]
    t1_contested = t1_contested[t1_contested['contested'] == True]

    print(f"\n--- T1 CONTESTED BARONS ---")
    if len(t1_contested) > 0:
        t1_took_contested = t1_contested[t1_contested['taker_team'] == 'T1']
        t1_lost_contested = t1_contested[t1_contested['defender_team'] == 'T1']

        print(f"Total contested Barons involving T1: {len(t1_contested)}")
        print(f"T1 took contested Baron: {len(t1_took_contested)} ({len(t1_took_contested)/len(t1_contested)*100:.1f}%)")
        print(f"T1 lost contested Baron: {len(t1_lost_contested)} ({len(t1_lost_contested)/len(t1_contested)*100:.1f}%)")

        if len(t1_took_contested) > 0:
            print(f"\nWhen T1 takes contested Baron:")
            print(f"  Avg players near: {t1_took_contested['taker_near'].mean():.1f}")
            print(f"  Avg distance: {t1_took_contested['taker_avg_dist'].mean():.0f}")

# =============================================================================
# CONTESTED BARON SUCCESS BY TEAM
# =============================================================================
print('\n' + '='*70)
print('CONTESTED BARON SUCCESS RATE BY TEAM')
print('='*70)

contested_df = df[df['contested'] == True]

print(f"\n{'Team':<8} {'Took':>6} {'Lost':>6} {'Rate':>8} {'Near(Take)':>12} {'Near(Lose)':>12}")
print("-" * 60)

for team in sorted(all_teams):
    took = contested_df[contested_df['taker_team'] == team]
    lost = contested_df[contested_df['defender_team'] == team]

    total = len(took) + len(lost)
    if total < 3:
        continue

    rate = len(took) / total * 100
    near_take = took['taker_near'].mean() if len(took) > 0 else 0
    near_lose = lost['defender_near'].mean() if len(lost) > 0 else 0

    marker = " <-- T1" if team == 'T1' else ""
    print(f"{team:<8} {len(took):>6} {len(lost):>6} {rate:>7.1f}% {near_take:>12.1f} {near_lose:>12.1f}{marker}")

# =============================================================================
# T1 POSITIONING PATTERNS
# =============================================================================
print('\n' + '='*70)
print('T1 POSITIONING PATTERNS AT BARON')
print('='*70)

# Compare T1's setup to top teams
top_teams = ['T1', 'GEN', 'HLE', 'DK', 'KT']

print("\n--- BARON SETUP COMPARISON (TOP TEAMS) ---")
print(f"\n{'Team':<8} {'Players Near':>14} {'Avg Distance':>14} {'Setup Spread':>14}")
print("-" * 56)

for team in top_teams:
    team_took = df[df['taker_team'] == team]
    if len(team_took) >= 3:
        near = team_took['taker_near'].mean()
        dist_val = team_took['taker_avg_dist'].mean()
        spread = team_took['taker_near'].std()
        print(f"{team:<8} {near:>14.2f} {dist_val:>14.0f} {spread:>14.2f}")

# =============================================================================
# VISUALIZATION
# =============================================================================
print('\n' + '='*70)
print('GENERATING VISUALIZATIONS')
print('='*70)

fig, axes = plt.subplots(2, 2, figsize=(14, 12))

# Plot 1: Baron takes by team
ax = axes[0, 0]
team_df_sorted = team_df.head(10)
colors = ['gold' if t == 'T1' else 'steelblue' for t in team_df_sorted['team']]
ax.barh(team_df_sorted['team'], team_df_sorted['barons_taken'], color=colors, edgecolor='black')
ax.set_xlabel('Barons Taken', fontsize=12)
ax.set_title('Baron Takes by Team', fontsize=14, fontweight='bold')
ax.invert_yaxis()

# Plot 2: Players near pit comparison
ax = axes[0, 1]
teams_to_compare = ['T1', 'GEN', 'HLE', 'DK', 'KT', 'DRX', 'BRO', 'NS']
near_vals = []
for team in teams_to_compare:
    team_took = df[df['taker_team'] == team]
    near_vals.append(team_took['taker_near'].mean() if len(team_took) > 0 else 0)

colors = ['gold' if t == 'T1' else 'steelblue' for t in teams_to_compare]
ax.bar(teams_to_compare, near_vals, color=colors, edgecolor='black')
ax.set_ylabel('Avg Players Near Baron', fontsize=12)
ax.set_title('Baron Setup: Players Near Pit', fontsize=14, fontweight='bold')
ax.axhline(np.mean(near_vals), color='red', linestyle='--', label='Average')
ax.legend()

# Plot 3: Contested Baron success rate
ax = axes[1, 0]
contest_rates = []
for team in teams_to_compare:
    took = contested_df[contested_df['taker_team'] == team]
    lost = contested_df[contested_df['defender_team'] == team]
    total = len(took) + len(lost)
    rate = len(took) / total * 100 if total > 0 else 0
    contest_rates.append(rate)

colors = ['gold' if t == 'T1' else 'steelblue' for t in teams_to_compare]
ax.bar(teams_to_compare, contest_rates, color=colors, edgecolor='black')
ax.set_ylabel('Win Rate (%)', fontsize=12)
ax.set_title('Contested Baron Win Rate', fontsize=14, fontweight='bold')
ax.axhline(50, color='gray', linestyle='--', alpha=0.5)

# Plot 4: T1 Summary
ax = axes[1, 1]
ax.axis('off')

if len(t1_barons) > 0:
    t1_near = t1_barons['taker_near'].mean()
    t1_dist = t1_barons['taker_avg_dist'].mean()
    t1_ahead_pct = t1_barons['taker_ahead'].mean() * 100
    other_near = other_barons['taker_near'].mean()
    other_dist = other_barons['taker_avg_dist'].mean()

    summary_text = f"""
T1 BARON ANALYSIS SUMMARY
{'='*50}

BARON VOLUME:
  T1 Barons Taken: {len(t1_barons)}
  T1 Contested: {len(t1_barons[t1_barons['contested']==True])}

POSITIONING (T1 vs Other Teams):
  Players Near Pit:  T1 {t1_near:.1f} vs Others {other_near:.1f}
  Avg Distance:      T1 {t1_dist:.0f} vs Others {other_dist:.0f}

KEY INSIGHTS:
{'='*50}
"""

    if t1_near > other_near:
        summary_text += f"  - T1 commits MORE players to Baron (+{t1_near - other_near:.1f})\n"
    else:
        summary_text += f"  - T1 commits FEWER players to Baron ({t1_near - other_near:.1f})\n"

    if t1_dist < other_dist:
        summary_text += f"  - T1 sets up CLOSER to Baron ({other_dist - t1_dist:.0f} units closer)\n"
    else:
        summary_text += f"  - T1 sets up FURTHER from Baron (+{t1_dist - other_dist:.0f} units)\n"

    summary_text += f"\n  - T1 takes Baron when ahead: {t1_ahead_pct:.1f}% of the time"

    ax.text(0.05, 0.95, summary_text, transform=ax.transAxes,
            fontsize=11, verticalalignment='top', fontfamily='monospace',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))

plt.tight_layout()
plt.savefig('t1_baron_analysis.png', dpi=150)
plt.close()
print('\nSaved: t1_baron_analysis.png')

# Save data
df.to_csv('team_baron_data.csv', index=False)
print('Saved: team_baron_data.csv')

print('\n' + '='*70)
print('ANALYSIS COMPLETE!')
print('='*70)
