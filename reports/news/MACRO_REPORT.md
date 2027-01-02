# Macroeconomic Regime Report

*Generated 2027-01-01. All statistics are computed on
native FRED observations (not the forward-filled daily grid); Δ columns are
percentage changes for levels and percentage-point (pp) changes for rates,
spreads and ratios.*

## Regime Read
**Late-cycle (hot rates).** Growth expansion (CFNAI -0.15), inflation re-accelerating (CPI 3.7% YoY, +0.4pp in 3M); 10Y 5.06% (-0.23pp 3M), curve 10s2s +0.23, real fed funds +0.15%; HY spread 3.56% (+44bp 3M), WTI \$81 (-16% 3M); unemployment 4.0%, UMich sentiment 52.

## Alerts
- ⚠️ **FREIGHT_PPI** at 587.67 is +3.2σ from its 5-year mean (98th percentile).
- ⚠️ **TRUCK_PPI** at 220.93 is +2.2σ from its 5-year mean (98th percentile).
- ⏳ **US_BIRTH_RATE** stale: last observation 2024-01-01 (1096d; typical cadence 365d).
- ⏳ **LIFE_EXPECTANCY** stale: last observation 2024-01-01 (1096d; typical cadence 365d).
- 🚨 **GDP**: latest move +504.78 is 4.5σ of its 5Y move distribution (now 33,067.81, 2026-07-01).
- 🚨 **REAL_GDP**: latest move +255.35 is 3.3σ of its 5Y move distribution (now 24,663.36, 2026-07-01).
- 🚨 **RECESSION_PROB**: latest move +1.00 is 2.8σ of its 5Y move distribution (now 1.18, 2026-10-01).
- ⚠️ **RECESSION_PROB** at 1.18 is +2.8σ from its 5-year mean (97th percentile).
- ⚠️ **US_POLICY_UNCERTAINTY** at 982.46 is +4.5σ from its 5-year mean (100th percentile).

## Most Extreme vs 5-Year History
| Indicator             |          Latest |   5Y Z |   pct | Δ3M     | 3M   |
|-----------------------|-----------------|--------|-------|---------|------|
| US_POLICY_UNCERTAINTY |   982.46        |    4.5 |   100 | +496.6% | ↑    |
| FREIGHT_PPI           |   587.67        |    3.2 |    98 | +8.0%   | ↑    |
| RECESSION_PROB        |     1.18        |    2.8 |    97 | +1.06pp | ↑    |
| TRUCK_PPI             |   220.93        |    2.2 |    98 | +6.0%   | ↑    |
| RD_INVESTMENT         |   969.54        |    1.9 |    95 | +2.0%   | ↑    |
| AIR_PPI               |   192.39        |    1.8 |    93 | +4.7%   | ↑    |
| HOUSEHOLD_NET_WORTH   |     1.96262e+08 |    1.8 |    89 | -0.7%   | ↓    |
| GDP                   | 33067.8         |    1.7 |    95 | +1.6%   | ↑    |

## Regime Dashboard (5-Year)
![Regime 5Y](rendered/macro_regime_5yr.png)

## Regime Dashboard (1-Year)
![Regime 1Y](rendered/macro_regime_1yr.png)

*How to read*: top-left shows the policy rate against the curve with 10s2s
inversions shaded; top-right compares headline/food inflation with the real
policy rate (positive = restrictive); bottom-left is credit stress; bottom
right rebases commodities and the dollar to 100 at the window start.

## Correlation of Monthly Changes (5-Year)
### Move together (top +)
- **US10Y** & **USD_INDEX**: `+0.61`
- **HY_SPREAD** & **ST_LOUIS_FIN_STRESS**: `+0.47`
- **CHICAGO_FED_ACTIVITY** & **TECH_PULSE**: `+0.44`
- **CPI_YOY** & **WTI_CRUDE**: `+0.41`
- **ST_LOUIS_FIN_STRESS** & **USD_INDEX**: `+0.28`

### Move opposite (top −)
- **YC_10Y_2Y** & **TECH_PULSE**: `-0.36`
- **YC_10Y_2Y** & **FEDFUNDS**: `-0.32`
- **COPPER_PRICE** & **USD_INDEX**: `-0.32`
- **HY_SPREAD** & **UMICH_SENTIMENT**: `-0.28`
- **UNRATE** & **UMICH_SENTIMENT**: `-0.25`

![Correlation Matrix](rendered/macro_correlation.png)

## Indicator Dashboard

