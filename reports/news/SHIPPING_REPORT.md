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
| Bab_el_Mandeb |        23 |               0.33 |
| Suez_Canal    |        41 |               0.59 |
| Panama_Canal  |        28 |               0.78 |
| Taiwan_Strait |       198 |               0.9  |
| Malacca       |       204 |               0.93 |

Data as of 2026-11-29

## Major Port Calls (7-day avg vs prior 4 weeks)
| Port                   | Country                  | Last Date   |   7d Avg Calls |   4w Avg Calls | Δ%     |   Container 7d |   Tanker 7d |
|------------------------|--------------------------|-------------|----------------|----------------|--------|----------------|-------------|
| Singapore              | Singapore                | 2026-11-27  |          109.9 |          117   | -6.1%  |           32.7 |        66.7 |
| Rotterdam              | The Netherlands          | 2026-11-27  |           79.7 |           79.2 | +0.6%  |           16.7 |        43.1 |
| Shanghai               | China                    | 2026-11-27  |           70.1 |           79.6 | -11.8% |           28.7 |        13.4 |
| Antwerp                | Belgium                  | 2026-11-27  |           53.3 |           55.4 | -3.7%  |           12.1 |        31.4 |
| Ningbo                 | China                    | 2026-11-27  |           51.9 |           47.7 | +8.8%  |           30.3 |        12.6 |
| Busan                  | Korea                    | 2026-11-27  |           44.7 |           46.4 | -3.7%  |           27.6 |         6.4 |
| Kaohsiung              | Taiwan Province of China | 2026-11-27  |           26.6 |           29.4 | -9.5%  |           15.7 |         3.6 |
| Houston (US-TX)        | United States            | 2026-11-27  |           18.7 |           21.6 | -13.2% |            2.4 |        12.4 |
| Hamburg                | Germany                  | 2026-11-27  |           13.9 |           16.6 | -16.7% |            7.7 |         3.4 |
| Los Angeles-Long Beach | United States            | 2026-11-27  |           10.7 |            9.9 | +7.9%  |            5.6 |         2   |
| Jebel Ali              | United Arab Emirates     | 2026-11-27  |            4.7 |            4.8 | -0.8%  |            1.7 |         0.6 |

Source: IMF PortWatch `Daily_Ports_Data` (`port_calls.tsv`).

## Shipping Macro Metrics
| Metric                              |   Latest | YoY Chg       | Date       |
|-------------------------------------|----------|---------------|------------|
| Ocean Freight PPI (PCU483111483111) |   572.97 | (+36.20% YoY) | 2026-10-01 |
| US Customs Duties (B235RC1Q027SBEA) |   275.3  | (-17.51% YoY) | 2026-07-01 |
