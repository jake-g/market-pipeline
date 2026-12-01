# Copyright 2026 The Market Pipeline Authors. All Rights Reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Public thematic analysis: AI Cryptanalysis, Post-Quantum Shock & Cyber.

Quantifies cross-asset impacts of the late-November 2026 cryptographic and
formal-math shockwave (Riemann Hypothesis Lean 4 proof, Anthropic lattice
cryptography papers, P=BQP rumors, and the 2026 AI zero-day vulnerability
wave) across Crypto/DATs, Quantum/PQC, Cybersecurity/PKI, Exposure/DevSecOps,
and Frontier AI equities. Strictly public: uses only abstract relative weights
and market-level metrics from market_data/.
"""

import logging
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

from graphviz import Digraph
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from tabulate import tabulate

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if PROJECT_ROOT not in sys.path:
  sys.path.insert(0, PROJECT_ROOT)

from reports.report_utils import clean_md
from reports.report_utils import compute_rsi
from reports.report_utils import get_upcoming_earnings
from reports.report_utils import load_macro_snapshot
from reports.report_utils import setup_decision_tree_aesthetics
from reports.report_utils import setup_plot_aesthetics

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

REPORT_DIR = os.path.dirname(os.path.abspath(__file__))
PLOTS_DIR = os.path.join(REPORT_DIR, "plots")
MARKET_DATA_DIR = os.path.join(PROJECT_ROOT, "market_data")
TICKERS_DIR = os.path.join(MARKET_DATA_DIR, "tickers")
TOPICS_DIR = os.path.join(MARKET_DATA_DIR, "topics")
POLITICAL_ODDS_TSV = os.path.join(MARKET_DATA_DIR, "political",
                                  "political_odds.tsv")
REPORT_MD = os.path.join(REPORT_DIR, "REPORT.md")

os.makedirs(PLOTS_DIR, exist_ok=True)

AS_OF_DATE = "2026-11-30"

PILLARS: Dict[str, List[str]] = {
    "Crypto & DATs": [
        "BTC-USD", "ETH-USD", "SOL-USD", "IBIT", "BMNR", "MSTR", "COIN", "MARA"
    ],
    "Quantum & Pure-Play PQC": [
        "IONQ", "QTUM", "RGTI", "QBTS", "QUBT", "HON", "LAES", "ARQQ", "BTQ"
    ],
    "Cybersecurity, HSM & PKI": [
        "CIBR", "HACK", "PANW", "CRWD", "NET", "FTNT", "ZS", "THLLY", "FFIV",
        "OKTA", "AKAM"
    ],
    "AI Vuln, Exposure & DevSecOps": [
        "TENB", "QLYS", "RPD", "VRNS", "GTLB", "FROG", "S", "CHKP"
    ],
    "Frontier AI & Compute": ["ANT", "IBM", "GOOG", "MSFT", "NVDA", "TSM"],
}

BENCHMARKS = ["SPY", "QQQ"]

PILLAR_COLORS: Dict[str, str] = {
    "Crypto & DATs": "#D97706",
    "Quantum & Pure-Play PQC": "#7C3AED",
    "Cybersecurity, HSM & PKI": "#059669",
    "AI Vuln, Exposure & DevSecOps": "#0284C7",
    "Frontier AI & Compute": "#DC2626",
}

CRYPTO_TOPICS: List[str] = [
    "Post-Quantum Cryptography",
    "Lattice Cryptography",
    "AI Cryptanalysis",
    "RSA Factoring",
    "Elliptic Curve Cryptography",
    "P vs BQP",
    "Riemann Hypothesis",
    "AI Formal Math",
    "Crypto Agility",
    "Bitcoin Quantum Resistance",
    "AI Vulnerability Discovery",
    "AI Zero-Day Exploits",
    "Vulnerability Management",
    "Software Supply Chain Security",
    "Agentic AI Security",
    "AI Safety Pause",
]


def _safe_float(val: Any) -> float:
  """Converts a value to float, returning NaN on failure."""
  if val is None:
    return np.nan
  s = str(val).strip()
  if s.lower() in ("", "nan", "none", "n/a", "inf", "-inf"):
    return np.nan
  try:
    return float(s)
  except ValueError:
    return np.nan


def _fmt_price(val: float) -> str:
  """Formats a price value."""
  if pd.isna(val):
    return "—"
  if val >= 1000:
    return f"${val:,.0f}"
  return f"${val:,.2f}"


def _fmt_pct(val: float, decimals: int = 1, signed: bool = True) -> str:
  """Formats a percentage value."""
  if pd.isna(val):
    return "—"
  if signed:
    return f"{val:+.{decimals}f}%"
  return f"{val:.{decimals}f}%"


def _fmt_mcap(val: float) -> str:
  """Formats market capitalization in $B or $T."""
  if pd.isna(val) or val <= 0:
    return "—"
  if val >= 1e12:
    return f"${val / 1e12:.2f}T"
  if val >= 1e9:
    return f"${val / 1e9:.1f}B"
  return f"${val / 1e6:.0f}M"


def _fmt_mult(val: float) -> str:
  """Formats valuation multiples safely."""
  if pd.isna(val) or val <= 0 or val > 500:
    return "—"
  return f"{val:.1f}x"


def load_price_series(ticker: str) -> pd.DataFrame:
  """Loads daily OHLCV prices for a ticker sorted chronologically."""
  path = os.path.join(TICKERS_DIR, ticker, "prices.tsv")
  if not os.path.exists(path):
    logger.warning("Missing prices.tsv for %s", ticker)
    return pd.DataFrame()
  df = pd.read_csv(path, sep="\t")
  if df.empty or "Date" not in df.columns or "Close" not in df.columns:
    return pd.DataFrame()
  df["Date"] = pd.to_datetime(df["Date"])
  df["Close"] = pd.to_numeric(df["Close"], errors="coerce")
  df = df.dropna(subset=["Close"]).sort_values("Date").reset_index(drop=True)
  return df


def load_fundamentals(ticker: str) -> Dict[str, float]:
  """Loads key fundamental metrics from fundamentals.tsv."""
  path = os.path.join(TICKERS_DIR, ticker, "fundamentals.tsv")
  if not os.path.exists(path):
    return {}
  try:
    df = pd.read_csv(path, sep="\t")
  except Exception as exc:  # pylint: disable=broad-except
    logger.warning("Failed reading fundamentals for %s: %s", ticker, exc)
    return {}
  if df.shape[1] < 2:
    return {}
  kv = dict(zip(df.iloc[:, 0].astype(str), df.iloc[:, 1]))
  rev_g = _safe_float(kv.get("revenueGrowth"))
  if not pd.isna(rev_g) and abs(rev_g) < 10:
    rev_g = rev_g * 100.0
  return {
      "Market_Cap": _safe_float(kv.get("marketCap")),
      "Forward_PE": _safe_float(kv.get("forwardPE")),
      "Trailing_PE": _safe_float(kv.get("trailingPE")),
      "Price_to_Sales": _safe_float(kv.get("priceToSalesTrailing12Months")),
      "Rev_Growth_Pct": rev_g,
      "Beta": _safe_float(kv.get("beta")),
  }


def _period_return(df: pd.DataFrame, target_date: pd.Timestamp) -> float:
  """Computes percentage return from nearest date <= target_date to latest."""
  if df.empty or len(df) < 2:
    return np.nan
  prior = df[df["Date"] <= target_date]
  if prior.empty:
    return np.nan
  base = float(prior["Close"].iloc[-1])
  last = float(df["Close"].iloc[-1])
  if base <= 0:
    return np.nan
  return (last / base - 1.0) * 100.0


def build_ticker_metrics() -> Tuple[pd.DataFrame, pd.DataFrame]:
  """Computes quantitative metrics and aligned close matrix for all tickers."""
  rows: List[Dict[str, Any]] = []
  close_map: Dict[str, pd.Series] = {}

  as_of = pd.Timestamp(AS_OF_DATE)
  dt_1w = as_of - pd.Timedelta(days=7)
  dt_1m = as_of - pd.Timedelta(days=30)
  dt_ytd = pd.Timestamp("2025-12-31")

  all_entries: List[Tuple[str, str]] = []
  for pillar, tickers in PILLARS.items():
    for t in tickers:
      all_entries.append((pillar, t))
  for b in BENCHMARKS:
    all_entries.append(("Benchmark", b))

  for pillar, ticker in all_entries:
    df = load_price_series(ticker)
    if df.empty:
      continue
    df = df[df["Date"] <= as_of].copy()
    if df.empty:
      continue

    close_map[ticker] = df.set_index("Date")["Close"]
    last_close = float(df["Close"].iloc[-1])
    ret_1d = ((last_close / float(df["Close"].iloc[-2]) - 1.0) *
              100.0 if len(df) >= 2 else np.nan)
    ret_1w = _period_return(df, dt_1w)
    ret_1m = _period_return(df, dt_1m)
    ret_ytd = _period_return(df, dt_ytd)

    ma200 = df["Close"].rolling(200).mean().iloc[-1]
    dist_200 = ((last_close / ma200 - 1.0) *
                100.0 if not pd.isna(ma200) else np.nan)
    rsi_series = compute_rsi(df["Close"], window=14)
    rsi_14 = float(rsi_series.iloc[-1]) if not rsi_series.empty else np.nan

    high_52w = float(df["Close"].tail(252).max())
    dd_52w = (last_close / high_52w - 1.0) * 100.0 if high_52w > 0 else np.nan

    log_ret = pd.Series(np.log(df["Close"] / df["Close"].shift(1)),
                        index=df.index).dropna()
    vol_20d = (float(log_ret.tail(20).std() * np.sqrt(252) *
                     100.0) if len(log_ret) >= 10 else np.nan)
    vol_1y = (float(log_ret.tail(252).std() * np.sqrt(252) *
                    100.0) if len(log_ret) >= 120 else np.nan)
    sharpe_1y = np.nan
    if len(df) >= 200 and not pd.isna(vol_1y) and vol_1y > 0:
      c1y = df["Close"].tail(252)
      ann_ret = (float(c1y.iloc[-1]) / float(c1y.iloc[0]) - 1.0) * 100.0
      sharpe_1y = (ann_ret - 4.0) / vol_1y

    fund = load_fundamentals(ticker)
    next_earn = get_upcoming_earnings(ticker, TICKERS_DIR)

    rows.append({
        "Pillar": pillar,
        "Ticker": ticker,
        "Close": last_close,
        "Ret_1D": ret_1d,
        "Ret_1W": ret_1w,
        "Ret_1M": ret_1m,
        "Ret_YTD": ret_ytd,
        "DD_52W": dd_52w,
        "RSI_14": rsi_14,
        "Dist_200MA": dist_200,
        "Vol_20D": vol_20d,
        "Sharpe_1Y": sharpe_1y,
        "Market_Cap": fund.get("Market_Cap", np.nan),
        "Forward_PE": fund.get("Forward_PE", np.nan),
        "Price_to_Sales": fund.get("Price_to_Sales", np.nan),
        "Rev_Growth_Pct": fund.get("Rev_Growth_Pct", np.nan),
        "Next_Earnings": next_earn if next_earn else "—",
    })

  metrics_df = pd.DataFrame(rows)
  close_df = pd.DataFrame(close_map).sort_index()
  return metrics_df, close_df


def compute_ewma_corr(returns_df: pd.DataFrame,
                      decay: float = 0.94) -> pd.DataFrame:
  """Computes RiskMetrics EWMA correlation matrix over daily returns."""
  clean = returns_df.dropna(how="all").fillna(0.0)
  n = len(clean)
  if n < 20:
    return returns_df.corr()
  weights = np.array([(1 - decay) * (decay**i) for i in range(n - 1, -1, -1)])
  weights = weights / weights.sum()
  vals = clean.values
  means = np.average(vals, axis=0, weights=weights)
  centered = vals - means
  cov = (centered.T * weights) @ centered
  stds = np.sqrt(np.diag(cov))
  denom = np.outer(stds, stds)
  corr = np.divide(cov, denom, out=np.zeros_like(cov), where=denom > 0)
  np.fill_diagonal(corr, 1.0)
  return pd.DataFrame(corr, index=clean.columns, columns=clean.columns)


def load_polymarket_crypto_math() -> pd.DataFrame:
  """Loads latest snapshot and history for crypto/math/AI Polymarket odds."""
  if not os.path.exists(POLITICAL_ODDS_TSV):
    return pd.DataFrame()
  df = pd.read_csv(POLITICAL_ODDS_TSV, sep="\t")
  df["Date"] = pd.to_datetime(df["Date"])
  target_keys = [
      "rsa_2048_factored",
      "btc_replace_sha256_2026",
      "ai_math_problems_2026",
      "next_millennium_ai",
      "cmi_riemann_solved",
      "anthropic_q4_rev",
      "anthropic_vs_openai_val_2026",
      "btc_price_2026",
      "eth_price_2026",
      "ai_bubble_burst",
      "fed_decision_dec_2026",
  ]
  return df[df["Key"].isin(target_keys)].copy()


def load_topic_stats() -> pd.DataFrame:
  """Summarizes news volume, recent Nov surge, and sentiment for new topics."""
  rows: List[Dict[str, Any]] = []
  as_of = pd.Timestamp(AS_OF_DATE)
  nov_start = pd.Timestamp("2026-11-01")
  shock_start = pd.Timestamp("2026-11-18")

  for topic in CRYPTO_TOPICS:
    path = os.path.join(TOPICS_DIR, topic, "news.tsv")
    if not os.path.exists(path):
      rows.append({
          "Topic": topic,
          "Total_Articles": 0,
          "Nov_2026": 0,
          "Shock_Window_Nov18_30": 0,
          "Avg_Sent_Nov": 0.0,
      })
      continue
    try:
      df = pd.read_csv(path, sep="\t")
      df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
      df = df.dropna(subset=["Date"])
      nov = df[(df["Date"] >= nov_start) & (df["Date"] <= as_of)]
      shock = df[(df["Date"] >= shock_start) & (df["Date"] <= as_of)]
      sent = (float(pd.to_numeric(nov["Sentiment"], errors="coerce").mean())
              if not nov.empty and "Sentiment" in nov.columns else 0.0)
      rows.append({
          "Topic": topic,
          "Total_Articles": len(df),
          "Nov_2026": len(nov),
          "Shock_Window_Nov18_30": len(shock),
          "Avg_Sent_Nov": 0.0 if pd.isna(sent) else sent,
      })
    except Exception as exc:  # pylint: disable=broad-except
      logger.warning("Failed reading topic %s: %s", topic, exc)

  return pd.DataFrame(rows).sort_values("Shock_Window_Nov18_30",
                                        ascending=False)


def plot_shock_timeline(close_df: pd.DataFrame) -> str:
  """Plot 1: Oct 15 - Nov 30, 2026 normalized composite trajectories."""
  setup_plot_aesthetics()
  win = close_df[(close_df.index >= "2026-10-15") &
                 (close_df.index <= AS_OF_DATE)].ffill()

  groups = {
      "Cyber Leaders (NET, PANW, CIBR)": ["NET", "PANW", "CIBR"],
      "Quantum Leaders (IONQ, QTUM)": ["IONQ", "QTUM"],
      "AI Vuln & PKI (TENB, FFIV, THLLY)": ["TENB", "FFIV", "THLLY"],
      "Spot Bitcoin (IBIT)": ["IBIT"],
      "Corporate Crypto Treasuries (BMNR, MSTR)": ["BMNR", "MSTR"],
      "S&P 500 Benchmark (SPY)": ["SPY"],
  }
  colors = {
      "Cyber Leaders (NET, PANW, CIBR)": "#059669",
      "Quantum Leaders (IONQ, QTUM)": "#7C3AED",
      "AI Vuln & PKI (TENB, FFIV, THLLY)": "#0284C7",
      "Spot Bitcoin (IBIT)": "#D97706",
      "Corporate Crypto Treasuries (BMNR, MSTR)": "#B91C1C",
      "S&P 500 Benchmark (SPY)": "#475569",
  }

  fig, ax = plt.subplots(figsize=(12.5, 6.2))
  for label, cols in groups.items():
    avail = [c for c in cols if c in win.columns]
    if not avail:
      continue
    sub = win[avail].dropna(how="all")
    normed = sub.div(sub.bfill().iloc[0]) * 100.0
    comp = normed.mean(axis=1)
    lw = 2.6 if "Cyber" in label or "Crypto" in label else 2.0
    ls = "--" if "SPY" in label else "-"
    ax.plot(comp.index,
            comp.values,
            label=f"{label} ({comp.iloc[-1] - 100:+.1f}%)",
            color=colors[label],
            linewidth=lw,
            linestyle=ls)

  events = [
      ("2026-11-19", "ANT IPO\n($107B+)", 0.97, "right"),
      ("2026-11-20", "Riemann\nLean Proof", 0.81, "right"),
      ("2026-11-23", "CRWD+ZS\n$43.9B Deal", 0.97, "left"),
      ("2026-11-30", "Anthropic 4 Lattice\nPapers + 6W Pause", 0.67, "right"),
  ]
  for dt_str, txt, yfrac, align in events:
    dt = pd.Timestamp(dt_str)
    ax.axvline(dt, color="#334155", linestyle=":", linewidth=1.2, alpha=0.8)
    ax.text(dt,
            ax.get_ylim()[0] + (ax.get_ylim()[1] - ax.get_ylim()[0]) * yfrac,
            f" {txt} ",
            fontsize=8.3,
            fontweight="bold",
            color="#1E293B",
            va="top",
            ha=align,
            bbox={
                "boxstyle": "round,pad=0.25",
                "facecolor": "#F8FAFC",
                "edgecolor": "#CBD5E1",
                "alpha": 0.92,
            })

  ax.axhline(100, color="#94A3B8", linewidth=1.0, linestyle="-")
  ax.set_title(
      "Late-November 2026 Cryptographic & AI-Security Shock: Cross-Sector "
      "Divergence (Base 100 = Oct 15, 2026)",
      fontsize=13,
      fontweight="bold",
      pad=14)
  ax.set_ylabel("Normalized Index (Oct 15, 2026 = 100)")
  ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
  ax.legend(loc="lower left", fontsize=9.2, frameon=True, facecolor="white")
  fig.tight_layout()
  out = os.path.join(PLOTS_DIR, "01_nov2026_shock_timeline.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/01_nov2026_shock_timeline.png"


def plot_nov30_divergence(metrics_df: pd.DataFrame) -> str:
  """Plot 2: Side-by-side 1D (Nov 30) and 1W (Nov 23-30) performance bars."""
  setup_plot_aesthetics()
  watchlist = [
      "BTQ", "LAES", "ARQQ", "ANT", "NET", "PANW", "ZS", "CRWD", "QBTS", "GOOG",
      "IONQ", "RGTI", "HACK", "CIBR", "TENB", "QTUM", "FFIV", "THLLY", "IBM",
      "MSTR", "IBIT", "COIN", "BMNR"
  ]
  sub = metrics_df[metrics_df["Ticker"].isin(watchlist)].copy()
  sub = sub.sort_values("Ret_1D", ascending=True)

  fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 8.0), sharey=True)

  c1 = [PILLAR_COLORS.get(p, "#64748B") for p in sub["Pillar"]]
  ax1.barh(sub["Ticker"], sub["Ret_1D"], color=c1, alpha=0.9)
  ax1.axvline(0, color="#1E293B", linewidth=1.0)
  for idx, (_, row) in enumerate(sub.iterrows()):
    v = row["Ret_1D"]
    if not pd.isna(v):
      offset = 0.4 if v >= 0 else -0.4
      ha = "left" if v >= 0 else "right"
      ax1.text(v + offset, idx, f"{v:+.1f}%", va="center", ha=ha, fontsize=8.4)
  ax1.set_title("Nov 30, 2026 Single-Day Reaction (%)",
                fontsize=11.5,
                fontweight="bold")
  ax1.set_xlabel("1-Day Return (%)")
  xmin1, xmax1 = ax1.get_xlim()
  ax1.set_xlim(xmin1 - 2.5, xmax1 + 4.5)

  ax2.barh(sub["Ticker"], sub["Ret_1W"], color=c1, alpha=0.85)
  ax2.axvline(0, color="#1E293B", linewidth=1.0)
  for idx, (_, row) in enumerate(sub.iterrows()):
    v = row["Ret_1W"]
    if not pd.isna(v):
      offset = 0.6 if v >= 0 else -0.6
      ha = "left" if v >= 0 else "right"
      ax2.text(v + offset, idx, f"{v:+.1f}%", va="center", ha=ha, fontsize=8.4)
  ax2.set_title("Trailing 1-Week Reaction (Nov 23–30, %)",
                fontsize=11.5,
                fontweight="bold")
  ax2.set_xlabel("1-Week Return (%)")
  xmin2, xmax2 = ax2.get_xlim()
  ax2.set_xlim(xmin2 - 4.5, xmax2 + 6.5)

  handles = [
      plt.Rectangle((0, 0), 1, 1, color=col, label=name)
      for name, col in PILLAR_COLORS.items()
  ]
  fig.legend(handles=handles,
             loc="lower center",
             ncol=5,
             fontsize=8.8,
             frameon=False,
             bbox_to_anchor=(0.5, -0.01))
  fig.suptitle(
      "Market Verdict on the Cryptographic Shockwave: Winners vs. Losers "
      "(Nov 30, 2026)",
      fontsize=13.5,
      fontweight="bold",
      y=0.99)
  fig.tight_layout(rect=(0.0, 0.04, 1.0, 0.96))
  out = os.path.join(PLOTS_DIR, "02_nov30_divergence_bars.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/02_nov30_divergence_bars.png"


def plot_polymarket_tail_risk(poly_df: pd.DataFrame) -> str:
  """Plot 3: Live Polymarket cryptographic and AI formal-math odds."""
  setup_plot_aesthetics()
  fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.6))

  short_date = {
      "December 31, 2026": "RSA-2048\nDec 2026",
      "March 31, 2027": "RSA-2048\nMar 2027",
      "December 31, 2027": "RSA-2048\nDec 2027",
      "December 31, 2028": "RSA-2048\nDec 2028",
  }
  rsa = poly_df[poly_df["Key"] == "rsa_2048_factored"].copy()
  latest_bars: List[Tuple[str, float, str]] = []
  if not rsa.empty:
    for outcome, grp in rsa.groupby("Outcome"):
      prob = float(grp.sort_values("Date")["Prob"].iloc[-1]) * 100.0
      lbl = short_date.get(str(outcome), f"RSA-2048\n{outcome}")
      latest_bars.append((lbl, prob, "#DC2626"))
  btc_sha = poly_df[poly_df["Key"] == "btc_replace_sha256_2026"]
  if not btc_sha.empty:
    prob = float(btc_sha.sort_values("Date")["Prob"].iloc[-1]) * 100.0
    latest_bars.append(("BTC SHA-256\n2026", prob, "#D97706"))

  order_map = {
      "RSA-2048\nDec 2026": 1,
      "RSA-2048\nMar 2027": 2,
      "RSA-2048\nDec 2027": 3,
      "RSA-2048\nDec 2028": 4,
      "BTC SHA-256\n2026": 5,
  }
  latest_bars.sort(key=lambda x: order_map.get(x[0], 99))
  if latest_bars:
    labels = [b[0] for b in latest_bars]
    vals = [b[1] for b in latest_bars]
    cols = [b[2] for b in latest_bars]
    bars = ax1.bar(labels, vals, color=cols, alpha=0.88, width=0.55)
    for rect, v in zip(bars, vals):
      ax1.text(rect.get_x() + rect.get_width() / 2.0,
               v + 0.6,
               f"{v:.1f}%",
               ha="center",
               va="bottom",
               fontsize=9.5,
               fontweight="bold")
  ax1.set_ylim(0, 30)
  ax1.set_ylabel("Polymarket Implied Probability (%)")
  ax1.set_title("Cryptographic Tail-Risk Term Structure (Nov 30, 2026)",
                fontsize=11.5,
                fontweight="bold")
  ax1.tick_params(axis="x", labelsize=9.2)

  # Right panel: AI Formal Math / Millennium Prize odds
  math_bars: List[Tuple[str, float, str]] = []
  nxt = poly_df[poly_df["Key"] == "next_millennium_ai"]
  if not nxt.empty:
    for outcome in [
        "Riemann Hypothesis", "Birch and Swinnerton-Dyer", "P versus NP",
        "Yang-Mills", "No solution by Dec 31, 2027"
    ]:
      sub = nxt[nxt["Outcome"] == outcome]
      if not sub.empty:
        prob = float(sub.sort_values("Date")["Prob"].iloc[-1]) * 100.0
        col = "#7C3AED" if "Riemann" in outcome else (
            "#64748B" if "No solution" in outcome else "#0284C7")
        short = outcome.replace("Birch and Swinnerton-Dyer", "BSD Conjecture")
        short = short.replace("No solution by Dec 31, 2027", "None by Dec 2027")
        math_bars.append((short, prob, col))
  cmi = poly_df[(poly_df["Key"] == "cmi_riemann_solved") &
                (poly_df["Outcome"] == "December 31, 2027")]
  if not cmi.empty:
    prob = float(cmi.sort_values("Date")["Prob"].iloc[-1]) * 100.0
    math_bars.append(("CMI Official RH\nby Dec 2027", prob, "#059669"))

  if math_bars:
    math_bars.sort(key=lambda x: x[1])
    y_lbls = [m[0] for m in math_bars]
    y_vals = [m[1] for m in math_bars]
    y_cols = [m[2] for m in math_bars]
    ax2.barh(y_lbls, y_vals, color=y_cols, alpha=0.88)
    for idx, v in enumerate(y_vals):
      ax2.text(v + 1.0,
               idx,
               f"{v:.1f}%",
               va="center",
               ha="left",
               fontsize=9.2,
               fontweight="bold")
  ax2.set_xlim(0, 72)
  ax2.set_xlabel("Polymarket Implied Probability (%)")
  ax2.set_title("AI Formal-Math & Millennium Prize Markets (Nov 30, 2026)",
                fontsize=11.5,
                fontweight="bold")

  fig.suptitle(
      "Prediction-Market Pricing of Cryptanalysis & AI Formal-Math Velocity",
      fontsize=13.5,
      fontweight="bold",
      y=0.99)
  fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.95))
  out = os.path.join(PLOTS_DIR, "03_polymarket_tail_risk.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/03_polymarket_tail_risk.png"


def plot_ewma_correlation(close_df: pd.DataFrame) -> Tuple[str, pd.DataFrame]:
  """Plot 4: EWMA cross-pillar correlation heatmap (lambda=0.94)."""
  setup_plot_aesthetics()
  selected = [
      "IBIT", "BMNR", "MSTR", "COIN", "IONQ", "QTUM", "RGTI", "QBTS", "CIBR",
      "PANW", "NET", "CRWD", "THLLY", "FFIV", "TENB", "IBM", "GOOG", "NVDA",
      "SPY"
  ]
  avail = [t for t in selected if t in close_df.columns]
  rets = pd.DataFrame(np.log(close_df[avail] / close_df[avail].shift(1)),
                      index=close_df.index).tail(180)
  corr = compute_ewma_corr(rets, decay=0.94)

  fig, ax = plt.subplots(figsize=(12.2, 9.8))
  mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
  sns.heatmap(corr,
              mask=mask,
              annot=True,
              fmt=".2f",
              cmap="RdBu_r",
              center=0.0,
              vmin=-0.6,
              vmax=1.0,
              linewidths=0.5,
              annot_kws={"size": 8.0},
              cbar_kws={"shrink": 0.78},
              ax=ax)
  ax.set_title(
      "EWMA Cross-Pillar Return Correlation Matrix (λ = 0.94, Trailing 180D "
      "thru Nov 30, 2026)",
      fontsize=13,
      fontweight="bold",
      pad=14)
  fig.tight_layout()
  out = os.path.join(PLOTS_DIR, "04_ewma_correlation_heatmap.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/04_ewma_correlation_heatmap.png", corr


def plot_technical_regime(metrics_df: pd.DataFrame) -> str:
  """Plot 5: RSI (14D) vs Distance to 200DMA technical regime map."""
  setup_plot_aesthetics()
  sub = metrics_df[(metrics_df["Pillar"] != "Benchmark") &
                   metrics_df["RSI_14"].notna() &
                   metrics_df["Dist_200MA"].notna()].copy()

  fig, ax = plt.subplots(figsize=(12.2, 7.0))
  ax.axhspan(0, 35, color="#FEF3C7", alpha=0.25)
  ax.axhspan(70, 102, color="#FEE2E2", alpha=0.25)
  ax.axvline(0, color="#334155", linestyle="--", linewidth=1.2)
  ax.axhline(50, color="#94A3B8", linestyle=":", linewidth=1.0)

  nudges: Dict[str, Tuple[int, int]] = {
      "HON": (-28, -11),
      "IBM": (6, 5),
      "TSM": (6, 4),
      "QTUM": (-36, -10),
      "QUBT": (6, 4),
      "RGTI": (-30, -10),
      "COIN": (6, -10),
      "BMNR": (6, -10),
      "IONQ": (6, 5),
      "ETH-USD": (-48, 5),
      "BTC-USD": (6, -10),
      "SOL-USD": (-48, 4),
      "GOOG": (6, 5),
      "ARQQ": (-34, -10),
  }

  for pillar, grp in sub.groupby("Pillar"):
    ax.scatter(grp["Dist_200MA"],
               grp["RSI_14"],
               s=95,
               color=PILLAR_COLORS.get(str(pillar), "#64748B"),
               alpha=0.88,
               edgecolors="white",
               linewidth=0.8,
               label=pillar)
    for _, r in grp.iterrows():
      dx, dy = nudges.get(str(r["Ticker"]), (5, 4))
      ax.annotate(r["Ticker"], (r["Dist_200MA"], r["RSI_14"]),
                  xytext=(dx, dy),
                  textcoords="offset points",
                  fontsize=8.1,
                  fontweight="bold",
                  color="#1E293B")

  ax.set_title(
      "Technical Regime Map: 14-Day RSI vs. Distance to 200-Day Moving "
      "Average (Nov 30, 2026)",
      fontsize=13,
      fontweight="bold",
      pad=12)
  ax.set_xlabel("Distance to 200-Day Moving Average (%)")
  ax.set_ylabel("14-Day RSI")
  ax.set_ylim(10, 102)
  ax.legend(loc="lower right", fontsize=9.0, frameon=True, facecolor="white")
  fig.tight_layout()
  out = os.path.join(PLOTS_DIR, "05_technical_regime_map.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/05_technical_regime_map.png"


def plot_risk_return_frontier(metrics_df: pd.DataFrame) -> str:
  """Plot 6: 1Y Sharpe Ratio vs 20D Annualized Volatility."""
  setup_plot_aesthetics()
  sub = metrics_df[(metrics_df["Pillar"] != "Benchmark") &
                   metrics_df["Sharpe_1Y"].notna() &
                   metrics_df["Vol_20D"].notna()].copy()
  sub["Vol_Plot"] = sub["Vol_20D"].clip(upper=160)

  fig, ax = plt.subplots(figsize=(12.2, 7.0))
  ax.axhline(0, color="#334155", linestyle="--", linewidth=1.1)
  ax.axhline(1.0, color="#059669", linestyle=":", linewidth=1.0, alpha=0.8)

  nudges: Dict[str, Tuple[int, int]] = {
      "IBM": (-26, -10),
      "BTC-USD": (5, -10),
      "GOOG": (5, 5),
      "BMNR": (-34, -10),
      "QUBT": (6, 4),
      "IONQ": (6, 5),
      "QBTS": (-34, -10),
      "RGTI": (6, -9),
      "BTQ": (-28, 4),
      "LAES": (-30, -10),
      "ARQQ": (-34, 4),
  }

  for pillar, grp in sub.groupby("Pillar"):
    col = PILLAR_COLORS.get(str(pillar), "#64748B")
    ax.scatter(grp["Vol_Plot"],
               grp["Sharpe_1Y"],
               s=95,
               color=col,
               alpha=0.85,
               edgecolors="white",
               linewidth=0.8,
               label=pillar)
    # Pillar centroid star
    ax.scatter(grp["Vol_Plot"].mean(),
               grp["Sharpe_1Y"].mean(),
               s=260,
               marker="*",
               color=col,
               edgecolors="#0F172A",
               linewidth=0.9,
               zorder=5)
    for _, r in grp.iterrows():
      dx, dy = nudges.get(str(r["Ticker"]), (5, 4))
      ax.annotate(r["Ticker"], (r["Vol_Plot"], r["Sharpe_1Y"]),
                  xytext=(dx, dy),
                  textcoords="offset points",
                  fontsize=8.1,
                  color="#1E293B")

  ax.set_title(
      "Risk-Adjusted Frontier: 1Y Sharpe Ratio vs. 20D Annualized Volatility "
      "(Star Marker = Pillar Mean)",
      fontsize=13,
      fontweight="bold",
      pad=12)
  ax.set_xlabel("20-Day Annualized Realized Volatility (%, capped at 160%)")
  ax.set_ylabel("1-Year Annualized Sharpe Ratio")
  ax.set_xlim(-2, 168)
  ax.legend(loc="upper right", fontsize=9.0, frameon=True, facecolor="white")
  fig.tight_layout()
  out = os.path.join(PLOTS_DIR, "06_risk_return_frontier.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/06_risk_return_frontier.png"


def plot_news_velocity(topic_df: pd.DataFrame) -> str:
  """Plot 7: News velocity & sentiment across freshly backfilled topics."""
  setup_plot_aesthetics()
  df = topic_df.sort_values("Nov_2026", ascending=True).copy()

  fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 6.4), sharey=True)
  ax1.barh(df["Topic"],
           df["Nov_2026"],
           color="#94A3B8",
           alpha=0.65,
           label="Full Nov 2026")
  ax1.barh(df["Topic"],
           df["Shock_Window_Nov18_30"],
           color="#2563EB",
           alpha=0.92,
           label="Nov 18–30 Shock Window")
  for idx, (_, r) in enumerate(df.iterrows()):
    ax1.text(r["Nov_2026"] + 0.8,
             idx,
             f"{int(r['Shock_Window_Nov18_30'])}/{int(r['Nov_2026'])}",
             va="center",
             fontsize=8.3)
  ax1.set_title("Article Count (Nov 18–30 / Full Nov 2026)",
                fontsize=11.5,
                fontweight="bold")
  ax1.set_xlabel("Indexed Articles")
  ax1.legend(loc="lower right", fontsize=8.8)

  sent_cols = [
      "#059669" if s >= 0.02 else ("#DC2626" if s <= -0.02 else "#64748B")
      for s in df["Avg_Sent_Nov"]
  ]
  ax2.barh(df["Topic"], df["Avg_Sent_Nov"], color=sent_cols, alpha=0.88)
  ax2.axvline(0, color="#1E293B", linewidth=1.0)
  ax2.set_title("Mean Headline Sentiment Polarity (Nov 2026)",
                fontsize=11.5,
                fontweight="bold")
  ax2.set_xlabel("TextBlob Polarity (-1 to +1)")

  fig.suptitle(
      "Newly Tracked Cryptography, Formal-Math & AI-Vulnerability Topic "
      "Velocity (Nov 2026)",
      fontsize=13,
      fontweight="bold",
      y=0.99)
  fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.95))
  out = os.path.join(PLOTS_DIR, "07_news_velocity_sentiment.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/07_news_velocity_sentiment.png"


def plot_decision_tree() -> str:
  """Plot 8: Strategic scenario decision tree for 2027 cryptographic regimes."""
  dot = Digraph(comment="AI Cryptanalysis & Cyber Defense Decision Tree")
  setup_decision_tree_aesthetics(dot)
  dot.attr(rankdir="TB", size="13,9!", dpi="240", nodesep="0.35", ranksep="0.6")

  dot.node(
      "ROOT",
      "Nov 30, 2026 Inflection\nAnthropic Lattice Papers + Riemann Lean Proof\n"
      "+ CNSA 2.0 (Jan 1, 2027) + AI Zero-Day Wave",
      fillcolor="#1E293B",
      fontcolor="white",
      shape="box",
      style="rounded,filled",
  )

  dot.node(
      "S1",
      "Scenario A (50% Base)\nTheoretical Only;\nOrderly CNSA 2.0 & Bug-Burning",
      fillcolor="#DCFCE7",
      color="#15803D",
      style="rounded,filled",
  )
  dot.node(
      "S2",
      "Scenario B (25%)\nStructured Lattice Tightens;\nNIST Pivots to HQC/SLH-DSA",
      fillcolor="#DBEAFE",
      color="#1D4ED8",
      style="rounded,filled",
  )
  dot.node(
      "S3",
      "Scenario C (12%)\nAI Classical Factoring / ECC\nBreakthrough (RSA/BTC Shock)",
      fillcolor="#FEE2E2",
      color="#B91C1C",
      style="rounded,filled",
  )
  dot.node(
      "S4",
      "Scenario D (8%)\nFault-Tolerant Quantum\nPull-Forward (Q-Day < 2030)",
      fillcolor="#F3E8FF",
      color="#7E22CE",
      style="rounded,filled",
  )
  dot.node(
      "S5",
      "Scenario E (5%)\nP = BQP Dequantization\nShock (Tail Risk)",
      fillcolor="#FEF3C7",
      color="#B45309",
      style="rounded,filled",
  )

  dot.node(
      "A1",
      "OW: Cyber/PKI (CIBR, PANW, NET, THLLY)\n"
      "OW: Vuln/DevSecOps (TENB, FROG, QLYS)\n"
      "Neutral: IBIT / IONQ (avoid BMNR leverage)",
      fillcolor="#F0FDF4",
      color="#16A34A",
      style="rounded,filled",
  )
  dot.node(
      "A2",
      "MAX OW: Crypto-Agility (NET, PANW, FFIV)\n"
      "OW: HSM Refresh (THLLY, IBM) + Hash-PQ ETH\n"
      "UW: Rigid single-scheme PQC hardware",
      fillcolor="#EFF6FF",
      color="#2563EB",
      style="rounded,filled",
  )
  dot.node(
      "A3",
      "EXIT/HEDGE: Crypto & DATs (IBIT, BMNR, MSTR)\n"
      "MAX OW: Emergency PKI/TLS (NET, PANW, THLLY)\n"
      "OW: Sovereign Cyber & Frontier AI (ANT, GOOG)",
      fillcolor="#FEF2F2",
      color="#DC2626",
      style="rounded,filled",
  )
  dot.node(
      "A4",
      "MAX OW: Quantum Hardware (IONQ, QTUM, HON)\n"
      "OW: QKD / PQC Silicon (LAES, THLLY, IBM)\n"
      "UW: Unmigrated Legacy Crypto (BTC P2PK)",
      fillcolor="#FAF5FF",
      color="#9333EA",
      style="rounded,filled",
  )
  dot.node(
      "A5",
      "EXIT: Pure-Play Quantum (IONQ, RGTI, QBTS)\n"
      "EXIT: Classical-Crypto Assets (BTC, ETH)\n"
      "MAX OW: Classical Compute + Cyber (NVDA, NET)",
      fillcolor="#FFFBEB",
      color="#D97706",
      style="rounded,filled",
  )

  for s, a in [("S1", "A1"), ("S2", "A2"), ("S3", "A3"), ("S4", "A4"),
               ("S5", "A5")]:
    dot.edge("ROOT", s)
    dot.edge(s, a)

  out_base = os.path.join(PLOTS_DIR, "08_scenario_decision_tree")
  dot.render(out_base, format="png", cleanup=True)
  return "plots/08_scenario_decision_tree.png"


def plot_pillar_ytd_and_drawdown(metrics_df: pd.DataFrame) -> str:
  """Plot 9: Pillar-level YTD return vs 52-week drawdown comparison."""
  setup_plot_aesthetics()
  sub = metrics_df[metrics_df["Pillar"] != "Benchmark"].copy()
  order = [
      "Cybersecurity, HSM & PKI",
      "AI Vuln, Exposure & DevSecOps",
      "Frontier AI & Compute",
      "Quantum & Pure-Play PQC",
      "Crypto & DATs",
  ]
  agg = sub.groupby("Pillar")[["Ret_YTD", "DD_52W", "Dist_200MA"]].mean()
  agg = agg.reindex([p for p in order if p in agg.index])

  fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2), sharey=True)
  cols = [PILLAR_COLORS.get(str(p), "#64748B") for p in agg.index]

  ax1.barh(agg.index, agg["Ret_YTD"], color=cols, alpha=0.9)
  ax1.axvline(0, color="#1E293B", linewidth=1.0)
  for idx, v in enumerate(agg["Ret_YTD"]):
    off = 1.8 if v >= 0 else -1.8
    ha = "left" if v >= 0 else "right"
    ax1.text(v + off,
             idx,
             f"{v:+.1f}%",
             va="center",
             ha=ha,
             fontsize=9.2,
             fontweight="bold")
  ax1.set_title("Mean Pillar YTD Return (%)", fontsize=11.5, fontweight="bold")
  ax1.set_xlabel("YTD Return (%)")
  ax1.set_xlim(-60, 82)

  ax2.barh(agg.index, agg["DD_52W"], color=cols, alpha=0.72)
  ax2.axvline(0, color="#1E293B", linewidth=1.0)
  for idx, v in enumerate(agg["DD_52W"]):
    ax2.text(v - 1.5,
             idx,
             f"{v:.1f}%",
             va="center",
             ha="right",
             fontsize=9.2,
             fontweight="bold")
  ax2.set_title("Mean 52-Week High Drawdown (%)",
                fontsize=11.5,
                fontweight="bold")
  ax2.set_xlabel("Drawdown from 52W High (%)")
  ax2.set_xlim(-72, 8)

  fig.suptitle(
      "Structural Dispersion: Cyber & Exposure Near Highs vs. Crypto & "
      "Quantum Drawdowns",
      fontsize=13.2,
      fontweight="bold",
      y=0.99)
  fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.94))
  out = os.path.join(PLOTS_DIR, "09_pillar_ytd_and_drawdown.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/09_pillar_ytd_and_drawdown.png"


def plot_crypto_dat_reflexivity(close_df: pd.DataFrame) -> str:
  """Plot 10: Spot Crypto vs Levered DAT Wrappers vs Cyber Counterweight."""
  setup_plot_aesthetics()
  win = close_df[(close_df.index >= "2026-10-01") &
                 (close_df.index <= AS_OF_DATE)].ffill()
  series_cfg = [
      ("CIBR", "CIBR (Cyber ETF Counterweight)", "#059669", 2.4, "-"),
      ("BTC-USD", "BTC-USD (Spot Bitcoin)", "#F59E0B", 2.1, "--"),
      ("IBIT", "IBIT (Spot BTC ETF)", "#D97706", 2.1, "-"),
      ("ETH-USD", "ETH-USD (Spot Ether)", "#3B82F6", 2.0, "--"),
      ("MSTR", "MSTR (Strategy BTC Treasury)", "#DC2626", 2.2, "-"),
      ("BMNR", "BMNR (Bitmine ETH Treasury)", "#991B1B", 2.2, "-"),
  ]

  fig, ax = plt.subplots(figsize=(12.2, 5.8))
  for ticker, label, col, lw, ls in series_cfg:
    if ticker not in win.columns:
      continue
    s = win[ticker].dropna()
    if s.empty:
      continue
    norm = s / s.iloc[0] * 100.0
    ax.plot(norm.index,
            norm.values,
            label=f"{label} ({norm.iloc[-1] - 100:+.1f}%)",
            color=col,
            linewidth=lw,
            linestyle=ls)

  ax.axhline(100, color="#94A3B8", linewidth=1.0)
  ax.axvline(pd.Timestamp("2026-11-20"),
             color="#334155",
             linestyle=":",
             linewidth=1.2)
  ax.text(pd.Timestamp("2026-11-20"),
          108,
          " Nov 20–30 Math/Crypto Shock",
          fontsize=8.6,
          fontweight="bold",
          color="#1E293B")
  ax.set_title(
      "DAT Reflexivity Audit: Spot Crypto vs. Levered Treasuries vs. Cyber "
      "(Oct 1 – Nov 30, 2026)",
      fontsize=13,
      fontweight="bold",
      pad=12)
  ax.set_ylabel("Normalized Price (Oct 1, 2026 = 100)")
  ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
  ax.legend(loc="lower left", fontsize=9.0, frameon=True, facecolor="white")
  fig.tight_layout()
  out = os.path.join(PLOTS_DIR, "10_crypto_dat_reflexivity.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/10_crypto_dat_reflexivity.png"


def plot_valuation_vs_growth(metrics_df: pd.DataFrame) -> str:
  """Plot 11: Forward P/E vs Revenue Growth across Cyber, AI & Quantum."""
  setup_plot_aesthetics()
  sub = metrics_df[(metrics_df["Pillar"] != "Benchmark") &
                   metrics_df["Forward_PE"].notna() &
                   metrics_df["Rev_Growth_Pct"].notna()].copy()
  sub = sub[(sub["Forward_PE"] > 0) & (sub["Forward_PE"] <= 190) &
            (sub["Rev_Growth_Pct"] > -30) & (sub["Rev_Growth_Pct"] <= 150)]

  fig, ax = plt.subplots(figsize=(12.0, 6.4))
  ax.axvline(15, color="#94A3B8", linestyle=":", linewidth=1.0)
  ax.axhline(30, color="#94A3B8", linestyle=":", linewidth=1.0)

  nudges: Dict[str, Tuple[int, int]] = {
      "NVDA": (6, -10),
      "TSM": (6, 4),
      "GOOG": (6, -10),
      "IBM": (-24, -10),
      "CHKP": (-32, -10),
      "TENB": (6, 4),
      "QLYS": (-32, 4),
      "FFIV": (6, -8),
      "HON": (-2, 10),
      "MSTR": (6, 5),
      "BMNR": (-34, -10),
  }

  for pillar, grp in sub.groupby("Pillar"):
    sizes = np.clip(grp["Market_Cap"].fillna(1e10) / 1e10, 4, 80) * 6 + 60
    ax.scatter(grp["Rev_Growth_Pct"],
               grp["Forward_PE"],
               s=sizes,
               color=PILLAR_COLORS.get(str(pillar), "#64748B"),
               alpha=0.82,
               edgecolors="white",
               linewidth=0.9,
               label=pillar)
    for _, r in grp.iterrows():
      dx, dy = nudges.get(str(r["Ticker"]), (5, 4))
      ax.annotate(r["Ticker"], (r["Rev_Growth_Pct"], r["Forward_PE"]),
                  xytext=(dx, dy),
                  textcoords="offset points",
                  fontsize=8.2,
                  fontweight="bold",
                  color="#1E293B")

  ax.set_title(
      "Valuation vs. Revenue Growth (Bubble Size = Market Cap, Nov 30, 2026)",
      fontsize=13,
      fontweight="bold",
      pad=12)
  ax.set_xlabel("Trailing YoY Revenue Growth (%)")
  ax.set_ylabel("Forward P/E Multiple (x)")
  ax.legend(loc="upper right",
            fontsize=8.8,
            frameon=True,
            facecolor="white",
            markerscale=0.65)
  fig.tight_layout()
  out = os.path.join(PLOTS_DIR, "11_valuation_vs_growth.png")
  fig.savefig(out, dpi=220)
  plt.close(fig)
  return "plots/11_valuation_vs_growth.png"


def plot_sleeve_allocations() -> str:
  """Plot 12: Stylized 100% relative sleeve templates across pillars."""
  setup_plot_aesthetics()
  templates = [
      "Asymmetric High-Beta Sleeve",
      "Balanced Thematic Barbell",
      "Defensive Crypto-Agility Core",
  ]
  buckets = [
      ("Broad Cyber ETFs (CIBR, HACK)", [15, 25, 35], "#059669"),
      ("PKI, Edge TLS & HSM (PANW, NET, THLLY, FFIV, IBM)", [25, 30,
                                                             35], "#10B981"),
      ("AI Vuln & DevSecOps (TENB, QLYS, FROG, GTLB, S)", [15, 15,
                                                           15], "#0284C7"),
      ("Quantum Leaders (QTUM, IONQ, HON)", [20, 15, 5], "#7C3AED"),
      ("Frontier AI Formal Math (ANT, GOOG, MSFT)", [15, 10, 10], "#DC2626"),
      ("Spot Crypto (IBIT, ex-DATs)", [10, 5, 0], "#D97706"),
  ]

  fig, ax = plt.subplots(figsize=(12.2, 4.4))
  left = np.zeros(len(templates))
  for label, vals, col in buckets:
    arr = np.array(vals, dtype=float)
    ax.barh(templates,
            arr,
            left=left,
            color=col,
            alpha=0.9,
            height=0.52,
            edgecolor="white",
            linewidth=1.2,
            label=label)
    for i, v in enumerate(arr):
      if v >= 5:
        ax.text(left[i] + v / 2.0,
                i,
                f"{int(v)}%",
                ha="center",
                va="center",
                color="white",
                fontsize=9.2,
                fontweight="bold")
    left += arr

  ax.set_xlim(0, 100)
  ax.set_xlabel("Relative Sleeve Weight (%)")
  ax.set_title(
      "Abstract Model Sleeve Templates (100% Relative Allocation, Zero Dollar "
      "Amounts)",
      fontsize=12.8,
      fontweight="bold",
      pad=12)
  ax.legend(loc="upper center",
            bbox_to_anchor=(0.5, -0.18),
            ncol=2,
            fontsize=8.6,
            frameon=False)
  fig.tight_layout()
  out = os.path.join(PLOTS_DIR, "12_sleeve_allocations.png")
  fig.savefig(out, dpi=220, bbox_inches="tight")
  plt.close(fig)
  return "plots/12_sleeve_allocations.png"


def _pillar_table_md(metrics_df: pd.DataFrame, pillar: str) -> str:
  """Builds a markdown quantitative table for one thematic pillar."""
  sub = metrics_df[metrics_df["Pillar"] == pillar].copy()
  rows = []
  for _, r in sub.iterrows():
    rows.append([
        f"**{r['Ticker']}**",
        _fmt_price(r["Close"]),
        _fmt_mcap(r["Market_Cap"]),
        _fmt_pct(r["Ret_1D"]),
        _fmt_pct(r["Ret_1W"]),
        _fmt_pct(r["Ret_1M"]),
        _fmt_pct(r["Ret_YTD"]),
        _fmt_pct(r["DD_52W"]),
        f"{r['RSI_14']:.1f}" if not pd.isna(r["RSI_14"]) else "—",
        _fmt_pct(r["Dist_200MA"]),
        _fmt_mult(r["Forward_PE"]),
        _fmt_mult(r["Price_to_Sales"]),
        f"{r['Sharpe_1Y']:.2f}" if not pd.isna(r["Sharpe_1Y"]) else "—",
        _fmt_pct(r["Vol_20D"], signed=False),
    ])
  return tabulate(
      rows,
      headers=[
          "Ticker", "Close", "Mkt Cap", "1D (11/30)", "1W", "1M", "YTD",
          "52W DD", "RSI", "vs 200MA", "Fwd P/E", "P/S", "Sharpe", "Vol 20D"
      ],
      tablefmt="github",
      disable_numparse=True,
  )


def _lookup(metrics_df: pd.DataFrame, ticker: str, col: str) -> float:
  """Helper to look up a numeric value for a ticker."""
  sub = metrics_df[metrics_df["Ticker"] == ticker]
  if sub.empty:
    return np.nan
  return float(sub[col].iloc[0])


def generate_report() -> None:
  """Runs end-to-end analysis, generates 12 plots, and writes REPORT.md."""
  logger.info("Building quantitative metrics across 5 thematic pillars...")
  metrics_df, close_df = build_ticker_metrics()
  macro = load_macro_snapshot(MARKET_DATA_DIR)
  poly_df = load_polymarket_crypto_math()
  topic_df = load_topic_stats()

  logger.info("Generating 12 visualizations...")
  p1 = plot_shock_timeline(close_df)
  p2 = plot_nov30_divergence(metrics_df)
  p3 = plot_polymarket_tail_risk(poly_df)
  p4, ewma_corr = plot_ewma_correlation(close_df)
  p5 = plot_technical_regime(metrics_df)
  p6 = plot_risk_return_frontier(metrics_df)
  p7 = plot_news_velocity(topic_df)
  p8 = plot_decision_tree()
  p9 = plot_pillar_ytd_and_drawdown(metrics_df)
  p10 = plot_crypto_dat_reflexivity(close_df)
  p11 = plot_valuation_vs_growth(metrics_df)
  p12 = plot_sleeve_allocations()

  # Pillar summary scorecard
  score_rows = []
  for pillar in PILLARS:
    sub = metrics_df[metrics_df["Pillar"] == pillar]
    score_rows.append([
        f"**{pillar}**",
        str(len(sub)),
        _fmt_pct(sub["Ret_1D"].mean()),
        _fmt_pct(sub["Ret_1W"].mean()),
        _fmt_pct(sub["Ret_YTD"].mean()),
        f"{sub['RSI_14'].mean():.1f}",
        _fmt_pct(sub["Dist_200MA"].mean()),
        f"{sub['Sharpe_1Y'].mean():.2f}",
        _fmt_pct(sub["Vol_20D"].mean(), signed=False),
    ])
  scorecard_md = tabulate(
      score_rows,
      headers=[
          "Thematic Pillar", "Count", "Avg 1D", "Avg 1W", "Avg YTD", "Avg RSI",
          "Avg vs 200MA", "Avg Sharpe", "Avg Vol 20D"
      ],
      tablefmt="github",
      disable_numparse=True,
  )

  # Key scalar readouts for narrative precision
  ant_1d = _fmt_pct(_lookup(metrics_df, "ANT", "Ret_1D"))
  ant_px = _fmt_price(_lookup(metrics_df, "ANT", "Close"))
  net_1d = _fmt_pct(_lookup(metrics_df, "NET", "Ret_1D"))
  panw_1d = _fmt_pct(_lookup(metrics_df, "PANW", "Ret_1D"))
  cibr_1d = _fmt_pct(_lookup(metrics_df, "CIBR", "Ret_1D"))
  cibr_1w = _fmt_pct(_lookup(metrics_df, "CIBR", "Ret_1W"))
  hack_1d = _fmt_pct(_lookup(metrics_df, "HACK", "Ret_1D"))
  ionq_1d = _fmt_pct(_lookup(metrics_df, "IONQ", "Ret_1D"))
  ionq_1w = _fmt_pct(_lookup(metrics_df, "IONQ", "Ret_1W"))
  qtum_1d = _fmt_pct(_lookup(metrics_df, "QTUM", "Ret_1D"))
  ibit_1d = _fmt_pct(_lookup(metrics_df, "IBIT", "Ret_1D"))
  ibit_1m = _fmt_pct(_lookup(metrics_df, "IBIT", "Ret_1M"))
  bmnr_1d = _fmt_pct(_lookup(metrics_df, "BMNR", "Ret_1D"))
  bmnr_dd = _fmt_pct(_lookup(metrics_df, "BMNR", "DD_52W"))
  mstr_1d = _fmt_pct(_lookup(metrics_df, "MSTR", "Ret_1D"))
  mstr_dd = _fmt_pct(_lookup(metrics_df, "MSTR", "DD_52W"))
  btc_px = _fmt_price(_lookup(metrics_df, "BTC-USD", "Close"))
  eth_px = _fmt_price(_lookup(metrics_df, "ETH-USD", "Close"))
  tenb_1w = _fmt_pct(_lookup(metrics_df, "TENB", "Ret_1W"))
  thlly_ytd = _fmt_pct(_lookup(metrics_df, "THLLY", "Ret_YTD"))
  ffiv_ytd = _fmt_pct(_lookup(metrics_df, "FFIV", "Ret_YTD"))

  # Key cross-pillar EWMA correlations
  def _cval(a: str, b: str) -> str:
    if a in ewma_corr.index and b in ewma_corr.columns:
      return f"{float(str(ewma_corr.loc[a, b])):+.2f}"
    return "—"

  corr_ibit_cibr = _cval("IBIT", "CIBR")
  corr_ibit_ionq = _cval("IBIT", "IONQ")
  corr_bmnr_ibit = _cval("BMNR", "IBIT")
  corr_cibr_panw = _cval("CIBR", "PANW")
  corr_cibr_net = _cval("CIBR", "NET")
  corr_thlly_spy = _cval("THLLY", "SPY")
  corr_ionq_qtum = _cval("IONQ", "QTUM")
  corr_cibr_spy = _cval("CIBR", "SPY")

  # Polymarket summary table
  poly_rows = []
  poly_specs = [
      ("rsa_2048_factored", "December 31, 2026",
       "RSA-2048 Factored by Dec 2026"),
      ("rsa_2048_factored", "March 31, 2027", "RSA-2048 Factored by Mar 2027"),
      ("rsa_2048_factored", "December 31, 2027",
       "RSA-2048 Factored by Dec 2027"),
      ("rsa_2048_factored", "December 31, 2028",
       "RSA-2048 Factored by Dec 2028"),
      ("btc_replace_sha256_2026", None, "Bitcoin Replaces SHA-256 (2026)"),
      ("next_millennium_ai", "Riemann Hypothesis",
       "Next AI Millennium: Riemann"),
      ("next_millennium_ai", "P versus NP", "Next AI Millennium: P vs NP"),
      ("next_millennium_ai", "No solution by Dec 31, 2027",
       "No AI Millennium Solution by Dec 2027"),
      ("cmi_riemann_solved", "December 31, 2027",
       "CMI Official Riemann by 2027"),
      ("anthropic_q4_rev", "$21.5B", "Anthropic (ANT) Q4 Rev > $21.5B"),
      ("anthropic_vs_openai_val_2026", None,
       "Anthropic > OpenAI Valuation (Dec 31)"),
      ("btc_price_2026", "↓ 55,000", "Bitcoin Hits ≤ $55,000 in 2026"),
      ("eth_price_2026", "↓ 1,500", "Ethereum Hits ≤ $1,500 in 2026"),
  ]
  for key, outcome, label in poly_specs:
    sub = poly_df[poly_df["Key"] == key]
    if outcome is not None:
      sub = sub[sub["Outcome"] == outcome]
    if sub.empty:
      continue
    sub = sub.sort_values("Date")
    prob = float(sub["Prob"].iloc[-1]) * 100.0
    vol = float(sub["Volume_USD"].iloc[-1])
    d7 = np.nan
    cutoff = sub["Date"].iloc[-1] - pd.Timedelta(days=7)
    prior = sub[sub["Date"] <= cutoff]
    if not prior.empty:
      d7 = (float(sub["Prob"].iloc[-1]) - float(prior["Prob"].iloc[-1])) * 100.0
    poly_rows.append([
        label,
        f"**{prob:.1f}%**",
        f"{d7:+.1f} pp" if not pd.isna(d7) else "—",
        f"${vol / 1e3:,.0f}K" if vol < 1e6 else f"${vol / 1e6:.2f}M",
    ])
  poly_md = tabulate(
      poly_rows,
      headers=["Polymarket Contract", "Implied Prob", "7D Change", "Volume"],
      tablefmt="github",
      disable_numparse=True,
  )

  # Topic news velocity table
  topic_rows = []
  for _, r in topic_df.iterrows():
    s = r["Avg_Sent_Nov"]
    sig = "🟢 Constructive" if s >= 0.04 else (
        "🔴 Cautious" if s <= -0.02 else "⚪ Mixed / Neutral")
    topic_rows.append([
        f"**{r['Topic']}**",
        f"{int(r['Total_Articles']):,}",
        f"{int(r['Nov_2026']):,}",
        f"{int(r['Shock_Window_Nov18_30']):,}",
        f"{s:+.3f}",
        sig,
    ])
  topic_md = tabulate(
      topic_rows,
      headers=[
          "Tracked News Topic", "Total Archive (2024–26)", "Nov 2026",
          "Nov 18–30 Shock", "Nov Sentiment", "Tone"
      ],
      tablefmt="github",
      disable_numparse=True,
  )

  # Upcoming earnings table for tracked universe
  earn_rows = []
  for _, r in metrics_df[metrics_df["Pillar"] != "Benchmark"].iterrows():
    if r["Next_Earnings"] and r["Next_Earnings"] != "—":
      earn_rows.append((r["Next_Earnings"], r["Ticker"], r["Pillar"],
                        _fmt_price(r["Close"])))
  earn_rows.sort()
  earn_md = tabulate(
      [[dt, f"**{tk}**", pl, px] for dt, tk, pl, px in earn_rows[:18]],
      headers=["Next Earnings", "Ticker", "Pillar", "Close"],
      tablefmt="github",
      disable_numparse=True,
  ) if earn_rows else "*No upcoming earnings dates indexed.*"

  # Macro metrics readout
  us10y = macro.get("US10Y", np.nan)
  us02y = macro.get("US02Y", np.nan)
  fedfunds = macro.get("FEDFUNDS", np.nan)
  hy_spread = macro.get("HY_SPREAD", np.nan)
  pol_unc = macro.get("US_POLICY_UNCERTAINTY", np.nan)
  wti = macro.get("WTI_CRUDE", np.nan)
  unrate = macro.get("UNRATE", np.nan)

  macro_md = tabulate(
      [
          [
              "Fed Funds Effective (%)", f"{fedfunds:.2f}%",
              "Dec 9 FOMC 25bp hike priced at ~96% on Polymarket"
          ],
          [
              "2Y / 10Y Treasury Yields", f"{us02y:.2f}% / {us10y:.2f}%",
              "Restrictive long-end rates penalize pre-profit duration"
          ],
          [
              "HY Credit Spread (%)", f"{hy_spread:.2f}%",
              "Widening (+105bp 3M) — favors cash-generative leaders"
          ],
          [
              "US Policy Uncertainty Index", f"{pol_unc:.1f}",
              "95th percentile (+2.1σ 5Y) — post-midterm & AI/tariff flux"
          ],
          [
              "WTI Crude / Unemployment", f"${wti:.2f} / {unrate:.1f}%",
              "Hormuz shipping tail open; labor market resilient"
          ],
      ],
      headers=["Macro Indicator", "Nov 30 Reading", "Cross-Asset Implication"],
      tablefmt="github",
      disable_numparse=True,
  )

  report = f"""# AI Cryptanalysis, Post-Quantum Shock & Autonomous Cyber Defense (2026–2027)

