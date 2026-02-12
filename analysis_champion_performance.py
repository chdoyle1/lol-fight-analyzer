"""
Champion-Specific Player Performance Analysis
==============================================
Analyze how players perform on specific champions.

Usage:
    python analysis_champion_performance.py           # Interactive menu
    python analysis_champion_performance.py Ahri      # Analyze Ahri
    python analysis_champion_performance.py Orianna   # Analyze Orianna
"""

import json
import glob
import sys
from collections import defaultdict
import pandas as pd
import numpy as np

print("=" * 80)
print("CHAMPION-SPECIFIC PLAYER PERFORMANCE ANALYSIS")
print("=" * 80)

# ============================================================================
# ROLE MAPPING
# ============================================================================

def get_role(pid):
    role_map = {1: 'top', 2: 'jungle', 3: 'mid', 4: 'adc', 5: 'support',
                6: 'top', 7: 'jungle', 8: 'mid', 9: 'adc', 10: 'support'}
    return role_map.get(pid, 'unknown')

def is_priority_target(pid):
    return get_role(pid) in ['adc', 'mid']

def get_team(pid):
    return 'blue' if pid <= 5 else 'red'

# ============================================================================
# DATA COLLECTION
# ============================================================================

print("\nProcessing game files...")

# Per-game champion tracking
# Structure: player_champion_games[player_name][champion] = list of game data
player_champion_games = defaultdict(lambda: defaultdict(list))

# All champions seen
all_champions = set()

files = sorted(glob.glob('lck_livestats/*_riot.jsonl'))
print(f"Found {len(files)} game files")

for file_idx, filepath in enumerate(files):
    if (file_idx + 1) % 50 == 0:
        print(f"  {file_idx + 1}/{len(files)}...", flush=True)

    current_game_id = None
    player_mapping = {}      # pid -> player name
    champion_mapping = {}    # pid -> champion name
    team_mapping = {}        # pid -> team (team name from champ_select)

    # Per-game stats
    skill_casts_this_game = defaultdict(lambda: defaultdict(int))  # pid -> slot -> count
    kills_this_game = []
    game_winner = None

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
                            champ = p.get('selectedChampion', '')
                            if pid and name:
                                player_mapping[pid] = name
                            if pid and champ:
                                champion_mapping[pid] = champ
                                all_champions.add(champ)

                # Extract from participants
                if 'participants' in event:
                    for p in event.get('participants', []):
                        pid = p.get('participantID')
                        name = p.get('playerName', '')
                        champ = p.get('championName', '')
                        if pid and name:
                            player_mapping[pid] = name
                        if pid and champ:
                            champion_mapping[pid] = champ
                            all_champions.add(champ)

                # Game end - determine winner
                if event.get('rfc461Schema') == 'game_end':
                    winner_team = event.get('winner')
                    if winner_team:
                        game_winner = winner_team  # 'teamOne' or 'teamTwo'

            except:
                continue

    # Process events for this game
    for event in events:
        schema = event.get('rfc461Schema', '')

        # Track skill casts
        if schema == 'skill_used':
            pid = event.get('participant')
            slot = event.get('skillSlot')
            if pid and slot:
                skill_casts_this_game[pid][slot] += 1

        # Track kills
        if schema == 'champion_kill' and 'deathRecap' in event:
            victim = event.get('victim')
            killer = event.get('killer')
            assistants = event.get('assistants', [])
            game_time = event.get('gameTime', 0)

            if not (isinstance(victim, int) and 1 <= victim <= 10):
                continue

            kills_this_game.append({
                'game_time': game_time,
                'killer': killer,
                'victim': victim,
                'assistants': assistants,
                'death_recap': event.get('deathRecap', [])
            })

    # Now aggregate stats per player per champion for this game
    for pid, champ in champion_mapping.items():
        name = player_mapping.get(pid)
        if not name or not champ:
            continue

        # Determine if this player won
        player_team = 'teamOne' if pid <= 5 else 'teamTwo'
        won = (player_team == game_winner) if game_winner else None

        # Get skill casts for this player in this game
        casts = dict(skill_casts_this_game[pid])

        # Calculate combat stats from kills
        kills = 0
        deaths = 0
        assists = 0
        solo_kills = 0
        damage_dealt = 0
        ability_hits = defaultdict(int)  # ability_id -> count
        damage_by_ability = defaultdict(int)  # ability_id -> damage
        damage_to_priority = 0

        for kill in kills_this_game:
            if kill['killer'] == pid:
                kills += 1
                if len(kill['assistants']) == 0:
                    solo_kills += 1

            if kill['victim'] == pid:
                deaths += 1

            if pid in kill['assistants']:
                assists += 1

            # Process damage dealt
            for source in kill['death_recap']:
                if source.get('casterId') == pid:
                    for hit in source.get('breakdown', []):
                        magic = hit.get('magicDmg', 0)
                        physical = hit.get('physicalDmg', 0)
                        true_dmg = hit.get('trueDmg', 0)
                        total_dmg = magic + physical + true_dmg
                        ability_id = hit.get('datadragonID', '')

                        damage_dealt += total_dmg
                        if ability_id:
                            ability_hits[ability_id] += 1
                            damage_by_ability[ability_id] += total_dmg

                        if is_priority_target(kill['victim']):
                            damage_to_priority += total_dmg

        # Store game data
        game_data = {
            'game_id': current_game_id,
            'won': won,
            'kills': kills,
            'deaths': deaths,
            'assists': assists,
            'solo_kills': solo_kills,
            'damage_dealt': damage_dealt,
            'damage_to_priority': damage_to_priority,
            'skill_casts': casts,  # {slot: count}
            'ability_hits': dict(ability_hits),
            'damage_by_ability': dict(damage_by_ability),
        }

        player_champion_games[name][champ].append(game_data)

