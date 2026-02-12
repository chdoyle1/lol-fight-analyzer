"""
Per-Player LCK Performance Analysis

Granular metrics for every player:
1. Target Selection - damage to priority targets (ADC/Mid) vs tanks (Top/Support)
2. Survivability - death rate, early deaths, death timing
3. Damage Efficiency - damage per ability hit, damage per kill contribution
4. Kill Contribution - damage share in kills, solo vs team kills
5. Movement - position variance during fights
6. Ability Effectiveness - which abilities hit most often, hit rate proxy
"""

import json
import glob
from collections import defaultdict
import sys

# Role assignments: participantID -> role
# Blue side: 1=Top, 2=Jungle, 3=Mid, 4=ADC, 5=Support
# Red side: 6=Top, 7=Jungle, 8=Mid, 9=ADC, 10=Support
def get_role(pid):
    role_map = {1: 'top', 2: 'jungle', 3: 'mid', 4: 'adc', 5: 'support',
                6: 'top', 7: 'jungle', 8: 'mid', 9: 'adc', 10: 'support'}
    return role_map.get(pid, 'unknown')

def is_priority_target(pid):
    """ADC and Mid are priority targets"""
    role = get_role(pid)
    return role in ['adc', 'mid']

def is_tank_role(pid):
    """Top and Support are typically tankier"""
    role = get_role(pid)
    return role in ['top', 'support']

def get_team(pid):
    return 'blue' if pid <= 5 else 'red'

print("=" * 80)
print("PER-PLAYER LCK PERFORMANCE ANALYSIS")
print("=" * 80)

# Data structures
player_stats = defaultdict(lambda: {
    'games': 0,
    'player_name': '',
    'team': '',
    # Kill/Death stats
    'kills': 0,
    'deaths': 0,
    'assists': 0,
    'solo_kills': 0,
    # Damage dealt
    'total_damage_dealt': 0,
    'damage_to_priority': 0,  # Damage to ADC/Mid
    'damage_to_tanks': 0,     # Damage to Top/Support
    'damage_to_jungle': 0,
    'ability_hits': 0,        # Number of ability hits (from deathRecap)
    'auto_attack_hits': 0,
    'magic_damage': 0,
    'physical_damage': 0,
    'true_damage': 0,
    # Kill contributions
    'kill_contributions': 0,   # Number of kills contributed to
    'kill_damage_share': [],   # % of damage in each kill
    # Survivability
    'early_deaths': 0,         # Deaths before 15 min
    'late_deaths': 0,
    'death_fight_durations': [],  # How long fights lasted before dying
    # Abilities used
    'abilities_used': defaultdict(int),
    # Position data
    'positions_in_fights': [],
    # Champions played
    'champions': defaultdict(int),
})

# Track per-game player mappings
game_player_mapping = {}  # gameID -> {participantID: player_name}

files = sorted(glob.glob('lck_livestats/*_riot.jsonl'))
print(f"\nProcessing {len(files)} game files...")