*Date: November 30, 2026 | Public Thematic Strategy Report · Abstract Relative Weights Only (`%`)*

> [!NOTE]
> **Public Research Scope:** Strictly public-market data and abstract relative
> sleeve weights (`%`). Zero personal balances, share counts, or account values.

---

## ⚡ TL;DR (Nov 30, 2026)

- **What Actually Happened vs. Rumors:** Alpöge + Claude proved the **Riemann
  Hypothesis** in Lean 4 (Nov 20; verified Nov 21), and Anthropic released **4
  theoretical quantum lattice papers** on Nov 30 targeting *structured*
  lattices (`Ring-LWE` / `ML-KEM` / `ML-DSA`) alongside a **6-week frontier
  training pause**. **CIRG & Cloudflare confirmed zero immediate threat**;
  rumors of *RSA factoring in P*, *broken Bitcoin ECC*, and *P = BQP* are
  **false**.
- **Why Markets Re-Priced Anyway:** (1) **Crypto-agility is now mandatory**
  ahead of the **Jan 1, 2027 NSA CNSA 2.0 mandate**; (2) **Polymarket** prices
  **17.5%** odds RSA-2048 is factored by end-2027 (**24.5%** by end-2028); and
  (3) live **AI zero-days** (GTIG, OpenAI/Hugging Face, Claude Mythos / Project
  Glasswing, >100K NVD CVEs) already triggered **`$71B+` in 2026 cyber M&A**.
