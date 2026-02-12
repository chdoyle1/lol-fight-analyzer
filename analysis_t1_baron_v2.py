"""
T1 Baron Analysis V2: Good Outcomes at Baron
=============================================
Good outcome = Baron secured + survived OR won teamfight (3+ kill advantage)
Bad outcome = Baron but wiped, or lost fight without Baron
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
CONTEST_RADIUS = 3000  # Wider radius to capture fight
CONTEST_TIME = 20000   # 20 seconds window for teamfight
OBJECTIVE_RADIUS = 3000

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

print("="*70)
print("T1 BARON ANALYSIS V2: GOOD OUTCOMES")
print("="*70)
print()
print("DEFINITION OF 'GOOD OUTCOME':")
print("  - Baron secured AND kill diff > -3 (didn't get wiped)")
print("  - OR kill diff >= +3 (won teamfight decisively)")
print()

files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} files...', flush=True)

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

                # Track ALL kills with location
                if schema == 'champion_kill':
                    pos = e.get('position', {})
                    killer_id = e.get('killerID', 0)
                    kills.append({
                        'time': gt,
                        'x': pos.get('x', 0),
                        'y': pos.get('z', 0),
                        'blue_kill': 1 <= killer_id <= 5  # Blue team got the kill
                    })

                if schema == 'game_end':
                    winner = 1 if e.get('winningTeam') == 100 else 0
    except PermissionError:
        continue

    if not states or winner is None or blue_team is None:
        continue

    # Analyze each Baron with teamfight outcomes
    for baron in barons:
        # Count kills near Baron within time window
        blue_kills_near = 0
        red_kills_near = 0

        for kill in kills:
            # Within time window (20s before to 10s after Baron)
            if baron['time'] - CONTEST_TIME <= kill['time'] <= baron['time'] + 10000:
                # Within distance of Baron pit
                if dist(kill['x'], kill['y'], BARON_PIT) <= CONTEST_RADIUS:
                    if kill['blue_kill']:
                        blue_kills_near += 1
                    else:
                        red_kills_near += 1

        # Determine if contested (any kills near)
        contested = (blue_kills_near + red_kills_near) >= 1

        # Get positioning at 30s before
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

        # Kill differential from blue's perspective
        kill_diff_blue = blue_kills_near - red_kills_near

        # GOOD OUTCOME DEFINITION:
        # For Blue: (took Baron AND kill_diff > -3) OR (kill_diff >= 3)
        # For Red: (took Baron AND kill_diff < 3) OR (kill_diff <= -3)

        blue_got_baron = baron['blue_took']

        # Blue's good outcome
        blue_good = (blue_got_baron and kill_diff_blue > -3) or (kill_diff_blue >= 3)
        # Red's good outcome
        red_good = (not blue_got_baron and kill_diff_blue < 3) or (kill_diff_blue <= -3)

        all_barons.append({
            'blue_team': blue_team,
            'red_team': red_team,
            'contested': contested,
            'gold_diff': gold_diff,
            'blue_near': blue_near,
            'red_near': red_near,
            'blue_took': blue_got_baron,
            'blue_kills': blue_kills_near,
            'red_kills': red_kills_near,
            'kill_diff': kill_diff_blue,
            'blue_good_outcome': blue_good,
            'red_good_outcome': red_good,
            'game_time': baron['time'] / 60000,
            'winner': winner,
            'file': fp
        })

print(f'\nCollected {len(all_barons)} Baron events')

df = pd.DataFrame(all_barons)
contested_df = df[df['contested'] == True]

print(f"Contested Barons (with kills nearby): {len(contested_df)}")

# Get all teams
all_teams = set(df['blue_team'].unique()) | set(df['red_team'].unique())
all_teams = [t for t in all_teams if t is not None]

# =============================================================================
# GOOD OUTCOME RATE BY TEAM
# =============================================================================
print('\n' + '='*70)
print('GOOD OUTCOME RATE BY TEAM (Contested Barons Only)')
print('='*70)

team_outcomes = []

for team in sorted(all_teams):
    # When team is blue side
    blue_side = contested_df[contested_df['blue_team'] == team]
    # When team is red side
    red_side = contested_df[contested_df['red_team'] == team]

    # Good outcomes
    blue_good = blue_side['blue_good_outcome'].sum()
    red_good = red_side['red_good_outcome'].sum()

    total_contested = len(blue_side) + len(red_side)
    total_good = blue_good + red_good

    if total_contested < 3:
        continue

    # Baron secure rate
    baron_secured = blue_side['blue_took'].sum() + (len(red_side) - red_side['blue_took'].sum())

    # Fight win rate (3+ kill diff)
    fight_wins_blue = (blue_side['kill_diff'] >= 3).sum()
    fight_wins_red = (red_side['kill_diff'] <= -3).sum()
    fight_wins = fight_wins_blue + fight_wins_red

    # Baron but wiped (got Baron but kill_diff <= -3)
    baron_but_wiped_blue = ((blue_side['blue_took'] == True) & (blue_side['kill_diff'] <= -3)).sum()
    baron_but_wiped_red = ((red_side['blue_took'] == False) & (red_side['kill_diff'] >= 3)).sum()
    baron_but_wiped = baron_but_wiped_blue + baron_but_wiped_red

    team_outcomes.append({
        'team': team,
        'contested': total_contested,
        'good_outcomes': total_good,
        'good_rate': total_good / total_contested * 100,
        'baron_secured': baron_secured,
        'baron_rate': baron_secured / total_contested * 100,
        'fight_wins': fight_wins,
        'fight_rate': fight_wins / total_contested * 100,
        'baron_but_wiped': baron_but_wiped,
    })

outcome_df = pd.DataFrame(team_outcomes)
outcome_df = outcome_df.sort_values('good_rate', ascending=False)

print(f"\n{'Team':<8} {'Contested':>10} {'Good':>6} {'Rate':>8} {'Baron':>7} {'Fights':>7} {'Wiped':>7}")
print("-" * 65)
for _, row in outcome_df.iterrows():
    marker = " <-- T1" if row['team'] == 'T1' else ""
    print(f"{row['team']:<8} {row['contested']:>10} {row['good_outcomes']:>6} {row['good_rate']:>7.1f}% {row['baron_secured']:>7} {row['fight_wins']:>7} {row['baron_but_wiped']:>7}{marker}")

# =============================================================================
# T1 DETAILED BREAKDOWN
# =============================================================================
print('\n' + '='*70)
print('T1 DETAILED BREAKDOWN')
print('='*70)

t1_blue = contested_df[contested_df['blue_team'] == 'T1']
t1_red = contested_df[contested_df['red_team'] == 'T1']

print(f"\nT1 contested Baron situations: {len(t1_blue) + len(t1_red)}")
print(f"  As Blue side: {len(t1_blue)}")
print(f"  As Red side: {len(t1_red)}")

# Detailed outcomes for T1
print("\n--- T1 OUTCOME BREAKDOWN ---")

# When T1 is blue
t1_baron_good = ((t1_blue['blue_took'] == True) & (t1_blue['kill_diff'] > -3)).sum()
t1_baron_bad = ((t1_blue['blue_took'] == True) & (t1_blue['kill_diff'] <= -3)).sum()
t1_no_baron_fight_win = ((t1_blue['blue_took'] == False) & (t1_blue['kill_diff'] >= 3)).sum()
t1_no_baron_fight_loss = ((t1_blue['blue_took'] == False) & (t1_blue['kill_diff'] < 3)).sum()

# When T1 is red
t1_baron_good += ((t1_red['blue_took'] == False) & (t1_red['kill_diff'] < 3)).sum()
t1_baron_bad += ((t1_red['blue_took'] == False) & (t1_red['kill_diff'] >= 3)).sum()
t1_no_baron_fight_win += ((t1_red['blue_took'] == True) & (t1_red['kill_diff'] <= -3)).sum()
t1_no_baron_fight_loss += ((t1_red['blue_took'] == True) & (t1_red['kill_diff'] > -3)).sum()

total_t1 = len(t1_blue) + len(t1_red)

print(f"\n  Baron + Survived (GOOD):     {t1_baron_good:>3} ({t1_baron_good/total_t1*100:.1f}%)")
print(f"  Baron but Wiped (BAD):       {t1_baron_bad:>3} ({t1_baron_bad/total_t1*100:.1f}%)")
print(f"  No Baron + Won Fight (GOOD): {t1_no_baron_fight_win:>3} ({t1_no_baron_fight_win/total_t1*100:.1f}%)")
print(f"  No Baron + Lost Fight (BAD): {t1_no_baron_fight_loss:>3} ({t1_no_baron_fight_loss/total_t1*100:.1f}%)")
print(f"  ----------------------------------------")
print(f"  TOTAL GOOD OUTCOMES:         {t1_baron_good + t1_no_baron_fight_win:>3} ({(t1_baron_good + t1_no_baron_fight_win)/total_t1*100:.1f}%)")
print(f"  TOTAL BAD OUTCOMES:          {t1_baron_bad + t1_no_baron_fight_loss:>3} ({(t1_baron_bad + t1_no_baron_fight_loss)/total_t1*100:.1f}%)")

# =============================================================================
# COMPARE TOP TEAMS
# =============================================================================
print('\n' + '='*70)
print('TOP TEAMS COMPARISON: GOOD OUTCOME RATE')
print('='*70)

top_teams = ['T1', 'GEN', 'HLE', 'DK', 'KT', 'DRX', 'BRO']
comparison_data = []

for team in top_teams:
    row = outcome_df[outcome_df['team'] == team]
    if len(row) > 0:
        row = row.iloc[0]
        comparison_data.append({
            'team': team,
            'good_rate': row['good_rate'],
            'contested': row['contested'],
            'baron_rate': row['baron_rate'],
        })

if comparison_data:
    comp_df = pd.DataFrame(comparison_data)
    comp_df = comp_df.sort_values('good_rate', ascending=False)

    print(f"\n{'Rank':<6} {'Team':<8} {'Good Rate':>12} {'Baron Rate':>12} {'Sample':>8}")
    print("-" * 50)
    for i, (_, row) in enumerate(comp_df.iterrows(), 1):
        marker = " ***" if row['team'] == 'T1' else ""
        print(f"{i:<6} {row['team']:<8} {row['good_rate']:>11.1f}% {row['baron_rate']:>11.1f}% {row['contested']:>8}{marker}")

# =============================================================================
# POSITIONING AND OUTCOME CORRELATION
# =============================================================================
print('\n' + '='*70)
print('POSITIONING vs GOOD OUTCOME')
print('='*70)

# For all contested Barons, compare positioning in good vs bad outcomes
# Combine blue and red perspectives
all_team_data = []

for _, row in contested_df.iterrows():
    # Blue team perspective
    all_team_data.append({
        'team': row['blue_team'],
        'near_pit': row['blue_near'],
        'good_outcome': row['blue_good_outcome'],
        'got_baron': row['blue_took'],
        'kill_diff': row['kill_diff']
    })
    # Red team perspective
    all_team_data.append({
        'team': row['red_team'],
        'near_pit': row['red_near'],
        'good_outcome': row['red_good_outcome'],
        'got_baron': not row['blue_took'],
        'kill_diff': -row['kill_diff']
    })

team_df = pd.DataFrame(all_team_data)

good_outcomes = team_df[team_df['good_outcome'] == True]
bad_outcomes = team_df[team_df['good_outcome'] == False]

print(f"\nGood outcomes (n={len(good_outcomes)}):")
print(f"  Avg players near pit: {good_outcomes['near_pit'].mean():.2f}")
print(f"  Avg kill diff: {good_outcomes['kill_diff'].mean():.2f}")

print(f"\nBad outcomes (n={len(bad_outcomes)}):")
print(f"  Avg players near pit: {bad_outcomes['near_pit'].mean():.2f}")
print(f"  Avg kill diff: {bad_outcomes['kill_diff'].mean():.2f}")

print(f"\n>>> Teams with MORE players near pit have {'better' if good_outcomes['near_pit'].mean() > bad_outcomes['near_pit'].mean() else 'worse'} outcomes")

# =============================================================================
# VISUALIZATION
# =============================================================================
print('\n' + '='*70)
print('GENERATING VISUALIZATIONS')
print('='*70)

fig, axes = plt.subplots(2, 2, figsize=(14, 12))

# Plot 1: Good outcome rate by team
ax = axes[0, 0]
plot_df = outcome_df.head(10)
colors = ['gold' if t == 'T1' else 'steelblue' for t in plot_df['team']]
bars = ax.barh(plot_df['team'], plot_df['good_rate'], color=colors, edgecolor='black')
ax.axvline(50, color='red', linestyle='--', alpha=0.5, label='50%')
ax.set_xlabel('Good Outcome Rate (%)', fontsize=12)
ax.set_title('Good Outcome Rate at Contested Baron', fontsize=14, fontweight='bold')
ax.invert_yaxis()
ax.legend()

# Add value labels
for bar, val in zip(bars, plot_df['good_rate']):
    ax.text(val + 1, bar.get_y() + bar.get_height()/2, f'{val:.1f}%',
            va='center', fontsize=10)

# Plot 2: Breakdown - Baron vs Fight Wins
ax = axes[0, 1]
if len(comparison_data) > 0:
    teams = [d['team'] for d in comparison_data]
    baron_rates = [d['baron_rate'] for d in comparison_data]
    good_rates = [d['good_rate'] for d in comparison_data]

    x = np.arange(len(teams))
    width = 0.35

    colors1 = ['gold' if t == 'T1' else 'steelblue' for t in teams]
    colors2 = ['orange' if t == 'T1' else 'lightblue' for t in teams]

    ax.bar(x - width/2, baron_rates, width, label='Baron Secure Rate', color=colors1, edgecolor='black')
    ax.bar(x + width/2, good_rates, width, label='Good Outcome Rate', color=colors2, edgecolor='black')
    ax.set_xticks(x)
    ax.set_xticklabels(teams)
    ax.set_ylabel('Rate (%)')
    ax.set_title('Baron Secure vs Good Outcome Rate', fontsize=14, fontweight='bold')
    ax.legend()
    ax.axhline(50, color='gray', linestyle='--', alpha=0.3)

# Plot 3: Players near pit vs outcome
ax = axes[1, 0]
near_bins = [0, 1, 2, 3, 4, 5]
good_by_near = []
n_by_near = []

for i in range(len(near_bins)-1):
    subset = team_df[(team_df['near_pit'] >= near_bins[i]) & (team_df['near_pit'] < near_bins[i+1])]
    if len(subset) > 0:
        good_by_near.append(subset['good_outcome'].mean() * 100)
        n_by_near.append(len(subset))
    else:
        good_by_near.append(0)
        n_by_near.append(0)

labels = ['0', '1', '2', '3', '4+']
ax.bar(labels, good_by_near, color='steelblue', edgecolor='black')
ax.axhline(50, color='red', linestyle='--', alpha=0.5)
ax.set_xlabel('Players Near Baron Pit')
ax.set_ylabel('Good Outcome Rate (%)')
ax.set_title('More Players Near Pit = Better Outcome?', fontsize=14, fontweight='bold')

# Add sample sizes
for i, (rate, n) in enumerate(zip(good_by_near, n_by_near)):
    ax.text(i, rate + 2, f'n={n}', ha='center', fontsize=9)

# Plot 4: T1 Summary
ax = axes[1, 1]
ax.axis('off')

t1_row = outcome_df[outcome_df['team'] == 'T1']
if len(t1_row) > 0:
    t1_row = t1_row.iloc[0]
    t1_rank = outcome_df['team'].tolist().index('T1') + 1 if 'T1' in outcome_df['team'].tolist() else 'N/A'

    summary_text = f"""
