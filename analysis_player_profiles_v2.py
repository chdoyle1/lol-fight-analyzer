"""
Per-Player LCK Performance Analysis v2 - COMPREHENSIVE

Granular metrics for every player including:
1. Target Selection - damage to priority targets (ADC/Mid) vs tanks
2. Survivability - death rate, early deaths, death timing
3. Damage Efficiency - damage per ability hit
4. Kill Contribution - damage share in kills, solo vs team kills
5. Skillshot Accuracy - skill casts vs hits (proxy)
6. Movement in Fights - position changes around kill events
7. Role-specific performance
"""

import json
import glob
from collections import defaultdict
import math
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

def distance(p1, p2):
    """Calculate distance between two positions"""
    if not p1 or not p2:
        return 0
    return math.sqrt((p1['x'] - p2['x'])**2 + (p1['z'] - p2['z'])**2)

print("=" * 80)
print("PER-PLAYER LCK PERFORMANCE ANALYSIS v2 - COMPREHENSIVE")
print("=" * 80)

# Data structures
player_stats = defaultdict(lambda: {
    'games': set(),  # Track unique games
    'player_name': '',
    'team': '',
    'roles_played': defaultdict(int),  # Role -> count
    # Kill/Death stats
    'kills': 0,
    'deaths': 0,
    'assists': 0,
    'solo_kills': 0,
    # Damage dealt
    'total_damage_dealt': 0,
    'damage_to_priority': 0,
    'damage_to_tanks': 0,
    'damage_to_jungle': 0,
    'ability_hits': 0,
    'auto_attack_hits': 0,
    'magic_damage': 0,
    'physical_damage': 0,
    'true_damage': 0,
    # Skill usage (for accuracy calculation)
    'skill_casts': defaultdict(int),  # skillSlot -> count
    'skill_hits': defaultdict(int),   # skillSlot -> hits from deathRecap
    # Kill contributions
    'kill_contributions': 0,
    'kill_damage_share': [],
    # Survivability
    'early_deaths': 0,
    'late_deaths': 0,
    'death_fight_durations': [],
    # Abilities
    'abilities_used': defaultdict(int),
    # Champions
    'champions': defaultdict(int),
    # Movement during fights
    'fight_movements': [],  # List of movement distances during fights
    # Fight positions (relative to team)
    'front_line_pct': [],  # How often at front of team during fights
})

files = sorted(glob.glob('lck_livestats/*_riot.jsonl'))
print(f"\nProcessing {len(files)} game files...")

