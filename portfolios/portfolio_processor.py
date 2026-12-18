import argparse
import glob
import logging
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, Iterable, List, Optional

import numpy as np
import pandas as pd

# Add the project root to sys.path so 'config' can be resolved
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
  sys.path.insert(0, PROJECT_ROOT)

import config
from portfolios.portfolio_lookthrough import export_lookthrough_portfolio
from reports.report_utils import enrich_portfolio_df

logger = logging.getLogger(__name__)

DATA_DIR = os.path.join(PROJECT_ROOT, "market_data")
TICKERS_DIR = os.path.join(DATA_DIR, "tickers")
if not os.path.isdir(TICKERS_DIR):
  logger.warning("Tickers dir missing (%s); technical enrichment disabled.",
                 TICKERS_DIR)


def process_portfolio(tsv_path: str) -> pd.DataFrame:
  """
    Loads a static portfolio TSV, computes live market technicals for each asset,
    and returns a fully enriched DataFrame containing momentum and weights.
    """
  logger.info(f"Processing Portfolio: {tsv_path}")
  if os.path.exists(tsv_path):
    age_days = (time.time() - os.path.getmtime(tsv_path)) / 86400
    if age_days > config.MAX_PORTFOLIO_AGE_DAYS:
      logger.error(
          f"Portfolio file {tsv_path} is stale: {age_days:.1f} days old (Max is {config.MAX_PORTFOLIO_AGE_DAYS} days). failing standalone stand."
      )
      raise ValueError(
          f"Stale portfolio data File exceeds {config.MAX_PORTFOLIO_AGE_DAYS} days filter limit threshold triggering crash."
      )

  try:
    portfolio_df = pd.read_csv(tsv_path, sep='\t')
  except FileNotFoundError:
    logger.error(f"Portfolio file not found: {tsv_path}")
    return pd.DataFrame()

  if portfolio_df.empty:
    return portfolio_df

  # Safety: Infer missing basic accounting columns if Vanguard export drops them
  if 'Cost_Basis' not in portfolio_df.columns:
    if 'Unrealized_PnL_Net' in portfolio_df.columns:
      portfolio_df['Cost_Basis'] = portfolio_df['Current_Value'] - portfolio_df[
          'Unrealized_PnL_Net']
    else:
      portfolio_df['Cost_Basis'] = portfolio_df['Current_Value']  # Assume 0 PnL

  if 'Name' not in portfolio_df.columns:
    portfolio_df['Name'] = portfolio_df['Ticker']

  portfolio_df['Unrealized_PnL_Net'] = portfolio_df[
      'Current_Value'] - portfolio_df['Cost_Basis']
  portfolio_df['Unrealized_PnL_Pct'] = (
      portfolio_df['Unrealized_PnL_Net'] /
      portfolio_df['Cost_Basis'].replace(0, 1)) * 100
  portfolio_df['Custom_Current_Price'] = portfolio_df[
      'Current_Value'] / portfolio_df['Quantity']

  # Total account value for weighting
  total_val = portfolio_df['Current_Value'].sum()

  full_df = enrich_portfolio_df(portfolio_df, DATA_DIR)

  # Resolve pricing columns (enrich_portfolio_df auto-resolves x/y collisions)
  if 'Current_Price' in full_df.columns:
    full_df['Current_Price'] = full_df['Current_Price'].fillna(
        full_df['Custom_Current_Price'])
  else:
    full_df['Current_Price'] = full_df['Custom_Current_Price']

  # Add Portfolio Allocation Weight
  full_df['Portfolio_Weight_Pct'] = (full_df['Current_Value'] / total_val) * 100

  # Add Dynamic Sell Indicators & Time Horizons based on technicals
  horizons = []
  strategies = []
  for _, row in full_df.iterrows():
    if row.get('Ticker') == 'CASH':
      horizons.append("Liquid Reserve")
      strategies.append("Hold for rotational deployment")
      continue

    rsi = row.get('RSI')
    dist_200 = row.get('Dist_to_200MA', 0)
    pnl = row.get('Unrealized_PnL_Pct', 0)

    if pd.notna(rsi) and pd.notna(dist_200) and rsi > 70 and dist_200 > 30:
      horizons.append("Short-Term Trim")
      strategies.append(
          "Trim 15-20% on next gap up; trailing 5% stop to protect profit")
    elif pd.notna(pnl) and pnl < -30:
      horizons.append("Long-Term Hold / Tax Loss")
      strategies.append(
          "Harvest tactical tax loss on rally, or hold for multi-year narrative"
      )
    elif pd.notna(dist_200) and dist_200 < -10:
      horizons.append("Mid-to-Long Hold")
      strategies.append(
          "Accumulate lightly on weakness; Cut entirely if weekly confirms breakdown"
      )
    elif pd.notna(rsi) and rsi < 40:
      horizons.append("Short-Term Accumulate")
      strategies.append(
          "Wait for RSI > 50 momentum shift to add; exit if relative lows fail")
    else:
      horizons.append("Long-Term Core")
      strategies.append(
          "Maintain core weighting; look to trim ~10% if RSI extends > 80")

  full_df['Time_Horizon'] = horizons
  full_df['Exit_Strategy'] = strategies

  # Round float columns to 2 decimals (or 4 for Quantity) to clean up TSV
  float_cols = full_df.select_dtypes(include=['float64', 'float32']).columns
  for col in float_cols:
    if col == 'Quantity':
      full_df[col] = full_df[col].round(4)
    else:
      full_df[col] = full_df[col].round(2)

  return full_df


