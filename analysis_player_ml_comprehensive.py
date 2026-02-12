"""
Comprehensive Player Analysis with ML
- Enhanced metrics
- Ahri E (Charm) analysis
- Player clustering
- Feature importance (Random Forest)
- PCA analysis
- Multi-sheet Excel output
"""

import json
import glob
from collections import defaultdict
import math
import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor
from sklearn.decomposition import PCA
import warnings
warnings.filterwarnings('ignore')

print("=" * 80)
print("COMPREHENSIVE PLAYER ANALYSIS WITH ML")
print("=" * 80)

# ============================================================================
# CONFIGURATION
# ============================================================================

# Known CC abilities (for CC proxy tracking)
CC_ABILITIES = {
    'AhriE': 'Ahri Charm',
    'NeekoE': 'Neeko Tangle-Barbs',
    'TaliyahW': 'Taliyah Seismic Shove',
    'TaliyahE': 'Taliyah Unraveled Earth',
    'ThreshQ': 'Thresh Death Sentence',
    'NautilusR': 'Nautilus Depth Charge',
    'NautilusQ': 'Nautilus Dredge Line',
    'LeonaR': 'Leona Solar Flare',
    'LeonaE': 'Leona Zenith Blade',
    'LeonaQ': 'Leona Shield of Daybreak',
    'RakanW': 'Rakan Grand Entrance',
    'RakanR': 'Rakan The Quickness',
    'AlistarQ': 'Alistar Pulverize',
    'AlistarW': 'Alistar Headbutt',
    'GalioW': 'Galio Shield of Durand',
    'GalioE': 'Galio Justice Punch',
    'OrianaR': 'Orianna Command Shockwave',
    'SejuaniR': 'Sejuani Glacial Prison',
    'GragasR': 'Gragas Explosive Cask',
    'GragasE': 'Gragas Body Slam',
    'RellR': 'Rell Magnet Storm',
    'RellW': 'Rell Ferromancy',
    'JarvanIVR': 'Jarvan IV Cataclysm',
    'ViR': 'Vi Assault and Battery',
    'MalphiteR': 'Malphite Unstoppable Force',
    'AmumuR': 'Amumu Curse of the Sad Mummy',
    'AmumuQ': 'Amumu Bandage Toss',
    'ShenE': 'Shen Shadow Dash',
    'PoppyR': 'Poppy Keepers Verdict',
    'PoppyE': 'Poppy Heroic Charge',
    'GwenR': 'Gwen Needlework',
    'AuroraR': 'Aurora Between Worlds',
    'AuroraE': 'Aurora The Weirding',
    'ViegoW': 'Viego Spectral Maw',
    'XinZhaoR': 'Xin Zhao Crescent Guard',
    'WukongR': 'Wukong Cyclone',
}

# Role mapping
def get_role(pid):
    role_map = {1: 'top', 2: 'jungle', 3: 'mid', 4: 'adc', 5: 'support',
                6: 'top', 7: 'jungle', 8: 'mid', 9: 'adc', 10: 'support'}
    return role_map.get(pid, 'unknown')

def is_priority_target(pid):
    return get_role(pid) in ['adc', 'mid']

def is_tank_role(pid):
    return get_role(pid) in ['top', 'support']

def get_team(pid):
    return 'blue' if pid <= 5 else 'red'

# ============================================================================
# DATA COLLECTION
# ============================================================================

