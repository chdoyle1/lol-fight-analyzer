"""
Champion Statistics Analyzer
=============================
Calculates champion win rates and matchup statistics from LCK Grid data.

Usage:
    python champion_stats.py [champion_name]

Examples:
    python champion_stats.py              # Show all champion stats
    python champion_stats.py Syndra       # Show Syndra's stats and matchups
    python champion_stats.py "Syndra mid" # Show Syndra mid-lane matchups only
"""

import pandas as pd
import numpy as np
from collections import defaultdict
from pathlib import Path
import sys


class ChampionStatsAnalyzer:
    """Analyze champion statistics from parsed game data"""

    def __init__(self, data_file):
        self.df = pd.read_csv(data_file)
        self.roles = ['top', 'jungle', 'mid', 'adc', 'support']

        # Overall champion stats: {champ: {games, wins, picks_blue, picks_red}}
        self.champion_stats = defaultdict(lambda: {
            'games': 0, 'wins': 0, 'picks_blue': 0, 'picks_red': 0,
            'first_bloods': 0, 'first_towers': 0, 'first_dragons': 0
        })

        # Role-specific stats: {role: {champ: {games, wins}}}
        self.role_stats = {role: defaultdict(lambda: {'games': 0, 'wins': 0})
                          for role in self.roles}

        # Matchup stats: {role: {(champ_a, champ_b): {games, champ_a_wins}}}
        # champ_a is always alphabetically first
        self.matchups = {role: defaultdict(lambda: {'games': 0, 'first_wins': 0})
                        for role in self.roles}

        self._process_all_games()

    def _process_all_games(self):
        """Process all games to build statistics"""
        for _, row in self.df.iterrows():
            winner = row.get('winner')
            if pd.isna(winner):
                continue

            blue_won = (winner == 1)
            fb_team = row.get('first_blood')
            ft_team = row.get('first_tower')
            fd_team = row.get('first_dragon')

            # Process each role
            for role in self.roles:
                blue_champ = row.get(f'blue_{role}')
                red_champ = row.get(f'red_{role}')

                # Update blue champion stats
                if blue_champ and not pd.isna(blue_champ):
                    self.champion_stats[blue_champ]['games'] += 1
                    self.champion_stats[blue_champ]['picks_blue'] += 1
                    if blue_won:
                        self.champion_stats[blue_champ]['wins'] += 1
                    if fb_team == 'blue':
                        self.champion_stats[blue_champ]['first_bloods'] += 1
                    if ft_team == 'blue':
                        self.champion_stats[blue_champ]['first_towers'] += 1
                    if fd_team == 'blue':
                        self.champion_stats[blue_champ]['first_dragons'] += 1

                    # Role-specific
                    self.role_stats[role][blue_champ]['games'] += 1
                    if blue_won:
                        self.role_stats[role][blue_champ]['wins'] += 1

                # Update red champion stats
                if red_champ and not pd.isna(red_champ):
                    self.champion_stats[red_champ]['games'] += 1
                    self.champion_stats[red_champ]['picks_red'] += 1
                    if not blue_won:
                        self.champion_stats[red_champ]['wins'] += 1
                    if fb_team == 'red':
                        self.champion_stats[red_champ]['first_bloods'] += 1
                    if ft_team == 'red':
                        self.champion_stats[red_champ]['first_towers'] += 1
                    if fd_team == 'red':
                        self.champion_stats[red_champ]['first_dragons'] += 1

                    # Role-specific
                    self.role_stats[role][red_champ]['games'] += 1
                    if not blue_won:
                        self.role_stats[role][red_champ]['wins'] += 1

                # Update matchup stats
                if blue_champ and red_champ and not pd.isna(blue_champ) and not pd.isna(red_champ):
                    # Create consistent key (alphabetically sorted)
                    if blue_champ <= red_champ:
                        key = (blue_champ, red_champ)
                        first_won = blue_won
                    else:
                        key = (red_champ, blue_champ)
                        first_won = not blue_won

                    self.matchups[role][key]['games'] += 1
                    if first_won:
                        self.matchups[role][key]['first_wins'] += 1

    def get_all_champion_stats(self, min_games=5):
        """Get overall statistics for all champions"""
        stats = []
        for champ, data in self.champion_stats.items():
            if data['games'] >= min_games:
                wr = data['wins'] / data['games'] * 100
                fb_rate = data['first_bloods'] / data['games'] * 100
                ft_rate = data['first_towers'] / data['games'] * 100
                fd_rate = data['first_dragons'] / data['games'] * 100
                blue_pct = data['picks_blue'] / data['games'] * 100

                stats.append({
                    'Champion': champ,
                    'Games': data['games'],
                    'Wins': data['wins'],
                    'Win%': round(wr, 1),
                    'FB%': round(fb_rate, 1),
                    'FT%': round(ft_rate, 1),
                    'FD%': round(fd_rate, 1),
                    'Blue%': round(blue_pct, 1),
                })

        return pd.DataFrame(stats).sort_values('Games', ascending=False)

    def get_role_champion_stats(self, role, min_games=3):
        """Get statistics for champions in a specific role"""
        stats = []
        for champ, data in self.role_stats[role].items():
            if data['games'] >= min_games:
                wr = data['wins'] / data['games'] * 100
                stats.append({
                    'Champion': champ,
                    'Games': data['games'],
                    'Wins': data['wins'],
                    'Win%': round(wr, 1),
                })

        return pd.DataFrame(stats).sort_values('Games', ascending=False)

    def get_champion_matchups(self, champion, role=None, min_games=1):
        """Get all matchups for a specific champion"""
        matchups = []

        roles_to_check = [role] if role else self.roles

        for r in roles_to_check:
            for (champ_a, champ_b), data in self.matchups[r].items():
                if data['games'] < min_games:
                    continue

                if champ_a == champion:
                    opponent = champ_b
                    wins = data['first_wins']
                    wr = wins / data['games'] * 100
                elif champ_b == champion:
                    opponent = champ_a
                    wins = data['games'] - data['first_wins']
                    wr = wins / data['games'] * 100
                else:
                    continue

                matchups.append({
                    'Role': r.upper(),
                    'Opponent': opponent,
                    'Games': data['games'],
                    f'{champion} Wins': wins,
                    f'{champion} Win%': round(wr, 1),
                })

        if not matchups:
            return pd.DataFrame()

        return pd.DataFrame(matchups).sort_values('Games', ascending=False)

    def get_matchup_table(self, role, min_games=1):
        """Get full matchup table for a role"""
        matchups = []

        for (champ_a, champ_b), data in self.matchups[role].items():
            if data['games'] < min_games:
                continue

            wr_a = data['first_wins'] / data['games'] * 100
            wr_b = 100 - wr_a

            matchups.append({
                'Champion A': champ_a,
                'Champion B': champ_b,
                'Games': data['games'],
                f'{champ_a} Win%': round(wr_a, 1),
                f'{champ_b} Win%': round(wr_b, 1),
            })

        return pd.DataFrame(matchups).sort_values('Games', ascending=False)

    def print_champion_report(self, champion, role=None):
        """Print a detailed report for a champion"""
        print(f"\n{'='*60}")
        print(f"CHAMPION REPORT: {champion.upper()}")
        print('='*60)

        # Overall stats
        stats = self.champion_stats.get(champion)
        if not stats or stats['games'] == 0:
            print(f"No data found for {champion}")
            return

        wr = stats['wins'] / stats['games'] * 100
        print(f"\nOVERALL STATS:")
        print(f"  Games: {stats['games']}")
        print(f"  Win Rate: {wr:.1f}%")
        print(f"  Blue Side: {stats['picks_blue']} ({stats['picks_blue']/stats['games']*100:.1f}%)")
        print(f"  Red Side: {stats['picks_red']} ({stats['picks_red']/stats['games']*100:.1f}%)")
        print(f"  First Blood Rate: {stats['first_bloods']/stats['games']*100:.1f}%")
        print(f"  First Tower Rate: {stats['first_towers']/stats['games']*100:.1f}%")
        print(f"  First Dragon Rate: {stats['first_dragons']/stats['games']*100:.1f}%")

        # Role breakdown
        print(f"\nROLE BREAKDOWN:")
        for r in self.roles:
            role_data = self.role_stats[r].get(champion)
            if role_data and role_data['games'] > 0:
                role_wr = role_data['wins'] / role_data['games'] * 100
                print(f"  {r.upper():8} - {role_data['games']:3} games, {role_wr:.1f}% WR")

        # Matchups
        print(f"\nMATCHUPS (sorted by games played):")
        matchups_df = self.get_champion_matchups(champion, role=role, min_games=1)
        if len(matchups_df) > 0:
            # Group by role if showing all roles
            if role is None:
                for r in self.roles:
                    role_matchups = matchups_df[matchups_df['Role'] == r.upper()]
                    if len(role_matchups) > 0:
                        print(f"\n  {r.upper()}:")
                        for _, row in role_matchups.head(15).iterrows():
                            games = row['Games']
                            wr = row[f'{champion} Win%']
                            opp = row['Opponent']
                            bar = '#' * int(wr / 10) + '-' * (10 - int(wr / 10))
                            print(f"    vs {opp:15} {games:3}g  {bar} {wr:5.1f}%")
            else:
                for _, row in matchups_df.head(20).iterrows():
                    games = row['Games']
                    wr = row[f'{champion} Win%']
                    opp = row['Opponent']
                    bar = '#' * int(wr / 10) + '-' * (10 - int(wr / 10))
                    print(f"    vs {opp:15} {games:3}g  {bar} {wr:5.1f}%")
        else:
            print("  No matchup data available")

    def export_all_stats(self, output_dir):
        """Export all statistics to CSV files"""
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)

        # Overall champion stats
        all_stats = self.get_all_champion_stats(min_games=1)
        all_stats.to_csv(output_path / 'champion_overall_stats.csv', index=False)
        print(f"Saved: champion_overall_stats.csv ({len(all_stats)} champions)")

        # Role-specific stats
        for role in self.roles:
            role_stats = self.get_role_champion_stats(role, min_games=1)
            role_stats.to_csv(output_path / f'champion_{role}_stats.csv', index=False)
            print(f"Saved: champion_{role}_stats.csv ({len(role_stats)} champions)")

        # Matchup tables
        for role in self.roles:
            matchups = self.get_matchup_table(role, min_games=1)
            if len(matchups) > 0:
                matchups.to_csv(output_path / f'matchups_{role}.csv', index=False)
                print(f"Saved: matchups_{role}.csv ({len(matchups)} matchups)")

        print(f"\nAll stats exported to: {output_path}")


