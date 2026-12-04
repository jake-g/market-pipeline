"""Starter portfolio fetcher for the official Charles Schwab Trader API.

Mirrors the TSV export contract of ``yahoo_portfolio_fetcher.py`` so downstream
stages (``portfolio_processor.py`` and ``reports/generate_portfolio_report.py``)
work without modification once Schwab Developer Portal credentials are active.

See ``apis/schwab/SCHWAB_API.md`` for setup instructions, OAuth 2.0 callback
configuration, and the 7-day refresh token renewal workflow.
"""

import argparse
import base64
import json
import logging
import os
import re
import sys
import time
from typing import Any, Dict, List, Optional, Set
from urllib.parse import parse_qs
from urllib.parse import unquote
from urllib.parse import urlencode
from urllib.parse import urlparse

import pandas as pd
import requests

# Add project root to sys.path so top-level modules resolve when run directly.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
  sys.path.insert(0, PROJECT_ROOT)

import config
from portfolios.yahoo_portfolio_fetcher import IGNORED_PORTFOLIO_PREFIXES
from portfolios.yahoo_portfolio_fetcher import load_env_file
from portfolios.yahoo_portfolio_fetcher import prune_stale_portfolio_tsvs
from portfolios.yahoo_portfolio_fetcher import safe_portfolio_name
from portfolios.yahoo_portfolio_fetcher import save_combined_portfolio_tsv

logger = logging.getLogger(__name__)

SCHWAB_AUTH_URL = "https://api.schwabapi.com/v1/oauth/authorize"
SCHWAB_TOKEN_URL = "https://api.schwabapi.com/v1/oauth/token"
SCHWAB_TRADER_BASE_URL = "https://api.schwabapi.com/trader/v1"

DEFAULT_REDIRECT_URI = "https://127.0.0.1:8182"
DEFAULT_TOKEN_FILENAME = ".schwab_tokens.json"
DEFAULT_CACHE_FILENAME = "schwab_portfolio.json"

ACCESS_TOKEN_REFRESH_BUFFER_SECS = 60
REFRESH_TOKEN_TTL_SECS = 7 * 24 * 3600
REFRESH_TOKEN_WARN_SECS = 24 * 3600
REQUEST_TIMEOUT_SECS = 30


def _basic_auth_header(client_id: str, client_secret: str) -> str:
  """Builds the HTTP Basic Authorization header required by Schwab OAuth."""
  raw = f"{client_id}:{client_secret}".encode("utf-8")
  encoded = base64.b64encode(raw).decode("ascii")
  return f"Basic {encoded}"


def build_authorization_url(
    client_id: str,
    redirect_uri: str = DEFAULT_REDIRECT_URI,
) -> str:
  """Constructs the Schwab OAuth 2.0 browser authorization URL.

  Args:
    client_id: Schwab Developer App Key (``SCHWAB_CLIENT_ID``).
    redirect_uri: Exact callback URL registered on the Schwab Developer Portal.

  Returns:
    Full HTTPS authorization URL to open in a browser.
  """
  if not client_id:
    raise ValueError("SCHWAB_CLIENT_ID is required to build auth URL.")
  query = urlencode({
      "response_type": "code",
      "client_id": client_id,
      "redirect_uri": redirect_uri,
  })
  return f"{SCHWAB_AUTH_URL}?{query}"


def extract_auth_code(redirect_input: str) -> str:
  """Extracts and URL-decodes the OAuth authorization code.

  Accepts either the full callback URL copied from the browser address bar
  (e.g. ``https://127.0.0.1:8182/?code=...%40&session=...``) or a raw code.

  Args:
    redirect_input: Full callback URL or bare authorization code string.

  Returns:
    Decoded authorization code suitable for token exchange.

  Raises:
    ValueError: If no authorization code can be extracted.
  """
  cleaned = redirect_input.strip()
  if not cleaned:
    raise ValueError("Empty authorization redirect URL or code.")

  if cleaned.startswith(("http://", "https://")) or "code=" in cleaned:
    parsed = urlparse(cleaned)
    query_str = parsed.query if parsed.query else cleaned.lstrip("?")
    params = parse_qs(query_str)
    code_values = params.get("code")
    if not code_values or not code_values[0].strip():
      raise ValueError("Could not find 'code' query parameter in callback URL.")
    return unquote(code_values[0].strip())

  return unquote(cleaned)