print(f"\nData collected!")
print(f"Total unique champions: {len(all_champions)}")
print(f"Total unique players: {len(player_champion_games)}")

# ============================================================================
# CHAMPION ANALYSIS FUNCTION
# ============================================================================

def analyze_champion(champion_name):
    """Analyze all players who have played a specific champion."""

    print(f"\n{'='*80}")
    print(f"CHAMPION ANALYSIS: {champion_name.upper()}")
    print(f"{'='*80}")

    # Find all players who played this champion
    player_data = []

    for player_name, champ_dict in player_champion_games.items():
        if champion_name in champ_dict:
            games = champ_dict[champion_name]
            n_games = len(games)

            # Aggregate stats
            total_kills = sum(g['kills'] for g in games)
            total_deaths = sum(g['deaths'] for g in games)
            total_assists = sum(g['assists'] for g in games)
            total_solo = sum(g['solo_kills'] for g in games)
            total_damage = sum(g['damage_dealt'] for g in games)
            total_priority_dmg = sum(g['damage_to_priority'] for g in games)
            wins = sum(1 for g in games if g['won'] == True)

            # Aggregate skill casts (per slot)
            total_casts = defaultdict(int)
            for g in games:
                for slot, count in g['skill_casts'].items():
                    total_casts[slot] += count

            # Aggregate ability hits
            total_ability_hits = defaultdict(int)
            total_ability_damage = defaultdict(int)
            for g in games:
                for ab, count in g['ability_hits'].items():
                    total_ability_hits[ab] += count
                for ab, dmg in g['damage_by_ability'].items():
                    total_ability_damage[ab] += dmg

            # Calculate metrics
            deaths_safe = max(1, total_deaths)
            kda = (total_kills + total_assists) / deaths_safe

            # Ability-specific metrics (Q, W, E, R)
            q_casts = total_casts.get(1, 0)
            w_casts = total_casts.get(2, 0)
            e_casts = total_casts.get(3, 0)
            r_casts = total_casts.get(4, 0)

            # Find ability hits by type
            q_hits = sum(v for k, v in total_ability_hits.items() if k.endswith('Q') or 'Q' in k[-3:])
            w_hits = sum(v for k, v in total_ability_hits.items() if k.endswith('W') or 'W' in k[-3:])
            e_hits = sum(v for k, v in total_ability_hits.items() if k.endswith('E') or 'E' in k[-3:])
            r_hits = sum(v for k, v in total_ability_hits.items() if k.endswith('R') or 'R' in k[-3:])

            # Calculate hit rates
            q_hit_rate = (q_hits / q_casts * 100) if q_casts > 0 else 0
            w_hit_rate = (w_hits / w_casts * 100) if w_casts > 0 else 0
            e_hit_rate = (e_hits / e_casts * 100) if e_casts > 0 else 0
            r_hit_rate = (r_hits / r_casts * 100) if r_casts > 0 else 0

            # Top abilities by damage
            top_abilities = sorted(total_ability_damage.items(), key=lambda x: -x[1])[:5]

            player_data.append({
                'Player': player_name,
                'Games': n_games,
                'Wins': wins,
                'Win %': round(wins / n_games * 100, 1) if n_games > 0 else 0,
                'K': total_kills,
                'D': total_deaths,
                'A': total_assists,
                'KDA': round(kda, 2),
                'Solo Kills': total_solo,
                'Damage': total_damage,
                'Dmg/Game': round(total_damage / n_games, 0) if n_games > 0 else 0,
                'Priority Dmg %': round(total_priority_dmg / max(1, total_damage) * 100, 1),
                'Q Casts': q_casts,
                'Q Hits': q_hits,
                'Q Hit %': round(q_hit_rate, 1),
                'W Casts': w_casts,
                'W Hits': w_hits,
                'W Hit %': round(w_hit_rate, 1),
                'E Casts': e_casts,
                'E Hits': e_hits,
                'E Hit %': round(e_hit_rate, 1),
                'R Casts': r_casts,
                'R Hits': r_hits,
                'R Hit %': round(r_hit_rate, 1),
                '_top_abilities': top_abilities,
                '_ability_hits': dict(total_ability_hits),
            })

    if not player_data:
        print(f"\nNo players found for champion: {champion_name}")
        print(f"\nAvailable champions:")
        for c in sorted(all_champions):
            print(f"  - {c}")
        return None

    # Sort by games played
    player_data.sort(key=lambda x: (-x['Games'], -x['KDA']))

    # Display summary
    print(f"\nPlayers who played {champion_name}: {len(player_data)}")
    print(f"Total games on {champion_name}: {sum(p['Games'] for p in player_data)}")

    # Create DataFrame for display
    display_cols = ['Player', 'Games', 'Win %', 'K', 'D', 'A', 'KDA', 'Solo Kills',
                    'Dmg/Game', 'Priority Dmg %']
    df = pd.DataFrame(player_data)[display_cols]

    print(f"\n{'='*80}")
    print(f"OVERALL PERFORMANCE ON {champion_name.upper()}")
    print(f"{'='*80}")
    print(df.to_string(index=False))

    # Ability breakdown
    print(f"\n{'='*80}")
    print(f"ABILITY USAGE & HIT RATES ON {champion_name.upper()}")
    print(f"{'='*80}")

    ability_cols = ['Player', 'Games', 'Q Casts', 'Q Hits', 'Q Hit %',
                    'W Casts', 'W Hits', 'W Hit %',
                    'E Casts', 'E Hits', 'E Hit %',
                    'R Casts', 'R Hits', 'R Hit %']
    ability_df = pd.DataFrame(player_data)[ability_cols]
    print(ability_df.to_string(index=False))

    # Top ability damage breakdown for each player
    print(f"\n{'='*80}")
    print(f"TOP DAMAGING ABILITIES BY PLAYER")
    print(f"{'='*80}")

    for p in player_data:
        if p['_top_abilities']:
            top_str = ', '.join([f"{ab}: {dmg:,}" for ab, dmg in p['_top_abilities'][:3]])
            print(f"{p['Player']} ({p['Games']} games): {top_str}")

    # Create full DataFrame for export
    full_df = pd.DataFrame(player_data)
    full_df = full_df.drop(columns=['_top_abilities', '_ability_hits'], errors='ignore')

    return full_df

