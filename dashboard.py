"""
LCK Player Champion Analysis Dashboard
======================================
Clean, single-page dashboard for comparing players on specific champions.

Run: python -m streamlit run dashboard.py
"""

import streamlit as st
import pandas as pd
import numpy as np

# =============================================================================
# PAGE CONFIG
# =============================================================================

st.set_page_config(
    page_title="LCK Champion Analysis",
    page_icon="🎮",
    layout="wide"
)

# Clean styling
st.markdown("""
<style>
    .block-container {padding-top: 1rem; padding-bottom: 1rem;}
    h1 {margin-bottom: 0.5rem;}
    .stMultiSelect {margin-bottom: 0.5rem;}
</style>
""", unsafe_allow_html=True)

# =============================================================================
# LOAD DATA
# =============================================================================

@st.cache_data
def load_data():
    df = pd.read_excel('LCK_Champion_Performance_Full.xlsx', sheet_name='All Data (Full Game)')
    return df

df = load_data()

# =============================================================================
# HEADER & FILTERS
# =============================================================================

st.title("🎮 LCK Player Champion Analysis")

# Main filters in columns
col1, col2, col3, col4 = st.columns([2, 2, 1, 1])

with col1:
    # Champion selector
    all_champions = sorted(df['Champion'].unique())
    selected_champions = st.multiselect(
        "🏆 Select Champions",
        all_champions,
        default=[],
        placeholder="Select champions to compare players..."
    )

with col2:
    # Role filter
    all_roles = sorted(df['Role'].unique())
    selected_roles = st.multiselect(
        "🎯 Roles",
        all_roles,
        default=all_roles
    )

with col3:
    # Min games
    min_games = st.number_input("Min Games", min_value=1, max_value=20, value=1)

with col4:
    # Time phase
    time_phase = st.selectbox(
        "Time Phase",
        ["Full Game", "Early", "Mid", "Late"],
        index=0
    )

# Load appropriate time phase data
@st.cache_data
def load_phase_data(phase):
    sheet_map = {
        "Full Game": "All Data (Full Game)",
        "Early": "Early (0-10m)",
        "Mid": "Mid (10-20m)",
        "Late": "Late (20+m)"
    }
    return pd.read_excel('LCK_Champion_Performance_Full.xlsx', sheet_name=sheet_map[phase])

df = load_phase_data(time_phase)

# =============================================================================
# FILTER & AGGREGATE DATA
# =============================================================================

# Apply role filter
filtered_df = df[df['Role'].isin(selected_roles)]

# Apply champion filter
if selected_champions:
    filtered_df = filtered_df[filtered_df['Champion'].isin(selected_champions)]

# Apply min games filter (per champion row first)
filtered_df = filtered_df[filtered_df['Games'] >= min_games]

if len(filtered_df) == 0:
    st.warning("No data matches your filters. Select champions or adjust filters.")
    st.stop()

# Aggregate by player (combine stats across selected champions)
def aggregate_players(df):
    """Aggregate all stats across champions for each player."""

    # Columns to sum
    sum_cols = [
        'Games', 'Wins', 'Losses', 'K', 'D', 'A', 'Solo Kills',
        'Total Damage', 'Burst Damage',
        'Q Casts', 'Q Hits', 'Q Damage',
        'W Casts', 'W Hits', 'W Damage',
        'E Casts', 'E Hits', 'E Damage',
        'R Casts', 'R Hits', 'R Damage',
        'CC Hits', 'CC->Kill',
        'Fights', 'Fights Won'
    ]

    # Columns to average (weighted by games would be better but this is simpler)
    avg_cols = [
        'Priority Target %', 'Tank Focus %',
        'Dmg to ADC %', 'Dmg to MID %', 'Dmg to SUP %', 'Dmg to JNG %', 'Dmg to TOP %',
        'Magic Dmg %', 'Physical Dmg %', 'True Dmg %', 'Auto Dmg %',
        'Early Death %', 'Avg Fight Duration', 'Avg Attackers', 'Avg Fight Movement',
        'Kill Contribution %', 'Safety-Adj Damage', 'Aggression Score', 'Risk/Reward',
        'CC Priority %', 'Damage/Hit'
    ]

    agg_dict = {'Team': 'first', 'Role': 'first'}

    for col in sum_cols:
        if col in df.columns:
            agg_dict[col] = 'sum'

    for col in avg_cols:
        if col in df.columns:
            agg_dict[col] = 'mean'

    # Group by player
    grouped = df.groupby('Player').agg(agg_dict).reset_index()

    # Calculate derived metrics
    grouped['Win %'] = (grouped['Wins'] / grouped['Games'] * 100).round(1)
    grouped['KDA'] = ((grouped['K'] + grouped['A']) / grouped['D'].clip(lower=1)).round(2)
    grouped['Solo Kill %'] = (grouped['Solo Kills'] / grouped['K'].clip(lower=1) * 100).round(1)

    # Damage metrics
    grouped['Dmg/Game'] = (grouped['Total Damage'] / grouped['Games']).round(0)
    grouped['Burst Dmg %'] = (grouped['Burst Damage'] / grouped['Total Damage'].clip(lower=1) * 100).round(1)
    grouped['Damage/Death'] = (grouped['Total Damage'] / grouped['D'].clip(lower=1)).round(0)

    # Ability metrics
    for ab in ['Q', 'W', 'E', 'R']:
        casts = grouped[f'{ab} Casts'].clip(lower=1)
        hits = grouped[f'{ab} Hits'].clip(lower=1)
        grouped[f'{ab} Hit %'] = (grouped[f'{ab} Hits'] / casts * 100).round(1)
        grouped[f'{ab} Dmg/Cast'] = (grouped[f'{ab} Damage'] / casts).round(0)
        grouped[f'{ab} Dmg/Hit'] = (grouped[f'{ab} Damage'] / hits).round(0)

    grouped['R/Game'] = (grouped['R Casts'] / grouped['Games']).round(1)

    # CC metrics
    grouped['CC Hits/Game'] = (grouped['CC Hits'] / grouped['Games']).round(1)
    grouped['CC->Kill %'] = (grouped['CC->Kill'] / grouped['CC Hits'].clip(lower=1) * 100).round(1)

    # Fight metrics
    grouped['Fight Win %'] = (grouped['Fights Won'] / grouped['Fights'].clip(lower=1) * 100).round(1)

    return grouped

