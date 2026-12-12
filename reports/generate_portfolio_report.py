import argparse
from datetime import datetime
import glob
import io
import logging
import os
import subprocess
import sys
import time
from typing import Dict, List, Optional

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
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
from portfolios.portfolio_lookthrough import compute_lookthrough_holdings
from portfolios.portfolio_lookthrough import plot_lookthrough_treemap
from portfolios.yahoo_portfolio_fetcher import load_env_file
from portfolios.yahoo_portfolio_fetcher import safe_portfolio_name
from reports.report_utils import build_decision_tree
from reports.report_utils import clean_md
from reports.report_utils import generate_screening_scatter
from reports.report_utils import get_intrinsic_value_metrics
from reports.report_utils import render_markdown_to_pdf
from reports.report_utils import save_optimized_png

EMPLOYEE_STOCK_TICKERS = tuple(
    t.strip().upper()
    for t in os.environ.get("EMPLOYEE_STOCK_TICKERS", "GOOG").split(",")
    if t.strip())
DEPRECATED_PORTFOLIO_PREFIXES = (
    "vanguard : individual",
    "vanguard : roth_ira",
    "vanguard__individual",
    "vanguard__roth_ira",
)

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
  save_optimized_png(os.path.join(PLOTS_DIR, filename),
                     dpi=150,
                     bbox_inches='tight')
  plt.close()
  return f"../portfolios/plots/{filename}"


def _fmt_signed_usd(val: float) -> str:
  """Formats a signed USD amount with sign before ``$`` (e.g. ``-$1,234.56``)."""
  sign = "+" if val >= 0 else "-"
  return f"{sign}${abs(val):,.2f}"


def _is_deprecated_account(name_or_base: str) -> bool:
  """Returns True if an account matches a transferred/deprecated prefix."""
  low = name_or_base.strip().lower()
  return any(low.startswith(p) for p in DEPRECATED_PORTFOLIO_PREFIXES)


def _classify_account_bucket(portfolio_name: str) -> str:
  """Maps an account display name to a stable cross-brokerage bucket."""
  low = portfolio_name.strip().lower()
  if "401k" in low or "employee_retirement" in low:
    return "401(k)"
  if "roth" in low or "ira" in low:
    return "Roth IRA"
  if "hsa" in low or "health_savings" in low:
    return "HSA"
  if "wealthfront" in low:
    return "Wealthfront / Cash"
  if "performance_plan" in low or "coinbase" in low or "crypto" in low:
    return "Equity Plan & Crypto"
  return "Taxable Brokerage"


def _load_k401_monthly_history() -> pd.DataFrame:
  """Loads monthly 401(k) contributions vs. market gains (2018–present)."""
  matches = sorted(
      glob.glob(
          os.path.join(PORTFOLIOS_DIR, "tsvs",
                       "_k401_monthly_performance*.tsv")))
  if not matches:
    return pd.DataFrame()
  try:
    df = pd.read_csv(matches[-1], sep="\t")
    if df.empty or "Year_Month" not in df.columns:
      return pd.DataFrame()
    df["Date"] = pd.to_datetime(df["Year_Month"] + "-01")
    df = df.sort_values("Date").reset_index(drop=True)
    df["Net_Transactions"] = pd.to_numeric(df["Net_Transactions"],
                                           errors="coerce").fillna(0.0)
    df["Cumulative_Balance"] = pd.to_numeric(df["Cumulative_Balance"],
                                             errors="coerce").fillna(0.0)
    df["Cumulative_Contributions"] = df["Net_Transactions"].cumsum()
    df["Cumulative_Gains"] = (df["Cumulative_Balance"] -
                              df["Cumulative_Contributions"])
    return df
  except Exception as exc:
    logger.warning("Could not load 401(k) monthly history: %s", exc)
    return pd.DataFrame()


def _col_numeric(df: pd.DataFrame, col: str) -> pd.Series:
  """Returns a numeric Series for ``col`` (zero-filled if missing)."""
  if col not in df.columns:
    return pd.Series(0.0, index=df.index, dtype=float)
  return pd.to_numeric(df[col], errors="coerce").fillna(0.0)


