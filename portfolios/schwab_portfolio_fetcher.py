"""Charles Schwab Trader API portfolio fetcher and hybrid TSV exporter.

Mirrors the 9-column TSV contract of ``yahoo_portfolio_fetcher.py`` so
``portfolio_processor.py`` and ``reports/generate_portfolio_report.py`` consume
Schwab accounts seamlessly. Uses ``schwab_client.py`` for OAuth 2.0 and API
requests; see ``apis/schwab/SCHWAB_API.md`` for setup and OAuth details.
"""

import argparse
import glob
import json
import logging
import math
import os
import re
import sys
import time
from typing import Any, Dict, List, Optional, Set

import pandas as pd

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
  sys.path.insert(0, PROJECT_ROOT)

import config
from portfolios.yahoo_portfolio_fetcher import get_ignored_portfolio_prefixes
from portfolios.yahoo_portfolio_fetcher import load_env_file
from portfolios.yahoo_portfolio_fetcher import prune_stale_portfolio_tsvs
from portfolios.yahoo_portfolio_fetcher import safe_portfolio_name
from portfolios.yahoo_portfolio_fetcher import save_combined_portfolio_tsv
from schwab_client import build_authorization_url
from schwab_client import DEFAULT_REDIRECT_URI
from schwab_client import DEFAULT_TOKEN_FILENAME
from schwab_client import ensure_valid_access_token
from schwab_client import extract_auth_code
from schwab_client import get_refresh_token_remaining_secs
from schwab_client import load_tokens
from schwab_client import REFRESH_TOKEN_TTL_SECS
from schwab_client import run_interactive_auth
from schwab_client import save_tokens
from schwab_client import SchwabClient

logger = logging.getLogger(__name__)

DEFAULT_CACHE_FILENAME = "schwab_portfolio.json"
SUMMARY_COLUMNS = [
    "Portfolio_Name",
    "Total_Value",
    "Position_Count",
    "Total_Gain_Net",
    "Total_Gain_Pct",
    "Daily_Gain_Net",
    "Daily_Gain_Pct",
]

# Re-exported for callers/tests importing OAuth helpers from this module.
__all__ = [
    "REFRESH_TOKEN_TTL_SECS",
    "build_authorization_url",
    "ensure_valid_access_token",
    "export_schwab_portfolios",
    "extract_auth_code",
    "load_tokens",
    "main",
    "normalize_account",
    "normalize_position",
    "rebuild_aggregates_from_tsvs",
    "save_tokens",
]


def _to_float(value: Any, default: float = 0.0) -> float:
  """Safely coerces a JSON or TSV numeric field to a finite float."""
  if value is None:
    return default
  try:
    num = float(value)
    return default if math.isnan(num) else num
  except (TypeError, ValueError):
    return default


def load_account_name_map(raw_json: str) -> Dict[str, str]:
  """Parses ``SCHWAB_ACCOUNT_NAMES`` JSON mapping from ``portfolios/.env``."""
  if not raw_json or not raw_json.strip():
    return {}
  try:
    parsed = json.loads(raw_json)
    if isinstance(parsed, dict):
      return {str(k): str(v) for k, v in parsed.items()}
  except json.JSONDecodeError as exc:
    logger.warning("Invalid SCHWAB_ACCOUNT_NAMES JSON; ignoring: %s", exc)
  return {}


def resolve_account_display_name(
    account_number: str,
    account_type: str,
    name_map: Dict[str, str],
) -> str:
  """Resolves display name via exact number, last-4, last-3, or fallback."""
  clean_num = str(account_number or "").strip()
  last4 = clean_num[-4:] if len(clean_num) >= 4 else clean_num
  last3 = clean_num[-3:] if len(clean_num) >= 3 else clean_num
  for candidate in (clean_num, last4, last3):
    if candidate and candidate in name_map:
      return name_map[candidate]
  acct_label = (account_type or "BROKERAGE").strip().upper()
  return f"Charles Schwab : {acct_label}" + (f" -{last4}" if last4 else "")