for file_idx, filepath in enumerate(files):
    if (file_idx + 1) % 50 == 0:
        print(f"  {file_idx + 1}/{len(files)}...")

    current_game_id = None
    player_mapping = {}  # participantID -> player_name
    champion_mapping = {}  # participantID -> champion_name
    team_mapping = {}  # participantID -> team_name

    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                event = json.loads(line)
            except:
                continue

            game_id = event.get('gameID')
            if game_id:
                current_game_id = game_id

            # Extract player mapping from participants
            if 'participants' in event:
                for p in event['participants']:
                    pid = p.get('participantID')
                    if pid:
                        # Get player name
                        name = p.get('playerName') or p.get('summonerName', '')
                        if not name and 'riotId' in p:
                            name = p['riotId'].get('displayName', '')
                        if name:
                            player_mapping[pid] = name

                        # Get champion
                        champ = p.get('championName', '')
                        if champ:
                            champion_mapping[pid] = champ

                        # Get team
                        team_id = p.get('teamID')
                        if team_id:
                            team_mapping[pid] = 'blue' if team_id == 100 else 'red'

            # Process champion kills with deathRecap
            if event.get('rfc461Schema') == 'champion_kill' and 'deathRecap' in event:
                victim = event.get('victim')
                killer = event.get('killer')
                assistants = event.get('assistants', [])
                game_time = event.get('gameTime', 0) / 1000  # Convert to seconds
                fight_duration = event.get('fightDuration', 0)

                if not (isinstance(victim, int) and 1 <= victim <= 10):
                    continue

                # Record death for victim
                victim_name = player_mapping.get(victim, f'P{victim}')
                if victim_name:
                    player_stats[victim_name]['deaths'] += 1
                    if game_time < 900:  # Before 15 min
                        player_stats[victim_name]['early_deaths'] += 1
                    else:
                        player_stats[victim_name]['late_deaths'] += 1
                    player_stats[victim_name]['death_fight_durations'].append(fight_duration)

                # Record kill for killer
                if isinstance(killer, int) and 1 <= killer <= 10:
                    killer_name = player_mapping.get(killer, f'P{killer}')
                    if killer_name:
                        player_stats[killer_name]['kills'] += 1
                        if len(assistants) == 0:
                            player_stats[killer_name]['solo_kills'] += 1

                # Record assists
                for assist_pid in assistants:
                    if isinstance(assist_pid, int) and 1 <= assist_pid <= 10:
                        assist_name = player_mapping.get(assist_pid, f'P{assist_pid}')
                        if assist_name:
                            player_stats[assist_name]['assists'] += 1

                # Process deathRecap for damage dealt by each attacker
                total_kill_damage = 0
                attacker_damage = defaultdict(int)

                for source in event.get('deathRecap', []):
                    caster_id = source.get('casterId')
                    if not (isinstance(caster_id, int) and 1 <= caster_id <= 10):
                        continue

                    caster_name = player_mapping.get(caster_id, f'P{caster_id}')

                    for hit in source.get('breakdown', []):
                        magic = hit.get('magicDmg', 0)
                        physical = hit.get('physicalDmg', 0)
                        true_dmg = hit.get('trueDmg', 0)
                        total_dmg = magic + physical + true_dmg
                        is_auto = hit.get('isAutoAttack', False)
                        ability_id = hit.get('datadragonID', '')

                        total_kill_damage += total_dmg
                        attacker_damage[caster_name] += total_dmg

                        if caster_name:
                            player_stats[caster_name]['total_damage_dealt'] += total_dmg
                            player_stats[caster_name]['magic_damage'] += magic
                            player_stats[caster_name]['physical_damage'] += physical
                            player_stats[caster_name]['true_damage'] += true_dmg

                            # Track damage by target type
                            if is_priority_target(victim):
                                player_stats[caster_name]['damage_to_priority'] += total_dmg
                            elif is_tank_role(victim):
                                player_stats[caster_name]['damage_to_tanks'] += total_dmg
                            else:  # Jungle
                                player_stats[caster_name]['damage_to_jungle'] += total_dmg

                            # Track hits
                            if is_auto:
                                player_stats[caster_name]['auto_attack_hits'] += 1
                            else:
                                player_stats[caster_name]['ability_hits'] += 1

                            # Track specific abilities
                            if ability_id:
                                player_stats[caster_name]['abilities_used'][ability_id] += 1

                # Calculate damage share for each contributor
                if total_kill_damage > 0:
                    for attacker_name, dmg in attacker_damage.items():
                        share = dmg / total_kill_damage
                        player_stats[attacker_name]['kill_contributions'] += 1
                        player_stats[attacker_name]['kill_damage_share'].append(share)

            # Track player names and champions from stats_update
            if 'participants' in event:
                for p in event.get('participants', []):
                    pid = p.get('participantID')
                    name = p.get('playerName', '')
                    champ = p.get('championName', '')

                    if name and pid:
                        player_mapping[pid] = name
                        player_stats[name]['player_name'] = name

                        # Track team from first event
                        team_id = p.get('teamID')
                        if team_id and not player_stats[name]['team']:
                            player_stats[name]['team'] = 'blue' if team_id == 100 else 'red'

                    if name and champ:
                        player_stats[name]['champions'][champ] += 1

# Post-process: count games per player
for name, stats in player_stats.items():
    stats['games'] = len(stats['champions']) if stats['champions'] else max(1, stats['kills'] + stats['deaths'])