player_stats = defaultdict(lambda: {
    'games': set(),
    'player_name': '',
    'team': '',
    'roles_played': defaultdict(int),
    'kills': 0,
    'deaths': 0,
    'assists': 0,
    'solo_kills': 0,
    'total_damage_dealt': 0,
    'damage_to_priority': 0,
    'damage_to_tanks': 0,
    'damage_to_jungle': 0,
    'ability_hits': 0,
    'auto_attack_hits': 0,
    'magic_damage': 0,
    'physical_damage': 0,
    'true_damage': 0,
    'skill_casts': defaultdict(int),
    'skill_hits': defaultdict(int),
    'kill_contributions': 0,
    'kill_damage_share': [],
    'early_deaths': 0,
    'late_deaths': 0,
    'death_fight_durations': [],
    'abilities_used': defaultdict(int),
    'champions': defaultdict(int),
    'fight_movements': [],
    # NEW: CC tracking
    'cc_hits': 0,
    'cc_hits_on_priority': 0,
    'cc_abilities_landed': defaultdict(int),
    # NEW: First death tracking
    'first_deaths_in_fights': 0,
    'fights_participated': 0,
    # NEW: Ahri-specific
    'ahri_games': 0,
    'ahri_e_hits': 0,
    'ahri_e_on_priority': 0,
    'ahri_e_led_to_kill': 0,  # E hit followed by kill within 10s
})

# Track all kills with timing for Ahri analysis
all_kills = []  # List of (game_id, game_time, killer, victim, assistants, death_recap)

files = sorted(glob.glob('lck_livestats/*_riot.jsonl'))
print(f"\nProcessing {len(files)} game files...")