def load_tokens(token_path: str) -> Optional[Dict[str, Any]]:
  """Loads saved Schwab OAuth token metadata from disk.

  Args:
    token_path: Absolute path to the local token JSON file.

  Returns:
    Parsed token dictionary if the file exists and is valid JSON, else None.
  """
  if not os.path.exists(token_path):
    return None
  try:
    with open(token_path, "r", encoding="utf-8") as handle:
      data = json.load(handle)
    return data if isinstance(data, dict) else None
  except (OSError, json.JSONDecodeError) as exc:
    logger.error("Failed to read Schwab token file %s: %s", token_path, exc)
    return None


def save_tokens(token_path: str, token_data: Dict[str, Any]) -> None:
  """Persists Schwab OAuth tokens with owner-only file permissions (0600).

  Args:
    token_path: Destination JSON file path.
    token_data: Token dictionary including expiry timestamps.
  """
  parent = os.path.dirname(os.path.abspath(token_path))
  os.makedirs(parent, exist_ok=True)
  with open(token_path, "w", encoding="utf-8") as handle:
    json.dump(token_data, handle, indent=2)
  try:
    os.chmod(token_path, 0o600)
  except OSError as exc:
    logger.debug("Could not chmod 0600 on %s: %s", token_path, exc)
  logger.info("Saved Schwab OAuth tokens to %s", token_path)


def exchange_code_for_tokens(
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    auth_code: str,
    now: Optional[float] = None,
) -> Dict[str, Any]:
  """Exchanges an OAuth authorization code for initial access/refresh tokens.

  Args:
    client_id: Schwab App Key.
    client_secret: Schwab App Secret.
    redirect_uri: Exact callback URL registered in the Schwab Developer Portal.
    auth_code: Decoded authorization code from the login callback.
    now: Optional epoch timestamp override for deterministic testing.

  Returns:
    Token payload augmented with local epoch expiry timestamps.
  """
  headers = {
      "Authorization": _basic_auth_header(client_id, client_secret),
      "Content-Type": "application/x-www-form-urlencoded",
  }
  payload = {
      "grant_type": "authorization_code",
      "code": auth_code,
      "redirect_uri": redirect_uri,
  }
  response = requests.post(
      SCHWAB_TOKEN_URL,
      headers=headers,
      data=payload,
      timeout=REQUEST_TIMEOUT_SECS,
  )
  response.raise_for_status()
  tokens: Dict[str, Any] = response.json()

  ts = time.time() if now is None else now
  expires_in = float(tokens.get("expires_in", 1800))
  tokens["obtained_at"] = ts
  tokens["expires_at"] = ts + expires_in
  tokens["refresh_token_obtained_at"] = ts
  tokens["refresh_token_expires_at"] = ts + REFRESH_TOKEN_TTL_SECS
  return tokens


def refresh_access_token(
    client_id: str,
    client_secret: str,
    refresh_token: str,
    existing_tokens: Optional[Dict[str, Any]] = None,
    now: Optional[float] = None,
) -> Dict[str, Any]:
  """Refreshes the 30-minute Schwab access token using the 7-day refresh token.

  Schwab's 7-day refresh token deadline does NOT extend on access-token refresh,
  so the original ``refresh_token_obtained_at`` and ``refresh_token_expires_at``
  timestamps are preserved from ``existing_tokens``.

  Args:
    client_id: Schwab App Key.
    client_secret: Schwab App Secret.
    refresh_token: Active OAuth refresh token.
    existing_tokens: Previously saved token dict to preserve 7-day TTL metadata.
    now: Optional epoch timestamp override for deterministic testing.

  Returns:
    Updated token payload with fresh ``access_token`` and ``expires_at``.
  """
  headers = {
      "Authorization": _basic_auth_header(client_id, client_secret),
      "Content-Type": "application/x-www-form-urlencoded",
  }
  payload = {
      "grant_type": "refresh_token",
      "refresh_token": refresh_token,
  }
  response = requests.post(
      SCHWAB_TOKEN_URL,
      headers=headers,
      data=payload,
      timeout=REQUEST_TIMEOUT_SECS,
  )
  response.raise_for_status()
  refreshed: Dict[str, Any] = response.json()

  ts = time.time() if now is None else now
  expires_in = float(refreshed.get("expires_in", 1800))
  refreshed["obtained_at"] = ts
  refreshed["expires_at"] = ts + expires_in
  if "refresh_token" not in refreshed:
    refreshed["refresh_token"] = refresh_token

  if existing_tokens:
    for key in ("refresh_token_obtained_at", "refresh_token_expires_at"):
      if key in existing_tokens:
        refreshed[key] = existing_tokens[key]

  if "refresh_token_obtained_at" not in refreshed:
    refreshed["refresh_token_obtained_at"] = ts
  if "refresh_token_expires_at" not in refreshed:
    refreshed["refresh_token_expires_at"] = (
        float(refreshed["refresh_token_obtained_at"]) + REFRESH_TOKEN_TTL_SECS)
  return refreshed


