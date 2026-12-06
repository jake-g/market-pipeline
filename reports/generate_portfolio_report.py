import argparse
from datetime import datetime
import glob
import logging
import os
import sys
import time
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

# Ensure Homebrew bin is on PATH for Graphviz dot executable on macOS
if "/opt/homebrew/bin" not in os.environ["PATH"]:
  os.environ["PATH"] += os.pathsep + "/opt/homebrew/bin"

# Append project root to import config
REPORTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(REPORTS_DIR, ".."))
PORTFOLIOS_DIR = os.path.join(PROJECT_ROOT, "portfolios")
if PROJECT_ROOT not in sys.path:
  sys.path.insert(0, PROJECT_ROOT)
import config
from portfolios.yahoo_portfolio_fetcher import load_env_file
from portfolios.yahoo_portfolio_fetcher import safe_portfolio_name
from reports.report_utils import build_decision_tree
from reports.report_utils import clean_md
from reports.report_utils import generate_screening_scatter
from reports.report_utils import get_intrinsic_value_metrics
from reports.report_utils import render_markdown_to_pdf

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

PLOTS_DIR = os.path.join(PORTFOLIOS_DIR, "plots")
os.makedirs(PLOTS_DIR, exist_ok=True)

env_path = os.path.join(PORTFOLIOS_DIR, ".env")
load_env_file(env_path)

env_active = os.environ.get("ACTIVE_TRADING_PORTFOLIOS", "")
if env_active:
  # Normalise to the TSV basename form (e.g. 'vanguard__individual_8479')
  # so membership tests against filenames actually match.
  ACTIVE_TRADING_PORTFOLIOS = [
      safe_portfolio_name(p) for p in env_active.split(",") if p.strip()
  ]
else:
  logger.warning(
      "ACTIVE_TRADING_PORTFOLIOS not found in .env. Falling back to empty list."
  )
  ACTIVE_TRADING_PORTFOLIOS = []


# pylint: disable=duplicate-code
def get_latest_eps_surprise(ticker: str, tickers_dir: str) -> float:
  """Retrieve the most recent EPS Surprise for a ticker."""
  eps_surprise = np.nan
  earnings_file = os.path.join(tickers_dir, ticker, "earnings.tsv")
  if os.path.exists(earnings_file):
    try:
      edf = pd.read_csv(earnings_file, sep='\t')
      edf = edf.dropna(subset=['Surprise(%)'])
      if not edf.empty:
        edf['Earnings Date'] = pd.to_datetime(edf['Earnings Date'], utc=True)
        edf = edf.sort_values(by='Earnings Date', ascending=False)
        eps_surprise = float(edf.iloc[0]['Surprise(%)'])
    except Exception:
      pass
  return eps_surprise


def map_sectors(df: pd.DataFrame) -> pd.DataFrame:
  """Maps tickers to their sector defined in config.py."""
  if df.empty or 'Ticker' not in df.columns:
    return df

  sector_map = {}
  for sector, tickers_list in config.SECTORS.items():
    for t in tickers_list:
      sector_map[t] = sector

  df['Sector'] = df['Ticker'].map(
      lambda x: sector_map.get(x, 'Other/Untracked'))
  return df


