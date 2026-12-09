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
| Hormuz        |         2 |               0.03 |
| Bab_el_Mandeb |        26 |               0.37 |
| Panama_Canal  |        25 |               0.69 |
| Suez_Canal    |        49 |               0.7  |
| Malacca       |       235 |               1.07 |
| Taiwan_Strait |       246 |               1.12 |

Data as of 2026-12-06

## Major Port Calls (7-day avg vs prior 4 weeks)
| Port                   | Country                  | Last Date   |   7d Avg Calls |   4w Avg Calls | Δ%     |   Container 7d |   Tanker 7d |
|------------------------|--------------------------|-------------|----------------|----------------|--------|----------------|-------------|
| Singapore              | Singapore                | 2026-12-04  |          110.4 |          115.7 | -4.5%  |           32.3 |        68   |
| Rotterdam              | The Netherlands          | 2026-12-04  |           81.4 |           80.6 | +1.1%  |           17.7 |        42.6 |
| Shanghai               | China                    | 2026-12-04  |           75.3 |           79.9 | -5.7%  |           29.7 |        15   |
| Antwerp                | Belgium                  | 2026-12-04  |           50.3 |           56.3 | -10.7% |           11.7 |        29.3 |
| Ningbo                 | China                    | 2026-12-04  |           50.3 |           49.2 | +2.3%  |           31   |        11.9 |
| Busan                  | Korea                    | 2026-12-04  |           46.4 |           46   | +1.0%  |           28   |         6.7 |
| Kaohsiung              | Taiwan Province of China | 2026-12-04  |           29   |           28.2 | +2.7%  |           17.9 |         4.1 |
| Houston (US-TX)        | United States            | 2026-12-04  |           20.1 |           20.4 | -1.1%  |            2.6 |        13.3 |
| Hamburg                | Germany                  | 2026-12-04  |           16.3 |           16.4 | -0.9%  |            8.7 |         4.4 |
| Los Angeles-Long Beach | United States            | 2026-12-04  |            8.9 |            9.8 | -9.5%  |            4.9 |         2   |
| Jebel Ali              | United Arab Emirates     | 2026-12-04  |            4.1 |            4.9 | -15.9% |            2   |         0.7 |

Source: IMF PortWatch `Daily_Ports_Data` (`port_calls.tsv`).

## Shipping Macro Metrics
| Metric                              |   Latest | YoY Chg       | Date       |
|-------------------------------------|----------|---------------|------------|
| Ocean Freight PPI (PCU483111483111) |   572.97 | (+36.20% YoY) | 2026-10-01 |
| US Customs Duties (B235RC1Q027SBEA) |   275.3  | (-17.51% YoY) | 2026-07-01 |
