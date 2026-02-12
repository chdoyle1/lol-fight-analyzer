"""
Deep Feature Importance Analysis & Cluster Visualization
- Visualize player clusters
- Feature importance for multiple targets (damage, survival, etc.)
- Correlation analysis
"""

import json
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor
from sklearn.decomposition import PCA
import warnings
warnings.filterwarnings('ignore')

# Load the player data from the JSON we saved
with open('player_profiles_detailed.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print("=" * 80)
print("DEEP FEATURE IMPORTANCE & CLUSTER ANALYSIS")
print("=" * 80)

# Build dataframe
records = []
for name, stats in data.items():
    records.append({
        'Player': name,
        'Role': stats.get('role', '').upper(),
        'Kills': stats.get('kills', 0),
        'Deaths': stats.get('deaths', 0),
        'Assists': stats.get('assists', 0),
        'KDA': stats.get('kda', 0),
        'Solo_Kills': stats.get('solo_kills', 0),
        'Solo_Kill_Rate': stats.get('solo_kill_rate', 0),
        'Priority_Target_Pct': stats.get('priority_focus_pct', 0),
        'Tank_Focus_Pct': stats.get('tank_focus_pct', 0),
        'Damage_Per_Hit': stats.get('damage_per_hit', 0),
        'Total_Damage': stats.get('total_damage', 0),
        'Early_Death_Rate': stats.get('early_death_rate', 0),
        'Avg_Fight_Duration': stats.get('avg_death_fight_duration', 0),
        'Avg_Fight_Movement': stats.get('avg_fight_movement', 0),
        'Kill_Contribution_Pct': stats.get('avg_kill_share', 0),
    })

df = pd.DataFrame(records)

# Calculate additional derived metrics
df['Damage_Per_Death'] = df['Total_Damage'] / df['Deaths'].clip(lower=1)
df['Kill_Participation'] = (df['Kills'] + df['Assists']) / (df['Kills'] + df['Deaths'] + df['Assists']).clip(lower=1)
df['Survival_Score'] = (100 - df['Early_Death_Rate']) * df['Avg_Fight_Duration'] / 100
df['Aggression_Score'] = df['Priority_Target_Pct'] * df['Damage_Per_Hit'] / 1000
df['Risk_Reward'] = df['KDA'] * df['Priority_Target_Pct'] / 100

print(f"\nTotal players: {len(df)}")

# ============================================================================
# CLUSTERING WITH VISUALIZATION
# ============================================================================

print("\n" + "=" * 60)
print("CLUSTER ANALYSIS")
print("=" * 60)

# Features for clustering
cluster_features = ['Priority_Target_Pct', 'Early_Death_Rate', 'Solo_Kill_Rate',
                   'Kill_Contribution_Pct', 'Damage_Per_Hit', 'Avg_Fight_Movement',
                   'Damage_Per_Death', 'KDA']

X_cluster = df[cluster_features].values
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X_cluster)

# K-means with 5 clusters
kmeans = KMeans(n_clusters=5, random_state=42, n_init=10)
df['Cluster'] = kmeans.fit_predict(X_scaled)

# PCA for visualization
pca = PCA(n_components=2)
X_pca = pca.fit_transform(X_scaled)
df['PCA1'] = X_pca[:, 0]
df['PCA2'] = X_pca[:, 1]

# Analyze and name clusters
cluster_descriptions = {}
cluster_names = {}

print("\nCluster Profiles:")
print("-" * 80)

