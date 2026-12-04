# SEC EDGAR API Integration Guide

> **Created Date:** `2026-12-03`
> **Source:** Pipeline integration in `market_fetcher.py` (`sec-edgar-downloader`)
> **Tags:** #type/guide #topic/finance

The **SEC EDGAR** system provides free, keyless public access to US corporate regulatory filings. `market_fetcher.py` uses `sec-edgar-downloader` to retrieve **Form 4** XML insider trading filings, aggregate daily insider buy/sell share counts and dollar values, and save them to `market_data/tickers/<TICKER>/insider.tsv`.

---

## 1. Authentication and Fair Access Policy

* **No API Key Required:** EDGAR data is public domain and free.
* **Mandatory Custom `User-Agent`:** Under the SEC EDGAR Fair Access policy, every automated client **must** declare a descriptive `User-Agent` containing a company/app name and contact email (e.g., `Downloader(config.ALIAS, config.HTTP_USER_AGENT, sec_cache)`). Requests with default library user-agents are blocked with `HTTP 403`.
* **Rate Limit:** Maximum **10 requests per second** per IP. Exceeding this limit triggers temporary automated blocking (`HTTP 429` / `403`).

---

## 2. Pipeline Integration and Caveats

* **Filing Type Used:** Form `"4"` (`dl.get("4", query_lookup, limit=limit, download_details=True)`), parsing `full-submission.txt` XML (`<nonDerivativeTransaction>` records) into `Date`, `Shares`, `Amount`, and `BuyFlag`.
* **Ticker to CIK Overrides:** `sec-edgar-downloader` occasionally fails to map certain tickers or ADRs to SEC Central Index Keys (CIKs). `market_fetcher.py` maintains `CIK_OVERRIDES` and `SKIP_INSIDER` (skipping ETFs, macro indices, and non-US issuers that do not file Form 4).
* **Caching:** Insider metadata checks are cached under `cache/insider_meta_<TICKER>.pkl` (`config.CACHE_EXPIRY_INSIDER`) and raw downloads are staged under `cache/sec_downloads/`.

---

## 3. Quick Start Example (Python)

```python
from pathlib import Path
from sec_edgar_downloader import Downloader

dl = Downloader("MarketPipeline", "contact@example.com", Path("/tmp/sec_cache"))
dl.get("4", "AAPL", limit=5, download_details=True)
```