for file_idx, filepath in enumerate(files):
    if (file_idx + 1) % 50 == 0:
        print(f"  {file_idx + 1}/{len(files)}...", flush=True)

    current_game_id = None
    player_mapping = {}  # participantID -> player_name
    champion_mapping = {}  # participantID -> champion_name
    pid_to_name = {}  # For faster lookups

    # Track positions over time for movement analysis
    position_history = defaultdict(list)  # pid -> [(gameTime, x, z), ...]

    # Track skill casts per participant per game
    skill_casts_this_game = defaultdict(lambda: defaultdict(int))

    # First pass: build mappings
    events = []
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                event = json.loads(line)
                events.append(event)

                game_id = event.get('gameID')
                if game_id:
                    current_game_id = game_id

                # Extract player mapping from champ_select
                if event.get('rfc461Schema') == 'champ_select':
                    for team_key in ['teamOne', 'teamTwo']:
                        for p in event.get(team_key, []):
                            pid = p.get('participantID')
                            name = p.get('displayName') or p.get('gameName', '')
                            if pid and name:
                                player_mapping[pid] = name
                                pid_to_name[pid] = name

                # Also from stats_update
                if 'participants' in event:
                    for p in event.get('participants', []):
                        pid = p.get('participantID')
                        name = p.get('playerName', '')
                        champ = p.get('championName', '')

                        if pid and name:
                            player_mapping[pid] = name
                            pid_to_name[pid] = name

                        if pid and champ:
                            champion_mapping[pid] = champ

                        # Track positions
                        pos = p.get('position')
                        game_time = event.get('gameTime', 0)
                        if pos and game_time:
                            position_history[pid].append((game_time, pos.get('x', 0), pos.get('z', 0)))

            except:
                continue

    # Second pass: process events
    for event in events:
        schema = event.get('rfc461Schema', '')

        # Track skill casts
        if schema == 'skill_used':
            pid = event.get('participant')
            slot = event.get('skillSlot')
            if pid and slot:
                skill_casts_this_game[pid][slot] += 1

                name = player_mapping.get(pid)
                if name:
                    player_stats[name]['skill_casts'][slot] += 1

        # Process champion kills
        if schema == 'champion_kill' and 'deathRecap' in event:
            victim = event.get('victim')
            killer = event.get('killer')
            assistants = event.get('assistants', [])
            game_time = event.get('gameTime', 0)
            fight_duration = event.get('fightDuration', 0)

            if not (isinstance(victim, int) and 1 <= victim <= 10):
                continue

            # Record death for victim
            victim_name = player_mapping.get(victim, f'P{victim}')
            if victim_name and victim_name != f'P{victim}':
                player_stats[victim_name]['deaths'] += 1
                player_stats[victim_name]['games'].add(current_game_id)
                player_stats[victim_name]['roles_played'][get_role(victim)] += 1

                if game_time / 1000 < 900:  # Before 15 min
                    player_stats[victim_name]['early_deaths'] += 1
                else:
                    player_stats[victim_name]['late_deaths'] += 1
                player_stats[victim_name]['death_fight_durations'].append(fight_duration)

            # Record kill for killer
            if isinstance(killer, int) and 1 <= killer <= 10:
                killer_name = player_mapping.get(killer, f'P{killer}')
                if killer_name and killer_name != f'P{killer}':
                    player_stats[killer_name]['kills'] += 1
                    player_stats[killer_name]['games'].add(current_game_id)
                    player_stats[killer_name]['roles_played'][get_role(killer)] += 1

                    if len(assistants) == 0:
                        player_stats[killer_name]['solo_kills'] += 1

            # Record assists
            for assist_pid in assistants:
                if isinstance(assist_pid, int) and 1 <= assist_pid <= 10:
                    assist_name = player_mapping.get(assist_pid, f'P{assist_pid}')
                    if assist_name and assist_name != f'P{assist_pid}':
                        player_stats[assist_name]['assists'] += 1
                        player_stats[assist_name]['games'].add(current_game_id)
                        player_stats[assist_name]['roles_played'][get_role(assist_pid)] += 1

            # Process deathRecap
            total_kill_damage = 0
            attacker_damage = defaultdict(int)

            # Track which skill slots hit for accuracy calculation
            hits_by_caster_slot = defaultdict(lambda: defaultdict(int))

            for source in event.get('deathRecap', []):
                caster_id = source.get('casterId')
                if not (isinstance(caster_id, int) and 1 <= caster_id <= 10):
                    continue

                caster_name = player_mapping.get(caster_id, f'P{caster_id}')
                if caster_name == f'P{caster_id}':
                    continue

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

                    # Track damage by target type
                    if is_priority_target(victim):
                        player_stats[caster_name]['damage_to_priority'] += total_dmg
                    elif is_tank_role(victim):
                        player_stats[caster_name]['damage_to_tanks'] += total_dmg
                    else:
                        player_stats[caster_name]['damage_to_jungle'] += total_dmg

                    # Track hits
                    if is_auto:
                        player_stats[caster_name]['auto_attack_hits'] += 1
                    else:
                        player_stats[caster_name]['ability_hits'] += 1
                        # Try to map ability to skill slot for accuracy
                        if ability_id:
                            # Abilities ending in Q, W, E, R typically correspond to slots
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

            # Calculate damage share
            if total_kill_damage > 0:
                for attacker_name, dmg in attacker_damage.items():
                    share = dmg / total_kill_damage
                    player_stats[attacker_name]['kill_contributions'] += 1
                    player_stats[attacker_name]['kill_damage_share'].append(share)

            # Track movement around this kill
            # Get positions of all participants near the kill time
            kill_time = game_time
            window = 5000  # 5 seconds

            participants_involved = [killer] if isinstance(killer, int) else []
            participants_involved.extend(assistants)
            participants_involved.append(victim)

            for pid in participants_involved:
                if not (isinstance(pid, int) and 1 <= pid <= 10):
                    continue

                name = player_mapping.get(pid)
                if not name or name.startswith('P'):
                    continue

                # Get positions before and during fight
                positions_in_window = [(t, x, z) for t, x, z in position_history.get(pid, [])
                                      if kill_time - window <= t <= kill_time]

                if len(positions_in_window) >= 2:
                    # Calculate total movement
                    total_movement = 0
                    for i in range(1, len(positions_in_window)):
                        p1 = {'x': positions_in_window[i-1][1], 'z': positions_in_window[i-1][2]}
                        p2 = {'x': positions_in_window[i][1], 'z': positions_in_window[i][2]}
                        total_movement += distance(p1, p2)

                    player_stats[name]['fight_movements'].append(total_movement)

    # Track champions played
    for pid, champ in champion_mapping.items():
        name = player_mapping.get(pid)
        if name and champ:
            player_stats[name]['champions'][champ] += 1

# Post-process
print(f"\nTotal unique players found: {len(player_stats)}")

