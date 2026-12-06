# 📈 Market Data Pipeline

[![View on GitHub](https://img.shields.io/badge/View_on-GitHub-181717?logo=github&style=flat)](https://github.com/jake-g/market-pipeline)
[![CI Status](https://github.com/jake-g/market-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/jake-g/market-pipeline/actions/workflows/ci.yml)
[![GitHub Pages](https://img.shields.io/badge/GitHub_Pages-deployed-success?logo=github&style=flat)](https://jake-g.github.io/market-pipeline/)
[![View Demo Dashboard](https://img.shields.io/badge/View_Demo-Dashboard-blue?style=flat)](https://jake-g.github.io/market-pipeline/)
[![Google NotebookLM](https://img.shields.io/badge/Google-NotebookLM-blue?logo=google&style=flat)](https://notebooklm.google.com/)
<!-- [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/jake-g/market-pipeline/blob/main/notebooks/market_dashboard.ipynb) -->

## Overview
Fetch market data for a list of tickers and store it in a LLM and git friendly format.

Pipeline for fetching, backfilling, and analyzing financial data (Prices, News, Fundamentals, Macro). Fetches data from Yahoo Finance, Alpha Vantage, Google News, and FRED, storing it in plaintext formats.

### Key Features
- **[Web Dashboard](https://jake-g.github.io/market-pipeline/)**: Interactive visualization of market data.
- **Git-Friendly**: Uses TSV (Tab-Separated Values) and sort-stable updates to minimize diff noise.
- **Incremental Fetching**: Only pulls new data to respect API limits and reduce runtimes. Also backfill options.
- **Comprehensive Datasets**:
  - **OHLCV Prices**: Daily history (Default: 2018+).
  - **News**: Recent aggregate (Yahoo, Google, Seeking Alpha) and historical backfill (FNSPID, 2010-2020).
  - **Fundamentals**: Key metrics (P/E, Market Cap) and Quarterly Financials.
  - **Macroeconomic Indicators**: 52 FRED Economic & Geopolitical indicators (Currencies, Energy, R&D, Demographics, Food, Spreads, US/EU/Global Economic Policy Uncertainty, St. Louis & Kansas City Financial Stress Indices, Chicago Fed Activity).
  - **Insider Trading**: SEC Form 4 extraction via `sec-edgar-downloader`.
  - **Shipping & Global Logistics**: Maritime chokepoint congestion and macro tariff policies via AISStream and FRED.
  - **Political Sentiment**: Daily prediction-market odds (Polymarket: midterm House/Senate control, Fed path, shutdown, Iran, tariffs, 2028 nominees), a 14-day presidential approval poll average (VoteHub), and a key-events calendar, rolled up into an auto-generated `POLITICAL_REPORT.md`/PDF (regime dashboard, movers, tail-risk plots) via `make reports-macro`. Keyless APIs; `make political-fetch` or `python political_fetcher.py --backfill --days 120`. See `market_data/political/README.md`.
  - **ML Sentiment**: AlphaVantage Sentiment scoring and Hybrid TextBlob fallbacks.
  - **Calculated Metrics**: Graham Intrinsic Value, EPS Growth estimates, Technicals (RSI, MACD).

---
## Data Sources

### APIs
- **[Yahoo Finance (`yfinance`)](https://pypi.org/project/yfinance/)**: Public historical OHLCV prices, fundamentals, quarterly financials, and earnings surprises stored in `market_data/`.
- **[Charles Schwab Developer API](apis/schwab/SCHWAB_API.md)**: Private portfolio ingestion (`portfolios/`, default hybrid mode via `make portfolio`) and private/local real-time Level 1 quotes, options chains, and ad-hoc report queries via [`schwab_client.py`](schwab_client.py).
- **[FRED (Federal Reserve Economic Data)](https://fred.stlouisfed.org/)**: Macroeconomic indicators (GDP, CPI, Interest Rates).
- **[SEC Edgar (`sec-edgar-downloader`)](https://pypi.org/project/sec-edgar-downloader/)**: Form 4 extraction for insider trading data.
- **[Alpha Vantage](https://www.alphavantage.co/)**: Highly enriched historical news and sentiment scoring.
- **[Benzinga / Google News]**: RSS feeds used for real-time news aggregation.
- **[AISStream](https://aisstream.io/)**: WebSocket API for real-time global maritime vessel tracking.

### Data Source Routing and Compliance
`make fetch` pushes `market_data/` to public GitHub (`origin main`), so providers follow strict public-vs-private boundaries:

| Destination | Primary Source | Compliance and Scope |
|---|---|---|
| **Public `market_data/` (`market_fetcher.py`)** | Yahoo Finance, FRED, SEC EDGAR, Alpha Vantage, Google News RSS, Polymarket, VoteHub, AISStream | Never write raw Schwab `/marketdata/v1` outputs into `market_data/` (Schwab Section 9.4.2 prohibits redistribution). |
| **Private Reports and Live Queries** (`reports/`, intraday checks, options) | Charles Schwab ([`schwab_client.py`](schwab_client.py)) | Real-time Level 1 quotes, bid/ask/mark, and option chains with Greeks. Keep Yahoo/public feeds for spot crypto (`BTC-USD`, `ETH-USD`, `SOL-USD`), `forwardPE`, quarterly financials, ETF expense ratios, and earnings surprises. |
| **Private Portfolios** (`portfolios/`, `.private_git` only) | Schwab Hybrid Mode (`make portfolio`) | Schwab Trader API covers authorized Schwab brokerage accounts; Yahoo covers external non-Schwab accounts and corporate equity plans. |

See [`apis/schwab/SCHWAB_API.md`](apis/schwab/SCHWAB_API.md) and [`apis/schwab/YAHOO_TO_SCHWAB_MIGRATION.md`](apis/schwab/YAHOO_TO_SCHWAB_MIGRATION.md) for setup, symbol mapping (`^TNX -> $TNX * 0.1`), and parity details.

### Datasets
- **FNSPID**: Financial News and Stock Price Integration Dataset
  - *Paper*: [FNSPID: A Comprehensive Financial News Dataset in Time Series](https://arxiv.org/abs/2402.06698)
  - *Authors*: Zihan Dong, Xinyu Fan, Zhiyuan Peng
  - *Source*: [HuggingFace - Zihan1004/FNSPID](https://huggingface.co/datasets/Zihan1004/FNSPID)

---

## Quick Start

This project provides a comprehensive `Makefile` to easily manage the environment, testing, formatting, and server orchestration.

### 1. Environment Setup
Set up the Python virtual environment and install all necessary dependencies:
```bash
make setup
```

> **Note**: `lxml` is required for fetching Earnings/Financials. If installation fails, ensure you have system headers `libxml2-dev` and `libxslt-dev` installed, or use a pre-built binary.

### 2. Run Tests
Validate the entire pipeline (Fetchers, Backfill, and validation):
```bash
make test
```

### 3. Fetch Data
Run the full daily update pipeline:
```bash
make fetch
```
*(This runs the production-ready `make fetch` pipeline under the hood).*

### 4. Running the Dashboard
**Local Server (Recommended for Development):**
To launch the server in the foreground:
```bash
make server
```
Or run it in the background:
```bash
make server-bg
# Check status
make server-status
# Stop the server
make server-stop
```
This runs a fast local server that auto-updates the file tree dynamically, letting you inspect private folders ignored by git.

**Static Hosting (GitHub Pages):**
The dashboard is designed to run completely statically anywhere (like GitHub pages).
When the fetch pipeline successfully finishes, it automatically generates `market_data/index.json`. The `index.html` file will load this static index.
To set this up on your repo:
1. Navigate to your repository **Settings > Pages** on GitHub.
2. Under **Build and deployment**, select **Deploy from a branch**.
3. Set the branch to `main` and the folder to `/ (root)`.
4. Click **Save**. Your site will now securely deploy natively using `index.html`.

### 7. Interactive Agentic News Pipeline (Google NotebookLM)
We orchestrate `notebooklm-py` to automatically upload market news and generated reports to Google NotebookLM, providing a free, conversational LLM interface to query your data.

**Setup Instructions:**
1. Requires Google Chrome.
2. Authenticate your local machine:
   ```bash
   source venv/bin/activate
   notebooklm login
   ```
   *(Complete Google login, wait for NotebookLM to load, then press ENTER in the terminal).*

**Features:**
*   **Daily Market Feed Aggregation (`reports/notebooklm_report.py --mode feed_upload`)**: Hooked into `make fetch`. Idempotently aggregates the top news URLs and prices into a daily plain-text sync inside the "Market Feed" project, serving as the persistent memory bank.
*   **Report Synthesis (`--mode [daily/weekly/monthly/yearly]`)**: Synthesizes the raw data inside the Market Feed project into highly actionable, table-driven Markdown reports. The engine automatically injects recent historical reports into the prompt context to ensure longitudinal awareness across timeframes.
*   **Batch Render (`--mode report_upload`)**: Smart-syncs all finalized PDFs from `reports/rendered/` to the "Market Reports" project, actively deduplicating overlapping files to keep the cloud workspace pristine.
*   **Portfolio Enhancements**: RAG overlay automatically synthesizes a tactical preamble for new active portfolios before rendering the final PDF.
*   **Automatic Source Pruning**: Automatically prunes the 10 oldest daily reports when the notebook approaches the 100-source capacity limit (threshold: 95) to prevent upload failures.
*   **Historical Reports**: Batch generate history of intelligence reports.
    ```bash
    ./reports/generate_historical_reports.sh
    ```
*   **Deep Backfilling**: `market_fetcher.py` pulls up to 40 years of earnings dates without external keys.
*   **CLI Examples**:
    ```bash
    cat ./reports/run_notebooklm_examples.sh
    ```

*(Note: Periodic re-authentication via `notebooklm login` may be required).*

---

## Local Server Deployment (DietPi/Systemd)

If you are deploying this project on a headless local server, please see the dedicated **[Local Server Deployment Guide](./deploy/README.md)** for instructions on setting up automated `systemd` cron jobs.

---

## Library

The core is governed by the `market_data` library (`market_fetcher.py` and `config.py`), providing an object-oriented interface for data fetching.

### Core Components
- **`MarketFetcher`**: Main class. Handles intelligent `joblib` caching, TSV structured output, and strict API error resilience. Generates `STATS.md` and `SCHEMA.md` audits post-run.
- **`config.py`**: Central configuration mapping for `SECTORS`, `FRED_SERIES`, and cache invalidation timelines.

### Market Data Dashboard (`index.html`)
The primary human-readable visualization UI providing fast, interactive analytics for the dataset:
- **Interactive File Explorer**: Natively navigate the `market_data` tree (auto-expands to `STATS.md` on launch).
- **Embedded Plotly**: Select any TSV, click `PLOT`, and multi-line graph all numeric columns instantly.
- **Precomputed Metadata**: File line sizes and exact row lengths are precomputed efficiently by the static server for seamless browsing.
- **Search and Pinning**: Filter TSVs via regex, and pin high-signal files via `localStorage`.

---

## Scripts

| Command | Purpose |
|---|---|
| **`make fetch`** | **Production**: Fetches daily data for all `config.py` tickers + macro. Generates static `index.json`. |
| `market_fetcher.py` | Core CLI for fetching specific combinations (e.g. `--limit-tickers`, `--news-days`). |
| **`make server`** | **Local UI**: Starts a lightweight HTTP server and statically serves the dashboard into your browser. |
| `backfill/topic_news.py` | Massively parallel historical topic extraction from Google News (2018-2025). |
| `backfill/fnspid.py` | Historical news backfill from HuggingFace (FNSPID). |
| `backfill/legacy_data.py` | Imports generic legacy TSV/CSV dumps into the unified layout. |
| **`make test`** | Orchestrates the `market_fetcher_test.py` and validation tests. |
| `./zip_project.sh` | Packages code for easy Google Colab upload. |

---

## Repository Structure

| Directory | Purpose |
|---|---|
| `apis/` | API provider reference guides and integration documentation (Markdown only). |
| `market_data/` | Public output directory for fetched TSVs, metrics, and static dashboard data. |
| `portfolios/` | Private portfolio fetchers (Schwab Hybrid + Yahoo), metrics processor, and gitignored account TSVs. |
| `reports/` | Individual markdown reports and specialized quantitative analysis scripts (prefer `SchwabClient` for private real-time quotes/options). |
| `deploy/` | Systemd service files and dedicated deployment instructions for headless operation. |
| `backfill/` | Standalone modules to retroactively repair historical news and fundamentals. |
| `scratch/` / `old/` *(gitignored)* | One-off scripts, parity validators, experiments, and archived legacy prototypes — keep tracked directories restricted to long-term code, tests, and docs. |

### Data Structure (`market_data/`)
Organized generically by **Ticker** and **Topic**. View `DATA_SCHEMA.md` for detailed column specs.

#### 1. Ticker Data (`/tickers/{TICKER}/`)
- `prices.tsv`: Daily OHLCV.
- `news.tsv`: Aggregated news (`Date, Source, Headline, Sentiment, URL, Summary`).
- `fundamentals.tsv`: Static company metrics.
- `earnings.tsv`: Dates, estimates.
- `financials_quarterly.tsv`: Balance sheet, income statement.

#### 2. Topic/Macro Data
- `topics/{TOPIC}/news.tsv`: Thematic news ("AI", "Macro").
- `macro/economic_indicators.tsv`: FRED economic indicators.

---

## Reports

The pipeline includes a dedicated `reports/` directory designed for one off analysis and highly bespoke tactical reporting:
- Explicit, manual tactical pre-open generators (e.g., `03-09_portfolio_*`) with hardcoded geopolitical decision trees and constraint modeling.
- All analysis scripts can be executed at once via `./reports/run_all_report_scripts.sh`.
- Browse the `reports/` directory to examples.

### Analysis Capabilities & Metrics
The pipeline computes several advanced metrics natively during fetching and reporting:
- **Graham Intrinsic Value & EPS Growth**: Calculates a stock's intrinsic value based on trailing EPS, estimated annualized growth via log-linear regression, and the current 10-Year Treasury Yield.
- **Discount to Intrinsic Value**: Ranks tickers by how undervalued they are compared to their Graham Value.
- **Technical Indicators**: Calculates dynamic RSI, MACD, MA Crossovers, and Distance to 200MA.
- **Options IV Crush Risk**: Analyzes historical post-earnings volatility contraction.
- **Rates & Fixed Income**: Treasury-curve snapshots, 10Y decomposition (TIPS real yield, breakeven, term premium), hikes-priced read of the front end, carry/duration/convexity shock math, a synthetic constant-maturity Treasury total-return history (1962+) for starting-yield base rates, stock-vs-bond valuation and after-tax yield helpers.

### Generalized Utilities
- `reports/report_utils.py`: A shared module containing core mathematical functions (RSI, MACD), plotting aesthetics, and automatic `privacy_mode` redaction overlays used by downstream scripts.
- `reports/portfolios/portfolio_processor.py`: Merges raw holding amounts with the newly fetched pipeline metrics and fundamental intrinsic values, producing comprehensive markdown tables.
- `reports/portfolios/run_pipeline.sh`: A master shell script that automatically orchestrates data fetching, unit testing, string formatting, and final markdown report generation.


After every standard fetch run, the system also generates generic data health reports in `market_data/`:
- **`STATS.md`**: Health check report (Root of `market_data/`).
  - Lists total count of news items.
  - **Macro Data Health**: Shows per-indicator valid row counts and date ranges.
  - **Missing Files**: Flags any missing core files or tickers with regular anomalies.
- **`SCHEMA.md`**: Snapshot of the current data schema (Root of `market_data/`).
- **`backfill_stats/FNSPID_STATS.md`**: Audit stats from the FNSPID backfill.

---

## Configuration
Edit `config.py` to modify:
- **`SECTORS`**: Groupings of tickers to fetch.
- **`NEWS_TOPICS`**: General search terms (e.g., "Geopolitics", "AI").
- **`FRED_SERIES`**: Macroeconomic indicators to track.
- **`DEFAULT_START_DATE`**: Start date for pricing data (Default: `2020-01-01`).
- **`ENABLE_ALPHA_VANTAGE`**: Master toggle for Alpha Vantage integration (Default: `True`).

---


## Development Notes

This project follows the **Google Python Style Guide** (2-space indentation, 80-character line limit, alphabetically sorted Google imports, full type hints, Google-style docstrings, and `logging` rather than `print()`). Always run Python and tooling via `venv/bin/python3` and `venv/bin/pre-commit`.

### Repository Hygiene and Secrets
- **Long-term files only in tracked dirs:** Place one-off scripts, parity tools, and prototypes in gitignored `scratch/` or `old/`.
- **Never commit credentials or personal account data:** Keep `.env`, `portfolios/.env`, `portfolios/.schwab_tokens.json`, `portfolios/yahoo_auth_curl.txt`, and raw portfolio outputs out of public `.git`, and keep credentials/tokens excluded from `.private_git` (`make private-add`, per Schwab Section 9.2). Never place personal account numbers, balances, or holdings in tracked docs.

Set up your own `.env` file with your API keys and settings (see `.env.example`).

```bash
# Fast unit tests and pre-commit checks (yapf, isort, mypy, pylint)
make test-unit
venv/bin/pre-commit run --all-files

# Full formatting and integration suite
make format
make test

# Schwab OAuth lifecycle (refresh token expires every 7 days)
make schwab-auth
make schwab-check-auth
```

Install `pre-commit` hooks locally to auto-enforce these rules before every commit:
```bash
pre-commit install
```

---

### Workflow

### Environment Configuration
Code style is strictly replicated across environments via:
1. **VS Code**: `.vscode/settings.json` enables auto-formatting on save (`Cmd+S`).
2. **Pre-Commit**: `.pre-commit-config.yaml` is the local gatekeeper for `yapf`, `isort`, `mypy`, and `pylint`.
3. **CI Pipeline**: `.github/workflows/ci.yml` runs the validation checks and test suite via `make test` on push to Gitea/GitHub to prevent validation drift.

*(Recommended VS Code Extensions: `Python`, `Pylint`, `Mypy Type Checker`, `isort`, `YAPF`)*

### Static Hosting (GitHub Pages)
The dashboard operates entirely serverless:
1. `make fetch` ends by calling `market_dashboard_server.py --build` to generate `market_data/index.json`.
2. GitHub Pages natively serves `index.html` from the `main` branch.
3. The dashboard JS dynamically fetches `market_data/index.json` on load.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
Created by [Jake Garrison (jake-g)](https://github.com/jake-g).
