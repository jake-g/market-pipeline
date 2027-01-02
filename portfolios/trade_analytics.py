"""Reusable cross-brokerage trade analytics, hindsight grading, and audit engine.

Designed for annual or mid-year portfolio closeout reviews without hardcoding
any personal account numbers or financial figures. Parses Schwab Trader API
JSON, pasted Schwab/Vanguard/Wealthfront web transaction histories, and
``.private_git`` portfolio TSV snapshots into one canonical transaction ledger.
"""

from datetime import datetime
from datetime import timedelta
import io
import logging
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
import pandas as pd

import config
from portfolios import portfolio_lookthrough as pl

logger = logging.getLogger(__name__)

CANONICAL_TX_COLUMNS: List[str] = [
    "Date",
    "Month",
    "Account",
    "Platform",
    "Tax_Bucket",
    "Action",
    "Ticker",
    "Quantity",
    "Price",
    "Fees",
    "Amount",
    "Description",
    "Source",
]

CASH_PARK_TICKERS = frozenset({"CASH", "VMFXX", "VUSB", "SGOV", "BIL", "SHV"})
SOURCE_PRIORITY: Dict[str, int] = {
    "schwab_api": 1,
    "vanguard_web": 2,
    "schwab_web": 3,
    "schwab_equity_awards": 3,
    "wealthfront_cash_web": 4,
    "ira_tsv": 5,
}

_DATE_MDY_RE = re.compile(r"^\[?(\d{2}/\d{2}/\d{4})\]?(?:\([^)]*\))?$")
_MONEY_RE = re.compile(r"^-?\$[\d,]+(?:\.\d+)?$")
_NUM_RE = re.compile(r"^-?[\d,]+(?:\.\d+)?$")
_ACCT_NUM_RE = re.compile(r"\b(\d{4,8})\b")
_COMPACT_SCHWAB_RE = re.compile(
    r"^(\d{2}/\d{2}/\d{4})"
    r"(Buy|Sell|Qualified Dividend|Cash Dividend|Short Term Cap Gain|"
    r"Long Term Cap Gain|Journal|Margin Interest|Billing Invoice|"
    r"Bank Interest|Dividend|Reinvest Dividend|Reinvest Shares|"
    r"Non-Qualified Div|Foreign Tax Paid|MoneyLink Transfer|ACH|"
    r"Transfer|Wire|Cancel|Adjustment|Misc)"
    r"(?:Edit cost basis method)?"
    r"([A-Z0-9.\-]{1,6})?(.+?)(?:More)?$")
_WF_MONTH_DATE_RE = re.compile(
    r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+"
    r"(\d{1,2}),\s*(\d{4})$")


def _parse_money(raw: str) -> float:
  """Parses a currency string like ``-$1,234.56`` into a float."""
  cleaned = (raw or "").strip().replace(",", "").replace("$", "")
  if cleaned in ("", "—", "-", "Free", "N/A", "--"):
    return 0.0
  try:
    return float(cleaned)
  except ValueError:
    return 0.0


def _parse_qty(raw: str) -> float:
  """Parses a signed quantity string like ``-1,590.0000`` into a float."""
  cleaned = (raw or "").strip().replace(",", "")
  if cleaned in ("", "—", "-", "N/A", "--"):
    return 0.0
  try:
    return float(cleaned)
  except ValueError:
    return 0.0


def _clean_md_link(text: str) -> str:
  """Strips markdown link wrapper ``[label](url)`` to ``label``."""
  s = (text or "").strip()
  match = re.match(r"^\[([^\]]+)\]\([^)]*\)$", s)
  return match.group(1).strip() if match else s


def _normalize_date_mdy(raw: str) -> Optional[str]:
  """Converts ``MM/DD/YYYY`` (optionally markdown-linked) to ``YYYY-MM-DD``."""
  cleaned = _clean_md_link(raw)
  try:
    dt = datetime.strptime(cleaned, "%m/%d/%Y")
    return dt.strftime("%Y-%m-%d")
  except ValueError:
    return None


def _empty_tx_df() -> pd.DataFrame:
  """Returns an empty DataFrame with ``CANONICAL_TX_COLUMNS``."""
  return pd.DataFrame(columns=CANONICAL_TX_COLUMNS)


def _infer_vanguard_account(acct_line: str) -> Tuple[str, str]:
  """Maps a Vanguard account description line to ``(label, tax_bucket)``."""
  low = acct_line.lower()
  match = _ACCT_NUM_RE.search(acct_line)
  last4 = match.group(1)[-4:] if match else ""
  if "401(k)" in low:
    return (f"Vanguard 401(k) {last4}" if last4 else "Vanguard 401(k)", "401k")
  if "roth" in low:
    return (f"Vanguard Roth {last4}" if last4 else "Vanguard Roth", "Roth_IRA")
  if "trad" in low:
    return (f"Vanguard Trad IRA {last4}" if last4 else "Vanguard Trad IRA",
            "Trad_IRA")
  return (f"Vanguard Individual {last4}" if last4 else "Vanguard Brokerage",
          "Taxable")


def _map_vanguard_action(tx_type: str, description: str = "") -> str:
  """Maps a Vanguard transaction type string to a canonical Action."""
  low = tx_type.strip().lower()
  desc_low = description.strip().lower()
  if low in ("buy", "sell"):
    return low.upper()
  substring_map = (
      ("reinvestment", "BUY"),
      ("dividend", "DIVIDEND"),
      ("capital gain", "CAP_GAIN"),
      ("plan contribution", "CONTRIBUTION"),
      ("source to source", "ROTH_CONVERSION"),
      ("fund to fund", "ROTH_CONVERSION"),
      ("miscellaneous credits", "DIVIDEND"),
      ("fee", "FEE"),
      ("account closure", "FEE"),
      ("sweep out", "JOURNAL"),
      ("sweep in", "JOURNAL"),
      ("transfer (outgoing)", "TRANSFER_OUT"),
      ("transfer (incoming)", "TRANSFER_IN"),
      ("conversion", "ROTH_CONVERSION"),
  )
  for key, action in substring_map:
    if key in low:
      return action
  return "ROTH_CONVERSION" if "conversion" in desc_low else "OTHER"