def export_watchlist_csv(
    tickers: Iterable[str],
    output_path: Path,
) -> Path:
  """Writes uppercase ticker symbols (one per line, no header) to a CSV.

  Args:
    tickers: Ordered iterable of ticker symbols to write.
    output_path: Destination CSV path for thinkorswim watchlist import.

  Returns:
    Path to the written CSV file.
  """
  seen = set()
  cleaned: List[str] = []
  for raw in tickers:
    sym = str(raw).strip().upper()
    if sym and sym != "CASH" and sym not in seen:
      seen.add(sym)
      cleaned.append(sym)
  output_path.parent.mkdir(parents=True, exist_ok=True)
  output_path.write_text("\n".join(cleaned) + "\n", encoding="utf-8")
  logger.info("Exported %d watchlist tickers to %s", len(cleaned), output_path)
  return output_path


def export_watchlists(
    df: pd.DataFrame,
    watchlists_dir: Path,
    top_n: Optional[int] = None,
) -> Dict[str, Path]:
  """Exports config-driven thinkorswim watchlists from an active portfolio.

  Uses ``config.py`` classifications (``ETF_SSGA_PROXY_MAP``,
  ``BROAD_INDEX_SSGA_PROXIES``, ``ETF_YFINANCE_TICKERS``, ``SECTORS``,
  ``CASH_LIKE_TICKERS``, ``EXTRA_FIXED_INCOME_TICKERS``, and
  ``CRYPTO_COMMODITY_TICKERS``) to split active holdings into:
    - ``combined_active.csv``: All unique non-CASH active tickers (A-Z).
    - ``core_indexes.csv``: Top ``top_n`` broad/core index ETFs by weight.
    - ``top_stocks.csv``: Top ``top_n`` individual company stocks by weight.
    - ``sectors.csv``: All sector and thematic ETFs by weight.

  Args:
    df: Enriched active portfolio DataFrame with ``Ticker`` and weight columns.
    watchlists_dir: Output directory for generated CSV files.
    top_n: Max tickers for ranked watchlists (defaults to
      ``config.WATCHLIST_TOP_N``).

  Returns:
    Mapping of watchlist name to written CSV ``Path``.
  """
  limit = config.WATCHLIST_TOP_N if top_n is None else top_n
  weight_col = ("Portfolio_Weight_Pct"
                if "Portfolio_Weight_Pct" in df.columns else "Current_Value")
  ranked = df.copy()
  ranked["_ticker_norm"] = ranked["Ticker"].astype(str).str.strip().str.upper()
  ranked = ranked[~ranked["_ticker_norm"].isin(["", "CASH", "NAN"])]
  if weight_col in ranked.columns:
    ranked = ranked.sort_values(by=weight_col, ascending=False)

  fixed_income_cash = (set(config.CASH_LIKE_TICKERS) |
                       set(config.SECTORS.get("Fixed Income & Preferred", ())) |
                       set(config.EXTRA_FIXED_INCOME_TICKERS))
  crypto_commodity = set(config.CRYPTO_COMMODITY_TICKERS)
  mutual_funds = set(config.SECTORS.get("Mutual Funds", ()))
  broad_market_sector = set(config.SECTORS.get("Broad Market & Intl ETFs", ()))
  broad_index_proxies = set(config.BROAD_INDEX_SSGA_PROXIES)
  ssga_proxy_map = config.ETF_SSGA_PROXY_MAP
  yfinance_etfs = set(config.ETF_YFINANCE_TICKERS)

  core_indexes: List[str] = []
  sector_etfs: List[str] = []
  top_stocks: List[str] = []
  all_active: List[str] = []

  for sym in ranked["_ticker_norm"].tolist():
    if sym in all_active:
      continue
    all_active.append(sym)

    ssga_proxy = ssga_proxy_map.get(sym)
    is_sector_ssga = (ssga_proxy is not None and
                      ssga_proxy not in broad_index_proxies)
    is_core_index = (ssga_proxy
                     in broad_index_proxies) or (sym in broad_market_sector and
                                                 not is_sector_ssga)
    is_sector_etf = (not is_core_index) and (is_sector_ssga or
                                             sym in yfinance_etfs)

    if is_core_index:
      core_indexes.append(sym)
    elif is_sector_etf:
      sector_etfs.append(sym)
    elif (sym not in fixed_income_cash and sym not in crypto_commodity and
          sym not in mutual_funds):
      top_stocks.append(sym)

  return {
      "combined_active":
          export_watchlist_csv(sorted(all_active),
                               watchlists_dir / "combined_active.csv"),
      "core_indexes":
          export_watchlist_csv(core_indexes[:limit],
                               watchlists_dir / "core_indexes.csv"),
      "top_stocks":
          export_watchlist_csv(top_stocks[:limit],
                               watchlists_dir / "top_stocks.csv"),
      "sectors":
          export_watchlist_csv(sector_etfs, watchlists_dir / "sectors.csv"),
  }