def get_refresh_token_remaining_secs(
    tokens: Dict[str, Any],
    now: Optional[float] = None,
) -> float:
  """Returns seconds remaining before the 7-day Schwab refresh token expires."""
  ts = time.time() if now is None else now
  expires_at = tokens.get("refresh_token_expires_at")
  if expires_at is not None:
    return float(expires_at) - ts
  obtained_at = tokens.get("refresh_token_obtained_at")
  if obtained_at is not None:
    return (float(obtained_at) + REFRESH_TOKEN_TTL_SECS) - ts
  return 0.0


def ensure_valid_access_token(
    client_id: str,
    client_secret: str,
    token_path: str,
    now: Optional[float] = None,
) -> str:
  """Returns a valid Schwab Bearer access token, refreshing if needed.

  Args:
    client_id: Schwab App Key.
    client_secret: Schwab App Secret.
    token_path: Local JSON file storing OAuth tokens.
    now: Optional epoch timestamp override for deterministic testing.

  Returns:
    Valid Bearer ``access_token`` string.

  Raises:
    RuntimeError: If tokens are missing or the 7-day refresh token has expired.
  """
  tokens = load_tokens(token_path)
  if not tokens:
    raise RuntimeError(
        f"Schwab token file not found at {token_path}. Run "
        "'python3 -m portfolios.schwab_portfolio_fetcher --auth' first.")

  ts = time.time() if now is None else now
  refresh_remaining = get_refresh_token_remaining_secs(tokens, now=ts)
  if refresh_remaining <= 0:
    raise RuntimeError(
        "Schwab 7-day refresh token has expired. Re-authorize via "
        "'python3 -m portfolios.schwab_portfolio_fetcher --auth'.")

  if refresh_remaining < REFRESH_TOKEN_WARN_SECS:
    logger.warning(
        "Schwab refresh token expires in %.1f hours; re-run --auth soon.",
        refresh_remaining / 3600.0,
    )

  access_token = str(tokens.get("access_token", ""))
  access_expires_at = float(tokens.get("expires_at", 0.0))
  if access_token and (access_expires_at -
                       ts) > ACCESS_TOKEN_REFRESH_BUFFER_SECS:
    return access_token

  refresh_tok = str(tokens.get("refresh_token", ""))
  if not refresh_tok:
    raise RuntimeError(
        "Missing refresh_token in Schwab token file. Re-run with --auth.")

  logger.info("Refreshing Schwab 30-minute access token...")
  updated = refresh_access_token(
      client_id=client_id,
      client_secret=client_secret,
      refresh_token=refresh_tok,
      existing_tokens=tokens,
      now=ts,
  )
  save_tokens(token_path, updated)
  return str(updated["access_token"])


