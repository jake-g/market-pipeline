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
| Hormuz        |         3 |               0.05 |
| Bab_el_Mandeb |        34 |               0.49 |
| Suez_Canal    |        52 |               0.74 |
| Panama_Canal  |        30 |               0.83 |
| Taiwan_Strait |       210 |               0.95 |
| Malacca       |       217 |               0.99 |

Data as of 2026-12-20

## Major Port Calls (7-day avg vs prior 4 weeks)
| Port                   | Country                  | Last Date   |   7d Avg Calls |   4w Avg Calls | Δ%     |   Container 7d |   Tanker 7d |
|------------------------|--------------------------|-------------|----------------|----------------|--------|----------------|-------------|
| Singapore              | Singapore                | 2026-12-18  |          112.1 |          113.5 | -1.2%  |           34.6 |        66   |
| Rotterdam              | The Netherlands          | 2026-12-18  |           81.3 |           80.8 | +0.6%  |           18   |        41.9 |
| Shanghai               | China                    | 2026-12-18  |           66.3 |           78.3 | -15.3% |           29.4 |        11.7 |
| Antwerp                | Belgium                  | 2026-12-18  |           56.3 |           53.6 | +5.1%  |           12.1 |        32.6 |
| Ningbo                 | China                    | 2026-12-18  |           46.9 |           49   | -4.3%  |           28.4 |        10.7 |
| Busan                  | Korea                    | 2026-12-18  |           45.6 |           45.1 | +1.0%  |           27.7 |         7.6 |
| Kaohsiung              | Taiwan Province of China | 2026-12-18  |           28.3 |           27.1 | +4.5%  |           16   |         4.3 |
| Houston (US-TX)        | United States            | 2026-12-18  |           17.1 |           19.6 | -12.7% |            2.1 |        10.9 |
| Hamburg                | Germany                  | 2026-12-18  |           16.9 |           16.2 | +4.0%  |            7.7 |         4.3 |
| Los Angeles-Long Beach | United States            | 2026-12-18  |            9   |            9.9 | -8.7%  |            5   |         2   |
| Jebel Ali              | United Arab Emirates     | 2026-12-18  |            5.6 |            4.3 | +30.0% |            2.4 |         0.6 |

Source: IMF PortWatch `Daily_Ports_Data` (`port_calls.tsv`).

## Shipping Macro Metrics
| Metric                              |   Latest | YoY Chg       | Date       |
|-------------------------------------|----------|---------------|------------|
| Ocean Freight PPI (PCU483111483111) |   587.67 | (+45.92% YoY) | 2026-11-01 |
| US Customs Duties (B235RC1Q027SBEA) |   275.3  | (-17.51% YoY) | 2026-07-01 |
