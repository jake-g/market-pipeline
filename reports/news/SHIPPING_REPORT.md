# Maritime Shipping Report

## Overview
This report monitors global maritime chokepoints (Strait of Hormuz, Malacca Strait, Suez Canal, Bab el-Mandeb, Panama Canal, Taiwan Strait) and macroeconomic freight indicators to track supply chain bottlenecks, tanker availability, and logistical disruptions.

> [!NOTE]
> Chokepoint transit counts and congestion indices are sourced from IMF PortWatch daily transit calls data (covering Hormuz, Malacca, Suez, Bab el-Mandeb, Panama, and Taiwan Strait). Baseline indices reflect normalized pre-disruption transit volume (1.0 = normal baseline).

## Congestion Trends
![Congestion Timeline](rendered/shipping_timeline.png)

## Chokepoint Status
| Chokepoint    |   Vessels |   Congestion Index |
|---------------|-----------|--------------------|
| Hormuz        |         1 |               0.02 |
| Bab_el_Mandeb |        24 |               0.34 |
| Suez_Canal    |        37 |               0.53 |
| Panama_Canal  |        27 |               0.75 |
| Malacca       |       240 |               1.09 |
| Taiwan_Strait |       242 |               1.1  |

Data as of 2026-12-13

## Major Port Calls (7-day avg vs prior 4 weeks)
| Port                   | Country                  | Last Date   |   7d Avg Calls |   4w Avg Calls | Δ%     |   Container 7d |   Tanker 7d |
|------------------------|--------------------------|-------------|----------------|----------------|--------|----------------|-------------|
| Singapore              | Singapore                | 2026-12-11  |          115.7 |          114.8 | +0.8%  |           33.4 |        72   |
| Rotterdam              | The Netherlands          | 2026-12-11  |           82.4 |           80.7 | +2.2%  |           17.3 |        42.4 |
| Shanghai               | China                    | 2026-12-11  |           69.4 |           79.2 | -12.4% |           27.6 |        14   |
| Antwerp                | Belgium                  | 2026-12-11  |           54.3 |           54.2 | +0.1%  |           10.9 |        32.4 |
| Ningbo                 | China                    | 2026-12-11  |           46.1 |           49.6 | -6.9%  |           29   |         9.4 |
| Busan                  | Korea                    | 2026-12-11  |           43.9 |           45.8 | -4.3%  |           24.6 |         7.6 |
| Kaohsiung              | Taiwan Province of China | 2026-12-11  |           25.6 |           27.8 | -8.1%  |           16.7 |         2.7 |
| Houston (US-TX)        | United States            | 2026-12-11  |           20.1 |           20.2 | -0.4%  |            3   |        13   |
| Hamburg                | Germany                  | 2026-12-11  |           16.4 |           16.1 | +2.0%  |            8.4 |         3.6 |
| Los Angeles-Long Beach | United States            | 2026-12-11  |           10.9 |            9.8 | +10.9% |            5.9 |         1.7 |
| Jebel Ali              | United Arab Emirates     | 2026-12-11  |            4   |            4.8 | -17.0% |            1.3 |         0.7 |

Source: IMF PortWatch `Daily_Ports_Data` (`port_calls.tsv`).

## Shipping Macro Metrics
| Metric                              |   Latest | YoY Chg       | Date       |
|-------------------------------------|----------|---------------|------------|
| Ocean Freight PPI (PCU483111483111) |   587.67 | (+45.92% YoY) | 2026-11-01 |
| US Customs Duties (B235RC1Q027SBEA) |   275.3  | (-17.51% YoY) | 2026-07-01 |