### Rates & Curve
| Indicator     |   Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|---------------|----------|---------|---------|---------|--------|----------|------|------------|
| FEDFUNDS      |     3.88 | +0.00pp | +0.25pp | +0.00pp |   -0.1 |       36 | ↑    | 2026-11-01 |
| US02Y         |     4.83 | +0.09pp | -0.05pp | +1.38pp |    1   |       88 | →    | 2026-12-30 |
| US10Y         |     5.06 | +0.13pp | -0.23pp | +0.92pp |    1.5 |       98 | →    | 2026-12-30 |
| US30Y         |     5.47 | +0.16pp | -0.17pp | +0.66pp |    1.5 |       99 | →    | 2026-12-30 |
| YC_10Y_2Y     |     0.23 | +0.04pp | -0.18pp | -0.46pp |    0.5 |       55 | ↓    | 2026-12-30 |
| YC_30Y_10Y    |     0.41 | +0.03pp | +0.06pp | -0.26pp |    0.6 |       71 | ↑    | 2026-12-30 |
| REAL_FEDFUNDS |     0.15 | +0.35pp | -0.13pp | -1.04pp |    0.1 |       34 | ↓    | 2026-11-01 |

### Inflation & Growth
| Indicator            |   Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|----------------------|----------|---------|---------|---------|--------|----------|------|------------|
| CPI_YOY              |     3.73 | -0.35pp | +0.38pp | +1.04pp |   -0.3 |       64 | ↑    | 2026-11-01 |
| FOOD_CPI_YOY         |     3.38 | +0.47pp | +0.71pp | +0.73pp |   -0.5 |       62 | ↑    | 2026-11-01 |
| GDP                  | 33067.8  | +1.6%   | +1.6%   | +6.1%   |    1.7 |       95 | ↑    | 2026-07-01 |
| REAL_GDP             | 24663.4  | +1.0%   | +1.0%   | +2.3%   |    1.6 |       95 | ↑    | 2026-07-01 |
| CHICAGO_FED_ACTIVITY |    -0.15 | -0.15pp | -0.09pp | +0.15pp |   -0.1 |       39 | ↓    | 2026-11-01 |
| RECESSION_PROB       |     1.18 | +1.00pp | +1.06pp | +0.50pp |    2.8 |       97 | ↑    | 2026-10-01 |
| M2_YOY               |     6.16 | +0.27pp | +0.56pp | +2.31pp |    1   |       92 | ↑    | 2026-11-01 |
| M2_VELOCITY          |     1.42 | -0.1%   | -0.1%   | +0.4%   |    0.8 |       89 | →    | 2026-07-01 |

### Labor & Consumer
| Indicator               |          Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|-------------------------|-----------------|---------|---------|---------|--------|----------|------|------------|
| UNRATE                  |     4           | -0.10pp | -0.10pp | -0.50pp |    0.2 |       48 | ↓    | 2026-11-01 |
| UMICH_SENTIMENT         |    51.5         | +7.3%   | -0.4%   | +1.0%   |   -1.1 |       12 | →    | 2026-11-01 |
| SAVINGS_RATE            |     4.2         | -0.10pp | +0.20pp | -0.70pp |   -0.8 |       19 | ↑    | 2026-11-01 |
| DISPOSABLE_INCOME       | 18509           | +0.3%   | +0.5%   | +1.7%   |    1.3 |       98 | ↑    | 2026-11-01 |
| CREDIT_CARD_DELINQUENCY |     2.62        | -0.01pp | -0.01pp | -0.10pp |    0.4 |       37 | ↓    | 2026-07-01 |
| HOUSING_STARTS          |  1191           | -7.1%   | -7.0%   | -9.7%   |   -1.7 |        2 | ↓    | 2026-11-01 |
| HOUSEHOLD_NET_WORTH     |     1.96262e+08 | -0.7%   | -0.7%   | +8.7%   |    1.8 |       89 | ↓    | 2026-07-01 |

### Credit & Stress
| Indicator              |       Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|------------------------|--------------|---------|---------|---------|--------|----------|------|------------|
| HY_SPREAD              |  3.56        | -0.04pp | +0.44pp | +0.72pp |    1.5 |       92 | ↑    | 2026-12-30 |
| BAA_SPREAD             |  1.59        | +0.01pp | +0.12pp | -0.16pp |   -0.7 |       26 | →    | 2026-12-30 |
| AAA_SPREAD             |  1.1         | +0.02pp | +0.10pp | -0.09pp |    0.6 |       68 | ↑    | 2026-12-30 |
| CORP_SPREAD            |  0.96        | +0.00pp | +0.12pp | +0.17pp |    1   |       81 | ↑    | 2026-12-30 |
| ST_LOUIS_FIN_STRESS    | -0.72        | -0.66pp | +0.08pp | -0.40pp |   -0.7 |       22 | ↑    | 2026-12-25 |
| KANSAS_CITY_FIN_STRESS | -0.62        | +0.26pp | +0.32pp | +0.10pp |   -0.6 |       29 | ↑    | 2026-11-01 |
| FED_ASSETS             |  6.75064e+06 | +0.3%   | +0.1%   | +2.6%   |   -0.9 |       33 | →    | 2026-12-30 |

