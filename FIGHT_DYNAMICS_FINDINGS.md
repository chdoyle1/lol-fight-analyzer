# Fight Dynamics Analysis

## Overview

Analysis of 1,775 multi-kill fights across 278 LCK games.

**Note**: Some data fields (killer/victim IDs) appear to use different field names in this dataset. The analysis successfully extracted fight locations, timing, and team spread metrics.

---

## Key Findings

### 1. Fight Distribution by Location

| Zone | Fights | % of Total | Avg Kills |
|------|--------|------------|-----------|
| Top Lane | 433 | 24.4% | 3.4 |
| Bot Lane | 419 | 23.6% | 3.4 |
| Mid Lane | 297 | 16.7% | 3.3 |
| River | 132 | 7.4% | 3.4 |
| Blue Top Jungle | 126 | 7.1% | 3.6 |
| Dragon | 125 | 7.0% | 4.1 |
| Red Bot Jungle | 100 | 5.6% | 3.8 |
| Baron | 74 | 4.2% | 3.4 |
| Red Top Jungle | 47 | 2.6% | 3.7 |
| Blue Bot Jungle | 22 | 1.2% | 3.5 |

**Key Insight**: Fights are most common in side lanes (48% combined), with objective zones (Baron + Dragon) accounting for 11.2% of all fights.

### 2. Fight Characteristics by Game Time

| Phase | Fights | Avg Kills | Avg Duration |
|-------|--------|-----------|--------------|
| Early (0-15m) | 334 | 2.8 | 7.9s |
| Mid (15-25m) | 680 | 3.6 | 9.6s |
| Late (25-35m) | 639 | 3.8 | 9.7s |
| Very Late (35+m) | 122 | 3.7 | 9.8s |

**Key Insight**: Fights get bloodier as the game progresses (2.8 → 3.8 avg kills), and fight duration increases from early to mid-game.

### 3. Team Spread Clustering

Four distinct fight patterns based on team positioning:

| Cluster | Count | Avg Spread | Avg Distance | Avg Duration | Pattern |
|---------|-------|------------|--------------|--------------|---------|
| 0 | 709 | 821 | 805 | 10.4s | Tight Engage |
| 1 | 315 | 2377 | 1408 | 8.0s | Wide Skirmish |
| 2 | 485 | 2035 | 821 | 10.3s | Spread + Close |
| 3 | 266 | 1473 | 3202 | 6.2s | Long Range Poke |

**Pattern Insights**:
- **Tight Engage (Cluster 0)**: Teams grouped up, close distance - coordinated dive/engage fights
- **Wide Skirmish (Cluster 1)**: Spread teams, moderate distance - chaotic scattered fights
- **Spread + Close (Cluster 2)**: Spread formation but close to enemy - likely flanking attempts
- **Long Range Poke (Cluster 3)**: Furthest distance, shortest duration - poke/siege that turns into quick exchanges

---

## Methodology

### Fight Detection
- **Definition**: 2+ kills within 15 seconds AND 3000 units of each other
- **Clustering**: Kills are grouped iteratively based on time/space proximity

### Positioning Metrics
- **Team Spread**: Standard deviation of distances from team centroid
- **Centroid Distance**: Distance between blue and red team centers

### Map Zones
Fights classified by location:
- Lanes (top, mid, bot)
- Jungle quadrants (blue/red, top/bot)
- Objectives (Baron, Dragon pits)
- River

---

## Limitations

The current data parsing encountered issues with:
- Killer/victim identification (field names may differ)
- Team name extraction from champ_select
- Kill attribution (blue vs red team)

These can be addressed by examining the raw data schema more closely.

---

## Future Analysis

With correct killer/victim data, additional analyses possible:
1. First kill advantage quantification
2. Role-specific first victim patterns (who gets caught)
3. Gold state impact on fight outcomes
4. Team-specific fight patterns
5. Predictive model for fight winners