print(f"\nTotal unique players found: {len(player_stats)}")

# Calculate derived metrics
for name, stats in player_stats.items():
    games = max(1, stats['games'])

    # KDA
    deaths = max(1, stats['deaths'])
    stats['kda'] = (stats['kills'] + stats['assists']) / deaths
    stats['kd'] = stats['kills'] / deaths

    # Damage efficiency
    hits = stats['ability_hits'] + stats['auto_attack_hits']
    stats['damage_per_hit'] = stats['total_damage_dealt'] / max(1, hits)

    # Target selection ratio
    total_target_dmg = stats['damage_to_priority'] + stats['damage_to_tanks'] + stats['damage_to_jungle']
    if total_target_dmg > 0:
        stats['priority_focus_pct'] = stats['damage_to_priority'] / total_target_dmg * 100
        stats['tank_focus_pct'] = stats['damage_to_tanks'] / total_target_dmg * 100
    else:
        stats['priority_focus_pct'] = 0
        stats['tank_focus_pct'] = 0

    # Kill contribution efficiency
    if stats['kill_damage_share']:
        stats['avg_kill_share'] = sum(stats['kill_damage_share']) / len(stats['kill_damage_share']) * 100
    else:
        stats['avg_kill_share'] = 0

    # Solo kill rate
    stats['solo_kill_rate'] = stats['solo_kills'] / max(1, stats['kills']) * 100

    # Early death rate
    stats['early_death_rate'] = stats['early_deaths'] / max(1, stats['deaths']) * 100

    # Avg fight duration before death
    if stats['death_fight_durations']:
        stats['avg_death_fight_duration'] = sum(stats['death_fight_durations']) / len(stats['death_fight_durations'])
    else:
        stats['avg_death_fight_duration'] = 0

# ============================================================================
# OUTPUT RESULTS
# ============================================================================

print("\n" + "=" * 80)
print("TOP PLAYERS BY VARIOUS METRICS")
print("=" * 80)

# Filter to players with enough games (at least 3 kills+deaths to have meaningful data)
qualified = {k: v for k, v in player_stats.items()
             if (v['kills'] + v['deaths']) >= 10}

print(f"\nQualified players (10+ kill/death events): {len(qualified)}")

# 1. Highest KDA
print("\n" + "-" * 60)
print("TOP 20 PLAYERS BY KDA (min 10 kill+death events)")
print("-" * 60)
print(f"{'Player':<25} {'K':<6} {'D':<6} {'A':<6} {'KDA':<8} {'Games':<6}")
print("-" * 60)
for name, stats in sorted(qualified.items(), key=lambda x: -x[1]['kda'])[:20]:
    print(f"{name:<25} {stats['kills']:<6} {stats['deaths']:<6} {stats['assists']:<6} {stats['kda']:<8.2f} {stats['games']:<6}")

# 2. Best Target Selection (highest priority focus)
print("\n" + "-" * 60)
print("TOP 20 PLAYERS: PRIORITY TARGET FOCUS (damage to ADC/Mid)")
print("-" * 60)
print(f"{'Player':<25} {'Priority%':<12} {'Tank%':<12} {'TotalDmg':<12}")
print("-" * 60)
for name, stats in sorted(qualified.items(), key=lambda x: -x[1]['priority_focus_pct'])[:20]:
    print(f"{name:<25} {stats['priority_focus_pct']:<12.1f} {stats['tank_focus_pct']:<12.1f} {stats['total_damage_dealt']:<12,}")

# 3. Most Damage Efficient
print("\n" + "-" * 60)
print("TOP 20 PLAYERS: DAMAGE PER HIT (efficiency)")
print("-" * 60)
print(f"{'Player':<25} {'Dmg/Hit':<12} {'AbilityHits':<12} {'AutoHits':<12}")
print("-" * 60)
for name, stats in sorted(qualified.items(), key=lambda x: -x[1]['damage_per_hit'])[:20]:
    print(f"{name:<25} {stats['damage_per_hit']:<12.1f} {stats['ability_hits']:<12} {stats['auto_attack_hits']:<12}")