def parse_schwab_api_transactions(
    raw_txns: Sequence[Dict[str, Any]],
    account_label: str,
    tax_bucket: str,
    description_ticker_map: Optional[Dict[str, str]] = None,
) -> pd.DataFrame:
  """Normalizes Schwab Trader API ``/transactions`` JSON objects.

  Args:
    raw_txns: List of transaction dicts returned by Schwab Trader API.
    account_label: Human-readable account name (e.g. ``Schwab Individual 1001``).
    tax_bucket: Tax bucket (``Taxable``, ``Roth_IRA``, ``HSA``).
    description_ticker_map: Optional lowercase substring -> ticker overrides
      for resolving dividend/distribution descriptions lacking a symbol field.

  Returns:
    DataFrame conforming to ``CANONICAL_TX_COLUMNS``.
  """
  rows: List[Dict[str, Any]] = []
  for tx in raw_txns:
    tx_type = str(tx.get("type") or "").upper()
    desc = str(tx.get("description") or "").strip()
    raw_dt = str(tx.get("tradeDate") or tx.get("time") or "")[:10]
    if not raw_dt:
      continue
    net_amount = float(tx.get("netAmount") or 0.0)
    items = tx.get("transferItems") or []

    ticker = ""
    qty = 0.0
    price = 0.0
    fees = 0.0
    non_cash_item = None
    for item in items:
      inst = item.get("instrument") or {}
      asset_type = str(inst.get("assetType") or "").upper()
      fee_type = str(item.get("feeType") or "").upper()
      amt = float(item.get("amount") or 0.0)
      if fee_type:
        fees += abs(amt)
      elif asset_type not in ("CURRENCY", ""):
        non_cash_item = item

    if non_cash_item is not None:
      inst = non_cash_item.get("instrument") or {}
      ticker = str(inst.get("symbol") or "").strip().upper()
      qty = float(non_cash_item.get("amount") or 0.0)
      price = float(non_cash_item.get("price") or 0.0)
      if price == 0.0 and qty != 0.0 and net_amount != 0.0:
        price = round(abs(net_amount) / abs(qty), 4)
      if price == 0.0:
        price = float(inst.get("closingPrice") or 0.0)

    action = "OTHER"
    desc_low = desc.lower()
    if tx_type == "TRADE":
      if "system transfer" in desc_low or (net_amount == 0.0 and qty != 0.0):
        action = "TRANSFER_IN" if qty >= 0 else "TRANSFER_OUT"
      elif qty > 0:
        action = "BUY"
      elif qty < 0:
        action = "SELL"
      else:
        action = "BUY" if net_amount < 0 else "SELL"
    elif tx_type == "DIVIDEND_OR_INTEREST":
      if "cap gain" in desc_low or "capital gain" in desc_low:
        action = "CAP_GAIN"
      elif "margin interest" in desc_low or ("interest" in desc_low and
                                             net_amount < 0):
        action = "MARGIN_INTEREST"
      elif "interest" in desc_low:
        action = "INTEREST"
      elif "fee" in desc_low or "subscription" in desc_low:
        action = "FEE"
      else:
        action = "DIVIDEND"
    elif tx_type == "RECEIVE_AND_DELIVER":
      action = "TRANSFER_IN" if qty >= 0 else "TRANSFER_OUT"
    elif tx_type == "JOURNAL":
      if "subscription" in desc_low or "billing" in desc_low:
        action = "FEE"
      elif "margin interest" in desc_low:
        action = "MARGIN_INTEREST"
      else:
        action = "JOURNAL"
    elif tx_type == "CASH_RECEIPT":
      action = "TRANSFER_IN"
    elif tx_type == "SMA_ADJUSTMENT":
      action = "JOURNAL"

    # Infer ticker for dividend descriptions when non-cash item is omitted.
    if not ticker and action in ("DIVIDEND", "CAP_GAIN"):
      words = desc.split()
      ignore_words = {
          "ETF", "INC", "LTD", "ADR", "CORP", "PLC", "TRUST", "FUND", "CLASS",
          "CO", "SHS", "ORD", "THE", "OF", "AND", "A", "C", "B", "N", "V"
      }
      if description_ticker_map:
        for substr, mapped_sym in description_ticker_map.items():
          if substr in desc_low:
            ticker = mapped_sym
            break
      if (not ticker and words and words[-1].isupper() and
          len(words[-1]) <= 5 and words[-1] not in ignore_words):
        ticker = words[-1]

    if action == "BUY":
      qty = abs(qty)
    elif action == "SELL":
      qty = -abs(qty)

    rows.append({
        "Date": raw_dt,
        "Month": raw_dt[:7],
        "Account": account_label,
        "Platform": "Charles Schwab",
        "Tax_Bucket": tax_bucket,
        "Action": action,
        "Ticker": ticker,
        "Quantity": round(qty, 6),
        "Price": round(price, 4),
        "Fees": round(fees, 4),
        "Amount": round(net_amount, 2),
        "Description": desc[:120],
        "Source": "schwab_api",
    })
  return pd.DataFrame(
      rows, columns=CANONICAL_TX_COLUMNS) if rows else (_empty_tx_df())


def _parse_schwab_multiline_block(
    lines: Sequence[str],
    default_account: str,
) -> List[Dict[str, Any]]:
  """Parses multi-line Schwab web transaction rows (tabs separated)."""
  rows: List[Dict[str, Any]] = []
  i = 0
  n = len(lines)
  while i < n:
    dt = _normalize_date_mdy(lines[i])
    if dt is None or i + 1 >= n:
      i += 1
      continue
    tx_type = lines[i + 1].strip()
    if tx_type not in (
        "Buy",
        "Sell",
        "Journal",
        "Cash Dividend",
        "Qualified Dividend",
        "Short Term Cap Gain",
        "Long Term Cap Gain",
        "Margin Interest",
        "Billing Invoice",
        "Reinvest Dividend",
        "Reinvest Shares",
    ):
      i += 1
      continue
    j = i + 2
    while j < n and not lines[j].strip():
      j += 1
    if j >= n:
      break
    payload = lines[j].strip()
    parts = [p.strip() for p in payload.split("\t")]
    if len(parts) < 3:
      i += 1
      continue
    ticker = parts[0].upper() if re.match(r"^[A-Z0-9.\-]{1,6}$",
                                          parts[0].upper()) else ""
    desc = parts[1] if len(parts) > 1 else ""
    qty = _parse_qty(parts[2]) if len(parts) > 2 else 0.0
    price = _parse_money(parts[3]) if len(parts) > 3 else 0.0
    fees = _parse_money(parts[4]) if len(parts) > 4 else 0.0
    amount = _parse_money(parts[5]) if len(parts) > 5 else 0.0

    low_type = tx_type.lower()
    if low_type == "journal":
      action = "JOURNAL"
      ticker = ""
      desc = parts[0] if parts else ""
      money_vals = [_parse_money(p) for p in parts if "$" in p]
      qty = 0.0
      price = 0.0
      fees = 0.0
      amount = money_vals[-1] if money_vals else 0.0
    elif low_type == "buy" or "reinvest" in low_type:
      action = "BUY"
      qty = abs(qty)
    elif low_type == "sell":
      action = "SELL"
      qty = -abs(qty)
    elif "dividend" in low_type:
      action = "DIVIDEND"
    elif "cap gain" in low_type:
      action = "CAP_GAIN"
    elif "margin interest" in low_type:
      action = "MARGIN_INTEREST"
    elif "billing" in low_type:
      action = "FEE"
    else:
      action = "JOURNAL"

    rows.append({
        "Date": dt,
        "Month": dt[:7],
        "Account": default_account,
        "Platform": "Charles Schwab",
        "Tax_Bucket": "Taxable",
        "Action": action,
        "Ticker": ticker,
        "Quantity": round(qty, 6),
        "Price": round(price, 4),
        "Fees": round(fees, 4),
        "Amount": round(amount, 2),
        "Description": desc[:120],
        "Source": "schwab_web",
    })
    i = j + 1
  return rows