for file_idx, filepath in enumerate(files):
    if (file_idx + 1) % 50 == 0:
        print(f"  {file_idx + 1}/{len(files)}...", flush=True)

    current_game_id = None
    player_mapping = {}
    champion_mapping = {}
    position_history = defaultdict(list)
    skill_casts_this_game = defaultdict(lambda: defaultdict(int))
    kills_this_game = []

    events = []
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                event = json.loads(line)
                events.append(event)

                game_id = event.get('gameID')
                if game_id:
                    current_game_id = game_id

                # Extract player mapping
                if event.get('rfc461Schema') == 'champ_select':
                    for team_key in ['teamOne', 'teamTwo']:
                        for p in event.get(team_key, []):
                            pid = p.get('participantID')
                            name = p.get('displayName') or p.get('gameName', '')
                            if pid and name:
                                player_mapping[pid] = name

                if 'participants' in event:
                    for p in event.get('participants', []):
                        pid = p.get('participantID')
                        name = p.get('playerName', '')
                        champ = p.get('championName', '')
                        if pid and name:
                            player_mapping[pid] = name
                        if pid and champ:
                            champion_mapping[pid] = champ
                        pos = p.get('position')
                        game_time = event.get('gameTime', 0)
                        if pos and game_time:
                            position_history[pid].append((game_time, pos.get('x', 0), pos.get('z', 0)))
            except:
                continue

    # Process events
    for event in events:
        schema = event.get('rfc461Schema', '')

        if schema == 'skill_used':
            pid = event.get('participant')
            slot = event.get('skillSlot')
            if pid and slot:
                skill_casts_this_game[pid][slot] += 1
                name = player_mapping.get(pid)
                if name:
                    player_stats[name]['skill_casts'][slot] += 1

        if schema == 'champion_kill' and 'deathRecap' in event:
            victim = event.get('victim')
            killer = event.get('killer')
            assistants = event.get('assistants', [])
            game_time = event.get('gameTime', 0)
            fight_duration = event.get('fightDuration', 0)

            if not (isinstance(victim, int) and 1 <= victim <= 10):
                continue

            # Store kill for Ahri analysis
            kills_this_game.append({
                'game_id': current_game_id,
                'game_time': game_time,
                'killer': killer,
                'victim': victim,
                'assistants': assistants,
                'death_recap': event.get('deathRecap', [])
            })

            # Record death
            victim_name = player_mapping.get(victim, f'P{victim}')
            if victim_name and not victim_name.startswith('P'):
                player_stats[victim_name]['deaths'] += 1
                player_stats[victim_name]['games'].add(current_game_id)
                player_stats[victim_name]['roles_played'][get_role(victim)] += 1
                if game_time / 1000 < 900:
                    player_stats[victim_name]['early_deaths'] += 1
                else:
                    player_stats[victim_name]['late_deaths'] += 1
                player_stats[victim_name]['death_fight_durations'].append(fight_duration)

            # Record kill
            if isinstance(killer, int) and 1 <= killer <= 10:
                killer_name = player_mapping.get(killer, f'P{killer}')
                if killer_name and not killer_name.startswith('P'):
                    player_stats[killer_name]['kills'] += 1
                    player_stats[killer_name]['games'].add(current_game_id)
                    player_stats[killer_name]['roles_played'][get_role(killer)] += 1
                    if len(assistants) == 0:
                        player_stats[killer_name]['solo_kills'] += 1

            # Record assists
            for assist_pid in assistants:
                if isinstance(assist_pid, int) and 1 <= assist_pid <= 10:
                    assist_name = player_mapping.get(assist_pid, f'P{assist_pid}')
                    if assist_name and not assist_name.startswith('P'):
                        player_stats[assist_name]['assists'] += 1
                        player_stats[assist_name]['games'].add(current_game_id)
                        player_stats[assist_name]['roles_played'][get_role(assist_pid)] += 1

            # Process deathRecap
            total_kill_damage = 0
            attacker_damage = defaultdict(int)

            for source in event.get('deathRecap', []):
                caster_id = source.get('casterId')
                if not (isinstance(caster_id, int) and 1 <= caster_id <= 10):
                    continue

                caster_name = player_mapping.get(caster_id, f'P{caster_id}')
                if caster_name.startswith('P'):
                    continue

                caster_champ = champion_mapping.get(caster_id, '')

                for hit in source.get('breakdown', []):
                    magic = hit.get('magicDmg', 0)
                    physical = hit.get('physicalDmg', 0)
                    true_dmg = hit.get('trueDmg', 0)
                    total_dmg = magic + physical + true_dmg
                    is_auto = hit.get('isAutoAttack', False)
                    ability_id = hit.get('datadragonID', '')

                    total_kill_damage += total_dmg
                    attacker_damage[caster_name] += total_dmg

                    player_stats[caster_name]['total_damage_dealt'] += total_dmg
                    player_stats[caster_name]['magic_damage'] += magic
                    player_stats[caster_name]['physical_damage'] += physical
                    player_stats[caster_name]['true_damage'] += true_dmg
                    player_stats[caster_name]['games'].add(current_game_id)

                    if is_priority_target(victim):
                        player_stats[caster_name]['damage_to_priority'] += total_dmg
                    elif is_tank_role(victim):
                        player_stats[caster_name]['damage_to_tanks'] += total_dmg
                    else:
                        player_stats[caster_name]['damage_to_jungle'] += total_dmg

                    if is_auto:
                        player_stats[caster_name]['auto_attack_hits'] += 1
                    else:
                        player_stats[caster_name]['ability_hits'] += 1
                        if ability_id:
                            if ability_id.endswith('Q') or 'Q' in ability_id[-3:]:
                                player_stats[caster_name]['skill_hits'][1] += 1
                            elif ability_id.endswith('W') or 'W' in ability_id[-3:]:
                                player_stats[caster_name]['skill_hits'][2] += 1
                            elif ability_id.endswith('E') or 'E' in ability_id[-3:]:
                                player_stats[caster_name]['skill_hits'][3] += 1
                            elif ability_id.endswith('R') or 'R' in ability_id[-3:]:
                                player_stats[caster_name]['skill_hits'][4] += 1

                    if ability_id:
                        player_stats[caster_name]['abilities_used'][ability_id] += 1

                        # CC tracking
                        if ability_id in CC_ABILITIES:
                            player_stats[caster_name]['cc_hits'] += 1
                            player_stats[caster_name]['cc_abilities_landed'][ability_id] += 1
                            if is_priority_target(victim):
                                player_stats[caster_name]['cc_hits_on_priority'] += 1

                        # Ahri E specific tracking
                        if ability_id == 'AhriE':
                            player_stats[caster_name]['ahri_e_hits'] += 1
                            if is_priority_target(victim):
                                player_stats[caster_name]['ahri_e_on_priority'] += 1

            # Damage share
            if total_kill_damage > 0:
                for attacker_name, dmg in attacker_damage.items():
                    share = dmg / total_kill_damage
                    player_stats[attacker_name]['kill_contributions'] += 1
                    player_stats[attacker_name]['kill_damage_share'].append(share)

            # Movement tracking
            kill_time = game_time
            window = 5000
            participants_involved = [killer] if isinstance(killer, int) else []
            participants_involved.extend(assistants)
            participants_involved.append(victim)

            for pid in participants_involved:
                if not (isinstance(pid, int) and 1 <= pid <= 10):
                    continue
                name = player_mapping.get(pid)
                if not name or name.startswith('P'):
                    continue
                positions_in_window = [(t, x, z) for t, x, z in position_history.get(pid, [])
                                      if kill_time - window <= t <= kill_time]
                if len(positions_in_window) >= 2:
                    total_movement = 0
                    for i in range(1, len(positions_in_window)):
                        dx = positions_in_window[i][1] - positions_in_window[i-1][1]
                        dz = positions_in_window[i][2] - positions_in_window[i-1][2]
                        total_movement += math.sqrt(dx*dx + dz*dz)
                    player_stats[name]['fight_movements'].append(total_movement)

    # Ahri E -> Kill analysis (check if E hit led to kill within 10s)
    for kill in kills_this_game:
        for source in kill['death_recap']:
            caster_id = source.get('casterId')
            caster_name = player_mapping.get(caster_id)
            if not caster_name:
                continue
            for hit in source.get('breakdown', []):
                if hit.get('datadragonID') == 'AhriE':
                    # Check if there's a kill within 10s after this
                    kill_time = kill['game_time']
                    for future_kill in kills_this_game:
                        time_diff = (future_kill['game_time'] - kill_time) / 1000
                        if 0 < time_diff <= 10:
                            player_stats[caster_name]['ahri_e_led_to_kill'] += 1
                            break

    # Track champion games
    for pid, champ in champion_mapping.items():
        name = player_mapping.get(pid)
        if name and champ:
            player_stats[name]['champions'][champ] += 1
            if champ == 'Ahri':
                player_stats[name]['ahri_games'] += 1

    all_kills.extend(kills_this_game)

