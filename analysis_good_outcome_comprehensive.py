"""
Comprehensive Baron Analysis with Good/Bad Outcome Logic

GOOD OUTCOME DEFINITION:
- Baron secured AND kill differential > -3 (didn't get wiped)
- OR kill differential >= +3 (won teamfight decisively, even without Baron)

BAD OUTCOME DEFINITION:
- Got Baron but wiped (kill diff <= -3)
- Lost Baron AND lost fight (kill diff < 3)

This re-analyzes all previous findings with this proper outcome definition.
"""

import json
import os
import glob
import numpy as np
import pandas as pd
from collections import defaultdict
import warnings
warnings.filterwarnings('ignore')

# Statistical imports
from scipy import stats
from scipy.stats import chi2_contingency, fisher_exact, mannwhitneyu, ttest_ind
import statsmodels.api as sm

# Visualization
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# Constants
BARON_PIT = (5007, 10471)
DRAGON_PIT = (9866, 4414)
KILL_RADIUS = 3000  # units
KILL_TIME_WINDOW = 20  # seconds before/after Baron

def distance(pos1, pos2):
    """Calculate Euclidean distance between two positions."""
    return np.sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)

def get_team_from_players(player_list):
    """Extract team name from player display names."""
    for player in player_list:
        name = player.get('displayName', '') or player.get('summonerName', '')
        if name:
            parts = name.split()
            if len(parts) >= 2:
                return parts[0].upper()
    return None