T1 BARON ANALYSIS - GOOD OUTCOMES
{'='*50}

DEFINITION:
  Good = Baron + survived OR won fight (3+ kills)
  Bad = Baron but wiped OR lost fight

T1 RESULTS:
  Contested Barons: {t1_row['contested']:.0f}
  Good Outcomes: {t1_row['good_outcomes']:.0f}
  Good Rate: {t1_row['good_rate']:.1f}%

  Baron Secured: {t1_row['baron_secured']:.0f} ({t1_row['baron_rate']:.1f}%)
  Fight Wins (3+): {t1_row['fight_wins']:.0f}
  Baron but Wiped: {t1_row['baron_but_wiped']:.0f}

RANKING: #{t1_rank} in LCK

BREAKDOWN:
  Baron + Survived: {t1_baron_good} ({t1_baron_good/total_t1*100:.1f}%)
  Baron but Wiped: {t1_baron_bad} ({t1_baron_bad/total_t1*100:.1f}%)
  No Baron + Won Fight: {t1_no_baron_fight_win} ({t1_no_baron_fight_win/total_t1*100:.1f}%)
  No Baron + Lost: {t1_no_baron_fight_loss} ({t1_no_baron_fight_loss/total_t1*100:.1f}%)

{'='*50}
"""
    ax.text(0.05, 0.95, summary_text, transform=ax.transAxes,
            fontsize=11, verticalalignment='top', fontfamily='monospace',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))

plt.tight_layout()
plt.savefig('t1_baron_good_outcomes.png', dpi=150)
plt.close()
print('\nSaved: t1_baron_good_outcomes.png')

# Save data
df.to_csv('team_baron_outcomes.csv', index=False)
print('Saved: team_baron_outcomes.csv')

print('\n' + '='*70)
print('ANALYSIS COMPLETE!')
print('='*70)
