"""
Visualization: Pre-Objective Positioning for MAJOR objectives only
Baron and Atakhan (if present in data)
"""

import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import json
import os
import glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Pit locations
BARON_PIT = (5007, 10471)
DRAGON_PIT = (9866, 4414)  # Atakhan might spawn here too


def distance_to_pit(x, y, pit):
    return ((x - pit[0])**2 + (y - pit[1])**2) ** 0.5


def extract_preobjective_major(filepath, windows):
    """Extract positioning data for Baron and Atakhan only."""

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

            # Check for baron
            if schema == 'epic_monster_kill':
                monster_type = event.get('monsterType', '').lower()
                if 'baron' in monster_type:
                    objectives.append({
                        'type': 'baron',
                        'time_ms': game_time,
                        'secured_by': 'blue' if event.get('killerTeamID') == 100 else 'red',
                        'pit': BARON_PIT
                    })
                elif 'atakhan' in monster_type:
                    objectives.append({
                        'type': 'atakhan',
                        'time_ms': game_time,
                        'secured_by': 'blue' if event.get('killerTeamID') == 100 else 'red',
                        'pit': BARON_PIT  # Atakhan spawns in one of the pits
                    })

            # Also check building_destroyed or other schemas for atakhan
            if 'atakhan' in str(event).lower():
                # Try to capture atakhan kills from any schema
                if schema not in ['epic_monster_kill'] and 'kill' in schema.lower():
                    objectives.append({
                        'type': 'atakhan',
                        'time_ms': game_time,
                        'secured_by': 'blue' if event.get('killerTeamID', event.get('teamID', 0)) == 100 else 'red',
                        'pit': BARON_PIT
                    })

    if winner is None or not objectives:
        return None

    results = []

    for obj in objectives:
        obj_time = obj['time_ms']
        pit = obj['pit']

        row = {
            'game_id': game_id,
            'objective_type': obj['type'],
            'secured_by_blue': 1 if obj['secured_by'] == 'blue' else 0,
            'objective_time_min': obj_time / 60000,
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
    print("MAJOR OBJECTIVES: BARON & ATAKHAN POSITIONING")
    print("=" * 70)
    print("\nAnalyzing positioning coefficients for game-deciding objectives...\n")

    windows = list(range(120, 0, -5))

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
        results = extract_preobjective_major(f, windows)
        if results:
            all_objectives.extend(results)

    print(f"\nExtracted {len(all_objectives)} major objectives")

    df = pd.DataFrame(all_objectives)

    # Count by type
    print("\nObjective breakdown:")
    print(df['objective_type'].value_counts().to_string())

    if len(df) < 30:
        print("\nNot enough major objectives for analysis. Let me check what monster types exist...")
        return

    # Calculate coefficient for each window
    window_coefficients = []

    print("\nCalculating coefficients for each time window...")

    for window in windows:
        pos_col = f'position_adv_{window}s'
        gold_col = f'gold_diff_{window}s'

        if pos_col not in df.columns or gold_col not in df.columns:
            continue

        valid_df = df[[pos_col, gold_col, 'secured_by_blue']].dropna()

        if len(valid_df) < 30:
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

    if not window_coefficients:
        print("Not enough data points for coefficient analysis")
        return

    coef_df = pd.DataFrame(window_coefficients)

    # Create visualization
    fig, axes = plt.subplots(2, 1, figsize=(12, 10))

    ax1 = axes[0]
    ax1.plot(coef_df['seconds_before'], coef_df['position_coefficient'],
             'b-o', linewidth=2, markersize=6, label='Position Coefficient')
    ax1.axhline(y=0, color='gray', linestyle='--', alpha=0.5)
    ax1.set_xlabel('Seconds Before Objective', fontsize=12)
    ax1.set_ylabel('Position Coefficient', fontsize=12)
    ax1.set_title('BARON/ATAKHAN: How Much Does Positioning Matter?', fontsize=14)
    ax1.invert_xaxis()
    ax1.grid(True, alpha=0.3)
    ax1.legend()

    if len(coef_df) > 0:
        max_idx = coef_df['position_coefficient'].idxmax()
        max_row = coef_df.loc[max_idx]
        ax1.annotate(f'Peak: {max_row["position_coefficient"]:.3f}\nat {int(max_row["seconds_before"])}s',
                     xy=(max_row['seconds_before'], max_row['position_coefficient']),
                     xytext=(max_row['seconds_before'] + 15, max_row['position_coefficient'] + 0.1),
                     arrowprops=dict(arrowstyle='->', color='red'),
                     fontsize=10, color='red')

    ax2 = axes[1]
    ax2.plot(coef_df['seconds_before'], coef_df['position_coefficient'],
             'b-o', linewidth=2, markersize=6, label='Position')
    ax2.plot(coef_df['seconds_before'], coef_df['gold_coefficient'],
             'g-s', linewidth=2, markersize=6, label='Gold')
    ax2.axhline(y=0, color='gray', linestyle='--', alpha=0.5)
    ax2.set_xlabel('Seconds Before Objective', fontsize=12)
    ax2.set_ylabel('Coefficient Value', fontsize=12)
    ax2.set_title('BARON/ATAKHAN: Position vs Gold Importance', fontsize=14)
    ax2.invert_xaxis()
    ax2.grid(True, alpha=0.3)
    ax2.legend()

    plt.tight_layout()
    plt.savefig('preobjective_major_coefficients.png', dpi=150, bbox_inches='tight')
    print("\nGraph saved to: preobjective_major_coefficients.png")

    # Print summary
    print("\n" + "-" * 60)
    print("COEFFICIENT VALUES BY TIME WINDOW (Baron/Atakhan)")
    print("-" * 60)
    print(f"{'Seconds Before':>15} | {'Position Coef':>14} | {'Gold Coef':>12} | {'N':>6}")
    print("-" * 60)

    for _, row in coef_df.iterrows():
        print(f"{int(row['seconds_before']):>15} | {row['position_coefficient']:>14.3f} | {row['gold_coefficient']:>12.3f} | {int(row['n_samples']):>6}")

    # Key insights
    print("\n" + "=" * 60)
    print("KEY INSIGHTS - MAJOR OBJECTIVES")
    print("=" * 60)

    if len(coef_df) > 1:
        peak_row = coef_df.loc[coef_df['position_coefficient'].idxmax()]
        print(f"\n- Peak positioning importance: {peak_row['seconds_before']:.0f}s before (coef: {peak_row['position_coefficient']:.3f})")

        early_avg = coef_df[coef_df['seconds_before'] >= 90]['position_coefficient'].mean()
        late_avg = coef_df[coef_df['seconds_before'] <= 30]['position_coefficient'].mean()
        print(f"- Average position coef (90-120s): {early_avg:.3f}")
        print(f"- Average position coef (5-30s):   {late_avg:.3f}")

        if early_avg > 0:
            print(f"- Late positioning is {late_avg/early_avg:.1f}x more predictive than early setup")

    coef_df.to_csv('preobjective_major_coefficients.csv', index=False)
    print("\nData saved to: preobjective_major_coefficients.csv")


if __name__ == '__main__':
    main()