def _summarize_snapshot_df(
    df: pd.DataFrame,
    date_str: str,
    k401_contrib: float,
) -> Optional[Dict[str, float]]:
  """Aggregates one portfolio_summary.tsv snapshot into bucket totals."""
  if df.empty or "Portfolio_Name" not in df.columns:
    return None
  clean = df[~df["Portfolio_Name"].astype(str).str.
             contains("Example", case=False, na=False)].copy()
  names_low = clean["Portfolio_Name"].astype(str).str.lower()
  # Exclude deprecated Vanguard accounts only once Schwab Roth is present
  # (post-ACATS), preserving seamless continuity across pre-transfer history.
  has_schwab_roth = names_low.str.contains("charles schwab.*roth").any()
  if has_schwab_roth:
    clean = clean[~clean["Portfolio_Name"].astype(str).
                  apply(_is_deprecated_account)]
  if clean.empty:
    return None

  clean["Total_Value"] = _col_numeric(clean, "Total_Value")
  clean["Total_Gain_Net"] = _col_numeric(clean, "Total_Gain_Net")
  clean["Bucket"] = clean["Portfolio_Name"].astype(str).apply(
      _classify_account_bucket)

  buckets = clean.groupby("Bucket")["Total_Value"].sum().to_dict()
  total_val = float(clean["Total_Value"].sum())
  reported_gain = float(clean["Total_Gain_Net"].sum())
  # Yahoo reports 0.0 unrealized gain for the 401(k); supplement with real
  # 401(k) cumulative gains when contribution history is available.
  k401_val = float(buckets.get("401(k)", 0.0))
  k401_gain = max(0.0, k401_val - k401_contrib) if k401_contrib > 0 else 0.0
  total_gain = reported_gain + k401_gain
  total_basis = max(0.0, total_val - total_gain)
  return {
      "Date":
          date_str,  # type: ignore[dict-item]
      "Total_Net_Worth":
          round(total_val, 2),
      "Cost_Basis_Principal":
          round(total_basis, 2),
      "Market_Gains":
          round(total_gain, 2),
      "Taxable_Brokerage":
          round(float(buckets.get("Taxable Brokerage", 0.0)), 2),
      "K401":
          round(k401_val, 2),
      "Wealthfront_Cash":
          round(float(buckets.get("Wealthfront / Cash", 0.0)), 2),
      "Roth_IRA":
          round(float(buckets.get("Roth IRA", 0.0)), 2),
      "HSA":
          round(float(buckets.get("HSA", 0.0)), 2),
      "Equity_Plan_Crypto":
          round(float(buckets.get("Equity Plan & Crypto", 0.0)), 2),
  }


def _load_household_net_worth_history(k401_df: pd.DataFrame,) -> pd.DataFrame:
  """Builds daily household net worth timeline from .private_git + live TSV."""
  k401_contrib = (float(k401_df["Cumulative_Contributions"].iloc[-1])
                  if not k401_df.empty else 0.0)
  by_date: Dict[str, Dict[str, float]] = {}

  priv_git = os.path.join(PROJECT_ROOT, ".private_git")
  if os.path.isdir(priv_git):
    try:
      log_out = subprocess.check_output(
          [
              "git",
              f"--git-dir={priv_git}",
              "log",
              "--reverse",
              "--pretty=format:%ad|%h",
              "--date=short",
              "--",
              "portfolios/portfolio_summary.tsv",
          ],
          text=True,
          stderr=subprocess.DEVNULL,
      )
      for line in log_out.splitlines():
        if "|" not in line:
          continue
        dt_str, sha = line.split("|", 1)
        try:
          raw = subprocess.check_output(
              [
                  "git",
                  f"--git-dir={priv_git}",
                  "show",
                  f"{sha}:portfolios/portfolio_summary.tsv",
              ],
              text=True,
              stderr=subprocess.DEVNULL,
          )
          snap_df = pd.read_csv(io.StringIO(raw), sep="\t")
          row = _summarize_snapshot_df(snap_df, dt_str, k401_contrib)
          if row is not None:
            by_date[dt_str] = row
        except Exception:
          continue
    except Exception as exc:
      logger.warning("Could not read .private_git net worth history: %s", exc)

  # Append/overlay today's live portfolio_summary.tsv
  live_path = os.path.join(PORTFOLIOS_DIR, "portfolio_summary.tsv")
  if os.path.exists(live_path):
    try:
      live_df = pd.read_csv(live_path, sep="\t")
      today_str = datetime.now().strftime("%Y-%m-%d")
      live_row = _summarize_snapshot_df(live_df, today_str, k401_contrib)
      if live_row is not None:
        by_date[today_str] = live_row
    except Exception as exc:
      logger.warning("Could not summarize live portfolio_summary.tsv: %s", exc)

  if not by_date:
    return pd.DataFrame()
  out_df = pd.DataFrame(by_date.values())
  out_df["Date"] = pd.to_datetime(out_df["Date"])
  out_df = out_df.sort_values("Date").reset_index(drop=True)
  # Persist consolidated history TSV for fast audit/reuse.
  hist_out = os.path.join(PORTFOLIOS_DIR, "tsvs", "_net_worth_history.tsv")
  save_df = out_df.copy()
  save_df["Date"] = save_df["Date"].dt.strftime("%Y-%m-%d")
  save_df.to_csv(hist_out, sep="\t", index=False)
  return out_df


