# Space Control in Professional League of Legends

**LCK 2025 | 278 Games | 996 Fights | 8,255 Kills | 10 Teams | 53 Players**

---

# Part 1: Contested Objectives

## Gold Does Not Predict Contested Baron Outcomes

**Logistic Regression Coefficients for Contested Baron (n=86)**

| Seconds Before Baron | Position Coefficient | Gold Coefficient |
|---------------------|---------------------|------------------|
| 120s | +0.196 | +0.353 |
| 90s | +0.095 | +0.368 |
| 60s | +0.165 | +0.311 |
| **45s** | **+1.022** | **-0.038** |
| **30s** | **+1.047** | **+0.001** |
| 25s | +1.166 | -0.024 |
| **20s** | **+1.339** | **+0.007** |
| **15s** | **+1.576** | **-0.021** |
| 10s | +1.631 | +0.057 |
| 5s | +1.717 | +0.212 |

**Source**: `contested_coefficients_baron.csv`

**Methodology**: Logistic regression predicting which team secures Baron. Position = average team distance to Baron pit (standardized). Gold = team gold differential (standardized). Model fit on 86 contested Baron events where at least one kill occurred within 3,000 units of pit and within 20 seconds of Baron death.

---

## The 45-30-10 Rule

**Odds Ratios by Time Before Baron (n=83)**

| Seconds Before | Standardized Coefficient | Odds Ratio | Calculation |
|----------------|-------------------------|------------|-------------|
| 120s | -0.006 | 0.99x | exp(-0.006) = 0.994 |
| 90s | -0.094 | 0.91x | exp(-0.094) = 0.910 |
| 60s | +0.071 | 1.07x | exp(0.071) = 1.074 |
| **45s** | **+0.815** | **2.26x** | exp(0.815) = 2.259 |
| **30s** | **+0.821** | **2.27x** | exp(0.821) = 2.273 |
| 20s | +1.121 | 3.07x | exp(1.121) = 3.068 |
| **10s** | **+1.684** | **5.39x** | exp(1.684) = 5.387 |
| 5s | +1.492 | 4.44x | exp(1.492) = 4.446 |

**Source**: `BARON_FLIP_FINDINGS.md`, `analysis_baron_flip_deep.py`

**Methodology**: Standardized logistic regression coefficient represents log-odds change per 1 standard deviation improvement in position. Odds ratio = exp(coefficient). At 10 seconds before Baron, each 1 SD closer to pit multiplies win odds by 5.39.

---

## Approach Trajectory Patterns

**K-Means Clustering Results (n=209 contested high-stakes objectives)**

| Cluster | n | % | Your Distance @ 60s | Your Distance @ 20s | Enemy Distance @ 20s | Win Rate |
|---------|---|---|---------------------|---------------------|---------------------|----------|
| 0 | 24 | 11.5% | 6,501 | 4,424 | 3,972 | 58.3% |
| 1 | 56 | 26.8% | 5,007 | 1,854 | 1,881 | 64.3% |
| 2 | 45 | 21.5% | 4,346 | 2,620 | 4,600 | 57.8% |
| **3** | **30** | **14.4%** | **4,899** | **2,105** | **4,042** | **96.7%** |
| 4 | 54 | 25.8% | 3,007 | 1,572 | 1,985 | 61.1% |

**Source**: `TRAJECTORY_FINDINGS.md`, `deep_trajectory_analysis.py`

**Methodology**: K-means (k=5) on features: team distance to objective at t=-60s, t=-30s, t=-20s, t=-5s; approach rate; late commitment. Distance measured in game units from team centroid to objective pit center. Win rate = objectives secured / total in cluster.

---

## Setup Advantage by Gold State

**(n=213 contested objectives: 99 Baron + 114 Dragon soul point)**

| Gold State | n | Holder Win% | Approacher Win% |
|------------|---|-------------|-----------------|
| Behind (>1k deficit) | 71 | 43.7% | 56.3% |
| **Even (±1k)** | **62** | **61.3%** | **38.7%** |
| Ahead (>1k lead) | 80 | 60.0% | 40.0% |

**Source**: `SETUP_ADVANTAGE_DEEP_FINDINGS.md`, `analysis_setup_deep.py`

**Methodology**: "Holder" = team with more players within 2,000 units of pit at t=-30s. "Approacher" = other team. Gold state determined at objective spawn time.

---

## Approach Direction

**(n=213 contested objectives)**

| Approach Direction | n | Holder Win% | Approacher Win% |
|--------------------|---|-------------|-----------------|
| **North** | 33 | 39.4% | **60.6%** |
| East | 65 | 53.8% | 46.2% |
| South | 52 | 59.6% | 40.4% |
| West | 63 | 61.9% | 38.1% |