def run_interactive_auth(
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    token_path: str,
) -> Dict[str, Any]:
  """Runs the interactive browser consent flow to generate fresh Schwab tokens.

  Args:
    client_id: Schwab App Key.
    client_secret: Schwab App Secret.
    redirect_uri: Exact callback URL registered in the Schwab Developer Portal.
    token_path: Path where resulting tokens will be stored.

  Returns:
    Newly acquired OAuth token dictionary.
  """
  auth_url = build_authorization_url(client_id, redirect_uri)
  logger.info("=" * 72)
  logger.info("Charles Schwab OAuth 2.0 Authorization")
  logger.info("=" * 72)
  logger.info("1. Open this URL in your browser and complete Schwab MFA:")
  logger.info("   %s", auth_url)
  logger.info(
      "2. After consent, your browser redirects to %s/?code=... (it will "
      "show a browser connection warning; that is expected).",
      redirect_uri,
  )
  logger.info("3. Copy the FULL redirected URL from the address bar.")
  logger.info("=" * 72)

  callback_input = input("Paste full redirected callback URL (or code): ")
  auth_code = extract_auth_code(callback_input)
  tokens = exchange_code_for_tokens(
      client_id=client_id,
      client_secret=client_secret,
      redirect_uri=redirect_uri,
      auth_code=auth_code,
  )
  save_tokens(token_path, tokens)
  logger.info("Schwab OAuth complete; refresh token valid for 7 days.")
  return tokens


def fetch_account_numbers(access_token: str) -> List[Dict[str, str]]:
  """Fetches plain account numbers and encrypted hash values from Schwab.

  Args:
    access_token: Valid OAuth Bearer access token.

  Returns:
    List of dicts with ``accountNumber`` and ``hashValue`` keys.
  """
  url = f"{SCHWAB_TRADER_BASE_URL}/accounts/accountNumbers"
  headers = {
      "Authorization": f"Bearer {access_token}",
      "Accept": "application/json",
  }
  response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT_SECS)
  response.raise_for_status()
  data = response.json()
  return data if isinstance(data, list) else []


def fetch_schwab_accounts(
    access_token: str,
    include_positions: bool = True,
) -> List[Dict[str, Any]]:
  """Fetches linked Charles Schwab accounts and optionally their positions.

  Args:
    access_token: Valid OAuth Bearer access token.
    include_positions: Whether to request ``fields=positions``.

  Returns:
    List of Schwab account wrapper dicts containing ``securitiesAccount``.
  """
  url = f"{SCHWAB_TRADER_BASE_URL}/accounts"
  params = {"fields": "positions"} if include_positions else {}
  headers = {
      "Authorization": f"Bearer {access_token}",
      "Accept": "application/json",
  }
  logger.info("Fetching accounts from Charles Schwab Trader API...")
  response = requests.get(
      url,
      headers=headers,
      params=params,
      timeout=REQUEST_TIMEOUT_SECS,
  )
  response.raise_for_status()
  data = response.json()
  if isinstance(data, list):
    return data
  if isinstance(data, dict):
    return [data]
  return []


def load_account_name_map(raw_json: str) -> Dict[str, str]:
  """Parses ``SCHWAB_ACCOUNT_NAMES`` JSON mapping from environment config.

  Example value in ``portfolios/.env``:
  ``SCHWAB_ACCOUNT_NAMES='{"0001": "Charles Schwab : INDIVIDUAL -0001"}'``

  Args:
    raw_json: Raw JSON string mapping account number (or last 4 digits) to a
      human-readable display name.

  Returns:
    Dictionary mapping string keys to display names.
  """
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
  """Resolves a stable display name for a Schwab account.

  Matches exact ``account_number``, then last 4 digits, then last 3 digits in
  ``name_map``; otherwise builds ``Charles Schwab : <TYPE> -<LAST4>``.

  Args:
    account_number: Raw Schwab account number string.
    account_type: Schwab ``securitiesAccount.type`` (e.g. ``MARGIN``, ``CASH``).
    name_map: Optional user override map from ``SCHWAB_ACCOUNT_NAMES``.

  Returns:
    Display name compatible with ``safe_portfolio_name()``.
  """
  clean_num = str(account_number or "").strip()
  last4 = clean_num[-4:] if len(clean_num) >= 4 else clean_num
  last3 = clean_num[-3:] if len(clean_num) >= 3 else clean_num

  for candidate in (clean_num, last4, last3):
    if candidate and candidate in name_map:
      return name_map[candidate]

  acct_label = (account_type or "BROKERAGE").strip().upper()
  suffix = f" -{last4}" if last4 else ""
  return f"Charles Schwab : {acct_label}{suffix}"


def _to_float(value: Any, default: float = 0.0) -> float:
  """Safely coerces a JSON numeric field to float."""
  if value is None:
    return default
  try:
    return float(value)
  except (TypeError, ValueError):
    return default


