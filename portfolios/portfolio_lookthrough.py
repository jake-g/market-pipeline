"""ETF look-through decomposition and Finviz-style squarified treemap plotting.

Decomposes broad index ETFs, 401(k) collective index trusts, and thematic ETFs
into underlying single-company dollar weights so portfolio reports can visualize
true household concentration across direct holdings + indirect ETF exposure.

Data sources (cached locally in ``.cache/etf_holdings_cache.json``, 7-day TTL):
  1. Full daily constituent XLSX spreadsheets from State Street (SSGA) parsed
     with pure stdlib ``zipfile`` + ``xml.etree.ElementTree`` (zero extra deps)
     for major broad/style/sector indices (S&P 500, Total US, Growth, Value,
     Developed Intl, Extended Market, Tech, Healthcare, Utilities, Materials).
  2. Live ``yfinance.Ticker(sym).funds_data.top_holdings`` for thematic ETFs
     (``SMH``, ``SMHX``, ``CIBR``, ``SOXX``, ``SOXQ``, ``CHAT``, etc.).
"""

import argparse
from datetime import datetime
from datetime import timezone
import io
import json
import logging
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
import xml.etree.ElementTree as ET
import zipfile

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd
import requests
import yfinance as yf

import config
from reports.report_utils import save_optimized_png

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CACHE_PATH = PROJECT_ROOT / config.CACHE_DIR / "etf_holdings_cache.json"
CACHE_TTL_SECS = config.CACHE_EXPIRY_ETF_HOLDINGS

LOOKTHROUGH_TSV_NAME = "_combined_lookthrough_portfolio.tsv"
LOOKTHROUGH_SUMMARY_NAME = "_combined_lookthrough_summary.json"

# Re-export core look-through constants from config.py as single source of truth.
SSGA_PROXY_MAP: Dict[str, str] = config.ETF_SSGA_PROXY_MAP
YFINANCE_ETF_TICKERS = frozenset(config.ETF_YFINANCE_TICKERS)
FIXED_INCOME_CASH_TICKERS = (frozenset(config.CASH_LIKE_TICKERS) | frozenset(
    config.SECTORS.get("Fixed Income & Preferred",
                       ())) | frozenset(config.EXTRA_FIXED_INCOME_TICKERS))
CRYPTO_COMMODITY_TICKERS = frozenset(config.CRYPTO_COMMODITY_TICKERS)
TICKER_CANONICAL_MAP: Dict[str, str] = config.TICKER_CANONICAL_MAP

# Clean sector color palette for Finviz-style treemap tiles.
SECTOR_PALETTE: Dict[str, str] = {
    "AI & Big Tech": "#1D4E89",
    "Chips & Semi": "#0F766E",
    "Broad Tech / Software": "#2563EB",
    "Cybersecurity & PKI": "#4F46E5",
    "Data Center & Infra": "#0284C7",
    "Bio & MedTech": "#059669",
    "Consumer & Finance": "#B45309",
    "Energy & Power Grid": "#C2410C",
    "Aerospace & Defense": "#475569",
    "Auto & Robot": "#7C3AED",
    "Crypto & Minerals": "#A16207",
    "Shipping & Logistics": "#0E7490",
    "Quantum & Post-Quantum": "#6D28D9",
    "China & Intl AI": "#BE123C",
    "International Equity": "#334155",
    "Other US Equity": "#52525B",
}

SSGA_SECTOR_NORMALIZE: Dict[str, str] = {
    "Information Technology": "Broad Tech / Software",
    "Communication Services": "AI & Big Tech",
    "Health Care": "Bio & MedTech",
    "Financials": "Consumer & Finance",
    "Consumer Discretionary": "Consumer & Finance",
    "Consumer Staples": "Consumer & Finance",
    "Energy": "Energy & Power Grid",
    "Utilities": "Energy & Power Grid",
    "Industrials": "Aerospace & Defense",
    "Materials": "Crypto & Minerals",
    "Real Estate": "Data Center & Infra",
}


def _norm_account_key(val: str) -> str:
  """Normalizes display names and TSV stems to a canonical underscore key."""
  return re.sub(r"[\s:_-]+", "_", str(val or "").strip().lower()).strip("_")


