"""
Visualization: Pre-Objective Positioning Coefficient Distribution
Shows how positioning importance changes from 120s to 0s before objectives.
"""

import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import json
import os
import glob
from collections import defaultdict
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt

# Pit locations
DRAGON_PIT = (9866, 4414)
BARON_PIT = (5007, 10471)


def distance_to_pit(x, y, pit):
    return ((x - pit[0])**2 + (y - pit[1])**2) ** 0.5


def extract_preobjective_all_windows(filepath, windows):
    """Extract positioning data at all specified windows before each objective."""

    game_id = os.path.basename(filepath).split('_')[1]

    game_states = {}
    objectives = []
    winner = None

    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                event = json.loads(line)
            except:
                continue

            schema = event.get('rfc461Schema', '')
            game_time = event.get('gameTime', 0)

            if schema == 'game_end':
                winner = 1 if event.get('winningTeam') == 100 else 0

            if schema == 'stats_update':
                participants = event.get('participants', [])

                blue_gold = 0
                red_gold = 0
                blue_positions = []
                red_positions = []

                for p in participants:
                    pid = p.get('participantID', 0)
                    gold_stats = p.get('goldStats', {})
                    gold = sum(gold_stats.values()) if gold_stats else p.get('currentGold', 0)

                    pos = p.get('position', {})
                    x, z = pos.get('x', 0), pos.get('z', 0)

                    if 1 <= pid <= 5:
                        blue_gold += gold
                        blue_positions.append((x, z))
                    elif 6 <= pid <= 10:
                        red_gold += gold
                        red_positions.append((x, z))

                if blue_positions and red_positions:
                    game_states[game_time] = {
                        'blue_gold': blue_gold,
                        'red_gold': red_gold,
                        'gold_diff': blue_gold - red_gold,
                        'blue_positions': blue_positions,
                        'red_positions': red_positions
                    }

            if schema == 'epic_monster_kill':
                monster_type = event.get('monsterType', '')
                if monster_type in ['dragon', 'baron', 'riftHerald']:
                    objectives.append({
                        'type': monster_type,
                        'time_ms': game_time,
                        'secured_by': 'blue' if event.get('killerTeamID') == 100 else 'red'
                    })

    if winner is None or not objectives:
        return None

    results = []

    for obj in objectives:
        obj_time = obj['time_ms']
        pit = DRAGON_PIT if obj['type'] == 'dragon' else BARON_PIT

        row = {
            'game_id': game_id,
            'objective_type': obj['type'],
            'secured_by_blue': 1 if obj['secured_by'] == 'blue' else 0,
        }

        for window_sec in windows:
            window_ms = window_sec * 1000
            target_time = obj_time - window_ms

            if target_time < 0:
                continue

            closest_time = min(game_states.keys(), key=lambda t: abs(t - target_time), default=None)

            if closest_time is None or abs(closest_time - target_time) > 15000:
                continue

            state = game_states[closest_time]

            blue_distances = [distance_to_pit(x, y, pit) for x, y in state['blue_positions']]
            red_distances = [distance_to_pit(x, y, pit) for x, y in state['red_positions']]

            blue_near = sum(1 for d in blue_distances if d < 3000)
            red_near = sum(1 for d in red_distances if d < 3000)

            row[f'position_adv_{window_sec}s'] = blue_near - red_near
            row[f'gold_diff_{window_sec}s'] = state['gold_diff']

        if any(f'position_adv_{w}s' in row for w in windows):
            results.append(row)

    return results