def _extract_amounts_and_price(tail: str) -> Tuple[float, float, float, float]:
  """Extracts ``(qty, price, fees, amount)`` from compact Schwab row tail."""
  money_tokens = re.findall(r"-?\$[\d,]+(?:\.\d+)?", tail)
  amount = _parse_money(money_tokens[-1]) if money_tokens else 0.0
  fees = 0.0
  price = 0.0
  if len(money_tokens) == 3:
    price = _parse_money(money_tokens[0])
    fees = abs(_parse_money(money_tokens[1]))
  elif len(money_tokens) == 2:
    price = _parse_money(money_tokens[0])
  elif len(money_tokens) == 1:
    price = abs(amount)

  qty = 0.0
  if money_tokens:
    idx = tail.find(money_tokens[0])
    prefix = tail[:idx].strip()
    num_match = re.search(r"(-?[\d,]+(?:\.\d+)?)$", prefix)
    if num_match:
      qty = _parse_qty(num_match.group(1))
  return qty, price, fees, amount


def parse_schwab_web_text(
    text: str,
    default_account: str = "Schwab Individual",
    known_tickers: Optional[Sequence[str]] = None,
) -> pd.DataFrame:
  """Parses pasted Schwab Individual & Equity Award Center web tables.

  Supports both multi-line tab-separated copy-pastes and compact single-line
  browser copy-pastes (where ``More`` concatenates rows without newlines).

  Args:
    text: Raw pasted text containing Schwab transaction tables.
    default_account: Label applied to Individual brokerage rows.
    known_tickers: Optional ticker symbols used to match concatenated rows;
      defaults to alphanumeric uppercase tickers in ``config.SECTORS``.

  Returns:
    DataFrame conforming to ``CANONICAL_TX_COLUMNS``.
  """
  rows: List[Dict[str, Any]] = []
  raw_lines = [line.rstrip() for line in text.splitlines()]
  if known_tickers is None:
    pool = {
        t.upper()
        for tlist in config.SECTORS.values()
        for t in tlist
        if t.isalpha() and t.isupper() and len(t) <= 5
    }
  else:
    pool = {t.upper() for t in known_tickers if t}
  sym_prefix_re = (re.compile(r"^(" +
                              "|".join(sorted(pool, key=len, reverse=True)) +
                              r")") if pool else None)

  # First extract multi-line tab-separated Schwab web blocks.
  vg_split = [
      idx for idx, line in enumerate(raw_lines)
      if line.strip().lower().startswith("###### vanguard") or
      line.strip() == "Transaction history"
  ]
  schwab_multiline_end = vg_split[0] if vg_split else len(raw_lines)
  rows.extend(
      _parse_schwab_multiline_block(
          raw_lines[:schwab_multiline_end],
          default_account=default_account,
      ))

  # Parse compact Equity Award Center section if present.
  ea_match = re.search(
      r"Equity Award Center(.*?)(?:Accounts\s*\n|My Personal Cash|$)",
      text,
      flags=re.DOTALL,
  )
  if ea_match:
    ea_blob = re.sub(r"\s+", " ", ea_match.group(1))
    ea_chunks = re.split(
        r"(?=\d{2}/\d{2}/\d{4}(?:Journal|Sale|Deposit|"
        r"Dividend|Transfer))", ea_blob)
    for chunk in ea_chunks:
      # Match concatenated Equity Award Center rows cleanly, e.g.:
      # 12/29/2026DepositXYZRS12.849More
      m = re.match(
          r"^(\d{2}/\d{2}/\d{4})(Journal|Sale|Deposit|Dividend|Transfer)"
          r"([A-Z]{1,6}?)(?:(RS|ESPP|NSO|ISO)(\d[\d,]*(?:\.\d+)?))?"
          r"(.*?)(?:More)?$",
          chunk.strip(),
      )
      if not m:
        continue
      dt = _normalize_date_mdy(m.group(1))
      if dt is None:
        continue
      tx_type, sym, award_tag, inline_qty, tail = (
          m.group(2),
          m.group(3),
          m.group(4) or "",
          m.group(5) or "",
          m.group(6),
      )
      if tx_type == "Deposit":
        full_dep = sym + award_tag + inline_qty + tail
        fm = re.match(
            r"^([A-Z]{1,6})(RS|ESPP|NSO|ISO)(\d[\d,]*(?:\.\d+)?)(.*)$",
            full_dep,
        )
        if fm:
          sym, award_tag, inline_qty, tail = (
              fm.group(1),
              fm.group(2),
              fm.group(3),
              fm.group(4),
          )
      qty, price, fees, amount = _extract_amounts_and_price(tail)
      if inline_qty and qty == 0.0:
        qty = _parse_qty(inline_qty)
      if tx_type == "Deposit":
        action = "RSU_VEST"
        qty = abs(qty)
      elif tx_type == "Sale":
        action = "SELL"
        qty = -abs(qty)
        if qty != 0.0 and amount > 0:
          price = round(amount / abs(qty), 4)
      elif tx_type == "Dividend":
        action = "DIVIDEND"
      else:
        action = "JOURNAL"
      desc_out = f"{award_tag} {inline_qty or ''} {tail.strip()}".strip()[:120]
      rows.append({
          "Date": dt,
          "Month": dt[:7],
          "Account": "Schwab Equity Awards",
          "Platform": "Charles Schwab",
          "Tax_Bucket": "Equity_Awards",
          "Action": action,
          "Ticker": sym,
          "Quantity": round(qty, 6),
          "Price": round(price, 4),
          "Fees": round(fees, 4),
          "Amount": round(amount, 2),
          "Description": desc_out,
          "Source": "schwab_equity_awards",
      })

  # Parse compact Individual ...001 block if present.
  ind_match = re.search(
      r"Individual…(\d{3,4})(.*?)(?:Equity Award Center|$)",
      text,
      flags=re.DOTALL,
  )
  if ind_match:
    acct_lbl = f"Schwab Individual {ind_match.group(1).zfill(4)}"
    ind_blob = ind_match.group(2)
    ind_chunks = re.split(
        r"(?=\d{2}/\d{2}/\d{4}(?:Buy|Sell|Qualified Dividend|"
        r"Cash Dividend|Short Term Cap Gain|Long Term Cap Gain|"
        r"Journal|Margin Interest|Billing Invoice))",
        ind_blob,
    )
    for chunk in ind_chunks:
      lines_c = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
      if len(lines_c) < 2:
        continue
      first = lines_c[0]
      second = lines_c[1]
      m_hdr = re.match(r"^(\d{2}/\d{2}/\d{4})([A-Za-z ]+)$", first)
      if not m_hdr:
        continue
      dt = _normalize_date_mdy(m_hdr.group(1))
      if dt is None:
        continue
      tx_type = m_hdr.group(2).strip()
      if second == "Edit cost basis method" and len(lines_c) >= 3:
        second = lines_c[2]
      # Ticker is leading uppercase letters before description.
      sym_m = sym_prefix_re.match(second) if sym_prefix_re else None
      if not sym_m:
        sym_m = re.match(r"^([A-Z]{1,5})(?=[A-Z][a-z]|\s)", second)
      ticker = sym_m.group(1) if sym_m else ""
      tail = second[len(ticker):] if ticker else second
      qty, price, fees, amount = _extract_amounts_and_price(tail)
      low_type = tx_type.lower()
      if low_type == "buy":
        action = "BUY"
        qty = abs(qty)
      elif low_type == "sell":
        action = "SELL"
        qty = -abs(qty)
      elif "dividend" in low_type:
        action = "DIVIDEND"
      elif "cap gain" in low_type:
        action = "CAP_GAIN"
      elif "margin interest" in low_type:
        action = "MARGIN_INTEREST"
      elif "billing" in low_type:
        action = "FEE"
      else:
        action = "JOURNAL"
      rows.append({
          "Date": dt,
          "Month": dt[:7],
          "Account": acct_lbl,
          "Platform": "Charles Schwab",
          "Tax_Bucket": "Taxable",
          "Action": action,
          "Ticker": ticker,
          "Quantity": round(qty, 6),
          "Price": round(price, 4),
          "Fees": round(fees, 4),
          "Amount": round(amount, 2),
          "Description": tail.strip()[:120],
          "Source": "schwab_web",
      })

  return pd.DataFrame(
      rows, columns=CANONICAL_TX_COLUMNS) if rows else (_empty_tx_df())