for c in range(5):
    cluster_df = df[df['Cluster'] == c]
    n = len(cluster_df)

    avg_kda = cluster_df['KDA'].mean()
    avg_priority = cluster_df['Priority_Target_Pct'].mean()
    avg_early_death = cluster_df['Early_Death_Rate'].mean()
    avg_solo = cluster_df['Solo_Kill_Rate'].mean()
    avg_dmg_hit = cluster_df['Damage_Per_Hit'].mean()
    avg_movement = cluster_df['Avg_Fight_Movement'].mean()
    avg_contribution = cluster_df['Kill_Contribution_Pct'].mean()
    avg_dmg_death = cluster_df['Damage_Per_Death'].mean()

    # Determine cluster archetype
    if avg_kda > 4.5 and avg_early_death < 20:
        name = "Elite Safe Carry"
        desc = "High KDA, low early deaths. These players output consistent damage while staying alive."
    elif avg_kda > 3.5 and avg_priority > 32:
        name = "Aggressive Carry"
        desc = "High damage to priority targets, willing to take risks for kills."
    elif avg_solo > 7:
        name = "Solo Playmaker"
        desc = "High solo kill rate, independent lane dominance, 1v1 specialists."
    elif avg_early_death > 23:
        name = "High Risk Engager"
        desc = "Frequently dies early but creates opportunities. Frontline/engage players."
    elif avg_contribution > 30 and avg_kda < 3.5:
        name = "Team Support"
        desc = "Lower personal stats but high team contribution. Enables carries."
    elif avg_dmg_hit > 250:
        name = "Efficient Damage"
        desc = "High damage per action, makes every hit count."
    else:
        name = "Balanced Player"
        desc = "Well-rounded stats across all metrics."

    cluster_names[c] = name
    cluster_descriptions[c] = {
        'name': name,
        'description': desc,
        'count': n,
        'avg_kda': avg_kda,
        'avg_priority': avg_priority,
        'avg_early_death': avg_early_death,
        'avg_solo_rate': avg_solo,
        'avg_dmg_hit': avg_dmg_hit,
        'avg_movement': avg_movement,
        'avg_contribution': avg_contribution,
        'players': cluster_df['Player'].tolist()
    }

    print(f"\n[CLUSTER {c}] {name} ({n} players)")
    print(f"  Description: {desc}")
    print(f"  KDA: {avg_kda:.2f} | Priority%: {avg_priority:.1f} | EarlyDeath%: {avg_early_death:.1f}")
    print(f"  Solo%: {avg_solo:.1f} | Dmg/Hit: {avg_dmg_hit:.0f} | Movement: {avg_movement:.0f}")
    print(f"  Players: {', '.join(cluster_df['Player'].tolist()[:8])}{'...' if n > 8 else ''}")

df['Cluster_Name'] = df['Cluster'].map(cluster_names)

# ============================================================================
# VISUALIZATION
# ============================================================================

print("\n\nGenerating visualizations...")

fig, axes = plt.subplots(2, 2, figsize=(16, 14))

# Plot 1: PCA Cluster Visualization
ax1 = axes[0, 0]
colors = ['#e74c3c', '#3498db', '#2ecc71', '#9b59b6', '#f39c12']
for c in range(5):
    mask = df['Cluster'] == c
    ax1.scatter(df.loc[mask, 'PCA1'], df.loc[mask, 'PCA2'],
                c=colors[c], label=cluster_names[c], s=100, alpha=0.7, edgecolors='black')

    # Add player labels for key players
    for idx in df[mask].index:
        if df.loc[idx, 'KDA'] > 4.5 or df.loc[idx, 'Solo_Kill_Rate'] > 10:
            ax1.annotate(df.loc[idx, 'Player'], (df.loc[idx, 'PCA1'], df.loc[idx, 'PCA2']),
                        fontsize=8, alpha=0.8)

ax1.set_xlabel('PCA Component 1 (Effectiveness)', fontsize=12)
ax1.set_ylabel('PCA Component 2 (Aggression vs Safety)', fontsize=12)
ax1.set_title('Player Clusters (PCA Visualization)', fontsize=14, fontweight='bold')
ax1.legend(loc='best', fontsize=9)
ax1.grid(True, alpha=0.3)