def create_pie_chart(df: pd.DataFrame,
                     label_col: str,
                     value_col: str,
                     title: str,
                     filename: str,
                     top_n: int = 15):  # pylint: disable=too-many-positional-arguments
  """Utility to generate a pie chart and save to plots dir."""
  if df.empty or df[value_col].sum() <= 0:
    return None

  df_copy = df[df[value_col] > 0].copy()
  df_copy = df_copy.sort_values(by=value_col, ascending=False)

  if len(df_copy) > top_n:
    top_holdings = df_copy.head(top_n)
    other_value = df_copy.iloc[top_n:][value_col].sum()
    other_row = pd.DataFrame([{label_col: "Other", value_col: other_value}])
    plot_df = pd.concat([top_holdings, other_row], ignore_index=True)
  else:
    plot_df = df_copy

  fig, ax = plt.subplots(figsize=(10, 8))

  # Custom autopct to only show internal percentages if > 2%
  def custom_autopct(pct):
    return f'{pct:.1f}%' if pct > 2.0 else ''

  colors = sns.color_palette("muted", len(plot_df))
  wedges, texts, autotexts = ax.pie(
      plot_df[value_col],
      labels=None,  # Remove overlapping outer labels
      autopct=custom_autopct,
      startangle=140,
      colors=colors,
      textprops={'color': "black"}  # Internal text color
  )

  # Create an external legend instead
  legend_labels = [
      f'{row[label_col]} ({row[value_col]/plot_df[value_col].sum()*100:.1f}%)'
      for _, row in plot_df.iterrows()
  ]
  ax.legend(wedges,
            legend_labels,
            title=label_col,
            loc="center left",
            bbox_to_anchor=(1, 0, 0.5, 1))

  ax.axis('equal')
  plt.title(title, pad=20)
  plt.tight_layout()
  plt.savefig(os.path.join(PLOTS_DIR, filename), bbox_inches='tight')
  plt.close()
  return f"../portfolios/plots/{filename}"