**Source**: `SETUP_ADVANTAGE_DEEP_FINDINGS.md`

**Methodology**: Direction determined by angle from pit center to approaching team's centroid at t=-30s. North = 315°-45°, East = 45°-135°, South = 135°-225°, West = 225°-315°.

---

## Role Importance at Objectives

**Logistic Regression Coefficients (n=213)**

| Role Near Pit | Coefficient | Odds Ratio |
|---------------|-------------|------------|
| **Support** | **+0.585** | 1.79x |
| Jungler | +0.250 | 1.28x |
| ADC | +0.138 | 1.15x |
| Mid | +0.092 | 1.10x |
| Top | -0.065 | 0.94x |

**Source**: `SETUP_ADVANTAGE_DEEP_FINDINGS.md`

**Methodology**: Logistic regression with binary indicator for each role being within 2,000 units of pit at t=-20s. Coefficients are standardized. Outcome = team secures objective.

---

## Formation at Objective

**(n=213 contested objectives)**

| Holder Formation | Approacher Formation | n | Holder Win% |
|------------------|---------------------|---|-------------|
| **Clustered** | **Spread** | 34 | **70.6%** |
| Clustered | Clustered | 53 | 56.6% |
| Spread | Spread | 67 | 53.7% |
| Spread | Clustered | 59 | 47.5% |

**Source**: `SETUP_ADVANTAGE_DEEP_FINDINGS.md`

**Methodology**: "Clustered" = team spread (std dev of distances from centroid) below median. "Spread" = above median. Measured at t=-30s.

---

## Game Time Effect

**(n=213 contested objectives)**

| Game Time | n | Holder Win% | Setup Advantage |
|-----------|---|-------------|-----------------|
| 20-25 min | 45 | 53.3% | +6.6% |
| **25-30 min** | **87** | **62.1%** | **+24.2%** |
| 30-35 min | 58 | 51.7% | +3.4% |
| 35+ min | 23 | 47.8% | -4.4% |

**Source**: `SETUP_ADVANTAGE_DEEP_FINDINGS.md`

**Methodology**: Setup advantage = (holder win% - 50%). Holder defined as team with more players within 2,000 units at t=-30s.

---

# Part 2: Baron and Comebacks

## Win Rate When Behind

**(Teams 2k+ gold behind)**

| Situation | Win Rate |
|-----------|----------|
| Took Baron while behind | **70.1%** |
| Aggressive without Baron | 33.9% |
| Defensive play | 10.0% |
| Didn't take Baron | 4.0% |

**Source**: `BARON_FLIP_FINDINGS.md`, `analysis_comeback_strategy.py`

**Methodology**: "Behind" = 2k+ gold deficit at Baron spawn. "Aggressive" = team aggression score above median. "Took Baron" = secured the objective. Win rate = games won / games in category.

---

## Baron Flip Rate by Gold Deficit

**(n=83 contested Barons with deficit)**

| Gold Deficit | Flip Rate | n |
|--------------|-----------|---|
| Even (±2k) | 52.2% | 23 |
| 2-4k behind | 30.0% | 10 |
| 4-6k behind | 37.5% | 8 |
| 6-8k behind | 75.0% | 4 |
| 8k+ behind | 40.0% | 10 |

**Source**: `BARON_FLIP_FINDINGS.md`

**Methodology**: Flip = behind team secures Baron. Gold deficit measured at Baron spawn time.

---

## What Predicts Baron Flips

**Logistic Regression (n=60 contested Barons with 2k+ deficit)**

| Factor | Standardized Coefficient | Odds Ratio | Calculation |
|--------|-------------------------|------------|-------------|
| **Ahead team committed** | **-0.688** | **0.50x** | exp(-0.688) = 0.502 |
| Position advantage | +0.456 | 1.58x | exp(0.456) = 1.578 |
| Game time | +0.331 | 1.39x | exp(0.331) = 1.392 |
| Behind team committed | -0.137 | 0.87x | exp(-0.137) = 0.872 |
| Gold deficit | -0.026 | 0.97x | exp(-0.026) = 0.974 |

**Model accuracy**: 73.3% (baseline: 63.3%)

**Source**: `BARON_FLIP_FINDINGS.md`

**Methodology**: "Committed" = players within 3,000 units of pit at t=-30s. Position advantage = (behind team players near) - (ahead team players near). All predictors standardized.

---

## Ahead Team Positioning: Flip vs No Flip

**Mean Values at t=-30s (p < 0.01)**