def normalize_position(pos: Dict[str, Any]) -> Optional[Dict[str, Any]]:
  """Converts a Schwab position object into the pipeline's 9-column TSV schema.

  Args:
    pos: Single position entry from ``securitiesAccount.positions``.

  Returns:
    Normalized row dictionary or None if symbol is missing / zero-valued.
  """
  instrument = pos.get("instrument") or {}
  symbol = str(instrument.get("symbol") or "").strip()
  if not symbol:
    return None

  long_qty = _to_float(pos.get("longQuantity"))
  short_qty = _to_float(pos.get("shortQuantity"))
  qty = long_qty - short_qty
  market_value = _to_float(pos.get("marketValue"))

  if qty == 0.0 and market_value == 0.0:
    return None

  abs_qty = abs(qty)
  current_price = round(market_value / abs_qty, 2) if abs_qty > 0 else 0.0

  avg_price = _to_float(
      pos.get("taxLotAverageLongPrice") or pos.get("averageLongPrice") or
      pos.get("averagePrice"))
  if qty < 0:
    avg_price = _to_float(
        pos.get("taxLotAverageShortPrice") or pos.get("averageShortPrice") or
        pos.get("averagePrice"))

  has_open_pnl = (pos.get("longOpenProfitLoss") is not None or
                  pos.get("shortOpenProfitLoss") is not None)
  if has_open_pnl:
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
  if pos.get("currentDayProfitLossPercentage") is not None:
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
) -> Optional[Dict[str, Any]]:
  """Normalizes one Schwab account payload into rows and summary metadata.

  Args:
    account_wrapper: Element from Schwab's ``/trader/v1/accounts`` array.
    name_map: Optional account display-name overrides.

  Returns:
    Dictionary containing ``name``, ``account_number``, ``rows``, and
    ``summary``, or None if the account is empty / zero-value.
  """
  account = account_wrapper.get("securitiesAccount", account_wrapper)
  if not isinstance(account, dict):
    return None

  account_number = str(account.get("accountNumber") or "unknown")
  account_type = str(account.get("type") or "BROKERAGE")
  display_name = resolve_account_display_name(
      account_number,
      account_type,
      name_map,
  )

  raw_positions = account.get("positions") or []
  rows: List[Dict[str, Any]] = []
  for pos in raw_positions:
    normalized = normalize_position(pos)
    if normalized is not None:
      rows.append(normalized)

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
    logger.warning(
        "Skipping Schwab account '%s' because its liquidation value is 0.",
        display_name,
    )
    return None

  total_gain_net = sum(float(r["Unrealized_PnL_Net"]) for r in rows)
  total_cost = sum(float(r["Cost_Basis"]) for r in rows)
  total_gain_pct = (round(
      (total_gain_net / total_cost) * 100.0, 2) if total_cost > 0 else 0.0)

  daily_gain_net = sum(float(r["Day_Change_Net"]) for r in rows)
  prev_total = total_value - daily_gain_net
  daily_gain_pct = (round(
      (daily_gain_net / prev_total) * 100.0, 2) if prev_total > 0 else 0.0)

  return {
      "name": display_name,
      "account_number": account_number,
      "rows": rows,
      "summary": {
          "Portfolio_Name": display_name,
          "Total_Value": round(total_value, 2),
          "Position_Count": position_count,
          "Total_Gain_Net": round(total_gain_net, 2),
          "Total_Gain_Pct": total_gain_pct,
          "Daily_Gain_Net": round(daily_gain_net, 2),
          "Daily_Gain_Pct": daily_gain_pct,
      },
  }