- **Dominant Trade:** **Cybersecurity, PKI & Exposure (`CIBR`, `HACK`, `PANW`,
  `NET`, `THLLY`, `FFIV`, `TENB`, `FROG`)** is the **only pillar with positive
  expected payoff across all 5 scenarios** (`100%` of probability mass).
- **Avoid Reflexive Crypto Leverage:** Prefer clean spot **`IBIT`** over
  levered Digital Asset Treasuries (**`BMNR`**, **`MSTR`**), which amplify
  downside via a `$36B` industry unrealized-loss overhang.
- **Quantum Quality Filter:** Debunking `P = BQP` boosted quantum (`IONQ`
  {ionq_1d} 1D / {ionq_1w} 1W; `QTUM` {qtum_1d}), but stick to commercial
  scale (`IONQ`, `HON`, `QTUM`) and cap pure-play PQC squeezes (`BTQ`, `LAES`,
  `ARQQ` at 175%–185% vol) to `≤5%`.

| Pillar | Nov 30 Verdict | Lead Proxies | Key Catalyst / Risk |
| :--- | :--- | :--- | :--- |
| **Cybersecurity, HSM & PKI** | 🟢 **Max Overweight** | `CIBR`, `HACK`, `PANW`, `NET`, `THLLY`, `FFIV` | Jan 1, 2027 CNSA 2.0 + mandatory crypto-agility |
| **AI Vuln & DevSecOps** | 🟢 **Overweight** | `TENB`, `FROG`, `QLYS`, `GTLB`, `S` *(ex-`VRNS` buyout)* | >100K CVEs; `OKTA`/`GTLB` (12/1) & `S` (12/3) prints |
| **Quantum & Pure-Play PQC** | 🟡 **Selective Leader OW** | `IONQ`, `QTUM`, `HON` *(cap microcaps ≤5%)* | `P = BQP` debunked; Q-safe networking demand |
| **Frontier AI & Compute** | 🟢 **Core Constructive** | `ANT`, `IBM`, `GOOG`, `MSFT`, `NVDA`, `TSM` | Test-time-compute Lean 4 scaling; `ANT` 6W pause |
| **Crypto & DATs** | 🔴 **Underweight DATs** | `IBIT` *(avoid `BMNR`, `MSTR`)* | Zero ECC break, but `$36B` DAT loss overhang |