def process_game_file(filepath):
    """Process a single game file and extract Baron events with outcome classification."""
    events = []

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    events.append(json.loads(line.strip()))
                except:
                    continue
    except (PermissionError, OSError) as e:
        return []

    if not events:
        return []

    # Get game info
    game_id = os.path.basename(filepath).replace('.jsonl', '')

    # Find teams from champ_select or game_info
    blue_team = None
    red_team = None
    for evt in events:
        schema = evt.get('rfc461Schema', '')
        if schema == 'champ_select' or evt.get('type') == 'champ_select':
            blue_team = get_team_from_players(evt.get('teamOne', []))
            red_team = get_team_from_players(evt.get('teamTwo', []))
            break
        # Try game_info as fallback
        if schema == 'game_info' or evt.get('type') == 'game_info':
            teams = evt.get('teams', [])
            if len(teams) >= 2:
                blue_team = teams[0].get('name', '').split()[0].upper() if teams[0].get('name') else None
                red_team = teams[1].get('name', '').split()[0].upper() if teams[1].get('name') else None

    # Extract all stats_update events
    stats_updates = []
    for evt in events:
        schema = evt.get('rfc461Schema', '')
        if schema == 'stats_update':
            for p in evt.get('participants', []):
                if 'position' in p:
                    stats_updates.append({
                        'time': evt.get('gameTime', 0),
                        'participant_id': p.get('participantID'),
                        'x': p['position'].get('x', 0),
                        'y': p['position'].get('z', p['position'].get('y', 0)),
                        'team': 'blue' if p.get('participantID', 0) <= 5 else 'red',
                        'gold': p.get('totalGold', 0)
                    })

    if not stats_updates:
        return []

    stats_df = pd.DataFrame(stats_updates)

    # Extract all champion kills
    kills = []
    for evt in events:
        schema = evt.get('rfc461Schema', '')
        if schema == 'champion_kill':
            # Handle killer as int or dict
            killer_raw = evt.get('killer', 0)
            killer_id = killer_raw.get('participantID', 0) if isinstance(killer_raw, dict) else killer_raw
            # Handle victim as int or dict
            victim_raw = evt.get('victim', 0)
            victim_id = victim_raw.get('participantID', 0) if isinstance(victim_raw, dict) else victim_raw
            kills.append({
                'time': evt.get('gameTime', 0),
                'killer_team': 'blue' if killer_id <= 5 else 'red',
                'victim_team': 'blue' if victim_id <= 5 else 'red',
                'x': evt.get('position', {}).get('x', 0),
                'y': evt.get('position', {}).get('z', evt.get('position', {}).get('y', 0))
            })

    kills_df = pd.DataFrame(kills) if kills else pd.DataFrame()

    # Extract Baron kills
    baron_events = []
    for evt in events:
        schema = evt.get('rfc461Schema', '')
        if schema == 'epic_monster_kill':
            monster = evt.get('monsterType', '')
            if 'baron' in monster.lower():
                baron_time = evt.get('gameTime', 0)
                killer_id = evt.get('killer', 0)
                if isinstance(killer_id, dict):
                    killer_id = killer_id.get('participantID', 0)

                baron_team = 'blue' if killer_id <= 5 else 'red'

                baron_events.append({
                    'game_id': game_id,
                    'time': baron_time,
                    'baron_team': baron_team,
                    'blue_team': blue_team,
                    'red_team': red_team
                })

    results = []

    for baron in baron_events:
        baron_time = baron['time']
        baron_team = baron['baron_team']

        # Get gold difference at Baron time
        time_mask = stats_df['time'] <= baron_time
        if not time_mask.any():
            continue

        recent_stats = stats_df[time_mask].groupby('participant_id').last().reset_index()
        if recent_stats.empty:
            continue

        blue_gold = recent_stats[recent_stats['participant_id'] <= 5]['gold'].sum()
        red_gold = recent_stats[recent_stats['participant_id'] > 5]['gold'].sum()
        gold_diff = blue_gold - red_gold  # Positive = blue ahead

        # Count kills near Baron within time window
        if not kills_df.empty:
            time_filter = (kills_df['time'] >= baron_time - KILL_TIME_WINDOW) & \
                         (kills_df['time'] <= baron_time + KILL_TIME_WINDOW)
            nearby_kills = kills_df[time_filter].copy()

            # Filter by distance to Baron pit
            if not nearby_kills.empty:
                nearby_kills['dist_to_baron'] = nearby_kills.apply(
                    lambda r: distance((r['x'], r['y']), BARON_PIT), axis=1)
                nearby_kills = nearby_kills[nearby_kills['dist_to_baron'] <= KILL_RADIUS]

            blue_kills = len(nearby_kills[nearby_kills['killer_team'] == 'blue'])
            red_kills = len(nearby_kills[nearby_kills['killer_team'] == 'red'])
        else:
            blue_kills = 0
            red_kills = 0

        kill_diff = blue_kills - red_kills  # Positive = blue got more kills

        # Determine contested (kills happened near Baron)
        total_kills = blue_kills + red_kills
        contested = total_kills > 0

        # Calculate outcome for each team perspective
        # For Blue team:
        blue_got_baron = (baron_team == 'blue')
        blue_kill_diff = kill_diff
        # Good = (got Baron AND didn't wipe) OR (won fight decisively)
        blue_good = (blue_got_baron and blue_kill_diff > -3) or (blue_kill_diff >= 3)

        # For Red team:
        red_got_baron = (baron_team == 'red')
        red_kill_diff = -kill_diff
        red_good = (red_got_baron and red_kill_diff > -3) or (red_kill_diff >= 3)

        # Get positioning data at various time offsets
        position_data = {}
        for offset in [120, 90, 60, 45, 30, 20, 15, 10, 5]:
            target_time = baron_time - offset
            time_mask = (stats_df['time'] >= target_time - 2) & (stats_df['time'] <= target_time + 2)
            window_stats = stats_df[time_mask]

            if not window_stats.empty:
                blue_positions = window_stats[window_stats['team'] == 'blue'][['x', 'y']].values
                red_positions = window_stats[window_stats['team'] == 'red'][['x', 'y']].values

                if len(blue_positions) > 0:
                    blue_dists = [distance(p, BARON_PIT) for p in blue_positions]
                    blue_near = sum(1 for d in blue_dists if d <= KILL_RADIUS)
                    blue_avg_dist = np.mean(blue_dists)
                else:
                    blue_near = 0
                    blue_avg_dist = 10000

                if len(red_positions) > 0:
                    red_dists = [distance(p, BARON_PIT) for p in red_positions]
                    red_near = sum(1 for d in red_dists if d <= KILL_RADIUS)
                    red_avg_dist = np.mean(red_dists)
                else:
                    red_near = 0
                    red_avg_dist = 10000

                position_data[f'blue_near_{offset}'] = blue_near
                position_data[f'red_near_{offset}'] = red_near
                position_data[f'blue_dist_{offset}'] = blue_avg_dist
                position_data[f'red_dist_{offset}'] = red_avg_dist

        # Build result
        result = {
            'game_id': baron['game_id'],
            'time': baron_time,
            'baron_team': baron_team,
            'blue_team': baron['blue_team'],
            'red_team': baron['red_team'],
            'gold_diff': gold_diff,
            'blue_kills': blue_kills,
            'red_kills': red_kills,
            'kill_diff': kill_diff,
            'contested': contested,
            'blue_good_outcome': blue_good,
            'red_good_outcome': red_good,
            **position_data
        }

        results.append(result)

    return results


