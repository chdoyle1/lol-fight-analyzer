# Comprehensive Fight Analysis

## Overview

Detailed analysis of **8,255 kills** across **278 LCK games**, tracking **612 unique abilities**.

This analysis uses the full `deathRecap` data from Riot's live stats to break down every source of damage in every kill.

---

## Key Findings

### 1. Damage Type Distribution

| Damage Type | Amount | Percentage |
|-------------|--------|------------|
| **Physical** | 11,179,671 | **54.1%** |
| **Magic** | 8,495,206 | 41.1% |
| **True** | 989,737 | 4.8% |

| Source Type | Amount | Percentage |
|-------------|--------|------------|
| **Abilities** | 18,243,833 | **88.3%** |
| **Auto Attacks** | 2,420,781 | 11.7% |

**Key Insight**: LCK pro play is heavily ability-focused with only 11.7% of kill damage coming from auto attacks. Physical damage slightly edges out magic damage overall.

---

### 2. Most Lethal Abilities

#### Top 20 Abilities by Total Damage

| Rank | Ability | Total Damage | Uses | Avg/Use | Final Blows |
|------|---------|-------------|------|---------|-------------|
| 1 | **TaliyahQ** | 394,018 | 765 | 515.1 | 232 |
| 2 | MonkeyKingDoubleAttack | 383,760 | 936 | 410.0 | 310 |
| 3 | SivirW | 356,538 | 647 | 551.1 | 271 |
| 4 | RumbleFlameThrower | 324,378 | 850 | 381.6 | 257 |
| 5 | XinZhaoQ | 312,699 | 932 | 335.5 | 260 |
| 6 | RyzeQWrapper | 309,107 | 585 | 528.4 | 216 |
| 7 | AmbessaQ | 256,796 | 567 | 452.9 | 211 |
| 8 | **JhinPassive** | 248,112 | 366 | **677.9** | 164 |
| 9 | PhosphorusBomb (Corki Q) | 245,636 | 820 | 299.6 | 419 |
| 10 | AzirW | 219,647 | 356 | 617.0 | 146 |

**Notable Insights**:
- **TaliyahQ** is the #1 damage ability in pro play
- **JhinPassive** has the highest damage per use (677.9) - extremely efficient
- **PhosphorusBomb** (Corki Q) has the most kill-securing potential

#### Top 10 Kill-Securing Abilities (Final Blows)

| Ability | Final Blows |
|---------|-------------|
| BaseSpell (Base auto/ability) | 907 |
| **PhosphorusBomb** (Corki Q) | **419** |
| rapidreload (Graves passive) | 380 |
| GGun (Corki auto) | 370 |
| KaisaPassive | 339 |
| MissileBarrage (Corki R) | 320 |
| KaisaQ | 319 |
| MonkeyKingDoubleAttack | 310 |
| SivirW | 271 |
| SummonerSmiteAvatarUtility | 261 |

**Key Insight**: **Corki dominates kill-securing** with 3 abilities in the top 10 (PhosphorusBomb, GGun, MissileBarrage). Kai'Sa is extremely effective at finishing kills with her passive and Q.

---

### 3. Fight Duration Analysis

| Duration | Count | Percentage |
|----------|-------|------------|
| Quick (<3s) | 229 | 2.8% |
| Short (3-6s) | 865 | 10.5% |
| Medium (6-10s) | 1,238 | 15.0% |
| Long (10-20s) | 2,601 | 31.5% |
| **Extended (20s+)** | **3,319** | **40.2%** |

| Statistic | Value |
|-----------|-------|
| Mean | 18.62s |
| Median | 16.52s |
| Min | 0.10s |
| Max | 45.00s |

**Key Insight**: Most kills in LCK take a long time - **40.2% of fights are 20+ seconds**. Quick bursts (<3s) are rare (2.8%). Pro players are extremely good at surviving initial burst.

---

### 4. Role Combat Effectiveness