def is_deprecated_account(name_or_base: str) -> bool:
  """Returns True if an account name or TSV stem matches a deprecated prefix."""
  norm = _norm_account_key(name_or_base)
  return any(
      norm.startswith(_norm_account_key(p))
      for p in config.DEPRECATED_PORTFOLIO_PREFIXES)


def canonicalize_ticker(raw: str) -> str:
  """Normalizes ticker formatting and collapses dual-class shares."""
  cleaned = str(raw or "").strip().upper()
  if not cleaned:
    return ""
  if cleaned in TICKER_CANONICAL_MAP:
    return TICKER_CANONICAL_MAP[cleaned]
  if cleaned.endswith(" US") and len(cleaned) > 3:
    cleaned = cleaned[:-3].strip()
  return TICKER_CANONICAL_MAP.get(cleaned, cleaned)


def parse_ssga_xlsx(raw_bytes: bytes) -> List[Tuple[str, float, str]]:
  """Parses SSGA daily ETF holdings XLSX using only Python stdlib."""
  ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
  with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
    strings: List[str] = []
    if "xl/sharedStrings.xml" in zf.namelist():
      sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
      for si in sroot.findall("m:si", ns):
        strings.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))
    sheet = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
    rows: List[Dict[str, str]] = []
    for row in sheet.findall(".//m:sheetData/m:row", ns):
      cells: Dict[str, str] = {}
      for cell in row.findall("m:c", ns):
        ref = cell.attrib.get("r", "")
        col = re.sub(r"\d+", "", ref)
        v_el = cell.find("m:v", ns)
        if v_el is None or v_el.text is None:
          continue
        val = v_el.text
        if cell.attrib.get("t") == "s":
          idx = int(val)
          val = strings[idx] if 0 <= idx < len(strings) else ""
        cells[col] = val.strip()
      rows.append(cells)

  hdr_idx: Optional[int] = None
  t_col = ""
  w_col = ""
  s_col: Optional[str] = None
  for idx, r in enumerate(rows[:20]):
    inv = {v.lower(): k for k, v in r.items()}
    if "ticker" in inv and "weight" in inv:
      hdr_idx = idx
      t_col = inv["ticker"]
      w_col = inv["weight"]
      s_col = inv.get("sector")
      break
  if hdr_idx is None:
    return []

  out: List[Tuple[str, float, str]] = []
  for r in rows[hdr_idx + 1:]:
    raw_t = r.get(t_col, "").strip()
    raw_w = r.get(w_col, "").strip()
    if not raw_t or raw_t in ("-", "CASH", "USD", "SSI_USD") or not raw_w:
      continue
    try:
      weight = float(raw_w) / 100.0
    except ValueError:
      continue
    if weight <= 0.0:
      continue
    sym = canonicalize_ticker(raw_t)
    if not sym or sym in FIXED_INCOME_CASH_TICKERS:
      continue
    sector = r.get(s_col, "") if s_col else ""
    out.append((sym, weight, sector))
  return out


def _load_cache(cache_path: Path) -> Dict[str, Any]:
  """Loads cached ETF constituent map from disk if present."""
  if not cache_path.exists():
    return {}
  try:
    with open(cache_path, "r", encoding="utf-8") as fh:
      data = json.load(fh)
    return data if isinstance(data, dict) else {}
  except (OSError, json.JSONDecodeError):
    return {}


def _save_cache(cache_path: Path, data: Dict[str, Any]) -> None:
  """Persists ETF constituent map to disk."""
  try:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as fh:
      json.dump(data, fh)
  except OSError as exc:
    logger.warning("Could not write ETF holdings cache: %s", exc)


def _fetch_ssga_constituents(slug: str) -> List[Tuple[str, float, str]]:
  """Downloads and parses one SSGA daily holdings XLSX spreadsheet."""
  url = (
      "https://www.ssga.com/us/en/intermediary/etfs/library-content/products/"
      f"fund-data/etfs/us/holdings-daily-us-en-{slug}.xlsx")
  try:
    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    if resp.status_code == 200 and "spreadsheet" in resp.headers.get(
        "content-type", ""):
      return parse_ssga_xlsx(resp.content)
  except Exception as exc:
    logger.warning("SSGA constituent fetch failed for %s: %s", slug, exc)
  return []