def fetch_position_quotes(
    client: SchwabClient,
    accounts_payload: List[Dict[str, Any]],
) -> Dict[str, Dict[str, float]]:
  """Fetches batch Level 1 netChange quotes for off-hours day P&L fallback."""
  symbols: Set[str] = set()
  for wrapper in accounts_payload:
    acct = wrapper.get("securitiesAccount", wrapper)
    if isinstance(acct, dict):
      for pos in acct.get("positions") or []:
        sym = str((pos.get("instrument") or {}).get("symbol") or "").strip()
        if sym:
          symbols.add(sym.upper())
  if not symbols:
    return {}

  quotes_map: Dict[str, Dict[str, float]] = {}
  try:
    raw_quotes = client.get_quotes(sorted(symbols), fields="quote")
    for sym, item in raw_quotes.items():
      if sym.startswith("_") or not isinstance(item, dict):
        continue
      quote = item.get("quote") or {}
      if quote.get("netChange") is not None:
        quotes_map[sym.upper()] = {
            "netChange": _to_float(quote.get("netChange")),
            "netPercentChange": _to_float(quote.get("netPercentChange")),
        }
  except Exception as exc:
    logger.warning("Could not fetch Schwab quote fallback for day P&L: %s", exc)
  return quotes_map


def _is_corrupt_day_pnl(
    pos: Dict[str, Any],
    day_net: float,
    cost_basis: float,
    market_value: float = 0.0,
    qty: float = 0.0,
    quote_entry: Optional[Dict[str, float]] = None,
) -> bool:
  """Detects Schwab off-hours day-P&L resets and ACATS transfer artifacts."""
  day_cost = _to_float(pos.get("currentDayCost"))
  # 1. In-kind ACATS/transfer share arrival (qty jumped with zero purchase cost).
  if (pos.get("previousSessionLongQuantity") is not None and day_cost == 0.0):
    prev_qty = _to_float(pos.get("previousSessionLongQuantity"))
    long_qty = _to_float(pos.get("longQuantity"))
    if abs(long_qty - prev_qty) > 1e-4:
      return True
  # 2. Classic off-hours reset where currentDayProfitLoss == -costBasis.
  if day_net < 0.0 < day_cost:
    if abs(day_net + day_cost) <= max(1.0, 0.005 * day_cost):
      if cost_basis > 0.0 and abs(day_cost - cost_basis) <= max(
          1.0, 0.02 * cost_basis):
        prev_qty = _to_float(pos.get("previousSessionLongQuantity"))
        if pos.get("previousSessionLongQuantity") is None or prev_qty > 0.0:
          return True
  # 3. Gross divergence (>5% of market value) from live Level-1 quote day move.
  if quote_entry is not None and market_value > 0.0 and qty != 0.0:
    expected_day = qty * quote_entry["netChange"]
    if abs(day_net - expected_day) > max(50.0, 0.05 * market_value):
      return True
  return False


