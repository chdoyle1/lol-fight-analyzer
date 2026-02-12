"""
Export Fight Statistics to CSV for Excel Analysis
==================================================
Creates three CSV files:
1. fight_stats_players.csv - All players with fight stats
2. fight_stats_champions.csv - All champions with fight stats
3. fight_stats_player_champion.csv - Player-champion combo stats
"""

import pandas as pd
import numpy as np
from collections import defaultdict
from pathlib import Path

# Role hints based on typical champion roles
ROLE_HINTS = {
    # Top laners
    'Gnar': 'top', 'Gwen': 'top', 'Renekton': 'top', 'Ksante': 'top', "K'Sante": 'top',
    'Rumble': 'top', 'Chogath': 'top', 'Sion': 'top', 'Ornn': 'top', 'Jax': 'top',
    'Gragas': 'top', 'Aurora': 'top', 'Yone': 'top', 'Jayce': 'top', 'Camille': 'top',
    'Ambessa': 'top', 'Kennen': 'top', 'Vladimir': 'top', 'Akali': 'top',
    # Junglers
    'Vi': 'jungle', 'Poppy': 'jungle', 'Sejuani': 'jungle', 'Maokai': 'jungle',
    'Viego': 'jungle', 'Nocturne': 'jungle', 'Zed': 'jungle', 'LeeSin': 'jungle',
    'MonkeyKing': 'jungle', 'Ivern': 'jungle', 'Nidalee': 'jungle', 'Karthus': 'jungle',
    'Rell': 'jungle', 'Skarner': 'jungle', 'Lillia': 'jungle', 'Elise': 'jungle',
    'Xinzhao': 'jungle', 'Wukong': 'jungle', 'Jarvan': 'jungle', 'JarvanIV': 'jungle',
    # Mid laners
    'Ahri': 'mid', 'Azir': 'mid', 'Syndra': 'mid', 'Taliyah': 'mid', 'Annie': 'mid',
    'Orianna': 'mid', 'Tristana': 'mid', 'Corki': 'mid', 'Ryze': 'mid', 'Sylas': 'mid',
    'TwistedFate': 'mid', 'Leblanc': 'mid', 'Cassiopeia': 'mid', 'Ziggs': 'mid',
    'Aurora': 'mid', 'Galio': 'mid', 'Viktor': 'mid', 'Hwei': 'mid', 'Smolder': 'mid',
    # ADC
    'Jinx': 'adc', 'Kaisa': 'adc', 'Sivir': 'adc', 'Ezreal': 'adc', 'Varus': 'adc',
    'Xayah': 'adc', 'Zeri': 'adc', 'Aphelios': 'adc', 'Ashe': 'adc', 'Senna': 'adc',
    'Kalista': 'adc', 'Draven': 'adc', 'MissFortune': 'adc', 'Lucian': 'adc',
    'Jhin': 'adc', 'Caitlyn': 'adc', 'Kogmaw': 'adc', 'Twitch': 'adc', 'Yunara': 'adc',
    # Support
    'Nautilus': 'support', 'Karma': 'support', 'Braum': 'support', 'Alistar': 'support',
    'Neeko': 'support', 'Leona': 'support', 'Rakan': 'support', 'Lulu': 'support',
    'Thresh': 'support', 'Renata': 'support', 'Milio': 'support', 'Yuumi': 'support',
    'TahmKench': 'support', 'Poppy': 'support', 'Zyra': 'support', 'Bard': 'support',
}


def normalize_player(name):
    """Remove team prefix from player name."""
    if pd.isna(name):
        return None
    name = str(name).strip()
    prefixes = ['T1', 'DK', 'GEN', 'HLE', 'BRO', 'KT', 'NS', 'BFX', 'DNF', 'DRX']
    for prefix in prefixes:
        if name.startswith(f'{prefix} '):
            return name[len(prefix)+1:].strip()
    return name


def get_role_hint(champion):
    """Get likely role for a champion."""
    if pd.isna(champion):
        return 'unknown'
    return ROLE_HINTS.get(str(champion).strip(), 'flex')


