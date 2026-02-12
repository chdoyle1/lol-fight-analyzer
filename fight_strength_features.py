"""
Fight Strength Features
========================
Builds player-champion and champion-level fighting statistics from historical fight data.
These features capture "fighting strength" independent of gold leads -
measuring who wins fights when ahead, behind, or even.

Usage:
    from fight_strength_features import FightStrengthDatabase

    # Build database from historical data
    db = FightStrengthDatabase()
    db.load_fight_data('derived/fight_windows/fight_kills.csv',
                       'derived/fight_windows/fight_summary.csv')

    # Get team fighting strength for a draft
    blue_strength = db.get_team_strength(['Faker', 'Zeus', ...], ['Ahri', 'Gnar', ...])
"""

import pandas as pd
import numpy as np
from collections import defaultdict
from pathlib import Path


class FightStrengthDatabase:
    """
    Tracks fighting performance for players, champions, and player-champion combos.

    Key insight: A player who wins fights when their team is behind in gold
    indicates either strong fighting skill or a strong teamfight champion.
    This is predictive for future game outcomes.
    """

    def __init__(self, min_fights=3):
        """
        Args:
            min_fights: Minimum fights required for reliable statistics
        """
        self.min_fights = min_fights

        # Player-Champion combo stats: {(player, champion): stats_dict}
        self.player_champion_stats = defaultdict(lambda: {
            'fights': 0,
            'wins': 0,
            'kills': 0,
            'deaths': 0,
            'first_kills': 0,
            # By gold state
            'fights_ahead': 0, 'wins_ahead': 0,
            'fights_behind': 0, 'wins_behind': 0,
            'fights_even': 0, 'wins_even': 0,
        })

        # Champion-only stats (aggregated across all players)
        self.champion_stats = defaultdict(lambda: {
            'fights': 0, 'wins': 0, 'kills': 0, 'deaths': 0,
            'fights_behind': 0, 'wins_behind': 0,
        })

        # Player-only stats (aggregated across all champions)
        self.player_stats = defaultdict(lambda: {
            'fights': 0, 'wins': 0, 'kills': 0, 'deaths': 0,
            'fights_behind': 0, 'wins_behind': 0,
        })

        # Team name mapping (abbreviation -> full name)
        self.team_mapping = {
            'T1': 'T1',
            'DRX': 'DRX',
            'DK': 'Dplus KIA',
            'GEN': 'Gen.G',
            'HLE': 'Hanwha Life Esports',
            'BRO': 'OKSavingsBank BRION',
            'KT': 'KT Rolster',
            'NS': 'NongShim REDFORCE',
            'BFX': 'BNK FearX',
            'DNF': 'KWANGDONG FREECS',
        }

        # Processed fight UIDs to avoid double-counting
        self._processed_fights = set()

    def _normalize_player_name(self, name):
        """Normalize player name (remove team prefix if present)."""
        if pd.isna(name):
            return None
        name = str(name).strip()
        # Remove team prefix like "DK ShowMaker" -> "ShowMaker"
        for prefix in self.team_mapping.keys():
            if name.startswith(f'{prefix} '):
                return name[len(prefix)+1:].strip()
        return name

    def _normalize_champion_name(self, name):
        """Normalize champion name."""
        if pd.isna(name):
            return None
        return str(name).strip()

    def load_fight_data(self, kills_path, fight_table_path):
        """
        Load and process fight data from CSV files.

        Args:
            kills_path: Path to fight_kills.csv (has player/champion per kill)
            fight_table_path: Path to fight_table_5v5.csv (has gold_state per team per fight)
        """
        kills_df = pd.read_csv(kills_path)

        # Try to load fight table for gold state info
        fight_info = {}
        try:
            fight_table_df = pd.read_csv(fight_table_path)
            print(f"Loading fight data: {len(kills_df)} kill events, {len(fight_table_df)} fight-team records")

            # Build fight-level info from fight_table (which has one row per team per fight)
            for _, row in fight_table_df.iterrows():
                fight_uid = f"{row['game_id']}_{row['fight_id']}"
                team_side = row.get('team', 'blue')  # 'blue' or 'red'
                gold_state = row.get('gold_state', 'even')

                if fight_uid not in fight_info:
                    fight_info[fight_uid] = {
                        'blue_gold_state': 'even',
                        'red_gold_state': 'even',
                    }

                if team_side == 'blue':
                    fight_info[fight_uid]['blue_gold_state'] = gold_state
                else:
                    fight_info[fight_uid]['red_gold_state'] = gold_state

        except Exception as e:
            print(f"Warning: Could not load fight table: {e}")
            print(f"Using kills data only: {len(kills_df)} kill events")

        # Process each kill to build player-champion stats
        # Group kills by fight_uid first
        for fight_uid, fight_kills in kills_df.groupby('fight_uid'):
            if fight_uid in self._processed_fights:
                continue
            self._processed_fights.add(fight_uid)

            fight_winner = fight_kills.iloc[0]['fight_winner']
            blue_team = fight_kills.iloc[0]['blue_team']
            red_team = fight_kills.iloc[0]['red_team']

            # Get gold state from summary if available
            info = fight_info.get(fight_uid, {})
            blue_gold_state = info.get('blue_gold_state', 'even')
            red_gold_state = info.get('red_gold_state', 'even')

            # Track participants in this fight
            fight_participants = {}  # {(player, champion, team): {'kills': N, 'deaths': M}}

            for _, kill in fight_kills.iterrows():
                killer_name = self._normalize_player_name(kill['killer_name'])
                killer_champ = self._normalize_champion_name(kill['killer_champion'])
                killer_team = kill['killer_team']

                victim_name = self._normalize_player_name(kill['victim_name'])
                victim_champ = self._normalize_champion_name(kill['victim_champion'])
                victim_team = kill['victim_team']

                # Track killer
                if killer_name and killer_champ:
                    key = (killer_name, killer_champ, killer_team)
                    if key not in fight_participants:
                        fight_participants[key] = {'kills': 0, 'deaths': 0, 'first_kill': False}
                    fight_participants[key]['kills'] += 1

                    # First kill in fight?
                    if len([k for k, v in fight_participants.items() if v['kills'] > 0]) == 1:
                        fight_participants[key]['first_kill'] = True

                # Track victim
                if victim_name and victim_champ:
                    key = (victim_name, victim_champ, victim_team)
                    if key not in fight_participants:
                        fight_participants[key] = {'kills': 0, 'deaths': 0, 'first_kill': False}
                    fight_participants[key]['deaths'] += 1

            # Update stats for each participant
            for (player, champion, team), data in fight_participants.items():
                # Determine if this player's team won the fight
                team_won = (
                    (team == 'blue' and fight_winner == 'blue') or
                    (team == 'red' and fight_winner == 'red')
                )

                # Get gold state for this team
                gold_state = blue_gold_state if team == 'blue' else red_gold_state
                if gold_state is None:
                    gold_state = 'even'

                # Update player-champion stats
                pc_stats = self.player_champion_stats[(player, champion)]
                pc_stats['fights'] += 1
                pc_stats['wins'] += int(team_won)
                pc_stats['kills'] += data['kills']
                pc_stats['deaths'] += data['deaths']
                pc_stats['first_kills'] += int(data['first_kill'])

                # Gold state specific
                if gold_state == 'ahead':
                    pc_stats['fights_ahead'] += 1
                    pc_stats['wins_ahead'] += int(team_won)
                elif gold_state == 'behind':
                    pc_stats['fights_behind'] += 1
                    pc_stats['wins_behind'] += int(team_won)
                else:
                    pc_stats['fights_even'] += 1
                    pc_stats['wins_even'] += int(team_won)

                # Update champion stats
                c_stats = self.champion_stats[champion]
                c_stats['fights'] += 1
                c_stats['wins'] += int(team_won)
                c_stats['kills'] += data['kills']
                c_stats['deaths'] += data['deaths']
                if gold_state == 'behind':
                    c_stats['fights_behind'] += 1
                    c_stats['wins_behind'] += int(team_won)

                # Update player stats
                p_stats = self.player_stats[player]
                p_stats['fights'] += 1
                p_stats['wins'] += int(team_won)
                p_stats['kills'] += data['kills']
                p_stats['deaths'] += data['deaths']
                if gold_state == 'behind':
                    p_stats['fights_behind'] += 1
                    p_stats['wins_behind'] += int(team_won)

        print(f"Processed {len(self._processed_fights)} fights")
        print(f"Tracked {len(self.player_champion_stats)} player-champion combos")
        print(f"Tracked {len(self.champion_stats)} unique champions")
        print(f"Tracked {len(self.player_stats)} unique players")

    def get_player_champion_stats(self, player, champion):
        """
        Get fighting stats for a specific player-champion combo.

        Returns dict with:
            - fight_win_rate: Overall fight win rate
            - fight_win_rate_behind: Win rate when behind in gold
            - fight_win_rate_ahead: Win rate when ahead in gold
            - kda: Kill/death ratio in fights
            - first_kill_rate: Rate of getting first kill
            - fights: Total fights (for confidence)
        """
        player = self._normalize_player_name(player)
        champion = self._normalize_champion_name(champion)

        stats = self.player_champion_stats.get((player, champion))
        if stats is None or stats['fights'] < self.min_fights:
            return None

        return {
            'fight_win_rate': stats['wins'] / stats['fights'],
            'fight_win_rate_behind': (
                stats['wins_behind'] / stats['fights_behind']
                if stats['fights_behind'] >= self.min_fights else None
            ),
            'fight_win_rate_ahead': (
                stats['wins_ahead'] / stats['fights_ahead']
                if stats['fights_ahead'] >= self.min_fights else None
            ),
            'kda': (stats['kills'] + 0.5) / max(stats['deaths'], 1),
            'first_kill_rate': stats['first_kills'] / stats['fights'],
            'fights': stats['fights'],
        }

    def get_champion_stats(self, champion):
        """Get aggregated fight stats for a champion (across all players)."""
        champion = self._normalize_champion_name(champion)
        stats = self.champion_stats.get(champion)

        if stats is None or stats['fights'] < self.min_fights:
            return None

        return {
            'fight_win_rate': stats['wins'] / stats['fights'],
            'fight_win_rate_behind': (
                stats['wins_behind'] / stats['fights_behind']
                if stats['fights_behind'] >= self.min_fights else None
            ),
            'kda': (stats['kills'] + 0.5) / max(stats['deaths'], 1),
            'fights': stats['fights'],
        }

    def get_player_stats(self, player):
        """Get aggregated fight stats for a player (across all champions)."""
        player = self._normalize_player_name(player)
        stats = self.player_stats.get(player)

        if stats is None or stats['fights'] < self.min_fights:
            return None

        return {
            'fight_win_rate': stats['wins'] / stats['fights'],
            'fight_win_rate_behind': (
                stats['wins_behind'] / stats['fights_behind']
                if stats['fights_behind'] >= self.min_fights else None
            ),
            'kda': (stats['kills'] + 0.5) / max(stats['deaths'], 1),
            'fights': stats['fights'],
        }

    def get_team_strength_features(self, players, champions):
        """
        Compute team fighting strength features for a draft.

        Args:
            players: List of 5 player names [top, jg, mid, adc, sup]
            champions: List of 5 champion names [top, jg, mid, adc, sup]

        Returns:
            dict of features for this team's fighting strength
        """
        features = {}

        # Collect stats for aggregation
        pc_win_rates = []
        pc_win_rates_behind = []
        champ_win_rates = []
        champ_win_rates_behind = []
        player_win_rates = []
        player_win_rates_behind = []
        kdas = []

        for player, champion in zip(players, champions):
            # Player-champion combo
            pc_stats = self.get_player_champion_stats(player, champion)
            if pc_stats:
                pc_win_rates.append(pc_stats['fight_win_rate'])
                if pc_stats['fight_win_rate_behind'] is not None:
                    pc_win_rates_behind.append(pc_stats['fight_win_rate_behind'])
                kdas.append(pc_stats['kda'])

            # Champion stats (fallback/supplement)
            c_stats = self.get_champion_stats(champion)
            if c_stats:
                champ_win_rates.append(c_stats['fight_win_rate'])
                if c_stats['fight_win_rate_behind'] is not None:
                    champ_win_rates_behind.append(c_stats['fight_win_rate_behind'])

            # Player stats (fallback/supplement)
            p_stats = self.get_player_stats(player)
            if p_stats:
                player_win_rates.append(p_stats['fight_win_rate'])
                if p_stats['fight_win_rate_behind'] is not None:
                    player_win_rates_behind.append(p_stats['fight_win_rate_behind'])

        # Aggregate features
        features['team_pc_fight_wr'] = np.mean(pc_win_rates) if pc_win_rates else 0.5
        features['team_pc_fight_wr_behind'] = np.mean(pc_win_rates_behind) if pc_win_rates_behind else 0.5
        features['team_champ_fight_wr'] = np.mean(champ_win_rates) if champ_win_rates else 0.5
        features['team_champ_fight_wr_behind'] = np.mean(champ_win_rates_behind) if champ_win_rates_behind else 0.5
        features['team_player_fight_wr'] = np.mean(player_win_rates) if player_win_rates else 0.5
        features['team_player_fight_wr_behind'] = np.mean(player_win_rates_behind) if player_win_rates_behind else 0.5
        features['team_avg_kda'] = np.mean(kdas) if kdas else 2.0

        # Combined strength (weighted average)
        # Player-champion specific is most valuable, then player skill, then champion
        weights = [0.5, 0.3, 0.2]  # pc, player, champion
        combined_wr = (
            features['team_pc_fight_wr'] * weights[0] +
            features['team_player_fight_wr'] * weights[1] +
            features['team_champ_fight_wr'] * weights[2]
        )
        features['team_combined_fight_strength'] = combined_wr

        # Same for "when behind" - this is the key insight
        combined_behind = (
            features['team_pc_fight_wr_behind'] * weights[0] +
            features['team_player_fight_wr_behind'] * weights[1] +
            features['team_champ_fight_wr_behind'] * weights[2]
        )
        features['team_combined_fight_strength_behind'] = combined_behind

        return features

    def get_game_features(self, blue_players, blue_champions, red_players, red_champions):
        """
        Get all fight strength features for a game.

        Args:
            blue_players: List of 5 player names for blue side
            blue_champions: List of 5 champion names for blue side
            red_players: List of 5 player names for red side
            red_champions: List of 5 champion names for red side

        Returns:
            dict of features including differentials
        """
        blue_features = self.get_team_strength_features(blue_players, blue_champions)
        red_features = self.get_team_strength_features(red_players, red_champions)

        features = {}

        # Add blue/red prefixed features
        for key, val in blue_features.items():
            features[f'blue_{key}'] = val
        for key, val in red_features.items():
            features[f'red_{key}'] = val

        # Differentials (blue perspective)
        for key in blue_features.keys():
            features[f'{key}_diff'] = blue_features[key] - red_features[key]

        return features