def normalize_position(
    pos: Dict[str, Any],
    quotes_map: Optional[Dict[str, Dict[str, float]]] = None,
    corrupt_counter: Optional[List[int]] = None,
) -> Optional[Dict[str, Any]]:
  """Converts one Schwab position into the pipeline 9-column TSV schema."""
  instrument = pos.get("instrument") or {}
  symbol = str(instrument.get("symbol") or "").strip()
  if not symbol:
    return None

  qty = _to_float(pos.get("longQuantity")) - _to_float(pos.get("shortQuantity"))
  market_value = _to_float(pos.get("marketValue"))
  if qty == 0.0 and market_value == 0.0:
    return None

  abs_qty = abs(qty)
  current_price = round(market_value / abs_qty, 2) if abs_qty > 0 else 0.0

  avg_keys = (("taxLotAverageShortPrice", "averageShortPrice",
               "averagePrice") if qty < 0 else
              ("taxLotAverageLongPrice", "averageLongPrice", "averagePrice"))
  avg_price = _to_float(next((pos.get(k) for k in avg_keys if pos.get(k)), 0.0))

  if (pos.get("longOpenProfitLoss") is not None or
      pos.get("shortOpenProfitLoss") is not None):
    unrealized_net = (_to_float(pos.get("longOpenProfitLoss")) +
                      _to_float(pos.get("shortOpenProfitLoss")))
    cost_basis = market_value - unrealized_net
  elif avg_price > 0 and abs_qty > 0:
    cost_basis = abs_qty * avg_price
    unrealized_net = market_value - cost_basis
  else:
    cost_basis = market_value
    unrealized_net = 0.0

  unrealized_pct = (round(
      (unrealized_net / cost_basis) * 100.0, 2) if cost_basis > 0 else 0.0)

  day_net = _to_float(pos.get("currentDayProfitLoss"))
  quote_entry = (quotes_map or {}).get(symbol.upper())
  corrupt_day = _is_corrupt_day_pnl(
      pos,
      day_net,
      cost_basis,
      market_value=market_value,
      qty=qty,
      quote_entry=quote_entry,
  )

  if corrupt_day or (day_net == 0.0 and quote_entry is not None):
    if corrupt_day and corrupt_counter is not None:
      corrupt_counter[0] += 1
    if quote_entry is not None:
      day_net = round(qty * quote_entry["netChange"], 2)
      day_pct = round(quote_entry["netPercentChange"], 2)
    elif instrument.get("netChange") is not None:
      day_net = round(qty * _to_float(instrument.get("netChange")), 2)
      prev_val = market_value - day_net
      day_pct = round((day_net / prev_val) * 100.0, 2) if prev_val > 0 else 0.0
    else:
      day_net = 0.0
      day_pct = 0.0
  elif pos.get("currentDayProfitLossPercentage") is not None:
    day_pct = round(_to_float(pos.get("currentDayProfitLossPercentage")), 2)
  else:
    prev_val = market_value - day_net
    day_pct = round((day_net / prev_val) * 100.0, 2) if prev_val > 0 else 0.0

  return {
      "Ticker": symbol,
      "Price": current_price,
      "Quantity": qty,
      "Current_Value": market_value,
      "Cost_Basis": cost_basis,
      "Unrealized_PnL_Net": unrealized_net,
      "Unrealized_PnL_Pct": unrealized_pct,
      "Day_Change_Net": day_net,
      "Day_Change_Pct": day_pct,
  }