# Plot 2: Cluster Comparison - Key Metrics
ax2 = axes[0, 1]
metrics = ['KDA', 'Priority_Target_Pct', 'Early_Death_Rate', 'Solo_Kill_Rate', 'Damage_Per_Hit']
metric_labels = ['KDA', 'Priority %', 'Early Death %', 'Solo Kill %', 'Dmg/Hit (÷10)']
x = np.arange(len(metrics))
width = 0.15

for c in range(5):
    cluster_df = df[df['Cluster'] == c]
    values = [
        cluster_df['KDA'].mean(),
        cluster_df['Priority_Target_Pct'].mean(),
        cluster_df['Early_Death_Rate'].mean(),
        cluster_df['Solo_Kill_Rate'].mean(),
        cluster_df['Damage_Per_Hit'].mean() / 10  # Scale down for visibility
    ]
    ax2.bar(x + c*width, values, width, label=cluster_names[c], color=colors[c], alpha=0.8)

ax2.set_xlabel('Metric', fontsize=12)
ax2.set_ylabel('Value', fontsize=12)
ax2.set_title('Cluster Comparison - Key Metrics', fontsize=14, fontweight='bold')
ax2.set_xticks(x + width * 2)
ax2.set_xticklabels(metric_labels, rotation=15)
ax2.legend(loc='upper right', fontsize=8)
ax2.grid(True, alpha=0.3, axis='y')

# Plot 3: Role Distribution by Cluster
ax3 = axes[1, 0]
role_colors = {'ADC': '#e74c3c', 'MID': '#3498db', 'JUNGLE': '#2ecc71', 'TOP': '#9b59b6', 'SUPPORT': '#f39c12'}
cluster_role_data = []

for c in range(5):
    cluster_df = df[df['Cluster'] == c]
    role_counts = cluster_df['Role'].value_counts()
    cluster_role_data.append(role_counts)

# Stacked bar chart
roles = ['ADC', 'MID', 'JUNGLE', 'TOP', 'SUPPORT']
bottom = np.zeros(5)
for role in roles:
    values = [cluster_role_data[c].get(role, 0) for c in range(5)]
    ax3.bar([cluster_names[c][:12] for c in range(5)], values, bottom=bottom,
            label=role, color=role_colors[role], alpha=0.8)
    bottom += values

ax3.set_xlabel('Cluster', fontsize=12)
ax3.set_ylabel('Number of Players', fontsize=12)
ax3.set_title('Role Distribution by Cluster', fontsize=14, fontweight='bold')
ax3.legend(loc='upper right', fontsize=9)
ax3.tick_params(axis='x', rotation=15)

# Plot 4: KDA vs Priority Target % (colored by cluster)
ax4 = axes[1, 1]
for c in range(5):
    mask = df['Cluster'] == c
    ax4.scatter(df.loc[mask, 'Priority_Target_Pct'], df.loc[mask, 'KDA'],
                c=colors[c], label=cluster_names[c], s=100, alpha=0.7, edgecolors='black')

ax4.set_xlabel('Priority Target % (Aggression)', fontsize=12)
ax4.set_ylabel('KDA (Effectiveness)', fontsize=12)
ax4.set_title('Aggression vs Effectiveness by Cluster', fontsize=14, fontweight='bold')
ax4.legend(loc='best', fontsize=9)
ax4.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('cluster_visualization.png', dpi=150, bbox_inches='tight')
print("  Saved: cluster_visualization.png")

# ============================================================================
# COMPREHENSIVE FEATURE IMPORTANCE ANALYSIS
# ============================================================================

print("\n" + "=" * 60)
print("FEATURE IMPORTANCE ANALYSIS")
print("=" * 60)

# Features to use for prediction
features = ['Priority_Target_Pct', 'Tank_Focus_Pct', 'Early_Death_Rate',
            'Solo_Kill_Rate', 'Kill_Contribution_Pct', 'Damage_Per_Hit',
            'Avg_Fight_Movement', 'Avg_Fight_Duration']

X = df[features].values

