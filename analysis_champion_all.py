"""
Complete Champion Performance Analysis - Full Stats with Time Slices
=====================================================================
Processes all games and exports comprehensive stats to Excel.

Includes ALL metrics from LCK_Player_Analysis_ML plus:
- Time Slices: Early (0-10m), Mid (10-20m), Late (20+m), Full Game
- Per-ability breakdown: Q/W/E/R casts, hits, damage, kill conversion
- Target selection: % damage to each role
- Fight dynamics: Duration, win rate, coordination

Output: LCK_Champion_Performance_Full.xlsx
"""

import json
import glob
import math
from collections import defaultdict
import pandas as pd
import numpy as np

print("=" * 80)
print("COMPREHENSIVE CHAMPION PERFORMANCE ANALYSIS")
print("With Time Slices & All ML Metrics")
print("=" * 80)

# ============================================================================
# CONFIGURATION
# ============================================================================

EARLY_END = 10 * 60 * 1000      # 10 minutes
MID_END = 20 * 60 * 1000        # 20 minutes

# Known CC abilities
CC_ABILITIES = {
    'AhriE', 'NeekoE', 'TaliyahW', 'TaliyahE', 'ThreshQ', 'NautilusR', 'NautilusQ',
    'LeonaR', 'LeonaE', 'LeonaQ', 'RakanW', 'RakanR', 'AlistarQ', 'AlistarW',
    'GalioW', 'GalioE', 'OrianaR', 'SejuaniR', 'GragasR', 'GragasE', 'RellR',
    'RellW', 'JarvanIVR', 'ViR', 'MalphiteR', 'AmumuR', 'AmumuQ', 'ShenE',
    'PoppyR', 'PoppyE', 'GwenR', 'AuroraR', 'AuroraE', 'ViegoW', 'XinZhaoR',
    'WukongR', 'AsheR', 'VarusR', 'JhinW', 'CaitlynW', 'JinxE', 'MorganaQ',
    'LuxQ', 'SyndraE', 'VexR', 'ZoeE', 'TwistedFateW',
}

def get_role(pid):
    role_map = {1: 'TOP', 2: 'JUNGLE', 3: 'MID', 4: 'ADC', 5: 'SUPPORT',
                6: 'TOP', 7: 'JUNGLE', 8: 'MID', 9: 'ADC', 10: 'SUPPORT'}
    return role_map.get(pid, 'UNKNOWN')

def is_priority_target(pid):
    return get_role(pid) in ['ADC', 'MID']

def is_tank_target(pid):
    return get_role(pid) in ['TOP', 'JUNGLE', 'SUPPORT']

def get_time_slice(game_time_ms):
    if game_time_ms < EARLY_END:
        return 'early'
    elif game_time_ms < MID_END:
        return 'mid'
    else:
        return 'late'

def get_ability_slot(ability_id):
    if not ability_id:
        return None
    if ability_id.endswith('Q') or 'Q' in ability_id[-3:]:
        return 'Q'
    elif ability_id.endswith('W') or 'W' in ability_id[-3:]:
        return 'W'
    elif ability_id.endswith('E') or 'E' in ability_id[-3:]:
        return 'E'
    elif ability_id.endswith('R') or 'R' in ability_id[-3:]:
        return 'R'
    return None

# ============================================================================
# DATA STRUCTURES
# ============================================================================

def create_time_slice_stats():
    return {
        # Basic
        'kills': 0,
        'deaths': 0,
        'assists': 0,
        'solo_kills': 0,

        # Damage
        'total_damage': 0,
        'magic_damage': 0,
        'physical_damage': 0,
        'true_damage': 0,
        'auto_damage': 0,
        'ability_damage': 0,
        'burst_damage': 0,

        # Target selection
        'damage_to_ADC': 0,
        'damage_to_MID': 0,
        'damage_to_SUPPORT': 0,
        'damage_to_JUNGLE': 0,
        'damage_to_TOP': 0,
        'damage_to_priority': 0,  # ADC + MID
        'damage_to_tanks': 0,     # TOP + JNG + SUP

        # Per-ability stats
        'Q_casts': 0, 'Q_hits': 0, 'Q_damage': 0,
        'W_casts': 0, 'W_hits': 0, 'W_damage': 0,
        'E_casts': 0, 'E_hits': 0, 'E_damage': 0,
        'R_casts': 0, 'R_hits': 0, 'R_damage': 0,

        # Total ability hits (for damage/hit)
        'total_ability_hits': 0,

        # CC stats
        'cc_hits': 0,
        'cc_to_kill': 0,
        'cc_on_priority': 0,  # CC hits on ADC/MID

        # Fight dynamics
        'fights_participated': 0,
        'fights_won': 0,
        'total_attackers_on_kills': 0,
        'kill_events': 0,
        'total_fight_duration': 0,
        'fight_count': 0,
    }