def create_net_worth_timeline_chart(nw_df: pd.DataFrame, filename: str) -> str:
  """Plots household net worth by bucket and principal vs. market gains."""
  if len(nw_df) < 2:
    return ""
  fig, (ax_top, ax_bot) = plt.subplots(2,
                                       1,
                                       figsize=(12, 8.5),
                                       sharex=True,
                                       gridspec_kw={"height_ratios": [1.3, 1]})

  dates = nw_df["Date"]
  bucket_specs = [
      ("Taxable_Brokerage", "Taxable Brokerage", "#1D3557"),
      ("K401", "401(k)", "#2A9D8F"),
      ("Wealthfront_Cash", "Wealthfront / Cash", "#457B9D"),
      ("Equity_Plan_Crypto", "Equity Plan & Crypto", "#E9C46A"),
      ("HSA", "HSA (Schwab + HealthEquity)", "#F4A261"),
      ("Roth_IRA", "Roth IRA", "#E76F51"),
  ]
  stacks = [
      np.asarray(nw_df[col], dtype=float) / 1e6 for col, _, _ in bucket_specs
  ]
  labels = [lab for _, lab, _ in bucket_specs]
  colors = [clr for _, _, clr in bucket_specs]

  ax_top.stackplot(dates, stacks, labels=labels, colors=colors, alpha=0.82)
  totals_m = np.asarray(nw_df["Total_Net_Worth"], dtype=float) / 1e6
  ax_top.plot(dates,
              totals_m,
              color="black",
              linewidth=2.0,
              label="Total Tracked Net Worth")

  # Annotate major brokerage transfer milestones if inside window.
  for ev_date, ev_label in (("2026-11-19", "VG 8479→7991 Merge"),
                            ("2026-12-11", "VG→Schwab ACATS")):
    ts = pd.Timestamp(ev_date)
    if dates.min() <= ts <= dates.max():
      for axis in (ax_top, ax_bot):
        axis.axvline(ts,
                     color="#6C757D",
                     linestyle="--",
                     linewidth=1.0,
                     alpha=0.7)
      ax_top.text(ts,
                  ax_top.get_ylim()[1] * 0.97,
                  f" {ev_label}",
                  fontsize=8,
                  va="top",
                  ha="right",
                  color="#333333")

  ax_top.set_ylabel("Value ($M)")
  ax_top.set_title("Household Tracked Net Worth & Transfer Continuity",
                   fontweight="bold")
  ax_top.yaxis.set_major_formatter(mticker.FormatStrFormatter("$%.2fM"))
  ax_top.legend(loc="upper left", ncol=3, fontsize=8, framealpha=0.9)
  ax_top.grid(True, alpha=0.3)

  # Bottom panel: Cost Basis / Principal vs. Total Value (Market Gains shaded).
  basis_m = np.asarray(nw_df["Cost_Basis_Principal"], dtype=float) / 1e6
  ax_bot.plot(dates,
              basis_m,
              color="#457B9D",
              linestyle="--",
              linewidth=2.0,
              label="Cost Basis / Principal")
  ax_bot.plot(dates,
              totals_m,
              color="#1D3557",
              linewidth=2.2,
              label="Total Market Value")
  ax_bot.fill_between(dates,
                      basis_m,
                      totals_m,
                      where=(totals_m >= basis_m),
                      color="#2A9D8F",
                      alpha=0.28,
                      label="Cumulative Market Gains")
  ax_bot.set_ylabel("Value ($M)")
  ax_bot.set_title("Tracked Principal / Cost Basis vs. Market Gains",
                   fontweight="bold")
  ax_bot.yaxis.set_major_formatter(mticker.FormatStrFormatter("$%.2fM"))
  ax_bot.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
  ax_bot.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
  ax_bot.grid(True, alpha=0.3)

  plt.tight_layout()
  save_optimized_png(os.path.join(PLOTS_DIR, filename),
                     dpi=150,
                     bbox_inches="tight")
  plt.close()
  return f"../portfolios/plots/{filename}"


