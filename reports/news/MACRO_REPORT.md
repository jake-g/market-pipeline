# Macroeconomic Regime Report

*Generated 2026-12-02. All statistics are computed on
native FRED observations (not the forward-filled daily grid); Δ columns are
percentage changes for levels and percentage-point (pp) changes for rates,
spreads and ratios.*

## Regime Read
**Late-cycle (hot rates).** Growth expansion (CFNAI -0.06), inflation re-accelerating (CPI 4.1% YoY, +0.8pp in 3M); 10Y 5.06% (+0.27pp 3M), curve 10s2s +0.22, real fed funds -0.20%; HY spread 3.51% (+86bp 3M), WTI $87 (-5% 3M); unemployment 4.1%, UMich sentiment 48.

## Alerts
- ⚠️ **FREIGHT_PPI** at 572.97 is +3.2σ from its 5-year mean (97th percentile).
- ⚠️ **TRUCK_PPI** at 230.99 is +2.9σ from its 5-year mean (98th percentile).
- 🚨 **RD_INVESTMENT**: latest move +26.34 is 3.0σ of its 5Y move distribution (now 976.86, 2026-07-01).
- ⚠️ **RD_INVESTMENT** at 976.86 is +2.0σ from its 5-year mean (95th percentile).
- 🚨 **HOUSEHOLD_NET_WORTH**: latest move +12803400.00 is 3.0σ of its 5Y move distribution (now 195,870,496.00, 2026-04-01).
- ⚠️ **HOUSEHOLD_NET_WORTH** at 195,870,496.00 is +2.1σ from its 5-year mean (94th percentile).
- 🚨 **GDP**: latest move +493.17 is 4.4σ of its 5Y move distribution (now 33,056.20, 2026-07-01).
- 🚨 **REAL_GDP**: latest move +257.19 is 3.3σ of its 5Y move distribution (now 24,665.20, 2026-07-01).
- 🚨 **RECESSION_PROB**: latest move +1.00 is 2.8σ of its 5Y move distribution (now 1.18, 2026-10-01).
- ⚠️ **RECESSION_PROB** at 1.18 is +2.8σ from its 5-year mean (97th percentile).
- 🚨 **US_POLICY_UNCERTAINTY**: latest move +472.27 is 3.6σ of its 5Y move distribution (now 541.39, 2026-11-29).
- ⚠️ **US_POLICY_UNCERTAINTY** at 541.39 is +2.1σ from its 5-year mean (95th percentile).

## Most Extreme vs 5-Year History
| Indicator             |         Latest |   5Y Z |   pct | Δ3M     | 3M   |
|-----------------------|----------------|--------|-------|---------|------|
| FREIGHT_PPI           |   572.97       |    3.2 |    97 | +9.9%   | ↑    |
| TRUCK_PPI             |   230.99       |    2.9 |    98 | +14.0%  | ↑    |
| RECESSION_PROB        |     1.18       |    2.8 |    97 | +1.06pp | ↑    |
| HOUSEHOLD_NET_WORTH   |     1.9587e+08 |    2.1 |    94 | +7.0%   | ↑    |
| US_POLICY_UNCERTAINTY |   541.39       |    2.1 |    95 | +427.2% | →    |
| RD_INVESTMENT         |   976.86       |    2   |    95 | +2.8%   | ↑    |
| GDP                   | 33056.2        |    1.7 |    95 | +1.5%   | ↑    |
| REAL_GDP              | 24665.2        |    1.6 |    95 | +1.1%   | ↑    |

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
- **HY_SPREAD** & **ST_LOUIS_FIN_STRESS**: `+0.43`
- **CHICAGO_FED_ACTIVITY** & **TECH_PULSE**: `+0.42`
- **CPI_YOY** & **WTI_CRUDE**: `+0.39`
- **ST_LOUIS_FIN_STRESS** & **USD_INDEX**: `+0.30`

### Move opposite (top −)
- **YC_10Y_2Y** & **FEDFUNDS**: `-0.32`
- **YC_10Y_2Y** & **TECH_PULSE**: `-0.32`
- **COPPER_PRICE** & **USD_INDEX**: `-0.29`
- **HY_SPREAD** & **UMICH_SENTIMENT**: `-0.23`
- **FEDFUNDS** & **COPPER_PRICE**: `-0.23`

![Correlation Matrix](rendered/macro_correlation.png)

## Indicator Dashboard