def build_database():
    """Build and return the fight strength database from local data."""
    db = FightStrengthDatabase(min_fights=3)

    base_path = Path(__file__).parent
    kills_path = base_path / 'derived' / 'fight_windows' / 'fight_kills.csv'
    fight_table_path = base_path / 'derived' / 'fight_table_5v5.csv'

    if kills_path.exists():
        db.load_fight_data(kills_path, fight_table_path)
    else:
        print(f"Warning: Fight data not found at {kills_path}")

    return db


def main():
    """Test the fight strength database."""
    print("Building Fight Strength Database...")
    db = build_database()

    print("\n" + "="*60)
    print("TOP PLAYERS BY FIGHT WIN RATE")
    print("="*60)

    # Sort players by fight win rate
    player_rankings = []
    for player, stats in db.player_stats.items():
        if stats['fights'] >= 10:
            wr = stats['wins'] / stats['fights']
            player_rankings.append((player, wr, stats['fights']))

    player_rankings.sort(key=lambda x: x[1], reverse=True)
    print("\nTop 10 players (min 10 fights):")
    for player, wr, fights in player_rankings[:10]:
        print(f"  {player:20} {wr:.1%} ({fights} fights)")

    print("\n" + "="*60)
    print("TOP CHAMPIONS BY FIGHT WIN RATE")
    print("="*60)

    champ_rankings = []
    for champ, stats in db.champion_stats.items():
        if stats['fights'] >= 20:
            wr = stats['wins'] / stats['fights']
            champ_rankings.append((champ, wr, stats['fights']))

    champ_rankings.sort(key=lambda x: x[1], reverse=True)
    print("\nTop 10 champions (min 20 fights):")
    for champ, wr, fights in champ_rankings[:10]:
        print(f"  {champ:20} {wr:.1%} ({fights} fights)")

    print("\n" + "="*60)
    print("BEST 'COMEBACK' CHAMPIONS (Win fights when behind)")
    print("="*60)

    comeback_rankings = []
    for champ, stats in db.champion_stats.items():
        if stats['fights_behind'] >= 10:
            wr = stats['wins_behind'] / stats['fights_behind']
            comeback_rankings.append((champ, wr, stats['fights_behind']))

    comeback_rankings.sort(key=lambda x: x[1], reverse=True)
    print("\nTop 10 champions when behind (min 10 fights behind):")
    for champ, wr, fights in comeback_rankings[:10]:
        print(f"  {champ:20} {wr:.1%} ({fights} fights)")

    # Example: Compare two teams
    print("\n" + "="*60)
    print("EXAMPLE: Team Fighting Strength Comparison")
    print("="*60)

    # Sample T1 vs Gen.G matchup
    t1_players = ['Zeus', 'Oner', 'Faker', 'Gumayusi', 'Keria']
    t1_champs = ['Gnar', 'Vi', 'Ahri', 'Jinx', 'Nautilus']

    gen_players = ['Kiin', 'Canyon', 'Chovy', 'Peyz', 'Lehends']
    gen_champs = ['Renekton', 'Sejuani', 'Azir', 'Xayah', 'Rakan']

    features = db.get_game_features(t1_players, t1_champs, gen_players, gen_champs)

    print(f"\nBlue (T1): {t1_players}")
    print(f"  Champions: {t1_champs}")
    print(f"  Combined Fight Strength: {features.get('blue_team_combined_fight_strength', 0.5):.1%}")
    print(f"  Fight Strength When Behind: {features.get('blue_team_combined_fight_strength_behind', 0.5):.1%}")

    print(f"\nRed (Gen.G): {gen_players}")
    print(f"  Champions: {gen_champs}")
    print(f"  Combined Fight Strength: {features.get('red_team_combined_fight_strength', 0.5):.1%}")
    print(f"  Fight Strength When Behind: {features.get('red_team_combined_fight_strength_behind', 0.5):.1%}")

    print(f"\nDifferential (blue perspective):")
    print(f"  Fight Strength Diff: {features.get('team_combined_fight_strength_diff', 0):+.1%}")
    print(f"  Behind Strength Diff: {features.get('team_combined_fight_strength_behind_diff', 0):+.1%}")


if __name__ == '__main__':
    main()