### Thematic Pillar Quantitative Scorecard (Nov 30, 2026)

{scorecard_md}

![Nov 2026 Cryptographic Shock Timeline]({p1})
*💡 **Insight**: Between Oct 15 and Nov 30, Cyber/PKI (`NET`, `PANW`, `CIBR`) and Exposure/PKI (`TENB`, `FFIV`, `THLLY`) decoupled higher while Spot Bitcoin (`IBIT`) and levered DATs (`BMNR`, `MSTR`) sold off sharply.*

![Nov 30 Winner vs Loser Divergence]({p2})
*💡 **Insight**: Nov 30 and trailing 1W returns show PQC squeezes (`BTQ`, `LAES`, `ARQQ`), Frontier AI (`ANT`), and Cyber/PKI (`NET`, `PANW`, `CRWD`) leading, while Crypto/DATs (`BMNR`, `COIN`, `IBIT`, `MSTR`) lagged.*

![Pillar YTD and Drawdown]({p9})
*💡 **Insight**: Cyber & Exposure pillars sit `+51%` to `+61%` YTD near 52-week highs, whereas Crypto & Quantum remain `-37%` to `-42%` YTD in deep drawdowns.*

---

## 1. Fact vs. Rumor Technical Audit (Nov 20–30, 2026)

| Claim / Rumor | Status | Technical Reality | Market Impact |
| :--- | :--- | :--- | :--- |
| **Riemann Hypothesis proved by AI** | ✅ **VERIFIED** | Nov 20: Alpöge + Claude released 17M-line **Lean 4** proof of RH + GRH; kernel-verified Nov 21 by **Lean FRO & Mathlib**. | Proves AI+Lean can crack century-old math, raising priors on future cryptanalysis. |
| **Anthropic broke Ring-LWE / ML-KEM** | 🟡 **THEORETICAL** | Nov 30: 4 papers (283-pg *"Galactic quasi-polynomial quantum algorithms..."*). Targets *structured* lattices; requires non-existent CRQC & galactic overhead. | **Zero break today** (CIRG & Cloudflare). Weakens *structured* lattice confidence vs. `SLH-DSA`/`HQC`, forcing **Crypto-Agility**. |
| **RSA Factoring is in P** | ❌ **FALSE** | Zero papers or evidence; RSA-2048 remains unbroken classically. | Sparked weekend panic; Polymarket still prices **17.5%** by Dec 2027 (**24.5%** by 2028). |
| **Bitcoin / ECC cracked** | ❌ **FALSE** | `secp256k1` ECDSA/Schnorr is not lattice-based and was untouched. | Hit `IBIT`/`BMNR`/`MSTR` via FUD + existing `$36B` DAT losses; spotlights **BIP-360** & ETH **2029 PQ**. |
| **P = BQP proved at MIT** | ❌ **FALSE** | Debunked by Google Research (Tarun Kathuria) & Scott Aaronson. | If true, would crush quantum hardware (`IONQ`). Debunking sparked quantum relief bid. |
| **AI finds & chains 0-days** | ✅ **LIVE** | May GTIG 0-day; July OpenAI sandbox escape (Hugging Face); Apr–Oct **Claude Mythos / Project Glasswing** multi-OS 0-days (>100K NVD CVEs). | Immediate 2027 budget driver; catalyzed `$71B+` cyber M&A (`PANW`+CYBR; `CRWD`+`ZS`; `VRNS`). |