def deduplicate_k401_triplets(df: pd.DataFrame) -> pd.DataFrame:
  """Flags/removes 401(k) Mega Backdoor Roth duplicate transfer legs.

  Vanguard renders each after-tax 401(k) contribution as three identical-amount
  rows on the same date & fund:
    1. ``Plan Contribution`` (kept as ``CONTRIBUTION``)
    2. ``Source to Source/Fund to Fund Transfer In`` (dropped duplicate leg)
    3. ``Source to Source/Fund to Fund Transfer Out`` (dropped duplicate leg)

  Args:
    df: Parsed transaction DataFrame containing 401(k) rows.

  Returns:
    DataFrame with redundant in-plan conversion mirror rows removed and
    matched contributions tagged with ``[Auto-Roth Conv]`` in ``Description``.
  """
  if df.empty:
    return df
  is_401k_conv = (df["Tax_Bucket"] == "401k") & (df["Action"]
                                                 == "ROTH_CONVERSION")
  if not is_401k_conv.any():
    return df

  conv_keys = set(
      zip(
          df.loc[is_401k_conv, "Date"],
          df.loc[is_401k_conv, "Description"].str[:45],
          df.loc[is_401k_conv, "Amount"].round(2),
      ))
  keep_mask = ~is_401k_conv
  out = df.loc[keep_mask].copy().reset_index(drop=True)
  for idx, row in out.iterrows():
    if row["Tax_Bucket"] == "401k" and row["Action"] == "CONTRIBUTION":
      key = (row["Date"], str(row["Description"])[:45], round(row["Amount"], 2))
      if key in conv_keys:
        out.at[idx, "Description"] = f"{row['Description']} [Auto-Roth Conv]"
  return out


def parse_vanguard_web_text(text: str) -> pd.DataFrame:
  """Parses Vanguard transaction history (both tab-separated and newline rows).

  Handles markdown-linked dates (``[12/31/2026](...)``) and tickers
  (``[VMFXX](...)``), and deduplicates 401(k) Mega Backdoor Roth triplets.

  Args:
    text: Raw pasted Vanguard web transaction text.

  Returns:
    DataFrame conforming to ``CANONICAL_TX_COLUMNS``.
  """
  lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
  rows: List[Dict[str, Any]] = []
  i = 0
  n = len(lines)
  while i < n:
    dt = _normalize_date_mdy(lines[i])
    if dt is None or i + 4 >= n:
      i += 1
      continue
    sym_raw = _clean_md_link(lines[i + 1])
    name_raw = lines[i + 2]
    acct_line = lines[i + 3]
    if "401(k)" not in acct_line.lower() and ("brokerage account"
                                              not in acct_line.lower()):
      i += 1
      continue
    ticker = "" if sym_raw in ("—", "-", "--") else sym_raw.upper()
    account_lbl, tax_bucket = _infer_vanguard_account(acct_line)

    # Tab-separated tail format (from pasted web history tables).
    if "\t" in lines[i + 4]:
      parts = [p.strip() for p in lines[i + 4].split("\t")]
      tx_type = parts[0]
      qty = _parse_qty(parts[1]) if len(parts) > 1 else 0.0
      price = _parse_money(parts[2]) if len(parts) > 2 else 0.0
      fees = _parse_money(parts[3]) if len(parts) > 3 else 0.0
      amount = _parse_money(parts[4]) if len(parts) > 4 else 0.0
      step = 5
    elif i + 8 < n:
      # One-field-per-line format (from pasted Vanguard web table).
      tx_type = lines[i + 4]
      qty = _parse_qty(lines[i + 5])
      price = _parse_money(lines[i + 6])
      fees = _parse_money(lines[i + 7])
      amount = _parse_money(lines[i + 8])
      step = 9
    else:
      i += 1
      continue

    action = _map_vanguard_action(tx_type, name_raw)
    if action == "BUY":
      qty = abs(qty)
    elif action == "SELL":
      qty = -abs(qty)

    rows.append({
        "Date": dt,
        "Month": dt[:7],
        "Account": account_lbl,
        "Platform": "Vanguard",
        "Tax_Bucket": tax_bucket,
        "Action": action,
        "Ticker": ticker,
        "Quantity": round(qty, 6),
        "Price": round(price, 4),
        "Fees": round(fees, 4),
        "Amount": round(amount, 2),
        "Description": f"{name_raw} | {tx_type}"[:120],
        "Source": "vanguard_web",
    })
    i += step

  if not rows:
    return _empty_tx_df()
  out = pd.DataFrame(rows, columns=CANONICAL_TX_COLUMNS)
  return deduplicate_k401_triplets(out)


