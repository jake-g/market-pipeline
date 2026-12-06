# Yahoo Finance to Charles Schwab Migration Guide

> **Created Date:** `2026-12-06`
> **Source:** Live parity audit (`2026-12-06`) against Schwab Trader and Market Data Production APIs
> **Tags:** #type/guide #topic/finance #topic/migration

Side-by-side comparison of **Yahoo Finance** (`yfinance` and Yahoo Portfolio API) versus the official **Charles Schwab Developer API** across tickers, metrics, portfolios, and Terms of Use constraints. See [SCHWAB_API.md](SCHWAB_API.md) for OAuth setup and CLI usage.

---

## Adopted Architecture

* **Public `market_data/` (`market_fetcher.py`):** Stays on Yahoo Finance, FRED, SEC EDGAR, Alpha Vantage, and RSS feeds. Schwab Developer Agreement Section 9.4.2 strictly prohibits redistributing `/marketdata/v1` outputs to public GitHub or GitHub Pages.
* **Private Reports and Real-Time Queries (`reports/`):** Use [`schwab_client.py`](../../schwab_client.py) (`SchwabClient.from_env()`) for official real-time Level 1 quotes, after-hours prices, and options chains with Greeks. Keep Yahoo/public feeds for spot crypto, `forwardPE`, quarterly statements, ETF expense ratios, and earnings surprises.
* **Private Portfolios (`portfolios/`):** Use `make portfolio` (Schwab Hybrid Mode). Live Schwab Trader API overlays authorized Schwab accounts via `--merge-summary`, while Yahoo covers external non-Schwab accounts and corporate equity plans.

---

## Tickers and Asset Classes

Verified live across all `config.SECTORS` asset classes (`355` tickers) using [`schwab_client.py`](../../schwab_client.py):

| Asset Class | Count | Yahoo Finance | Charles Schwab (`/marketdata/v1`) | Parity and Caveats |
| :--- | ---: | :--- | :--- | :--- |
| **US Equities** (`AAPL`, `NVDA`, `GOOG`) | 185 | 20y+ daily `Adj Close` | 20y daily (`0.000%` latest diff) | Split-adjusted only (not dividend-adjusted on older history). |
| **US-Listed ADRs** (`TSM`, `ASML`, `BABA`) | 45 | Full support | Full support (`0.000%` latest diff) | Split-adjusted only. |
| **OTC Pink ADRs** (`AMKBY`, `TCEHY`, `THLLY`, `TTDKY`) | 4 | Full support | Full support (`±0.06%–0.14%` diff) | All 4 config OTC tickers verified. |
| **ETFs** (`VTI`, `SGOV`, `BND`, `IBIT`, `GLDM`) | 97 | Full support | Full support (`0.000%` latest diff) | Dividend ETFs diverge ~3%–7% over 3–5 years vs. Yahoo `Adj Close`. |
| **Mutual and Money Market Funds** (`VTSAX`, `VIIIX`, `VMFXX`) | 13 | Full support | Full support (`0.000%` NAV diff) | Exact NAV parity on tested funds. |
| **US Indices** (`^GSPC`, `^IXIC`, `^TNX`, `^VIX`, `^DJI`, `^RUT`) | 6 | Native `^` symbols | Supported via `to_schwab_symbol()` (`$SPX`, `$COMPX`, `$VIX`, `$DJI`, `$RUT`, `$TNX * 0.1`) | `0.000%` diff once `$TNX` scales `0.1x` in [`schwab_client.py`](../../schwab_client.py). |
| **Commodity Futures** (`GC=F`, `CL=F`) | 2 | Continuous `=F` | Continuous `/GC`, `/CL` (20y daily) | Latest close within ~0.1%; older dates vary 2%–5% by roll rules. |
| **Spot Crypto** (`BTC-USD`, `ETH-USD`, `SOL-USD`) | 3 | Full support (weekends) | Unsupported (`invalidSymbols`) | Keep Yahoo (or Coinbase/CoinGecko) for spot crypto; crypto ETFs (`IBIT`) work on Schwab. |
| **FX Pairs** | 0 | Supported | Supported (`EUR/USD`) | Already sourced from FRED in `market_fetcher.py`. |

---

## Market Metrics and Terms of Use

| Data Surface | Yahoo Finance | Charles Schwab API | Replacement Verdict |
| :--- | :--- | :--- | :--- |
| **Public GitHub `market_data/`** | Unofficial scraper (rate-limited) | Prohibited by Section 9.4.2 | Blocker unless `market_data/` moves off public GitHub. |
| **Daily OHLCV (`prices.tsv`)** | Split and dividend adjusted (355/355) | Split-only (352/355, no spot crypto) | Private/local only. |
| **Real-Time and After-Hours Quotes** | Delayed scraping | Official Level 1 quotes (100/call) | Yes (strictly better for local reports). |
| **Options Chains and Greeks** | Basic chain, noisy IV | Official chains with IV and Greeks | Yes (net new local capability). |
| **Equity Fundamentals** | ~192 keys incl. `forwardPE` | 56 trailing fields; no `forwardPE` | Partial (keep Yahoo/Alpha Vantage). |
| **ETF and Fund Fundamentals** | ETF AUM, `netExpenseRatio`, `yield` | Reports multi-class trust AUM; omits `netExpenseRatio` and `yield` | No (keep Yahoo). |
| **Quarterly Financials** | Full statements + AV backfill | Not offered | No (keep Yahoo/AV/SEC EDGAR). |
| **Earnings Calendar and Surprises** | Full dates, estimates, surprises | Not offered | No (keep Yahoo). |
| **Insider Trading** | Not used (SEC EDGAR Form 4) | Not offered | Already zero Yahoo dependency. |
| **News Feeds** | Yahoo RSS and Google News RSS | Not offered | No (Google News RSS already complements). |

---

## Portfolio Coverage and Operations

| Dimension | Yahoo Finance Portfolio | Charles Schwab Trader API |
| :--- | :--- | :--- |
| **Self-Directed Schwab Accounts** (Individual, IRA, Schwab HSBA) | Yodlee-synced (lags trades/DRIPs 1–3 days) | Live and exact (`0.00%` cost-basis drift; captures fills/DRIPs immediately). |
| **Corporate Equity Awards** | Visible via Yodlee | Not exposed by `/trader/v1/accounts`. |
| **External Brokerages** (Vanguard, Wealthfront, Coinbase, external HSAs) | Aggregated via Yodlee | Never exposed; Schwab's "External Accounts" UI is separate from `/trader/v1/accounts` (only ACATS-transferred accounts appear). |
| **Auth Lifecycle** | Fragile browser cookie/crumb + `429` bans | Official OAuth 2.0 (auto-refresh 30m token; weekly `make schwab-auth`). |
| **Off-Hours Quirks** | Occasional stale sync | Weekend `currentDayProfitLoss == -costBasis` reset auto-recovered via Level 1 quotes. |
| **Extra Capabilities** | Read-only snapshot | `/transactions` history and order placement (when enabled on portal app). |

```bash
# Verify OAuth token TTL and visible Schwab accounts
make schwab-check-auth

# Run portfolio pipeline (Yahoo external accounts + live Schwab overlay)
make portfolio

# Optional archived parity script
venv/bin/python3 old/schwab_yahoo_parity.py --market-tickers AAPL,NVDA,VTI,^GSPC,^TNX
```
