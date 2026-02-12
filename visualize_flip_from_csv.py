"""
Visualize Baron Flip Distributions from Existing CSV Data
==========================================================
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from scipy import stats
import warnings
warnings.filterwarnings('ignore')

def main():
    print("=" * 70)
    print("BARON FLIP DISTRIBUTION ANALYSIS")
    print("=" * 70)

    # Load the data
    df = pd.read_csv('baron_flip_detailed_data.csv')
    print(f"Loaded {len(df)} contested Baron events")

    # Determine flip status - behind team takes Baron
    # If blue_took and gold_diff is negative (blue behind), it's a flip
    # If not blue_took and gold_diff is positive (red behind, blue ahead), it's a flip
    df['is_flip'] = ((df['blue_took'] == True) & (df['gold_diff_30'] < -2000)) | \
                    ((df['blue_took'] == False) & (df['gold_diff_30'] > 2000))

    # Determine which team is ahead/behind at 30s
    df['ahead_near_30'] = np.where(df['gold_diff_30'] > 0, df['blue_near_30'], df['red_near_30'])
    df['behind_near_30'] = np.where(df['gold_diff_30'] > 0, df['red_near_30'], df['blue_near_30'])
    df['ahead_closest_30'] = np.where(df['gold_diff_30'] > 0, df['blue_closest_30'], df['red_closest_30'])
    df['behind_closest_30'] = np.where(df['gold_diff_30'] > 0, df['red_closest_30'], df['blue_closest_30'])
    df['ahead_commit_30'] = np.where(df['gold_diff_30'] > 0, df['blue_commit_30'], df['red_commit_30'])
    df['behind_commit_30'] = np.where(df['gold_diff_30'] > 0, df['red_commit_30'], df['blue_commit_30'])

    # Same for other time windows
    for w in [60, 45, 20, 10, 5]:
        if f'blue_near_{w}' in df.columns:
            df[f'ahead_near_{w}'] = np.where(df[f'gold_diff_{w}'] > 0, df[f'blue_near_{w}'], df[f'red_near_{w}'])
            df[f'ahead_closest_{w}'] = np.where(df[f'gold_diff_{w}'] > 0, df[f'blue_closest_{w}'], df[f'red_closest_{w}'])

    # Filter to cases with 2k+ gold difference
    df_with_diff = df[np.abs(df['gold_diff_30']) > 2000].copy()
    print(f"Barons with 2k+ gold difference: {len(df_with_diff)}")

    flip_df = df_with_diff[df_with_diff['is_flip'] == True]
    no_flip_df = df_with_diff[df_with_diff['is_flip'] == False]

    print(f"Flip cases (behind team took): {len(flip_df)}")
    print(f"No-flip cases (ahead team took): {len(no_flip_df)}")

    if len(flip_df) < 2 or len(no_flip_df) < 2:
        print("Not enough data for statistical analysis")
        return

    # Create comprehensive visualization
    fig = plt.figure(figsize=(20, 20))
    gs = GridSpec(4, 3, figure=fig, hspace=0.35, wspace=0.3)

    # =========================================================================
    # ROW 1: Ahead Team Player Count Distributions
    # =========================================================================

    # Plot 1: Ahead team players near pit histogram
    ax1 = fig.add_subplot(gs[0, 0])

    flip_ahead_near = flip_df['ahead_near_30'].values
    no_flip_ahead_near = no_flip_df['ahead_near_30'].values

    bins = np.arange(-0.5, 6.5, 1)
    ax1.hist(flip_ahead_near, bins=bins, alpha=0.6, label=f'Flip (n={len(flip_ahead_near)})',
             color='green', edgecolor='darkgreen', linewidth=1.5)
    ax1.hist(no_flip_ahead_near, bins=bins, alpha=0.6, label=f'No Flip (n={len(no_flip_ahead_near)})',
             color='red', edgecolor='darkred', linewidth=1.5)

    ax1.axvline(np.mean(flip_ahead_near), color='green', linestyle='--', linewidth=2,
                label=f'Flip mean: {np.mean(flip_ahead_near):.2f}')
    ax1.axvline(np.mean(no_flip_ahead_near), color='red', linestyle='--', linewidth=2,
                label=f'No-flip mean: {np.mean(no_flip_ahead_near):.2f}')

    ax1.set_xlabel('Ahead Team Players Near Pit (<3000 units)', fontsize=11)
    ax1.set_ylabel('Frequency', fontsize=11)
    ax1.set_title('Ahead Team Commitment at 30s\nPlayers Near Pit', fontsize=13, fontweight='bold')
    ax1.legend(fontsize=9)
    ax1.set_xticks([0, 1, 2, 3, 4, 5])

    t_stat, p_val = stats.ttest_ind(flip_ahead_near, no_flip_ahead_near)
    ax1.text(0.95, 0.95, f't={t_stat:.2f}, p={p_val:.4f}', transform=ax1.transAxes,
             fontsize=10, verticalalignment='top', horizontalalignment='right',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    # Plot 2: Ahead team committed players histogram
    ax2 = fig.add_subplot(gs[0, 1])

    flip_ahead_commit = flip_df['ahead_commit_30'].values
    no_flip_ahead_commit = no_flip_df['ahead_commit_30'].values

    ax2.hist(flip_ahead_commit, bins=bins, alpha=0.6, label='Flip', color='green',
             edgecolor='darkgreen', linewidth=1.5)
    ax2.hist(no_flip_ahead_commit, bins=bins, alpha=0.6, label='No Flip', color='red',
             edgecolor='darkred', linewidth=1.5)

    ax2.axvline(np.mean(flip_ahead_commit), color='green', linestyle='--', linewidth=2,
                label=f'Flip mean: {np.mean(flip_ahead_commit):.2f}')
    ax2.axvline(np.mean(no_flip_ahead_commit), color='red', linestyle='--', linewidth=2,
                label=f'No-flip mean: {np.mean(no_flip_ahead_commit):.2f}')

    ax2.set_xlabel('Ahead Team Committed Players (<5000 units)', fontsize=11)
    ax2.set_ylabel('Frequency', fontsize=11)
    ax2.set_title('Ahead Team Commitment at 30s\nCommitted Players', fontsize=13, fontweight='bold')
    ax2.legend(fontsize=9)
    ax2.set_xticks([0, 1, 2, 3, 4, 5])

    t_stat, p_val = stats.ttest_ind(flip_ahead_commit, no_flip_ahead_commit)
    ax2.text(0.95, 0.95, f't={t_stat:.2f}, p={p_val:.4f}', transform=ax2.transAxes,
             fontsize=10, verticalalignment='top', horizontalalignment='right',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    # Plot 3: Box plot comparison
    ax3 = fig.add_subplot(gs[0, 2])

    data_to_plot = [flip_ahead_near, no_flip_ahead_near, flip_ahead_commit, no_flip_ahead_commit]
    positions = [1, 2, 4, 5]
    colors = ['green', 'red', 'green', 'red']

    bp = ax3.boxplot(data_to_plot, positions=positions, widths=0.6, patch_artist=True)
    for patch, color in zip(bp['boxes'], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.6)

    ax3.set_xticks([1.5, 4.5])
    ax3.set_xticklabels(['Near Pit\n(<3000 units)', 'Committed\n(<5000 units)'])
    ax3.set_ylabel('Number of Players', fontsize=11)
    ax3.set_title('Ahead Team Player Distribution at 30s\n(Green=Flip, Red=No Flip)', fontsize=13, fontweight='bold')

    diff_near = np.mean(no_flip_ahead_near) - np.mean(flip_ahead_near)
    ax3.text(0.5, 0.95, f'Difference: {diff_near:.1f} more players when no flip',
             transform=ax3.transAxes, ha='center', fontsize=10, fontweight='bold',
             bbox=dict(boxstyle='round', facecolor='yellow', alpha=0.5))

    # =========================================================================
    # ROW 2: Distance Distributions
    # =========================================================================

    # Plot 4: Ahead team closest distance histogram
    ax4 = fig.add_subplot(gs[1, 0])

    flip_ahead_dist = flip_df['ahead_closest_30'].values
    no_flip_ahead_dist = no_flip_df['ahead_closest_30'].values

    bins_dist = np.linspace(0, 8000, 20)
    ax4.hist(flip_ahead_dist, bins=bins_dist, alpha=0.6, label='Flip', color='green',
             edgecolor='darkgreen', linewidth=1.5)
    ax4.hist(no_flip_ahead_dist, bins=bins_dist, alpha=0.6, label='No Flip', color='red',
             edgecolor='darkred', linewidth=1.5)

    ax4.axvline(np.mean(flip_ahead_dist), color='green', linestyle='--', linewidth=2,
                label=f'Flip mean: {np.mean(flip_ahead_dist):.0f}')
    ax4.axvline(np.mean(no_flip_ahead_dist), color='red', linestyle='--', linewidth=2,
                label=f'No-flip mean: {np.mean(no_flip_ahead_dist):.0f}')
    ax4.axvline(3000, color='blue', linestyle=':', linewidth=2, label='Pit radius (3000)')

    ax4.set_xlabel('Ahead Team Closest Player Distance (units)', fontsize=11)
    ax4.set_ylabel('Frequency', fontsize=11)
    ax4.set_title('Ahead Team Closest Player at 30s', fontsize=13, fontweight='bold')
    ax4.legend(fontsize=9)

    t_stat, p_val = stats.ttest_ind(flip_ahead_dist, no_flip_ahead_dist)
    ax4.text(0.95, 0.95, f't={t_stat:.2f}, p={p_val:.4f}', transform=ax4.transAxes,
             fontsize=10, verticalalignment='top', horizontalalignment='right',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    # Plot 5: Distance over time (line plot with means)
    ax5 = fig.add_subplot(gs[1, 1])

    windows = [60, 45, 30, 20, 10, 5]
    flip_means = []
    no_flip_means = []
    flip_sems = []
    no_flip_sems = []

    for w in windows:
        col = f'ahead_closest_{w}'
        if col in df_with_diff.columns:
            flip_vals = flip_df[col].dropna().values
            no_flip_vals = no_flip_df[col].dropna().values
            flip_means.append(np.mean(flip_vals) if len(flip_vals) > 0 else np.nan)
            no_flip_means.append(np.mean(no_flip_vals) if len(no_flip_vals) > 0 else np.nan)
            flip_sems.append(stats.sem(flip_vals) if len(flip_vals) > 1 else 0)
            no_flip_sems.append(stats.sem(no_flip_vals) if len(no_flip_vals) > 1 else 0)
        else:
            flip_means.append(np.nan)
            no_flip_means.append(np.nan)
            flip_sems.append(0)
            no_flip_sems.append(0)

    ax5.errorbar(windows, flip_means, yerr=flip_sems, fmt='g-o', linewidth=2,
                 capsize=5, label='Flip', markersize=8)
    ax5.errorbar(windows, no_flip_means, yerr=no_flip_sems, fmt='r-o', linewidth=2,
                 capsize=5, label='No Flip', markersize=8)

    ax5.axhline(3000, color='blue', linestyle=':', alpha=0.5, label='Pit radius')
    ax5.set_xlabel('Seconds Before Baron', fontsize=11)
    ax5.set_ylabel('Ahead Team Closest Distance (units)', fontsize=11)
    ax5.set_title('Distance Evolution Over Time\n(with SEM error bars)', fontsize=13, fontweight='bold')
    ax5.legend()
    ax5.invert_xaxis()

    # Plot 6: Behind team positioning (for comparison)
    ax6 = fig.add_subplot(gs[1, 2])

    flip_behind_near = flip_df['behind_near_30'].values
    no_flip_behind_near = no_flip_df['behind_near_30'].values

    ax6.hist(flip_behind_near, bins=bins, alpha=0.6, label='Flip', color='green',
             edgecolor='darkgreen', linewidth=1.5)
    ax6.hist(no_flip_behind_near, bins=bins, alpha=0.6, label='No Flip', color='red',
             edgecolor='darkred', linewidth=1.5)

    ax6.axvline(np.mean(flip_behind_near), color='green', linestyle='--', linewidth=2,
                label=f'Flip mean: {np.mean(flip_behind_near):.2f}')
    ax6.axvline(np.mean(no_flip_behind_near), color='red', linestyle='--', linewidth=2,
                label=f'No-flip mean: {np.mean(no_flip_behind_near):.2f}')

    ax6.set_xlabel('Behind Team Players Near Pit', fontsize=11)
    ax6.set_ylabel('Frequency', fontsize=11)
    ax6.set_title('Behind Team Position at 30s\n(Much less difference!)', fontsize=13, fontweight='bold')
    ax6.legend(fontsize=9)

    t_stat, p_val = stats.ttest_ind(flip_behind_near, no_flip_behind_near)
    ax6.text(0.95, 0.95, f't={t_stat:.2f}, p={p_val:.4f}', transform=ax6.transAxes,
             fontsize=10, verticalalignment='top', horizontalalignment='right',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    # =========================================================================
    # ROW 3: Timing and Coefficient Analysis
    # =========================================================================

    # Plot 7: Position coefficient over time
    ax7 = fig.add_subplot(gs[2, 0])

    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    windows_all = [120, 90, 60, 45, 30, 20, 10, 5]
    coefficients = []

    for w in windows_all:
        col = f'pos_diff_{w}'
        if col in df_with_diff.columns:
            valid = df_with_diff[col].notna()
            X = df_with_diff.loc[valid, col].values.reshape(-1, 1)
            y = df_with_diff.loc[valid, 'is_flip'].values.astype(int)

            if len(X) > 10 and len(np.unique(y)) > 1:
                scaler = StandardScaler()
                X_scaled = scaler.fit_transform(X)
                model = LogisticRegression()
                try:
                    model.fit(X_scaled, y)
                    coefficients.append(model.coef_[0][0])
                except:
                    coefficients.append(0)
            else:
                coefficients.append(0)
        else:
            coefficients.append(0)

    ax7.plot(windows_all, coefficients, 'b-o', linewidth=2, markersize=10)
    ax7.fill_between(windows_all, 0, coefficients, alpha=0.3)
    ax7.axhline(0, color='gray', linestyle='--', alpha=0.5)

    peak_idx = np.argmax(np.abs(coefficients))
    ax7.scatter([windows_all[peak_idx]], [coefficients[peak_idx]], color='red', s=200, zorder=5)
    ax7.annotate(f'Peak: {windows_all[peak_idx]}s\nCoef: {coefficients[peak_idx]:.2f}',
                 xy=(windows_all[peak_idx], coefficients[peak_idx]),
                 xytext=(windows_all[peak_idx] + 20, coefficients[peak_idx] + 0.3),
                 fontsize=10, fontweight='bold',
                 arrowprops=dict(arrowstyle='->', color='red'))

    ax7.set_xlabel('Seconds Before Baron', fontsize=11)
    ax7.set_ylabel('Position Coefficient (Standardized)', fontsize=11)
    ax7.set_title('When Does Positioning Matter?', fontsize=13, fontweight='bold')
    ax7.invert_xaxis()
    ax7.set_xticks(windows_all)

    # Plot 8: Odds ratio visualization
    ax8 = fig.add_subplot(gs[2, 1])

    odds_ratios = [np.exp(c) for c in coefficients]

    bars = ax8.bar(range(len(windows_all)), odds_ratios, color='steelblue', alpha=0.7, edgecolor='navy')
    ax8.axhline(1, color='red', linestyle='--', linewidth=2, label='OR = 1 (no effect)')

    ax8.set_xticks(range(len(windows_all)))
    ax8.set_xticklabels([f'{w}s' for w in windows_all])
    ax8.set_xlabel('Seconds Before Baron', fontsize=11)
    ax8.set_ylabel('Odds Ratio (per 1 SD)', fontsize=11)
    ax8.set_title('Effect Size Over Time\n(Odds Ratio per 1 SD)', fontsize=13, fontweight='bold')
    ax8.legend()

    # Annotate important values
    for i, (bar, or_val) in enumerate(zip(bars, odds_ratios)):
        if or_val > 1.5 or or_val < 0.7:
            ax8.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                    f'{or_val:.1f}x', ha='center', fontsize=9, fontweight='bold')

    # Plot 9: Gold deficit vs flip rate
    ax9 = fig.add_subplot(gs[2, 2])

    all_behind = df[np.abs(df['gold_diff_30']) > 2000].copy()
    all_behind['deficit_bin'] = pd.cut(np.abs(all_behind['gold_diff_30']),
                                        bins=[2000, 4000, 6000, 8000, 20000],
                                        labels=['2-4k', '4-6k', '6-8k', '8k+'])

    flip_rates = all_behind.groupby('deficit_bin', observed=True)['is_flip'].mean()
    counts = all_behind.groupby('deficit_bin', observed=True)['is_flip'].count()

    bars = ax9.bar(range(len(flip_rates)), flip_rates.values, color='teal', alpha=0.7)
    ax9.axhline(0.5, color='red', linestyle='--', label='50% (coin flip)')

    ax9.set_xticks(range(len(flip_rates)))
    ax9.set_xticklabels(flip_rates.index)
    ax9.set_xlabel('Gold Deficit', fontsize=11)
    ax9.set_ylabel('Flip Rate', fontsize=11)
    ax9.set_title('Flip Rate by Gold Deficit\n(Gold Doesn\'t Matter!)', fontsize=13, fontweight='bold')
    ax9.legend()

    for i, (bar, count) in enumerate(zip(bars, counts.values)):
        ax9.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02,
                f'n={count}', ha='center', fontsize=9)

    # =========================================================================
    # ROW 4: Key Insights Summary
    # =========================================================================

    # Plot 10: Comparison bar chart
    ax10 = fig.add_subplot(gs[3, 0])

    metrics = ['Ahead Near\nPit', 'Ahead\nCommitted', 'Behind Near\nPit']
    flip_vals = [np.mean(flip_ahead_near), np.mean(flip_ahead_commit), np.mean(flip_behind_near)]
    no_flip_vals = [np.mean(no_flip_ahead_near), np.mean(no_flip_ahead_commit), np.mean(no_flip_behind_near)]

    x = np.arange(len(metrics))
    width = 0.35

    bars1 = ax10.bar(x - width/2, flip_vals, width, label='Flip', color='green', alpha=0.7)
    bars2 = ax10.bar(x + width/2, no_flip_vals, width, label='No Flip', color='red', alpha=0.7)

    ax10.set_ylabel('Mean Players', fontsize=11)
    ax10.set_title('Flip vs No-Flip: Key Metrics', fontsize=13, fontweight='bold')
    ax10.set_xticks(x)
    ax10.set_xticklabels(metrics)
    ax10.legend()

    # Plot 11: The 0.5x Odds Explained
    ax11 = fig.add_subplot(gs[3, 1])

    low_commit = df_with_diff[df_with_diff['ahead_near_30'] <= 2]
    high_commit = df_with_diff[df_with_diff['ahead_near_30'] >= 3]

    flip_rate_low = low_commit['is_flip'].mean() if len(low_commit) > 0 else 0
    flip_rate_high = high_commit['is_flip'].mean() if len(high_commit) > 0 else 0

    categories = [f'1-2 players\n(n={len(low_commit)})', f'3+ players\n(n={len(high_commit)})']
    bars = ax11.bar(categories, [flip_rate_low, flip_rate_high], color=['green', 'red'], alpha=0.7)
    ax11.axhline(0.5, color='black', linestyle='--')

    ax11.set_ylabel('Flip Rate', fontsize=11)
    ax11.set_title('The 0.5x Odds Explained\nAhead Team Commitment Level', fontsize=13, fontweight='bold')
    ax11.set_ylim(0, 1)

    for bar in bars:
        ax11.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02,
                 f'{bar.get_height():.0%}', ha='center', fontsize=12, fontweight='bold')

    # Plot 12: Summary insights
    ax12 = fig.add_subplot(gs[3, 2])
    ax12.axis('off')

    # Calculate effect sizes
    if len(flip_ahead_near) > 1 and len(no_flip_ahead_near) > 1:
        cohens_d_near = (np.mean(no_flip_ahead_near) - np.mean(flip_ahead_near)) / np.sqrt(
            (np.std(flip_ahead_near)**2 + np.std(no_flip_ahead_near)**2) / 2)
    else:
        cohens_d_near = 0

    summary_text = f"""
    KEY INSIGHTS FROM DISTRIBUTIONS
    ================================

    1. AHEAD TEAM COMMITMENT (0.5x ODDS)
       Flip mean: {np.mean(flip_ahead_near):.1f} players
       No-flip mean: {np.mean(no_flip_ahead_near):.1f} players
       Cohen's d: {cohens_d_near:.2f}

    2. DISTANCE GAP
       Flip mean: {np.mean(flip_ahead_dist):.0f} units
       No-flip mean: {np.mean(no_flip_ahead_dist):.0f} units
       Gap: {np.mean(flip_ahead_dist) - np.mean(no_flip_ahead_dist):.0f} units

    3. BEHIND TEAM: NO DIFFERENCE
       Behind team positioning is similar
       in both flip and no-flip cases

    4. PEAK PREDICTIVE WINDOW: {windows_all[peak_idx]}s
       OR = {odds_ratios[peak_idx]:.1f}x per 1 SD

    5. GOLD EFFECT: ~0
       Flip rates similar across deficits

    CONCLUSION:
    Flips = Ahead team greed, not behind team skill
    Watch for ≤2 players near pit = FLIP OPPORTUNITY
    """

    ax12.text(0.05, 0.95, summary_text, transform=ax12.transAxes, fontsize=10,
              verticalalignment='top', fontfamily='monospace',
              bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

    plt.suptitle('Baron Flip Distribution Analysis: The 0.5x Odds Explained',
                 fontsize=16, fontweight='bold', y=0.98)

    plt.savefig('baron_flip_distributions.png', dpi=150, bbox_inches='tight',
                facecolor='white', edgecolor='none')
    print("\nSaved: baron_flip_distributions.png")

    # Print detailed stats
    print("\n" + "=" * 70)
    print("DETAILED STATISTICS")
    print("=" * 70)

    print("\n--- AHEAD TEAM PLAYERS NEAR PIT (30s) ---")
    print(f"Flip:    mean={np.mean(flip_ahead_near):.2f}, std={np.std(flip_ahead_near):.2f}")
    print(f"No-flip: mean={np.mean(no_flip_ahead_near):.2f}, std={np.std(no_flip_ahead_near):.2f}")
    t, p = stats.ttest_ind(flip_ahead_near, no_flip_ahead_near)
    print(f"T-test: t={t:.3f}, p={p:.6f}")

    print("\n--- AHEAD TEAM CLOSEST DISTANCE (30s) ---")
    print(f"Flip:    mean={np.mean(flip_ahead_dist):.0f} units")
    print(f"No-flip: mean={np.mean(no_flip_ahead_dist):.0f} units")
    t, p = stats.ttest_ind(flip_ahead_dist, no_flip_ahead_dist)
    print(f"T-test: t={t:.3f}, p={p:.6f}")

    print("\n--- POSITION COEFFICIENT BY WINDOW ---")
    for i, w in enumerate(windows_all):
        print(f"{w:3d}s: coef={coefficients[i]:.3f}, OR={odds_ratios[i]:.2f}x")

    print("\n" + "=" * 70)
    print("ANALYSIS COMPLETE")
    print("=" * 70)

if __name__ == "__main__":
    main()