def generate_report():
  """Builds an exhaustive PORTFOLIO_REPORT.md file analyzing all portfolios, focused on active accounts."""

  # -------------------------------------------------------------
  # Render Output String
  # -------------------------------------------------------------
  report_lines = [
      "# Portfolio Tracking",
      f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n",
      "---", ""
  ]

  # Files Discovery
  # Gather ALL final processed TSV files from the tsvs/ folder
  all_tsv_files = [
      f for f in glob.glob(os.path.join(PORTFOLIOS_DIR, "tsvs", "*.tsv"))
      if not os.path.basename(f).startswith("_") and
      "example" not in os.path.basename(f).lower()
  ]
  if not all_tsv_files:
    # Fallback to standard TSVs if metrics not yet run
    all_tsv_files = [
        f for f in glob.glob(os.path.join(PORTFOLIOS_DIR, "*.tsv"))
        if "_combined" not in f and "_meta" not in f and
        f != "portfolio.json" and "example" not in os.path.basename(f).lower()
    ]

  active_files = []
  inactive_files = []
  for f in all_tsv_files:
    base = os.path.basename(f).replace(".tsv", "")
    is_active = base in ACTIVE_TRADING_PORTFOLIOS
    # Age check: hard-fail only for active accounts (they drive the AI
    # overlay); inactive accounts are informational.
    age_days = (time.time() - os.path.getmtime(f)) / 86400
    if age_days > config.MAX_PORTFOLIO_AGE_DAYS:
      msg = (f"Portfolio file {f} is stale: {age_days:.1f} days old "
             f"(Max is {config.MAX_PORTFOLIO_AGE_DAYS} days).")
      if is_active:
        logger.error(msg)
        raise ValueError(f"Stale portfolio data: {f} exceeds max age limit.")
      logger.warning(msg)

    if is_active:
      active_files.append(f)
    else:
      inactive_files.append(f)
  if ACTIVE_TRADING_PORTFOLIOS and not active_files:
    logger.error("None of ACTIVE_TRADING_PORTFOLIOS matched a TSV: %s",
                 ACTIVE_TRADING_PORTFOLIOS)

  # Compile Combined Active DataFrame
  combined_active_rows = []
  for f in active_files:
    df = pd.read_csv(f, sep='\t')
    for _, row in df.iterrows():
      combined_active_rows.append(row.to_dict())

  active_agg_df = pd.DataFrame()
  if combined_active_rows:
    raw_active_df = pd.DataFrame(combined_active_rows)
    # Aggregate logic
    active_agg_df = raw_active_df.groupby('Ticker').agg({
        'Current_Value': 'sum',
        'Quantity': 'sum',
        'Unrealized_PnL_Net': 'sum',
        'Day_Change_Net': 'sum'
    }).reset_index()
    # Derive price and percentages safely
    active_agg_df['Price'] = active_agg_df.apply(
        lambda row: round(row['Current_Value'] / row['Quantity'], 2)
        if row['Quantity'] > 0 else 0,
        axis=1)
    active_agg_df['Cost_Basis'] = active_agg_df[
        'Current_Value'] - active_agg_df['Unrealized_PnL_Net']
    active_agg_df['Unrealized_PnL_Pct'] = active_agg_df.apply(
        lambda row: round(row['Unrealized_PnL_Net'] / row['Cost_Basis'] * 100, 2
                         ) if row['Cost_Basis'] > 0 else 0,
        axis=1)
    active_agg_df['Day_Change_Pct'] = active_agg_df.apply(
        lambda row: round(
            row['Day_Change_Net'] /
            (row['Current_Value'] - row['Day_Change_Net']) * 100, 2)
        if (row['Current_Value'] - row['Day_Change_Net']) > 0 else 0,
        axis=1)
    active_agg_df = active_agg_df.sort_values(by='Current_Value',
                                              ascending=False)
    active_agg_df = map_sectors(active_agg_df)

    # Inject Intrinsic Value Metrics
    tickers_dir = os.path.join(PROJECT_ROOT, "market_data", "tickers")
    discounts = []
    eps_surprises = []
    for _, row in active_agg_df.iterrows():
      t = row['Ticker']
      metrics = get_intrinsic_value_metrics(t, tickers_dir)
      discounts.append(metrics.get("Discount_to_Intrinsic_Value_Pct", np.nan))
      eps_surprises.append(get_latest_eps_surprise(t, tickers_dir))

    active_agg_df['Discount_to_Intrinsic_Value_Pct'] = discounts
    active_agg_df['Last_EPS_Surprise_Pct'] = eps_surprises

  # 1. Active Portfolio Section
  report_lines.append("## 📈 Active Trading Portfolios\n")
  if not active_agg_df.empty:
    total_active_val = active_agg_df['Current_Value'].sum()
    total_active_day = active_agg_df['Day_Change_Net'].sum()
    report_lines.append(f"- **Active Tracked Value:** ${total_active_val:,.2f}")
    report_lines.append(
        f"- **Active Daily Change:** ${total_active_day:,.2f}\n")

    # Plots
    alloc_plot = create_pie_chart(active_agg_df, 'Ticker', 'Current_Value',
                                  "Active Portfolio Holdings",
                                  "active_allocation_pie.png")
    sector_agg = active_agg_df.groupby(
        'Sector')['Current_Value'].sum().reset_index()
    sec_plot = create_pie_chart(sector_agg, 'Sector', 'Current_Value',
                                "Active Sector Weighting",
                                "active_sector_pie.png")

    report_lines.append("### Active Visualizations\n")
    if alloc_plot:
      report_lines.append(f"![Active Holdings]({alloc_plot})")
    if sec_plot:
      report_lines.append(f"![Active Sectors]({sec_plot})")

    # Intrinsic Value Visualizations
    scatter_path = os.path.join(PLOTS_DIR, "active_intrinsic_scatter.png")
    eps_scatter_path = os.path.join(PLOTS_DIR,
                                    "active_eps_surprise_scatter.png")
    tree_path = os.path.join(PLOTS_DIR,
                             "active_value_decision_tree")  # dot appends .png

    generate_screening_scatter(active_agg_df, scatter_path)
    build_decision_tree(active_agg_df, tree_path)
    # Generate EPS Surprise Scatter if data exists
    if 'Last_EPS_Surprise_Pct' in active_agg_df.columns:
      from reports.report_utils import generate_eps_surprise_scatter
      generate_eps_surprise_scatter(active_agg_df, eps_scatter_path)

    if os.path.exists(scatter_path):
      report_lines.append(
          f"\n![Intrinsic Value Scatter](../portfolios/plots/active_intrinsic_scatter.png)"
      )
    if os.path.exists(eps_scatter_path):
      report_lines.append(
          f"\n![EPS Surprise Scatter](../portfolios/plots/active_eps_surprise_scatter.png)"
      )
    if os.path.exists(tree_path + ".png"):
      report_lines.append(
          f"\n![Decision Tree](../portfolios/plots/active_value_decision_tree.png)"
      )
    report_lines.append(_summarize_decision_tree_buckets(active_agg_df))

    # --- ANOMALY & ALERT ENGINE ---
    report_lines.append("\n\n### 🚨 Active Portfolio Alerts & Anomalies\n")
    alerts = []

    # 1. Extreme Daily Moves
    huge_moves = active_agg_df[active_agg_df['Day_Change_Pct'].abs() >= 10]
    for _, row in huge_moves.iterrows():
      direction = "📈 SPIKED" if row['Day_Change_Pct'] > 0 else "📉 CRASHED"
      alerts.append(
          f"- **{row['Ticker']}** ({row['Sector']}): {direction} {row['Day_Change_Pct']}% today (${row['Day_Change_Net']:,.2f})"
      )

    # 2. Intrinsic Value Deviations
    if 'Discount_to_Intrinsic_Value_Pct' in active_agg_df.columns:
      overvalued = active_agg_df[
          active_agg_df['Discount_to_Intrinsic_Value_Pct'] < -40]
      for _, row in overvalued.iterrows():
        alerts.append(
            f"- **{row['Ticker']}**: Severely overvalued ({row['Discount_to_Intrinsic_Value_Pct']:.1f}% intrinsic value discount)"
        )

    if not alerts:
      alerts.append(
          "- *No extreme daily moves (>10%) or deep intrinsic value deviations detected.*"
      )

    report_lines.extend([a + "\n" for a in alerts])
    # ------------------------------

    report_lines.append("\n\n### Top Performance Extremes (Active)\n")
    report_lines.append(
        "*Top 3 overextended positions (gainers) and top 3 value traps / drawdowns (losers) from active tracking.*\n"
    )

    # Extract Top 3 Gainers
    gainer_cols = [
        'Ticker', 'Sector', 'Current_Value', 'Unrealized_PnL_Pct',
        'Day_Change_Pct'
    ]
    top_gainers = active_agg_df.sort_values(by='Unrealized_PnL_Pct',
                                            ascending=False)
    # Filter to actual gains only, take top 3
    top_gainers = top_gainers[top_gainers['Unrealized_PnL_Pct'] > 0].head(3)

    if not top_gainers.empty:
      report_lines.append("#### Top 3 Unrealized Gainers\n")
      report_lines.append(
          top_gainers[gainer_cols].round(2).to_markdown(index=False))
      report_lines.append("\n")

    # Extract Top 3 Losers
    top_losers = active_agg_df.sort_values(by='Unrealized_PnL_Pct',
                                           ascending=True)
    # Filter to actual losses only, take top 3
    top_losers = top_losers[top_losers['Unrealized_PnL_Pct'] < 0].head(3)

    if not top_losers.empty:
      report_lines.append("#### Top 3 Deepest Drawdowns\n")
      report_lines.append(
          top_losers[gainer_cols].round(2).to_markdown(index=False))
      report_lines.append("\n")

    report_lines.append("\n\n### Active Aggregate Holdings\n")

    # Format df slightly for markdown
    display_df = active_agg_df[[
        'Ticker', 'Sector', 'Price', 'Quantity', 'Current_Value',
        'Unrealized_PnL_Net', 'Unrealized_PnL_Pct', 'Day_Change_Net',
        'Day_Change_Pct'
    ]].round(2)
    report_lines.append(display_df.to_markdown(index=False))
    report_lines.append("\n\n")

  # List Individual Active Portfolios
  for f in sorted(active_files):
    df = pd.read_csv(f, sep='\t')
    name = os.path.basename(f).replace('.tsv', '').replace('_', ' ').title()
    report_lines.append(f"### {name} (Active - {len(df)} positions)\n")
    report_lines.append(df.to_markdown(index=False))
    report_lines.append("\n\n")

  # 2. Complete Global View Section
  report_lines.append("---\n\n## 🌍 Full Global Portfolio View\n")

  meta_path = os.path.join(PORTFOLIOS_DIR, "portfolio_summary.tsv")
  if os.path.exists(meta_path):
    meta_df = pd.read_csv(meta_path, sep='\t')
    # Filter unknown generated example if present
    meta_df = meta_df[~meta_df['Portfolio_Name'].str.
                      contains("Example", case=False, na=False)]

    total_value = meta_df['Total_Value'].sum()
    total_positions = meta_df['Position_Count'].sum()
    report_lines.append(f"- **Total Account Value:** ${total_value:,.2f}")
    report_lines.append(f"- **Total Positions:** {total_positions}\n\n")

  # Load Combined All Portfolios
  combined_path = os.path.join(PORTFOLIOS_DIR, "tsvs",
                               "_combined_portfolio.tsv")
  combined_df = pd.DataFrame()
  if os.path.exists(combined_path):
    combined_df = pd.read_csv(combined_path, sep='\t')

  if not combined_df.empty:
    combined_df = map_sectors(combined_df)
    all_alloc = create_pie_chart(combined_df, 'Ticker', 'Current_Value',
                                 "Total Global Allocation",
                                 "all_allocation_pie.png")
    if all_alloc:
      report_lines.append(f"![Total Global Allocation]({all_alloc})\n\n")

    report_lines.append("### All Aggregate Holdings\n")
    display_all = combined_df[[
        'Ticker', 'Sector', 'Price', 'Quantity', 'Current_Value',
        'Unrealized_PnL_Net', 'Day_Change_Net'
    ]].sort_values(by='Current_Value', ascending=False).round(2)
    if len(display_all) > 60:
      top_all = display_all.head(40)
      rest_all = display_all.iloc[40:]
      report_lines.append(
          f"*Showing top 40 of {len(display_all)} global holdings; remaining "
          f"{len(rest_all)} positions total "
          f"${rest_all['Current_Value'].sum():,.2f}.*\n")
      report_lines.append(top_all.to_markdown(index=False))
    else:
      report_lines.append(display_all.to_markdown(index=False))
    report_lines.append("\n\n")

  # List Individual Inactive Portfolios
  report_lines.append("### Inactive / Set & Forget Portfolios\n")
  for f in sorted(inactive_files):
    df = pd.read_csv(f, sep='\t')
    name = os.path.basename(f).replace('.tsv', '').replace('_', ' ').title()
    report_lines.append(_format_inactive_account(df, name))

  # Write output
  reports_dir = os.path.join(PROJECT_ROOT, "reports")
  report_path = os.path.join(reports_dir, "PORTFOLIO_REPORT.md")
  raw_md = "\n".join(report_lines)
  with open(report_path, "w") as f:
    f.write(clean_md(raw_md))

  logger.info(
      f"Successfully generated comprehensive Active/Global Markdown report: {report_path}"
  )