def _fetch_yfinance_constituents(symbol: str) -> List[Tuple[str, float, str]]:
  """Fetches top-10 ETF holdings via yfinance as fallback for thematic ETFs."""
  try:
    th = yf.Ticker(symbol).funds_data.top_holdings
    if th is None or th.empty or "Holding Percent" not in th.columns:
      return []
    out: List[Tuple[str, float, str]] = []
    for raw_sym, row in th.iterrows():
      sym = canonicalize_ticker(str(raw_sym))
      wt = float(row["Holding Percent"])
      if sym and wt > 0.0 and sym not in FIXED_INCOME_CASH_TICKERS:
        out.append((sym, wt, ""))
    return out
  except Exception as exc:
    logger.debug("yfinance top_holdings failed for %s: %s", symbol, exc)
    return []


def get_etf_constituents(
    symbol: str,
    cache: Dict[str, Any],
    cache_ttl: int = CACHE_TTL_SECS,
    offline: bool = False,
) -> Tuple[List[Tuple[str, float, str]], bool]:
  """Returns ``(constituents, cache_mutated)`` for an ETF or index trust."""
  upper = str(symbol or "").strip().upper()
  ssga_slug = SSGA_PROXY_MAP.get(upper)
  if ssga_slug:
    cache_key = f"ssga:{ssga_slug}"
  elif upper in YFINANCE_ETF_TICKERS:
    cache_key = f"yf:{upper}"
  else:
    return [], False

  now = time.time()
  entry = cache.get(cache_key)
  if isinstance(entry, dict) and entry.get("items"):
    if offline or (now - float(entry.get("ts", 0))) < cache_ttl:
      raw_items = entry.get("items") or []
      return [(str(x[0]), float(x[1]), str(x[2])) for x in raw_items], False
  if offline:
    return [], False

  items = (_fetch_ssga_constituents(ssga_slug)
           if ssga_slug else _fetch_yfinance_constituents(upper))
  if items:
    cache[cache_key] = {
        "ts": now,
        "items": [[s, round(w, 6), sec] for s, w, sec in items],
    }
    return items, True
  return [], False


def _build_config_sector_map() -> Dict[str, str]:
  """Builds canonical ticker -> project sector lookup from ``config.SECTORS``."""
  sector_map: Dict[str, str] = {}
  for sector, tickers in config.SECTORS.items():
    for t in tickers:
      sector_map[canonicalize_ticker(t)] = sector
  return sector_map


