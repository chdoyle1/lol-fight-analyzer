# LCK Fight & Positioning Analyzer

A comprehensive spatial analytics toolkit for professional League of Legends, analyzing teamfights, Baron contests, player positioning, and champion performance across 278 LCK matches. Produced a white paper demonstrating that **positioning beats gold in contested objective fights**.

![Python](https://img.shields.io/badge/Python-3.8+-blue?logo=python)
![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?logo=streamlit)
![scikit-learn](https://img.shields.io/badge/ML-scikit--learn-F7931E?logo=scikit-learn)

## Headline Finding

**When both teams fight for Baron, gold advantage has zero predictive value. Positioning predicts the outcome with 5.4x odds ratio.**

| Metric | Result |
|--------|--------|
| Gold predicting contested Baron outcomes | **Zero effect** (p > 0.80) |
| Position advantage at T-10s | **5.4x odds ratio** |
| Gold predicting teamfight winners | Worse than coin flip (48.2% AUC) |
| Spatial metrics predicting teamfight winners | **78.9% accuracy** |

## Dataset

- **278 LCK professional games** (2024-2025 season)
- **996 teamfights** detected and labeled
- **8,255 kills** with full damage breakdowns
- **289 Baron events** (28.7% contested)
- **1,247 Dragon events**
- **53 unique players** across 10 teams

## Analysis Modules

### Core Analyses

| Script | What It Does |
|--------|-------------|
| `analysis_fight_dynamics.py` | Teamfight mechanics: first kill advantage, damage patterns |
| `analysis_fight_comprehensive.py` | Full fight analysis with spatial features |
| `analysis_baron_flip_deep.py` | Baron flip mechanics and positioning impact |
| `analysis_setup_advantage.py` | Pre-fight positioning advantages |
| `analysis_setup_deep.py` | Deep dive into setup patterns (45-30-10 rule) |
| `contested_analysis.py` | Contested vs uncontested objective outcomes |
| `analysis_comeback_strategy.py` | How trailing teams engineer comebacks |
| `analysis_gold_swings.py` | Gold lead reversals and volatility |
| `analysis_laning_dynamics.py` | Lane-phase positioning and trading patterns |

### Player & Team Profiling

| Script | What It Does |
|--------|-------------|
| `analysis_player_profiles.py` | Individual player spatial profiles |
| `analysis_player_profiles_v2.py` | Enhanced profiles with ML features |
| `analysis_player_ml_comprehensive.py` | ML-driven player performance models |
| `analysis_role_specific.py` | Role-specific positioning patterns |
| `analysis_teamfight_carry_deep.py` | Carry performance in teamfights |
| `analysis_champion_performance.py` | Champion-specific spatial metrics |
| `analysis_champion_all.py` | Comprehensive champion analysis |
| `analysis_feature_importance_deep.py` | Deep feature importance analysis |

### Visualization

| Script | What It Does |
|--------|-------------|
| `visualize_baron_distributions.py` | Baron approach distance distributions |
| `visualize_baron_map_positions.py` | Baron fight positions on Summoner's Rift |
| `visualize_contested_coefficients.py` | Regression coefficients for contested fights |
| `visualize_preobjective.py` | Pre-objective positioning heatmaps |
| `generate_final_visuals.py` | Publication-quality diagrams |
| `generate_arc_breaking_diagrams.py` | Formation breaking visualizations |

### Fight Detection & Processing (TOOL/)

| Script | What It Does |
|--------|-------------|
| `TOOL/proximity_fight_detector.py` | Detect fights from position proximity |
| `TOOL/build_fight_index.py` | Index all fights across all games |
| `TOOL/extract_fight_windows.py` | Extract 30s windows around each fight |
| `TOOL/compute_fight_labels.py` | Label fight winners from kill data |
| `TOOL/create_fight_team_stats.py` | Aggregate team stats per fight |
| `TOOL/report_main.py` | Streamlit dashboard for fight reports |
| `TOOL/create_voronoi_diagram.py` | Voronoi space control diagrams |
| `TOOL/create_hull_diagrams.py` | Convex hull formation diagrams |

### Dashboards

| Script | What It Does |
|--------|-------------|
| `dashboard.py` | LCK Player Champion Analysis (Streamlit) |
| `TOOL/report_main.py` | Fight Analysis Dashboard with 4 sub-reports |

## Key Research Findings

### The 45-30-10 Rule (Baron Setup)

Position advantage compounds approaching Baron:

| Time Before Baron | Odds Advantage |
|-------------------|----------------|
| 45 seconds | 2.3x |
| 30 seconds | 2.3x |
| **10 seconds** | **5.4x** |

### The Perfect Setup Pattern

Five distinct approach patterns emerged. The "Perfect Setup" achieves 81.2% success:
- Moderate distance at 60s, fully committed by 20s, defender still far away

### First Kill Cascade

Team getting first kill in a fight wins **82-86%** of the time. Support/ADC kills are the most valuable (80% fight win rate from first pick).

## Setup

```bash
pip install pandas numpy scikit-learn statsmodels matplotlib seaborn plotly streamlit scipy openpyxl

# Run the player/champion dashboard
streamlit run dashboard.py

# Run the fight analysis dashboard
streamlit run TOOL/report_main.py
```

## Research Documents

| Document | Description |
|----------|-------------|
| `LCK_FIGHT_ANALYSIS_COMPLETE.md` | Complete findings across all analyses |
| `EXECUTIVE_SUMMARY_SPATIAL_CONTROL.md` | Executive summary: Position Beats Gold |
| `WHITE_PAPER_SPATIAL_CONTROL.md` | Full white paper on spatial control theory |
| `BARON_FLIP_FINDINGS.md` | Baron flip mechanics deep dive |
| `CONTESTED_FINDINGS.md` | Contested objective analysis |
| `FIGHT_DYNAMICS_FINDINGS.md` | Teamfight dynamics results |
| `PLAYER_PROFILES_ANALYSIS.md` | Player profiling findings |

## License

MIT
