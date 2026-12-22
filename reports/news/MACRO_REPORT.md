# Macroeconomic Regime Report

*Generated 2026-12-22. All statistics are computed on
native FRED observations (not the forward-filled daily grid); Δ columns are
percentage changes for levels and percentage-point (pp) changes for rates,
spreads and ratios.*

## Regime Read
**Mid-cycle.** Growth expansion (CFNAI -0.06), inflation re-accelerating (CPI 3.7% YoY, +0.4pp in 3M); 10Y 4.99% (+0.05pp 3M), curve 10s2s +0.18, real fed funds +0.15%; HY spread 3.71% (+101bp 3M), WTI \$78 (-27% 3M); unemployment 4.0%, UMich sentiment 52.

## Alerts
- ⚠️ **FREIGHT_PPI** at 587.67 is +3.2σ from its 5-year mean (98th percentile).
- ⚠️ **TRUCK_PPI** at 220.93 is +2.2σ from its 5-year mean (98th percentile).
- 🚨 **RD_INVESTMENT**: latest move +26.34 is 3.0σ of its 5Y move distribution (now 976.86, 2026-07-01).
- ⚠️ **RD_INVESTMENT** at 976.86 is +2.0σ from its 5-year mean (95th percentile).
- 🚨 **GDP**: latest move +493.17 is 4.4σ of its 5Y move distribution (now 33,056.20, 2026-07-01).
- 🚨 **REAL_GDP**: latest move +257.19 is 3.3σ of its 5Y move distribution (now 24,665.20, 2026-07-01).
- 🚨 **RECESSION_PROB**: latest move +1.00 is 2.8σ of its 5Y move distribution (now 1.18, 2026-10-01).
- ⚠️ **RECESSION_PROB** at 1.18 is +2.8σ from its 5-year mean (97th percentile).
- 🚨 **HY_SPREAD**: latest move -0.18 is 2.6σ of its 5Y move distribution (now 3.71, 2026-12-17).
- ⚠️ **HY_SPREAD** at 3.71 is +2.0σ from its 5-year mean (96th percentile).
- 🚨 **CORP_SPREAD**: latest move -0.04 is 2.9σ of its 5Y move distribution (now 0.99, 2026-12-17).
- 🚨 **US_POLICY_UNCERTAINTY**: latest move +415.95 is 3.1σ of its 5Y move distribution (now 792.07, 2026-12-17).
- ⚠️ **US_POLICY_UNCERTAINTY** at 792.07 is +3.5σ from its 5-year mean (99th percentile).

## Most Extreme vs 5-Year History
| Indicator             |        Latest |   5Y Z |   pct | Δ3M     | 3M   |
|-----------------------|---------------|--------|-------|---------|------|
| US_POLICY_UNCERTAINTY | 792.07        |    3.5 |    99 | +123.7% | ↑    |
| FREIGHT_PPI           | 587.67        |    3.2 |    98 | +8.0%   | ↑    |
| RECESSION_PROB        |   1.18        |    2.8 |    97 | +1.06pp | ↑    |
| TRUCK_PPI             | 220.93        |    2.2 |    98 | +6.0%   | ↑    |
| RD_INVESTMENT         | 976.86        |    2   |    95 | +2.8%   | ↑    |
| HY_SPREAD             |   3.71        |    2   |    96 | +1.01pp | ↑    |
| AIR_PPI               | 192.39        |    1.8 |    93 | +4.7%   | ↑    |
| HOUSEHOLD_NET_WORTH   |   1.96262e+08 |    1.8 |    89 | -0.7%   | ↓    |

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
- **US10Y** & **USD_INDEX**: `+0.60`
- **HY_SPREAD** & **ST_LOUIS_FIN_STRESS**: `+0.42`
- **CPI_YOY** & **WTI_CRUDE**: `+0.42`
- **CHICAGO_FED_ACTIVITY** & **TECH_PULSE**: `+0.42`
- **ST_LOUIS_FIN_STRESS** & **USD_INDEX**: `+0.30`