# ============================================================================
# MAIN EXECUTION
# ============================================================================

def list_champions():
    """List all available champions with game counts."""
    print(f"\n{'='*80}")
    print("AVAILABLE CHAMPIONS")
    print(f"{'='*80}")

    champ_counts = defaultdict(int)
    for player, champs in player_champion_games.items():
        for champ, games in champs.items():
            champ_counts[champ] += len(games)

    sorted_champs = sorted(champ_counts.items(), key=lambda x: -x[1])

    print(f"\n{'Champion':<20} {'Games':>8}")
    print("-" * 30)
    for champ, count in sorted_champs[:50]:
        print(f"{champ:<20} {count:>8}")

    print(f"\n... and {len(sorted_champs) - 50} more champions")
    return sorted_champs

if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Champion specified via command line
        champion = sys.argv[1]
        result_df = analyze_champion(champion)
        if result_df is not None:
            output_file = f"champion_analysis_{champion}.csv"
            result_df.to_csv(output_file, index=False)
            print(f"\nSaved to: {output_file}")
    else:
        # Interactive mode
        print("\n" + "="*80)
        print("INTERACTIVE MODE")
        print("="*80)

        list_champions()

        print("\nEnter a champion name to analyze (or 'quit' to exit):")
        while True:
            try:
                champion = input("\nChampion: ").strip()
                if champion.lower() in ['quit', 'exit', 'q']:
                    break
                if champion:
                    result_df = analyze_champion(champion)
                    if result_df is not None:
                        save = input("\nSave to CSV? (y/n): ").strip().lower()
                        if save == 'y':
                            output_file = f"champion_analysis_{champion}.csv"
                            result_df.to_csv(output_file, index=False)
                            print(f"Saved to: {output_file}")
            except KeyboardInterrupt:
                break
            except EOFError:
                break

        print("\nDone!")