def _summarize_decision_tree_buckets(df: pd.DataFrame) -> str:
  """Returns a compact Markdown table summarizing valuation/momentum buckets."""
  if df.empty:
    return ""
  buckets: Dict[str, List[str]] = {
      "Deep Value (Discount >= 20%)": [],
      "Fair / Slight Value (0% to 20%)": [],
      "Stretched (-40% to 0%)": [],
      "Overvalued (Discount < -40%)": [],
      "Unrated / ETF": [],
  }
  for _, row in df.iterrows():
    t = str(row.get("Ticker", ""))
    disc = row.get("Discount_to_Intrinsic_Value_Pct", np.nan)
    if pd.isna(disc):
      buckets["Unrated / ETF"].append(t)
    elif disc >= 20:
      buckets["Deep Value (Discount >= 20%)"].append(f"{t} ({disc:+.0f}%)")
    elif disc >= 0:
      buckets["Fair / Slight Value (0% to 20%)"].append(f"{t} ({disc:+.0f}%)")
    elif disc >= -40:
      buckets["Stretched (-40% to 0%)"].append(f"{t} ({disc:+.0f}%)")
    else:
      buckets["Overvalued (Discount < -40%)"].append(f"{t} ({disc:+.0f}%)")

  lines = [
      "\n#### Valuation Decision Tree Summary\n",
      "| Bucket | Count | Tickers |", "|---|---:|---|"
  ]
  for label, items in buckets.items():
    if items:
      preview = ", ".join(items[:15])
      if len(items) > 15:
        preview += f", +{len(items) - 15} more"
      lines.append(f"| {label} | {len(items)} | {preview} |")
  return "\n".join(lines) + "\n"