### Move opposite (top −)
- **COPPER_PRICE** & **USD_INDEX**: `-0.32`
- **YC_10Y_2Y** & **TECH_PULSE**: `-0.32`
- **YC_10Y_2Y** & **FEDFUNDS**: `-0.30`
- **UNRATE** & **UMICH_SENTIMENT**: `-0.23`
- **FEDFUNDS** & **COPPER_PRICE**: `-0.21`

![Correlation Matrix](rendered/macro_correlation.png)

## Indicator Dashboard

### Rates & Curve
| Indicator     |   Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|---------------|----------|---------|---------|---------|--------|----------|------|------------|
| FEDFUNDS      |     3.88 | +0.00pp | +0.25pp | +0.00pp |   -0.1 |       36 | ↑    | 2026-11-01 |
| US02Y         |     4.81 | +0.01pp | +0.14pp | +1.32pp |    1   |       87 | →    | 2026-12-17 |
| US10Y         |     4.99 | -0.11pp | +0.05pp | +0.83pp |    1.4 |       97 | →    | 2026-12-17 |
| US30Y         |     5.38 | -0.08pp | +0.09pp | +0.55pp |    1.4 |       98 | →    | 2026-12-17 |
| YC_10Y_2Y     |     0.18 | -0.12pp | -0.09pp | -0.49pp |    0.3 |       53 | ↓    | 2026-12-17 |
| YC_30Y_10Y    |     0.39 | +0.03pp | +0.04pp | -0.28pp |    0.5 |       70 | ↑    | 2026-12-17 |
| REAL_FEDFUNDS |     0.15 | +0.35pp | -0.13pp | -1.04pp |    0.1 |       34 | ↓    | 2026-11-01 |

### Inflation & Growth
| Indicator            |   Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|----------------------|----------|---------|---------|---------|--------|----------|------|------------|
| CPI_YOY              |     3.73 | -0.35pp | +0.38pp | +1.04pp |   -0.3 |       64 | ↑    | 2026-11-01 |
| FOOD_CPI_YOY         |     3.38 | +0.47pp | +0.71pp | +0.73pp |   -0.5 |       62 | ↑    | 2026-11-01 |
| GDP                  | 33056.2  | +1.5%   | +1.5%   | +6.0%   |    1.7 |       95 | ↑    | 2026-07-01 |
| REAL_GDP             | 24665.2  | +1.1%   | +1.1%   | +2.3%   |    1.6 |       95 | ↑    | 2026-07-01 |
| CHICAGO_FED_ACTIVITY |    -0.06 | -0.11pp | -0.19pp | +0.43pp |    0.2 |       50 | ↓    | 2026-10-01 |
| RECESSION_PROB       |     1.18 | +1.00pp | +1.06pp | +0.50pp |    2.8 |       97 | ↑    | 2026-10-01 |
| M2_YOY               |     5.89 | +0.18pp | +0.53pp | +1.61pp |    0.9 |       90 | ↑    | 2026-10-01 |
| M2_VELOCITY          |     1.42 | -0.1%   | -0.1%   | +0.4%   |    0.8 |       89 | →    | 2026-07-01 |

### Labor & Consumer
| Indicator               |          Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|-------------------------|-----------------|---------|---------|---------|--------|----------|------|------------|
| UNRATE                  |     4           | -0.10pp | -0.10pp | -0.50pp |    0.2 |       48 | ↓    | 2026-11-01 |
| UMICH_SENTIMENT         |    51.5         | +7.3%   | -0.4%   | +1.0%   |   -1.1 |       12 | →    | 2026-11-01 |
| SAVINGS_RATE            |     4.1         | +0.50pp | -0.30pp | -0.80pp |   -0.9 |       19 | ↓    | 2026-10-01 |
| DISPOSABLE_INCOME       | 18460.3         | +0.5%   | +0.4%   | +1.6%   |    1.2 |       98 | →    | 2026-10-01 |
| CREDIT_CARD_DELINQUENCY |     2.62        | -0.01pp | -0.01pp | -0.10pp |    0.4 |       37 | ↓    | 2026-07-01 |
| HOUSING_STARTS          |  1191           | -7.1%   | -7.0%   | -9.7%   |   -1.7 |        2 | ↓    | 2026-11-01 |
| HOUSEHOLD_NET_WORTH     |     1.96262e+08 | -0.7%   | -0.7%   | +8.7%   |    1.8 |       89 | ↓    | 2026-07-01 |