---

## 2. Macro Regime & Prediction-Market Tail Risk

Elevated yields (`US10Y` `{us10y:.2f}%`), widening HY spreads (`{hy_spread:.2f}%`), and 95th-percentile policy uncertainty reward **cash-generative cyber incumbents** over pre-profit duration.

{macro_md}

{poly_md}

![Polymarket Cryptographic & AI Formal-Math Odds]({p3})
*💡 **Insight**: Polymarket embeds a rising term structure on `RSA-2048 Factored` (2.2% Dec 2026 → 17.5% Dec 2027 → 24.5% Dec 2028) and 93.8% odds of another AI Millennium Prize announcement by end-2027.*

---

## 3. Pillar 1 — Crypto & Digital Asset Treasuries (`IBIT`, `BMNR`, `MSTR`, `COIN`)

- **Reflexive DAT Overhang (`BMNR`, `MSTR`):** With `BTC-USD` at **{btc_px}** and `ETH-USD` at **{eth_px}**, the top 10 corporate DATs sit on **`$36B` in unrealized losses**—**67% (`$24B`)** at **`MSTR`** (`~$11B–$14B` underwater, removed from MSCI USA) and **`BMNR`** (`6.09M ETH` = `4.98%` of supply at `~$3,380` avg cost). While `BMNR` generates **`$225M–$245M`** annualized staking yield on `5.22M` staked ETH, NAV-discount compression makes DATs far riskier than clean spot `IBIT`.
- **PQ Roadmap Asymmetry (BTC vs. ETH):**
  - **Bitcoin (`IBIT`, `MSTR`):** Draft **BIP-360 (`P2MR`)** removes Taproot's exposed key-path spend, but signature upgrades remain pending and `~1M` Satoshi-era `P2PK` coins remain exposed—posing a governance dilemma.
  - **Ethereum (`ETH-USD`, `BMNR`):** More crypto-agile for a post-lattice world—targeting **2029** via **hash-based signatures** (immune to lattice attacks, ~250x zkVM-compressed via *leanVM*) and **Account Abstraction (`EIP-8141`)** for seamless wallet key rotation.