def main():
    print("=" * 70)
    print("PRE-OBJECTIVE POSITIONING VISUALIZATION")
    print("=" * 70)
    print("\nAnalyzing positioning coefficients from 120s to 0s before objectives...\n")

    # Define windows from 120s down to 5s (every 5 seconds)
    windows = list(range(120, 0, -5))  # 120, 115, 110, ..., 10, 5

    # Get all game files
    base_dir = os.path.dirname(__file__)
    game_folders = [
        os.path.join(base_dir, '..', 'game'),
        os.path.join(base_dir, 'lck_livestats')
    ]

    files = []
    for folder in game_folders:
        if os.path.exists(folder):
            files.extend(glob.glob(os.path.join(folder, '*_riot.jsonl')))

    print(f"Processing {len(files)} game files...")

    all_objectives = []
    for i, f in enumerate(files):
        if (i + 1) % 50 == 0:
            print(f"  {i+1}/{len(files)}...")
        results = extract_preobjective_all_windows(f, windows)
        if results:
            all_objectives.extend(results)

    print(f"\nExtracted {len(all_objectives)} objectives\n")

    df = pd.DataFrame(all_objectives)

    # Calculate coefficient for each window
    window_coefficients = []

    print("Calculating coefficients for each time window...")

    for window in windows:
        pos_col = f'position_adv_{window}s'
        gold_col = f'gold_diff_{window}s'

        if pos_col not in df.columns or gold_col not in df.columns:
            continue

        valid_df = df[[pos_col, gold_col, 'secured_by_blue']].dropna()

        if len(valid_df) < 50:
            continue

        X = valid_df[[pos_col, gold_col]].values
        y = valid_df['secured_by_blue'].values

        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        model = LogisticRegression(max_iter=1000)
        model.fit(X_scaled, y)

        pos_coef = model.coef_[0][0]
        gold_coef = model.coef_[0][1]

        window_coefficients.append({
            'seconds_before': window,
            'position_coefficient': pos_coef,
            'gold_coefficient': gold_coef,
            'n_samples': len(valid_df)
        })

    coef_df = pd.DataFrame(window_coefficients)

    # Create visualization
    fig, axes = plt.subplots(2, 1, figsize=(12, 10))

    # Plot 1: Position coefficient over time
    ax1 = axes[0]
    ax1.plot(coef_df['seconds_before'], coef_df['position_coefficient'],
             'b-o', linewidth=2, markersize=6, label='Position Coefficient')
    ax1.axhline(y=0, color='gray', linestyle='--', alpha=0.5)
    ax1.set_xlabel('Seconds Before Objective', fontsize=12)
    ax1.set_ylabel('Position Coefficient (Logistic Regression)', fontsize=12)
    ax1.set_title('How Much Does Positioning Matter Before Objectives?', fontsize=14)
    ax1.invert_xaxis()  # 120s on left, 0s on right
    ax1.grid(True, alpha=0.3)
    ax1.legend()

    # Add annotations for key points
    max_idx = coef_df['position_coefficient'].idxmax()
    max_row = coef_df.loc[max_idx]
    ax1.annotate(f'Peak: {max_row["position_coefficient"]:.3f}\nat {int(max_row["seconds_before"])}s',
                 xy=(max_row['seconds_before'], max_row['position_coefficient']),
                 xytext=(max_row['seconds_before'] + 15, max_row['position_coefficient'] + 0.1),
                 arrowprops=dict(arrowstyle='->', color='red'),
                 fontsize=10, color='red')

    # Plot 2: Both coefficients comparison
    ax2 = axes[1]
    ax2.plot(coef_df['seconds_before'], coef_df['position_coefficient'],
             'b-o', linewidth=2, markersize=6, label='Position')
    ax2.plot(coef_df['seconds_before'], coef_df['gold_coefficient'],
             'g-s', linewidth=2, markersize=6, label='Gold')
    ax2.axhline(y=0, color='gray', linestyle='--', alpha=0.5)
    ax2.set_xlabel('Seconds Before Objective', fontsize=12)
    ax2.set_ylabel('Coefficient Value', fontsize=12)
    ax2.set_title('Position vs Gold: Which Matters More at Each Time?', fontsize=14)
    ax2.invert_xaxis()
    ax2.grid(True, alpha=0.3)
    ax2.legend()

    # Shade regions where position > gold
    for i in range(len(coef_df) - 1):
        if coef_df.iloc[i]['position_coefficient'] > coef_df.iloc[i]['gold_coefficient']:
            ax2.axvspan(coef_df.iloc[i]['seconds_before'],
                       coef_df.iloc[i+1]['seconds_before'],
                       alpha=0.2, color='blue')

    plt.tight_layout()
    plt.savefig('preobjective_coefficients.png', dpi=150, bbox_inches='tight')
    print("\nGraph saved to: preobjective_coefficients.png")

    # Print summary table
    print("\n" + "-" * 60)
    print("COEFFICIENT VALUES BY TIME WINDOW")
    print("-" * 60)
    print(f"{'Seconds Before':>15} | {'Position Coef':>14} | {'Gold Coef':>12} | {'N':>6}")
    print("-" * 60)

    for _, row in coef_df.iterrows():
        print(f"{int(row['seconds_before']):>15} | {row['position_coefficient']:>14.3f} | {row['gold_coefficient']:>12.3f} | {int(row['n_samples']):>6}")

    # Key insights
    print("\n" + "=" * 60)
    print("KEY INSIGHTS")
    print("=" * 60)

    # Find crossover point
    crossover = None
    for i in range(len(coef_df) - 1):
        curr = coef_df.iloc[i]
        next_row = coef_df.iloc[i + 1]
        if curr['position_coefficient'] < curr['gold_coefficient'] and \
           next_row['position_coefficient'] >= next_row['gold_coefficient']:
            crossover = (curr['seconds_before'] + next_row['seconds_before']) / 2
            break

    if crossover:
        print(f"\n- Position becomes more important than gold at ~{crossover:.0f}s before objective")

    # Find peak
    peak_row = coef_df.loc[coef_df['position_coefficient'].idxmax()]
    print(f"- Peak positioning importance: {peak_row['seconds_before']:.0f}s before (coef: {peak_row['position_coefficient']:.3f})")

    # Early vs late comparison
    early_avg = coef_df[coef_df['seconds_before'] >= 90]['position_coefficient'].mean()
    late_avg = coef_df[coef_df['seconds_before'] <= 30]['position_coefficient'].mean()
    print(f"- Average position coef (90-120s): {early_avg:.3f}")
    print(f"- Average position coef (5-30s):   {late_avg:.3f}")
    print(f"- Late positioning is {late_avg/early_avg:.1f}x more predictive than early setup")

    # Save data
    coef_df.to_csv('preobjective_coefficients.csv', index=False)
    print("\nData saved to: preobjective_coefficients.csv")

    # plt.show()  # Commented out for non-blocking execution
    print("\nOpen preobjective_coefficients.png to view the graph.")


if __name__ == '__main__':
    main()