### Credit & Stress
| Indicator              |       Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|------------------------|--------------|---------|---------|---------|--------|----------|------|------------|
| HY_SPREAD              |  3.71        | +0.28pp | +1.01pp | +0.72pp |    2   |       96 | ↑    | 2026-12-17 |
| BAA_SPREAD             |  1.59        | +0.06pp | +0.15pp | -0.19pp |   -0.8 |       26 | ↑    | 2026-12-17 |
| AAA_SPREAD             |  1.08        | +0.00pp | +0.08pp | -0.11pp |    0.5 |       61 | ↑    | 2026-12-17 |
| CORP_SPREAD            |  0.99        | +0.07pp | +0.21pp | +0.18pp |    1.3 |       88 | ↑    | 2026-12-17 |
| ST_LOUIS_FIN_STRESS    | -0.22        | +0.27pp | +0.62pp | +0.20pp |    0.8 |       82 | ↑    | 2026-12-11 |
| KANSAS_CITY_FIN_STRESS | -0.62        | +0.26pp | +0.32pp | +0.10pp |   -0.6 |       29 | ↑    | 2026-11-01 |
| FED_ASSETS             |  6.74968e+06 | -0.1%   | +0.0%   | +3.2%   |   -0.9 |       33 | →    | 2026-12-16 |

### Commodities & FX
| Indicator   |   Latest | Δ1M    | Δ3M    | Δ1Y    |   5Y Z |   5Y pct | 3M   | As of      |
|-------------|----------|--------|--------|--------|--------|----------|------|------------|
| WTI_CRUDE   |    77.73 | -15.5% | -27.4% | +36.4% |   -0.2 |       47 | ↓    | 2026-12-15 |
| USD_INDEX   |   125.16 | +2.5%  | +5.9%  | +4.3%  |    1.3 |       89 | →    | 2026-12-11 |
| USD_CNY     |     6.68 | +0.2%  | -0.4%  | -5.3%  |   -1.2 |       11 | →    | 2026-12-11 |
| USD_EUR     |     1.08 | -3.3%  | -7.0%  | -8.2%  |   -0.4 |       33 | →    | 2026-12-11 |
| USD_JPY     |   161.33 | +1.6%  | +5.0%  | +4.0%  |    1.3 |       97 | →    | 2026-12-11 |

### Policy & Trade
| Indicator                 |   Latest | Δ1M    | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|---------------------------|----------|--------|---------|---------|--------|----------|------|------------|
| US_POLICY_UNCERTAINTY     |   792.07 | +17.8% | +123.7% | +243.1% |    3.5 |       99 | ↑    | 2026-12-17 |
| EUROPE_POLICY_UNCERTAINTY |   408.04 | -7.6%  | +15.7%  | -4.4%   |    0.3 |       68 | ↑    | 2026-11-01 |
| TARIFFS                   |   275.3  | -10.2% | -10.2%  | -17.5%  |    1.1 |       74 | ↓    | 2026-07-01 |
| CHINA_IMPORTS             | 32782.2  | +4.1%  | +21.1%  | +36.4%  |   -0.1 |       43 | ↑    | 2026-10-01 |
| TECH_PULSE                |   105.35 | -0.6%  | +0.7%   | +6.5%   |    0.7 |       71 | ↑    | 2026-11-01 |
| RD_INVESTMENT             |   976.86 | +2.8%  | +2.8%   | +11.9%  |    2   |       95 | ↑    | 2026-07-01 |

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

| Indicator       |    Latest | Δ1M     | Δ3M     | Δ1Y     | 5Y Z   | 5Y pct   | 3M   | As of      |
|-----------------|-----------|---------|---------|---------|--------|----------|------|------------|
| US_POPULATION   | 342716    | +0.0%   | +0.0%   | +0.1%   | +1.1   | 98       | →    | 2026-12-01 |
| US_BIRTH_RATE   |     10.6  | -0.10pp | -0.10pp | -0.10pp | —      | —        | ↓    | 2024-01-01 |
| LIFE_EXPECTANCY |     78.89 | +0.6%   | +0.6%   | +0.6%   | —      | —        | ↑    | 2024-01-01 |

</details>
