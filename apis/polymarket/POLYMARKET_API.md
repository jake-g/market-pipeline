# Polymarket API Integration Guide

> **Created Date:** `2026-12-03`
> **Source:** Pipeline integration in `political_fetcher.py`
> **Tags:** #type/guide #topic/finance

**Polymarket** provides free, keyless read-only REST APIs for prediction-market event discovery, live implied probabilities, trading volume, and historical price series. `political_fetcher.py` combines two public Polymarket services:

* **Gamma API (`gamma-api.polymarket.com`):** Event metadata, market search, current outcome prices, trading volumes, and CLOB token identifiers.
* **CLOB API (`clob.polymarket.com`):** Historical time-series probability data (`prices-history`) used for `--backfill` runs.

---

## 1. Authentication and Access Setup

* **No API Key Required:** Read-only market discovery (`Gamma`) and historical probability queries (`CLOB prices-history`) are completely free and keyless.
* **User-Agent Header:** Pass `config.HTTP_USER_AGENT` on requests and cache responses locally (`cache/political/*.joblib`, controlled by `config.CACHE_EXPIRY_POLITICAL`).
* **Tracked Markets:** Configured declaratively in `config.POLITICAL_MARKETS` (each entry maps a `key`, `category`, and `slug_or_query`).

---

## 2. Limits, Usage, and Parsing Notes

* **JSON-Encoded String Arrays:** Several Gamma fields (`outcomePrices`, `clobTokenIds`, `outcomes`) are returned as **JSON-encoded strings inside JSON** and must be passed through `json.loads()` before indexing.
* **Multi-Outcome Events:** Events such as primary nominees or multi-date markets can contain dozens of sub-markets. `political_fetcher.py` filters out already-resolved sub-markets whenever open ones exist and caps emitted outcomes to the top `MAX_OUTCOMES` (`6`) sorted by probability and volume.
* **UTC vs. Local Day Bucketing:** CLOB `prices-history` returns ascending `{t, p}` points (`t` = Unix epoch seconds, `p` = probability in `[0, 1]`). `parse_price_history()` collapses intraday samples to the final observation per day.
* **US Trading Restrictions:** Read-only public market data is accessible for research/analysis; order placement endpoints require authenticated wallet signing and are not used by `market-pipeline`.

---

## 3. Core Endpoints Quick Reference

| Service | Endpoint | Key Parameters | Purpose |
| :--- | :--- | :--- | :--- |
| Gamma | `GET https://gamma-api.polymarket.com/events` | `slug=<event-slug>` | Resolve a configured event directly by exact slug. |
| Gamma | `GET https://gamma-api.polymarket.com/public-search` | `q=<query>`, `limit_per_type=5`, `events_status=active` | Fallback search when a slug changes or a keyword query is configured (picks highest-volume open event). |
| CLOB | `GET https://clob.polymarket.com/prices-history` | `market=<yes_clob_token_id>`, `interval=max`, `fidelity=1440` | Fetch daily (`1440` min) historical implied probability series for `--backfill`. |

### Key Gamma Response Fields
* `event.title`, `event.slug`, `event.volume`, `event.closed`
* `event.markets[]`:
  * `id`, `question`, `groupItemTitle`, `closed`
  * `outcomePrices` (JSON string, e.g. `'["0.62", "0.38"]'`)
  * `outcomes` (JSON string, e.g. `'["Yes", "No"]'`)
  * `clobTokenIds` (JSON string of token IDs matching `outcomes` index)
  * `volumeNum` / `volume` (total USD traded volume)

---

## 4. Quick Start Example (Python)

```python
import json
import requests

# 1. Resolve an active Polymarket event by slug
event_resp = requests.get(
    "https://gamma-api.polymarket.com/events",
    params={"slug": "fed-decision-in-december"},
    timeout=20,
)
event_resp.raise_for_status()
events = event_resp.json()

if events:
  market = events[0]["markets"][0]
  outcomes = json.loads(market["outcomes"])
  prices = [float(p) for p in json.loads(market["outcomePrices"])]
  tokens = json.loads(market["clobTokenIds"])
  yes_idx = outcomes.index("Yes") if "Yes" in outcomes else 0
  print(market["question"], f"Yes={prices[yes_idx]:.2%}")

  # 2. Fetch daily historical probability from CLOB
  hist_resp = requests.get(
      "https://clob.polymarket.com/prices-history",
      params={"market": tokens[yes_idx], "interval": "max", "fidelity": 1440},
      timeout=20,
  )
  hist_resp.raise_for_status()
  for point in hist_resp.json().get("history", [])[-3:]:
    print(point["t"], point["p"])
```