| Metric | Successful Flip | Failed Flip | Difference |
|--------|-----------------|-------------|------------|
| Ahead team players near pit | 1.73 | 3.50 | -1.77 |
| Ahead team closest distance | 2,138 | 1,383 | +755 |
| Ahead team committed | 2.86 | 4.24 | -1.38 |

**Source**: `BARON_FLIP_FINDINGS.md`

**Methodology**: Two-sample t-test comparing successful flips (n=23) vs failed flips (n=37). "Near pit" = within 3,000 units.

---

## Team Good Outcome Rates at Contested Baron

**Good Outcome = Baron secured AND survived (kill diff > -3) OR won fight (kill diff >= +3)**

| Rank | Team | Good Rate | n | 95% Wilson CI |
|------|------|-----------|---|---------------|
| 1 | DRX | 81.2% | 16 | [57.0%, 93.4%] |
| 2 | HLE | 73.9% | 23 | [53.5%, 87.5%] |
| 3 | KT | 62.5% | 16 | [38.6%, 81.5%] |
| 4 | GEN | 52.4% | 21 | [32.4%, 71.7%] |
| 5 | BRO | 50.0% | 16 | [28.0%, 72.0%] |
| 6 | DNF | 46.7% | 15 | [24.8%, 69.9%] |
| 7 | DK | 38.9% | 18 | [20.3%, 61.4%] |
| 8 | T1 | 38.5% | 26 | [22.4%, 57.5%] |
| 9 | BFX | 36.4% | 11 | [15.2%, 64.6%] |
| 10 | NS | 28.6% | 14 | [11.7%, 54.6%] |

**Source**: `GOOD_OUTCOME_ALL_FINDINGS.md`

**Methodology**: Wilson score interval with z=1.96 for 95% confidence.

---

## Team Holder vs Approacher Performance

| Team | Holder Win% | n | Approacher Win% | n |
|------|-------------|---|-----------------|---|
| BRO | 80.0% | 15 | 33.3% | 15 |
| HLE | 76.2% | 21 | 54.5% | 22 |
| KT | 72.4% | 29 | 45.0% | 20 |
| DRX | 68.8% | 16 | 62.5% | 16 |
| GEN | 61.5% | 26 | 50.0% | 24 |
| DK | 52.0% | 25 | 48.0% | 25 |
| DNF | 50.0% | 18 | 50.0% | 16 |
| BFX | 55.0% | 20 | 45.0% | 20 |
| T1 | 42.3% | 26 | 57.7% | 26 |
| NS | 35.7% | 14 | 35.7% | 14 |

**Source**: `SETUP_ADVANTAGE_DEEP_FINDINGS.md`

**Methodology**: Holder = team with more players within 2,000 units at t=-30s.

---

# Part 3: Teamfight Dynamics

## Setup vs Execution Model Comparison

**5-Fold Cross-Validated AUC**

| Model | AUC | Features |
|-------|-----|----------|
| Gold alone | 0.482 | Gold differential only |
| Setup metrics | 0.644 | Positions at t=-30s, t=-20s, t=-10s |
| **Execution metrics** | **0.789** | Space control, spread, forward pressure during fight |
| Combined | 0.786 | All features |

**Source**: `LCK_FIGHT_ANALYSIS_COMPLETE.md`, `TOOL/analysis_regression.py`

**Methodology**: Logistic regression with 5-fold stratified CV. AUC = area under ROC curve. Random = 0.5, perfect = 1.0.

---

## Spatial Metrics: Effect on Win Probability

**Logistic GAM (n=523 fights, AUC=0.973)**

| Metric | ΔP(win) median → 90th | Direction |
|--------|----------------------|-----------|
| Mean Space Control | +54.5% | Higher = better |
| **Max Spread** | **+25.2%** | **Higher = better** |
| Forward Pressure | +16.1% | Higher = better |
| Backline Breaches | +15.0% | Higher = better |
| Mean Cohesion | +7.5% | Higher = better |
| ADC Enemy Angle Span | -10.4% | Higher = worse |
| Mid Enemy Angle Span | -9.0% | Higher = worse |
| Max Fragmentation | -5.2% | Higher = worse |

**Source**: `outputs/diagrams/model_card_probability_response.md`

**Methodology**: Generalized Additive Model with spline smoothers (n_splines=10, λ=0.6). ΔP(win) = P(win | metric at 90th percentile) - P(win | metric at median), holding other features at median.

---

## Space Control

**Voronoi Tessellation (n=996 fights)**

| Team | Mean Space Control |
|------|-------------------|
| Fight Winners | 56.8% |
| Fight Losers | 43.2% |

**Source**: `LCK_FIGHT_ANALYSIS_COMPLETE.md`