### Commodities & FX
| Indicator   |   Latest | Δ1M   | Δ3M    | Δ1Y    |   5Y Z |   5Y pct | 3M   | As of      |
|-------------|----------|-------|--------|--------|--------|----------|------|------------|
| WTI_CRUDE   |    80.9  | -3.0% | -15.9% | +39.7% |    0   |       58 | ↓    | 2026-12-29 |
| USD_INDEX   |   125.37 | +1.1% | +4.0%  | +5.0%  |    1.3 |       88 | →    | 2026-12-24 |
| USD_CNY     |     6.68 | +0.2% | -0.5%  | -4.8%  |   -1.2 |       11 | →    | 2026-12-24 |
| USD_EUR     |     1.07 | -2.3% | -5.8%  | -9.1%  |   -0.6 |       27 | →    | 2026-12-24 |
| USD_JPY     |   161.83 | +1.7% | +1.8%  | +3.9%  |    1.4 |       98 | →    | 2026-12-24 |

### Policy & Trade
| Indicator                 |   Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|---------------------------|----------|---------|---------|---------|--------|----------|------|------------|
| US_POLICY_UNCERTAINTY     |   982.46 | +347.7% | +496.6% | +219.4% |    4.5 |      100 | ↑    | 2026-12-31 |
| EUROPE_POLICY_UNCERTAINTY |   338.1  | -13.9%  | -11.5%  | -4.3%   |   -0.3 |       43 | ↓    | 2026-12-01 |
| TARIFFS                   |   275.3  | -10.2%  | -10.2%  | -17.5%  |    1.1 |       74 | ↓    | 2026-07-01 |
| CHINA_IMPORTS             | 32782.2  | +4.1%   | +21.1%  | +36.4%  |   -0.1 |       43 | ↑    | 2026-10-01 |
| TECH_PULSE                |   105.35 | -0.6%   | +0.7%   | +6.5%   |    0.7 |       71 | ↑    | 2026-11-01 |
| RD_INVESTMENT             |   969.54 | +2.0%   | +2.0%   | +11.0%  |    1.9 |       95 | ↑    | 2026-07-01 |

### Logistics & Power
| Indicator            |    Latest | Δ1M   | Δ3M   | Δ1Y    |   5Y Z |   5Y pct | 3M   | As of      |
|----------------------|-----------|-------|-------|--------|--------|----------|------|------------|
| FREIGHT_PPI          |    587.67 | +2.9% | +8.0% | +45.9% |    3.2 |       98 | ↑    | 2026-11-01 |
| TRUCK_PPI            |    220.93 | +0.1% | +6.0% | +16.8% |    2.2 |       98 | ↑    | 2026-11-01 |
| AIR_PPI              |    192.39 | +4.2% | +4.7% | +11.4% |    1.8 |       93 | ↑    | 2026-11-01 |
| WAREHOUSE_PPI        |    168.51 | +0.0% | +1.2% | +4.1%  |    1   |       83 | ↑    | 2026-11-01 |
| ELECTRIC_POWER_INDEX |    106.29 | -2.2% | -2.2% | +1.3%  |    0.9 |       81 | ↓    | 2026-11-01 |
| MFG_CONST            | 168637    | -0.5% | -0.7% | -16.8% |   -0.5 |       21 | ↓    | 2026-10-01 |

<details><summary>Structural (slow)</summary>

| Indicator          |    Latest | Δ1M     | Δ3M     | Δ1Y     | 5Y Z   | 5Y pct   | 3M   | As of      |
|--------------------|-----------|---------|---------|---------|--------|----------|------|------------|
| US_POPULATION      | 342719    | +0.0%   | +0.0%   | +0.1%   | +1.1   | 98       | →    | 2027-01-01 |
| US_BIRTH_RATE ⏳   |     10.6  | -0.10pp | -0.10pp | -0.10pp | —      | —        | ↓    | 2024-01-01 |
| LIFE_EXPECTANCY ⏳ |     78.89 | +0.6%   | +0.6%   | +0.6%   | —      | —        | ↑    | 2024-01-01 |

</details>
