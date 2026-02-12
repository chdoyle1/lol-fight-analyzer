"""
Comprehensive Fight Analysis
============================
PhD-level analysis of combat mechanics in pro LoL.

Uses death recap data to analyze:
1. Ability damage breakdown per kill
2. Most lethal abilities
3. Auto attack vs ability ratio
4. Damage type distribution (magic/physical/true)
5. Fight duration patterns
6. Team damage distribution
7. Focus fire patterns
8. Role-specific combat effectiveness
9. Positioning during kills
10. Skill usage patterns around kills
"""

import json
import glob
import numpy as np
from collections import defaultdict
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
import warnings
warnings.filterwarnings('ignore')

def get_team_from_players(players):
    """Extract team name from player list"""
    for p in players:
        if 'teamName' in p:
            return p['teamName']
        if 'team' in p:
            return p['team']
    return 'Unknown'

def get_role_from_pid(pid):
    """Get role from player ID (1-5 blue, 6-10 red)"""
    role_map = {1: 'top', 2: 'jungle', 3: 'mid', 4: 'adc', 5: 'support',
                6: 'top', 7: 'jungle', 8: 'mid', 9: 'adc', 10: 'support'}
    return role_map.get(pid, 'unknown')

def get_team_from_pid(pid):
    """Get team from player ID"""
    return 'blue' if 1 <= pid <= 5 else 'red'

