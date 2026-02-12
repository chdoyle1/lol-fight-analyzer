import json
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

# Load the detailed player data
with open('player_profiles_detailed.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# Create a list of records
records = []
for player, stats in data.items():
    # Get top 3 abilities as string
    top_abilities = ', '.join([f'{ab[0]}' for ab in stats.get('top_abilities', [])[:3]])

    # Get top 3 champions
    champs = stats.get('champions', {})
    top_champs = ', '.join(sorted(champs.keys(), key=lambda x: -champs[x])[:3])

    records.append({
        'Player': player,
        'Role': stats.get('role', '').upper(),
        'Games': stats.get('games', 0),
        'Kills': stats.get('kills', 0),
        'Deaths': stats.get('deaths', 0),
        'Assists': stats.get('assists', 0),
        'KDA': stats.get('kda', 0),
        'Solo Kills': stats.get('solo_kills', 0),
        'Solo Kill %': stats.get('solo_kill_rate', 0),
        'Priority Target %': stats.get('priority_focus_pct', 0),
        'Tank Focus %': stats.get('tank_focus_pct', 0),
        'Damage/Hit': stats.get('damage_per_hit', 0),
        'Total Damage': stats.get('total_damage', 0),
        'Early Death %': stats.get('early_death_rate', 0),
        'Avg Fight Duration (s)': stats.get('avg_death_fight_duration', 0),
        'Avg Fight Movement': stats.get('avg_fight_movement', 0),
        'Kill Contribution %': stats.get('avg_kill_share', 0),
        'Q Accuracy %': stats.get('skill_accuracy_q', 0),
        'Top Abilities': top_abilities,
        'Top Champions': top_champs,
    })

# Create DataFrame
df = pd.DataFrame(records)

# Sort by kills by default
df = df.sort_values('Kills', ascending=False)

# Save to Excel with formatting
with pd.ExcelWriter('LCK_Player_Profiles.xlsx', engine='openpyxl') as writer:
    df.to_excel(writer, sheet_name='All Players', index=False)

    workbook = writer.book
    worksheet = writer.sheets['All Players']

    # Format header
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )

    for cell in worksheet[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center')
        cell.border = thin_border

    # Format data cells
    for row in worksheet.iter_rows(min_row=2, max_row=len(df)+1):
        for cell in row:
            cell.border = thin_border
            if isinstance(cell.value, float):
                cell.number_format = '0.0'

    # Set column widths
    column_widths = {
        'A': 18,  # Player
        'B': 10,  # Role
        'C': 8,   # Games
        'D': 7,   # Kills
        'E': 7,   # Deaths
        'F': 8,   # Assists
        'G': 7,   # KDA
        'H': 10,  # Solo Kills
        'I': 11,  # Solo Kill %
        'J': 15,  # Priority Target %
        'K': 12,  # Tank Focus %
        'L': 11,  # Damage/Hit
        'M': 13,  # Total Damage
        'N': 13,  # Early Death %
        'O': 20,  # Avg Fight Duration
        'P': 17,  # Avg Fight Movement
        'Q': 17,  # Kill Contribution %
        'R': 13,  # Q Accuracy %
        'S': 35,  # Top Abilities
        'T': 30,  # Top Champions
    }

    for col, width in column_widths.items():
        worksheet.column_dimensions[col].width = width

    # Freeze header and player column
    worksheet.freeze_panes = 'B2'

    # Add auto-filter
    worksheet.auto_filter.ref = worksheet.dimensions

print('Excel file created: LCK_Player_Profiles.xlsx')
print(f'Total players: {len(df)}')
