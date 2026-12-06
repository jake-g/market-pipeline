# Yahoo Finance API Integration Guide

> **Created Date:** `2026-12-03`
> **Source:** Pipeline integrations in `market_fetcher.py` and `portfolios/yahoo_portfolio_fetcher.py`
> **Tags:** #type/guide #topic/finance

**Yahoo Finance** currently powers three distinct ingestion paths in `market-pipeline`:

1. **Public Market Data and Fundamentals (`yfinance`):** Daily OHLCV price history, quarterly/annual financial statements, earnings surprises, and valuation ratios (`market_fetcher.py`, committed to public `market_data/`).
2. **External / Non-Schwab Portfolio Positions (Desktop Portfolio API):** Authenticated session endpoint returning Yodlee-linked external brokerage positions (`portfolios/yahoo_portfolio_fetcher.py`). Self-directed Schwab brokerage accounts are overlaid live by Charles Schwab Trader API during `make portfolio`.
3. **Ticker Headline News (RSS):** Unauthenticated XML headline feed per ticker (`market_fetcher.py`).

> **Yahoo vs. Schwab Routing:** Keep public `market_data/` on Yahoo Finance and public feeds (FRED, SEC EDGAR, Alpha Vantage) per Schwab Section 9.4.2. Use [`schwab_client.py`](../../schwab_client.py) (`SchwabClient`) for private reports, real-time Level 1 quotes, options chains, and live Schwab portfolios. See [`README.md`](../../README.md#data-source-routing-and-compliance) and [`YAHOO_TO_SCHWAB_MIGRATION.md`](../schwab/YAHOO_TO_SCHWAB_MIGRATION.md).

---

## 1. Authentication and Access Setup

| Surface | Auth Required | Pipeline Module |
| :--- | :--- | :--- |
| `yfinance` (Prices, Financials, Earnings) | None (free, unofficial) | `market_fetcher.py` |
| Ticker Headline RSS | None (free, public XML) | `market_fetcher.py` |
| Desktop Portfolio JSON API | Logged-in Yahoo `Cookie`, `Crumb`, `userId`, and Chrome TLS fingerprint (`curl_cffi`) | `portfolios/yahoo_portfolio_fetcher.py` |

### Portfolio Credentials Setup
1. Log into [Yahoo Finance Portfolios](https://finance.yahoo.com/portfolios) in Chrome.
2. Open DevTools (`Network` tab), filter for `portfolio?`, refresh the page, right-click `portfolio?formatted=true...`, and select **Copy as cURL**.
3. Paste into `portfolios/yahoo_auth_curl.txt` (gitignored) and run `make yahoo-creds` (or `venv/bin/python3 -m portfolios.yahoo_portfolio_fetcher --update-creds`).
4. Credentials are saved to gitignored `portfolios/.env` (`YF_COOKIE`, `YF_CRUMB`, `YF_USER_ID`, `YF_HEADERS`). See `portfolios/README.md` for full recovery and `--offline` instructions.

---

## 2. Limits, Usage, and Operational Caveats

* **Unofficial Endpoints:** Neither `yfinance` nor the `/v7/finance/desktop/portfolio` endpoint is a formally supported public developer API; schemas and anti-bot checks can change without warning.
* **TLS Fingerprinting and `429` Rate Limits:** Standard Python `requests` triggers aggressive `HTTP 429` throttling on authenticated portfolio endpoints. `yahoo_portfolio_fetcher.py` uses `curl_cffi` with `impersonate="chrome"` and a 1-hour local cache (`config.CACHE_YAHOO_PORTFOLIO_HOURS`) to prevent IP bans.
* **Yodlee Sync Staleness:** Linked external brokerages rely on Yodlee aggregation, which frequently goes `stale` (`NEEDS_OAUTHUPDATE`) and can miss account merges or show lagged positions until manually re-linked in the Yahoo Finance web UI.
* **Disk Caching:** `market_fetcher.py` caches `prices`, `fundamentals`, `earnings`, `insider_meta`, and raw RSS payloads under `cache/` to minimize request volume and ensure fast reruns.

---

## 3. Core Endpoints and Library Calls

### A. Market Data via `yfinance` (`market_fetcher.py`)

| Call | Purpose | Output Destination |
| :--- | :--- | :--- |
| `yf.download(ticker, start=..., auto_adjust=False)` | Historical daily OHLCV prices (`Close` uses `Adj Close` with raw `Close` fallback) | `market_data/tickers/<TICKER>/prices.tsv` |
| `yf.Ticker(ticker).info` | Valuation multiples, sector, market cap, forward PE | `market_data/tickers/<TICKER>/fundamentals.tsv` |
| `yf.Ticker(ticker).quarterly_{financials,balance_sheet,cashflow}` | Quarterly financial statements (+ Alpha Vantage backfill) | `market_data/tickers/<TICKER>/financials_quarterly.tsv` |
| `yf.Ticker(ticker).get_earnings_dates(limit=160)` | Historical EPS estimates, actuals, and surprise percentages | `market_data/tickers/<TICKER>/earnings.tsv` |

*(Note: `insider_trading.tsv` is fetched exclusively from **SEC EDGAR Form 4 XML**, not Yahoo Finance.)*

### B. Authenticated Desktop Portfolio API (`portfolios/yahoo_portfolio_fetcher.py`)

| Endpoint | Key Query Parameters |
| :--- | :--- |
| `GET https://query1.finance.yahoo.com/v7/finance/desktop/portfolio` | `formatted=true`, `crumb=<YF_CRUMB>`, `userId=<YF_USER_ID>`, `lang=en-US`, `region=US`, `corsDomain=finance.yahoo.com` |

* **Key JSON Fields:** `finance.result[0].portfolios[]` containing `pfId`, `pfName`, `currentMarketValue`, `cashPosition`, `totalGain`, `dailyGain`, `linkedAccount.status.stale`, `linkedAccount.lastSynchronizedAt`, and `positions[]` (`symbol`, `quantity`, `purchasePrice`, `currentMarketValue`, `totalGain`, `dailyGain`).
* **Pipeline Behavior:** Skips zero-value accounts, prunes closed/merged account TSVs via `prune_stale_portfolio_tsvs()`, and keys sync checks by `pfId` so duplicate display names do not overwrite each other.

### C. Ticker RSS News Feed (`market_fetcher.py`)

| Endpoint | Parameters |
| :--- | :--- |
| `GET https://finance.yahoo.com/rss/headline` | `s=<TICKER>` (e.g. `s=AAPL`) |

---

## 4. Quick Start Example (Python)

```python
from curl_cffi import requests as cffi_requests
import yfinance as yf

# 1. Historical daily prices via yfinance
df = yf.download("VTI", period="1mo", auto_adjust=True, progress=False)
print(df.tail(3))

# 2. Authenticated portfolio snapshot using Chrome TLS impersonation
url = "https://query1.finance.yahoo.com/v7/finance/desktop/portfolio"
resp = cffi_requests.get(
    url,
    params={"formatted": "true", "crumb": "YOUR_CRUMB", "userId": "YOUR_UID"},
    headers={"Cookie": "YOUR_COOKIE", "Accept": "application/json"},
    impersonate="chrome",
    timeout=30,
)
resp.raise_for_status()
portfolios = resp.json()["finance"]["result"][0]["portfolios"]
```