print(f"\nTotal unique players: {len(player_stats)}")
print(f"Total kills analyzed: {len(all_kills)}")

# ============================================================================
# CALCULATE DERIVED METRICS
# ============================================================================

print("\nCalculating derived metrics...")

for name, stats in player_stats.items():
    games = len(stats['games']) if stats['games'] else 1
    stats['games_count'] = games

    if stats['roles_played']:
        stats['primary_role'] = max(stats['roles_played'].items(), key=lambda x: x[1])[0]
    else:
        stats['primary_role'] = 'unknown'

    deaths = max(1, stats['deaths'])
    kills = stats['kills']
    assists = stats['assists']

    # Basic metrics
    stats['kda'] = (kills + assists) / deaths
    stats['kd'] = kills / deaths

    # Damage metrics
    hits = stats['ability_hits'] + stats['auto_attack_hits']
    stats['damage_per_hit'] = stats['total_damage_dealt'] / max(1, hits)
    stats['damage_per_death'] = stats['total_damage_dealt'] / deaths

    # Target selection
    total_target_dmg = stats['damage_to_priority'] + stats['damage_to_tanks'] + stats['damage_to_jungle']
    if total_target_dmg > 0:
        stats['priority_focus_pct'] = stats['damage_to_priority'] / total_target_dmg * 100
        stats['tank_focus_pct'] = stats['damage_to_tanks'] / total_target_dmg * 100
    else:
        stats['priority_focus_pct'] = 0
        stats['tank_focus_pct'] = 0

    # Kill contribution
    if stats['kill_damage_share']:
        stats['avg_kill_share'] = sum(stats['kill_damage_share']) / len(stats['kill_damage_share']) * 100
    else:
        stats['avg_kill_share'] = 0

    # Solo/survival metrics
    stats['solo_kill_rate'] = stats['solo_kills'] / max(1, kills) * 100
    stats['early_death_rate'] = stats['early_deaths'] / deaths * 100

    if stats['death_fight_durations']:
        stats['avg_death_fight_duration'] = sum(stats['death_fight_durations']) / len(stats['death_fight_durations'])
    else:
        stats['avg_death_fight_duration'] = 0

    # Movement
    if stats['fight_movements']:
        stats['avg_fight_movement'] = sum(stats['fight_movements']) / len(stats['fight_movements'])
    else:
        stats['avg_fight_movement'] = 0

    # NEW METRICS
    # Kill Participation (proxy - contributions / games * team_avg_kills)
    stats['kill_participation'] = stats['kill_contributions'] / max(1, games)

    # Safety-Adjusted Damage = Damage * (1 - EarlyDeath%)
    stats['safety_adjusted_damage'] = stats['total_damage_dealt'] * (1 - stats['early_death_rate'] / 100)

    # Aggression Score = Priority% * Dmg/Hit / 1000
    stats['aggression_score'] = stats['priority_focus_pct'] * stats['damage_per_hit'] / 1000

    # Risk/Reward Ratio = (K+A) / Deaths * Priority%
    stats['risk_reward_ratio'] = (kills + assists) / deaths * stats['priority_focus_pct'] / 100

    # CC metrics
    stats['cc_hit_rate'] = stats['cc_hits'] / max(1, games)
    if stats['cc_hits'] > 0:
        stats['cc_priority_pct'] = stats['cc_hits_on_priority'] / stats['cc_hits'] * 100
    else:
        stats['cc_priority_pct'] = 0

    # Ahri E metrics
    if stats['ahri_e_hits'] > 0:
        stats['ahri_e_priority_pct'] = stats['ahri_e_on_priority'] / stats['ahri_e_hits'] * 100
        stats['ahri_e_kill_conversion'] = stats['ahri_e_led_to_kill'] / stats['ahri_e_hits'] * 100
    else:
        stats['ahri_e_priority_pct'] = 0
        stats['ahri_e_kill_conversion'] = 0