def create_player_champion_data():
    return {
        'games': [],
        'game_results': [],
        'role': None,
        'team': None,

        'early': create_time_slice_stats(),
        'mid': create_time_slice_stats(),
        'late': create_time_slice_stats(),
        'full': create_time_slice_stats(),

        # For kill contribution calc (per game)
        'team_kills_per_game': [],  # Total kills by player's team each game
        'player_ka_per_game': [],   # Player's (kills + assists) each game

        # Kill conversion tracking
        'ability_hits_times': defaultdict(list),
        'kills_times': [],

        # Fight movement tracking
        'fight_movements': [],
    }

# ============================================================================
# DATA COLLECTION
# ============================================================================

print("\nProcessing game files...")

player_champion_data = defaultdict(lambda: defaultdict(create_player_champion_data))

files = sorted(glob.glob('lck_livestats/*_riot.jsonl'))
print(f"Found {len(files)} game files")

for file_idx, filepath in enumerate(files):
    if (file_idx + 1) % 50 == 0:
        print(f"  {file_idx + 1}/{len(files)}...", flush=True)

    current_game_id = filepath
    player_mapping = {}
    champion_mapping = {}
    team_name_mapping = {}

    skill_casts_by_time = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    kills_this_game = []
    game_winner = None

    fight_results = defaultdict(lambda: {'wins': 0, 'losses': 0})

    # Team kills tracking
    team_kills = {'teamOne': 0, 'teamTwo': 0}

    # Position tracking for fight movement
    position_history = defaultdict(list)

    events = []
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                event = json.loads(line)
                events.append(event)

                if event.get('rfc461Schema') == 'champ_select':
                    for team_key in ['teamOne', 'teamTwo']:
                        for p in event.get(team_key, []):
                            pid = p.get('participantID')
                            name = p.get('displayName') or p.get('gameName', '')
                            champ = p.get('selectedChampion', '')
                            if pid and name:
                                player_mapping[pid] = name
                            if pid and champ:
                                champion_mapping[pid] = champ

                if 'participants' in event:
                    for p in event.get('participants', []):
                        pid = p.get('participantID')
                        name = p.get('playerName', '')
                        champ = p.get('championName', '')
                        team = p.get('teamName', '')
                        if pid and name:
                            player_mapping[pid] = name
                        if pid and champ:
                            champion_mapping[pid] = champ
                        if pid and team:
                            team_name_mapping[pid] = team

                if event.get('rfc461Schema') == 'game_end':
                    # winningTeam: 100 = blue (pids 1-5), 200 = red (pids 6-10)
                    game_winner = event.get('winningTeam')

            except:
                continue

    # Process events
    for event in events:
        schema = event.get('rfc461Schema', '')
        game_time = event.get('gameTime', 0)
        time_slice = get_time_slice(game_time)

        # Skill casts
        if schema == 'skill_used':
            pid = event.get('participant')
            slot = event.get('skillSlot')
            if pid and slot:
                slot_map = {1: 'Q', 2: 'W', 3: 'E', 4: 'R'}
                slot_name = slot_map.get(slot)
                if slot_name:
                    skill_casts_by_time[pid][time_slice][slot_name] += 1
                    skill_casts_by_time[pid]['full'][slot_name] += 1

        # Track positions for fight movement
        if schema == 'stats_update':
            for p in event.get('participants', []):
                pid = p.get('participantID')
                pos = p.get('position', {})
                if pid and pos:
                    position_history[pid].append((game_time, pos.get('x', 0), pos.get('z', 0)))

        # Champion kills
        if schema == 'champion_kill' and 'deathRecap' in event:
            victim = event.get('victim')
            killer = event.get('killer')
            assistants = event.get('assistants', [])
            fight_duration = event.get('fightDuration', 0)

            if not (isinstance(victim, int) and 1 <= victim <= 10):
                continue

            victim_role = get_role(victim)
            is_burst = fight_duration < 3

            # Track team kills
            if isinstance(killer, int) and 1 <= killer <= 10:
                killer_team = 'teamOne' if killer <= 5 else 'teamTwo'
                team_kills[killer_team] += 1

            kills_this_game.append({
                'time': game_time,
                'time_slice': time_slice,
                'killer': killer,
                'victim': victim,
                'victim_role': victim_role,
                'victim_is_priority': is_priority_target(victim),
                'assistants': assistants,
                'fight_duration': fight_duration,
                'is_burst': is_burst,
                'death_recap': event.get('deathRecap', []),
                'num_attackers': 1 + len(assistants),
            })

            # Track fight outcomes
            participants = [killer] if isinstance(killer, int) else []
            participants.extend(assistants)
            for p in participants:
                if isinstance(p, int) and 1 <= p <= 10:
                    fight_results[p]['wins'] += 1

            fight_results[victim]['losses'] += 1

    # Aggregate stats for each player-champion
    for pid, champ in champion_mapping.items():
        name = player_mapping.get(pid)
        if not name or not champ:
            continue

        data = player_champion_data[name][champ]
        data['games'].append(current_game_id)
        data['role'] = get_role(pid)
        data['team'] = team_name_mapping.get(pid, '')

        # Win/loss (winningTeam: 100 = blue/pids 1-5, 200 = red/pids 6-10)
        player_team_id = 100 if pid <= 5 else 200
        player_team = 'teamOne' if pid <= 5 else 'teamTwo'
        won = (player_team_id == game_winner) if game_winner else None
        if won is not None:
            data['game_results'].append(won)

        # Track team kills and player KA for kill contribution
        data['team_kills_per_game'].append(team_kills[player_team])

        # Calculate player's K+A this game
        player_kills = 0
        player_assists = 0
        for kill in kills_this_game:
            if kill['killer'] == pid:
                player_kills += 1
            if pid in kill['assistants']:
                player_assists += 1
        data['player_ka_per_game'].append(player_kills + player_assists)

        # Add skill casts
        for ts in ['early', 'mid', 'late', 'full']:
            for slot in ['Q', 'W', 'E', 'R']:
                data[ts][f'{slot}_casts'] += skill_casts_by_time[pid][ts][slot]

        # Add fight dynamics
        data['full']['fights_participated'] += fight_results[pid]['wins'] + fight_results[pid]['losses']
        data['full']['fights_won'] += fight_results[pid]['wins']

        # Calculate fight movement for this player in this game
        for kill in kills_this_game:
            kill_time = kill['time']
            window = 5000  # 5 second window
            # Check if this player was involved
            involved = (kill['killer'] == pid) or (pid in kill['assistants']) or (kill['victim'] == pid)
            if involved:
                positions_in_window = [(t, x, z) for t, x, z in position_history.get(pid, [])
                                      if kill_time - window <= t <= kill_time]
                if len(positions_in_window) >= 2:
                    total_movement = 0
                    for i in range(1, len(positions_in_window)):
                        dx = positions_in_window[i][1] - positions_in_window[i-1][1]
                        dz = positions_in_window[i][2] - positions_in_window[i-1][2]
                        total_movement += math.sqrt(dx*dx + dz*dz)
                    data['fight_movements'].append(total_movement)

        # Process kills for this player
        for kill in kills_this_game:
            ts = kill['time_slice']
            victim_role = kill['victim_role']

            # Kills
            if kill['killer'] == pid:
                data[ts]['kills'] += 1
                data['full']['kills'] += 1
                data[ts]['total_attackers_on_kills'] += kill['num_attackers']
                data['full']['total_attackers_on_kills'] += kill['num_attackers']
                data[ts]['kill_events'] += 1
                data['full']['kill_events'] += 1

                # Fight duration tracking
                data[ts]['total_fight_duration'] += kill['fight_duration']
                data['full']['total_fight_duration'] += kill['fight_duration']
                data[ts]['fight_count'] += 1
                data['full']['fight_count'] += 1

                if len(kill['assistants']) == 0:
                    data[ts]['solo_kills'] += 1
                    data['full']['solo_kills'] += 1

                data['kills_times'].append((current_game_id, kill['time']))

            # Deaths
            if kill['victim'] == pid:
                data[ts]['deaths'] += 1
                data['full']['deaths'] += 1

            # Assists
            if pid in kill['assistants']:
                data[ts]['assists'] += 1
                data['full']['assists'] += 1

                # Also track fight duration for assists
                data[ts]['total_fight_duration'] += kill['fight_duration']
                data['full']['total_fight_duration'] += kill['fight_duration']
                data[ts]['fight_count'] += 1
                data['full']['fight_count'] += 1

            # Damage dealt by this player
            for source in kill['death_recap']:
                if source.get('casterId') != pid:
                    continue

                for hit in source.get('breakdown', []):
                    magic = hit.get('magicDmg', 0)
                    physical = hit.get('physicalDmg', 0)
                    true_dmg = hit.get('trueDmg', 0)
                    total = magic + physical + true_dmg
                    is_auto = hit.get('isAutoAttack', False)
                    ability_id = hit.get('datadragonID', '')
                    ability_slot = get_ability_slot(ability_id)

                    # Basic damage
                    data[ts]['total_damage'] += total
                    data['full']['total_damage'] += total
                    data[ts]['magic_damage'] += magic
                    data['full']['magic_damage'] += magic
                    data[ts]['physical_damage'] += physical
                    data['full']['physical_damage'] += physical
                    data[ts]['true_damage'] += true_dmg
                    data['full']['true_damage'] += true_dmg

                    if is_auto:
                        data[ts]['auto_damage'] += total
                        data['full']['auto_damage'] += total
                    else:
                        data[ts]['ability_damage'] += total
                        data['full']['ability_damage'] += total
                        data[ts]['total_ability_hits'] += 1
                        data['full']['total_ability_hits'] += 1

                    # Burst damage
                    if kill['is_burst']:
                        data[ts]['burst_damage'] += total
                        data['full']['burst_damage'] += total

                    # Target selection by role
                    target_key = f'damage_to_{victim_role}'
                    data[ts][target_key] += total
                    data['full'][target_key] += total

                    # Priority and tank damage
                    if kill['victim_is_priority']:
                        data[ts]['damage_to_priority'] += total
                        data['full']['damage_to_priority'] += total
                    if is_tank_target(kill['victim']):
                        data[ts]['damage_to_tanks'] += total
                        data['full']['damage_to_tanks'] += total

                    # Per-ability damage and hits
                    if ability_slot:
                        data[ts][f'{ability_slot}_hits'] += 1
                        data['full'][f'{ability_slot}_hits'] += 1
                        data[ts][f'{ability_slot}_damage'] += total
                        data['full'][f'{ability_slot}_damage'] += total

                        data['ability_hits_times'][ability_slot].append((current_game_id, kill['time']))

                    # CC tracking
                    if ability_id in CC_ABILITIES:
                        data[ts]['cc_hits'] += 1
                        data['full']['cc_hits'] += 1

                        # CC on priority target
                        if kill['victim_is_priority']:
                            data[ts]['cc_on_priority'] += 1
                            data['full']['cc_on_priority'] += 1

                        # Check if CC led to kill within 5s
                        cc_time = kill['time']
                        for future_kill in kills_this_game:
                            time_diff = (future_kill['time'] - cc_time) / 1000
                            if 0 < time_diff <= 5:
                                data[ts]['cc_to_kill'] += 1
                                data['full']['cc_to_kill'] += 1
                                break