def compute_lookthrough_holdings(
    holdings_df: pd.DataFrame,
    cache_path: Path = CACHE_PATH,
    employee_tickers: Sequence[str] = config.EMPLOYEE_STOCK_TICKERS,
    offline: bool = False,
) -> Tuple[pd.DataFrame, Dict[str, float]]:
  """Decomposes portfolio ETFs/trusts into single-company look-through exposure.

  Args:
    holdings_df: DataFrame with ``Ticker`` and ``Current_Value`` columns.
    cache_path: JSON cache location for ETF constituent lookups.
    employee_tickers: Tickers flagged as employer stock for ex-employee weights.
    offline: If True, use cached ETF constituents only without network fetches.

  Returns:
    Tuple of ``(company_df, summary_metrics)``.
  """
  if holdings_df.empty:
    return pd.DataFrame(), {}

  emp_set = {canonicalize_ticker(t) for t in employee_tickers}
  cfg_sectors = _build_config_sector_map()
  cache = _load_cache(cache_path)
  cache_dirty = False

  # Track per-company direct vs. ETF-attributed dollars and top source labels.
  direct_usd: Dict[str, float] = {}
  etf_usd: Dict[str, float] = {}
  inferred_sector: Dict[str, str] = {}
  sources_usd: Dict[str, Dict[str, float]] = {}

  total_portfolio = 0.0
  fixed_income_cash = 0.0
  crypto_commodity = 0.0
  total_equity_input = 0.0
  unattributed_etf_usd = 0.0

  grouped = holdings_df.groupby("Ticker")["Current_Value"].sum()
  for raw_ticker, raw_val in grouped.items():
    val = float(raw_val)
    if val <= 0.0:
      continue
    total_portfolio += val
    upper = str(raw_ticker).strip().upper()
    canon = canonicalize_ticker(upper)

    if upper in FIXED_INCOME_CASH_TICKERS or canon in FIXED_INCOME_CASH_TICKERS:
      fixed_income_cash += val
      continue
    if upper in CRYPTO_COMMODITY_TICKERS or canon in CRYPTO_COMMODITY_TICKERS:
      crypto_commodity += val
      continue

    total_equity_input += val
    constituents, mutated = get_etf_constituents(upper, cache, offline=offline)
    cache_dirty = cache_dirty or mutated

    if constituents:
      weight_sum = sum(w for _, w, _ in constituents)
      # Cap scaling if sum > 1.0 (e.g. minor leverage/rounding); preserve real
      # unattributed remainder when yfinance only returns top-10 holdings.
      scale = (1.0 / weight_sum) if weight_sum > 1.0 else 1.0
      attributed = 0.0
      for comp_sym, wt, ssga_sec in constituents:
        alloc = val * wt * scale
        attributed += alloc
        etf_usd[comp_sym] = etf_usd.get(comp_sym, 0.0) + alloc
        sources_usd.setdefault(comp_sym, {})
        sources_usd[comp_sym][upper] = (sources_usd[comp_sym].get(upper, 0.0) +
                                        alloc)
        if comp_sym not in inferred_sector and ssga_sec:
          inferred_sector[comp_sym] = SSGA_SECTOR_NORMALIZE.get(
              ssga_sec, "Other US Equity")
      unattributed_etf_usd += max(0.0, val - attributed)
    else:
      direct_usd[canon] = direct_usd.get(canon, 0.0) + val
      sources_usd.setdefault(canon, {})
      sources_usd[canon]["Direct"] = (sources_usd[canon].get("Direct", 0.0) +
                                      val)

  if cache_dirty:
    _save_cache(cache_path, cache)

  all_syms = set(direct_usd.keys()) | set(etf_usd.keys())
  if not all_syms:
    return pd.DataFrame(), {}

  decomposed_total = sum(direct_usd.values()) + sum(etf_usd.values())
  ex_emp_total = sum(
      direct_usd.get(s, 0.0) + etf_usd.get(s, 0.0)
      for s in all_syms
      if s not in emp_set)

  rows: List[Dict[str, Any]] = []
  for sym in all_syms:
    d_val = direct_usd.get(sym, 0.0)
    e_val = etf_usd.get(sym, 0.0)
    tot = d_val + e_val
    if tot <= 0.0:
      continue
    sector = cfg_sectors.get(sym)
    if not sector or sector in ("Broad Market & Intl ETFs", "Mutual Funds",
                                "Macro Indices", "Fixed Income & Preferred"):
      sector = inferred_sector.get(
          sym,
          "International Equity" if "." in sym else "Other US Equity",
      )
    src_map = sources_usd.get(sym, {})
    top_srcs = sorted(src_map.items(), key=lambda kv: kv[1], reverse=True)[:3]
    src_label = " + ".join(k for k, _ in top_srcs)
    rows.append({
        "Ticker":
            sym,
        "Sector":
            sector,
        "Direct_Value":
            round(d_val, 2),
        "ETF_Value":
            round(e_val, 2),
        "Total_Value":
            round(tot, 2),
        "Equity_Weight_Pct":
            round((tot / decomposed_total) *
                  100.0, 2) if decomposed_total > 0 else 0.0,
        "Ex_Emp_Weight_Pct":
            0.0 if sym in emp_set else (round(
                (tot / ex_emp_total) * 100.0, 2) if ex_emp_total > 0 else 0.0),
        "Top_Sources":
            src_label,
    })

  comp_df = pd.DataFrame(rows).sort_values(
      "Total_Value", ascending=False).reset_index(drop=True)
  coverage_pct = (decomposed_total / total_equity_input *
                  100.0) if total_equity_input > 0 else 0.0
  summary = {
      "total_portfolio_value": round(total_portfolio, 2),
      "total_equity_value": round(total_equity_input, 2),
      "decomposed_equity_value": round(decomposed_total, 2),
      "unattributed_etf_value": round(unattributed_etf_usd, 2),
      "coverage_pct": round(coverage_pct, 1),
      "fixed_income_cash_value": round(fixed_income_cash, 2),
      "crypto_commodity_value": round(crypto_commodity, 2),
      "unique_companies": float(len(comp_df)),
  }
  return comp_df, summary