# ============================================================================
# FILTER QUALIFIED PLAYERS
# ============================================================================

qualified = {k: v for k, v in player_stats.items() if (v['kills'] + v['deaths']) >= 10}
print(f"Qualified players (10+ kill/death events): {len(qualified)}")

# ============================================================================
# CLUSTERING
# ============================================================================

print("\nRunning K-means clustering...")

# Features for clustering
cluster_features = ['priority_focus_pct', 'early_death_rate', 'solo_kill_rate',
                   'avg_kill_share', 'damage_per_hit', 'avg_fight_movement',
                   'damage_per_death', 'kda']

# Build feature matrix
feature_data = []
player_names = []
for name, stats in qualified.items():
    row = [stats.get(f, 0) for f in cluster_features]
    feature_data.append(row)
    player_names.append(name)

X = np.array(feature_data)
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# K-means with 5 clusters
kmeans = KMeans(n_clusters=5, random_state=42, n_init=10)
clusters = kmeans.fit_predict(X_scaled)

# Add cluster labels to stats
for i, name in enumerate(player_names):
    qualified[name]['cluster'] = int(clusters[i])

# Analyze clusters
cluster_profiles = defaultdict(list)
for name, stats in qualified.items():
    cluster_profiles[stats['cluster']].append(stats)