print(f"\nProcessing complete!")

# ============================================================================
# CALCULATE DERIVED METRICS
# ============================================================================

print("\nCalculating derived metrics...")

def calculate_metrics(data, time_slice):
    stats = data[time_slice]
    n_games = len(data['games'])

    def safe_div(a, b, default=0):
        return a / b if b > 0 else default

    deaths_safe = max(1, stats['deaths'])

    # Calculate kill contribution %
    total_team_kills = sum(data['team_kills_per_game'])
    total_player_ka = sum(data['player_ka_per_game'])
    kill_contribution = safe_div(total_player_ka, total_team_kills, 0) * 100

    # Calculate early death % (for full game only)
    early_deaths = data['early']['deaths']
    total_deaths = stats['deaths']
    early_death_pct = safe_div(early_deaths, total_deaths, 0) * 100 if time_slice == 'full' else 0

    # Death rate for safety-adjusted damage
    death_rate = safe_div(stats['deaths'], n_games, 0) / 5  # Normalized to ~0-1 range
    death_rate = min(death_rate, 1)  # Cap at 1
    safety_adj_damage = stats['total_damage'] * (1 - death_rate * 0.5)  # Penalty for dying

    # Aggression score: weighted combo of solo kills, early aggression
    aggression_score = (
        safe_div(stats['solo_kills'], n_games, 0) * 3 +  # Solo kills/game weighted 3x
        safe_div(data['early']['kills'], n_games, 0) * 2 +  # Early kills/game weighted 2x
        safe_div(stats['damage_to_priority'], stats['total_damage'], 0) * 2  # Priority focus
    )

    metrics = {
        # Basic
        'Games': n_games,
        'Wins': sum(1 for r in data['game_results'] if r),
        'Losses': sum(1 for r in data['game_results'] if not r),
        'K': stats['kills'],
        'D': stats['deaths'],
        'A': stats['assists'],
        'KDA': round(safe_div(stats['kills'] + stats['assists'], deaths_safe), 2),
        'Solo Kills': stats['solo_kills'],
        'Solo Kill %': round(safe_div(stats['solo_kills'], stats['kills'], 0) * 100, 1),

        # Priority/Tank targeting (from ML analysis)
        'Priority Target %': round(safe_div(stats['damage_to_priority'], stats['total_damage'], 0) * 100, 1),
        'Tank Focus %': round(safe_div(stats['damage_to_tanks'], stats['total_damage'], 0) * 100, 1),

        # Damage efficiency (from ML analysis)
        'Damage/Hit': round(safe_div(stats['total_damage'], stats['total_ability_hits'], 0), 1),
        'Damage/Death': round(safe_div(stats['total_damage'], deaths_safe), 0),

        # Early game (from ML analysis)
        'Early Death %': round(early_death_pct, 1),

        # Fight dynamics (from ML analysis)
        'Avg Fight Duration': round(safe_div(stats['total_fight_duration'], stats['fight_count'], 0), 2),
        'Avg Fight Movement': round(sum(data['fight_movements']) / len(data['fight_movements']), 0) if data['fight_movements'] else 0,

        # Team contribution (from ML analysis)
        'Kill Contribution %': round(kill_contribution, 1),

        # Risk/Reward metrics (from ML analysis)
        'Safety-Adj Damage': round(safety_adj_damage, 0),
        'Aggression Score': round(aggression_score, 2),
        'Risk/Reward': round(safe_div(stats['total_damage'], deaths_safe * 1000), 2),  # Damage per 1000 per death

        # CC metrics (from ML analysis)
        'CC Hits': stats['cc_hits'],
        'CC Hits/Game': round(safe_div(stats['cc_hits'], n_games), 1),
        'CC Priority %': round(safe_div(stats['cc_on_priority'], stats['cc_hits'], 0) * 100, 1),
        'CC->Kill': stats['cc_to_kill'],
        'CC->Kill %': round(safe_div(stats['cc_to_kill'], stats['cc_hits'], 0) * 100, 1),

        # Damage totals
        'Total Damage': stats['total_damage'],
        'Dmg/Game': round(safe_div(stats['total_damage'], n_games), 0),
        'Burst Damage': stats['burst_damage'],
        'Burst Dmg %': round(safe_div(stats['burst_damage'], stats['total_damage'], 0) * 100, 1),

        # Damage breakdown
        'Magic Dmg %': round(safe_div(stats['magic_damage'], stats['total_damage'], 0) * 100, 1),
        'Physical Dmg %': round(safe_div(stats['physical_damage'], stats['total_damage'], 0) * 100, 1),
        'True Dmg %': round(safe_div(stats['true_damage'], stats['total_damage'], 0) * 100, 1),
        'Auto Dmg %': round(safe_div(stats['auto_damage'], stats['total_damage'], 0) * 100, 1),

        # Target selection (expanded)
        'Dmg to ADC %': round(safe_div(stats['damage_to_ADC'], stats['total_damage'], 0) * 100, 1),
        'Dmg to MID %': round(safe_div(stats['damage_to_MID'], stats['total_damage'], 0) * 100, 1),
        'Dmg to SUP %': round(safe_div(stats['damage_to_SUPPORT'], stats['total_damage'], 0) * 100, 1),
        'Dmg to JNG %': round(safe_div(stats['damage_to_JUNGLE'], stats['total_damage'], 0) * 100, 1),
        'Dmg to TOP %': round(safe_div(stats['damage_to_TOP'], stats['total_damage'], 0) * 100, 1),

        # Q ability
        'Q Casts': stats['Q_casts'],
        'Q Hits': stats['Q_hits'],
        'Q Hit %': round(safe_div(stats['Q_hits'], stats['Q_casts'], 0) * 100, 1),
        'Q Damage': stats['Q_damage'],
        'Q Dmg/Cast': round(safe_div(stats['Q_damage'], stats['Q_casts'], 0), 1),
        'Q Dmg/Hit': round(safe_div(stats['Q_damage'], stats['Q_hits'], 0), 1),

        # W ability
        'W Casts': stats['W_casts'],
        'W Hits': stats['W_hits'],
        'W Hit %': round(safe_div(stats['W_hits'], stats['W_casts'], 0) * 100, 1),
        'W Damage': stats['W_damage'],
        'W Dmg/Cast': round(safe_div(stats['W_damage'], stats['W_casts'], 0), 1),
        'W Dmg/Hit': round(safe_div(stats['W_damage'], stats['W_hits'], 0), 1),

        # E ability
        'E Casts': stats['E_casts'],
        'E Hits': stats['E_hits'],
        'E Hit %': round(safe_div(stats['E_hits'], stats['E_casts'], 0) * 100, 1),
        'E Damage': stats['E_damage'],
        'E Dmg/Cast': round(safe_div(stats['E_damage'], stats['E_casts'], 0), 1),
        'E Dmg/Hit': round(safe_div(stats['E_damage'], stats['E_hits'], 0), 1),

        # R ability (Ultimate)
        'R Casts': stats['R_casts'],
        'R Hits': stats['R_hits'],
        'R Hit %': round(safe_div(stats['R_hits'], stats['R_casts'], 0) * 100, 1),
        'R Damage': stats['R_damage'],
        'R Dmg/Cast': round(safe_div(stats['R_damage'], stats['R_casts'], 0), 1),
        'R Dmg/Hit': round(safe_div(stats['R_damage'], stats['R_hits'], 0), 1),
        'R/Game': round(safe_div(stats['R_casts'], n_games), 1),

        # Fight dynamics
        'Fights': stats['fights_participated'],
        'Fights Won': stats['fights_won'],
        'Fight Win %': round(safe_div(stats['fights_won'], stats['fights_participated'], 0) * 100, 1),
        'Avg Attackers': round(safe_div(stats['total_attackers_on_kills'], stats['kill_events'], 0), 1),
    }

    # Win rate
    total_games = metrics['Wins'] + metrics['Losses']
    metrics['Win %'] = round(safe_div(metrics['Wins'], total_games, 0) * 100, 1)

    return metrics