# Get aggregated data
agg_df = aggregate_players(filtered_df)

# =============================================================================
# SUMMARY STATS
# =============================================================================

st.markdown("---")

# Show what we're looking at
champ_text = ", ".join(selected_champions) if selected_champions else "All Champions"
st.markdown(f"### Comparing **{len(agg_df)} players** on **{champ_text}** ({time_phase})")

# Quick stats
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Players", len(agg_df))
c2.metric("Total Games", int(agg_df['Games'].sum()))
c3.metric("Avg Win %", f"{agg_df['Win %'].mean():.1f}%")
c4.metric("Avg KDA", f"{agg_df['KDA'].mean():.2f}")
c5.metric("Avg Dmg/Game", f"{agg_df['Dmg/Game'].mean():,.0f}")

# =============================================================================
# MAIN DATA TABLE - ALL METRICS
# =============================================================================

st.markdown("---")
st.markdown("### 📊 Player Comparison")

# Sort controls
sort_col1, sort_col2 = st.columns([3, 1])
with sort_col1:
    sort_options = ['Games', 'Win %', 'KDA', 'Dmg/Game', 'Damage/Death', 'Solo Kills', 'Q Hit %', 'E Hit %', 'R Hit %',
                    'CC Hits/Game', 'Fight Win %', 'Kill Contribution %', 'Aggression Score', 'Risk/Reward', 'Avg Fight Movement']
    sort_by = st.selectbox("Sort by:", sort_options, index=2)
with sort_col2:
    sort_order = st.radio("Order:", ["Desc", "Asc"], horizontal=True)

agg_df_sorted = agg_df.sort_values(sort_by, ascending=(sort_order == "Asc"))

# =============================================================================
# DISPLAY METRICS IN ORGANIZED SECTIONS
# =============================================================================

# Section 1: Overview
st.markdown("#### 📋 Overview")
overview_cols = ['Player', 'Team', 'Role', 'Games', 'Wins', 'Losses', 'Win %', 'K', 'D', 'A', 'KDA', 'Solo Kills', 'Solo Kill %']
overview_cols = [c for c in overview_cols if c in agg_df_sorted.columns]
st.dataframe(
    agg_df_sorted[overview_cols].reset_index(drop=True),
    use_container_width=True,
    height=min(400, 50 + len(agg_df_sorted) * 35)
)

# Section 2: Damage
st.markdown("#### 💥 Damage")
dmg_cols = ['Player', 'Games', 'Total Damage', 'Dmg/Game', 'Damage/Death', 'Damage/Hit', 'Burst Damage', 'Burst Dmg %',
            'Magic Dmg %', 'Physical Dmg %', 'True Dmg %', 'Auto Dmg %']
dmg_cols = [c for c in dmg_cols if c in agg_df_sorted.columns]
st.dataframe(
    agg_df_sorted[dmg_cols].reset_index(drop=True),
    use_container_width=True,
    height=min(400, 50 + len(agg_df_sorted) * 35)
)

# Section 3: Target Selection
st.markdown("#### 🎯 Target Selection")
target_cols = ['Player', 'Games', 'Priority Target %', 'Tank Focus %',
               'Dmg to ADC %', 'Dmg to MID %', 'Dmg to SUP %', 'Dmg to JNG %', 'Dmg to TOP %']