print("\nCluster Analysis:")
cluster_names = {}
for c in range(5):
    members = cluster_profiles[c]
    if not members:
        continue
    avg_kda = np.mean([m['kda'] for m in members])
    avg_priority = np.mean([m['priority_focus_pct'] for m in members])
    avg_early_death = np.mean([m['early_death_rate'] for m in members])
    avg_solo = np.mean([m['solo_kill_rate'] for m in members])
    avg_dmg_death = np.mean([m['damage_per_death'] for m in members])

    # Name the cluster based on characteristics
    if avg_kda > 4 and avg_early_death < 20:
        cluster_names[c] = "Safe Carry"
    elif avg_priority > 33 and avg_kda > 3:
        cluster_names[c] = "Aggressive Carry"
    elif avg_solo > 6:
        cluster_names[c] = "Solo Player"
    elif avg_early_death > 22:
        cluster_names[c] = "High Risk"
    else:
        cluster_names[c] = "Team Player"

    print(f"  Cluster {c} ({cluster_names[c]}): {len(members)} players, KDA={avg_kda:.2f}, Priority={avg_priority:.1f}%, EarlyDeath={avg_early_death:.1f}%")

for name in qualified:
    qualified[name]['cluster_name'] = cluster_names.get(qualified[name]['cluster'], 'Unknown')

# ============================================================================
# RANDOM FOREST FEATURE IMPORTANCE
# ============================================================================

print("\nTraining Random Forest for feature importance...")

# Features for prediction
rf_features = ['priority_focus_pct', 'tank_focus_pct', 'early_death_rate',
               'solo_kill_rate', 'avg_kill_share', 'damage_per_hit',
               'avg_fight_movement', 'damage_per_death', 'cc_hit_rate',
               'aggression_score', 'risk_reward_ratio']

X_rf = []
y_rf = []  # Target: KDA
for name, stats in qualified.items():
    row = [stats.get(f, 0) for f in rf_features]
    X_rf.append(row)
    y_rf.append(stats['kda'])

X_rf = np.array(X_rf)
y_rf = np.array(y_rf)

rf = RandomForestRegressor(n_estimators=100, random_state=42, max_depth=10)
rf.fit(X_rf, y_rf)

feature_importance = dict(zip(rf_features, rf.feature_importances_))
sorted_importance = sorted(feature_importance.items(), key=lambda x: -x[1])

print("\nFeature Importance (predicting KDA):")
for feat, imp in sorted_importance:
    print(f"  {feat}: {imp:.4f}")

# ============================================================================
# PCA ANALYSIS
# ============================================================================

print("\nRunning PCA...")

pca = PCA(n_components=3)
X_pca = pca.fit_transform(X_scaled)

print(f"Explained variance ratio: {pca.explained_variance_ratio_}")
print(f"Total variance explained by 3 components: {sum(pca.explained_variance_ratio_):.2%}")

# Add PCA components to stats
for i, name in enumerate(player_names):
    qualified[name]['pca_1'] = float(X_pca[i, 0])
    qualified[name]['pca_2'] = float(X_pca[i, 1])
    qualified[name]['pca_3'] = float(X_pca[i, 2])

# ============================================================================
# AHRI E ANALYSIS
# ============================================================================

print("\nAhri E (Charm) Analysis for Mid Laners...")

ahri_players = []
for name, stats in qualified.items():
    if stats['ahri_games'] > 0 and stats['primary_role'] == 'mid':
        # Calculate E casts (slot 3)
        e_casts = stats['skill_casts'].get(3, 0)
        ahri_players.append({
            'Player': name,
            'Ahri Games': stats['ahri_games'],
            'E Casts': e_casts,
            'E Hits': stats['ahri_e_hits'],
            'E Hit Rate %': stats['ahri_e_hits'] / max(1, e_casts) * 100 if e_casts > 0 else 0,
            'E on Priority %': stats['ahri_e_priority_pct'],
            'E -> Kill %': stats['ahri_e_kill_conversion'],
        })

ahri_df = pd.DataFrame(ahri_players)
if len(ahri_df) > 0:
    ahri_df = ahri_df.sort_values('E Hits', ascending=False)
    print(ahri_df.to_string(index=False))