def main():
    data_file = Path(__file__).parent / "enhanced_props_data.csv"

    if not data_file.exists():
        print(f"Data file not found: {data_file}")
        print("Run enhanced_grid_parser.py first to generate the data.")
        return

    print("Loading champion statistics...")
    analyzer = ChampionStatsAnalyzer(data_file)

    # Check command line arguments
    if len(sys.argv) > 1:
        arg = ' '.join(sys.argv[1:])

        # Check if role is specified
        role = None
        champion = arg
        for r in analyzer.roles:
            if r in arg.lower():
                role = r
                champion = arg.lower().replace(r, '').strip()
                break

        # Capitalize champion name properly
        champion = champion.title()

        analyzer.print_champion_report(champion, role=role)
    else:
        # Show summary and export
        print("\n" + "="*60)
        print("LCK CHAMPION STATISTICS SUMMARY")
        print("="*60)

        total_games = len(analyzer.df[analyzer.df['winner'].notna()])
        print(f"\nTotal games analyzed: {total_games}")
        print(f"Unique champions: {len(analyzer.champion_stats)}")

        # Top champions by games
        print("\nTOP 20 CHAMPIONS BY GAMES PLAYED:")
        print("-"*60)
        top_champs = analyzer.get_all_champion_stats(min_games=10).head(20)
        print(top_champs.to_string(index=False))

        # Highest win rate (min 20 games)
        print("\nHIGHEST WIN RATE (min 20 games):")
        print("-"*60)
        all_stats = analyzer.get_all_champion_stats(min_games=20)
        top_wr = all_stats.sort_values('Win%', ascending=False).head(15)
        print(top_wr[['Champion', 'Games', 'Win%']].to_string(index=False))

        # Lowest win rate (min 20 games)
        print("\nLOWEST WIN RATE (min 20 games):")
        print("-"*60)
        low_wr = all_stats.sort_values('Win%', ascending=True).head(15)
        print(low_wr[['Champion', 'Games', 'Win%']].to_string(index=False))

        # Export all stats
        print("\n" + "="*60)
        print("EXPORTING ALL STATISTICS...")
        print("="*60)
        analyzer.export_all_stats(Path(__file__).parent / "champion_stats")

        print("\n" + "="*60)
        print("USAGE EXAMPLES:")
        print("="*60)
        print("  python champion_stats.py Syndra       # Syndra's stats and matchups")
        print("  python champion_stats.py Azir         # Azir's stats and matchups")
        print("  python champion_stats.py \"Syndra mid\" # Syndra mid-lane matchups only")


if __name__ == "__main__":
    main()