def parse_wealthfront_cash_text(
    text: str,
    as_of_date: Optional[str] = None,
    account_label: str = "Wealthfront Cash",
) -> pd.DataFrame:
  """Parses pasted Wealthfront Personal Cash Account activity rows.

  Args:
    text: Raw pasted Wealthfront Cash web page text.
    as_of_date: Optional ``YYYY-MM-DD`` fallback date for pending items.
    account_label: Account label assigned to parsed rows.

  Returns:
    DataFrame conforming to ``CANONICAL_TX_COLUMNS``.
  """
  marker = "[Activity]("
  start_idx = text.find(marker)
  if start_idx == -1:
    return _empty_tx_df()
  lines = [ln.strip() for ln in text[start_idx:].splitlines() if ln.strip()]
  rows: List[Dict[str, Any]] = []
  i = 1
  n = len(lines)
  while i < n:
    if lines[i] == "---":
      i += 1
      continue
    if i + 2 < n and _MONEY_RE.match(lines[i + 1].lstrip("+")):
      desc = lines[i]
      amt_str = lines[i + 1].lstrip("+")
      amt = _parse_money(amt_str)
      date_raw = lines[i + 2]
      dt = None
      m = _WF_MONTH_DATE_RE.match(date_raw)
      if m:
        dt = datetime.strptime(date_raw, "%b %d, %Y").strftime("%Y-%m-%d")
      elif "available" in date_raw.lower() or "pending" in date_raw.lower():
        dt = as_of_date or datetime.now().strftime("%Y-%m-%d")
        desc = f"{desc} ({date_raw})"
      if dt is not None:
        low = desc.lower()
        if "interest" in low:
          action = "INTEREST"
        elif "payroll" in low:
          action = "TRANSFER_IN"
        elif amt < 0:
          action = "TRANSFER_OUT"
        else:
          action = "TRANSFER_IN"
        rows.append({
            "Date": dt,
            "Month": dt[:7],
            "Account": account_label,
            "Platform": "Wealthfront",
            "Tax_Bucket": "Cash",
            "Action": action,
            "Ticker": "CASH",
            "Quantity": 0.0,
            "Price": 1.0,
            "Fees": 0.0,
            "Amount": round(amt, 2),
            "Description": desc[:120],
            "Source": "wealthfront_cash_web",
        })
        i += 3
        continue
    i += 1
  return pd.DataFrame(
      rows, columns=CANONICAL_TX_COLUMNS) if rows else (_empty_tx_df())


def deduplicate_transactions(df: pd.DataFrame) -> pd.DataFrame:
  """Removes overlapping duplicate records across API and web-paste sources.

  Prefers ``schwab_api`` over web pastes whenever the same account/date/action/
  ticker/quantity/amount occurs in both.

  Args:
    df: Concatenated canonical transaction DataFrame.

  Returns:
    Deduplicated, date-sorted canonical DataFrame.
  """
  if df.empty:
    return _empty_tx_df()
  work = df.copy()
  work["_prio"] = work["Source"].map(SOURCE_PRIORITY).fillna(99)
  work["_q_key"] = work["Quantity"].round(4)
  work["_a_key"] = work["Amount"].round(2)
  # Normalize Schwab account label variants (e.g. *1001 vs 1001).
  work["_acct_key"] = work["Account"].str.replace(
      r"Schwab Individual(?:\s+\d+)?", "Schwab Individual", regex=True)
  work = work.sort_values(["Date", "_prio", "_acct_key", "Ticker"])
  # Upgrade generic DIVIDEND rows to CAP_GAIN whenever any source (web or
  # reloaded canonical archive) classifies the same (Date, Ticker, Amount)
  # as CAP_GAIN, then drop duplicates cleanly.
  cg_keys = set(
      zip(
          work.loc[work["Action"] == "CAP_GAIN", "Date"],
          work.loc[work["Action"] == "CAP_GAIN", "Ticker"],
          work.loc[work["Action"] == "CAP_GAIN", "_a_key"],
      ))
  if cg_keys:
    for idx, row in work.iterrows():
      if row["Action"] == "DIVIDEND":
        if (row["Date"], row["Ticker"], row["_a_key"]) in cg_keys:
          work.at[idx, "Action"] = "CAP_GAIN"

  # Drop exact duplicates inside same source & cross-source overlaps.
  work = work.drop_duplicates(
      subset=["Date", "_acct_key", "Action", "Ticker", "_q_key", "_a_key"],
      keep="first",
  )

  # When schwab_api exists for a (Date, account) pair, drop overlapping
  # schwab_web BUY/SELL/DIVIDEND/CAP_GAIN/FEE/MARGIN_INTEREST rows.
  api_pairs = set(
      zip(
          work.loc[work["Source"] == "schwab_api", "Date"],
          work.loc[work["Source"] == "schwab_api", "_acct_key"],
      ))
  in_api_pair = pd.Series(
      [(d, a) in api_pairs for d, a in zip(work["Date"], work["_acct_key"])],
      index=work.index,
  )
  drop_mask = (
      (work["Source"] == "schwab_web") & in_api_pair & (work["Action"].isin(
          ["BUY", "SELL", "DIVIDEND", "CAP_GAIN", "FEE", "MARGIN_INTEREST"])))
  work = work.loc[~drop_mask]
  return (work.drop(
      columns=["_prio", "_q_key", "_a_key", "_acct_key"]).sort_values(
          ["Date", "Account", "Action", "Ticker"]).reset_index(drop=True))