**Methodology**: Voronoi diagram computed at first kill timestamp. Space control = fraction of fight bounding box where team's player is closest point. Fight bounding box = rectangle containing all players + 500 unit buffer.

---

## Forward Pressure × Cohesion Interaction

| Cohesion Level | Forward Pressure Effect on Win Rate |
|----------------|-------------------------------------|
| High (top 25%) | +15% to +20% |
| Medium (middle 50%) | +3% to +8% |
| Low (bottom 25%) | -2% to -6% |

**Source**: `outputs/diagrams/ANALYSIS_probability_response_findings.md`

**Methodology**: Interaction term in logistic GAM. Forward pressure = change in team centroid toward enemy during fight. Cohesion = 1 / team spread.

---

## First Kill Advantage

**(n=996 fights)**

| Scenario | Fight Win Rate |
|----------|----------------|
| Your team gets first kill | 82-86% |
| Enemy gets first kill | 14-18% |

**Source**: `LCK_FIGHT_ANALYSIS_COMPLETE.md`

**Methodology**: Fight winner = team with more kills. First kill = earliest champion_kill event in fight window.

---

## Fight Duration Distribution

**(n=8,255 kills)**

| Duration | Count | % |
|----------|-------|---|
| Quick (<3s) | 229 | 2.8% |
| Short (3-6s) | 865 | 10.5% |
| Medium (6-10s) | 1,238 | 15.0% |
| Long (10-20s) | 2,601 | 31.5% |
| Extended (20s+) | 3,319 | 40.2% |

**Mean**: 18.62s | **Median**: 16.52s | **Min**: 0.10s | **Max**: 45.00s

**Source**: `FIGHT_ANALYSIS_COMPREHENSIVE.md`

**Methodology**: Duration = fightDuration field from deathRecap data in champion_kill events.

---

## Attackers per Kill

**(n=8,255 kills)**

| Attackers | Count | % |
|-----------|-------|---|
| 1 (Solo kill) | 193 | 2.3% |
| 2 | 1,079 | 13.1% |
| 3 | 2,145 | 26.0% |
| 4 | 2,690 | 32.6% |
| 5 (Full team) | 1,728 | 20.9% |

**Mean**: 3.7 attackers per kill

**Source**: `FIGHT_ANALYSIS_COMPREHENSIVE.md`

**Methodology**: Attackers = unique participant IDs in deathRecap damage breakdown.

---

## Damage Distribution

**(n=8,255 kills, 20,664,614 total damage)**

| Damage Type | Amount | % |
|-------------|--------|---|
| Physical | 11,179,671 | 54.1% |
| Magic | 8,495,206 | 41.1% |
| True | 989,737 | 4.8% |

| Source Type | Amount | % |
|-------------|--------|---|
| Abilities | 18,243,833 | 88.3% |
| Auto Attacks | 2,420,781 | 11.7% |

**Source**: `FIGHT_ANALYSIS_COMPREHENSIVE.md`

**Methodology**: Summed from deathRecap breakdowns. physicalDmg, magicDmg, trueDmg fields. isAutoAttack boolean for source classification.

---

## Role Combat Statistics

**(n=8,255 kills)**

| Role | Kills | Deaths | K/D | Kill Share |
|------|-------|--------|-----|------------|
| ADC | 2,679 | 1,378 | 1.94 | 32.5% |
| Mid | 1,878 | 1,448 | 1.30 | 22.7% |
| Jungle | 1,785 | 1,713 | 1.04 | 21.6% |
| Top | 1,498 | 1,702 | 0.88 | 18.1% |
| Support | 404 | 2,014 | 0.20 | 4.9% |

**Source**: `FIGHT_ANALYSIS_COMPREHENSIVE.md`

**Methodology**: Role assignment by participant ID (1/6=Top, 2/7=Jungle, 3/8=Mid, 4/9=ADC, 5/10=Support).

---

## Team Fight Win Rates

**(n=2,022 team-fight observations)**

| Rank | Team | Win Rate | Fights |
|------|------|----------|--------|
| 1 | GEN | 59.2% | 213 |
| 2 | HLE | 51.1% | 186 |
| 3 | BFX | 48.3% | 230 |
| 4 | BRO | 48.0% | 175 |
| 5 | DK | 44.7% | 275 |
| 6 | DRX | 41.1% | 185 |
| 7 | T1 | 40.3% | 211 |
| 8 | KT | 40.1% | 202 |
| 9 | DNF | 38.2% | 157 |
| 10 | NS | 20.8% | 178 |

**Source**: `LCK_FIGHT_ANALYSIS_COMPLETE.md`

