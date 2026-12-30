# Data Schema Report

This report documents the file structures and column data types used in `market_data/`.

## 1. Ticker Files (Example: `FXI`)
### `prices.tsv` - Daily OHLCV Prices
| Column | Type | Example |
|---|---|---|
| Date | str | 2018-01-02 |
| Open | float64 | 47.58 |
| High | float64 | 47.78 |
| Low | float64 | 47.43 |
| Close | float64 | 39.22 |
| Volume | int64 | 14290900 |

### `fundamentals.tsv` - Key Statistics (Key-Value)
| Column | Type | Example |
|---|---|---|
| Metric | str | allTimeHigh |
| Value | str | 73.18667 |

### `news.tsv` - News Data (RSS + AlphaVantage Sentiment)
| Column | Type | Example |
|---|---|---|
| Date | str | 2026-12-30 |
| Source | str | Yahoo |
| Sentiment | float64 | 0.021 |
| Headline | str | $500,000 In Cash Fund SGOV: Stay, Or Lock In A ... |
| Summary | str | Say you keep $500,000 of cash in SGOV, a fund t... |
| URL | str | https://www.trefis.com/stock/sgov/articles/6395... |

## 2. Topic Files (Example: `Data Center Power`)
### `news.tsv` - Topic News
| Column | Type | Example |
|---|---|---|
| Date | str | 2024-01-17 |
| Source | str | JLL |
| Sentiment | float64 | 0.2 |
| Headline | str | Getting data centers ready for the AI boom |
| Summary | float64 | nan |
| URL | str | https://news.google.com/rss/articles/CBMigwFBVV... |

## 3. Macro Files
### `market_data/macro/economic_indicators.tsv` - Economic Indicators
| Indicator (Column) | Type | Example |
|---|---|---|
| FREIGHT_PPI | float64 | 587.672 |
| AIR_PPI | float64 | 192.39 |
| TRUCK_PPI | float64 | 220.932 |
| WAREHOUSE_PPI | float64 | 168.507 |
| MFG_CONST | float64 | 168637.0 |
| TECH_PULSE | float64 | 105.3468 |
| CHINA_IMPORTS | float64 | 32782.2193 |
| TARIFFS | float64 | 275.296 |
| USD_INDEX | float64 | 125.3748 |
| USD_CNY | float64 | 6.6785 |
| USD_EUR | float64 | 1.0711 |
| USD_JPY | float64 | 161.83 |
| FOOD_CPI | float64 | 353.273 |
| CORN_PRICE | float64 | 210.2919 |
| WHEAT_PRICE | float64 | 196.3506 |
| SUGAR_PRICE | float64 | 18.189 |
| WTI_CRUDE | float64 | 86.64 |
| NAT_GAS_PRICE | float64 | 3.2433 |
| COPPER_PRICE | float64 | 13108.5581 |
| ELECTRIC_POWER_INDEX | float64 | 106.2887 |
| RD_INVESTMENT | float64 | 969.545 |
| US_BIRTH_RATE | float64 | 10.6 |
| LIFE_EXPECTANCY | float64 | 78.8902 |
| US_POPULATION | float64 | 342716.375 |
| DISPOSABLE_INCOME | float64 | 18509.0 |
| HOUSEHOLD_NET_WORTH | float64 | 196262455.0 |
| CREDIT_CARD_DELINQUENCY | float64 | 2.62 |
| GDP | float64 | 33067.806 |
| REAL_GDP | float64 | 24663.36 |
| UNRATE | float64 | 4.0 |
| HOUSING_STARTS | float64 | 1191.0 |
| RECESSION_PROB | float64 | 1.18 |
| UMICH_SENTIMENT | float64 | 51.5 |
| SAVINGS_RATE | float64 | 4.2 |
| M2_MONEY | float64 | 23623.4 |
| M2_VELOCITY | float64 | 1.419 |
| FED_ASSETS | float64 | 6758063.0 |
| CPI | float64 | 337.196 |
| FEDFUNDS | float64 | 3.88 |
| US02Y | float64 | 4.85 |
| US10Y | float64 | 5.04 |
| US30Y | float64 | 5.43 |
| HY_SPREAD | float64 | 3.52 |
| CORP_SPREAD | float64 | 0.96 |
| BAA_SPREAD | float64 | 1.58 |
| AAA_SPREAD | float64 | 1.09 |
| FEDFUNDS_UPPER | float64 | 4.25 |
| SOFR | float64 | 4.22 |
| US03M | float64 | 4.46 |
| US01Y | float64 | 4.77 |
| US05Y | float64 | 4.86 |
| US10Y_REAL | float64 | 2.87 |
| BREAKEVEN_10Y | float64 | 2.17 |
| TERM_PREMIUM_10Y | float64 | 0.8779 |
| HY_YIELD | float64 | 8.37 |
| CORP_YIELD | float64 | 5.98 |
| US_POLICY_UNCERTAINTY | float64 | 779.88 |
| EUROPE_POLICY_UNCERTAINTY | float64 | 408.0419 |
| GLOBAL_POLICY_UNCERTAINTY | float64 | 308.1449 |
| ST_LOUIS_FIN_STRESS | float64 | -0.2358 |
| KANSAS_CITY_FIN_STRESS | float64 | -0.6239 |
| CHICAGO_FED_ACTIVITY | float64 | -0.15 |