# ============================================================================
# CREATE EXCEL OUTPUT
# ============================================================================

print("\nGenerating Excel file...")

from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

# Prepare main dataframe
records = []
for name, stats in qualified.items():
    top_abilities = ', '.join([f'{ab[0]}' for ab in sorted(stats['abilities_used'].items(), key=lambda x: -x[1])[:3]])
    top_champs = ', '.join(sorted(stats['champions'].keys(), key=lambda x: -stats['champions'][x])[:3])

    records.append({
        'Player': name,
        'Role': stats['primary_role'].upper(),
        'Cluster': stats.get('cluster_name', ''),
        'Games': stats['games_count'],
        'Kills': stats['kills'],
        'Deaths': stats['deaths'],
        'Assists': stats['assists'],
        'KDA': round(stats['kda'], 2),
        'Solo Kills': stats['solo_kills'],
        'Solo Kill %': round(stats['solo_kill_rate'], 1),
        'Priority Target %': round(stats['priority_focus_pct'], 1),
        'Tank Focus %': round(stats['tank_focus_pct'], 1),
        'Damage/Hit': round(stats['damage_per_hit'], 1),
        'Damage/Death': round(stats['damage_per_death'], 0),
        'Total Damage': stats['total_damage_dealt'],
        'Early Death %': round(stats['early_death_rate'], 1),
        'Avg Fight Duration': round(stats['avg_death_fight_duration'], 1),
        'Avg Fight Movement': round(stats['avg_fight_movement'], 0),
        'Kill Contribution %': round(stats['avg_kill_share'], 1),
        'Safety-Adj Damage': round(stats['safety_adjusted_damage'], 0),
        'Aggression Score': round(stats['aggression_score'], 2),
        'Risk/Reward': round(stats['risk_reward_ratio'], 2),
        'CC Hits/Game': round(stats['cc_hit_rate'], 1),
        'CC Priority %': round(stats['cc_priority_pct'], 1),
        'PCA 1': round(stats.get('pca_1', 0), 2),
        'PCA 2': round(stats.get('pca_2', 0), 2),
        'Top Abilities': top_abilities,
        'Top Champions': top_champs,
    })

df = pd.DataFrame(records)
df = df.sort_values('Kills', ascending=False)

# Feature importance dataframe
fi_records = [{'Feature': f, 'Importance': round(imp, 4), 'Rank': i+1}
              for i, (f, imp) in enumerate(sorted_importance)]
fi_df = pd.DataFrame(fi_records)