def normalize_account(
    account_wrapper: Dict[str, Any],
    name_map: Dict[str, str],
    quotes_map: Optional[Dict[str, Dict[str, float]]] = None,
) -> Optional[Dict[str, Any]]:
  """Normalizes one Schwab account payload into rows and summary metadata."""
  account = account_wrapper.get("securitiesAccount", account_wrapper)
  if not isinstance(account, dict):
    return None

  account_number = str(account.get("accountNumber") or "unknown")
  display_name = resolve_account_display_name(
      account_number,
      str(account.get("type") or "BROKERAGE"),
      name_map,
  )

  corrupt_counter = [0]
  rows: List[Dict[str, Any]] = []
  for pos in account.get("positions") or []:
    normalized = normalize_position(
        pos,
        quotes_map=quotes_map,
        corrupt_counter=corrupt_counter,
    )
    if normalized is not None:
      rows.append(normalized)

  if corrupt_counter[0] > 0:
    logger.warning(
        "Detected Schwab off-hours day P&L reset on %d position(s) in '%s'; "
        "applied quote fallback.",
        corrupt_counter[0],
        display_name,
    )

  balances = account.get("currentBalances") or {}
  cash_balance = _to_float(balances.get("cashBalance"))
  liquidation_val = _to_float(balances.get("liquidationValue"))
  position_count = len(rows)

  if cash_balance > 0:
    rows.append({
        "Ticker": "CASH",
        "Price": 1.0,
        "Quantity": round(cash_balance, 2),
        "Current_Value": round(cash_balance, 2),
        "Cost_Basis": round(cash_balance, 2),
        "Unrealized_PnL_Net": 0.0,
        "Unrealized_PnL_Pct": 0.0,
        "Day_Change_Net": 0.0,
        "Day_Change_Pct": 0.0,
    })

  computed_val = sum(float(r["Current_Value"]) for r in rows)
  total_value = liquidation_val if liquidation_val > 0 else computed_val
  if total_value == 0.0 and not rows:
    logger.warning("Skipping Schwab account '%s' with 0 liquidation value.",
                   display_name)
    return None

  total_gain = sum(float(r["Unrealized_PnL_Net"]) for r in rows)
  total_cost = sum(float(r["Cost_Basis"]) for r in rows)
  daily_gain = sum(float(r["Day_Change_Net"]) for r in rows)
  prev_total = total_value - daily_gain

  return {
      "name": display_name,
      "account_number": account_number,
      "rows": rows,
      "summary": {
          "Portfolio_Name":
              display_name,
          "Total_Value":
              round(total_value, 2),
          "Position_Count":
              position_count,
          "Total_Gain_Net":
              round(total_gain, 2),
          "Total_Gain_Pct":
              round((total_gain / total_cost) *
                    100.0, 2) if total_cost > 0 else 0.0,
          "Daily_Gain_Net":
              round(daily_gain, 2),
          "Daily_Gain_Pct":
              round((daily_gain / prev_total) *
                    100.0, 2) if prev_total > 0 else 0.0,
      },
  }


def _is_ignored_portfolio(display_name: str, safe_name: str) -> bool:
  """Checks whether a portfolio matches ``IGNORED_PORTFOLIO_PREFIXES``."""
  candidates = (display_name.lower(), safe_name.lower(),
                safe_name.lower().replace("_", " "))
  for prefix in get_ignored_portfolio_prefixes():
    low = prefix.lower()
    if any(
        c.startswith(low) for c in candidates) or safe_name.lower().startswith(
            safe_portfolio_name(prefix)):
      return True
  return False


def _load_summary_buckets(summary_path: str) -> Dict[str, List[Dict[str, Any]]]:
  """Loads existing ``portfolio_summary.tsv`` grouped by normalized name."""
  buckets: Dict[str, List[Dict[str, Any]]] = {}
  if not os.path.exists(summary_path):
    return buckets
  try:
    df = pd.read_csv(summary_path, sep="\t")
  except (OSError, pd.errors.EmptyDataError, ValueError) as exc:
    logger.warning("Could not read existing %s: %s", summary_path, exc)
    return buckets
  if df.empty or "Portfolio_Name" not in df.columns:
    return buckets
  for record in df.to_dict(orient="records"):
    name = str(record.get("Portfolio_Name") or "").strip()
    if not name:
      continue
    buckets.setdefault(safe_portfolio_name(name), []).append({
        "Portfolio_Name": name,
        "Total_Value": round(_to_float(record.get("Total_Value")), 2),
        "Position_Count": int(round(_to_float(record.get("Position_Count")))),
        "Total_Gain_Net": round(_to_float(record.get("Total_Gain_Net")), 2),
        "Total_Gain_Pct": round(_to_float(record.get("Total_Gain_Pct")), 2),
        "Daily_Gain_Net": round(_to_float(record.get("Daily_Gain_Net")), 2),
        "Daily_Gain_Pct": round(_to_float(record.get("Daily_Gain_Pct")), 2),
    })
  return buckets