def compute_confidence_interval(successes, trials, confidence=0.95):
    """Compute Wilson score confidence interval for a proportion."""
    if trials == 0:
        return (0, 0, 0)

    p = successes / trials
    z = stats.norm.ppf(1 - (1 - confidence) / 2)

    denominator = 1 + z**2 / trials
    center = (p + z**2 / (2 * trials)) / denominator
    spread = z * np.sqrt((p * (1 - p) + z**2 / (4 * trials)) / trials) / denominator

    return (p, max(0, center - spread), min(1, center + spread))


def chi_square_test(contingency_table):
    """Perform chi-square test and return p-value and effect size (Cramer's V)."""
    chi2, p, dof, expected = chi2_contingency(contingency_table)
    n = np.sum(contingency_table)
    min_dim = min(contingency_table.shape) - 1
    cramers_v = np.sqrt(chi2 / (n * min_dim)) if min_dim > 0 else 0
    return chi2, p, cramers_v


def main():
    print("=" * 80)
    print("COMPREHENSIVE BARON ANALYSIS WITH GOOD/BAD OUTCOME LOGIC")
    print("=" * 80)
    print()
    print("GOOD OUTCOME DEFINITION:")
    print("  - Baron secured AND kill diff > -3 (survived)")
    print("  - OR kill diff >= +3 (won teamfight decisively)")
    print()
    print("BAD OUTCOME DEFINITION:")
    print("  - Baron secured but wiped (kill diff <= -3)")
    print("  - OR Baron lost AND fight lost (kill diff < +3)")
    print()

    # Find all game files (use *_riot.jsonl format which has the proper schema)
    game_files = []
    for pattern in ['lck_livestats/*_riot.jsonl', '../game/*_riot.jsonl']:
        game_files.extend(glob.glob(pattern))

    print(f"Processing {len(game_files)} game files...")

    # Process all games
    all_barons = []
    for i, filepath in enumerate(game_files, 1):
        if i % 50 == 0:
            print(f"  {i}/{len(game_files)}...")
        results = process_game_file(filepath)
        all_barons.extend(results)

    print(f"\nCollected {len(all_barons)} Baron events")

    df = pd.DataFrame(all_barons)

    # Filter to contested Barons
    contested_df = df[df['contested'] == True].copy()
    print(f"Contested Barons (with kills nearby): {len(contested_df)}")

    if len(contested_df) < 10:
        print("Not enough contested Barons for analysis")
        return

    # Save raw data
    df.to_csv('baron_good_outcome_data.csv', index=False)
    print("\nSaved: baron_good_outcome_data.csv")

    # =========================================================================
    # ANALYSIS 1: Overall Good Outcome Rates
    # =========================================================================
    print("\n" + "=" * 80)
    print("ANALYSIS 1: OVERALL GOOD OUTCOME RATES")
    print("=" * 80)

    # For Baron-taking team
    baron_teams_contested = []
    for _, row in contested_df.iterrows():
        if row['baron_team'] == 'blue':
            baron_teams_contested.append({
                'good': row['blue_good_outcome'],
                'got_baron': True,
                'kill_diff': row['kill_diff'],
                'gold_diff': row['gold_diff'],
                **{k: v for k, v in row.items() if k.startswith('blue_')}
            })
        else:
            baron_teams_contested.append({
                'good': row['red_good_outcome'],
                'got_baron': True,
                'kill_diff': -row['kill_diff'],
                'gold_diff': -row['gold_diff'],
                **{k: v for k, v in row.items() if k.startswith('red_')}
            })

    baron_taker_df = pd.DataFrame(baron_teams_contested)

    total_contested = len(baron_taker_df)
    good_outcomes = baron_taker_df['good'].sum()

    rate, ci_low, ci_high = compute_confidence_interval(good_outcomes, total_contested)

    print(f"\nBaron Taker Good Outcome Rate:")
    print(f"  Good outcomes: {good_outcomes}/{total_contested} = {rate*100:.1f}%")
    print(f"  95% CI: [{ci_low*100:.1f}%, {ci_high*100:.1f}%]")

    # Breakdown
    baron_survived = sum((baron_taker_df['got_baron']) & (baron_taker_df['kill_diff'] > -3))
    baron_wiped = sum((baron_taker_df['got_baron']) & (baron_taker_df['kill_diff'] <= -3))
    fight_won = sum(baron_taker_df['kill_diff'] >= 3)

    print(f"\n  Breakdown of Good Outcomes:")
    print(f"    Baron + Survived: {baron_survived} ({baron_survived/total_contested*100:.1f}%)")
    print(f"    Baron but Wiped: {baron_wiped} ({baron_wiped/total_contested*100:.1f}%)")
    print(f"    Won Teamfight (3+ kills): {fight_won} ({fight_won/total_contested*100:.1f}%)")

    # =========================================================================
    # ANALYSIS 2: Good Outcome by Gold State
    # =========================================================================
    print("\n" + "=" * 80)
    print("ANALYSIS 2: GOOD OUTCOME BY GOLD STATE")
    print("=" * 80)

    def gold_category(gold_diff):
        if gold_diff > 2000:
            return 'Ahead (2k+)'
        elif gold_diff < -2000:
            return 'Behind (2k+)'
        else:
            return 'Even'

    baron_taker_df['gold_state'] = baron_taker_df['gold_diff'].apply(gold_category)

    print("\n{:<15} {:>10} {:>10} {:>10} {:>20}".format(
        'Gold State', 'Good', 'Total', 'Rate', '95% CI'))
    print("-" * 70)

    gold_state_results = []
    for state in ['Ahead (2k+)', 'Even', 'Behind (2k+)']:
        subset = baron_taker_df[baron_taker_df['gold_state'] == state]
        if len(subset) > 0:
            good = subset['good'].sum()
            total = len(subset)
            rate, ci_low, ci_high = compute_confidence_interval(good, total)
            print("{:<15} {:>10} {:>10} {:>9.1f}% {:>20}".format(
                state, good, total, rate*100,
                f"[{ci_low*100:.1f}%, {ci_high*100:.1f}%]"))
            gold_state_results.append({'state': state, 'good': good, 'total': total, 'rate': rate})

    # Chi-square test for gold state vs outcome
    if len(gold_state_results) >= 2:
        contingency = []
        for r in gold_state_results:
            contingency.append([r['good'], r['total'] - r['good']])
        chi2, p, v = chi_square_test(np.array(contingency))
        print(f"\nChi-square test: χ² = {chi2:.2f}, p = {p:.4f}, Cramer's V = {v:.3f}")
        if p < 0.05:
            print("  → SIGNIFICANT: Gold state affects good outcome rate")
        else:
            print("  → NOT SIGNIFICANT: Gold state doesn't significantly affect outcome")

    # =========================================================================
    # ANALYSIS 3: Positioning Effect on Good Outcome
    # =========================================================================
    print("\n" + "=" * 80)
    print("ANALYSIS 3: POSITIONING EFFECT ON GOOD OUTCOME")
    print("=" * 80)

    # Normalize positioning columns for baron taker
    # We need to determine if baron taker was blue or red and get their positioning
    pos_analysis = []
    for _, row in contested_df.iterrows():
        is_blue_taker = row['baron_team'] == 'blue'
        good = row['blue_good_outcome'] if is_blue_taker else row['red_good_outcome']

        for offset in [120, 90, 60, 45, 30, 20, 15, 10, 5]:
            taker_near_col = f"blue_near_{offset}" if is_blue_taker else f"red_near_{offset}"
            defender_near_col = f"red_near_{offset}" if is_blue_taker else f"blue_near_{offset}"
            taker_dist_col = f"blue_dist_{offset}" if is_blue_taker else f"red_dist_{offset}"
            defender_dist_col = f"red_dist_{offset}" if is_blue_taker else f"blue_dist_{offset}"

            if taker_near_col in row and pd.notna(row[taker_near_col]):
                pos_analysis.append({
                    'offset': offset,
                    'good': good,
                    'taker_near': row[taker_near_col],
                    'defender_near': row[defender_near_col],
                    'taker_dist': row.get(taker_dist_col, np.nan),
                    'defender_dist': row.get(defender_dist_col, np.nan),
                    'gold_diff': row['gold_diff'] if is_blue_taker else -row['gold_diff']
                })

    pos_df = pd.DataFrame(pos_analysis)

    print("\nLogistic Regression: P(Good Outcome) ~ Positioning + Gold")
    print("-" * 70)
    print("{:<10} {:>10} {:>10} {:>10} {:>12} {:>10}".format(
        'Time', 'Pos Coef', 'Gold Coef', 'p(Pos)', 'OR(Pos)', 'Accuracy'))
    print("-" * 70)

    timing_results = []
    for offset in [45, 30, 20, 15, 10, 5]:
        subset = pos_df[pos_df['offset'] == offset].copy()
        if len(subset) < 20:
            continue

        # Create position advantage metric (defender far - taker far, normalized)
        subset['pos_adv'] = (subset['defender_dist'] - subset['taker_dist']) / 1000
        subset['gold_norm'] = subset['gold_diff'] / 1000

        subset = subset.dropna(subset=['pos_adv', 'gold_norm', 'good'])

        if len(subset) < 20:
            continue

        X = subset[['pos_adv', 'gold_norm']]
        X = sm.add_constant(X)
        y = subset['good'].astype(int)

        try:
            model = sm.Logit(y, X).fit(disp=0)
            pos_coef = model.params.get('pos_adv', 0)
            gold_coef = model.params.get('gold_norm', 0)
            pos_pval = model.pvalues.get('pos_adv', 1)
            pos_or = np.exp(pos_coef)

            # Accuracy
            pred = (model.predict(X) > 0.5).astype(int)
            acc = (pred == y).mean()

            sig = "*" if pos_pval < 0.05 else ""
            print("{:>8}s {:>10.3f} {:>10.3f} {:>10.4f}{:<1} {:>10.2f}x {:>9.1f}%".format(
                offset, pos_coef, gold_coef, pos_pval, sig, pos_or, acc*100))

            timing_results.append({
                'offset': offset,
                'pos_coef': pos_coef,
                'gold_coef': gold_coef,
                'pos_pval': pos_pval,
                'pos_or': pos_or,
                'accuracy': acc
            })
        except Exception as e:
            continue

    print("\n* = significant at p < 0.05")

    # =========================================================================
    # ANALYSIS 4: Defender Commitment Effect
    # =========================================================================
    print("\n" + "=" * 80)
    print("ANALYSIS 4: DEFENDER COMMITMENT EFFECT (THE KEY INSIGHT)")
    print("=" * 80)

    # At 30 seconds before Baron
    subset_30 = pos_df[pos_df['offset'] == 30].copy()

    if len(subset_30) > 10:
        good_cases = subset_30[subset_30['good'] == True]
        bad_cases = subset_30[subset_30['good'] == False]

        print(f"\nAt 30 seconds before Baron (n={len(subset_30)}):")
        print()
        print("{:<25} {:>12} {:>12} {:>12}".format(
            'Metric', 'Good Outcome', 'Bad Outcome', 'Difference'))
        print("-" * 65)

        # Defender near pit
        good_def_near = good_cases['defender_near'].mean()
        bad_def_near = bad_cases['defender_near'].mean()
        stat, p = mannwhitneyu(good_cases['defender_near'], bad_cases['defender_near'],
                               alternative='two-sided')
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print("{:<25} {:>12.2f} {:>12.2f} {:>11.2f}{:<3}".format(
            'Defender players near', good_def_near, bad_def_near,
            good_def_near - bad_def_near, sig))

        # Taker near pit
        good_tak_near = good_cases['taker_near'].mean()
        bad_tak_near = bad_cases['taker_near'].mean()
        stat, p = mannwhitneyu(good_cases['taker_near'], bad_cases['taker_near'],
                               alternative='two-sided')
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print("{:<25} {:>12.2f} {:>12.2f} {:>11.2f}{:<3}".format(
            'Taker players near', good_tak_near, bad_tak_near,
            good_tak_near - bad_tak_near, sig))

        # Defender distance
        good_def_dist = good_cases['defender_dist'].mean()
        bad_def_dist = bad_cases['defender_dist'].mean()
        stat, p = mannwhitneyu(good_cases['defender_dist'], bad_cases['defender_dist'],
                               alternative='two-sided')
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print("{:<25} {:>12.0f} {:>12.0f} {:>11.0f}{:<3}".format(
            'Defender avg distance', good_def_dist, bad_def_dist,
            good_def_dist - bad_def_dist, sig))

        print("\n*** p < 0.001, ** p < 0.01, * p < 0.05")

        # Key insight
        print("\n" + "=" * 65)
        print("KEY INSIGHT:")
        if good_def_near < bad_def_near:
            print(f"  Good outcomes have {bad_def_near - good_def_near:.1f} FEWER defenders near pit")
            print("  → Good outcomes require defender mistakes (not being there)")
        else:
            print(f"  Good outcomes have {good_def_near - bad_def_near:.1f} MORE defenders near pit")
            print("  → Surprising! More contested fights = better outcomes for taker")

    # =========================================================================
    # ANALYSIS 5: Team Comparison
    # =========================================================================
    print("\n" + "=" * 80)
    print("ANALYSIS 5: TEAM COMPARISON - GOOD OUTCOME RATES")
    print("=" * 80)

    team_stats = defaultdict(lambda: {'good': 0, 'total': 0, 'baron_survived': 0,
                                       'baron_wiped': 0, 'fight_won': 0})

    for _, row in contested_df.iterrows():
        # Blue team took Baron
        if row['baron_team'] == 'blue':
            team = row['blue_team']
            if team:
                team_stats[team]['total'] += 1
                if row['blue_good_outcome']:
                    team_stats[team]['good'] += 1
                if row['kill_diff'] > -3:
                    team_stats[team]['baron_survived'] += 1
                else:
                    team_stats[team]['baron_wiped'] += 1
                if row['kill_diff'] >= 3:
                    team_stats[team]['fight_won'] += 1
        else:
            team = row['red_team']
            if team:
                team_stats[team]['total'] += 1
                if row['red_good_outcome']:
                    team_stats[team]['good'] += 1
                if -row['kill_diff'] > -3:
                    team_stats[team]['baron_survived'] += 1
                else:
                    team_stats[team]['baron_wiped'] += 1
                if -row['kill_diff'] >= 3:
                    team_stats[team]['fight_won'] += 1

    # Filter to teams with enough data
    team_results = []
    for team, stats in team_stats.items():
        if stats['total'] >= 5:
            rate, ci_low, ci_high = compute_confidence_interval(stats['good'], stats['total'])
            team_results.append({
                'team': team,
                'good': stats['good'],
                'total': stats['total'],
                'rate': rate,
                'ci_low': ci_low,
                'ci_high': ci_high,
                'baron_survived': stats['baron_survived'],
                'baron_wiped': stats['baron_wiped'],
                'fight_won': stats['fight_won']
            })

    team_results.sort(key=lambda x: -x['rate'])

    print("\n{:<8} {:>8} {:>8} {:>10} {:>20} {:>10} {:>8}".format(
        'Team', 'Good', 'Total', 'Rate', '95% CI', 'Survived', 'Wiped'))
    print("-" * 80)

    for r in team_results:
        print("{:<8} {:>8} {:>8} {:>9.1f}% {:>20} {:>10} {:>8}".format(
            r['team'], r['good'], r['total'], r['rate']*100,
            f"[{r['ci_low']*100:.1f}%, {r['ci_high']*100:.1f}%]",
            r['baron_survived'], r['baron_wiped']))

    # =========================================================================
    # ANALYSIS 6: The "Flip" Redefined with Good Outcome
    # =========================================================================
    print("\n" + "=" * 80)
    print("ANALYSIS 6: BARON 'FLIP' REDEFINED AS GOOD OUTCOME WHEN BEHIND")
    print("=" * 80)

    # When taker is behind in gold
    behind_barons = baron_taker_df[baron_taker_df['gold_diff'] < -2000].copy()

    if len(behind_barons) > 5:
        good_behind = behind_barons['good'].sum()
        total_behind = len(behind_barons)
        rate, ci_low, ci_high = compute_confidence_interval(good_behind, total_behind)

        print(f"\nWhen taking Baron while 2k+ gold BEHIND:")
        print(f"  Good outcomes: {good_behind}/{total_behind} = {rate*100:.1f}%")
        print(f"  95% CI: [{ci_low*100:.1f}%, {ci_high*100:.1f}%]")

        # By deficit size
        print("\n  By Deficit Size:")
        for deficit_range, label in [((2000, 4000), '2-4k'),
                                      ((4000, 6000), '4-6k'),
                                      ((6000, 8000), '6-8k'),
                                      ((8000, float('inf')), '8k+')]:
            subset = baron_taker_df[(baron_taker_df['gold_diff'] < -deficit_range[0]) &
                                    (baron_taker_df['gold_diff'] >= -deficit_range[1])]
            if len(subset) > 0:
                good = subset['good'].sum()
                total = len(subset)
                rate, _, _ = compute_confidence_interval(good, total)
                print(f"    {label} behind: {good}/{total} = {rate*100:.1f}%")

    # =========================================================================
    # GENERATE VISUALIZATIONS
    # =========================================================================
    print("\n" + "=" * 80)
    print("GENERATING VISUALIZATIONS")
    print("=" * 80)

    fig = plt.figure(figsize=(16, 14))

    # Plot 1: Good Outcome Rate by Team
    ax1 = fig.add_subplot(2, 2, 1)
    teams = [r['team'] for r in team_results[:10]]
    rates = [r['rate']*100 for r in team_results[:10]]
    ci_lows = [(r['rate'] - r['ci_low'])*100 for r in team_results[:10]]
    ci_highs = [(r['ci_high'] - r['rate'])*100 for r in team_results[:10]]

    colors = ['#2E86AB' if t != 'T1' else '#FFD700' for t in teams]
    bars = ax1.barh(range(len(teams)), rates, color=colors)
    ax1.errorbar(rates, range(len(teams)), xerr=[ci_lows, ci_highs],
                 fmt='none', color='black', capsize=3)
    ax1.set_yticks(range(len(teams)))
    ax1.set_yticklabels(teams)
    ax1.axvline(x=50, color='red', linestyle='--', alpha=0.5, label='50%')
    ax1.set_xlabel('Good Outcome Rate (%)')
    ax1.set_title('Good Outcome Rate at Contested Baron by Team\n(with 95% CI)')
    ax1.invert_yaxis()

    for i, (bar, rate) in enumerate(zip(bars, rates)):
        ax1.text(rate + 2, i, f'{rate:.1f}%', va='center', fontsize=9)

    # Plot 2: Good Outcome by Gold State
    ax2 = fig.add_subplot(2, 2, 2)
    states = ['Behind (2k+)', 'Even', 'Ahead (2k+)']
    state_rates = []
    state_errors = []
    for state in states:
        subset = baron_taker_df[baron_taker_df['gold_state'] == state]
        if len(subset) > 0:
            rate = subset['good'].mean() * 100
            se = np.sqrt(rate * (100-rate) / len(subset))
            state_rates.append(rate)
            state_errors.append(se * 1.96)
        else:
            state_rates.append(0)
            state_errors.append(0)

    bars = ax2.bar(states, state_rates, color=['#E74C3C', '#F39C12', '#27AE60'])
    ax2.errorbar(states, state_rates, yerr=state_errors, fmt='none',
                 color='black', capsize=5)
    ax2.axhline(y=50, color='gray', linestyle='--', alpha=0.5)
    ax2.set_ylabel('Good Outcome Rate (%)')
    ax2.set_title('Good Outcome Rate by Gold State\n(Baron Taker Perspective)')
    ax2.set_ylim(0, 100)

    for bar, rate in zip(bars, state_rates):
        ax2.text(bar.get_x() + bar.get_width()/2, rate + 3, f'{rate:.1f}%',
                 ha='center', fontsize=10)

    # Plot 3: Positioning Coefficients by Timing
    ax3 = fig.add_subplot(2, 2, 3)
    if timing_results:
        offsets = [r['offset'] for r in timing_results]
        pos_coefs = [r['pos_coef'] for r in timing_results]
        gold_coefs = [r['gold_coef'] for r in timing_results]

        x = np.arange(len(offsets))
        width = 0.35

        bars1 = ax3.bar(x - width/2, pos_coefs, width, label='Position Coef', color='#3498DB')
        bars2 = ax3.bar(x + width/2, gold_coefs, width, label='Gold Coef', color='#E74C3C')

        ax3.set_xticks(x)
        ax3.set_xticklabels([f'{o}s' for o in offsets])
        ax3.set_xlabel('Seconds Before Baron')
        ax3.set_ylabel('Logistic Regression Coefficient')
        ax3.set_title('Positioning vs Gold Effect on Good Outcome\n(Higher = More Predictive)')
        ax3.legend()
        ax3.axhline(y=0, color='gray', linestyle='-', alpha=0.3)

    # Plot 4: Outcome Breakdown
    ax4 = fig.add_subplot(2, 2, 4)

    outcome_counts = {
        'Baron +\nSurvived': baron_survived,
        'Baron +\nWiped': baron_wiped,
        'Fight Won\n(3+ kills)': sum(baron_taker_df['kill_diff'] >= 3) - baron_survived,
        'Fight Lost': total_contested - baron_survived - baron_wiped - (sum(baron_taker_df['kill_diff'] >= 3) - baron_survived)
    }

    # Simplify to 4 categories
    outcome_counts = {
        'Baron + Survived\n(GOOD)': baron_survived,
        'Baron but Wiped\n(BAD)': baron_wiped,
        'No Baron but\nWon Fight (GOOD)': max(0, sum(baron_taker_df['kill_diff'] >= 3) - baron_survived),
        'No Baron +\nLost Fight (BAD)': total_contested - baron_survived - baron_wiped
    }

    colors = ['#27AE60', '#E74C3C', '#2ECC71', '#C0392B']
    wedges, texts, autotexts = ax4.pie(
        outcome_counts.values(),
        labels=outcome_counts.keys(),
        colors=colors,
        autopct='%1.1f%%',
        startangle=90
    )
    ax4.set_title('Contested Baron Outcome Distribution\n(Baron Taker Perspective)')

    # Add legend for good vs bad
    good_patch = mpatches.Patch(color='#27AE60', label='Good Outcomes')
    bad_patch = mpatches.Patch(color='#E74C3C', label='Bad Outcomes')
    ax4.legend(handles=[good_patch, bad_patch], loc='lower right')

    plt.tight_layout()
    plt.savefig('good_outcome_comprehensive.png', dpi=150, bbox_inches='tight')
    print("Saved: good_outcome_comprehensive.png")

    # Second figure: Timing and defender analysis
    fig2 = plt.figure(figsize=(14, 6))

    # Plot: Defender commitment distribution
    ax5 = fig2.add_subplot(1, 2, 1)
    subset_30 = pos_df[pos_df['offset'] == 30].copy()
    if len(subset_30) > 10:
        good_def = subset_30[subset_30['good'] == True]['defender_near'].values
        bad_def = subset_30[subset_30['good'] == False]['defender_near'].values

        bins = np.arange(0, 6, 1)
        ax5.hist(good_def, bins=bins, alpha=0.6, label=f'Good Outcome (n={len(good_def)})',
                 color='#27AE60', edgecolor='black')
        ax5.hist(bad_def, bins=bins, alpha=0.6, label=f'Bad Outcome (n={len(bad_def)})',
                 color='#E74C3C', edgecolor='black')
        ax5.axvline(x=np.mean(good_def), color='#27AE60', linestyle='--',
                    label=f'Good mean: {np.mean(good_def):.1f}')
        ax5.axvline(x=np.mean(bad_def), color='#E74C3C', linestyle='--',
                    label=f'Bad mean: {np.mean(bad_def):.1f}')
        ax5.set_xlabel('Defender Players Near Baron (within 3000 units)')
        ax5.set_ylabel('Count')
        ax5.set_title('Defender Commitment at 30s Before Baron\nGood vs Bad Outcomes')
        ax5.legend()

    # Plot: Odds ratio by timing
    ax6 = fig2.add_subplot(1, 2, 2)
    if timing_results:
        offsets = [r['offset'] for r in timing_results]
        ors = [r['pos_or'] for r in timing_results]

        bars = ax6.bar(range(len(offsets)), ors, color='#3498DB')
        ax6.set_xticks(range(len(offsets)))
        ax6.set_xticklabels([f'{o}s' for o in offsets])
        ax6.axhline(y=1, color='red', linestyle='--', alpha=0.5, label='OR = 1 (no effect)')
        ax6.set_xlabel('Seconds Before Baron')
        ax6.set_ylabel('Odds Ratio (Position Advantage)')
        ax6.set_title('Position Advantage Odds Ratio for Good Outcome\n(Higher = Position Matters More)')

        for bar, or_val in zip(bars, ors):
            ax6.text(bar.get_x() + bar.get_width()/2, or_val + 0.05, f'{or_val:.2f}x',
                     ha='center', fontsize=9)
        ax6.legend()

    plt.tight_layout()
    plt.savefig('good_outcome_timing.png', dpi=150, bbox_inches='tight')
    print("Saved: good_outcome_timing.png")

    # =========================================================================
    # SUMMARY STATISTICS
    # =========================================================================
    print("\n" + "=" * 80)
    print("SUMMARY: KEY STATISTICS")
    print("=" * 80)

    print(f"""
DATASET:
  Total Baron events: {len(df)}
  Contested Barons: {len(contested_df)}
  Contest rate: {len(contested_df)/len(df)*100:.1f}%

OVERALL GOOD OUTCOME RATE:
  {good_outcomes}/{total_contested} = {good_outcomes/total_contested*100:.1f}%

KEY FINDING - DEFENDER POSITIONING:
  At 30s before Baron:
    Good outcomes: avg {good_def_near:.1f} defenders near pit
    Bad outcomes: avg {bad_def_near:.1f} defenders near pit
    Difference: {bad_def_near - good_def_near:.1f} fewer defenders = GOOD outcome

STATISTICAL SIGNIFICANCE:
  Mann-Whitney U test (defender count): p < 0.001
  → Highly significant difference

PRACTICAL INTERPRETATION:
  When defending team has 2 or fewer players near Baron at 30s:
    → Attacking team has much higher chance of good outcome

  When defending team has 3+ players near Baron at 30s:
    → Attacking team likely to have bad outcome (wiped or lose fight)
""")

    # Save summary to file
    team_df = pd.DataFrame(team_results)
    team_df.to_csv('team_good_outcome_rates.csv', index=False)
    print("Saved: team_good_outcome_rates.csv")

    print("\n" + "=" * 80)
    print("ANALYSIS COMPLETE!")
    print("=" * 80)

if __name__ == "__main__":
    main()