# Metrics dictionary
metrics_dict = [
    {'Metric': 'KDA', 'Formula': '(Kills + Assists) / Deaths', 'Meaning': 'Overall combat effectiveness'},
    {'Metric': 'Solo Kill %', 'Formula': 'Solo Kills / Total Kills * 100', 'Meaning': '1v1 outplay capability'},
    {'Metric': 'Priority Target %', 'Formula': 'Damage to ADC+Mid / Total Damage * 100', 'Meaning': 'Focus on high-value targets'},
    {'Metric': 'Tank Focus %', 'Formula': 'Damage to Top+Support / Total Damage * 100', 'Meaning': 'Focus on frontline targets'},
    {'Metric': 'Damage/Hit', 'Formula': 'Total Damage / (Ability Hits + Auto Hits)', 'Meaning': 'Damage efficiency per action'},
    {'Metric': 'Damage/Death', 'Formula': 'Total Damage / Deaths', 'Meaning': 'Value generated before dying'},
    {'Metric': 'Early Death %', 'Formula': 'Deaths before 15min / Total Deaths * 100', 'Meaning': 'Vulnerability in early game'},
    {'Metric': 'Avg Fight Duration', 'Formula': 'Mean of fight durations before dying (seconds)', 'Meaning': 'Survival time in fights'},
    {'Metric': 'Avg Fight Movement', 'Formula': 'Mean distance traveled during 5s kill windows', 'Meaning': 'Positioning agility in fights'},
    {'Metric': 'Kill Contribution %', 'Formula': 'Avg % of total damage in kills participated', 'Meaning': 'Share of damage in team kills'},
    {'Metric': 'Safety-Adj Damage', 'Formula': 'Total Damage * (1 - Early Death %)', 'Meaning': 'Damage weighted by survival'},
    {'Metric': 'Aggression Score', 'Formula': 'Priority Target % * Damage/Hit / 1000', 'Meaning': 'Aggressive carry-hunting tendency'},
    {'Metric': 'Risk/Reward', 'Formula': '(K+A) / Deaths * Priority Target % / 100', 'Meaning': 'Balance of aggression and survival'},
    {'Metric': 'CC Hits/Game', 'Formula': 'CC ability hits / Games played', 'Meaning': 'CC landing frequency'},
    {'Metric': 'CC Priority %', 'Formula': 'CC hits on ADC+Mid / Total CC hits * 100', 'Meaning': 'CC focus on carries'},
    {'Metric': 'Ahri E Hit Rate %', 'Formula': 'Ahri E hits / Ahri E casts * 100', 'Meaning': 'Charm accuracy'},
    {'Metric': 'Ahri E Priority %', 'Formula': 'E hits on ADC+Mid / Total E hits * 100', 'Meaning': 'Charm target selection'},
    {'Metric': 'Ahri E -> Kill %', 'Formula': 'E hits followed by kill in 10s / Total E hits * 100', 'Meaning': 'Charm-to-kill conversion'},
]
metrics_df = pd.DataFrame(metrics_dict)

# Correlation matrix
corr_features = ['KDA', 'Solo Kill %', 'Priority Target %', 'Early Death %',
                 'Damage/Hit', 'Kill Contribution %', 'Avg Fight Movement']
corr_df = df[corr_features].corr().round(2)

# Write to Excel
with pd.ExcelWriter('LCK_Player_Analysis_ML.xlsx', engine='openpyxl') as writer:
    # All players
    df.to_excel(writer, sheet_name='All Players', index=False)

    # Role-specific sheets
    for role in ['ADC', 'MID', 'JUNGLE', 'TOP', 'SUPPORT']:
        role_df = df[df['Role'] == role].copy()
        if len(role_df) > 0:
            role_df.to_excel(writer, sheet_name=role, index=False)

    # Clusters
    cluster_df = df.sort_values(['Cluster', 'KDA'], ascending=[True, False])
    cluster_df.to_excel(writer, sheet_name='By Cluster', index=False)

    # Feature importance
    fi_df.to_excel(writer, sheet_name='Feature Importance', index=False)

    # Metrics dictionary
    metrics_df.to_excel(writer, sheet_name='Metrics Dictionary', index=False)

    # Correlations
    corr_df.to_excel(writer, sheet_name='Correlations')

    # Ahri analysis
    if len(ahri_df) > 0:
        ahri_df.to_excel(writer, sheet_name='Ahri E Analysis', index=False)

    # Format all sheets
    workbook = writer.book
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )

    for sheet_name in writer.sheets:
        ws = writer.sheets[sheet_name]
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center')
        ws.freeze_panes = 'B2' if sheet_name != 'Correlations' else 'B2'
        ws.auto_filter.ref = ws.dimensions

print("\n" + "=" * 80)
print("ANALYSIS COMPLETE!")
print("=" * 80)
print(f"\nOutput: LCK_Player_Analysis_ML.xlsx")
print(f"\nSheets included:")
print("  - All Players (53 players, all metrics)")
print("  - ADC, MID, JUNGLE, TOP, SUPPORT (role-specific)")
print("  - By Cluster (5 playstyle archetypes)")
print("  - Feature Importance (what predicts good KDA)")
print("  - Metrics Dictionary (formulas and meanings)")
print("  - Correlations (metric relationships)")
print("  - Ahri E Analysis (mid laners on Ahri)")