def _pop_existing_summary(
    buckets: Dict[str, List[Dict[str, Any]]],
    safe_name: str,
    tsv_total: float,
) -> Optional[Dict[str, Any]]:
  """Matches an existing summary row by exact or suffixed safe name."""
  key = safe_name
  if key not in buckets or not buckets[key]:
    prefixes = [
        k for k, vals in buckets.items()
        if vals and safe_name.startswith(f"{k}_")
    ]
    if not prefixes:
      return None
    key = max(prefixes, key=len)
  candidates = buckets[key]
  best_idx = min(
      range(len(candidates)),
      key=lambda i: abs(float(candidates[i]["Total_Value"]) - tsv_total),
  )
  return candidates.pop(best_idx)


def _synthesize_summary(safe_name: str, df: pd.DataFrame) -> Dict[str, Any]:
  """Synthesizes a summary row directly from a per-account TSV."""
  tickers: List[str] = (df["Ticker"].astype(str).str.strip().tolist()
                        if "Ticker" in df.columns else [])
  total_val = sum(_to_float(v) for v in df.get("Current_Value", []))
  total_gain = sum(_to_float(v) for v in df.get("Unrealized_PnL_Net", []))
  total_cost = sum(_to_float(v) for v in df.get("Cost_Basis", [])
                  ) if "Cost_Basis" in df.columns else (total_val - total_gain)
  daily_gain = sum(_to_float(v) for v in df.get("Day_Change_Net", []))
  prev_total = total_val - daily_gain
  return {
      "Portfolio_Name":
          safe_name,
      "Total_Value":
          round(total_val, 2),
      "Position_Count":
          sum(1 for t in tickers if t and t.upper() != "CASH"),
      "Total_Gain_Net":
          round(total_gain, 2),
      "Total_Gain_Pct":
          round(
              (total_gain / total_cost) * 100.0, 2) if total_cost > 0 else 0.0,
      "Daily_Gain_Net":
          round(daily_gain, 2),
      "Daily_Gain_Pct":
          round(
              (daily_gain / prev_total) * 100.0, 2) if prev_total > 0 else 0.0,
  }


def rebuild_aggregates_from_tsvs(
    portfolios_base_dir: str,
    active_portfolios: List[str],
    schwab_summaries: Optional[List[Dict[str, Any]]] = None,
) -> None:
  """Rebuilds summary and combined TSVs across all per-account TSVs on disk."""
  out_dir = os.path.join(portfolios_base_dir, "tsvs")
  summary_path = os.path.join(portfolios_base_dir, "portfolio_summary.tsv")
  os.makedirs(out_dir, exist_ok=True)

  existing_buckets = _load_summary_buckets(summary_path)
  schwab_by_safe = {
      safe_portfolio_name(str(item.get("Portfolio_Name") or "")): dict(item)
      for item in (schwab_summaries or [])
      if str(item.get("Portfolio_Name") or "").strip()
  }

  active_set = {safe_portfolio_name(p) for p in active_portfolios if p.strip()}
  meta_rows: List[Dict[str, Any]] = []
  combined_all: Dict[str, Dict[str, float]] = {}
  combined_active: Dict[str, Dict[str, float]] = {}

  for tsv_path in sorted(glob.glob(os.path.join(out_dir, "*.tsv"))):
    base = os.path.basename(tsv_path)
    if base.startswith("_") or "example" in base.lower():
      continue
    safe_name = os.path.splitext(base)[0]
    try:
      df = pd.read_csv(tsv_path, sep="\t")
    except (OSError, pd.errors.EmptyDataError, ValueError) as exc:
      logger.warning("Skipping unreadable TSV %s: %s", base, exc)
      continue
    if df.empty or "Ticker" not in df.columns:
      continue

    tsv_total = sum(_to_float(v) for v in df.get("Current_Value", []))
    if safe_name in schwab_by_safe:
      summary_row = schwab_by_safe.pop(safe_name)
      _pop_existing_summary(existing_buckets, safe_name, tsv_total)
    else:
      summary_row = (_pop_existing_summary(existing_buckets, safe_name,
                                           tsv_total) or
                     _synthesize_summary(safe_name, df))
    meta_rows.append(summary_row)

    display_name = str(summary_row["Portfolio_Name"])
    if _is_ignored_portfolio(display_name, safe_name):
      logger.info("Ignoring portfolio '%s' (%s) in combined aggregates.",
                  display_name, safe_name)
      continue

    targets = ((combined_all, combined_active) if safe_name in active_set else
               (combined_all,))
    for row in df.to_dict(orient="records"):
      sym = str(row.get("Ticker") or "").strip()
      if not sym:
        continue
      for bucket in targets:
        entry = bucket.setdefault(
            sym, {
                "Quantity": 0.0,
                "Current_Value": 0.0,
                "Unrealized_PnL_Net": 0.0,
                "Day_Change_Net": 0.0,
            })
        entry["Quantity"] += _to_float(row.get("Quantity"))
        entry["Current_Value"] += _to_float(row.get("Current_Value"))
        entry["Unrealized_PnL_Net"] += _to_float(row.get("Unrealized_PnL_Net"))
        entry["Day_Change_Net"] += _to_float(row.get("Day_Change_Net"))

  if meta_rows:
    meta_df = (pd.DataFrame(meta_rows)[SUMMARY_COLUMNS].sort_values(
        by="Total_Value", ascending=False).round(2))
    meta_df.to_csv(summary_path, sep="\t", index=False)
    logger.info("Saved unified Portfolio Summary (%d accounts) to %s",
                len(meta_df), summary_path)

  save_combined_portfolio_tsv(combined_all, out_dir, "_combined_portfolio.tsv")
  save_combined_portfolio_tsv(combined_active, out_dir,
                              "_combined_active_portfolio.tsv")