if __name__ == "__main__":
  parser = argparse.ArgumentParser(
      description="Enrich portfolio TSVs and export ETF look-through weights.")
  parser.add_argument(
      "--offline",
      action="store_true",
      help="Use cached ETF holdings only during look-through export.",
  )
  cli_args = parser.parse_args()

  logging.basicConfig(level=logging.INFO)
  logger.info("Starting Portfolio Batch Processor Engine...")

  portfolios_dir = os.path.dirname(os.path.abspath(__file__))
  tsvs_dir = os.path.join(portfolios_dir, "tsvs")
  logger.info(f"Scanning for portfolios in: {tsvs_dir}")
  tsv_files = glob.glob(os.path.join(tsvs_dir, "*.tsv"))
  # Only process raw portfolio TSVs and the combined active portfolio (ignore other prefixed system TSVs or examples)
  target_files = []
  for f in tsv_files:
    base_name = os.path.basename(f)
    if "example" in base_name.lower():
      continue
    if base_name.startswith("_"):
      if base_name in [
          "_combined_active_portfolio.tsv", "_combined_portfolio.tsv"
      ]:
        target_files.append(f)
    else:
      target_files.append(f)

  if not target_files:
    logger.warning("No portfolio TSVs found to process.")
    sys.exit(0)

  logger.info(f"Found {len(target_files)} portfolios to process.")

  # Extract all tickers from config
  config_tickers = set()
  for sector_tickers in config.SECTORS.values():
    config_tickers.update(sector_tickers)

  missing_tickers = set()

  for filepath in target_files:
    base_name = os.path.basename(filepath)

    logger.info(f"Running processor on: {base_name}")
    enriched_df = process_portfolio(filepath)

    if enriched_df is not None and not enriched_df.empty:
      # Overwrite the original TSV with the appended metrics columns
      enriched_df.to_csv(filepath, sep='\t', index=False)
      logger.info(f"Successfully appended metrics and saved: {base_name}")

      if base_name == "_combined_active_portfolio.tsv":
        export_watchlists(enriched_df, Path(portfolios_dir) / "watchlists")

      # Check for missing tickers in combined portfolios
      if base_name in [
          "_combined_active_portfolio.tsv", "_combined_portfolio.tsv"
      ]:
        portfolio_tickers = set(enriched_df['Ticker'].dropna().unique())
        # Exclude 'CASH' as it is a special marker
        portfolio_tickers.discard('CASH')
        missing = portfolio_tickers - config_tickers
        missing_tickers.update(missing)
    else:
      logger.error(
          f"Failed to process or returned empty dataframe for: {base_name}")

  logger.info("Batch Processing Complete.")

  try:
    export_lookthrough_portfolio(
        Path(portfolios_dir),
        offline=cli_args.offline,
    )
  except Exception as exc:  # pylint: disable=broad-exception-caught
    logger.warning("ETF look-through export skipped due to error: %s", exc)

  if missing_tickers:
    logger.warning(
        "Tickers in combined portfolio not in config.py: %s",
        ", ".join(sorted(list(missing_tickers))),
    )