def _format_inactive_account(df: pd.DataFrame, name: str) -> str:
  """Formats an inactive portfolio; rolls up >25-row direct-indexing accounts."""
  if len(df) <= 25:
    return f"#### {name} ({len(df)} positions)\n\n{df.to_markdown(index=False)}\n\n"

  val_col = "Current_Value" if "Current_Value" in df.columns else None
  pnl_col = "Unrealized_PnL_Net" if "Unrealized_PnL_Net" in df.columns else None
  day_col = "Day_Change_Net" if "Day_Change_Net" in df.columns else None
  total_val = float(df[val_col].sum()) if val_col else 0.0
  total_pnl = float(df[pnl_col].sum()) if pnl_col else 0.0
  total_day = float(df[day_col].sum()) if day_col else 0.0

  lines = [
      f"#### {name} ({len(df)} positions — Compact Summary)\n",
      f"- **Account Value:** ${total_val:,.2f} | "
      f"**Unrealized P&L:** ${total_pnl:,.2f} | "
      f"**Day Change:** ${total_day:,.2f}\n",
  ]
  mapped = map_sectors(df.copy())
  if "Sector" in mapped.columns and val_col:
    sec_df = mapped.groupby("Sector")[val_col].sum().sort_values(
        ascending=False).reset_index()
    sec_df["Weight_%"] = (sec_df[val_col] / total_val *
                          100).round(2) if total_val > 0 else 0.0
    sec_df[val_col] = sec_df[val_col].round(2)
    lines.append("**Sector Rollup:**\n")
    lines.append(sec_df.head(10).to_markdown(index=False) + "\n")

  top_df = df.sort_values(by=val_col,
                          ascending=False).head(15) if val_col else df.head(15)
  lines.append("**Top 15 Holdings:**\n")
  lines.append(top_df.to_markdown(index=False) + "\n\n")
  return "\n".join(lines)