# 4. Best Survivability (lowest early death rate)
print("\n" + "-" * 60)
print("TOP 20 PLAYERS: SURVIVABILITY (lowest early death %)")
print("-" * 60)
print(f"{'Player':<25} {'EarlyDeath%':<12} {'Deaths':<8} {'AvgFightDur':<12}")
print("-" * 60)
for name, stats in sorted(qualified.items(), key=lambda x: x[1]['early_death_rate'])[:20]:
    print(f"{name:<25} {stats['early_death_rate']:<12.1f} {stats['deaths']:<8} {stats['avg_death_fight_duration']:<12.1f}")

# 5. Solo Kill Artists
print("\n" + "-" * 60)
print("TOP 20 PLAYERS: SOLO KILL RATE")
print("-" * 60)
print(f"{'Player':<25} {'SoloKills':<12} {'TotalKills':<12} {'SoloRate%':<12}")
print("-" * 60)
for name, stats in sorted(qualified.items(), key=lambda x: -x[1]['solo_kill_rate'])[:20]:
    print(f"{name:<25} {stats['solo_kills']:<12} {stats['kills']:<12} {stats['solo_kill_rate']:<12.1f}")

# 6. Kill Contribution Leaders
print("\n" + "-" * 60)
print("TOP 20 PLAYERS: KILL CONTRIBUTION (avg % damage in kills)")
print("-" * 60)
print(f"{'Player':<25} {'AvgShare%':<12} {'Contributions':<15}")
print("-" * 60)
for name, stats in sorted(qualified.items(), key=lambda x: -x[1]['avg_kill_share'])[:20]:
    print(f"{name:<25} {stats['avg_kill_share']:<12.1f} {stats['kill_contributions']:<15}")

# 7. Most Lethal Abilities by Player
print("\n" + "-" * 60)
print("TOP PLAYERS: MOST USED ABILITIES")
print("-" * 60)
for name, stats in sorted(qualified.items(), key=lambda x: -x[1]['total_damage_dealt'])[:15]:
    top_abilities = sorted(stats['abilities_used'].items(), key=lambda x: -x[1])[:3]
    abilities_str = ", ".join([f"{ab}({ct})" for ab, ct in top_abilities])
    print(f"{name:<25}: {abilities_str}")

# 8. Magic vs Physical damage dealers
print("\n" + "-" * 60)
print("DAMAGE TYPE BREAKDOWN BY PLAYER")
print("-" * 60)
print(f"{'Player':<25} {'Magic%':<10} {'Physical%':<10} {'True%':<10} {'Total':<12}")
print("-" * 60)
for name, stats in sorted(qualified.items(), key=lambda x: -x[1]['total_damage_dealt'])[:20]:
    total = stats['magic_damage'] + stats['physical_damage'] + stats['true_damage']
    if total > 0:
        magic_pct = stats['magic_damage'] / total * 100
        phys_pct = stats['physical_damage'] / total * 100
        true_pct = stats['true_damage'] / total * 100
        print(f"{name:<25} {magic_pct:<10.1f} {phys_pct:<10.1f} {true_pct:<10.1f} {total:<12,}")

print("\n" + "=" * 80)
print("COMPLETE PLAYER RANKINGS")
print("=" * 80)

# Output full player table
print("\n" + "-" * 120)
print(f"{'Player':<20} {'Role':<8} {'K':<5} {'D':<5} {'A':<5} {'KDA':<6} {'Solo%':<7} {'Priority%':<10} {'Dmg/Hit':<9} {'EarlyD%':<8}")
print("-" * 120)

# Sort by total kills
for name, stats in sorted(qualified.items(), key=lambda x: -x[1]['kills'])[:50]:
    # Determine primary role from champion pool (rough heuristic)
    champs = list(stats['champions'].keys())
    role = 'multi'  # Placeholder

    print(f"{name:<20} {role:<8} {stats['kills']:<5} {stats['deaths']:<5} {stats['assists']:<5} "
          f"{stats['kda']:<6.2f} {stats['solo_kill_rate']:<7.1f} {stats['priority_focus_pct']:<10.1f} "
          f"{stats['damage_per_hit']:<9.1f} {stats['early_death_rate']:<8.1f}")

print("\n\nAnalysis complete!")