def export_schwab_portfolios(
    accounts_payload: List[Dict[str, Any]],
    portfolios_base_dir: str,
    active_portfolios: List[str],
    name_map: Dict[str, str],
    prune_stale: bool = False,
    write_summary: bool = True,
    merge_summary: bool = False,
    quotes_map: Optional[Dict[str, Dict[str, float]]] = None,
) -> List[str]:
  """Exports normalized Schwab accounts to TSVs matching the pipeline schema."""
  out_dir = os.path.join(portfolios_base_dir, "tsvs")
  os.makedirs(out_dir, exist_ok=True)

  seen_safe: Set[str] = set()
  written_files: Set[str] = set()
  meta_rows: List[Dict[str, Any]] = []

  for wrapper in accounts_payload:
    normalized = normalize_account(wrapper, name_map, quotes_map=quotes_map)
    if normalized is None:
      continue
    display_name = str(normalized["name"])
    safe_name = safe_portfolio_name(display_name)
    if safe_name in seen_safe:
      suffix = re.sub(r"[^a-z0-9]", "",
                      str(normalized["account_number"]).lower())[-6:] or "dup"
      safe_name = f"{safe_name}_{suffix}"
    seen_safe.add(safe_name)

    df = pd.DataFrame(normalized["rows"])
    if not df.empty:
      df = df.round(3)
    output_filename = f"{safe_name}.tsv"
    output_path = os.path.join(out_dir, output_filename)
    df.to_csv(output_path, sep="\t", index=False)
    written_files.add(output_filename)
    meta_rows.append(normalized["summary"])
    logger.info("Saved %d rows to %s", len(df), output_path)

  if prune_stale:
    prune_stale_portfolio_tsvs(out_dir, written_files)

  if merge_summary or write_summary:
    if not merge_summary and not prune_stale:
      # Standalone Schwab-only summary without overwriting external TSVs.
      if meta_rows:
        meta_df = (pd.DataFrame(meta_rows)[SUMMARY_COLUMNS].sort_values(
            by="Total_Value", ascending=False).round(2))
        meta_df.to_csv(
            os.path.join(portfolios_base_dir, "portfolio_summary.tsv"),
            sep="\t",
            index=False,
        )
      active_set = {safe_portfolio_name(p) for p in active_portfolios if p}
      comb_all: Dict[str, Dict[str, float]] = {}
      comb_act: Dict[str, Dict[str, float]] = {}
      for wrapper in accounts_payload:
        norm = normalize_account(wrapper, name_map, quotes_map=quotes_map)
        if norm is None:
          continue
        sname = safe_portfolio_name(str(norm["name"]))
        if _is_ignored_portfolio(str(norm["name"]), sname):
          continue
        buckets = (comb_all, comb_act) if sname in active_set else (comb_all,)
        for row in norm["rows"]:
          sym = str(row["Ticker"])
          for bucket in buckets:
            entry = bucket.setdefault(
                sym, {
                    "Quantity": 0.0,
                    "Current_Value": 0.0,
                    "Unrealized_PnL_Net": 0.0,
                    "Day_Change_Net": 0.0,
                })
            entry["Quantity"] += float(row["Quantity"])
            entry["Current_Value"] += float(row["Current_Value"])
            entry["Unrealized_PnL_Net"] += float(row["Unrealized_PnL_Net"])
            entry["Day_Change_Net"] += float(row["Day_Change_Net"])
      save_combined_portfolio_tsv(comb_all, out_dir, "_combined_portfolio.tsv")
      save_combined_portfolio_tsv(comb_act, out_dir,
                                  "_combined_active_portfolio.tsv")
    else:
      rebuild_aggregates_from_tsvs(
          portfolios_base_dir=portfolios_base_dir,
          active_portfolios=active_portfolios,
          schwab_summaries=meta_rows,
      )

  return sorted(written_files)