def _list_live_account_tsvs(
    tsvs_dir: Path,
    include_deprecated: bool = False,
) -> List[Path]:
  """Returns sorted per-account TSV paths, excluding helper/example files."""
  if not tsvs_dir.is_dir():
    return []
  paths: List[Path] = []
  for p in sorted(tsvs_dir.glob("*.tsv")):
    stem = p.stem
    if stem.startswith("_") or "example" in stem.lower():
      continue
    if not include_deprecated and is_deprecated_account(stem):
      continue
    paths.append(p)
  return paths


def collect_household_holdings(
    tsvs_dir: Path,
    include_deprecated: bool = False,
) -> Tuple[pd.DataFrame, List[str]]:
  """Aggregates ``Ticker`` & ``Current_Value`` across live per-account TSVs.

  Args:
    tsvs_dir: Directory containing per-account ``*.tsv`` exports.
    include_deprecated: Whether to include transferred/deprecated accounts.

  Returns:
    Tuple of ``(concatenated_holdings_df, account_stems)``.
  """
  frames: List[pd.DataFrame] = []
  accounts: List[str] = []
  for path in _list_live_account_tsvs(tsvs_dir,
                                      include_deprecated=include_deprecated):
    try:
      df = pd.read_csv(path, sep="\t")
    except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
      logger.warning("Skipping unreadable account TSV %s: %s", path.name, exc)
      continue
    if {"Ticker", "Current_Value"} <= set(df.columns) and not df.empty:
      frames.append(df[["Ticker", "Current_Value"]])
      accounts.append(path.stem)
  if not frames:
    return pd.DataFrame(columns=["Ticker", "Current_Value"]), []
  return pd.concat(frames, ignore_index=True), accounts