target_cols = [c for c in target_cols if c in agg_df_sorted.columns]
st.dataframe(
    agg_df_sorted[target_cols].reset_index(drop=True),
    use_container_width=True,
    height=min(400, 50 + len(agg_df_sorted) * 35)
)

# Section 4: Abilities
st.markdown("#### 🔮 Abilities")

# Q
st.markdown("**Q Ability**")
q_cols = ['Player', 'Games', 'Q Casts', 'Q Hits', 'Q Hit %', 'Q Damage', 'Q Dmg/Cast', 'Q Dmg/Hit']
q_cols = [c for c in q_cols if c in agg_df_sorted.columns]
st.dataframe(agg_df_sorted[q_cols].reset_index(drop=True), use_container_width=True, height=min(300, 50 + len(agg_df_sorted) * 35))

# W
st.markdown("**W Ability**")
w_cols = ['Player', 'Games', 'W Casts', 'W Hits', 'W Hit %', 'W Damage', 'W Dmg/Cast', 'W Dmg/Hit']
w_cols = [c for c in w_cols if c in agg_df_sorted.columns]
st.dataframe(agg_df_sorted[w_cols].reset_index(drop=True), use_container_width=True, height=min(300, 50 + len(agg_df_sorted) * 35))

# E
st.markdown("**E Ability**")
e_cols = ['Player', 'Games', 'E Casts', 'E Hits', 'E Hit %', 'E Damage', 'E Dmg/Cast', 'E Dmg/Hit']
e_cols = [c for c in e_cols if c in agg_df_sorted.columns]
st.dataframe(agg_df_sorted[e_cols].reset_index(drop=True), use_container_width=True, height=min(300, 50 + len(agg_df_sorted) * 35))

# R
st.markdown("**R Ability (Ultimate)**")
r_cols = ['Player', 'Games', 'R Casts', 'R/Game', 'R Hits', 'R Hit %', 'R Damage', 'R Dmg/Cast', 'R Dmg/Hit']
r_cols = [c for c in r_cols if c in agg_df_sorted.columns]
st.dataframe(agg_df_sorted[r_cols].reset_index(drop=True), use_container_width=True, height=min(300, 50 + len(agg_df_sorted) * 35))

# Section 5: CC & Fights
st.markdown("#### ⚔️ CC & Fights")
fight_cols = ['Player', 'Games', 'CC Hits', 'CC Hits/Game', 'CC Priority %', 'CC->Kill', 'CC->Kill %',
              'Fights', 'Fights Won', 'Fight Win %', 'Avg Fight Duration', 'Avg Attackers', 'Avg Fight Movement']
fight_cols = [c for c in fight_cols if c in agg_df_sorted.columns]
st.dataframe(
    agg_df_sorted[fight_cols].reset_index(drop=True),
    use_container_width=True,
    height=min(400, 50 + len(agg_df_sorted) * 35)
)

# Section 6: Risk & Performance
st.markdown("#### 📈 Risk & Performance")
risk_cols = ['Player', 'Games', 'Kill Contribution %', 'Early Death %', 'Safety-Adj Damage',
             'Aggression Score', 'Risk/Reward']
risk_cols = [c for c in risk_cols if c in agg_df_sorted.columns]
st.dataframe(
    agg_df_sorted[risk_cols].reset_index(drop=True),
    use_container_width=True,
    height=min(400, 50 + len(agg_df_sorted) * 35)
)

# =============================================================================
# KILL CONVERSION (if available in full game data)
# =============================================================================

if time_phase == "Full Game":
    # Check if kill conversion columns exist in original data
    kill_conv_cols = ['Q Kill Conv %', 'W Kill Conv %', 'E Kill Conv %', 'R Kill Conv %']
    available_conv = [c for c in kill_conv_cols if c in df.columns]

    if available_conv:
        st.markdown("#### 🎯 Ability Kill Conversion")
        st.markdown("*% of ability hits that result in a kill within 10 seconds*")

        # Get kill conversion from original filtered data (average across champions)
        conv_df = filtered_df.groupby('Player').agg({
            'Games': 'sum',
            **{c: 'mean' for c in available_conv}
        }).reset_index()

        # Round values
        for c in available_conv:
            conv_df[c] = conv_df[c].round(1)

        # Sort same as main table
        conv_df = conv_df.sort_values('Games', ascending=False)

        display_conv = ['Player', 'Games'] + available_conv
        st.dataframe(conv_df[display_conv].reset_index(drop=True), use_container_width=True, height=min(400, 50 + len(conv_df) * 35))

# =============================================================================
# DOWNLOAD
# =============================================================================

st.markdown("---")

# Download button
csv = agg_df_sorted.to_csv(index=False)
st.download_button(
    "📥 Download Full Data as CSV",
    csv,
    file_name=f"lck_analysis_{'-'.join(selected_champions) if selected_champions else 'all'}.csv",
    mime="text/csv"
)

# Footer
st.markdown("---")
st.caption(f"Data: 205 LCK Games | {len(df)} player-champion records | 76 metrics")