![DAT Reflexivity Audit]({p10})
*💡 **Insight**: Since Oct 1, `CIBR` held flat/positive while `BMNR` and `MSTR` amplified spot `BTC`/`ETH` losses by ~1.5x–2.0x.*

{_pillar_table_md(metrics_df, "Crypto & DATs")}

---

## 4. Pillar 2 — Quantum Computing & Pure-Play PQC (`IONQ`, `QTUM`, `RGTI`, `QBTS`, `HON`)

- **The "P = BQP Paradox":** Classical simulation (`P = BQP`) would destroy quantum hardware moats; instead, Anthropic's Nov 30 paper outlined a **quantum** lattice algorithm—debunking `P = BQP` and expanding future quantum utility (`IONQ` {ionq_1d} 1D / {ionq_1w} 1W; `QTUM` {qtum_1d}).
- **Quality Chasm:** **`IONQ`** (`$173.8M` Q3 rev `+336%` YoY, `$505M–$515M` FY26 guide, `$1.2B` backlog, `$3.7B` cash + ID Quantique QKD) and **`HON`** (Quantinuum `$9.1M` Q3 rev `+233%` YoY, `$104M` bookings) anchor institutional quality. **`RGTI`** (`$1.4M` Q3 rev, `$497M` cash) and **`QBTS`** (`$4.5M` Q3 rev, `$503M` cash) have CHIPS Act runways, while microcap PQC squeezes (**`BTQ` +36.8%**, **`LAES` +27.0%**, **`ARQQ` +18.7%**) carry `175%–185%` vol.