# Calculate derived metrics
for name, stats in player_stats.items():
    games = len(stats['games']) if stats['games'] else 1
    stats['games_count'] = games

    # Primary role
    if stats['roles_played']:
        stats['primary_role'] = max(stats['roles_played'].items(), key=lambda x: x[1])[0]
    else:
        stats['primary_role'] = 'unknown'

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

    # Kill contribution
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

    # Skill accuracy (proxy: hits / casts)
    stats['skill_accuracy'] = {}
    for slot in [1, 2, 3, 4]:
        casts = stats['skill_casts'].get(slot, 0)
        hits = stats['skill_hits'].get(slot, 0)
        if casts > 0:
            # Note: This is a proxy - hits are only counted when they contribute to kills
            stats['skill_accuracy'][slot] = min(100, hits / casts * 100)
        else:
            stats['skill_accuracy'][slot] = 0

    # Overall hit rate (hits / casts for all skills)
    total_casts = sum(stats['skill_casts'].values())
    total_hits = stats['ability_hits']
    stats['overall_hit_rate'] = total_hits / max(1, total_casts) * 100

    # Movement in fights
    if stats['fight_movements']:
        stats['avg_fight_movement'] = sum(stats['fight_movements']) / len(stats['fight_movements'])
    else:
        stats['avg_fight_movement'] = 0

# Output
print("\n" + "=" * 100)
print("TOP PLAYERS BY VARIOUS METRICS (min 10 kill/death events)")
print("=" * 100)

qualified = {k: v for k, v in player_stats.items()
             if (v['kills'] + v['deaths']) >= 10}

print(f"\nQualified players: {len(qualified)}")

# 1. By Role - KDA Leaders
print("\n" + "-" * 80)
print("KDA LEADERS BY ROLE")
print("-" * 80)
for role in ['adc', 'mid', 'jungle', 'top', 'support']:
    role_players = {k: v for k, v in qualified.items() if v['primary_role'] == role}
    if role_players:
        top_3 = sorted(role_players.items(), key=lambda x: -x[1]['kda'])[:3]
        print(f"\n{role.upper()}:")
        for name, stats in top_3:
            print(f"  {name:<20} KDA: {stats['kda']:.2f} ({stats['kills']}/{stats['deaths']}/{stats['assists']})")

# 2. Priority Target Focus by Role
print("\n" + "-" * 80)
print("PRIORITY TARGET FOCUS (% damage to ADC/Mid) BY ROLE")
print("-" * 80)
for role in ['adc', 'mid', 'jungle', 'top', 'support']:
    role_players = {k: v for k, v in qualified.items() if v['primary_role'] == role}
    if role_players:
        top_3 = sorted(role_players.items(), key=lambda x: -x[1]['priority_focus_pct'])[:3]
        print(f"\n{role.upper()} - Best at targeting carries:")
        for name, stats in top_3:
            print(f"  {name:<20} Priority: {stats['priority_focus_pct']:.1f}% | Tank: {stats['tank_focus_pct']:.1f}%")

# 3. Survivability Leaders
print("\n" + "-" * 80)
print("SURVIVABILITY LEADERS (lowest early death rate)")
print("-" * 80)
for role in ['adc', 'mid', 'jungle', 'top', 'support']:
    role_players = {k: v for k, v in qualified.items() if v['primary_role'] == role}
    if role_players:
        top_3 = sorted(role_players.items(), key=lambda x: x[1]['early_death_rate'])[:3]
        print(f"\n{role.upper()} - Best at staying alive:")
        for name, stats in top_3:
            print(f"  {name:<20} Early Deaths: {stats['early_death_rate']:.1f}% | Avg Fight: {stats['avg_death_fight_duration']:.1f}s")

# 4. Damage Efficiency
print("\n" + "-" * 80)
print("DAMAGE EFFICIENCY (damage per hit)")
print("-" * 80)
for role in ['adc', 'mid', 'jungle', 'top', 'support']:
    role_players = {k: v for k, v in qualified.items() if v['primary_role'] == role}
    if role_players:
        top_3 = sorted(role_players.items(), key=lambda x: -x[1]['damage_per_hit'])[:3]
        print(f"\n{role.upper()} - Most efficient:")
        for name, stats in top_3:
            print(f"  {name:<20} Dmg/Hit: {stats['damage_per_hit']:.1f} | Total: {stats['total_damage_dealt']:,}")

# 5. Solo Kill Artists
print("\n" + "-" * 80)
print("SOLO KILL LEADERS (1v1 capability)")
print("-" * 80)
top_solo = sorted(qualified.items(), key=lambda x: -x[1]['solo_kills'])[:15]
print(f"{'Player':<20} {'Role':<8} {'Solo':<6} {'Total':<6} {'Rate%':<8}")
print("-" * 60)
for name, stats in top_solo:
    print(f"{name:<20} {stats['primary_role']:<8} {stats['solo_kills']:<6} {stats['kills']:<6} {stats['solo_kill_rate']:<8.1f}")

