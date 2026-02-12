# Position Beats Gold: What Actually Wins Baron Fights

## Executive Summary for Esports Teams and Stakeholders

---

# The Big Finding

**When both teams fight for Baron, gold advantage doesn't predict the outcome. Position does.**

We analyzed 278 LCK games from 2025 Spring Split—86 contested Baron fights, 996 teamfights, over 8,000 kills. The data:

| What We Measured | Result |
|------------------|--------|
| Gold advantage predicting contested Baron outcomes | **Zero effect** (p > 0.80) |
| Position advantage predicting contested Baron outcomes | **5.4x better odds** per standard deviation |
| Gold predicting teamfight winners | **Worse than a coin flip** (48.2% AUC) |
| Spatial metrics predicting teamfight winners | **78.9% accuracy** |

---

# The 45-30-10 Rule

Position advantage compounds over time:

| Time Before Baron | Odds Advantage |
|-------------------|----------------|
| **45 seconds** | 2.3x |
| **30 seconds** | 2.3x |
| **10 seconds** | **5.4x** |

<img src="outputs/diagrams/concept/baron_approach_directions.png" alt="Baron Approach Directions" width="480">

At 10 seconds out, position advantage is worth 5.4x in odds.

---

# The Perfect Setup Pattern

Five distinct approach patterns emerged from the data. One outperforms the others:

| Pattern | Success Rate | Key Characteristic |
|---------|--------------|-------------------|
| **Perfect Setup** | **81.2%** | Moderate at 60s, committed by 20s, defender far |
| Defensive Setup | 77.3% | Defender caught out of position |
| Late Commitment | 50.5% | Rushed approach |
| Even Contest | 42.2% | Both teams close |
| Failed Approach | 19.5% | Arrived too late |

**The Perfect Setup numbers**:
- Taker @ 60s: 3,479 units (moderate distance)
- Taker @ 20s: 1,966 units (committed)
- Defender @ 20s: 3,706 units (far)
- Success rate: 81.2%

---

# Teamfight Findings

## First Kill Effect

| Scenario | Fight Win Rate |
|----------|----------------|
| Your team gets first kill | **82-86%** |
| Enemy gets first kill | 14-18% |

The largest single effect in the data: 64-72 percentage point swing.

## Optimal Formation Spacing

| Spread | Win Rate |
|--------|----------|
| <500 units | ~40% |
| **600-900 units** | **~51%** |
| >1200 units | ~29% |

<img src="outputs/diagrams/probability_curves/p_win_vs_max_spread.png" alt="Win Probability vs Spread" width="600">

## What Correlates with Winning

| Metric | Win Rate Impact |
|--------|-----------------|
| Forward Pressure (advancing) | +16.1% |
| Backline Breach | +15.0% |
| Carry Surrounded | -10.4% |

<img src="outputs/diagrams/concept/02_angle_exposure_formations.png" alt="Angle Exposure" width="720">

---

# Arc Defense and Breaking It

Successful defenses use an arc formation around the objective:

<img src="outputs/diagrams/concept/01_arc_defense_formation.png" alt="Arc Defense Formation" width="720">

Two attack patterns that break the arc:

**Fixing Demonstration** - One player engages to hold, main force attacks opposite side:

<img src="outputs/diagrams/concept/09_fixing_demonstration.png" alt="Fixing Demonstration" width="840">

**Split Pressure** - 2-1-2 formation forces the arc to choose which side to reinforce:

<img src="outputs/diagrams/concept/10_split_arc_attack.png" alt="Split Arc Attack" width="840">

**Oblique Order** - Concentrated attack on one tip:

<img src="outputs/diagrams/concept/11_oblique_order_formation.png" alt="Oblique Order" width="840">

---

# Approach Direction

| Direction | Approacher Success Rate |
|-----------|------------------------|
| **North** | **60.6%** |
| East | 46.2% |
| South | 40.4% |
| West | 38.1% |

North approach (toward blue base, away from red) has highest success rate.

---

# Team Data

## Baron Good Outcome Rate

| Rank | Team | Good Outcome % | n |
|------|------|----------------|---|
| 1 | **DRX** | **81.2%** | 16 |
| 2 | **HLE** | **73.9%** | 23 |
| 3 | KT | 62.5% | 16 |
| 4 | GEN | 52.4% | 21 |
| 5 | DNF | 46.7% | 15 |
| 6 | DK | 38.9% | 18 |
| 7 | T1 | 35.7% | 14 |
| 8 | BFX | 33.3% | 18 |
| 9 | NS | 28.6% | 14 |

## Holder vs Approacher

| Team | Holder Win % | Approacher Win % |
|------|--------------|------------------|
| **HLE** | **76.2%** | 54.5% |
| KT | 72.4% | 45.0% |
| **DRX** | **68.8%** | **62.5%** |
| GEN | 61.5% | 50.0% |
| BFX | 52.4% | 38.5% |
| DK | 47.1% | 46.2% |
| DNF | 45.5% | 44.4% |
| T1 | 42.9% | 33.3% |
| NS | 35.7% | 35.7% |

DRX is the only team with >60% in both holder and approacher roles.

## Teamfight Win Rate

| Team | Fight Win % | Fights |
|------|-------------|--------|
| **GEN** | **59.2%** | 213 |
| HLE | 51.1% | 186 |
| BFX | 48.3% | 230 |
| DRX | 47.5% | 189 |
| T1 | 46.8% | 201 |
| DK | 44.7% | 275 |
| KT | 43.2% | 168 |
| DNF | 41.5% | 172 |
| **NS** | **20.8%** | 178 |

---

# Voronoi Space Control

During teamfights, we measure which team controls more of the fight area:

| Team | Mean Space Control |
|------|-------------------|
| Winners | **56.8%** |
| Losers | 43.2% |

<img src="outputs/diagrams/concept/04_space_control_voronoi.png" alt="Voronoi Space Control" width="600">

---

# The Bottom Line

When Baron is actually contested:
- Gold coefficient = ~0 (p > 0.80)
- Position coefficient = 1.34-1.72 (p < 0.001)

Position can be measured. Position differs between winning and losing teams. These are the numbers.

---

*Based on 278 LCK games, 996 teamfights, 8,255 kills, 42 million position records from 2025 Spring Split.*

*For full statistical methodology, see the technical white paper.*