| Role | Kills | Deaths | Assists | K/D | KDA |
|------|-------|--------|---------|-----|-----|
| **ADC** | **2,679** | 1,378 | 3,311 | **1.94** | **4.35** |
| Mid | 1,878 | 1,448 | 3,750 | 1.30 | 3.89 |
| Jungle | 1,785 | 1,713 | 4,349 | 1.04 | 3.58 |
| Support | 404 | 2,014 | 5,914 | 0.20 | 3.14 |
| Top | 1,498 | 1,702 | 3,175 | 0.88 | 2.75 |

**Key Insights**:
- **ADC has the highest K/D (1.94)** and KDA (4.35) - they are the primary damage dealers
- **Support sacrifices the most** with 2,014 deaths but contributes heavily via assists (5,914)
- **Top lane has the lowest KDA** (2.75) - island gameplay, more isolated deaths

---

### 5. Victim Analysis (Who Gets Caught?)

| Role | Deaths | Percentage |
|------|--------|------------|
| **Support** | **2,014** | **24.4%** |
| Jungle | 1,713 | 20.8% |
| Top | 1,702 | 20.6% |
| Mid | 1,448 | 17.5% |
| ADC | 1,378 | 16.7% |

**Key Insight**: Supports die the most (24.4%) - they're the primary engage/ward/sacrifice targets. ADCs are the most protected role with the fewest deaths (16.7%).

---

### 6. Focus Fire Patterns

| Metric | Value |
|--------|-------|
| Avg damage instances per kill | 11.0 |
| Avg unique attackers per kill | **3.7** |

| Attackers per Kill | Count | Percentage |
|-------------------|-------|------------|
| 1 (Solo kill) | 193 | 2.3% |
| 2 | 1,079 | 13.1% |
| **3** | 2,145 | 26.0% |
| **4** | **2,690** | **32.6%** |
| 5 (Full team) | 1,728 | 20.9% |

**Key Insight**: **Solo kills are extremely rare in pro play (2.3%)**. Most kills involve 3-4 attackers (58.6%), showing coordinated team play is essential. 20.9% of kills involve all 5 members contributing damage.

---

### 7. Damage Efficiency by Role

| Role | Avg Damage per Hit | Total Damage |
|------|-------------------|--------------|
| **ADC** | **299.9** | 5,777,868 |
| Mid | 251.7 | 4,666,170 |
| Top | 250.2 | 3,621,970 |
| Jungle | 209.5 | 4,272,534 |
| Support | 98.7 | 1,520,033 |

**Key Insight**: ADCs deal the most damage per hit (299.9) and total damage, making them the highest priority targets to protect/kill.

---

### 8. Auto Attack Reliance by Role

| Role | Auto Attack Damage | Ability Damage | Auto % |
|------|-------------------|----------------|--------|
| **Jungle** | 752,871 | 3,519,663 | **17.6%** |
| ADC | 817,741 | 4,960,127 | 14.2% |
| Support | 117,104 | 1,402,929 | 7.7% |
| Top | 222,775 | 3,399,195 | 6.2% |
| Mid | 213,176 | 4,452,994 | 4.6% |

**Key Insight**: **Junglers rely on autos the most (17.6%)** - likely due to melee/bruiser champions like Xin Zhao. Mid laners are almost entirely ability-based (4.6% auto).

---

### 9. Kill Patterns by Game Phase

| Phase | Kills | Avg Damage | Avg Duration | Auto % |
|-------|-------|------------|--------------|--------|
| Early (0-10m) | 888 | 1,211 | 18.0s | **19.8%** |
| Mid (10-20m) | 2,213 | 2,041 | 18.5s | 12.6% |
| Late (20-30m) | 3,628 | 2,748 | 18.6s | 10.7% |
| Very Late (30+m) | 1,526 | 3,342 | 19.3s | 10.4% |

**Key Insights**:
- **Kills increase dramatically as game progresses** (888 early vs 3,628 late)
- **Damage per kill nearly triples** from early to late game (1,211 → 3,342)
- **Auto attack reliance decreases** as abilities scale (19.8% → 10.4%)
- Fight duration stays relatively consistent (~18-19s)

---

### 10. Damage Type by Role

| Role | Magic % | Physical % | True % |
|------|---------|------------|--------|
| **Mid** | **88.4%** | 9.5% | 2.1% |
| Support | 66.0% | 19.6% | 14.3% |
| Top | 46.7% | 49.1% | 4.2% |
| ADC | 18.3% | 78.3% | 3.4% |
| **Jungle** | 11.9% | **81.2%** | 6.9% |