def export_schwab_portfolios(
    accounts_payload: List[Dict[str, Any]],
    portfolios_base_dir: str,
    active_portfolios: List[str],
    name_map: Dict[str, str],
    prune_stale: bool = False,
    write_summary: bool = True,
) -> List[str]:
  """Exports normalized Schwab accounts to TSVs matching the pipeline contract.

  Args:
    accounts_payload: Raw JSON list returned by Schwab ``/trader/v1/accounts``.
    portfolios_base_dir: Directory containing ``tsvs/`` and summary outputs.
    active_portfolios: Normalized safe portfolio names considered active.
    name_map: Optional mapping of account numbers/suffixes to display names.
    prune_stale: When True, remove TSVs not written in this run (full cutover).
    write_summary: When True, write ``portfolio_summary.tsv`` and combined TSVs.

  Returns:
    List of written per-account TSV basenames.
  """
  out_dir = os.path.join(portfolios_base_dir, "tsvs")
  os.makedirs(out_dir, exist_ok=True)

  ignored_prefixes = [prefix.lower() for prefix in IGNORED_PORTFOLIO_PREFIXES]
  seen_safe_names: Set[str] = set()
  written_files: Set[str] = set()
  meta_rows: List[Dict[str, Any]] = []
  combined_positions: Dict[str, Dict[str, float]] = {}
  combined_active_positions: Dict[str, Dict[str, float]] = {}

  for wrapper in accounts_payload:
    normalized = normalize_account(wrapper, name_map)
    if normalized is None:
      continue

    display_name = str(normalized["name"])
    acct_num = str(normalized["account_number"])
    rows = normalized["rows"]

    safe_name = safe_portfolio_name(display_name)
    if safe_name in seen_safe_names:
      suffix = re.sub(r"[^a-z0-9]", "", acct_num.lower())[-6:] or "dup"
      safe_name = f"{safe_name}_{suffix}"
      logger.warning(
          "Duplicate Schwab portfolio name '%s'; saving as %s",
          display_name,
          safe_name,
      )
    seen_safe_names.add(safe_name)

    is_active = safe_name in active_portfolios
    should_ignore = any(
        display_name.lower().startswith(p) for p in ignored_prefixes)

    df = pd.DataFrame(rows)
    if not df.empty:
      df = df.round(3)

    output_filename = f"{safe_name}.tsv"
    output_path = os.path.join(out_dir, output_filename)
    df.to_csv(output_path, sep="\t", index=False)
    written_files.add(output_filename)
    meta_rows.append(normalized["summary"])
    logger.info("Saved %d rows to %s", len(df), output_path)

    if not should_ignore:
      for row in rows:
        sym = str(row["Ticker"])
        for bucket in ((combined_positions,
                        combined_active_positions) if is_active else
                       (combined_positions,)):
          if sym not in bucket:
            bucket[sym] = {
                "Quantity": 0.0,
                "Current_Value": 0.0,
                "Unrealized_PnL_Net": 0.0,
                "Day_Change_Net": 0.0,
            }
          bucket[sym]["Quantity"] += float(row["Quantity"])
          bucket[sym]["Current_Value"] += float(row["Current_Value"])
          bucket[sym]["Unrealized_PnL_Net"] += float(row["Unrealized_PnL_Net"])
          bucket[sym]["Day_Change_Net"] += float(row["Day_Change_Net"])

  if prune_stale:
    prune_stale_portfolio_tsvs(out_dir, written_files)

  if write_summary:
    if meta_rows:
      meta_df = (pd.DataFrame(meta_rows).sort_values(by="Total_Value",
                                                     ascending=False).round(2))
      meta_path = os.path.join(portfolios_base_dir, "portfolio_summary.tsv")
      meta_df.to_csv(meta_path, sep="\t", index=False)
      logger.info("Saved Schwab Meta Summary to %s", meta_path)

    save_combined_portfolio_tsv(
        combined_positions,
        out_dir,
        "_combined_portfolio.tsv",
    )
    save_combined_portfolio_tsv(
        combined_active_positions,
        out_dir,
        "_combined_active_portfolio.tsv",
    )

  return sorted(written_files)