def export_lookthrough_portfolio(
    portfolios_dir: Path,
    cache_path: Path = CACHE_PATH,
    employee_tickers: Sequence[str] = config.EMPLOYEE_STOCK_TICKERS,
    offline: bool = False,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
  """Computes and saves ``_combined_lookthrough_portfolio.tsv`` and summary.

  Designed to run automatically inside ``portfolio_processor.py`` during
  ``make portfolio`` / ``make fetch`` so every downstream report can load a
  consistent, up-to-date single-company look-through exposure table.

  Args:
    portfolios_dir: Base ``portfolios/`` directory containing ``tsvs/``.
    cache_path: JSON cache location for ETF constituent lookups.
    employee_tickers: Tickers flagged as employer stock for ex-employee weights.
    offline: If True, use cached ETF constituents only without network calls.

  Returns:
    Tuple of ``(lookthrough_df, summary_metadata)``.
  """
  tsvs_dir = Path(portfolios_dir) / "tsvs"
  holdings_df, accounts = collect_household_holdings(tsvs_dir)
  if holdings_df.empty:
    logger.warning("No live account TSVs found in %s for look-through export.",
                   tsvs_dir)
    return pd.DataFrame(), {}

  comp_df, summary = compute_lookthrough_holdings(
      holdings_df,
      cache_path=cache_path,
      employee_tickers=employee_tickers,
      offline=offline,
  )
  if comp_df.empty:
    return comp_df, {}

  emp_list = sorted({canonicalize_ticker(t) for t in employee_tickers if t})
  meta: Dict[str, Any] = dict(summary)
  meta["as_of"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
  meta["accounts_included"] = accounts
  meta["employee_tickers"] = emp_list

  tsv_out = tsvs_dir / LOOKTHROUGH_TSV_NAME
  summary_out = tsvs_dir / LOOKTHROUGH_SUMMARY_NAME
  comp_df.to_csv(tsv_out, sep="\t", index=False)
  summary_out.write_text(json.dumps(meta, indent=2), encoding="utf-8")
  logger.info(
      "Exported %s (%d companies across %d accounts; $%.0f total, %.1f%% "
      "equity coverage)",
      LOOKTHROUGH_TSV_NAME,
      len(comp_df),
      len(accounts),
      summary["total_portfolio_value"],
      summary["coverage_pct"],
  )
  return comp_df, meta


def load_lookthrough_portfolio(
    portfolios_dir: Path,) -> Tuple[pd.DataFrame, Dict[str, Any]]:
  """Loads precomputed look-through TSV and summary JSON if present."""
  tsvs_dir = Path(portfolios_dir) / "tsvs"
  tsv_path = tsvs_dir / LOOKTHROUGH_TSV_NAME
  summary_path = tsvs_dir / LOOKTHROUGH_SUMMARY_NAME
  if not tsv_path.exists() or not summary_path.exists():
    return pd.DataFrame(), {}
  try:
    df = pd.read_csv(tsv_path, sep="\t")
    meta = json.loads(summary_path.read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
      return pd.DataFrame(), {}
    return df, meta
  except (OSError, json.JSONDecodeError, pd.errors.EmptyDataError,
          pd.errors.ParserError) as exc:
    logger.warning("Could not load look-through artifacts: %s", exc)
    return pd.DataFrame(), {}


def load_or_compute_lookthrough(
    portfolios_dir: Path,
    cache_path: Path = CACHE_PATH,
    employee_tickers: Sequence[str] = config.EMPLOYEE_STOCK_TICKERS,
    offline: bool = False,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
  """Loads fresh precomputed look-through data, or recomputes and exports it.

  Automatically refreshes if any live per-account TSV is newer than the cached
  ``_combined_lookthrough_portfolio.tsv`` or if ``employee_tickers`` changed.
  """
  tsvs_dir = Path(portfolios_dir) / "tsvs"
  tsv_path = tsvs_dir / LOOKTHROUGH_TSV_NAME
  summary_path = tsvs_dir / LOOKTHROUGH_SUMMARY_NAME
  expected_emp = sorted({canonicalize_ticker(t) for t in employee_tickers if t})

  if tsv_path.exists() and summary_path.exists():
    live_tsvs = _list_live_account_tsvs(tsvs_dir)
    lt_mtime = tsv_path.stat().st_mtime
    newest_acct_mtime = max((p.stat().st_mtime for p in live_tsvs), default=0.0)
    if lt_mtime >= newest_acct_mtime:
      df, meta = load_lookthrough_portfolio(portfolios_dir)
      if not df.empty and meta.get("employee_tickers") == expected_emp:
        return df, meta

  return export_lookthrough_portfolio(
      portfolios_dir,
      cache_path=cache_path,
      employee_tickers=employee_tickers,
      offline=offline,
  )


def _worst_aspect_ratio(row_areas: Sequence[float], side: float) -> float:
  """Computes worst rectangle aspect ratio for a candidate treemap strip."""
  if not row_areas or side <= 0.0:
    return float("inf")
  s = sum(row_areas)
  if s <= 0.0:
    return float("inf")
  max_a = max(row_areas)
  min_a = min(row_areas)
  if min_a <= 0.0:
    return float("inf")
  side2 = side * side
  s2 = s * s
  return max((side2 * max_a) / s2, s2 / (side2 * min_a))


def squarify_rects(
    values: Sequence[float],
    x: float,
    y: float,
    w: float,
    h: float,
) -> List[Tuple[float, float, float, float]]:
  """Pure-Python Bruls–Huizing–van Wijk squarified treemap layout.

  Args:
    values: Positive numeric weights (must be sorted descending for optimal
      aspect ratios).
    x, y, w, h: Bounding box origin and dimensions.

  Returns:
    List of ``(rx, ry, rw, rh)`` rectangles matching ``values`` order.
  """
  total = sum(v for v in values if v > 0.0)
  if total <= 0.0 or w <= 0.0 or h <= 0.0:
    return []
  area_scale = (w * h) / total
  areas = [v * area_scale for v in values if v > 0.0]

  rects: List[Tuple[float, float, float, float]] = []
  cx, cy, cw, ch = x, y, w, h
  idx = 0
  n = len(areas)

  while idx < n and cw > 0.0 and ch > 0.0:
    short_side = min(cw, ch)
    row = [areas[idx]]
    idx += 1
    best_worst = _worst_aspect_ratio(row, short_side)
    while idx < n:
      cand = row + [areas[idx]]
      cand_worst = _worst_aspect_ratio(cand, short_side)
      if cand_worst <= best_worst:
        row = cand
        best_worst = cand_worst
        idx += 1
      else:
        break

    row_sum = sum(row)
    if cw >= ch:
      strip_w = row_sum / ch
      ry = cy + ch
      for a in row:
        rh = a / strip_w if strip_w > 0 else 0.0
        ry -= rh
        rects.append((cx, ry, strip_w, rh))
      cx += strip_w
      cw -= strip_w
    else:
      strip_h = row_sum / cw
      rx = cx
      for a in row:
        rw = a / strip_h if strip_h > 0 else 0.0
        rects.append((rx, cy + ch - strip_h, rw, strip_h))
        rx += rw
      ch -= strip_h

  return rects


def plot_lookthrough_treemap(
    company_df: pd.DataFrame,
    output_path: str,
    title: str,
    top_n: int = 100,
    exclude_tickers: Sequence[str] = (),
    show_values: bool = True,
) -> str:
  """Renders a Finviz-style sector-grouped Top-N look-through treemap PNG.

  Args:
    company_df: Output DataFrame from :func:`compute_lookthrough_holdings`.
    output_path: Destination PNG file path.
    title: Plot title string.
    top_n: Maximum number of individual company tiles to render (default 100).
    exclude_tickers: Optional tickers to exclude (e.g. ``("GOOG",)``).
    show_values: If True (default), include dollar amounts on large tiles and
      in the subtitle; set False for privacy-safe percentage-only treemaps.

  Returns:
    The saved ``output_path`` string, or empty string if no data.
  """
  if company_df.empty:
    return ""
  excl = {canonicalize_ticker(t) for t in exclude_tickers}
  df = company_df[~company_df["Ticker"].isin(excl)].copy()
  df = df[df["Total_Value"] > 0.0].head(top_n)
  if df.empty:
    return ""

  denom = float(df["Total_Value"].sum())
  sec_totals = df.groupby("Sector")["Total_Value"].sum().sort_values(
      ascending=False)
  sec_names = list(sec_totals.index)
  sec_vals = [float(v) for v in sec_totals.values]

  fig, ax = plt.subplots(figsize=(16, 10))
  fig.patch.set_facecolor("#111827")
  ax.set_facecolor("#111827")
  ax.set_xlim(0, 100)
  ax.set_ylim(0, 100)
  ax.axis("off")

  sec_rects = squarify_rects(sec_vals, 0.4, 0.4, 99.2, 94.2)

  for sec_name, (sx, sy, sw, sh) in zip(sec_names, sec_rects):
    sec_color = SECTOR_PALETTE.get(sec_name, "#374151")
    sec_df = df[df["Sector"] == sec_name].sort_values("Total_Value",
                                                      ascending=False)
    sec_pct = float(sec_df["Total_Value"].sum()) / denom * 100.0

    # Reserve a slim dark header bar inside sufficiently tall sector blocks.
    hdr_h = min(2.6, sh * 0.22) if (sh >= 7.0 and sw >= 10.0) else 0.0
    inner_h = max(0.0, sh - hdr_h - 0.35)
    inner_w = max(0.0, sw - 0.35)

    # Outer sector container border.
    ax.add_patch(
        mpatches.Rectangle(
            (sx, sy),
            sw,
            sh,
            facecolor="#1F2937",
            edgecolor="#0B0F19",
            linewidth=1.6,
            zorder=1,
        ))
    if hdr_h > 0.0:
      header_txt = f"{sec_name.upper()} ({sec_pct:.1f}%)"
      max_chars = max(6, int(sw * 1.15))
      if len(header_txt) > max_chars:
        header_txt = header_txt[:max_chars - 1] + "…"
      ax.text(
          sx + 0.5,
          sy + sh - hdr_h * 0.52,
          header_txt,
          color="#F9FAFB",
          fontsize=max(6.5, min(9.0, sw * 0.28)),
          fontweight="bold",
          va="center",
          ha="left",
          zorder=4,
      )

    if inner_w <= 0.0 or inner_h <= 0.0:
      continue
    tile_vals = [float(v) for v in sec_df["Total_Value"].values]
    tile_rects = squarify_rects(tile_vals, sx + 0.18, sy + 0.18, inner_w,
                                inner_h)
    for (_, row), (tx, ty, tw, th) in zip(sec_df.iterrows(), tile_rects):
      t_sym = str(row["Ticker"])
      t_val = float(row["Total_Value"])
      t_pct = t_val / denom * 100.0
      ax.add_patch(
          mpatches.Rectangle(
              (tx, ty),
              tw,
              th,
              facecolor=sec_color,
              edgecolor="#111827",
              linewidth=0.8,
              alpha=0.90,
              zorder=2,
          ))
      # Adaptive text density based on tile area and minimum dimension.
      min_dim = min(tw, th)
      if tw >= 6.0 and th >= 5.0:
        fs = max(7.0, min(14.0, min_dim * 0.72))
        label = (f"{t_sym}\n{t_pct:.1f}%\n${t_val/1000:,.0f}K"
                 if show_values else f"{t_sym}\n{t_pct:.1f}%")
        ax.text(tx + tw / 2,
                ty + th / 2,
                label,
                color="#FFFFFF",
                fontsize=fs,
                fontweight="bold",
                ha="center",
                va="center",
                zorder=3)
      elif tw >= 3.4 and th >= 3.0:
        fs = max(5.8, min(9.5, min_dim * 0.95))
        label = f"{t_sym}\n{t_pct:.1f}%"
        ax.text(tx + tw / 2,
                ty + th / 2,
                label,
                color="#FFFFFF",
                fontsize=fs,
                fontweight="bold",
                ha="center",
                va="center",
                zorder=3)
      elif tw >= 2.0 and th >= 1.8:
        fs = max(4.8, min(7.0, min_dim * 1.15))
        ax.text(tx + tw / 2,
                ty + th / 2,
                t_sym,
                color="#F3F4F6",
                fontsize=fs,
                fontweight="bold",
                ha="center",
                va="center",
                zorder=3)

  if show_values:
    subtitle = (f"Top {len(df)} Companies = ${denom:,.0f} "
                f"(Direct + Decomposed Index/Thematic ETFs & 401k)")
  else:
    subtitle = (f"Top {len(df)} Companies — Relative Equity Weights "
                f"(Direct + Decomposed Index/Thematic ETFs & 401k)")
  ax.text(0.5,
          98.2,
          title,
          color="#FFFFFF",
          fontsize=15,
          fontweight="bold",
          va="center",
          ha="left")
  ax.text(0.5,
          95.7,
          subtitle,
          color="#9CA3AF",
          fontsize=10,
          va="center",
          ha="left")

  plt.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
  save_optimized_png(output_path, dpi=150)
  plt.close(fig)
  return output_path


def main() -> None:
  """CLI entrypoint to export and inspect household ETF look-through weights."""
  parser = argparse.ArgumentParser(
      description="Export household ETF look-through single-company exposure.")
  parser.add_argument(
      "--portfolios-dir",
      default=str(PROJECT_ROOT / "portfolios"),
      help="Base portfolios directory containing tsvs/.",
  )
  parser.add_argument(
      "--offline",
      action="store_true",
      help="Use cached ETF holdings only without network fetches.",
  )
  parser.add_argument(
      "--print-top",
      type=int,
      default=15,
      help="Log top-N underlying companies after export (0 to skip).",
  )
  args = parser.parse_args()

  logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
  df, meta = export_lookthrough_portfolio(
      Path(args.portfolios_dir),
      offline=args.offline,
  )
  if not df.empty and args.print_top > 0:
    top = df.head(args.print_top)[[
        "Ticker", "Sector", "Direct_Value", "ETF_Value", "Total_Value",
        "Equity_Weight_Pct", "Ex_Emp_Weight_Pct", "Top_Sources"
    ]]
    logger.info("Top %d look-through holdings (%.1f%% coverage):\n%s",
                min(args.print_top, len(df)), meta.get("coverage_pct", 0.0),
                top.to_string(index=False))


if __name__ == "__main__":
  main()