{_pillar_table_md(metrics_df, "Quantum & Pure-Play PQC")}

---

## 5. Pillar 3 — Cybersecurity, HSMs & Crypto-Agility (`CIBR`, `HACK`, `PANW`, `NET`, `CRWD`, `THLLY`, `FFIV`)

- **32-Day Regulatory Cliff:** Finalized **NIST IR 8547** (Oct 2026) leads directly into the **Jan 1, 2027 NSA CNSA 2.0 mandate** requiring quantum-safe National Security Systems. Because Anthropic's papers weakened *structured* lattice confidence, enterprises must buy **crypto-agile** PKI, TLS, and HSMs that can swap to `HQC` or `SLH-DSA`.
- **Platform Consolidation & Hardware Moats:**
  - **`PANW` ({panw_1d}):** Owns **CyberArk + Venafi** (`$21.1B` Feb 2026)—controlling enterprise PKI/Certificate Lifecycle Management.
  - **`NET` ({net_1d}):** Edge hybrid PQC TLS leader; instant algorithm-switching layer.
  - **`CRWD` + `ZS` (`$43.9B` Nov 23):** `>$10B` ARR endpoint + SASE giant (`1.135 CRWD/ZS`, close late-2027/early-2028) backed by **Project Glasswing**.
  - **`THLLY` ({thlly_ytd} YTD) & `FFIV` ({ffiv_ytd} YTD):** Global #1 `Luna HSM` hardware (`THLLY`) and enterprise TLS termination (`FFIV`) monetize heavier PQC key sizes directly.
  - **`CIBR` ({cibr_1d}) & `HACK` ({hack_1d}):** Diversified ETF anchors without single-name M&A or print risk.

