#!/bin/bash
# Portfolio Automation Pipeline (Yahoo external accounts + live Schwab overlay)

set -e
set -o pipefail  # Crucial to fail if internal python fails

# Required on macOS for Homebrew-installed tools like Graphviz (dot)
export PATH="$PATH:/opt/homebrew/bin"

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$DIR/../" # Move to project root

LOG_DIR="logs"
mkdir -p "$LOG_DIR"

# Ensure Environment is securely configured
source ./run_env_setup.sh

OFFLINE=false
[[ " $* " == *" --offline "* ]] && OFFLINE=true

echo "Fetching Yahoo Portfolios (external accounts)"
if [[ "$OFFLINE" == true ]]; then
    python3 -m portfolios.yahoo_portfolio_fetcher --local-json portfolios/portfolio.json 2>&1 | tee "$LOG_DIR/yahoo_portfolio_fetcher.log"
else
    if ! python3 -m portfolios.yahoo_portfolio_fetcher --no-prompt 2>&1 | tee "$LOG_DIR/yahoo_portfolio_fetcher.log"; then
        echo "WARNING: Live Yahoo fetch failed; falling back to cached portfolios/portfolio.json" >&2
        if [[ -f "portfolios/portfolio.json" ]]; then
            python3 -m portfolios.yahoo_portfolio_fetcher --local-json portfolios/portfolio.json 2>&1 | tee -a "$LOG_DIR/yahoo_portfolio_fetcher.log"
        fi
    fi
fi

if [[ -f "portfolios/.schwab_tokens.json" ]]; then
    echo "Overlaying Charles Schwab Portfolios (--merge-summary)"
    if [[ "$OFFLINE" == true ]]; then
        python3 -m portfolios.schwab_portfolio_fetcher --local-json portfolios/schwab_portfolio.json --merge-summary 2>&1 | tee "$LOG_DIR/schwab_portfolio_fetcher.log"
    else
        python3 -m portfolios.schwab_portfolio_fetcher --merge-summary 2>&1 | tee "$LOG_DIR/schwab_portfolio_fetcher.log"
    fi
fi

echo "Processing Portfolios (Metrics Engine + ETF Look-Through)"
if [[ "$OFFLINE" == true ]]; then
    python3 -m portfolios.portfolio_processor --offline 2>&1 | tee "$LOG_DIR/portfolio_processor.log"
else
    python3 -m portfolios.portfolio_processor 2>&1 | tee "$LOG_DIR/portfolio_processor.log"
fi

echo "Generating Comprehensive Markdown Report"
python3 reports/generate_portfolio_report.py 2>&1 | tee "$LOG_DIR/generate_portfolio_report.log"