**Methodology**: Fight win = team with higher kill count in fight. Ties excluded.

---

# Part 4: Macro Analysis

## Granger Causality

**(n=37 games with sufficient time series data)**

| Direction | Games Significant (p<0.05) | % |
|-----------|---------------------------|---|
| Gold → Aggression | 28/37 | 75.7% |
| Aggression → Gold | 22/37 | 59.5% |

**Source**: `GRANGER_FINDINGS.md`, `granger_analysis.py`

**Methodology**: Granger causality test with 3-lag VAR model on 30-second aggregated time series. Aggression = team centroid depth into enemy territory. Significant = F-test p < 0.05.

---

## Position Effect by Game Phase

**Logistic Regression Coefficients**

| Phase | Position Coefficient | Gold Coefficient | Model Accuracy |
|-------|---------------------|------------------|----------------|
| Early (0-10 min) | +0.37 | +0.21 | 52.5% |
| Mid (10-20 min) | +0.47 | +0.14 | 59.1% |
| Late (20-30 min) | +0.57 | +0.55 | 67.1% |
| Very Late (30+) | +1.90 | +0.31 | 80.2% |

**Source**: `ALL_FINDINGS.md`

**Methodology**: Separate logistic regressions per phase predicting fight outcomes. Coefficients standardized.

---

## Objective Contest Rates

**(278 games)**

| Objective | Contested | Total | Contest Rate |
|-----------|-----------|-------|--------------|
| Baron | 86 | 301 | 28.6% |
| Dragon (Early <20m) | 87 | 717 | 12.1% |
| Dragon (Late >=20m) | 123 | 530 | 23.2% |
| Herald | 64 | 277 | 23.1% |
| Atakhan | 23 | 276 | 8.3% |

**Source**: `CONTESTED_FINDINGS.md`

**Methodology**: Contested = at least one kill within 3,000 units of pit AND within 20 seconds of objective death.

---

# Methodology Summary

## Data Source
- 278 LCK 2025 games via Riot Live Stats API
- JSONL format, ~1 second temporal resolution
- 269 valid games after quality filtering

## Fight Detection
```
KILL_CLUSTER_RADIUS = 3,000 units
KILL_CLUSTER_TIME = 15,000 ms
```
Kills within both thresholds grouped into same fight. 996 fights detected. 96% validation accuracy on manual review of 50 random fights.

## Contested Objective Definition
```
CONTEST_RADIUS = 3,000 units
CONTEST_TIME = 20,000 ms
```
Objective contested if ≥1 kill within radius AND time window before objective death.

## Key Coordinates
```
Baron pit: (5007, 10471)
Dragon pit: (9866, 4414)
Map dimensions: ~15,000 × 15,000 units
```

## Statistical Methods
- Logistic regression: `sklearn.linear_model.LogisticRegression`
- Cross-validation: 5-fold stratified
- Confidence intervals: Wilson score method
- Clustering: K-means with k selected by interpretability
- GAM: `pygam.LogisticGAM` with spline smoothers

---

# Summary of Key Numbers

| Finding | Value | Source |
|---------|-------|--------|
| Gold coefficient at contested Baron (45s-15s) | -0.038 to +0.007 | contested_coefficients_baron.csv |
| Position coefficient at contested Baron (45s-15s) | +1.022 to +1.576 | contested_coefficients_baron.csv |
| Position odds ratio at 10s before Baron | 5.39x per SD | exp(1.684) |
| Best trajectory pattern win rate | 96.7% (Cluster 3, n=30) | deep_trajectory_analysis.py |
| Setup holder win rate at even gold | 61.3% (n=62) | analysis_setup_deep.py |
| Win rate when behind with Baron | 70.1% | analysis_comeback_strategy.py |
| Win rate when behind without Baron | 4.0% | analysis_comeback_strategy.py |
| Flip rate at 8k+ deficit | 40.0% (n=10) | analysis_baron_flip_deep.py |
| Ahead team commitment coefficient for flips | -0.688 (OR=0.50x) | analysis_baron_flip_deep.py |
| Execution model AUC | 0.789 | TOOL/analysis_regression.py |
| Gold-only model AUC | 0.482 | TOOL/analysis_regression.py |
| First kill fight win rate | 82-86% | compute_fight_labels.py |
| Max spread ΔP(win) median→90th | +25.2% | probability_response_analysis.py |
| Winners mean space control | 56.8% | TOOL/analysis_for_report.py |
| Losers mean space control | 43.2% | TOOL/analysis_for_report.py |

---

*All data from 278 LCK 2025 Spring Split games*
*Code repository: C:\Users\conno\Downloads\grid\ml-win-predictor*
