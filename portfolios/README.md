# Yahoo Finance API Credentials Setup

To use the Yahoo Finance Portfolio Fetcher (`yahoo_portfolio_fetcher.py`), you need to provide authentication details from your logged-in session.

## 🚨 IP Ban Bypass (Manual JSON Import)

If your machine's IP address gets temporarily banned by Yahoo (resulting in endless `429 Too Many Requests` errors even with a valid cookie), you can manually download your portfolio data from the browser:

1. Open Chrome and navigate directly to this API URL:
   `https://query1.finance.yahoo.com/v7/finance/desktop/portfolio?formatted=true&includeBetaVersion=1&keyMetricsModules=portfolioReturns%2CdividendPayouts%2CassetAllocation%2CsectorAllocation&lang=en-US&region=US&crumb=YOUR_CRUMB_HERE`
   *(Note: You can find this full URL in the Network tab when visiting the Portfolios page).*
2. Save the raw JSON output to a file named `portfolio.json` in the `portfolios` directory.
3. Run the full pipeline wrapper in offline mode to process the localized data:
   ```bash
   ./portfolios/run_portfolio_pipeline.sh --offline
   ```

---

## Required Dependencies (`curl_cffi`)

Yahoo Finance has heavily increased bot detection by fingerprinting python's default `requests` library in the TLS handshake. You **MUST** use `curl_cffi` so the python script can perfectly impersonate Google Chrome, otherwise every request will be met with `429 Too Many Requests` errors.

```bash
pip install curl_cffi
```

## Extracting Credentials from Chrome

