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
| Date | str | 2026-12-09 |
| Source | str | Yahoo |
| Sentiment | float64 | 0.125 |
| Headline | str | Trump Tells the Fed “There Is No Inflation” Bef... |
| Summary | str | The president says growth should never be stifl... |
| URL | str | https://247wallst.com/investing/2026/12/09/trum... |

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
| FREIGHT_PPI | float64 | 572.968 |
| AIR_PPI | float64 | 182.539 |
| TRUCK_PPI | float64 | 230.994 |
| WAREHOUSE_PPI | float64 | 168.507 |
| MFG_CONST | float64 | 168637.0 |
| TECH_PULSE | float64 | 104.5491 |
| CHINA_IMPORTS | float64 | 32782.2193 |
| TARIFFS | float64 | 275.296 |
| USD_INDEX | float64 | 124.5892 |
| USD_CNY | float64 | 6.6701 |
| USD_EUR | float64 | 1.0841 |
| USD_JPY | float64 | 160.55 |
| FOOD_CPI | float64 | 352.359 |
| CORN_PRICE | float64 | 216.9233 |
| WHEAT_PRICE | float64 | 217.4911 |
| SUGAR_PRICE | float64 | 20.2186 |
| WTI_CRUDE | float64 | 86.72 |
| NAT_GAS_PRICE | float64 | 2.9995 |
| COPPER_PRICE | float64 | 14507.9736 |
| ELECTRIC_POWER_INDEX | float64 | 108.4495 |
| RD_INVESTMENT | float64 | 976.858 |
| US_BIRTH_RATE | float64 | 10.6 |
| LIFE_EXPECTANCY | float64 | 78.8902 |
| US_POPULATION | float64 | 343289.575 |
| DISPOSABLE_INCOME | float64 | 18460.3 |
| HOUSEHOLD_NET_WORTH | float64 | 195870496.0 |
| CREDIT_CARD_DELINQUENCY | float64 | 2.62 |
| GDP | float64 | 33056.203 |
| REAL_GDP | float64 | 24665.201 |
| UNRATE | float64 | 4.0 |
| HOUSING_STARTS | float64 | 1309.0 |
| RECESSION_PROB | float64 | 1.18 |
| UMICH_SENTIMENT | float64 | 48.0 |
| SAVINGS_RATE | float64 | 4.1 |
| M2_MONEY | float64 | 23532.8 |
| M2_VELOCITY | float64 | 1.419 |
| FED_ASSETS | float64 | 6737773.0 |
| CPI | float64 | 337.476 |
| FEDFUNDS | float64 | 3.88 |
| US02Y | float64 | 4.79 |
| US10Y | float64 | 5.01 |
| US30Y | float64 | 5.37 |
| HY_SPREAD | float64 | 3.63 |
| CORP_SPREAD | float64 | 0.96 |
| BAA_SPREAD | float64 | 1.56 |
| AAA_SPREAD | float64 | 1.09 |
| FEDFUNDS_UPPER | float64 | 4.0 |
| SOFR | float64 | 3.91 |
| US03M | float64 | 4.37 |
| US01Y | float64 | 4.68 |
| US05Y | float64 | 4.84 |
| US10Y_REAL | float64 | 2.89 |
| BREAKEVEN_10Y | float64 | 2.13 |
| TERM_PREMIUM_10Y | float64 | 0.8733 |
| HY_YIELD | float64 | 8.47 |
| CORP_YIELD | float64 | 5.94 |
| US_POLICY_UNCERTAINTY | float64 | 500.67 |
| EUROPE_POLICY_UNCERTAINTY | float64 | 408.0419 |
| GLOBAL_POLICY_UNCERTAINTY | float64 | 241.6905 |
| ST_LOUIS_FIN_STRESS | float64 | -0.143 |
| KANSAS_CITY_FIN_STRESS | float64 | -0.6239 |
| CHICAGO_FED_ACTIVITY | float64 | -0.06 |