def distance(p1, p2):
    """Euclidean distance"""
    return ((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)**0.5

def classify_ability(ability_id):
    """Classify ability type from datadragon ID"""
    if not ability_id:
        return 'auto'
    ability_id = ability_id.lower()

    # Ultimate abilities (usually end in R or have specific keywords)
    if ability_id.endswith('r') or 'ult' in ability_id or 'ultimate' in ability_id:
        return 'ultimate'
    elif ability_id.endswith('q'):
        return 'Q'
    elif ability_id.endswith('w'):
        return 'W'
    elif ability_id.endswith('e'):
        return 'E'
    elif 'passive' in ability_id:
        return 'passive'
    elif 'item' in ability_id:
        return 'item'
    else:
        return 'other'

def get_ability_slot(ability_id):
    """Get ability slot (Q/W/E/R) from datadragon ID"""
    if not ability_id:
        return None
    ability_id = ability_id.lower()
    if ability_id.endswith('q') or '1' in ability_id[-2:]:
        return 'Q'
    elif ability_id.endswith('w') or '2' in ability_id[-2:]:
        return 'W'
    elif ability_id.endswith('e') or '3' in ability_id[-2:]:
        return 'E'
    elif ability_id.endswith('r') or '4' in ability_id[-2:]:
        return 'R'
    return None

print("="*80)
print("COMPREHENSIVE FIGHT ANALYSIS")
print("="*80)
print()

files = glob.glob('lck_livestats/*_riot.jsonl') + glob.glob('../game/*_riot.jsonl')
print(f'Processing {len(files)} game files...', flush=True)

# Data storage
all_kills = []
all_damage_records = []
ability_damage = defaultdict(lambda: {'total': 0, 'count': 0, 'kills': 0})
role_damage = defaultdict(lambda: {'dealt': 0, 'taken': 0, 'kills': 0, 'deaths': 0, 'assists': 0})
fight_durations = []
champion_stats = defaultdict(lambda: {'kills': 0, 'deaths': 0, 'damage_dealt': 0, 'abilities_used': []})

for fi, fp in enumerate(files):
    if (fi+1) % 50 == 0:
        print(f'  {fi+1}/{len(files)}...', flush=True)

    # Per-game tracking
    champion_names = {}  # pid -> champion name
    participant_positions = {}  # pid -> (x, y) at last update
    participant_stats = {}  # pid -> stats dict
    kills = []
    skill_events = []
    blue_team = None
    red_team = None
    winner = None

    try:
        with open(fp, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    e = json.loads(line)
                except:
                    continue

                schema = e.get('rfc461Schema', '')
                gt = e.get('gameTime', 0)

                # Team info
                if schema == 'champ_select' and blue_team is None:
                    t1 = e.get('teamOne', [])
                    t2 = e.get('teamTwo', [])
                    blue_team = get_team_from_players(t1)
                    red_team = get_team_from_players(t2)

                # Stats update - get champion names, positions, damage stats
                if schema == 'stats_update':
                    for p in e.get('participants', []):
                        pid = p.get('participantID', 0)
                        champion_names[pid] = p.get('championName', 'Unknown')

                        pos = p.get('position', {})
                        if pos:
                            participant_positions[pid] = (pos.get('x', 0), pos.get('z', 0))

                        # Get cumulative stats
                        stats_list = p.get('stats', [])
                        stats_dict = {s['name']: s['value'] for s in stats_list}
                        participant_stats[pid] = stats_dict

                # Skill usage
                if schema == 'skill_used':
                    skill_events.append({
                        'time': gt,
                        'pid': e.get('participant', 0),
                        'slot': e.get('skillSlot', 0),
                        'cooldown': e.get('maxCooldown', 0)
                    })

                # Champion kill - THE KEY EVENT
                if schema == 'champion_kill':
                    kill_data = {
                        'time': gt,
                        'killer': e.get('killer', 0),
                        'victim': e.get('victim', 0),
                        'assistants': e.get('assistants', []),
                        'fight_duration': e.get('fightDuration', 0),
                        'bounty': e.get('bounty', 0),
                        'position': e.get('position', {}),
                        'death_recap': e.get('deathRecap', []),
                        'killer_team': get_team_from_pid(e.get('killer', 0)),
                        'victim_team': get_team_from_pid(e.get('victim', 0)),
                        'killer_role': get_role_from_pid(e.get('killer', 0)),
                        'victim_role': get_role_from_pid(e.get('victim', 0)),
                        'killer_champ': champion_names.get(e.get('killer', 0), 'Unknown'),
                        'victim_champ': champion_names.get(e.get('victim', 0), 'Unknown'),
                        'game_id': fp,
                        'blue_team': blue_team,
                        'red_team': red_team
                    }

                    # Process death recap for damage breakdown
                    total_damage = 0
                    magic_damage = 0
                    physical_damage = 0
                    true_damage = 0
                    auto_damage = 0
                    ability_damage_total = 0
                    damage_sources = []

                    for source in e.get('deathRecap', []):
                        caster_id = source.get('casterId', 0)
                        caster_role = get_role_from_pid(caster_id)

                        for dmg in source.get('breakdown', []):
                            magic = dmg.get('magicDmg', 0)
                            physical = dmg.get('physicalDmg', 0)
                            true_d = dmg.get('trueDmg', 0)
                            is_auto = dmg.get('isAutoAttack', False)
                            ability_id = dmg.get('datadragonID', '')

                            dmg_total = magic + physical + true_d

                            total_damage += dmg_total
                            magic_damage += magic
                            physical_damage += physical
                            true_damage += true_d

                            if is_auto:
                                auto_damage += dmg_total
                            else:
                                ability_damage_total += dmg_total

                            # Track ability-specific damage
                            if ability_id:
                                ability_damage[ability_id]['total'] += dmg_total
                                ability_damage[ability_id]['count'] += 1

                            damage_sources.append({
                                'caster': caster_id,
                                'caster_role': caster_role,
                                'ability': ability_id,
                                'is_auto': is_auto,
                                'magic': magic,
                                'physical': physical,
                                'true': true_d,
                                'total': dmg_total
                            })

                    kill_data['total_damage'] = total_damage
                    kill_data['magic_damage'] = magic_damage
                    kill_data['physical_damage'] = physical_damage
                    kill_data['true_damage'] = true_damage
                    kill_data['auto_damage'] = auto_damage
                    kill_data['ability_damage'] = ability_damage_total
                    kill_data['auto_ratio'] = auto_damage / total_damage if total_damage > 0 else 0
                    kill_data['damage_sources'] = damage_sources
                    kill_data['num_damage_sources'] = len(damage_sources)

                    kills.append(kill_data)
                    all_kills.append(kill_data)

                    # Track fight duration
                    if kill_data['fight_duration'] > 0:
                        fight_durations.append(kill_data['fight_duration'])

                    # Update role stats
                    role_damage[kill_data['killer_role']]['kills'] += 1
                    role_damage[kill_data['victim_role']]['deaths'] += 1
                    for assist_pid in kill_data['assistants']:
                        role_damage[get_role_from_pid(assist_pid)]['assists'] += 1

                    # Mark ability as getting a kill
                    for source in damage_sources:
                        if source['caster'] == kill_data['killer'] and source['ability']:
                            ability_damage[source['ability']]['kills'] += 1

                if schema == 'game_end':
                    winner = 'blue' if e.get('winningTeam', 0) == 100 else 'red'

    except Exception as ex:
        continue

print(f"\nTotal kills analyzed: {len(all_kills)}")
print(f"Unique abilities tracked: {len(ability_damage)}")

if not all_kills:
    print("No kill data found!")
    exit()

# =========================================================================
# ANALYSIS 1: DAMAGE TYPE DISTRIBUTION
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 1: DAMAGE TYPE DISTRIBUTION PER KILL")
print("="*80)

total_magic = sum(k['magic_damage'] for k in all_kills)
total_physical = sum(k['physical_damage'] for k in all_kills)
total_true = sum(k['true_damage'] for k in all_kills)
total_all = total_magic + total_physical + total_true

print(f"\nOverall Damage Distribution:")
print("-" * 50)
print(f"  Magic Damage:    {total_magic:,.0f} ({total_magic/total_all*100:.1f}%)")
print(f"  Physical Damage: {total_physical:,.0f} ({total_physical/total_all*100:.1f}%)")
print(f"  True Damage:     {total_true:,.0f} ({total_true/total_all*100:.1f}%)")

# Auto vs Ability
total_auto = sum(k['auto_damage'] for k in all_kills)
total_ability = sum(k['ability_damage'] for k in all_kills)

print(f"\nAuto Attack vs Ability Damage:")
print("-" * 50)
print(f"  Auto Attack:  {total_auto:,.0f} ({total_auto/total_all*100:.1f}%)")
print(f"  Ability:      {total_ability:,.0f} ({total_ability/total_all*100:.1f}%)")

avg_auto_ratio = np.mean([k['auto_ratio'] for k in all_kills])
print(f"\n  Average auto attack ratio per kill: {avg_auto_ratio*100:.1f}%")

# =========================================================================
# ANALYSIS 2: MOST LETHAL ABILITIES
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 2: MOST LETHAL ABILITIES")
print("="*80)

# Sort by total damage
sorted_abilities = sorted(ability_damage.items(), key=lambda x: -x[1]['total'])

print(f"\nTop 20 Abilities by Total Damage:")
print("-" * 80)
print(f"{'Ability':<40s} {'Total Dmg':>12s} {'Uses':>8s} {'Avg/Use':>10s} {'Kills':>8s}")
print("-" * 80)

for ability, stats in sorted_abilities[:20]:
    avg = stats['total'] / stats['count'] if stats['count'] > 0 else 0
    print(f"  {ability:<38s} {stats['total']:>12,.0f} {stats['count']:>8d} {avg:>10.1f} {stats['kills']:>8d}")

# Most kill-securing abilities
print(f"\n\nTop 10 Kill-Securing Abilities (most final blows):")
print("-" * 60)
sorted_by_kills = sorted(ability_damage.items(), key=lambda x: -x[1]['kills'])
for ability, stats in sorted_by_kills[:10]:
    print(f"  {ability:<40s}: {stats['kills']:>5d} kills")

# =========================================================================
# ANALYSIS 3: FIGHT DURATION ANALYSIS
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 3: FIGHT DURATION ANALYSIS")
print("="*80)

fight_durations_clean = [d for d in fight_durations if d > 0 and d < 60]

if fight_durations_clean:
    print(f"\nFight Duration Statistics (n={len(fight_durations_clean)}):")
    print("-" * 50)
    print(f"  Mean:   {np.mean(fight_durations_clean):.2f} seconds")
    print(f"  Median: {np.median(fight_durations_clean):.2f} seconds")
    print(f"  Std:    {np.std(fight_durations_clean):.2f} seconds")
    print(f"  Min:    {np.min(fight_durations_clean):.2f} seconds")
    print(f"  Max:    {np.max(fight_durations_clean):.2f} seconds")

    # Duration brackets
    brackets = [(0, 3, 'Quick (<3s)'), (3, 6, 'Short (3-6s)'),
                (6, 10, 'Medium (6-10s)'), (10, 20, 'Long (10-20s)'),
                (20, 60, 'Extended (20s+)')]

    print(f"\nFight Duration Distribution:")
    print("-" * 50)
    for low, high, label in brackets:
        count = sum(1 for d in fight_durations_clean if low <= d < high)
        pct = count / len(fight_durations_clean) * 100
        print(f"  {label:<20s}: {count:>5d} ({pct:>5.1f}%)")

# =========================================================================
# ANALYSIS 4: ROLE COMBAT EFFECTIVENESS
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 4: ROLE COMBAT EFFECTIVENESS")
print("="*80)

print(f"\nKills/Deaths/Assists by Role:")
print("-" * 70)
print(f"{'Role':<12s} {'Kills':>8s} {'Deaths':>8s} {'Assists':>8s} {'K/D':>8s} {'KDA':>8s}")
print("-" * 70)

for role in ['top', 'jungle', 'mid', 'adc', 'support']:
    stats = role_damage[role]
    kd = stats['kills'] / max(stats['deaths'], 1)
    kda = (stats['kills'] + stats['assists']) / max(stats['deaths'], 1)
    print(f"  {role:<10s} {stats['kills']:>8d} {stats['deaths']:>8d} {stats['assists']:>8d} {kd:>8.2f} {kda:>8.2f}")

# =========================================================================
# ANALYSIS 5: VICTIM ROLE ANALYSIS (Who gets caught?)
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 5: VICTIM ROLE ANALYSIS")
print("="*80)

victim_counts = defaultdict(int)
for k in all_kills:
    victim_counts[k['victim_role']] += 1

print(f"\nDeath Distribution by Role:")
print("-" * 50)
total_deaths = sum(victim_counts.values())
for role in ['adc', 'mid', 'support', 'jungle', 'top']:
    count = victim_counts[role]
    pct = count / total_deaths * 100
    print(f"  {role:<10s}: {count:>5d} ({pct:>5.1f}%)")

# =========================================================================
# ANALYSIS 6: KILLER ROLE ANALYSIS (Who gets kills?)
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 6: KILLER ROLE ANALYSIS")
print("="*80)

killer_counts = defaultdict(int)
for k in all_kills:
    killer_counts[k['killer_role']] += 1

print(f"\nKill Distribution by Role:")
print("-" * 50)
total_kills_count = sum(killer_counts.values())
for role in ['mid', 'adc', 'jungle', 'top', 'support']:
    count = killer_counts[role]
    pct = count / total_kills_count * 100
    print(f"  {role:<10s}: {count:>5d} ({pct:>5.1f}%)")

# =========================================================================
# ANALYSIS 7: DAMAGE SOURCES PER KILL (Focus Fire)
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 7: DAMAGE SOURCE ANALYSIS")
print("="*80)

source_counts = [len(k['damage_sources']) for k in all_kills]
unique_casters = [len(set(s['caster'] for s in k['damage_sources'])) for k in all_kills]

print(f"\nDamage Sources per Kill:")
print("-" * 50)
print(f"  Avg damage instances per kill: {np.mean(source_counts):.1f}")
print(f"  Avg unique attackers per kill: {np.mean(unique_casters):.1f}")

# Distribution
print(f"\nNumber of Unique Attackers per Kill:")
print("-" * 50)
for n in range(1, 6):
    count = sum(1 for u in unique_casters if u == n)
    pct = count / len(unique_casters) * 100
    print(f"  {n} attacker{'s' if n > 1 else '':<10s}: {count:>5d} ({pct:>5.1f}%)")

# =========================================================================
# ANALYSIS 8: DAMAGE EFFICIENCY BY ROLE
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 8: DAMAGE EFFICIENCY BY ROLE")
print("="*80)

role_damage_dealt = defaultdict(float)
role_damage_count = defaultdict(int)

for k in all_kills:
    for source in k['damage_sources']:
        role = source['caster_role']
        role_damage_dealt[role] += source['total']
        role_damage_count[role] += 1

print(f"\nAverage Damage per Hit by Role:")
print("-" * 50)
for role in ['mid', 'adc', 'jungle', 'top', 'support']:
    if role_damage_count[role] > 0:
        avg = role_damage_dealt[role] / role_damage_count[role]
        total = role_damage_dealt[role]
        print(f"  {role:<10s}: {avg:>8.1f} avg/hit  ({total:>12,.0f} total)")

# =========================================================================
# ANALYSIS 9: AUTO ATTACK RELIANCE BY ROLE
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 9: AUTO ATTACK RELIANCE BY ROLE")
print("="*80)

role_auto = defaultdict(float)
role_ability = defaultdict(float)

for k in all_kills:
    for source in k['damage_sources']:
        role = source['caster_role']
        if source['is_auto']:
            role_auto[role] += source['total']
        else:
            role_ability[role] += source['total']

print(f"\nAuto Attack vs Ability Damage by Role:")
print("-" * 60)
print(f"{'Role':<12s} {'Auto Dmg':>12s} {'Ability Dmg':>12s} {'Auto %':>10s}")
print("-" * 60)
for role in ['adc', 'top', 'mid', 'jungle', 'support']:
    auto = role_auto[role]
    ability = role_ability[role]
    total = auto + ability
    auto_pct = auto / total * 100 if total > 0 else 0
    print(f"  {role:<10s} {auto:>12,.0f} {ability:>12,.0f} {auto_pct:>9.1f}%")

# =========================================================================
# ANALYSIS 10: KILL PATTERNS BY GAME TIME
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 10: KILL PATTERNS BY GAME TIME")
print("="*80)

time_brackets = [
    ('Early (0-10m)', 0, 600000),
    ('Mid (10-20m)', 600000, 1200000),
    ('Late (20-30m)', 1200000, 1800000),
    ('Very Late (30+m)', 1800000, 9999999)
]

print(f"\nKill Characteristics by Game Phase:")
print("-" * 80)
print(f"{'Phase':<18s} {'Kills':>8s} {'AvgDmg':>10s} {'AvgDur':>10s} {'Auto%':>10s}")
print("-" * 80)

for name, low, high in time_brackets:
    phase_kills = [k for k in all_kills if low <= k['time'] < high]
    if phase_kills:
        avg_dmg = np.mean([k['total_damage'] for k in phase_kills])
        avg_dur = np.mean([k['fight_duration'] for k in phase_kills if k['fight_duration'] > 0])
        avg_auto = np.mean([k['auto_ratio'] for k in phase_kills]) * 100
        print(f"  {name:<16s} {len(phase_kills):>8d} {avg_dmg:>10.0f} {avg_dur:>9.1f}s {avg_auto:>9.1f}%")

# =========================================================================
# ANALYSIS 11: DAMAGE TYPE BY KILLER ROLE
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 11: DAMAGE TYPE DEALT BY KILLER ROLE")
print("="*80)

role_magic = defaultdict(float)
role_physical = defaultdict(float)
role_true = defaultdict(float)

for k in all_kills:
    for source in k['damage_sources']:
        role = source['caster_role']
        role_magic[role] += source['magic']
        role_physical[role] += source['physical']
        role_true[role] += source['true']

print(f"\nDamage Type Distribution by Role:")
print("-" * 70)
print(f"{'Role':<12s} {'Magic %':>12s} {'Physical %':>12s} {'True %':>12s}")
print("-" * 70)
for role in ['mid', 'adc', 'top', 'jungle', 'support']:
    total = role_magic[role] + role_physical[role] + role_true[role]
    if total > 0:
        magic_pct = role_magic[role] / total * 100
        phys_pct = role_physical[role] / total * 100
        true_pct = role_true[role] / total * 100
        print(f"  {role:<10s} {magic_pct:>11.1f}% {phys_pct:>11.1f}% {true_pct:>11.1f}%")

# =========================================================================
# ANALYSIS 12: TOP CHAMPIONS BY DAMAGE OUTPUT
# =========================================================================
print("\n" + "="*80)
print("ANALYSIS 12: TOP DAMAGE DEALERS BY CHAMPION")
print("="*80)

champ_damage = defaultdict(lambda: {'total': 0, 'kills': 0, 'count': 0})

for k in all_kills:
    for source in k['damage_sources']:
        caster = source['caster']
        champ = k.get('killer_champ', 'Unknown') if caster == k['killer'] else 'Unknown'
        if champ != 'Unknown':
            champ_damage[champ]['total'] += source['total']
            champ_damage[champ]['count'] += 1

    # Track killer champion kills
    killer_champ = k.get('killer_champ', 'Unknown')
    if killer_champ != 'Unknown':
        champ_damage[killer_champ]['kills'] += 1

print(f"\nTop 15 Champions by Total Damage in Kills:")
print("-" * 70)
print(f"{'Champion':<20s} {'Total Dmg':>12s} {'Kills':>8s} {'Avg/Hit':>10s}")
print("-" * 70)

sorted_champs = sorted(champ_damage.items(), key=lambda x: -x[1]['total'])
for champ, stats in sorted_champs[:15]:
    avg = stats['total'] / stats['count'] if stats['count'] > 0 else 0
    print(f"  {champ:<18s} {stats['total']:>12,.0f} {stats['kills']:>8d} {avg:>10.1f}")

# =========================================================================
# SUMMARY
# =========================================================================
print("\n" + "="*80)
print("COMPREHENSIVE FIGHT ANALYSIS SUMMARY")
print("="*80)

print(f"""
KEY FINDINGS:

1. DAMAGE DISTRIBUTION
   - Magic: {total_magic/total_all*100:.1f}%
   - Physical: {total_physical/total_all*100:.1f}%
   - True: {total_true/total_all*100:.1f}%
   - Auto attacks: {total_auto/total_all*100:.1f}% of all damage

2. FIGHT DURATION
   - Average fight: {np.mean(fight_durations_clean):.1f} seconds
   - Most fights are {brackets[np.argmax([sum(1 for d in fight_durations_clean if b[0] <= d < b[1]) for b in brackets])][2]}

3. ROLE PATTERNS
   - Most kills: {max(killer_counts.items(), key=lambda x: x[1])[0]}
   - Most deaths: {max(victim_counts.items(), key=lambda x: x[1])[0]}
   - Highest auto reliance: ADC ({role_auto['adc']/(role_auto['adc']+role_ability['adc'])*100:.0f}%)

4. TOP LETHAL ABILITIES
   - #1: {sorted_abilities[0][0]} ({sorted_abilities[0][1]['total']:,.0f} total damage)
   - #2: {sorted_abilities[1][0]} ({sorted_abilities[1][1]['total']:,.0f} total damage)
   - #3: {sorted_abilities[2][0]} ({sorted_abilities[2][1]['total']:,.0f} total damage)

5. FOCUS FIRE
   - Average {np.mean(unique_casters):.1f} attackers per kill
   - Average {np.mean(source_counts):.1f} damage instances per kill
""")

print("\nAnalysis complete!")