def create_retirement_growth_chart(
    k401_df: pd.DataFrame,
    live_k401_val: float,
    filename: str,
) -> str:
  """Plots 2018–2026 401(k) contributions vs. gains & tax-advantaged stack."""
  yearly_matches = sorted(
      glob.glob(
          os.path.join(PORTFOLIOS_DIR, "tsvs",
                       "_retirement_yearly_summary*.tsv")))
  has_k401 = not k401_df.empty
  has_yearly = bool(yearly_matches)
  if not has_k401 and not has_yearly:
    return ""

  fig, axes = plt.subplots(1,
                           2 if (has_k401 and has_yearly) else 1,
                           figsize=(14 if
                                    (has_k401 and has_yearly) else 8, 5.2))
  if not isinstance(axes, np.ndarray):
    axes = np.array([axes])

  ax_idx = 0
  if has_k401:
    ax = axes[ax_idx]
    ax_idx += 1
    dates = k401_df["Date"].tolist()
    contribs = (np.asarray(k401_df["Cumulative_Contributions"], dtype=float) /
                1000.0).tolist()
    balances = (np.asarray(k401_df["Cumulative_Balance"], dtype=float) /
                1000.0).tolist()
    if live_k401_val > 0 and pd.Timestamp.now().normalize() > dates[-1]:
      dates.append(pd.Timestamp.now().normalize())
      contribs.append(contribs[-1])
      balances.append(live_k401_val / 1000.0)

    c_arr = np.asarray(contribs, dtype=float)
    b_arr = np.asarray(balances, dtype=float)
    ax.plot(dates,
            c_arr,
            color="#457B9D",
            linestyle="--",
            linewidth=2.0,
            label=f"Cumulative Contributions (${c_arr[-1]:,.0f}K)")
    ax.plot(dates,
            b_arr,
            color="#1D3557",
            linewidth=2.3,
            label=f"Total 401(k) Balance (${b_arr[-1]:,.0f}K)")
    ax.fill_between(
        dates,
        c_arr,
        b_arr,
        where=(b_arr >= c_arr),
        color="#2A9D8F",
        alpha=0.30,
        label=
        f"Market Gains & Earnings (+${max(0.0, b_arr[-1] - c_arr[-1]):,.0f}K)",
    )
    ax.set_ylabel("Value ($K)")
    ax.set_title("401(k) Long-Term Compounding (2018–Present)",
                 fontweight="bold")
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("$%.0fK"))
    ax.legend(loc="upper left", fontsize=8.5, framealpha=0.9)
    ax.grid(True, alpha=0.3)

  if has_yearly:
    ax = axes[ax_idx]
    ydf = pd.read_csv(yearly_matches[-1], sep="\t")
    years = ydf["Year"].astype(str).tolist()
    k_emp = (_col_numeric(ydf, "K401_Pre_Tax") +
             _col_numeric(ydf, "K401_Bonus_Pre_Tax") +
             _col_numeric(ydf, "K401_After_Tax")) / 1000.0
    k_match = _col_numeric(ydf, "K401_Employer_Match") / 1000.0
    ira = (_col_numeric(ydf, "IRA_Trad_Contributions") +
           _col_numeric(ydf, "IRA_Roth_Direct_Contributions")) / 1000.0
    hsa = (_col_numeric(ydf, "HSA_Employee") +
           _col_numeric(ydf, "HSA_Employer")) / 1000.0

    k_emp_v = np.asarray(k_emp, dtype=float)
    k_match_v = np.asarray(k_match, dtype=float)
    ira_v = np.asarray(ira, dtype=float)
    hsa_v = np.asarray(hsa, dtype=float)

    x = np.arange(len(years))
    ax.bar(x, k_emp_v, label="401(k) Employee", color="#1D3557", alpha=0.9)
    ax.bar(x,
           k_match_v,
           bottom=k_emp_v,
           label="401(k) Employer Match",
           color="#2A9D8F",
           alpha=0.9)
    ax.bar(x,
           ira_v,
           bottom=k_emp_v + k_match_v,
           label="IRA / Roth",
           color="#E76F51",
           alpha=0.9)
    ax.bar(x,
           hsa_v,
           bottom=k_emp_v + k_match_v + ira_v,
           label="HSA (Emp + Match)",
           color="#F4A261",
           alpha=0.9)
    totals = k_emp_v + k_match_v + ira_v + hsa_v
    for xi, tot in enumerate(totals):
      ax.text(xi,
              tot + 1.0,
              f"${tot:.0f}K",
              ha="center",
              va="bottom",
              fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(years, fontsize=8.5)
    ax.set_ylabel("Annual Contributions ($K)")
    ax.set_ylim(0, max(totals) * 1.16 if len(totals) > 0 else 10)
    ax.set_title("Annual Tax-Advantaged Contributions (401k + IRA + HSA)",
                 fontweight="bold")
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("$%.0fK"))
    ax.legend(loc="upper left", fontsize=8, framealpha=0.9)
    ax.grid(True, axis="y", alpha=0.3)

  plt.tight_layout()
  save_optimized_png(os.path.join(PLOTS_DIR, filename),
                     dpi=150,
                     bbox_inches="tight")
  plt.close()
  return f"../portfolios/plots/{filename}"


def create_account_stack_chart(account_rows: List[Dict[str, object]],
                               filename: str) -> str:
  """Generates a horizontal stacked bar chart of the active account stack."""
  if not account_rows:
    return ""
  df = pd.DataFrame(account_rows)
  df = df.sort_values(by="Total_Value", ascending=True)

  fig, ax = plt.subplots(figsize=(11, max(3.5, 1.3 * len(df))))
  y = np.arange(len(df))
  emp_vals = np.asarray(df["Employee_Stock_Value"], dtype=float)
  disc_vals = np.asarray(df["Discretionary_Value"], dtype=float)
  totals = np.asarray(df["Total_Value"], dtype=float)

  ax.barh(y,
          disc_vals / 1000.0,
          label="Discretionary Holdings",
          color="#2A9D8F",
          alpha=0.9)
  ax.barh(y,
          emp_vals / 1000.0,
          left=disc_vals / 1000.0,
          label=f"Employee Stock ({', '.join(EMPLOYEE_STOCK_TICKERS)})",
          color="#1D3557",
          alpha=0.9)
  max_k = max(totals) / 1000.0 if len(totals) > 0 else 1.0
  for idx, tot in enumerate(totals):
    ax.text(tot / 1000.0 + max_k * 0.015,
            idx,
            f"${tot:,.0f}",
            va="center",
            fontsize=9,
            fontweight="bold")
  ax.set_yticks(y)
  ax.set_yticklabels(df["Account"].tolist(), fontsize=9)
  ax.set_xlabel("Market Value ($K)")
  ax.set_xlim(0, max_k * 1.18)
  ax.set_title("Active Account Stack (Discretionary vs. Employee Stock)",
               fontweight="bold")
  ax.legend(loc="lower right", fontsize=9)
  ax.grid(True, axis="x", alpha=0.3)
  plt.tight_layout()
  save_optimized_png(os.path.join(PLOTS_DIR, filename),
                     dpi=150,
                     bbox_inches="tight")
  plt.close()
  return f"../portfolios/plots/{filename}"


