# Charles Schwab Trader and Market Data API Guide

> **Created Date:** `2026-12-03`
> **Source:** Official Charles Schwab Developer Portal (`developer.schwab.com`) and Schwab Trader API Developer Program Agreement (May 2023)
> **Tags:** #type/guide #topic/finance

The **Charles Schwab Developer API** provides official, authenticated REST access to Schwab brokerage accounts, real-time positions, balances, and US market data. Within `market-pipeline`, it serves two roles:

* **Portfolio Ingestion (`Accounts and Trading Production`):** Replaces Yahoo Finance's Yodlee-backed web endpoint (`portfolios/yahoo_portfolio_fetcher.py`) via `portfolios/schwab_portfolio_fetcher.py`, eliminating Yodlee sync lag, TLS fingerprinting (`curl_cffi`), and `429` IP bans.
* **Market Data Alternative (`Market Data Production`):** Provides official Level 1 quotes, OHLCV price history, options chains, and instrument fundamentals for **private/local** analysis and fallback pricing (subject to strict non-redistribution rules below).

---

## 1. Developer Portal Registration and App Setup

All requests require OAuth 2.0 credentials from the [Charles Schwab Developer Portal](https://developer.schwab.com/). Your Developer Portal login is **separate** from your retail Schwab brokerage login.

1. **Create a Developer Account:** Register at `https://developer.schwab.com/` with an email address and phone number for 2FA.
2. **Request Individual Access:** Under your profile and API Products, request the **Individual Developer** role and subscribe to:
   * **Accounts and Trading Production** (account balances, positions, transactions, orders)
   * **Market Data Production** (quotes, price history, option chains, instruments, market hours)
   * *Wait time:* Initial product access and new app reviews sit in `Pending - Request Access` / `Approved - Pending` until manual review clears them to **`Ready For Use`** (typically **1 to 3 business days**, occasionally up to 5 business days; contact `traderapi@schwab.com` if delayed longer).
3. **Create an Application:**
   * Select both production API products.
   * Set the **Callback URL** to:
     ```text
     https://127.0.0.1:8182
     ```
   * **Callback URL Warning:** Schwab enforces exact character-for-character matching on `redirect_uri`. Editing the Callback URL after approval triggers a new manual review cycle that temporarily pauses API access.
4. **Configure Environment Variables:** Once status changes to `Ready For Use`, copy your **App Key** (`SCHWAB_CLIENT_ID`) and **App Secret** (`SCHWAB_CLIENT_SECRET`) into gitignored `portfolios/.env` (see `portfolios/.env.example`):
   ```env
   SCHWAB_CLIENT_ID="YOUR_APP_KEY"
   SCHWAB_CLIENT_SECRET="YOUR_APP_SECRET"
   SCHWAB_REDIRECT_URI="https://127.0.0.1:8182"
   SCHWAB_TOKEN_PATH="portfolios/.schwab_tokens.json"
   SCHWAB_ACCOUNT_NAMES='{"0001": "Charles Schwab : INDIVIDUAL -0001", "0002": "Charles Schwab : ROTH_IRA -0002"}'
   ```

---

## 2. Limits, Usage, and Terms of Use

Summary of the **Schwab Trader API Developer Program Agreement (May 2023)** governing `developer.schwab.com` access:

### Pricing and Revocability (Sections 1, 4, 6.6, 21)
* **Cost ($0 Today):** The API and Resources are currently provided free of charge to approved developers, though Schwab reserves the right to charge fees or modify/discontinue APIs at its sole discretion.
* **Revocable License:** Schwab grants a limited, non-exclusive, non-transferable, revocable license to develop, test, and use Applications and may suspend or terminate access at any time without notice.
* **Unrelated to Retail Subscriptions:** The `$5/month` Schwab Subscription Program (WSJ/options/wire perks) is a completely separate retail brokerage product and is not required for API access.

### Individual vs. Commercial Distribution (Sections 2, 6.2, 7)
* **Personal Use Only on Individual Accounts:** Individual Developer accounts are for personal, self-directed tools. Distributing an application to third parties (even for free) classifies it as a **Commercial Application**, which requires a **Company Profile**, additional approval, and mandatory End User Agreements.

### Rate Limits and Throttles (Sections 6.7, 6.8)
* Per-minute API request **Throttles** are enforced at the Application and/or brokerage account level and may change without notice.
* Implement local disk caching (`portfolios/schwab_portfolio.json`) to avoid unnecessary calls.

### Strict Prohibitions (Sections 5, 8.3, 8.4, 13)
* Do not scrape, crawl, or access Schwab Platforms outside the official APIs (Section 5(u)–(v)).
* Do not systematically copy or mirror another trader's orders across users (Section 5(x)).
* Do not reverse engineer, circumvent security/credentials, overburden Schwab systems, or share API access with third parties (Section 5(a)–(s)).
* Do not use Schwab trademarks, logos, or branding in ways that imply Schwab endorsement or affiliation without written approval (Section 8.3–8.4).
* Do not perform broker-dealer activities, solicit users to open Schwab accounts (including linking to Schwab's account-open page on a public site), or place discretionary/automated orders on behalf of other users; the end user must determine order parameters (Section 13, 13.1, 13.2).

### Credentials, Account Data, and Public-Repo Market Data Rule (Sections 9.2, 9.4, 11, 12)
* **API Keys Are Confidential Information:** Treat `SCHWAB_CLIENT_ID`, `SCHWAB_CLIENT_SECRET`, and `.schwab_tokens.json` as Schwab Confidential Information. Never share them or commit them to version control; notify `traderapi@schwab.com` immediately if compromised.
* **OAuth Tokens Only:** Never store Schwab brokerage passwords, PINs, or security question answers; store **only** Schwab-issued OAuth tokens (Section 9.4.1).
* **Account Data Privacy:** Use Account Data strictly for the authorized account owner; never disclose it to third parties (Section 9.4.1).
* **Third-Party Market Data Non-Redistribution (Section 9.4.2 — CRITICAL):** Market data returned by `Market Data Production` (`/marketdata/v1`) is personal to the entitled end user and **may not be sold, shared, or redistributed**.
  * *Pipeline rule:* Use Schwab Market Data for **private/local** quotes, intraday checks, and local portfolio enrichment only. **Never commit or push raw Schwab market data into public GitHub `market_data/`** (keep public repository price history sourced from public feeds).

### Recordkeeping, Audits, Liability, and Notices (Sections 6.4, 10, 17, 19, 22)
* **18-Month Recordkeeping:** Retain the most recent **18 months** of API participation/usage records and logs; Schwab reserves audit rights during the term plus 3 years and free inspection access for compliance testing (Sections 6.4, 10).
* **Disclaimers and Liability Cap:** Resources are provided **AS-IS** with no uptime or accuracy warranty; Schwab's maximum cumulative liability is capped at **`$1,000`** (Sections 17, 19).
* **Governing Law and Contact:** Governed by **Texas law** with a 1-year claim filing limit (Section 22.7). Official developer notices go to `traderapi@schwab.com` (Section 22.1).

---

## 3. OAuth 2.0 Lifecycle and 7-Day Refresh Rule

* **Authorization URL:** `https://api.schwabapi.com/v1/oauth/authorize`
* **Token Endpoint:** `POST https://api.schwabapi.com/v1/oauth/token` with HTTP Basic header `Basic base64(SCHWAB_CLIENT_ID:SCHWAB_CLIENT_SECRET)` and form-encoded body.
* **Access Token (30 minutes):** Refreshed automatically via `grant_type=refresh_token` whenever `< 60` seconds remain.
* **Refresh Token (7 days hard limit):** Strictly expires **7 days** after the interactive browser MFA login. Refreshing the access token does **not** extend the 7-day clock; a human must re-run `--auth` weekly.
* **Adding New Accounts Later:** Schwab's OAuth Consent and Grant screen lets you choose which brokerage accounts your app can view. After opening a new account (such as a new Roth IRA), re-run `--auth` and check the new account box so it appears in `/trader/v1/accounts`.

---

## 4. Core Endpoints Quick Reference

### Accounts and Trading Production
**Base URL:** `https://api.schwabapi.com/trader/v1`

| Endpoint | Description |
| :--- | :--- |
| `GET /accounts/accountNumbers` | Maps plain `accountNumber` values to encrypted `hashValue` identifiers (used by `--check-auth`). |
| `GET /accounts?fields=positions` | Returns all authorized `securitiesAccount` objects with `currentBalances` and `positions[]`. |
| `GET /accounts/{accountHash}?fields=positions` | Fetches balances and positions for a single account hash. |
| `GET /accounts/{accountHash}/transactions` | Retrieves historical fills, dividends, and transfers for a date window. |

### Market Data Production (Local / Private Use Only)
**Base URL:** `https://api.schwabapi.com/marketdata/v1`

| Endpoint | Description |
| :--- | :--- |
| `GET /quotes?symbols=AAPL,VTI` | Batch real-time (Level 1) quotes and daily change stats. |
| `GET /pricehistory?symbol=AAPL&periodType=year&frequencyType=daily` | Historical OHLCV candles (daily or intraday) for private/local pricing fallback. |
| `GET /chains?symbol=AAPL` | Full options chain with Greeks, IV, and expirations. |
| `GET /instruments?symbol=AAPL&projection=fundamental` | Security metadata and fundamental ratios. |
| `GET /markets?markets=equity,option` | US market trading session hours and holiday schedule. |

### Schwab JSON to Pipeline TSV Mapping

`portfolios/schwab_portfolio_fetcher.py` emits the exact 9-column TSV schema expected by `portfolios/portfolio_processor.py` and `reports/generate_portfolio_report.py`:

| Pipeline TSV Column | Schwab JSON Field (`securitiesAccount.positions[]`) | Fallback / Notes |
| :--- | :--- | :--- |
| `Ticker` | `instrument.symbol` | `"CASH"` for positive `currentBalances.cashBalance` |
| `Price` | `marketValue / abs(longQuantity - shortQuantity)` | Rounded to 2 decimals (`1.0` for `CASH`) |
| `Quantity` | `longQuantity - shortQuantity` | Net share quantity (supports fractional lots) |
| `Current_Value` | `marketValue` | `currentBalances.cashBalance` for `CASH` row |
| `Cost_Basis` | `Current_Value - Unrealized_PnL_Net` | Falls back to `abs(qty) * taxLotAverageLongPrice` (or `averageLongPrice` / `averagePrice`) |
| `Unrealized_PnL_Net` | `longOpenProfitLoss + shortOpenProfitLoss` | Falls back to `marketValue - (abs(qty) * avgPrice)` when omitted |
| `Unrealized_PnL_Pct` | `(Unrealized_PnL_Net / Cost_Basis) * 100` | `0.0` when `Cost_Basis <= 0` |
| `Day_Change_Net` | `currentDayProfitLoss` | `0.0` for `CASH` |
| `Day_Change_Pct` | `currentDayProfitLossPercentage` | Derived from `marketValue - Day_Change_Net` if absent |

---

## 5. Account Coverage and Phased Rollout

* **Fully Supported:** Self-directed Schwab Individual taxable brokerage accounts, Roth IRAs, and Traditional IRAs.
* **Verify on First Live Dump:** Employer-custodied Health Savings Brokerage Accounts (HSBA) and corporate Equity Award / Performance Plan accounts are sometimes excluded from `/trader/v1/accounts`.
* **Never Returned:** External non-Schwab institutions (employer 401(k) at another custodian, Wealthfront, Coinbase, external HSAs).
* **Cutover Modes:**
  * *Full Schwab cutover:* Run `schwab_portfolio_fetcher.py --prune-stale`.
  * *Hybrid mode (Schwab active + Yahoo external):* Run Yahoo first, then overlay live Schwab account TSVs with `--skip-summary`.

---

## 6. Quick Start Example and CLI Reference

### CLI Commands (`portfolios/schwab_portfolio_fetcher.py`)

```bash
# Offline smoke test using sanitized fixture (no credentials required)
PORTFOLIOS_DATA_DIR=/tmp/schwab_smoke \
  venv/bin/python3 -m portfolios.schwab_portfolio_fetcher \
  --local-json portfolios/schwab_portfolio_example.json

# First-time or weekly OAuth 2.0 browser authorization
venv/bin/python3 -m portfolios.schwab_portfolio_fetcher --auth

# Check 7-day refresh token remaining hours and API connectivity
venv/bin/python3 -m portfolios.schwab_portfolio_fetcher --check-auth

# Dump raw Schwab accounts JSON without modifying portfolios/tsvs/
venv/bin/python3 -m portfolios.schwab_portfolio_fetcher --dump --force

# Live fetch and export TSVs (bypasses 1-hour cache)
venv/bin/python3 -m portfolios.schwab_portfolio_fetcher --force
```

### Minimal Python Snippet (Accounts and Local Quote)

```python
import requests

ACCESS_TOKEN = "YOUR_OAUTH_BEARER_TOKEN"
HEADERS = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Accept": "application/json",
}

# 1. Fetch brokerage positions
acct_resp = requests.get(
    "https://api.schwabapi.com/trader/v1/accounts",
    headers=HEADERS,
    params={"fields": "positions"},
    timeout=30,
)
acct_resp.raise_for_status()
accounts = acct_resp.json()

# 2. Fetch private/local real-time quotes (do not redistribute publicly)
quote_resp = requests.get(
    "https://api.schwabapi.com/marketdata/v1/quotes",
    headers=HEADERS,
    params={"symbols": "VTI,VUG"},
    timeout=30,
)
quote_resp.raise_for_status()
quotes = quote_resp.json()
```