# 6. Skill Accuracy (Q ability - most commonly a skillshot)
print("\n" + "-" * 80)
print("SKILL ACCURACY - Q ABILITY (higher = more hits per cast)")
print("-" * 80)
# Filter to those with meaningful Q casts
q_users = {k: v for k, v in qualified.items() if v['skill_casts'].get(1, 0) > 50}
top_q = sorted(q_users.items(), key=lambda x: -x[1]['skill_accuracy'].get(1, 0))[:15]
print(f"{'Player':<20} {'Role':<8} {'Q Casts':<10} {'Q Hits':<10} {'Hit Rate%':<10}")
print("-" * 70)
for name, stats in top_q:
    casts = stats['skill_casts'].get(1, 0)
    hits = stats['skill_hits'].get(1, 0)
    rate = stats['skill_accuracy'].get(1, 0)
    print(f"{name:<20} {stats['primary_role']:<8} {casts:<10} {hits:<10} {rate:<10.1f}")

# 7. Movement in Fights
print("\n" + "-" * 80)
print("FIGHT MOVEMENT (positioning agility in fights)")
print("-" * 80)
movers = {k: v for k, v in qualified.items() if v['avg_fight_movement'] > 0}
top_movers = sorted(movers.items(), key=lambda x: -x[1]['avg_fight_movement'])[:15]
print(f"{'Player':<20} {'Role':<8} {'Avg Movement':<15} {'Fight Samples':<15}")
print("-" * 70)
for name, stats in top_movers:
    samples = len(stats['fight_movements'])
    print(f"{name:<20} {stats['primary_role']:<8} {stats['avg_fight_movement']:<15.1f} {samples:<15}")

# 8. Kill Contribution (team players)
print("\n" + "-" * 80)
print("KILL CONTRIBUTION LEADERS (avg % of damage in team kills)")
print("-" * 80)
for role in ['adc', 'mid', 'jungle', 'top', 'support']:
    role_players = {k: v for k, v in qualified.items() if v['primary_role'] == role}
    if role_players:
        top_3 = sorted(role_players.items(), key=lambda x: -x[1]['avg_kill_share'])[:3]
        print(f"\n{role.upper()}:")
        for name, stats in top_3:
            print(f"  {name:<20} Avg Share: {stats['avg_kill_share']:.1f}% | Contributions: {stats['kill_contributions']}")

# Full Player Rankings
print("\n" + "=" * 120)
print("COMPLETE PLAYER RANKINGS - SORTED BY TOTAL KILLS")
print("=" * 120)
print(f"{'Player':<18} {'Role':<6} {'K':<5} {'D':<5} {'A':<5} {'KDA':<6} {'Solo%':<7} {'Prior%':<7} {'Dmg/Hit':<8} {'EarlyD%':<8} {'Move':<7}")
print("-" * 120)

for name, stats in sorted(qualified.items(), key=lambda x: -x[1]['kills'])[:60]:
    print(f"{name:<18} {stats['primary_role']:<6} {stats['kills']:<5} {stats['deaths']:<5} {stats['assists']:<5} "
          f"{stats['kda']:<6.2f} {stats['solo_kill_rate']:<7.1f} {stats['priority_focus_pct']:<7.1f} "
          f"{stats['damage_per_hit']:<8.1f} {stats['early_death_rate']:<8.1f} {stats['avg_fight_movement']:<7.0f}")

# Save to JSON for further analysis
output = {}
for name, stats in qualified.items():
    output[name] = {
        'role': stats['primary_role'],
        'games': stats['games_count'],
        'kills': stats['kills'],
        'deaths': stats['deaths'],
        'assists': stats['assists'],
        'kda': round(stats['kda'], 2),
        'solo_kills': stats['solo_kills'],
        'solo_kill_rate': round(stats['solo_kill_rate'], 1),
        'priority_focus_pct': round(stats['priority_focus_pct'], 1),
        'tank_focus_pct': round(stats['tank_focus_pct'], 1),
        'damage_per_hit': round(stats['damage_per_hit'], 1),
        'total_damage': stats['total_damage_dealt'],
        'early_death_rate': round(stats['early_death_rate'], 1),
        'avg_death_fight_duration': round(stats['avg_death_fight_duration'], 1),
        'avg_fight_movement': round(stats['avg_fight_movement'], 1),
        'avg_kill_share': round(stats['avg_kill_share'], 1),
        'skill_accuracy_q': round(stats['skill_accuracy'].get(1, 0), 1),
        'top_abilities': sorted(stats['abilities_used'].items(), key=lambda x: -x[1])[:5],
        'champions': dict(stats['champions']),
    }

with open('player_profiles_detailed.json', 'w', encoding='utf-8') as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print("\n\nDetailed player data saved to player_profiles_detailed.json")
print("\nAnalysis complete!")