def create_pnl_bar_chart(df: pd.DataFrame, filename: str) -> str:
  """Plots top unrealized P&L gainers and losers (ex-employee stock)."""
  if df.empty or "Unrealized_PnL_Net" not in df.columns:
    return ""
  ex = df[~df["Ticker"].isin(EMPLOYEE_STOCK_TICKERS)].copy()
  ex = ex[ex["Ticker"].str.upper() != "CASH"]
  if ex.empty:
    return ""
  top_pos = ex[ex["Unrealized_PnL_Net"] > 0].nlargest(8, "Unrealized_PnL_Net")
  top_neg = ex[ex["Unrealized_PnL_Net"] < 0].nsmallest(8, "Unrealized_PnL_Net")
  combined = pd.concat([
      top_neg, top_pos
  ]).drop_duplicates(subset=["Ticker"]).sort_values(by="Unrealized_PnL_Net",
                                                    ascending=True)
  if combined.empty:
    return ""

  fig, ax = plt.subplots(figsize=(10, max(4.0, 0.42 * len(combined))))
  colors = [
      "#2A9D8F" if v >= 0 else "#E63946" for v in combined["Unrealized_PnL_Net"]
  ]
  ax.barh(combined["Ticker"],
          combined["Unrealized_PnL_Net"],
          color=colors,
          alpha=0.9)
  ax.axvline(0, color="black", linewidth=0.8)
  ax.set_xlabel("Unrealized P&L ($)")
  ax.set_title(
      f"Unrealized P&L Contributors & Drawdowns (Ex-{', '.join(EMPLOYEE_STOCK_TICKERS)})",
      fontweight="bold")
  ax.grid(True, axis="x", alpha=0.3)
  plt.tight_layout()
  save_optimized_png(os.path.join(PLOTS_DIR, filename),
                     dpi=150,
                     bbox_inches="tight")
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

  # Compile Combined Active DataFrame & Per-Account Stack Summary
  combined_active_rows = []
  active_account_rows: List[Dict[str, object]] = []
  for f in sorted(active_files):
    df = pd.read_csv(f, sep='\t')
    acct_name = os.path.basename(f).replace('.tsv', '').replace('_',
                                                                ' ').title()
    acct_total = float(
        df['Current_Value'].sum()) if 'Current_Value' in df.columns else 0.0
    emp_mask = df['Ticker'].astype(str).str.upper().isin(
        EMPLOYEE_STOCK_TICKERS) if 'Ticker' in df.columns else pd.Series(
            False, index=df.index)
    acct_emp = float(
        df.loc[emp_mask,
               'Current_Value'].sum()) if 'Current_Value' in df.columns else 0.0
    acct_pnl = float(df['Unrealized_PnL_Net'].sum()
                    ) if 'Unrealized_PnL_Net' in df.columns else 0.0
    acct_day = float(
        df['Day_Change_Net'].sum()) if 'Day_Change_Net' in df.columns else 0.0
    pos_cnt = int((df['Ticker'].astype(str).str.upper()
                   != 'CASH').sum()) if 'Ticker' in df.columns else len(df)
    active_account_rows.append({
        "Account": acct_name,
        "Total_Value": round(acct_total, 2),
        "Employee_Stock_Value": round(acct_emp, 2),
        "Discretionary_Value": round(acct_total - acct_emp, 2),
        "Positions": pos_cnt,
        "Unrealized_PnL_Net": round(acct_pnl, 2),
        "Day_Change_Net": round(acct_day, 2),
    })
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

  # 0. Longitudinal Household Net Worth & Transfer Continuity
  k401_df = _load_k401_monthly_history()
  nw_df = _load_household_net_worth_history(k401_df)
  if not nw_df.empty:
    latest = nw_df.iloc[-1]
    earliest = nw_df.iloc[0]
    report_lines.append("## 🧭 Household Net Worth & Transfer Continuity\n")
    tot_now = float(latest["Total_Net_Worth"])
    basis_now = float(latest["Cost_Basis_Principal"])
    gain_now = float(latest["Market_Gains"])
    gain_share = (gain_now / tot_now * 100.0) if tot_now > 0 else 0.0
    report_lines.append(
        f"- **Tracked Household Net Worth:** ${tot_now:,.2f} "
        f"(as of {latest['Date']:%Y-%m-%d}; {len(nw_df)} snapshots since "
        f"{earliest['Date']:%Y-%m-%d})")
    report_lines.append(
        f"- **Principal / Cost Basis vs. Market Gains:** "
        f"${basis_now:,.2f} principal + "
        f"**{_fmt_signed_usd(gain_now)} cumulative gains** "
        f"({gain_share:.1f}% of net worth; includes 401(k) 2018–2026 growth)\n")

    nw_plot = create_net_worth_timeline_chart(
        nw_df, "household_net_worth_timeline.png")
    ret_plot = create_retirement_growth_chart(
        k401_df,
        float(latest["K401"]),
        "retirement_growth_2018_2026.png",
    )
    if nw_plot:
      report_lines.append(f"![Household Net Worth Timeline]({nw_plot})")
    if ret_plot:
      report_lines.append(
          f"\n![Long-Term Retirement Growth 2018-2026]({ret_plot})\n")

    if len(nw_df) >= 2:
      prev = nw_df.iloc[-2]
      bucket_cols = [
          ("Taxable Brokerage", "Taxable_Brokerage"),
          ("401(k)", "K401"),
          ("Wealthfront / Cash", "Wealthfront_Cash"),
          ("Equity Plan & Crypto", "Equity_Plan_Crypto"),
          ("HSA (Schwab + HealthEquity)", "HSA"),
          ("Roth IRA", "Roth_IRA"),
          ("**Total Tracked Net Worth**", "Total_Net_Worth"),
      ]
      cont_rows = []
      for label, col in bucket_cols:
        p_val = float(prev[col])
        c_val = float(latest[col])
        delta = c_val - p_val
        pct = (delta / p_val * 100.0) if p_val > 0 else 0.0
        cont_rows.append({
            "Bucket": label,
            f"Prior ({prev['Date']:%Y-%m-%d})": round(p_val, 2),
            f"Current ({latest['Date']:%Y-%m-%d})": round(c_val, 2),
            "Delta (USD)": round(delta, 2),
            "Delta (%)": round(pct, 2),
        })
      report_lines.append("### Transfer Continuity Audit (Prior vs. Current)\n")
      report_lines.append(
          pd.DataFrame(cont_rows).to_markdown(index=False, floatfmt=",.2f"))
      report_lines.append("\n\n---\n")

  # 1. Active Portfolio Section
  report_lines.append("## 📈 Active Trading Portfolios\n")
  if not active_agg_df.empty:
    total_active_val = float(active_agg_df['Current_Value'].sum())
    total_active_day = float(active_agg_df['Day_Change_Net'].sum())
    total_active_pnl = float(active_agg_df['Unrealized_PnL_Net'].sum())
    total_active_cost = total_active_val - total_active_pnl
    total_active_pnl_pct = (total_active_pnl / total_active_cost *
                            100.0) if total_active_cost > 0 else 0.0
    emp_df = active_agg_df[active_agg_df['Ticker'].isin(EMPLOYEE_STOCK_TICKERS)]
    ex_emp_df = active_agg_df[~active_agg_df['Ticker'].
                              isin(EMPLOYEE_STOCK_TICKERS)]
    emp_val = float(emp_df['Current_Value'].sum())
    ex_emp_val = float(ex_emp_df['Current_Value'].sum())
    emp_pct = (emp_val / total_active_val *
               100.0) if total_active_val > 0 else 0.0
    emp_label = ", ".join(EMPLOYEE_STOCK_TICKERS)

    report_lines.append(f"- **Active Tracked Value:** ${total_active_val:,.2f}")
    report_lines.append(
        f"- **Active Daily Change:** {_fmt_signed_usd(total_active_day)} | "
        f"**Unrealized P&L:** {_fmt_signed_usd(total_active_pnl)} "
        f"({total_active_pnl_pct:+.2f}%)")
    if emp_val > 0:
      report_lines.append(
          f"- **Employer Equity ({emp_label} — Employee Stock):** "
          f"${emp_val:,.2f} ({emp_pct:.1f}% of active) | "
          f"**Ex-{emp_label} Discretionary Portfolio:** ${ex_emp_val:,.2f} "
          f"({100.0 - emp_pct:.1f}%)\n")
      report_lines.append(
          f"> [!NOTE]\n> `{emp_label}` is held as employer equity (Employee "
          f"Stock), which drives the headline single-name and Tech ratio. "
          f"Dedicated Ex-{emp_label} charts below isolate discretionary "
          f"allocation, sector exposure, and P&L.\n")

    if active_account_rows:
      acct_df = pd.DataFrame(active_account_rows).sort_values(by="Total_Value",
                                                              ascending=False)
      acct_df["Weight_%"] = (acct_df["Total_Value"] / total_active_val *
                             100.0).round(1) if total_active_val > 0 else 0.0
      report_lines.append("### Active Account Stack\n")
      report_lines.append(acct_df[[
          "Account", "Total_Value", "Weight_%", "Discretionary_Value",
          "Positions", "Unrealized_PnL_Net", "Day_Change_Net"
      ]].to_markdown(index=False, floatfmt=",.2f"))
      report_lines.append("\n")

    # Plots
    stack_plot = create_account_stack_chart(active_account_rows,
                                            "active_account_breakdown.png")
    alloc_plot = create_pie_chart(
        active_agg_df, 'Ticker', 'Current_Value',
        "Active Portfolio Holdings (Incl. Employee Stock)",
        "active_allocation_pie.png")
    ex_alloc_plot = create_pie_chart(
        ex_emp_df, 'Ticker', 'Current_Value',
        f"Discretionary Holdings (Ex-{emp_label} Employee Stock)",
        "active_ex_goog_allocation_pie.png")
    sector_agg = active_agg_df.groupby(
        'Sector')['Current_Value'].sum().reset_index()
    sec_plot = create_pie_chart(
        sector_agg, 'Sector', 'Current_Value',
        "Active Sector Weighting (Incl. Employee Stock)",
        "active_sector_pie.png")
    ex_sector_agg = ex_emp_df.groupby(
        'Sector')['Current_Value'].sum().reset_index()
    ex_sec_plot = create_pie_chart(
        ex_sector_agg, 'Sector', 'Current_Value',
        f"Discretionary Sector Weighting (Ex-{emp_label})",
        "active_ex_goog_sector_pie.png")
    pnl_plot = create_pnl_bar_chart(active_agg_df, "active_pnl_bar.png")

    report_lines.append("### Active Visualizations\n")
    if stack_plot:
      report_lines.append(f"![Active Account Stack]({stack_plot})")
    if alloc_plot:
      report_lines.append(f"![Active Holdings]({alloc_plot})")
    if ex_alloc_plot:
      report_lines.append(
          f"![Discretionary Holdings Ex-{emp_label}]({ex_alloc_plot})")
    if sec_plot:
      report_lines.append(f"![Active Sectors]({sec_plot})")
    if ex_sec_plot:
      report_lines.append(
          f"![Discretionary Sectors Ex-{emp_label}]({ex_sec_plot})")
    if pnl_plot:
      report_lines.append(f"![Unrealized PnL Ex-{emp_label}]({pnl_plot})")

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
      report_lines.append(top_gainers[gainer_cols].round(2).to_markdown(
          index=False, floatfmt=",.2f"))
      report_lines.append("\n")

    # Extract Top 3 Losers
    top_losers = active_agg_df.sort_values(by='Unrealized_PnL_Pct',
                                           ascending=True)
    # Filter to actual losses only, take top 3
    top_losers = top_losers[top_losers['Unrealized_PnL_Pct'] < 0].head(3)

    if not top_losers.empty:
      report_lines.append("#### Top 3 Deepest Drawdowns\n")
      report_lines.append(top_losers[gainer_cols].round(2).to_markdown(
          index=False, floatfmt=",.2f"))
      report_lines.append("\n")

    report_lines.append("\n\n### Active Aggregate Holdings\n")

    # Format df slightly for markdown
    display_df = active_agg_df[[
        'Ticker', 'Sector', 'Price', 'Quantity', 'Current_Value',
        'Unrealized_PnL_Net', 'Unrealized_PnL_Pct', 'Day_Change_Net',
        'Day_Change_Pct'
    ]].round(2)
    report_lines.append(display_df.to_markdown(index=False, floatfmt=",.2f"))
    report_lines.append("\n\n")

  # List Individual Active Portfolios
  for f in sorted(active_files):
    df = pd.read_csv(f, sep='\t')
    name = os.path.basename(f).replace('.tsv', '').replace('_', ' ').title()
    report_lines.append(f"### {name} (Active - {len(df)} positions)\n")
    report_lines.append(df.round(2).to_markdown(index=False, floatfmt=",.2f"))
    report_lines.append("\n\n")

  # 2. Global Look-Through Company Exposure (Top 100 — Direct + ETFs + 401k)
  regular_inactive = [
      f for f in sorted(inactive_files)
      if not _is_deprecated_account(os.path.basename(f).replace('.tsv', ''))
  ]
  deprecated_inactive = [
      f for f in sorted(inactive_files)
      if _is_deprecated_account(os.path.basename(f).replace('.tsv', ''))
  ]
  lt_frames = []
  for f in sorted(active_files) + regular_inactive:
    try:
      acct_df = pd.read_csv(f, sep='\t')
      if {'Ticker', 'Current_Value'} <= set(acct_df.columns):
        lt_frames.append(acct_df[['Ticker', 'Current_Value']])
    except Exception:
      continue
  if lt_frames:
    all_live_holdings = pd.concat(lt_frames, ignore_index=True)
    lt_df, lt_summary = compute_lookthrough_holdings(
        all_live_holdings,
        employee_tickers=EMPLOYEE_STOCK_TICKERS,
    )
    if not lt_df.empty:
      report_lines.append(
          "---\n\n## 🧩 Global Look-Through Company Exposure (Top 100)\n")
      emp_label = ", ".join(EMPLOYEE_STOCK_TICKERS)
      report_lines.append(
          f"- **Total Household Portfolio Analyzed:** "
          f"${lt_summary['total_portfolio_value']:,.2f} across "
          f"**{int(lt_summary['unique_companies']):,} unique underlying "
          f"companies** (Equities: ${lt_summary['total_equity_value']:,.2f} "
          f"with **{lt_summary['coverage_pct']:.1f}%** look-through coverage; "
          f"Fixed Income/Cash: ${lt_summary['fixed_income_cash_value']:,.2f}; "
          f"Crypto/Gold: ${lt_summary['crypto_commodity_value']:,.2f})\n")
      report_lines.append(
          "> [!NOTE]\n> Decomposes broad index ETFs (`VTI`, `VUG`, `VTV`, "
          "`VGT`, `VEA`, `SCHG`, `SCHD`, `VIG`, `VHT`, `VPU`, `VAW`), 401(k) "
          "trusts (`Instl 500 Index Trust`, `Developed Mkts Idx Trust`, "
          "`Instl Ext Market Idx Tr`), and thematic ETFs (`SMH`, `SMHX`, "
          "`CIBR`, `SOXX`, `CHAT`) into individual company weights, combined "
          "with direct Schwab & Wealthfront holdings.\n")

      full_tm_path = os.path.join(PLOTS_DIR, "global_lookthrough_treemap.png")
      ex_tm_path = os.path.join(PLOTS_DIR,
                                "global_lookthrough_ex_goog_treemap.png")
      if plot_lookthrough_treemap(
          lt_df,
          full_tm_path,
          "Household Look-Through Exposure — Top 100 Companies (All Accounts)",
          top_n=100,
      ):
        report_lines.append(
            "![Global Look-Through Top 100 Treemap]"
            "(../portfolios/plots/global_lookthrough_treemap.png)\n")
      if plot_lookthrough_treemap(
          lt_df,
          ex_tm_path,
          f"Household Look-Through Exposure — Top 100 Companies "
          f"(Ex-{emp_label} Employee Stock)",
          top_n=100,
          exclude_tickers=EMPLOYEE_STOCK_TICKERS,
      ):
        report_lines.append(
            f"![Global Look-Through Top 100 Ex-{emp_label} Treemap]"
            f"(../portfolios/plots/global_lookthrough_ex_goog_treemap.png)\n")

      report_lines.append(
          "### Top 25 Underlying Companies (Direct vs. ETF / 401k Look-Through)\n"
      )
      top25 = lt_df.head(25)[[
          "Ticker", "Sector", "Direct_Value", "ETF_Value", "Total_Value",
          "Equity_Weight_Pct", "Ex_Emp_Weight_Pct", "Top_Sources"
      ]].rename(
          columns={
              "Direct_Value": "Direct (USD)",
              "ETF_Value": "Via ETFs/401k (USD)",
              "Total_Value": "Total (USD)",
              "Equity_Weight_Pct": "Equity %",
              "Ex_Emp_Weight_Pct": f"Ex-{emp_label} %",
              "Top_Sources": "Top Sources",
          })
      report_lines.append(top25.to_markdown(index=False, floatfmt=",.2f"))
      report_lines.append("\n")

  # 3. Complete Global View Section
  report_lines.append("---\n\n## 🌍 Full Global Portfolio View\n")

  meta_path = os.path.join(PORTFOLIOS_DIR, "portfolio_summary.tsv")
  if os.path.exists(meta_path):
    meta_df = pd.read_csv(meta_path, sep='\t')
    # Filter unknown generated example and deprecated ACATS duplicates
    meta_df = meta_df[~meta_df['Portfolio_Name'].str.
                      contains("Example", case=False, na=False)]
    dep_mask = meta_df['Portfolio_Name'].astype(str).apply(
        _is_deprecated_account)
    dep_meta = meta_df[dep_mask]
    live_meta = meta_df[~dep_mask]

    total_value = float(live_meta['Total_Value'].sum())
    total_positions = int(live_meta['Position_Count'].sum())
    report_lines.append(
        f"- **Total Account Value (Excl. Deprecated Transfers):** "
        f"${total_value:,.2f}")
    report_lines.append(f"- **Total Positions:** {total_positions}\n")
    if not dep_meta.empty:
      dep_names = ", ".join(dep_meta['Portfolio_Name'].astype(str).tolist())
      report_lines.append(
          f"> [!NOTE]\n> Excluded deprecated/transferred accounts from "
          f"global totals to avoid ACATS double-counting: {dep_names}.\n")
    report_lines.append("\n")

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
      report_lines.append(top_all.to_markdown(index=False, floatfmt=",.2f"))
    else:
      report_lines.append(display_all.to_markdown(index=False, floatfmt=",.2f"))
    report_lines.append("\n\n")

  # List Individual Inactive & Deprecated Portfolios
  report_lines.append("### Inactive / Set & Forget Portfolios\n")
  for f in regular_inactive:
    df = pd.read_csv(f, sep='\t')
    name = os.path.basename(f).replace('.tsv', '').replace('_', ' ').title()
    report_lines.append(_format_inactive_account(df, name))

  if deprecated_inactive:
    report_lines.append(
        "### Deprecated / Transferred Accounts (Excluded from Totals)\n")
    for f in deprecated_inactive:
      df = pd.read_csv(f, sep='\t')
      name = os.path.basename(f).replace('.tsv', '').replace('_', ' ').title()
      val = float(
          df['Current_Value'].sum()) if 'Current_Value' in df.columns else 0.0
      report_lines.append(
          f"- **{name}**: {len(df)} legacy rows "
          f"(${val:,.2f} prior to ACATS zero-out — excluded from aggregates)\n")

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