def calculate_kill_conversion(data):
    conversions = {}
    for slot in ['Q', 'W', 'E', 'R']:
        hit_times = data['ability_hits_times'][slot]
        kill_times = data['kills_times']

        conversions_count = 0
        for game_id, hit_time in hit_times:
            for k_game_id, kill_time in kill_times:
                if game_id == k_game_id:
                    time_diff = (kill_time - hit_time) / 1000
                    if 0 < time_diff <= 10:
                        conversions_count += 1
                        break

        total_hits = len(hit_times)
        conversions[f'{slot} Kill Conv %'] = round(conversions_count / total_hits * 100, 1) if total_hits > 0 else 0

    return conversions

# Build records
records_full = []
records_early = []
records_mid = []
records_late = []

for player_name, champ_dict in player_champion_data.items():
    for champ, data in champ_dict.items():
        if len(data['games']) == 0:
            continue

        base_info = {
            'Player': player_name,
            'Team': data['team'],
            'Role': data['role'],
            'Champion': champ,
        }

        # Full game stats
        full_metrics = calculate_metrics(data, 'full')
        kill_conv = calculate_kill_conversion(data)
        full_record = {**base_info, **full_metrics, **kill_conv}
        records_full.append(full_record)

        # Early game stats
        early_metrics = calculate_metrics(data, 'early')
        early_record = {**base_info, **early_metrics}
        records_early.append(early_record)

        # Mid game stats
        mid_metrics = calculate_metrics(data, 'mid')
        mid_record = {**base_info, **mid_metrics}
        records_mid.append(mid_record)

        # Late game stats
        late_metrics = calculate_metrics(data, 'late')
        late_record = {**base_info, **late_metrics}
        records_late.append(late_record)

