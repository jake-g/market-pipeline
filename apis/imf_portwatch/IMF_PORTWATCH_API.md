# IMF PortWatch ArcGIS API Integration Guide

> **Created Date:** `2026-12-03`
> **Source:** Pipeline integration in `shipping_fetcher.py`
> **Tags:** #type/guide #topic/finance

**IMF PortWatch** publishes free, keyless daily maritime transit counts and port-call volume metrics via hosted ArcGIS Online FeatureServer REST endpoints. `shipping_fetcher.py` queries PortWatch as the primary source for maritime chokepoint congestion (`chokepoints.tsv`) and major global port throughput (`port_calls.tsv`), falling back to AISStream live WebSocket sampling if PortWatch is unreachable.

---

## 1. Authentication and Access Setup

* **No API Key Required:** Public ArcGIS Online FeatureServer queries are free and keyless.
* **Caching:** `shipping_fetcher.py` caches daily chokepoint snapshots for 6 hours (`portwatch_daily_YYYYMMDD`) and port-ID lookups for 30 days (`portwatch_port_ids`).

---

## 2. Quirks, Limits, and Resilience Rules

* **ArcGIS Path Casing Drift:** The hosted path segment has historically alternated between `/arcgis/` and `/ArcGIS/`. `shipping_fetcher.py` tries both (`PORTWATCH_PATHS = ("arcgis", "ArcGIS")`).
* **HTTP 200 Error Bodies:** ArcGIS REST endpoints frequently return `HTTP 200` with an `{"error": {"code": ..., "message": ...}}` JSON payload instead of a 4xx/5xx status code. Always inspect `"error" in data`.
* **Unindexed `date` Column on `Daily_Ports_Data`:** The ports table has ~4.5M rows with no index on `date`. Omit `orderByFields` (sort locally in `pandas`) and keep routine lookbacks narrow (e.g., 7-day overlap window) to prevent server timeouts.
* **Pagination:** Responses capped by `exceededTransferLimit: true` must be paged with `resultOffset` and `resultRecordCount`.
* **Native Observation Dates:** PortWatch data lags by a few days; never relabel stale observations with today's date (`purge_synthetic_rows()` removes carry-forward duplicates).

---

## 3. Core FeatureServer Layers

**Base URL Pattern:**
`https://services9.arcgis.com/weJ1QsnbMYJlCHdG/{arcgis|ArcGIS}/rest/services/{layer}/FeatureServer/0/query`

Always pass `f=json` and `returnGeometry=false`.

| Layer (`{layer}`) | Key `outFields` | Purpose |
| :--- | :--- | :--- |
| `Daily_Chokepoints_Data` | `date,portname,portid,n_total,capacity` | Daily vessel transit counts across major chokepoints (Hormuz, Bab el-Mandeb, Suez, Malacca, Panama, Gibraltar, Bosporus, Cape of Good Hope). |
| `PortWatch_ports_database` | `portid,portname,country` | Resolves port names (e.g., Los Angeles-Long Beach, Shanghai, Rotterdam) to native `portid` values. |
| `Daily_Ports_Data` | `date,portid,portname,country,portcalls,portcalls_container,portcalls_tanker,portcalls_dry_bulk,import,export` | Daily port-call volume by vessel class plus import/export tonnage estimates. |

---

## 4. Quick Start Example (Python)

```python
import requests

url = (
    "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/"
    "Daily_Chokepoints_Data/FeatureServer/0/query"
)
params = {
    "where": "date >= '2026-11-01'",
    "outFields": "date,portname,n_total,capacity",
    "orderByFields": "date DESC",
    "returnGeometry": "false",
    "resultRecordCount": "10",
    "f": "json",
}
resp = requests.get(url, params=params, timeout=30)
resp.raise_for_status()
payload = resp.json()
if "error" in payload:
  raise RuntimeError(payload["error"])
for feat in payload.get("features", [])[:5]:
  print(feat["attributes"])
```