### Rates & Curve
| Indicator     |   Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|---------------|----------|---------|---------|---------|--------|----------|------|------------|
| FEDFUNDS      |     3.88 | +0.13pp | +0.25pp | -0.21pp |    0.2 |       42 | ↑    | 2026-10-01 |
| US02Y         |     4.84 | +0.28pp | +0.45pp | +1.30pp |    1   |       89 | →    | 2026-12-01 |
| US10Y         |     5.06 | +0.12pp | +0.27pp | +0.97pp |    1.5 |       98 | →    | 2026-12-01 |
| US30Y         |     5.41 | +0.10pp | +0.14pp | +0.67pp |    1.4 |       98 | →    | 2026-12-01 |
| YC_10Y_2Y     |     0.22 | -0.16pp | -0.18pp | -0.33pp |    0.4 |       53 | ↓    | 2026-12-01 |
| YC_30Y_10Y    |     0.35 | -0.02pp | -0.13pp | -0.30pp |    0.3 |       67 | →    | 2026-12-01 |
| REAL_FEDFUNDS |    -0.2  | -0.23pp | -0.53pp | -1.27pp |    0   |       28 | ↓    | 2026-10-01 |

### Inflation & Growth
| Indicator            |   Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|----------------------|----------|---------|---------|---------|--------|----------|------|------------|
| CPI_YOY              |     4.08 | +0.36pp | +0.78pp | +1.06pp |   -0.1 |       67 | ↑    | 2026-10-01 |
| FOOD_CPI_YOY         |     2.91 | +0.42pp | -0.07pp | -0.20pp |   -0.6 |       40 | ↓    | 2026-10-01 |
| GDP                  | 33056.2  | +1.5%   | +1.5%   | +6.0%   |    1.7 |       95 | ↑    | 2026-07-01 |
| REAL_GDP             | 24665.2  | +1.1%   | +1.1%   | +2.3%   |    1.6 |       95 | ↑    | 2026-07-01 |
| CHICAGO_FED_ACTIVITY |    -0.06 | -0.11pp | -0.19pp | +0.43pp |    0.2 |       50 | ↓    | 2026-10-01 |
| RECESSION_PROB       |     1.18 | +1.00pp | +1.06pp | +0.50pp |    2.8 |       97 | ↑    | 2026-10-01 |
| M2_YOY               |     5.89 | +0.18pp | +0.53pp | +1.61pp |    0.9 |       90 | ↑    | 2026-10-01 |
| M2_VELOCITY          |     1.42 | -0.1%   | -0.1%   | +0.4%   |    0.9 |       88 | →    | 2026-07-01 |

### Labor & Consumer
| Indicator               |         Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|-------------------------|----------------|---------|---------|---------|--------|----------|------|------------|
| UNRATE                  |     4.1        | -0.10pp | +0.00pp | -0.30pp |    0.5 |       52 | →    | 2026-10-01 |
| UMICH_SENTIMENT         |    48          | -0.2%   | -13.0%  | -10.4%  |   -1.6 |        2 | ↓    | 2026-10-01 |
| SAVINGS_RATE            |     4.1        | +0.50pp | -0.30pp | -0.80pp |   -0.9 |       18 | ↓    | 2026-10-01 |
| DISPOSABLE_INCOME       | 18460.3        | +0.5%   | +0.4%   | +1.6%   |    1.2 |       98 | →    | 2026-10-01 |
| CREDIT_CARD_DELINQUENCY |     2.62       | -0.01pp | -0.01pp | -0.10pp |    0.4 |       37 | ↓    | 2026-07-01 |
| HOUSING_STARTS          |  1309          | +9.9%   | -4.4%   | +2.8%   |   -0.8 |       17 | ↓    | 2026-10-01 |
| HOUSEHOLD_NET_WORTH     |     1.9587e+08 | +7.0%   | +7.0%   | +11.8%  |    2.1 |       94 | ↑    | 2026-04-01 |

### Credit & Stress
| Indicator              |       Latest | Δ1M     | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|------------------------|--------------|---------|---------|---------|--------|----------|------|------------|
| HY_SPREAD              |  3.51        | +0.07pp | +0.86pp | +0.57pp |    1.3 |       91 | ↑    | 2026-12-01 |
| BAA_SPREAD             |  1.56        | +0.03pp | -0.02pp | -0.22pp |   -0.9 |       18 | →    | 2026-12-01 |
| AAA_SPREAD             |  1.07        | +0.00pp | -0.08pp | -0.10pp |    0.4 |       57 | →    | 2026-12-01 |
| CORP_SPREAD            |  0.95        | +0.01pp | +0.14pp | +0.13pp |    0.7 |       77 | ↑    | 2026-12-01 |
| ST_LOUIS_FIN_STRESS    | -0.14        | +0.44pp | +0.67pp | -0.02pp |    1   |       87 | ↑    | 2026-11-27 |
| KANSAS_CITY_FIN_STRESS | -0.89        | +0.10pp | -0.05pp | -0.35pp |   -1.3 |        3 | ↓    | 2026-10-01 |
| FED_ASSETS             |  6.73204e+06 | -0.3%   | -0.2%   | +2.7%   |   -1   |       25 | →    | 2026-11-25 |