def _check_auth_status(
    client_id: str,
    client_secret: str,
    token_path: str,
) -> int:
  """Verifies Schwab credentials, 7-day token TTL, and API connectivity."""
  if not client_id or not client_secret:
    logger.error("Missing SCHWAB_CLIENT_ID or SCHWAB_CLIENT_SECRET in "
                 "portfolios/.env. See apis/schwab/SCHWAB_API.md.")
    return 1
  tokens = load_tokens(token_path)
  if not tokens:
    logger.error("No Schwab token file at %s. Run 'make schwab-auth'.",
                 token_path)
    return 1
  refresh_hours = get_refresh_token_remaining_secs(tokens) / 3600.0
  logger.info("Schwab refresh token remaining: %.1f hours", refresh_hours)
  if refresh_hours <= 0:
    logger.error("Schwab 7-day refresh token expired. Run 'make schwab-auth'.")
    return 1
  try:
    client = SchwabClient(client_id, client_secret, token_path)
    accounts = client.get_account_numbers()
    logger.info("Schwab API auth valid; %d account(s) visible.", len(accounts))
    return 0
  except Exception as exc:
    logger.error("Schwab API auth verification failed: %s", exc)
    return 1


def main() -> None:
  """CLI entry point for the Charles Schwab portfolio fetcher."""
  portfolios_base_dir = (os.environ.get("PORTFOLIOS_DATA_DIR") or
                         os.path.dirname(os.path.abspath(__file__)))

  parser = argparse.ArgumentParser(
      description="Fetch Charles Schwab portfolios via the Trader API.")
  parser.add_argument("--auth", action="store_true", help="Run OAuth login.")
  parser.add_argument("--check-auth", action="store_true", help="Verify auth.")
  parser.add_argument("--dump", action="store_true", help="Cache JSON only.")
  parser.add_argument("--local-json", type=str, help="Parse local JSON file.")
  parser.add_argument("--force", action="store_true", help="Bypass 1h cache.")
  parser.add_argument("--prune-stale",
                      action="store_true",
                      help="Remove TSVs not written by this Schwab run.")
  parser.add_argument("--merge-summary",
                      action="store_true",
                      help="Overlay Schwab TSVs and rebuild unified summaries.")
  args = parser.parse_args()

  logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

  env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
  load_env_file(env_path)

  client_id = os.environ.get("SCHWAB_CLIENT_ID", "").strip()
  client_secret = os.environ.get("SCHWAB_CLIENT_SECRET", "").strip()
  redirect_uri = os.environ.get("SCHWAB_REDIRECT_URI", DEFAULT_REDIRECT_URI)
  token_path = os.environ.get(
      "SCHWAB_TOKEN_PATH",
      os.path.join(portfolios_base_dir, DEFAULT_TOKEN_FILENAME),
  )
  if token_path and not os.path.isabs(token_path):
    token_path = os.path.join(PROJECT_ROOT, token_path)
  name_map = load_account_name_map(os.environ.get("SCHWAB_ACCOUNT_NAMES", ""))

  if args.auth:
    if not client_id or not client_secret:
      logger.error("Set SCHWAB_CLIENT_ID and SCHWAB_CLIENT_SECRET in %s.",
                   env_path)
      sys.exit(1)
    try:
      run_interactive_auth(client_id, client_secret, redirect_uri, token_path)
    except Exception as exc:
      logger.error("Interactive Schwab OAuth failed: %s", exc)
      sys.exit(1)
    sys.exit(0)

  if args.check_auth:
    sys.exit(_check_auth_status(client_id, client_secret, token_path))

  json_cache_path = os.path.join(portfolios_base_dir, DEFAULT_CACHE_FILENAME)
  local_json = args.local_json
  used_cache = False

  if not local_json and not args.force and not args.dump:
    if os.path.exists(json_cache_path):
      age_secs = time.time() - os.path.getmtime(json_cache_path)
      if age_secs < config.CACHE_YAHOO_PORTFOLIO_HOURS * 3600:
        logger.info("%s is %d minutes old (cache max: %dh). Using cached file.",
                    DEFAULT_CACHE_FILENAME, int(age_secs / 60),
                    config.CACHE_YAHOO_PORTFOLIO_HOURS)
        local_json = json_cache_path
        used_cache = True

  try:
    quotes_map: Optional[Dict[str, Dict[str, float]]] = None
    if local_json:
      logger.info("Loading local Schwab JSON from %s", local_json)
      with open(local_json, "r", encoding="utf-8") as handle:
        accounts_payload = json.load(handle)
      if (used_cache and not args.dump and client_id and client_secret and
          isinstance(accounts_payload, list)):
        try:
          client = SchwabClient(client_id, client_secret, token_path)
          quotes_map = fetch_position_quotes(client, accounts_payload)
        except Exception as exc:
          logger.warning("Skipping live quote fallback on cache: %s", exc)
    else:
      if not client_id or not client_secret:
        logger.error("Missing SCHWAB_CLIENT_ID/SECRET; set portfolios/.env or "
                     "pass --local-json.")
        sys.exit(1)
      client = SchwabClient(client_id, client_secret, token_path)
      accounts_payload = client.get_accounts(include_positions=True)
      with open(json_cache_path, "w", encoding="utf-8") as handle:
        json.dump(accounts_payload, handle, indent=2)
      logger.info("Updated local Schwab cache at %s", json_cache_path)
      if isinstance(accounts_payload, list):
        quotes_map = fetch_position_quotes(client, accounts_payload)

    if args.dump:
      sys.exit(0)
    if not isinstance(accounts_payload, list):
      logger.error("Unexpected Schwab payload type: %s",
                   type(accounts_payload).__name__)
      sys.exit(1)

    env_active = os.environ.get("ACTIVE_TRADING_PORTFOLIOS", "")
    active_list = [
        safe_portfolio_name(p) for p in env_active.split(",") if p.strip()
    ] if env_active else []

    export_schwab_portfolios(
        accounts_payload=accounts_payload,
        portfolios_base_dir=portfolios_base_dir,
        active_portfolios=active_list,
        name_map=name_map,
        prune_stale=args.prune_stale,
        merge_summary=args.merge_summary,
        quotes_map=quotes_map,
    )
  except Exception as exc:
    logger.error("Error running Charles Schwab portfolio fetcher: %s", exc)
    sys.exit(1)


if __name__ == "__main__":
  main()