**Key Insights**:
- **Mid laners deal 88.4% magic damage** - nearly all AP champions
- **Junglers deal 81.2% physical** - dominated by Xin Zhao, Wukong, Viego
- **Support has highest true damage %** (14.3%) - likely from Smite/objective control

---

### 11. Top Champions by Damage in Kills

| Rank | Champion | Total Damage | Kills | Avg/Hit |
|------|----------|--------------|-------|---------|
| 1 | **Corki** | **527,451** | 442 | 269.9 |
| 2 | Kai'Sa | 388,810 | 345 | 297.3 |
| 3 | Sivir | 358,222 | 304 | 422.9 |
| 4 | Wukong | 290,925 | 317 | 264.5 |
| 5 | **Jhin** | 280,893 | 235 | **546.5** |
| 6 | Ryze | 278,964 | 237 | 311.7 |
| 7 | Rumble | 273,268 | 262 | 297.7 |
| 8 | Xin Zhao | 254,428 | 277 | 208.4 |
| 9 | Yunara | 252,821 | 209 | 318.4 |
| 10 | Orianna | 248,331 | 235 | 242.5 |
| 11 | Lucian | 246,438 | 227 | 343.7 |
| 12 | Aurora | 243,552 | 254 | 245.8 |
| 13 | Taliyah | 239,526 | 238 | 333.1 |
| 14 | Ambessa | 238,455 | 215 | 316.7 |
| 15 | Gwen | 229,337 | 188 | 330.0 |

**Key Insights**:
- **Corki dominates LCK** with the most damage in kills (527,451) and most kills (442)
- **Jhin has the highest damage efficiency** (546.5 per hit) - burst ADC that makes every shot count
- Kai'Sa is #2, showing consistent presence in the meta

---

## Summary: What Makes Kills Happen in Pro Play?

### The Pro Kill Recipe:
1. **Team coordination is essential** - average 3.7 attackers per kill
2. **Fights are long** - median 16.5 seconds, 40% are 20+ seconds
3. **Abilities dominate** - 88.3% of damage, autos are secondary
4. **Focus the ADC or Mid** - they deal the most damage but are protected
5. **Support sacrifices** - 24.4% of all deaths, enabling kills for carries

### Role Hierarchy in Combat:
1. **ADC**: Highest kills (32.5%), highest K/D (1.94), primary damage dealer
2. **Mid**: High kills (22.7%), highest KDA (3.89), magic damage source
3. **Jungle**: Balanced (21.6% kills), high assists, physical+auto focused
4. **Top**: Lowest KDA (2.75), often isolated, split damage types
5. **Support**: Most deaths (24.4%), highest assists, enabler role

### Meta Champions:
- **ADC**: Corki > Kai'Sa > Sivir > Jhin > Lucian
- **Mid**: Taliyah > Ryze > Orianna > Aurora
- **Jungle**: Xin Zhao > Wukong
- **Top**: Rumble > Ambessa > Gwen

---

## Methodology

### Data Source
- 278 LCK games from Riot live stats (JSONL format)
- `champion_kill` events with full `deathRecap` breakdowns
- Each death recap contains all damage sources, abilities, and damage types

### Metrics
- **Damage Types**: magicDmg, physicalDmg, trueDmg from each breakdown
- **Ability ID**: datadragonID field (e.g., "TaliyahQ", "KaisaPassive")
- **Auto Attacks**: isAutoAttack boolean flag
- **Fight Duration**: fightDuration field in seconds
- **Role Assignment**: Participant ID mapping (1/6=Top, 2/7=Jungle, 3/8=Mid, 4/9=ADC, 5/10=Support)

---

## Future Analysis

1. **Ability accuracy** - Track skill_used events vs damage dealt to measure hit rate
2. **Pre-fight positioning** - Combine with stats_update position data
3. **Target selection** - Who focuses who? ADC targeting patterns
4. **Win correlation** - Do damage patterns predict team fight wins?
5. **Champion matchup impact** - How do specific matchups affect damage patterns?