def run_ai_and_pdf(report_path: str, run_ai: bool = True) -> None:
  """Runs optional NotebookLM tactical synthesis, then renders PDF once."""
  reports_dir = os.path.dirname(report_path)
  if run_ai and os.environ.get("DISABLE_NOTEBOOKLM_UPLOAD", "0") != "1":
    try:
      logger.info(f"Synthesizing AI tactical overlay for: {report_path}...")
      notebooklm_report_script = os.path.join(reports_dir,
                                              "notebooklm_report.py")
      notebooklm_cmd = (f"'{sys.executable}' '{notebooklm_report_script}' "
                        f"--mode portfolio --dir '{report_path}'")
      os.system(notebooklm_cmd)
    except Exception as e:
      logger.error(f"Failed to generate global AI tactical overlay: {e}")

  try:
    logger.info("Rendering PDF for PORTFOLIO_REPORT.md...")
    render_markdown_to_pdf(report_path)
  except Exception as e:
    logger.error(f"Failed to render PDF for PORTFOLIO_REPORT.md: {e}")


def main() -> None:
  parser = argparse.ArgumentParser(
      description="Generate PORTFOLIO_REPORT.md and optional AI/PDF output.")
  parser.add_argument("--no-ai",
                      action="store_true",
                      help="Skip NotebookLM AI synthesis; render data + PDF.")
  parser.add_argument(
      "--ai-only",
      action="store_true",
      help="Run NotebookLM AI synthesis + PDF on existing PORTFOLIO_REPORT.md.")
  args = parser.parse_args()

  report_path = os.path.join(PROJECT_ROOT, "reports", "PORTFOLIO_REPORT.md")
  if not args.ai_only or not os.path.exists(report_path):
    generate_report()
  run_ai_and_pdf(report_path, run_ai=not args.no_ai)


if __name__ == "__main__":
  main()