def _check_auth_status(
    client_id: str,
    client_secret: str,
    token_path: str,
) -> int:
  """Verifies Schwab credentials, refresh token TTL, and API connectivity."""
  if not client_id or not client_secret:
    logger.error(
        "Missing SCHWAB_CLIENT_ID or SCHWAB_CLIENT_SECRET in portfolios/.env. "
        "See apis/schwab/SCHWAB_API.md for Developer Portal setup.")
    return 1

  tokens = load_tokens(token_path)
  if not tokens:
    logger.error(
        "No Schwab token file at %s. Run with --auth to authorize.",
        token_path,
    )
    return 1

  refresh_hours = get_refresh_token_remaining_secs(tokens) / 3600.0
  logger.info("Schwab refresh token remaining: %.1f hours", refresh_hours)
  if refresh_hours <= 0:
    logger.error("Schwab 7-day refresh token expired. Re-run with --auth.")
    return 1

  try:
    access_token = ensure_valid_access_token(
        client_id=client_id,
        client_secret=client_secret,
        token_path=token_path,
    )
    accounts = fetch_account_numbers(access_token)
    logger.info(
        "Schwab API auth valid; %d account(s) visible.",
        len(accounts),
    )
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
  parser.add_argument(
      "--auth",
      action="store_true",
      help="Run interactive OAuth 2.0 login flow and save tokens.",
  )
  parser.add_argument(
      "--check-auth",
      action="store_true",
      help="Verify Schwab OAuth tokens and API connectivity, then exit.",
  )
  parser.add_argument(
      "--dump",
      action="store_true",
      help="Fetch and save raw JSON cache without exporting TSVs.",
  )
  parser.add_argument(
      "--local-json",
      type=str,
      help="Parse a local Schwab accounts JSON file offline (no network).",
  )
  parser.add_argument(
      "--force",
      action="store_true",
      help="Bypass local JSON cache age limit and fetch live from Schwab.",
  )
  parser.add_argument(
      "--prune-stale",
      action="store_true",
      help="Remove non-system TSVs in tsvs/ not produced by this Schwab run.",
  )
  parser.add_argument(
      "--skip-summary",
      action="store_true",
      help="Only write per-account TSVs; keep existing summary/combined TSVs.",
  )
  args = parser.parse_args()

  logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

  env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
  load_env_file(env_path)

  client_id = os.environ.get("SCHWAB_CLIENT_ID", "")
  client_secret = os.environ.get("SCHWAB_CLIENT_SECRET", "")
  redirect_uri = os.environ.get("SCHWAB_REDIRECT_URI", DEFAULT_REDIRECT_URI)
  token_path = os.environ.get(
      "SCHWAB_TOKEN_PATH",
      os.path.join(portfolios_base_dir, DEFAULT_TOKEN_FILENAME),
  )
  name_map = load_account_name_map(os.environ.get("SCHWAB_ACCOUNT_NAMES", ""))

  if args.auth:
    if not client_id or not client_secret:
      logger.error(
          "Set SCHWAB_CLIENT_ID and SCHWAB_CLIENT_SECRET in %s before --auth.",
          env_path,
      )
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

  if not local_json and not args.force and not args.dump:
    if os.path.exists(json_cache_path):
      age_secs = time.time() - os.path.getmtime(json_cache_path)
      max_age = config.CACHE_YAHOO_PORTFOLIO_HOURS * 3600
      if age_secs < max_age:
        logger.info(
            "%s is %d minutes old (cache max: %dh). Using cached file. "
            "Use --force to fetch live.",
            DEFAULT_CACHE_FILENAME,
            int(age_secs / 60),
            config.CACHE_YAHOO_PORTFOLIO_HOURS,
        )
        local_json = json_cache_path

  try:
    if local_json:
      logger.info("Loading local Schwab JSON from %s", local_json)
      with open(local_json, "r", encoding="utf-8") as handle:
        accounts_payload = json.load(handle)
    else:
      if not client_id or not client_secret:
        logger.error(
            "Missing SCHWAB_CLIENT_ID or SCHWAB_CLIENT_SECRET. "
            "Configure portfolios/.env or pass --local-json for offline tests.")
        sys.exit(1)
      access_token = ensure_valid_access_token(
          client_id=client_id,
          client_secret=client_secret,
          token_path=token_path,
      )
      accounts_payload = fetch_schwab_accounts(
          access_token,
          include_positions=True,
      )
      with open(json_cache_path, "w", encoding="utf-8") as handle:
        json.dump(accounts_payload, handle, indent=2)
      logger.info("Updated local Schwab cache at %s", json_cache_path)

    if args.dump:
      logger.info("Dump mode active: cached raw Schwab JSON and exiting.")
      sys.exit(0)

    if not isinstance(accounts_payload, list):
      logger.error("Unexpected Schwab accounts payload type: %s",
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
        write_summary=not args.skip_summary,
    )
  except Exception as exc:
    logger.error("Error running Charles Schwab portfolio fetcher: %s", exc)
    sys.exit(1)


if __name__ == "__main__":
  main()