# Multiple targets to analyze
targets = {
    'KDA': ('KDA', 'Overall Effectiveness - What makes a player have high KDA?'),
    'Damage_Per_Death': ('Damage Per Death', 'Efficiency - What makes a player deal more damage before dying?'),
    'Early_Death_Rate': ('Early Death Rate', 'Survival (inverse) - What correlates with dying early?'),
    'Priority_Target_Pct': ('Priority Target %', 'Aggression - What correlates with targeting carries?'),
    'Solo_Kill_Rate': ('Solo Kill Rate', '1v1 Ability - What makes a player get solo kills?'),
    'Kill_Contribution_Pct': ('Kill Contribution', 'Team Play - What makes a player contribute more to kills?'),
}

feature_importance_results = {}

for target_col, (target_name, description) in targets.items():
    y = df[target_col].values

    # Remove the target from features if it's there
    target_features = [f for f in features if f != target_col]
    X_target = df[target_features].values

    rf = RandomForestRegressor(n_estimators=100, random_state=42, max_depth=8)
    rf.fit(X_target, y)

    importance = dict(zip(target_features, rf.feature_importances_))
    sorted_imp = sorted(importance.items(), key=lambda x: -x[1])

    feature_importance_results[target_col] = {
        'name': target_name,
        'description': description,
        'importance': sorted_imp,
        'r2_score': rf.score(X_target, y)
    }

    print(f"\n[{target_name}]")
    print(f"  {description}")
    print(f"  Model R² Score: {rf.score(X_target, y):.3f}")
    print(f"  Top Features:")
    for feat, imp in sorted_imp[:5]:
        print(f"    - {feat}: {imp:.4f} ({imp*100:.1f}%)")

# ============================================================================
# FEATURE IMPORTANCE VISUALIZATION
# ============================================================================

fig2, axes2 = plt.subplots(2, 3, figsize=(18, 12))
axes2 = axes2.flatten()

for idx, (target_col, result) in enumerate(feature_importance_results.items()):
    ax = axes2[idx]

    imp_data = result['importance']
    features_plot = [x[0].replace('_', '\n') for x in imp_data]
    values_plot = [x[1] for x in imp_data]

    bars = ax.barh(features_plot, values_plot, color=colors[idx % 5], alpha=0.8)
    ax.set_xlabel('Importance', fontsize=10)
    ax.set_title(f"Predicting: {result['name']}\n(R²={result['r2_score']:.2f})", fontsize=11, fontweight='bold')
    ax.invert_yaxis()

    # Add value labels
    for bar, val in zip(bars, values_plot):
        ax.text(val + 0.01, bar.get_y() + bar.get_height()/2, f'{val:.2f}',
                va='center', fontsize=9)

plt.tight_layout()
plt.savefig('feature_importance_analysis.png', dpi=150, bbox_inches='tight')
print("\n  Saved: feature_importance_analysis.png")

# ============================================================================
# CORRELATION MATRIX
# ============================================================================

print("\n" + "=" * 60)
print("CORRELATION ANALYSIS")
print("=" * 60)

corr_cols = ['KDA', 'Damage_Per_Hit', 'Damage_Per_Death', 'Priority_Target_Pct',
             'Early_Death_Rate', 'Solo_Kill_Rate', 'Kill_Contribution_Pct',
             'Avg_Fight_Movement', 'Survival_Score', 'Aggression_Score']

corr_matrix = df[corr_cols].corr()

# Print key correlations
print("\nKey Correlations:")
print("-" * 60)

# Find strongest correlations
correlations = []
for i, col1 in enumerate(corr_cols):
    for j, col2 in enumerate(corr_cols):
        if i < j:
            correlations.append((col1, col2, corr_matrix.loc[col1, col2]))

correlations.sort(key=lambda x: abs(x[2]), reverse=True)

print("\nStrongest Positive Correlations:")
for col1, col2, corr in [c for c in correlations if c[2] > 0][:10]:
    print(f"  {col1} <-> {col2}: {corr:.3f}")

