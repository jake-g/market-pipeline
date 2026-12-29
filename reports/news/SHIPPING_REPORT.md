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
| Bab_el_Mandeb |        26 |               0.37 |
| Suez_Canal    |        32 |               0.46 |
| Panama_Canal  |        31 |               0.86 |
| Malacca       |       234 |               1.06 |
| Taiwan_Strait |       272 |               1.24 |

Data as of 2026-12-27

## Major Port Calls (7-day avg vs prior 4 weeks)
| Port                   | Country                  | Last Date   |   7d Avg Calls |   4w Avg Calls | Δ%     |   Container 7d |   Tanker 7d |
|------------------------|--------------------------|-------------|----------------|----------------|--------|----------------|-------------|
| Singapore              | Singapore                | 2026-12-25  |          109.7 |          112.1 | -2.1%  |           33.9 |        67   |
| Rotterdam              | The Netherlands          | 2026-12-25  |           71.1 |           81.3 | -12.5% |           13   |        40.3 |
| Shanghai               | China                    | 2026-12-25  |           66   |           76.5 | -13.8% |           27.1 |        13.1 |
| Antwerp                | Belgium                  | 2026-12-25  |           49.6 |           53.6 | -7.5%  |           10.4 |        28.1 |
| Busan                  | Korea                    | 2026-12-25  |           47.1 |           45.2 | +4.3%  |           26.6 |         8.9 |
| Ningbo                 | China                    | 2026-12-25  |           39.7 |           48.8 | -18.7% |           25.9 |         7.3 |
| Kaohsiung              | Taiwan Province of China | 2026-12-25  |           22.1 |           27.4 | -19.2% |           14.4 |         2   |
| Houston (US-TX)        | United States            | 2026-12-25  |           20.1 |           19   | +5.8%  |            2.7 |        13.3 |
| Hamburg                | Germany                  | 2026-12-25  |           14   |           15.9 | -11.7% |            7.7 |         3.7 |
| Los Angeles-Long Beach | United States            | 2026-12-25  |            8.4 |            9.9 | -14.5% |            5   |         2   |
| Jebel Ali              | United Arab Emirates     | 2026-12-25  |            4.9 |            4.6 | +5.4%  |            1.7 |         0.9 |

Source: IMF PortWatch `Daily_Ports_Data` (`port_calls.tsv`).

## Shipping Macro Metrics
| Metric                              |   Latest | YoY Chg       | Date       |
|-------------------------------------|----------|---------------|------------|
| Ocean Freight PPI (PCU483111483111) |   587.67 | (+45.92% YoY) | 2026-11-01 |
| US Customs Duties (B235RC1Q027SBEA) |   275.3  | (-17.51% YoY) | 2026-07-01 |