1. Open Google Chrome and navigate to [Yahoo Finance Portfolios](https://finance.yahoo.com/portfolios).
2. Ensure you are **logged in** to your Yahoo account.
3. Open **Developer Tools** (`Cmd+Option+I` on Mac or `F12` on Windows), or right-click anywhere on the page and select **Inspect**.
4. Go to the **Network** tab in Developer Tools.
5. In the top-left filter box, type `portfolio?`.
6. Refresh the page (`Cmd+R` or `Ctrl+R`). Look for the `portfolio?formatted=true...` request and click it.
7. Right-click that request, select **Copy**, and then select **Copy as cURL**.

## Automatic Inline Credential Recovery

If you are running the live pipeline (`./portfolios/run_portfolio_pipeline.sh` or `run_fetch.sh`) and your Yahoo Finance credentials expire, the pipeline will **NO LONGER CRASH**.

Instead, it will automatically pause and poll your macOS clipboard for exactly 60 seconds.
1. When you see the warning `🚨 Yahoo Finance credentials expired! Waiting for clipboard...`
2. Simply open Chrome, go to your Portfolios -> Network Tab, and right-click `Copy as cURL` on the `portfolio` request.
3. The script will securely detect the payload via `pbpaste`, dynamically extract the updated `Cookie` and `Crumb`, reset your clipboard, update the `.env` file, and **immediately resume the pipeline** without requiring you to restart anything!

### Manual CLI Overrides

### Finding Your `YF_USER_ID`

The Yahoo portfolio API *requires* a User ID. However, the initial `portfolio` network request often **does not** contain the User ID in its URL.

If the fetcher script fails because it cannot find your User ID automatically, you will need to find it manually:

1. Go back to your Yahoo Finance Portfolios page with Developer Tools open (Network tab).
2. Create a temporary new portfolio, rename an existing one, or delete one.
3. Look for a network request that just appeared (e.g., `update`, `importPortfolio`, or just `portfolio`).
4. Click on that request and look at the **Payload** or the **Request URL**.
5. You should see a parameter called `userId=xxxxxxxxxxxxx`.
6. Copy that value (it's usually a long string of letters and numbers).
7. Open `portfolios/.env` and update the `YF_USER_ID` field:
   ```env
   YF_USER_ID="xxxxxxxxxxxxx"
   ```

> [!WARNING]
> Keep these credentials private and **do not** commit the `.env` file to version control. The repository's gitignore should exclude `.env` files automatically, but double-check to be safe.


# Portfolio Processing & Reporting

The entire intelligence pipeline is automated, running unit validation, code formatting, parsing, quantitative enhancement, and finally exhaustively generating the Markdown view. Operations are heavily logged and cached into internal data siloes to maintain project cleanliness.

```bash
./portfolios/run_portfolio_pipeline.sh
```

**Architecture & Footprint**:
- **Logs**: Execution STDOUT and background terminal outputs are piped automatically into `logs/` at the project root via per-command `tee` hooks. Let this populate to track errors or debug missing dependencies without fighting raw console dumps.
- **TSVs**: All dynamically generated raw Yahoo CSV exports (and post-processor combined metrics files) are generated discretely inside the `portfolios/tsvs/` subset directory.
- **ETF Look-Through**: `portfolio_processor.py` automatically decomposes broad index ETFs, 401(k) collective trusts, and thematic ETFs (configured via `ETF_SSGA_PROXY_MAP` and `ETF_YFINANCE_TICKERS` in `config.py`, cached 7 days in `.cache/etf_holdings_cache.json`) into `portfolios/tsvs/_combined_lookthrough_portfolio.tsv` and `_combined_lookthrough_summary.json`. Reports can consume it directly via `load_or_compute_lookthrough()`, or you can run `venv/bin/python3 -m portfolios.portfolio_lookthrough` standalone.
- **Diff Constraints**: When fetching live Yahoo data, the code will dynamically diff your terminal responses against your cache and report raw absolute asset changes.
- **Offline Mode**: Passing `--offline` executes calculations exclusively utilizing the `portfolios/portfolio.json` snapshot payload safely avoiding `api bans`.

This generates `REPORT.md` in the current folder, embedding aggregate metrics, visualizations of asset allocation, and individual breakdowns of every processed portfolio.

---

# Portfolio Fetching Architecture

Portfolio data stays private (gitignored from public GitHub, synced only to `.private_git`), so `make portfolio` uses **Charles Schwab Hybrid Mode** automatically whenever `portfolios/.schwab_tokens.json` exists:

* **Charles Schwab Trader API** ([SCHWAB_API.md](../apis/schwab/SCHWAB_API.md), [`schwab_portfolio_fetcher.py`](schwab_portfolio_fetcher.py)): Official, free (`$0`), real-time positions and balances for authorized Schwab brokerage accounts (Individual, IRA, Schwab HSBA). Re-authorize weekly via `make schwab-auth` (7-day refresh token) and verify via `make schwab-check-auth`. Off-hours `currentDayProfitLoss` resets are automatically detected and recovered via Level 1 quotes.
* **Yahoo Finance Aggregator** (`yahoo_portfolio_fetcher.py`): Retained automatically in `make portfolio` for external non-Schwab accounts (e.g., Vanguard, Wealthfront, Coinbase, external HSAs) and corporate equity-award plans. Linking an external account inside Schwab's "External Accounts" UI uses a separate UI-only aggregator and does not expose it to `/trader/v1/accounts` (only Schwab-custodied accounts, including ACATS transfers, appear in the API).
* **Credentials and Privacy:** `portfolios/.env`, `portfolios/.schwab_tokens.json`, and `portfolios/yahoo_auth_curl.txt` are excluded from both public `.git` and `.private_git` (`make private-add`, per Schwab Section 9.2).

```bash
# Weekly Schwab OAuth login (7-day refresh token)
make schwab-auth

# Primary pipeline (Yahoo external accounts + live Schwab overlay)
make portfolio

# Offline cache mode (no live network fetches)
make portfolio-offline
```

*(For manual one-off runs, invoke `venv/bin/python3 -m portfolios.yahoo_portfolio_fetcher` or `venv/bin/python3 -m portfolios.schwab_portfolio_fetcher --prune-stale` directly.)*