print("\nStrongest Negative Correlations:")
for col1, col2, corr in [c for c in correlations if c[2] < 0][:10]:
    print(f"  {col1} <-> {col2}: {corr:.3f}")

# Correlation heatmap
fig3, ax3 = plt.subplots(figsize=(12, 10))
im = ax3.imshow(corr_matrix, cmap='RdBu_r', vmin=-1, vmax=1)

# Add labels
ax3.set_xticks(np.arange(len(corr_cols)))
ax3.set_yticks(np.arange(len(corr_cols)))
ax3.set_xticklabels([c.replace('_', '\n') for c in corr_cols], fontsize=9)
ax3.set_yticklabels([c.replace('_', '\n') for c in corr_cols], fontsize=9)
plt.setp(ax3.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")

# Add correlation values
for i in range(len(corr_cols)):
    for j in range(len(corr_cols)):
        text = ax3.text(j, i, f'{corr_matrix.iloc[i, j]:.2f}',
                       ha="center", va="center", color="black" if abs(corr_matrix.iloc[i, j]) < 0.5 else "white",
                       fontsize=8)

ax3.set_title('Metric Correlation Matrix', fontsize=14, fontweight='bold')
plt.colorbar(im, ax=ax3, label='Correlation')
plt.tight_layout()
plt.savefig('correlation_matrix.png', dpi=150, bbox_inches='tight')
print("  Saved: correlation_matrix.png")

# ============================================================================
# SUMMARY INSIGHTS
# ============================================================================

print("\n" + "=" * 80)
print("KEY INSIGHTS FROM ANALYSIS")
print("=" * 80)

print("""
WHAT PREDICTS GOOD TEAMFIGHTING (HIGH KDA)?
""")
kda_imp = feature_importance_results['KDA']['importance']
print(f"  #1: {kda_imp[0][0]} ({kda_imp[0][1]*100:.1f}%)")
print(f"  #2: {kda_imp[1][0]} ({kda_imp[1][1]*100:.1f}%)")
print(f"  #3: {kda_imp[2][0]} ({kda_imp[2][1]*100:.1f}%)")

print("""
WHAT PREDICTS HIGH DAMAGE EFFICIENCY (DAMAGE/DEATH)?
""")
dmg_imp = feature_importance_results['Damage_Per_Death']['importance']
print(f"  #1: {dmg_imp[0][0]} ({dmg_imp[0][1]*100:.1f}%)")
print(f"  #2: {dmg_imp[1][0]} ({dmg_imp[1][1]*100:.1f}%)")
print(f"  #3: {dmg_imp[2][0]} ({dmg_imp[2][1]*100:.1f}%)")

print("""
WHAT CORRELATES WITH DYING EARLY (SURVIVAL)?
""")
surv_imp = feature_importance_results['Early_Death_Rate']['importance']
print(f"  #1: {surv_imp[0][0]} ({surv_imp[0][1]*100:.1f}%)")
print(f"  #2: {surv_imp[1][0]} ({surv_imp[1][1]*100:.1f}%)")
print(f"  #3: {surv_imp[2][0]} ({surv_imp[2][1]*100:.1f}%)")

print("""
SURPRISING FINDINGS:
""")
# Find counter-intuitive correlations
for col1, col2, corr in correlations:
    if col1 == 'Priority_Target_Pct' and col2 == 'Early_Death_Rate':
        if corr > 0:
            print(f"  - Targeting carries INCREASES early deaths (r={corr:.2f}) - aggression is risky")
        else:
            print(f"  - Targeting carries DECREASES early deaths (r={corr:.2f}) - aggression pays off")
    if col1 == 'Avg_Fight_Movement' and 'KDA' in col2:
        print(f"  - Movement in fights correlates with KDA: r={corr:.2f}")

print("\n" + "=" * 80)
print("Analysis complete! Check the PNG files for visualizations.")
print("=" * 80)