df_full = pd.DataFrame(records_full)
df_early = pd.DataFrame(records_early)
df_mid = pd.DataFrame(records_mid)
df_late = pd.DataFrame(records_late)

print(f"Total player-champion combinations: {len(df_full)}")

# ============================================================================
# EXPORT TO EXCEL
# ============================================================================

print("\nExporting to Excel...")

from openpyxl.styles import Font, PatternFill, Alignment

output_file = 'LCK_Champion_Performance_Full.xlsx'

with pd.ExcelWriter(output_file, engine='openpyxl') as writer:

    # Full game sheets by role
    for role in ['TOP', 'JUNGLE', 'MID', 'ADC', 'SUPPORT']:
        role_df = df_full[df_full['Role'] == role].copy()
        role_df = role_df.sort_values(['Champion', 'Games'], ascending=[True, False])
        if len(role_df) > 0:
            role_df.to_excel(writer, sheet_name=f'{role}', index=False)
            print(f"  {role}: {len(role_df)} records")

    # Time slice sheets
    df_early_sorted = df_early.sort_values(['Role', 'Champion', 'Games'], ascending=[True, True, False])
    df_early_sorted.to_excel(writer, sheet_name='Early (0-10m)', index=False)
    print(f"  Early (0-10m): {len(df_early)} records")

    df_mid_sorted = df_mid.sort_values(['Role', 'Champion', 'Games'], ascending=[True, True, False])
    df_mid_sorted.to_excel(writer, sheet_name='Mid (10-20m)', index=False)
    print(f"  Mid (10-20m): {len(df_mid)} records")

    df_late_sorted = df_late.sort_values(['Role', 'Champion', 'Games'], ascending=[True, True, False])
    df_late_sorted.to_excel(writer, sheet_name='Late (20+m)', index=False)
    print(f"  Late (20+m): {len(df_late)} records")

    # All data sheet
    df_full_sorted = df_full.sort_values(['Role', 'Champion', 'Games'], ascending=[True, True, False])
    df_full_sorted.to_excel(writer, sheet_name='All Data (Full Game)', index=False)

    # Champion summary
    champ_summary = df_full.groupby('Champion').agg({
        'Games': 'sum',
        'Wins': 'sum',
        'Losses': 'sum',
        'K': 'sum',
        'D': 'sum',
        'A': 'sum',
        'Total Damage': 'sum',
        'Player': 'nunique'
    }).reset_index()
    champ_summary.columns = ['Champion', 'Games', 'Wins', 'Losses', 'Kills', 'Deaths', 'Assists', 'Total Damage', 'Players']
    champ_summary['Win %'] = round(champ_summary['Wins'] / champ_summary['Games'] * 100, 1)
    champ_summary['KDA'] = round((champ_summary['Kills'] + champ_summary['Assists']) / champ_summary['Deaths'].clip(lower=1), 2)
    champ_summary['Dmg/Game'] = round(champ_summary['Total Damage'] / champ_summary['Games'], 0)
    champ_summary = champ_summary.sort_values('Games', ascending=False)
    champ_summary.to_excel(writer, sheet_name='Champion Summary', index=False)

    # Metrics guide (expanded)
    metrics_guide = pd.DataFrame([
        {'Category': 'Basic', 'Metric': 'KDA', 'Formula': '(K + A) / D', 'Description': 'Kill/Death/Assist ratio'},
        {'Category': 'Basic', 'Metric': 'Solo Kill %', 'Formula': 'Solo Kills / Total Kills', 'Description': '1v1 outplay capability'},
        {'Category': 'Targeting', 'Metric': 'Priority Target %', 'Formula': 'Dmg to ADC+MID / Total Dmg', 'Description': 'Focus on high-value targets'},
        {'Category': 'Targeting', 'Metric': 'Tank Focus %', 'Formula': 'Dmg to TOP+JNG+SUP / Total Dmg', 'Description': 'Damage to frontline'},
        {'Category': 'Efficiency', 'Metric': 'Damage/Hit', 'Formula': 'Total Damage / Ability Hits', 'Description': 'Damage efficiency per ability'},
        {'Category': 'Efficiency', 'Metric': 'Damage/Death', 'Formula': 'Total Damage / Deaths', 'Description': 'Damage output per death taken'},
        {'Category': 'Risk', 'Metric': 'Early Death %', 'Formula': 'Deaths <10m / Total Deaths', 'Description': 'Tendency to die early'},
        {'Category': 'Risk', 'Metric': 'Safety-Adj Damage', 'Formula': 'Damage * (1 - death_penalty)', 'Description': 'Damage accounting for survival'},
        {'Category': 'Risk', 'Metric': 'Aggression Score', 'Formula': 'Weighted solo/early kills + priority focus', 'Description': 'Overall aggression level'},
        {'Category': 'Risk', 'Metric': 'Risk/Reward', 'Formula': 'Damage per 1000 per death', 'Description': 'Output vs risk taken'},
        {'Category': 'Team', 'Metric': 'Kill Contribution %', 'Formula': '(K + A) / Team Kills', 'Description': 'Involvement in team kills'},
        {'Category': 'Fight', 'Metric': 'Avg Fight Duration', 'Formula': 'Sum fight times / Fight count', 'Description': 'How long fights last'},
        {'Category': 'Fight', 'Metric': 'Fight Win %', 'Formula': 'Fights Won / Fights Participated', 'Description': 'Win rate in skirmishes'},
        {'Category': 'Fight', 'Metric': 'Avg Attackers', 'Formula': 'Attackers on kills / Kills', 'Description': 'Team coordination on kills'},
        {'Category': 'Burst', 'Metric': 'Burst Dmg %', 'Formula': 'Damage in <3s fights / Total', 'Description': 'Burst damage capability'},
        {'Category': 'CC', 'Metric': 'CC Hits/Game', 'Formula': 'CC Hits / Games', 'Description': 'CC application rate'},
        {'Category': 'CC', 'Metric': 'CC Priority %', 'Formula': 'CC on ADC/MID / Total CC', 'Description': 'CC on high-value targets'},
        {'Category': 'CC', 'Metric': 'CC->Kill %', 'Formula': 'CC leading to kill in 5s / CC', 'Description': 'CC to kill conversion'},
        {'Category': 'Ability', 'Metric': 'Q/W/E/R Hit %', 'Formula': 'Hits / Casts * 100', 'Description': 'Ability accuracy'},
        {'Category': 'Ability', 'Metric': 'Q/W/E/R Dmg/Cast', 'Formula': 'Ability Damage / Casts', 'Description': 'Damage per ability use'},
        {'Category': 'Ability', 'Metric': 'Q/W/E/R Dmg/Hit', 'Formula': 'Ability Damage / Hits', 'Description': 'Damage per successful hit'},
        {'Category': 'Ability', 'Metric': 'Q/W/E/R Kill Conv %', 'Formula': 'Hits leading to kill in 10s / Hits', 'Description': 'Kill conversion rate'},
        {'Category': 'Ultimate', 'Metric': 'R/Game', 'Formula': 'R Casts / Games', 'Description': 'Ultimate usage frequency'},
    ])
    metrics_guide.to_excel(writer, sheet_name='Metrics Guide', index=False)

    # Format headers
    workbook = writer.book
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')

    for sheet_name in writer.sheets:
        ws = writer.sheets[sheet_name]
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center')
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions

print(f"\n{'='*80}")
print("EXPORT COMPLETE!")
print(f"{'='*80}")
print(f"\nOutput: {output_file}")
print(f"\nSheets:")
print("  Role Sheets: TOP, JUNGLE, MID, ADC, SUPPORT (full game stats)")
print("  Time Slices: Early (0-10m), Mid (10-20m), Late (20+m)")
print("  All Data (Full Game): Every player-champion combination")
print("  Champion Summary: Aggregate stats per champion")
print("  Metrics Guide: Explanation of each metric")
print(f"\nAll Metrics Included:")
print("  - Basic: K/D/A, KDA, Solo Kills, Win %")
print("  - ML Metrics: Priority Target %, Tank Focus %, Damage/Hit, Damage/Death")
print("  - Risk/Reward: Early Death %, Safety-Adj Damage, Aggression Score, Risk/Reward")
print("  - Team: Kill Contribution %")
print("  - Damage: Total, Burst %, Magic/Physical/True %, Auto %")
print("  - Target Selection: % to ADC, MID, SUP, JNG, TOP")
print("  - Abilities: Q/W/E/R Casts, Hits, Hit %, Damage, Dmg/Cast, Dmg/Hit, Kill Conv %")
print("  - CC: Hits, Hits/Game, Priority %, CC->Kill, CC->Kill %")
print("  - Fights: Participated, Won, Win %, Avg Duration, Avg Attackers")