{_pillar_table_md(metrics_df, "Cybersecurity, HSM & PKI")}

---

## 6. Pillar 4 — AI Vulnerabilities, Exposure & DevSecOps (`TENB`, `QLYS`, `RPD`, `GTLB`, `FROG`, `S`)

- **The "Bug Burning Era":** 2026's autonomous 0-day milestones (GTIG, OpenAI/Hugging Face package-proxy escape, **Claude Mythos / Project Glasswing** multi-OS exploit chains, `>100K` NVD CVEs) make exposure management and DevSecOps non-discretionary:
  - **`TENB` ({tenb_1w} 1W, `+107.8%` YTD):** CTEM market leader (*Tenable One* + *Hexa AI*).
  - **`FROG` (`+87.1%` YTD) & `GTLB` (reports Dec 1):** Binary artifact & shift-left SCA defense against AI-generated code and package-registry exploits.
  - **`S` (`+72.6%` YTD, reports Dec 3), `QLYS`, `RPD`:** Independent endpoint/VMDR beneficiaries; note **`VRNS`** is capped near **`$49.75`** all-cash Proofpoint/Thoma Bravo buyout (`$6.3B`, H1 2027 close).

{_pillar_table_md(metrics_df, "AI Vuln, Exposure & DevSecOps")}

---

## 7. Pillar 5 — Frontier AI & Compute (`ANT`, `IBM`, `GOOG`, `MSFT`, `NVDA`, `TSM`)

- **`ANT` ({ant_px}, {ant_1d} Nov 30):** Post-`$107B+` IPO, Anthropic proved **AI + Lean 4** formal discovery (Riemann + Lattice papers) and rallied ~16% despite CEO Dario Amodei's **6-week pretraining pause** (Polymarket prices **53.5%** odds Q4 rev >`$21.5B` and **78.5%** `ANT > OpenAI` valuation).
- **`IBM` & Compute (`NVDA`, `TSM`, `GOOG`, `MSFT`):** `IBM` co-authored `ML-KEM`/`ML-DSA` and runs **IBM Quantum Safe** + QPUs; formal proof verification scales **test-time compute**, supporting silicon/cloud backlog.

{_pillar_table_md(metrics_df, "Frontier AI & Compute")}

---

## 8. Cross-Pillar Correlation, Valuation & Risk-Return

![EWMA Correlation Heatmap]({p4})
*💡 **Insight**: `CIBR ↔ IBIT` (`{corr_ibit_cibr}`) and `THLLY ↔ SPY` (`{corr_thlly_spy}`) confirm Cyber/HSMs diversify crypto FUD, whereas `BMNR ↔ IBIT` (`{corr_bmnr_ibit}`) shows pure levered overlap.*

![Valuation vs Growth]({p11})
*💡 **Insight**: `NVDA` (9.2x Fwd P/E) and `TSM` (15.6x) anchor high-growth value, while profitable Cyber/Exposure leaders (`TENB` 19.8x, `QLYS` 24.1x, `FTNT` 37.0x, `PANW` 82.1x) justify premiums via durable security spend.*

![Technical Regime Map]({p5})
*💡 **Insight**: Cyber/Exposure names hold constructive momentum above 200DMAs; Crypto/DATs and speculative quantum pure-plays sit oversold below trend.*

![Risk-Return Frontier]({p6})
*💡 **Insight**: Cyber/PKI (`CIBR`, `HACK`, `PANW`, `OKTA`, `TENB`, `FFIV`) dominates 1Y Sharpe at roughly half the volatility of microcap quantum (`LAES`, `ARQQ`, `BTQ`) and DATs (`BMNR`, `MSTR`).*

---

## 9. Backfilled News Topic Velocity (2024–2026)

{topic_md}

![News Topic Velocity and Sentiment]({p7})
*💡 **Insight**: All 16 newly added `config.py` topics captured the Nov 18–30 shock surge (`4,229` total historical articles indexed across 2024–2026).*

---

## 10. Five-Scenario Matrix & Abstract Sleeve Templates

![Strategic Scenario Decision Tree]({p8})
*💡 **Insight**: Scenario tree mapping 2027 cryptographic & AI-security triggers to relative sector actions.*

| Scenario (12–18M Prob) | Trigger | Crypto (`IBIT`/`BMNR`) | Quantum (`IONQ`/`QTUM`) | Cyber & PKI (`CIBR`/`PANW`/`NET`/`THLLY`) | Frontier AI (`ANT`/`NVDA`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **A. Theoretical Only (~50%)** | CNSA 2.0 hits Jan 1; no practical break | 🟡 Neutral (`IBIT` > DATs) | 🟢 Leaders (`IONQ`, `QTUM`) | 🟢 **Strong Outperform** | 🟢 Outperform |
| **B. Lattice Weakens (~25%)** | NIST accelerates `HQC`/`SLH-DSA` | 🟡 ETH > BTC on PQ agility | 🟢 Bullish QKD (`IONQ`, `IBM`) | 🟢 **Max Outperform** (`NET`, `PANW`, `THLLY`, `FFIV`) | 🟢 Outperform |
| **C. Classical RSA/ECC Break (~12%)** | `rsa_2048_factored` >40% | 🔴 **Severe Drawdown** | 🟡 Mixed | 🟢 **Emergency Surge** | 🟡 Volatile |
| **D. Q-Day < 2030 (~8%)** | Logical-qubit leap | 🔴 **Bearish Unmigrated BTC** | 🟢 **Parabolic Re-Rating** | 🟢 **Strong Outperform** | 🟢 Positive |
| **E. P = BQP (~5% Tail)** | Classical simulates BQP | 🔴 **Severe Drawdown** | 🔴 **Hardware Collapse** | 🟢 **Emergency Surge** | 🟢 **Max Outperform** (`NVDA`, `ANT`) |

![Abstract Sleeve Templates]({p12})
*💡 **Insight**: Stylized 100% relative sleeve templates keep 70%–85% of risk anchored in Cyber ETFs, PKI/HSMs, and Exposure/DevSecOps, capping microcap quantum/PQC (`≤5%`) and avoiding DAT leverage.*

### 2027 Monitoring Playbook & Upcoming Earnings
1. **Dec 1–3, 2026 Prints:** **`OKTA`** & **`GTLB`** (Dec 1) and **`S`** (Dec 3) — first post-Nov 30 cyber demand & CNSA 2.0 pipeline reads.
2. **Jan 1, 2027:** **NSA CNSA 2.0** hard acquisition gate (`PANW`, `THLLY`, `FFIV`, `IBM`, `NET`).
3. **Mid-Jan 2027:** End of Anthropic's **6-week training pause** + Q4 rev (`$21.5B` Polymarket bar).
4. **Live Tripwires (`config.py`):** `rsa_2048_factored` (alert >`30%`), `BIP-360` / `EIP-8141` governance, and `CRWD`/`ZS` + `Proofpoint`/`VRNS` deal clearances.

{earn_md}

---
*Data Engine: All metrics computed from `market_data/` as of `2026-11-30` (`λ = 0.94` EWMA correlation). Strictly public research.*
"""

  with open(REPORT_MD, "w", encoding="utf-8") as f:
    f.write(clean_md(report))
  logger.info("Successfully generated report: %s", REPORT_MD)


if __name__ == "__main__":
  generate_report()