def reconstruct_snapshot_diffs(
    priv_git_dir: Path,
    year: int,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
  """Reconstructs historical account snapshots and anomalies from .private_git.

  Args:
    priv_git_dir: Path to ``.private_git`` directory.
    year: Calendar year to inspect (e.g. ``2026``).

  Returns:
    Tuple of ``(snapshots_df, anomalies_df)`` covering ``portfolio_summary.tsv``
    across all commits in ``year``.
  """
  if not priv_git_dir.is_dir():
    return pd.DataFrame(), pd.DataFrame()
  try:
    log_out = subprocess.check_output(
        [
            "git",
            f"--git-dir={priv_git_dir}",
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
  except subprocess.CalledProcessError as exc:
    logger.warning("Failed reading .private_git log: %s", exc)
    return pd.DataFrame(), pd.DataFrame()

  by_date: Dict[str, pd.DataFrame] = {}
  prefix = f"{year}-"
  for line in log_out.splitlines():
    if "|" not in line:
      continue
    dt_str, sha = line.split("|", 1)
    if not dt_str.startswith(prefix):
      continue
    try:
      raw = subprocess.check_output(
          [
              "git",
              f"--git-dir={priv_git_dir}",
              "show",
              f"{sha}:portfolios/portfolio_summary.tsv",
          ],
          text=True,
          stderr=subprocess.DEVNULL,
      )
      sdf = pd.read_csv(io.StringIO(raw), sep="\t")
      if "Portfolio_Name" not in sdf.columns:
        continue
      sdf = sdf[~sdf["Portfolio_Name"].astype(str).str.
                contains("Example", case=False, na=False)].copy()
      sdf["Date"] = dt_str
      sdf["Total_Value"] = pd.to_numeric(sdf["Total_Value"],
                                         errors="coerce").fillna(0.0)
      by_date[dt_str] = sdf
    except (subprocess.CalledProcessError, pd.errors.EmptyDataError, KeyError):
      continue

  if not by_date:
    return pd.DataFrame(), pd.DataFrame()

  snaps: List[Dict[str, Any]] = []
  anomalies: List[Dict[str, Any]] = []
  prev_total: Optional[float] = None
  prev_k401: Optional[float] = None
  prev_wf_count: Optional[int] = None

  for dt_str in sorted(by_date):
    sdf = by_date[dt_str]
    names_low = sdf["Portfolio_Name"].astype(str).str.lower()
    has_schwab_roth = names_low.str.contains("charles schwab.*roth").any()
    if has_schwab_roth:
      # Filter closed/deprecated accounts during historical snapshot replay.
      dedup_sdf = sdf[~sdf["Portfolio_Name"].astype(str).
                      map(pl.is_deprecated_account)].copy()
    else:
      dedup_sdf = sdf.copy()

    tot = float(dedup_sdf["Total_Value"].sum())
    k401 = float(dedup_sdf.loc[
        dedup_sdf["Portfolio_Name"].str.contains("401k", case=False, na=False),
        "Total_Value"].sum())
    wf_rows = dedup_sdf[dedup_sdf["Portfolio_Name"].str.contains("wealthfront",
                                                                 case=False,
                                                                 na=False)]
    wf_val = float(wf_rows["Total_Value"].sum())
    wf_cnt = len(wf_rows)

    snaps.append({
        "Date": dt_str,
        "Total_Pipeline_USD": round(tot, 2),
        "Account_Rows": len(dedup_sdf),
        "K401_USD": round(k401, 2),
        "Wealthfront_USD": round(wf_val, 2),
        "Wealthfront_Rows": wf_cnt,
    })

    # Flag synthetic data glitches in Yahoo/Yodlee pipeline history.
    if prev_k401 is not None and prev_k401 > 100000 and k401 == 0.0:
      anomalies.append({
          "Date":
              dt_str,
          "Type":
              "DATA_DROP",
          "Severity":
              "HIGH",
          "Detail":
              f"401(k) dropped from ${prev_k401:,.0f} to $0 (Yodlee sync)",
      })
    if prev_wf_count is not None and wf_cnt > prev_wf_count and wf_cnt >= 3:
      anomalies.append({
          "Date": dt_str,
          "Type": "DUPLICATE_ACCOUNT",
          "Severity": "HIGH",
          "Detail": f"Wealthfront rows jumped {prev_wf_count}->{wf_cnt} "
                    f"(total ${wf_val:,.0f})",
      })
    if prev_total is not None and abs(tot - prev_total) > 200000:
      anomalies.append({
          "Date": dt_str,
          "Type": "LARGE_STEP",
          "Severity": "MEDIUM",
          "Detail": f"Pipeline total stepped ${prev_total:,.0f} -> "
                    f"${tot:,.0f} ({tot - prev_total:+,.0f})",
      })
    prev_total = tot
    prev_k401 = k401
    prev_wf_count = wf_cnt

  return pd.DataFrame(snaps), pd.DataFrame(anomalies)


def _load_close_series(
    prices_dir: Path,
    ticker: str,
    cache: Dict[str, pd.Series],
) -> Optional[pd.Series]:
  """Loads and caches a daily Close price Series indexed by ``YYYY-MM-DD``."""
  sym = ticker.strip().upper()
  if sym in cache:
    return cache[sym]
  path = prices_dir / sym / "prices.tsv"
  if not path.exists():
    return None
  try:
    pdf = pd.read_csv(path, sep="\t", usecols=["Date", "Close"])
    pdf["Date"] = pdf["Date"].astype(str).str[:10]
    pdf["Close"] = pd.to_numeric(pdf["Close"], errors="coerce")
    pdf = pdf.dropna(subset=["Close"]).sort_values("Date")
    ser = pdf.set_index("Date")["Close"]
    cache[sym] = ser
    return ser
  except (OSError, ValueError, KeyError):
    return None


def _price_on_or_before(ser: Optional[pd.Series], dt: str) -> Optional[float]:
  """Returns latest closing price on or before ``dt``."""
  if ser is None or ser.empty:
    return None
  sub = ser[ser.index <= dt]
  if sub.empty:
    return None
  return float(sub.iloc[-1])


def _price_after_days(
    ser: Optional[pd.Series],
    dt: str,
    days: int,
    cap_date: str,
) -> Optional[float]:
  """Returns close price roughly ``days`` calendar days after ``dt``."""
  if ser is None or ser.empty:
    return None
  target_dt = min(
      (datetime.strptime(dt, "%Y-%m-%d") +
       timedelta(days=days)).strftime("%Y-%m-%d"),
      cap_date,
  )
  return _price_on_or_before(ser, target_dt)


def _letter_grade(alpha_pct: float) -> str:
  """Converts benchmark-relative alpha (%) to an A–F letter grade."""
  if alpha_pct >= 5.0:
    return "A"
  if alpha_pct >= 1.5:
    return "B"
  if alpha_pct >= -1.5:
    return "C"
  if alpha_pct >= -5.0:
    return "D"
  return "F"


def grade_trades_hindsight(
    tx_df: pd.DataFrame,
    prices_dir: Path,
    as_of_date: str,
    benchmark: str = "VTI",
    fee_exit_tickers: Optional[Set[str]] = None,
    rsu_tickers: Optional[Set[str]] = None,
    tlh_by_month: Optional[Dict[str, Set[str]]] = None,
    fractional_sweep_dates: Optional[Set[str]] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
  """Grades every non-cash BUY and SELL against benchmark through ``as_of_date``.

  Args:
    tx_df: Canonical transaction DataFrame.
    prices_dir: Directory containing ``<TICKER>/prices.tsv``.
    as_of_date: Evaluation closeout date (``YYYY-MM-DD``).
    benchmark: Benchmark ticker symbol (default ``VTI``).
    fee_exit_tickers: Optional tickers tagged as ``Fund_Cleanup`` exits.
    rsu_tickers: Optional tickers tagged as ``RSU_Trim`` exits.
    tlh_by_month: Optional ``YYYY-MM -> set(tickers)`` tagged ``TLH_Harvest``.
    fractional_sweep_dates: Optional ``YYYY-MM-DD`` dates where sub-share sells
      are tagged ``Fractional_ACATS``.

  Returns:
    Tuple of ``(buy_grades_df, sell_grades_df)``.
  """
  if tx_df.empty:
    return pd.DataFrame(), pd.DataFrame()
  price_cache: Dict[str, pd.Series] = {}
  bench_ser = _load_close_series(prices_dir, benchmark, price_cache)
  if bench_ser is None:
    bench_ser = _load_close_series(prices_dir, "^GSPC", price_cache)
  bench_end = _price_on_or_before(bench_ser, as_of_date)

  buy_rows: List[Dict[str, Any]] = []
  sell_rows: List[Dict[str, Any]] = []

  for _, row in tx_df.iterrows():
    action = row["Action"]
    ticker = str(row["Ticker"] or "").strip().upper()
    if action not in ("BUY", "SELL") or not ticker:
      continue
    if ticker in CASH_PARK_TICKERS:
      continue
    qty = abs(float(row["Quantity"] or 0.0))
    exec_price = float(row["Price"] or 0.0)
    dt = str(row["Date"])
    if qty <= 0.0 or exec_price <= 0.0:
      continue

    ser = _load_close_series(prices_dir, ticker, price_cache)
    end_price = _price_on_or_before(ser, as_of_date)
    if end_price is None:
      continue
    bench_entry = _price_on_or_before(bench_ser, dt)
    bench_ret = (((bench_end / bench_entry) - 1.0) * 100.0 if
                 (bench_end and bench_entry and bench_entry > 0) else 0.0)
    notional = qty * exec_price

    if action == "BUY":
      ret_pct = ((end_price / exec_price) - 1.0) * 100.0
      pnl_usd = (end_price - exec_price) * qty
      alpha_pct = ret_pct - bench_ret
      alpha_usd = notional * (alpha_pct / 100.0)
      p30 = _price_after_days(ser, dt, 30, as_of_date)
      fwd30 = ((p30 / exec_price) - 1.0) * 100.0 if p30 else np.nan
      buy_rows.append({
          "Date": dt,
          "Month": dt[:7],
          "Account": row["Account"],
          "Ticker": ticker,
          "Qty": round(qty, 4),
          "Exec_Price": round(exec_price, 2),
          "AsOf_Price": round(end_price, 2),
          "Notional_USD": round(notional, 2),
          "Return_Pct": round(ret_pct, 2),
          "Dollar_PnL": round(pnl_usd, 2),
          "Bench_Return_Pct": round(bench_ret, 2),
          "Alpha_Pct": round(alpha_pct, 2),
          "Alpha_USD": round(alpha_usd, 2),
          "Fwd_30d_Pct": round(fwd30, 2) if pd.notna(fwd30) else np.nan,
          "Grade": _letter_grade(alpha_pct),
      })
    else:
      post_move_pct = ((end_price / exec_price) - 1.0) * 100.0
      # Positive = avoided loss (smart exit); negative = sold too early.
      relief_usd = (exec_price - end_price) * qty
      rel_timing_pct = bench_ret - post_move_pct
      if fee_exit_tickers and ticker in fee_exit_tickers:
        cat = "Fund_Cleanup"
      elif rsu_tickers and ticker in rsu_tickers:
        cat = "RSU_Trim"
      elif (fractional_sweep_dates and qty < 1.0 and
            dt in fractional_sweep_dates):
        cat = "Fractional_ACATS"
      elif tlh_by_month and ticker in tlh_by_month.get(dt[:7], set()):
        cat = "TLH_Harvest"
      else:
        cat = "Active_Exit"
      sell_rows.append({
          "Date": dt,
          "Month": dt[:7],
          "Account": row["Account"],
          "Ticker": ticker,
          "Qty": round(qty, 4),
          "Exec_Price": round(exec_price, 2),
          "AsOf_Price": round(end_price, 2),
          "Proceeds_USD": round(notional, 2),
          "Post_Sale_Move_Pct": round(post_move_pct, 2),
          "Relief_USD": round(relief_usd, 2),
          "Bench_Post_Move_Pct": round(bench_ret, 2),
          "Relative_Timing_Pct": round(rel_timing_pct, 2),
          "Category": cat,
          "Grade": _letter_grade(rel_timing_pct),
      })

  buys_df = pd.DataFrame(buy_rows)
  sells_df = pd.DataFrame(sell_rows)
  if not buys_df.empty:
    buys_df = buys_df.sort_values(["Date", "Ticker"]).reset_index(drop=True)
  if not sells_df.empty:
    sells_df = sells_df.sort_values(["Date", "Ticker"]).reset_index(drop=True)
  return buys_df, sells_df


def detect_trade_anomalies(
    tx_df: pd.DataFrame,
    micro_trade_threshold_usd: float = 300.0,
    fractional_sweep_dates: Optional[Set[str]] = None,
) -> Dict[str, Any]:
  """Scans canonical transactions for wash-sale risk, churn, and fee leaks.

  Args:
    tx_df: Canonical transaction DataFrame.
    micro_trade_threshold_usd: Dollar threshold for flagging small trades.
    fractional_sweep_dates: Optional ``YYYY-MM-DD`` dates where sub-share sells
      are excluded from micro-trade churn counts.

  Returns:
    Dict summarizing ``wash_risks``, ``round_trips``, ``micro_trades``,
    ``cap_gain_traps``, ``fees_summary``, and ``churn_by_ticker``.
  """
  if tx_df.empty:
    return {
        "wash_risks": pd.DataFrame(),
        "round_trips": pd.DataFrame(),
        "micro_trades": pd.DataFrame(),
        "cap_gain_traps": pd.DataFrame(),
        "fees_summary": {},
        "churn_by_ticker": pd.DataFrame(),
    }

  trades = tx_df[tx_df["Action"].isin(["BUY", "SELL"]) &
                 (tx_df["Ticker"].astype(str) != "")].copy()
  trades["Notional"] = trades["Amount"].abs()
  trades["Dt"] = pd.to_datetime(trades["Date"])

  # 1. Cross-account ±30-day buy/vest overlap with sells (wash-sale risk).
  buys_vests = tx_df[tx_df["Action"].isin(["BUY", "RSU_VEST"]) &
                     (tx_df["Ticker"].astype(str) != "")].copy()
  buys_vests["Dt"] = pd.to_datetime(buys_vests["Date"])
  sells = trades[(trades["Action"] == "SELL") &
                 (~trades["Ticker"].isin(CASH_PARK_TICKERS))].copy()

  wash_rows: List[Dict[str, Any]] = []
  for _, srow in sells.iterrows():
    sym = srow["Ticker"]
    sdt = srow["Dt"]
    matches = buys_vests[(buys_vests["Ticker"] == sym) &
                         ((buys_vests["Dt"] - sdt).dt.days.abs() <= 30)]
    if not matches.empty:
      cross_acct = sorted(set(matches["Account"].tolist()))
      min_gap = int((matches["Dt"] - sdt).dt.days.abs().min())
      has_vest = bool((matches["Action"] == "RSU_VEST").any())
      wash_rows.append({
          "Sell_Date": srow["Date"],
          "Sell_Account": srow["Account"],
          "Ticker": sym,
          "Sell_Qty": round(abs(float(srow["Quantity"])), 4),
          "Sell_Proceeds_USD": round(float(srow["Notional"]), 2),
          "Overlap_Count": len(matches),
          "Min_Day_Gap": min_gap,
          "Overlap_Accounts": ", ".join(cross_acct),
          "Includes_RSU_Vest": has_vest,
      })

  # 2. Rapid round-trips (BUY and SELL same ticker within 30d incl. VUSB).
  buys_only = trades[trades["Action"] == "BUY"].copy()
  sells_all = trades[trades["Action"] == "SELL"].copy()
  rt_rows: List[Dict[str, Any]] = []
  for sym in sorted(set(buys_only["Ticker"]) & set(sells_all["Ticker"])):
    sb = buys_only[buys_only["Ticker"] == sym]
    ss = sells_all[sells_all["Ticker"] == sym]
    for _, sr in ss.iterrows():
      prior_b = sb[(sb["Dt"] <= sr["Dt"]) &
                   ((sr["Dt"] - sb["Dt"]).dt.days <= 30)]
      if not prior_b.empty:
        nearest = int((sr["Dt"] - prior_b["Dt"]).dt.days.min())
        rt_rows.append({
            "Ticker": sym,
            "Sell_Date": sr["Date"],
            "Nearest_Prior_Buy_Days": nearest,
            "Sell_USD": round(float(sr["Notional"]), 2),
            "Account": sr["Account"],
        })

  # 3. Micro-trades (< threshold, excluding fractional ACATS liquidations).
  micro = trades[(trades["Notional"] > 0) &
                 (trades["Notional"] < micro_trade_threshold_usd) &
                 (~trades["Ticker"].isin(CASH_PARK_TICKERS))].copy()
  if fractional_sweep_dates:
    micro = micro[~(micro["Date"].isin(fractional_sweep_dates) &
                    (micro["Quantity"].abs() < 1.0))]

  # 4. Year-end cap-gain distribution traps (sell within ±5d of CAP_GAIN).
  cg_rows = tx_df[tx_df["Action"] == "CAP_GAIN"].copy()
  cg_traps: List[Dict[str, Any]] = []
  if not cg_rows.empty:
    cg_rows["Dt"] = pd.to_datetime(cg_rows["Date"])
    for _, cgr in cg_rows.iterrows():
      sym = cgr["Ticker"]
      near_sells = sells_all[(sells_all["Ticker"] == sym) &
                             ((sells_all["Dt"] - cgr["Dt"]).dt.days.abs() <= 5)]
      cg_traps.append({
          "Date": cgr["Date"],
          "Ticker": sym,
          "Distribution_USD": round(float(cgr["Amount"]), 2),
          "Near_Sell_Count": len(near_sells),
          "Near_Sell_USD": round(float(near_sells["Notional"].sum()), 2),
      })

  # 5. Fees & margin interest summary.
  fees_sec = float(tx_df["Fees"].abs().sum())
  explicit_fees = float(tx_df.loc[tx_df["Action"] == "FEE",
                                  "Amount"].abs().sum())
  margin_int = float(tx_df.loc[tx_df["Action"] == "MARGIN_INTEREST",
                               "Amount"].abs().sum())
  journal_cnt = int((tx_df["Action"] == "JOURNAL").sum())

  # 6. Churn summary per ticker.
  non_cash_trades = trades[~trades["Ticker"].isin(CASH_PARK_TICKERS)]
  churn = (non_cash_trades.groupby("Ticker").agg(
      Trade_Count=("Action", "count"),
      Buy_Count=("Action", lambda s: int((s == "BUY").sum())),
      Sell_Count=("Action", lambda s: int((s == "SELL").sum())),
      Gross_Buy_USD=("Amount", lambda s: round(float(s[s < 0].abs().sum()), 2)),
      Gross_Sell_USD=("Amount", lambda s: round(float(s[s > 0].sum()), 2)),
  ).sort_values("Trade_Count", ascending=False).reset_index())

  return {
      "wash_risks": pd.DataFrame(wash_rows),
      "round_trips": pd.DataFrame(rt_rows),
      "micro_trades": micro[CANONICAL_TX_COLUMNS].reset_index(drop=True),
      "cap_gain_traps": pd.DataFrame(cg_traps),
      "fees_summary": {
          "trade_comm_and_sec_fees": round(fees_sec, 2),
          "explicit_account_and_sub_fees": round(explicit_fees, 2),
          "margin_interest": round(margin_int, 2),
          "journal_count": journal_cnt,
      },
      "churn_by_ticker": churn,
  }


def build_annual_timeline_events(
    milestone_events: Sequence[Dict[str, Any]],
    tx_df: Optional[pd.DataFrame] = None,
    snapshot_anomalies: Optional[pd.DataFrame] = None,
    large_day_threshold_usd: float = 8000.0,
) -> pd.DataFrame:
  """Combines milestone events with auto-detected large trade days & anomalies.

  Args:
    milestone_events: Curated list of dicts containing ``date``, ``label``,
      ``category`` (``Consolidation``, ``Tax_Gain``, ``TLH_Loss``,
      ``RSU_Payroll``, ``Anomaly``), ``amount_usd``, and ``detail``.
    tx_df: Optional canonical transaction DataFrame for detecting large single-
      day gross trading bursts not already listed in ``milestone_events``.
    snapshot_anomalies: Optional anomalies DataFrame returned by
      ``reconstruct_snapshot_diffs``.
    large_day_threshold_usd: Minimum gross buy+sell dollar volume to surface
      as an auto-detected activity cluster.

  Returns:
    Chronologically sorted DataFrame of timeline events.
  """
  rows: List[Dict[str, Any]] = []
  existing_dates = set()
  for ev in milestone_events:
    dt = str(ev.get("date") or "")[:10]
    if not dt:
      continue
    existing_dates.add(dt)
    rows.append({
        "Date": dt,
        "Month": dt[:7],
        "Label": str(ev.get("label") or ""),
        "Category": str(ev.get("category") or "Consolidation"),
        "Amount_USD": round(float(ev.get("amount_usd") or 0.0), 2),
        "Detail": str(ev.get("detail") or ""),
        "Source": "baseline",
    })

  if snapshot_anomalies is not None and not snapshot_anomalies.empty:
    for _, arow in snapshot_anomalies.iterrows():
      dt = str(arow.get("Date") or "")[:10]
      if not dt or dt in existing_dates:
        continue
      rows.append({
          "Date": dt,
          "Month": dt[:7],
          "Label": f"Pipeline {arow.get('Type', 'Anomaly')}",
          "Category": "Anomaly",
          "Amount_USD": 0.0,
          "Detail": str(arow.get("Detail") or ""),
          "Source": "snapshot_diff",
      })
      existing_dates.add(dt)

  if tx_df is not None and not tx_df.empty:
    trades = tx_df[tx_df["Action"].isin(["BUY", "SELL"]) &
                   (~tx_df["Ticker"].isin(CASH_PARK_TICKERS))].copy()
    if not trades.empty:
      trades["AbsAmt"] = trades["Amount"].abs()
      daily = trades.groupby("Date").agg(
          Gross_USD=("AbsAmt", "sum"),
          Count=("Action", "count"),
          Tickers=("Ticker", lambda s: ", ".join(sorted(set(s))[:4])),
      )
      for raw_dt, drow in daily.iterrows():
        dt_str = str(raw_dt)[:10]
        gross = float(drow["Gross_USD"])
        if gross >= large_day_threshold_usd and dt_str not in existing_dates:
          rows.append({
              "Date": dt_str,
              "Month": dt_str[:7],
              "Label": f"Active Day ({int(drow['Count'])} trades)",
              "Category": "RSU_Payroll",
              "Amount_USD": round(gross, 2),
              "Detail": f"${gross:,.0f} gross across {drow['Tickers']}",
              "Source": "tx_auto",
          })

  if not rows:
    return pd.DataFrame(columns=[
        "Date",
        "Month",
        "Label",
        "Category",
        "Amount_USD",
        "Detail",
        "Source",
    ])
  return pd.DataFrame(rows).sort_values(["Date",
                                         "Category"]).reset_index(drop=True)