### Commodities & FX
| Indicator   |   Latest | Δ1M    | Δ3M   | Δ1Y    |   5Y Z |   5Y pct | 3M   | As of      |
|-------------|----------|--------|-------|--------|--------|----------|------|------------|
| WTI_CRUDE   |    86.72 | -19.4% | -5.2% | +45.8% |    0.5 |       73 | →    | 2026-12-01 |
| USD_INDEX   |   123.99 | +1.9%  | +4.8% | +2.3%  |    0.9 |       85 | →    | 2026-11-27 |
| USD_CNY     |     6.66 | -0.1%  | -0.8% | -6.2%  |   -1.2 |        9 | →    | 2026-11-23 |
| USD_EUR     |     1.09 | -2.7%  | -6.8% | -5.3%  |   -0.2 |       47 | →    | 2026-11-23 |
| USD_JPY     |   159.28 | +1.5%  | +0.2% | +1.7%  |    1.2 |       93 | →    | 2026-11-23 |

### Policy & Trade
| Indicator                 |   Latest | Δ1M    | Δ3M     | Δ1Y     |   5Y Z |   5Y pct | 3M   | As of      |
|---------------------------|----------|--------|---------|---------|--------|----------|------|------------|
| US_POLICY_UNCERTAINTY     |   541.39 | +65.0% | +427.2% | +221.8% |    2.1 |       95 | →    | 2026-11-29 |
| EUROPE_POLICY_UNCERTAINTY |   408.04 | -7.6%  | +15.7%  | -4.4%   |    0.3 |       68 | ↑    | 2026-11-01 |
| TARIFFS                   |   275.3  | -10.2% | -10.2%  | -17.5%  |    1.1 |       74 | ↓    | 2026-07-01 |
| CHINA_IMPORTS             | 31484.6  | +16.0% | +25.2%  | +33.9%  |   -0.3 |       37 | ↑    | 2026-09-01 |
| TECH_PULSE                |   104.55 | +1.1%  | -1.2%   | +5.2%   |    0.5 |       66 | ↓    | 2026-10-01 |
| RD_INVESTMENT             |   976.86 | +2.8%  | +2.8%   | +11.9%  |    2   |       95 | ↑    | 2026-07-01 |

### Logistics & Power
| Indicator            |    Latest | Δ1M   | Δ3M    | Δ1Y    |   5Y Z |   5Y pct | 3M   | As of      |
|----------------------|-----------|-------|--------|--------|--------|----------|------|------------|
| FREIGHT_PPI          |    572.97 | -0.1% | +9.9%  | +36.2% |    3.2 |       97 | ↑    | 2026-10-01 |
| TRUCK_PPI            |    230.99 | +5.6% | +14.0% | +24.9% |    2.9 |       98 | ↑    | 2026-10-01 |
| AIR_PPI              |    182.54 | +0.7% | +3.3%  | +5.2%  |    0.8 |       81 | ↑    | 2026-10-01 |
| WAREHOUSE_PPI        |    168.51 | +1.0% | +1.0%  | +4.2%  |    1   |       84 | ↑    | 2026-10-01 |
| ELECTRIC_POWER_INDEX |    108.45 | -4.2% | +0.6%  | +2.5%  |    1.6 |       93 | ↑    | 2026-10-01 |
| MFG_CONST            | 168637    | -0.5% | -0.7%  | -16.8% |   -0.5 |       21 | ↓    | 2026-10-01 |

<details><summary>Structural (slow)</summary>

| Indicator       |    Latest | Δ1M     | Δ3M     | Δ1Y     | 5Y Z   | 5Y pct   | 3M   | As of      |
|-----------------|-----------|---------|---------|---------|--------|----------|------|------------|
| US_POPULATION   | 343290    | +0.0%   | +0.1%   | +0.2%   | +1.2   | 98       | →    | 2026-12-01 |
| US_BIRTH_RATE   |     10.6  | -0.10pp | -0.10pp | -0.10pp | —      | —        | ↓    | 2024-01-01 |
| LIFE_EXPECTANCY |     78.89 | +0.6%   | +0.6%   | +0.6%   | —      | —        | ↑    | 2024-01-01 |

</details>