def main():
    base_path = Path(__file__).parent

    # Load fight data
    kills_df = pd.read_csv(base_path / 'derived' / 'fight_windows' / 'fight_kills.csv')
    fight_table_df = pd.read_csv(base_path / 'derived' / 'fight_table_5v5.csv')

    print(f'Loaded {len(kills_df)} kill events from {kills_df["fight_uid"].nunique()} fights')

    # Build gold state lookup
    fight_gold_state = {}
    for _, row in fight_table_df.iterrows():
        fight_uid = f"{row['game_id']}_{row['fight_id']}"
        team = row.get('team', 'blue')
        gold_state = row.get('gold_state', 'even')
        if fight_uid not in fight_gold_state:
            fight_gold_state[fight_uid] = {}
        fight_gold_state[fight_uid][team] = gold_state

    # Track stats
    player_stats = defaultdict(lambda: {
        'fights': 0, 'wins': 0, 'kills': 0, 'deaths': 0,
        'fights_ahead': 0, 'wins_ahead': 0,
        'fights_behind': 0, 'wins_behind': 0,
        'fights_even': 0, 'wins_even': 0,
        'first_kills': 0,
        'teams': set(),
        'champions': set(),
        'roles': set(),
    })

    champion_stats = defaultdict(lambda: {
        'fights': 0, 'wins': 0, 'kills': 0, 'deaths': 0,
        'fights_ahead': 0, 'wins_ahead': 0,
        'fights_behind': 0, 'wins_behind': 0,
        'fights_even': 0, 'wins_even': 0,
        'players': set(),
    })

    player_champion_stats = defaultdict(lambda: {
        'fights': 0, 'wins': 0, 'kills': 0, 'deaths': 0,
        'fights_ahead': 0, 'wins_ahead': 0,
        'fights_behind': 0, 'wins_behind': 0,
        'fights_even': 0, 'wins_even': 0,
    })

    # Process fights
    processed_fights = set()
    for fight_uid, fight_kills in kills_df.groupby('fight_uid'):
        if fight_uid in processed_fights:
            continue
        processed_fights.add(fight_uid)

        fight_winner = fight_kills.iloc[0]['fight_winner']
        blue_team = fight_kills.iloc[0]['blue_team']
        red_team = fight_kills.iloc[0]['red_team']

        gold_states = fight_gold_state.get(fight_uid, {'blue': 'even', 'red': 'even'})

        # Track participants
        participants = {}
        first_kill_time = float('inf')
        first_killer = None

        for _, kill in fight_kills.iterrows():
            game_time = kill.get('game_time', 0)

            # Killer
            killer_name = normalize_player(kill['killer_name'])
            killer_champ = str(kill['killer_champion']).strip() if not pd.isna(kill['killer_champion']) else None
            killer_team = kill['killer_team']

            if killer_name and killer_champ:
                key = (killer_name, killer_champ, killer_team)
                if key not in participants:
                    participants[key] = {'kills': 0, 'deaths': 0, 'team_abbr': blue_team if killer_team == 'blue' else red_team}
                participants[key]['kills'] += 1

                if game_time < first_kill_time:
                    first_kill_time = game_time
                    first_killer = key

            # Victim
            victim_name = normalize_player(kill['victim_name'])
            victim_champ = str(kill['victim_champion']).strip() if not pd.isna(kill['victim_champion']) else None
            victim_team = kill['victim_team']

            if victim_name and victim_champ:
                key = (victim_name, victim_champ, victim_team)
                if key not in participants:
                    participants[key] = {'kills': 0, 'deaths': 0, 'team_abbr': blue_team if victim_team == 'blue' else red_team}
                participants[key]['deaths'] += 1

        # Update stats
        for (player, champion, team), data in participants.items():
            team_won = (team == 'blue' and fight_winner == 'blue') or (team == 'red' and fight_winner == 'red')
            gold_state = gold_states.get(team, 'even')
            role = get_role_hint(champion)
            is_first_killer = (player, champion, team) == first_killer

            # Player stats
            ps = player_stats[player]
            ps['fights'] += 1
            ps['wins'] += int(team_won)
            ps['kills'] += data['kills']
            ps['deaths'] += data['deaths']
            ps['first_kills'] += int(is_first_killer)
            ps['teams'].add(data['team_abbr'])
            ps['champions'].add(champion)
            ps['roles'].add(role)

            if gold_state == 'ahead':
                ps['fights_ahead'] += 1
                ps['wins_ahead'] += int(team_won)
            elif gold_state == 'behind':
                ps['fights_behind'] += 1
                ps['wins_behind'] += int(team_won)
            else:
                ps['fights_even'] += 1
                ps['wins_even'] += int(team_won)

            # Champion stats
            cs = champion_stats[champion]
            cs['fights'] += 1
            cs['wins'] += int(team_won)
            cs['kills'] += data['kills']
            cs['deaths'] += data['deaths']
            cs['players'].add(player)

            if gold_state == 'ahead':
                cs['fights_ahead'] += 1
                cs['wins_ahead'] += int(team_won)
            elif gold_state == 'behind':
                cs['fights_behind'] += 1
                cs['wins_behind'] += int(team_won)
            else:
                cs['fights_even'] += 1
                cs['wins_even'] += int(team_won)

            # Player-champion combo
            pcs = player_champion_stats[(player, champion)]
            pcs['fights'] += 1
            pcs['wins'] += int(team_won)
            pcs['kills'] += data['kills']
            pcs['deaths'] += data['deaths']

            if gold_state == 'ahead':
                pcs['fights_ahead'] += 1
                pcs['wins_ahead'] += int(team_won)
            elif gold_state == 'behind':
                pcs['fights_behind'] += 1
                pcs['wins_behind'] += int(team_won)
            else:
                pcs['fights_even'] += 1
                pcs['wins_even'] += int(team_won)

    print(f'Processed {len(processed_fights)} fights')
    print(f'Tracked {len(player_stats)} players, {len(champion_stats)} champions, {len(player_champion_stats)} combos')

    # Export Player Stats
    player_rows = []
    for player, stats in player_stats.items():
        if stats['fights'] < 3:
            continue

        # Determine primary role based on most played champions
        role_counts = defaultdict(int)
        for champ in stats['champions']:
            role_counts[get_role_hint(champ)] += 1
        primary_role = max(role_counts.items(), key=lambda x: (x[1], x[0] != 'flex'))[0] if role_counts else 'unknown'

        row = {
            'player': player,
            'teams': '|'.join(sorted(stats['teams'])),
            'primary_role': primary_role,
            'champions_played': len(stats['champions']),
            'total_fights': stats['fights'],
            'fight_wins': stats['wins'],
            'fight_win_rate_pct': round(stats['wins'] / stats['fights'] * 100, 1),
            'total_kills': stats['kills'],
            'total_deaths': stats['deaths'],
            'kda_ratio': round((stats['kills'] + 0.5) / max(stats['deaths'], 1), 2),
            'first_kill_rate_pct': round(stats['first_kills'] / stats['fights'] * 100, 1),
            'fights_when_ahead': stats['fights_ahead'],
            'wr_when_ahead_pct': round(stats['wins_ahead'] / stats['fights_ahead'] * 100, 1) if stats['fights_ahead'] > 0 else None,
            'fights_when_behind': stats['fights_behind'],
            'wr_when_behind_pct': round(stats['wins_behind'] / stats['fights_behind'] * 100, 1) if stats['fights_behind'] > 0 else None,
            'fights_when_even': stats['fights_even'],
            'wr_when_even_pct': round(stats['wins_even'] / stats['fights_even'] * 100, 1) if stats['fights_even'] > 0 else None,
            'comeback_score': round((stats['wins_behind'] / stats['fights_behind'] - 0.30) * 100, 1) if stats['fights_behind'] >= 5 else None,
        }
        player_rows.append(row)

    player_df = pd.DataFrame(player_rows)
    player_df = player_df.sort_values('fight_win_rate_pct', ascending=False)
    player_df.to_csv(base_path / 'fight_stats_players.csv', index=False)
    print(f'Saved {len(player_df)} players to fight_stats_players.csv')

    # Export Champion Stats
    champ_rows = []
    for champion, stats in champion_stats.items():
        if stats['fights'] < 5:
            continue
        role = get_role_hint(champion)
        row = {
            'champion': champion,
            'role': role,
            'unique_players': len(stats['players']),
            'total_fights': stats['fights'],
            'fight_wins': stats['wins'],
            'fight_win_rate_pct': round(stats['wins'] / stats['fights'] * 100, 1),
            'total_kills': stats['kills'],
            'total_deaths': stats['deaths'],
            'kda_ratio': round((stats['kills'] + 0.5) / max(stats['deaths'], 1), 2),
            'kills_per_fight': round(stats['kills'] / stats['fights'], 2),
            'deaths_per_fight': round(stats['deaths'] / stats['fights'], 2),
            'fights_when_ahead': stats['fights_ahead'],
            'wr_when_ahead_pct': round(stats['wins_ahead'] / stats['fights_ahead'] * 100, 1) if stats['fights_ahead'] > 0 else None,
            'fights_when_behind': stats['fights_behind'],
            'wr_when_behind_pct': round(stats['wins_behind'] / stats['fights_behind'] * 100, 1) if stats['fights_behind'] > 0 else None,
            'fights_when_even': stats['fights_even'],
            'wr_when_even_pct': round(stats['wins_even'] / stats['fights_even'] * 100, 1) if stats['fights_even'] > 0 else None,
            'comeback_score': round((stats['wins_behind'] / stats['fights_behind'] - 0.30) * 100, 1) if stats['fights_behind'] >= 5 else None,
        }
        champ_rows.append(row)

    champ_df = pd.DataFrame(champ_rows)
    champ_df = champ_df.sort_values('fight_win_rate_pct', ascending=False)
    champ_df.to_csv(base_path / 'fight_stats_champions.csv', index=False)
    print(f'Saved {len(champ_df)} champions to fight_stats_champions.csv')

    # Export Player-Champion Combos
    combo_rows = []
    for (player, champion), stats in player_champion_stats.items():
        if stats['fights'] < 3:
            continue
        role = get_role_hint(champion)

        # Synergy = how much better is this player on this champ vs their average?
        player_avg = player_stats[player]['wins'] / max(player_stats[player]['fights'], 1)
        combo_avg = stats['wins'] / stats['fights']
        synergy = round((combo_avg - player_avg) * 100, 1)

        row = {
            'player': player,
            'champion': champion,
            'role': role,
            'total_fights': stats['fights'],
            'fight_wins': stats['wins'],
            'fight_win_rate_pct': round(stats['wins'] / stats['fights'] * 100, 1),
            'total_kills': stats['kills'],
            'total_deaths': stats['deaths'],
            'kda_ratio': round((stats['kills'] + 0.5) / max(stats['deaths'], 1), 2),
            'fights_when_ahead': stats['fights_ahead'],
            'wr_when_ahead_pct': round(stats['wins_ahead'] / stats['fights_ahead'] * 100, 1) if stats['fights_ahead'] > 0 else None,
            'fights_when_behind': stats['fights_behind'],
            'wr_when_behind_pct': round(stats['wins_behind'] / stats['fights_behind'] * 100, 1) if stats['fights_behind'] > 0 else None,
            'synergy_vs_player_avg': synergy,
        }
        combo_rows.append(row)

    combo_df = pd.DataFrame(combo_rows)
    combo_df = combo_df.sort_values('fight_win_rate_pct', ascending=False)
    combo_df.to_csv(base_path / 'fight_stats_player_champion.csv', index=False)
    print(f'Saved {len(combo_df)} player-champion combos to fight_stats_player_champion.csv')

    # Print summaries
    print('\n' + '='*70)
    print('TOP 15 PLAYERS BY FIGHT WIN RATE (min 10 fights)')
    print('='*70)
    top_players = player_df[player_df['total_fights'] >= 10].head(15)
    print(top_players[['player', 'teams', 'primary_role', 'total_fights',
                       'fight_win_rate_pct', 'wr_when_behind_pct', 'comeback_score']].to_string(index=False))

    print('\n' + '='*70)
    print('TOP 15 CHAMPIONS BY FIGHT WIN RATE (min 15 fights)')
    print('='*70)
    top_champs = champ_df[champ_df['total_fights'] >= 15].head(15)
    print(top_champs[['champion', 'role', 'total_fights',
                      'fight_win_rate_pct', 'wr_when_behind_pct', 'comeback_score']].to_string(index=False))

    print('\n' + '='*70)
    print('BEST COMEBACK CHAMPIONS (highest WR when behind, min 10 fights behind)')
    print('='*70)
    comeback_champs = champ_df[champ_df['fights_when_behind'] >= 10].nlargest(10, 'wr_when_behind_pct')
    print(comeback_champs[['champion', 'role', 'fights_when_behind',
                           'wr_when_behind_pct', 'fight_win_rate_pct']].to_string(index=False))

    print('\n' + '='*70)
    print('BEST PLAYER-CHAMPION SYNERGIES (vs player average, min 5 fights)')
    print('='*70)
    top_synergies = combo_df[combo_df['total_fights'] >= 5].nlargest(15, 'synergy_vs_player_avg')
    print(top_synergies[['player', 'champion', 'role', 'total_fights',
                         'fight_win_rate_pct', 'synergy_vs_player_avg']].to_string(index=False))

    print('\n' + '='*70)
    print('FILES CREATED:')
    print('='*70)
    print('1. fight_stats_players.csv - Player stats (sort by role, team, win rate)')
    print('2. fight_stats_champions.csv - Champion stats (sort by role, win rate)')
    print('3. fight_stats_player_champion.csv - Combos (sort by player/champ/role)')


if __name__ == '__main__':
    main()
