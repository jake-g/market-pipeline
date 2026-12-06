"""Charles Schwab OAuth 2.0 & REST API client (Trader + private Market Data).

Single source of truth for Schwab authentication and HTTP calls across
``portfolios/schwab_portfolio_fetcher.py`` and private/local ``reports/``
scripts (real-time Level 1 quotes, OHLCV history, and options chains).

CRITICAL COMPLIANCE NOTE (Schwab Developer Agreement Section 9.4.2):
  Data from ``/marketdata/v1`` is personal to the entitled end user and
  strictly for **private/local use only**. Never write raw Schwab market data
  into the public ``market_data/`` directory or commit it to public GitHub.

NOTE (Pruned / Available Endpoints):
  Fundamentals (``/marketdata/v1/instruments?projection=fundamental``) and
  market hours (``/marketdata/v1/markets``) were intentionally omitted here
  because ``market_data/`` fundamentals stay on Yahoo/Alpha Vantage; see
  ``apis/schwab/SCHWAB_API.md`` if ever needed for a local script.
"""

import base64
import copy
from datetime import datetime
from datetime import timedelta
from datetime import timezone
import json
import logging
import math
import os
import re
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs
from urllib.parse import unquote
from urllib.parse import urlencode
from urllib.parse import urlparse

import pandas as pd
import requests

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
  sys.path.insert(0, PROJECT_ROOT)

from portfolios.yahoo_portfolio_fetcher import load_env_file

logger = logging.getLogger(__name__)

SCHWAB_AUTH_URL = "https://api.schwabapi.com/v1/oauth/authorize"
SCHWAB_TOKEN_URL = "https://api.schwabapi.com/v1/oauth/token"
SCHWAB_TRADER_BASE_URL = "https://api.schwabapi.com/trader/v1"
SCHWAB_MARKETDATA_BASE_URL = "https://api.schwabapi.com/marketdata/v1"

DEFAULT_REDIRECT_URI = "https://127.0.0.1:8182"
DEFAULT_TOKEN_FILENAME = ".schwab_tokens.json"

ACCESS_TOKEN_REFRESH_BUFFER_SECS = 60
REFRESH_TOKEN_TTL_SECS = 7 * 24 * 3600
REFRESH_TOKEN_WARN_SECS = 24 * 3600
REQUEST_TIMEOUT_SECS = 30
MAX_QUOTES_PER_BATCH = 100
MAX_TRANSIENT_RETRIES = 2
INITIAL_BACKOFF_SECS = 1.0

# Yahoo Finance -> (Schwab symbol, price scale factor to match Yahoo units).
_EXPLICIT_INDEX_MAP: Dict[str, Tuple[str, float]] = {
    "^GSPC": ("$SPX", 1.0),
    "^IXIC": ("$COMPX", 1.0),
    "^NDX": ("$NDX", 1.0),
    "^VIX": ("$VIX", 1.0),
    "^DJI": ("$DJI", 1.0),
    "^RUT": ("$RUT", 1.0),
    "^TNX": ("$TNX", 0.1),  # Schwab reports 10x Treasury yield (e.g. 50.76).
}
_SHARE_CLASS_RE = re.compile(r"^[A-Z0-9]+-[A-Z]$")
_FUTURE_RE = re.compile(r"^([A-Z0-9]+)=F$")
_SCALED_QUOTE_FIELDS = (
    "lastPrice",
    "closePrice",
    "openPrice",
    "highPrice",
    "lowPrice",
    "mark",
    "bidPrice",
    "askPrice",
    "netChange",
    "markChange",
    "postMarketChange",
    "52WeekHigh",
    "52WeekLow",
)

# ---------------------------------------------------------------------------
# OAuth 2.0 Lifecycle Helpers
# ---------------------------------------------------------------------------


def _basic_auth_header(client_id: str, client_secret: str) -> str:
  """Builds the HTTP Basic Authorization header required by Schwab OAuth."""
  raw = f"{client_id}:{client_secret}".encode("utf-8")
  return f"Basic {base64.b64encode(raw).decode('ascii')}"


def build_authorization_url(
    client_id: str,
    redirect_uri: str = DEFAULT_REDIRECT_URI,
) -> str:
  """Constructs the Schwab OAuth 2.0 browser authorization URL."""
  if not client_id:
    raise ValueError("SCHWAB_CLIENT_ID is required to build auth URL.")
  query = urlencode({
      "response_type": "code",
      "client_id": client_id,
      "redirect_uri": redirect_uri,
  })
  return f"{SCHWAB_AUTH_URL}?{query}"


def extract_auth_code(redirect_input: str) -> str:
  """Extracts and URL-decodes the OAuth authorization code from callback URL."""
  cleaned = redirect_input.strip()
  if not cleaned:
    raise ValueError("Empty authorization redirect URL or code.")
  if cleaned.startswith(("http://", "https://")) or "code=" in cleaned:
    parsed = urlparse(cleaned)
    params = parse_qs(parsed.query if parsed.query else cleaned.lstrip("?"))
    code_values = params.get("code")
    if not code_values or not code_values[0].strip():
      raise ValueError("Could not find 'code' query parameter in callback URL.")
    return unquote(code_values[0].strip())
  return unquote(cleaned)


def load_tokens(token_path: str) -> Optional[Dict[str, Any]]:
  """Loads saved Schwab OAuth token metadata from disk."""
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
  """Persists Schwab OAuth tokens with owner-only file permissions (0600)."""
  os.makedirs(os.path.dirname(os.path.abspath(token_path)), exist_ok=True)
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
  """Exchanges an OAuth authorization code for initial access/refresh tokens."""
  resp = requests.post(
      SCHWAB_TOKEN_URL,
      headers={
          "Authorization": _basic_auth_header(client_id, client_secret),
          "Content-Type": "application/x-www-form-urlencoded",
      },
      data={
          "grant_type": "authorization_code",
          "code": auth_code,
          "redirect_uri": redirect_uri,
      },
      timeout=REQUEST_TIMEOUT_SECS,
  )
  resp.raise_for_status()
  tokens: Dict[str, Any] = resp.json()
  ts = time.time() if now is None else now
  tokens["obtained_at"] = ts
  tokens["expires_at"] = ts + float(tokens.get("expires_in", 1800))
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
  """Refreshes the 30-min access token while preserving the 7-day deadline."""
  resp = requests.post(
      SCHWAB_TOKEN_URL,
      headers={
          "Authorization": _basic_auth_header(client_id, client_secret),
          "Content-Type": "application/x-www-form-urlencoded",
      },
      data={
          "grant_type": "refresh_token",
          "refresh_token": refresh_token,
      },
      timeout=REQUEST_TIMEOUT_SECS,
  )
  resp.raise_for_status()
  refreshed: Dict[str, Any] = resp.json()
  ts = time.time() if now is None else now
  refreshed["obtained_at"] = ts
  refreshed["expires_at"] = ts + float(refreshed.get("expires_in", 1800))
  refreshed.setdefault("refresh_token", refresh_token)
  if existing_tokens:
    for key in ("refresh_token_obtained_at", "refresh_token_expires_at"):
      if key in existing_tokens:
        refreshed[key] = existing_tokens[key]
  refreshed.setdefault("refresh_token_obtained_at", ts)
  refreshed.setdefault(
      "refresh_token_expires_at",
      float(refreshed["refresh_token_obtained_at"]) + REFRESH_TOKEN_TTL_SECS,
  )
  return refreshed


def get_refresh_token_remaining_secs(
    tokens: Dict[str, Any],
    now: Optional[float] = None,
) -> float:
  """Returns seconds remaining before the 7-day Schwab refresh token expires."""
  ts = time.time() if now is None else now
  if tokens.get("refresh_token_expires_at") is not None:
    return float(tokens["refresh_token_expires_at"]) - ts
  if tokens.get("refresh_token_obtained_at") is not None:
    return (float(tokens["refresh_token_obtained_at"]) +
            REFRESH_TOKEN_TTL_SECS) - ts
  return 0.0


def ensure_valid_access_token(
    client_id: str,
    client_secret: str,
    token_path: str,
    now: Optional[float] = None,
) -> str:
  """Returns a valid Schwab Bearer access token, refreshing if needed."""
  tokens = load_tokens(token_path)
  if not tokens:
    raise RuntimeError(f"Schwab token file not found at {token_path}. "
                       "Run 'make schwab-auth' first.")

  ts = time.time() if now is None else now
  refresh_remaining = get_refresh_token_remaining_secs(tokens, now=ts)
  if refresh_remaining <= 0:
    raise RuntimeError("Schwab 7-day refresh token has expired. "
                       "Re-authorize via 'make schwab-auth'.")
  if refresh_remaining < REFRESH_TOKEN_WARN_SECS:
    logger.warning(
        "Schwab refresh token expires in %.1f hours; re-run 'make schwab-auth'"
        " soon.",
        refresh_remaining / 3600.0,
    )

  access_token = str(tokens.get("access_token", ""))
  if access_token and (float(tokens.get("expires_at", 0.0)) -
                       ts) > ACCESS_TOKEN_REFRESH_BUFFER_SECS:
    return access_token

  refresh_tok = str(tokens.get("refresh_token", ""))
  if not refresh_tok:
    raise RuntimeError(
        "Missing refresh_token in Schwab token file. Re-run 'make schwab-auth'."
    )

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
  """Runs interactive browser consent flow to generate fresh Schwab tokens."""
  auth_url = build_authorization_url(client_id, redirect_uri)
  logger.info("=" * 72)
  logger.info("Charles Schwab OAuth 2.0 Authorization")
  logger.info("=" * 72)
  logger.info("1. Open this URL in your browser and complete Schwab MFA:")
  logger.info("   %s", auth_url)
  logger.info(
      "2. After consent, your browser redirects to %s/?code=... (ignore the "
      "browser connection warning).",
      redirect_uri,
  )
  logger.info("3. Copy the FULL redirected URL from the address bar.")
  logger.info("=" * 72)

  callback_input = input("Paste full redirected callback URL (or code): ")
  tokens = exchange_code_for_tokens(
      client_id=client_id,
      client_secret=client_secret,
      redirect_uri=redirect_uri,
      auth_code=extract_auth_code(callback_input),
  )
  save_tokens(token_path, tokens)
  logger.info("Schwab OAuth complete; refresh token valid for 7 days.")
  return tokens


# ---------------------------------------------------------------------------
# Symbol Translation & Scaling Helpers
# ---------------------------------------------------------------------------


def _to_finite_float(value: Any) -> Optional[float]:
  """Converts a scalar value to finite float, or None if missing/NaN."""
  if value is None or isinstance(value, bool):
    return None
  try:
    num = float(value)
    return num if math.isfinite(num) else None
  except (TypeError, ValueError):
    return None


def to_schwab_symbol(yahoo_symbol: str) -> Tuple[Optional[str], float]:
  """Translates a Yahoo Finance symbol to ``(schwab_symbol, price_scale)``.

  Returns ``(None, 1.0)`` for unsupported asset classes (e.g. spot crypto
  ``BTC-USD``). Applies ``0.1`` scale for ``^TNX`` so Schwab's 10x Treasury
  yield matches Yahoo's percentage scale.
  """
  sym = (yahoo_symbol or "").strip().upper()
  if not sym or sym.endswith("-USD"):
    return None, 1.0
  if sym in _EXPLICIT_INDEX_MAP:
    return _EXPLICIT_INDEX_MAP[sym]
  if sym.startswith("^"):
    return f"${sym[1:]}", 1.0
  future_match = _FUTURE_RE.match(sym)
  if future_match:
    return f"/{future_match.group(1)}", 1.0
  if _SHARE_CLASS_RE.match(sym):
    return sym.replace("-", "/"), 1.0
  return sym, 1.0


def _scale_quote_entry(entry: Dict[str, Any], scale: float) -> Dict[str, Any]:
  """Returns a copy of a Schwab quote object with price fields scaled."""
  if abs(scale - 1.0) < 1e-12:
    return entry
  scaled = copy.deepcopy(entry)
  quote = scaled.get("quote")
  if isinstance(quote, dict):
    for field in _SCALED_QUOTE_FIELDS:
      num = _to_finite_float(quote.get(field))
      if num is not None:
        quote[field] = round(num * scale, 4)
  return scaled


def _find_quote_key(
    schwab_sym: str,
    payload: Dict[str, Any],
) -> Optional[str]:
  """Resolves Schwab quote key, including front-month futures (/CL -> /CLF27)."""
  if schwab_sym in payload:
    return schwab_sym
  if schwab_sym.startswith("/"):
    for key, val in payload.items():
      if key == "errors" or not isinstance(val, dict):
        continue
      ref_prod = str((val.get("reference") or {}).get("product") or "").upper()
      if ref_prod == schwab_sym or key.upper().startswith(schwab_sym):
        return key
  return None


# ---------------------------------------------------------------------------
# Unified Authenticated Client
# ---------------------------------------------------------------------------


class SchwabClient:
  """Authenticated client for Schwab Trader and private Market Data APIs."""

  def __init__(
      self,
      client_id: str,
      client_secret: str,
      token_path: str,
      timeout: int = REQUEST_TIMEOUT_SECS,
      session: Optional[requests.Session] = None,
  ) -> None:
    if not client_id or not client_secret:
      raise ValueError(
          "SCHWAB_CLIENT_ID and SCHWAB_CLIENT_SECRET are required.")
    self.client_id = client_id
    self.client_secret = client_secret
    self.token_path = token_path
    self.timeout = timeout
    self._session = session or requests.Session()

  @classmethod
  def from_env(cls, env_path: Optional[str] = None) -> "SchwabClient":
    """Builds a SchwabClient from ``portfolios/.env`` and environment vars."""
    resolved_env = env_path or os.path.join(PROJECT_ROOT, "portfolios", ".env")
    load_env_file(resolved_env)
    client_id = os.environ.get("SCHWAB_CLIENT_ID", "").strip()
    client_secret = os.environ.get("SCHWAB_CLIENT_SECRET", "").strip()
    token_path = os.environ.get(
        "SCHWAB_TOKEN_PATH",
        os.path.join(PROJECT_ROOT, "portfolios", DEFAULT_TOKEN_FILENAME),
    ).strip()
    if token_path and not os.path.isabs(token_path):
      token_path = os.path.join(PROJECT_ROOT, token_path)
    return cls(client_id, client_secret, token_path)

  def _force_refresh_access_token(self) -> str:
    """Forces an access-token refresh after HTTP 401 and persists tokens."""
    tokens = load_tokens(self.token_path)
    if not tokens or not tokens.get("refresh_token"):
      raise RuntimeError(
          "Cannot refresh Schwab token after 401; run 'make schwab-auth'.")
    updated = refresh_access_token(
        client_id=self.client_id,
        client_secret=self.client_secret,
        refresh_token=str(tokens["refresh_token"]),
        existing_tokens=tokens,
    )
    save_tokens(self.token_path, updated)
    return str(updated["access_token"])

  def _request(
      self,
      method: str,
      url: str,
      params: Optional[Dict[str, Any]] = None,
  ) -> Any:
    """Executes an authenticated request with 401 retry and 429/503 backoff."""
    access_token = ensure_valid_access_token(
        self.client_id,
        self.client_secret,
        self.token_path,
    )
    refreshed_on_401 = False
    transient_attempts = 0

    while True:
      resp = self._session.request(
          method=method,
          url=url,
          headers={
              "Authorization": f"Bearer {access_token}",
              "Accept": "application/json",
          },
          params=params,
          timeout=self.timeout,
      )
      if resp.status_code == 401 and not refreshed_on_401:
        logger.warning("Schwab HTTP 401 on %s; refreshing token and retrying.",
                       url)
        access_token = self._force_refresh_access_token()
        refreshed_on_401 = True
        continue

      if resp.status_code in (
          429, 503) and transient_attempts < MAX_TRANSIENT_RETRIES:
        wait_secs = INITIAL_BACKOFF_SECS * (2**transient_attempts)
        retry_after = _to_finite_float(resp.headers.get("Retry-After"))
        if retry_after is not None and retry_after > 0:
          wait_secs = retry_after
        transient_attempts += 1
        logger.warning("Schwab HTTP %d on %s; backing off %.1fs (%d/%d).",
                       resp.status_code, url, wait_secs, transient_attempts,
                       MAX_TRANSIENT_RETRIES)
        time.sleep(wait_secs)
        continue

      resp.raise_for_status()
      return resp.json() if resp.content else {}

  # -- Trader API (/trader/v1) ----------------------------------------------

  def get_account_numbers(self) -> List[Dict[str, str]]:
    """Fetches plain account numbers and encrypted ``hashValue`` IDs."""
    data = self._request("GET",
                         f"{SCHWAB_TRADER_BASE_URL}/accounts/accountNumbers")
    return data if isinstance(data, list) else []

  def get_accounts(self,
                   include_positions: bool = True) -> List[Dict[str, Any]]:
    """Fetches authorized Schwab accounts and optionally their positions."""
    params = {"fields": "positions"} if include_positions else None
    data = self._request("GET",
                         f"{SCHWAB_TRADER_BASE_URL}/accounts",
                         params=params)
    if isinstance(data, dict):
      return [data]
    return data if isinstance(data, list) else []

  def get_transactions(
      self,
      account_hash: str,
      days: int = 30,
      types: Optional[str] = None,
  ) -> List[Dict[str, Any]]:
    """Fetches account transactions over the trailing ``days`` UTC window."""
    cleaned_hash = (account_hash or "").strip()
    if not cleaned_hash:
      raise ValueError("account_hash is required to fetch transactions.")
    if days <= 0:
      raise ValueError("days must be a positive integer.")
    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days)
    params: Dict[str, Any] = {
        "startDate": start_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "endDate": end_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
    }
    if types:
      params["types"] = types
    url = f"{SCHWAB_TRADER_BASE_URL}/accounts/{cleaned_hash}/transactions"
    data = self._request("GET", url, params=params)
    return data if isinstance(data, list) else []

  # -- Market Data API (/marketdata/v1 — Private / Local Use Only) ----------

  def get_quotes(
      self,
      symbols: List[str],
      fields: str = "quote,reference",
  ) -> Dict[str, Any]:
    """Fetches batched real-time Level 1 quotes keyed by original Yahoo symbol.

    Unsupported tickers (e.g. ``BTC-USD``) are skipped and listed under
    ``result["_unsupported"]``. Never commit outputs to public ``market_data/``.
    """
    translated: List[Tuple[str, str, float]] = []
    unsupported: List[str] = []
    seen: set[str] = set()
    for raw in symbols:
      orig = (raw or "").strip().upper()
      if not orig or orig in seen:
        continue
      seen.add(orig)
      schwab_sym, scale = to_schwab_symbol(orig)
      if schwab_sym is None:
        unsupported.append(orig)
      else:
        translated.append((orig, schwab_sym, scale))

    results: Dict[str, Any] = {}
    url = f"{SCHWAB_MARKETDATA_BASE_URL}/quotes"
    for idx in range(0, len(translated), MAX_QUOTES_PER_BATCH):
      chunk = translated[idx:idx + MAX_QUOTES_PER_BATCH]
      payload = self._request(
          "GET",
          url,
          params={
              "symbols": ",".join(item[1] for item in chunk),
              "fields": fields,
          },
      )
      if not isinstance(payload, dict):
        continue
      for orig, schwab_sym, scale in chunk:
        key = _find_quote_key(schwab_sym, payload)
        if key and isinstance(payload.get(key), dict):
          results[orig] = _scale_quote_entry(payload[key], scale)

    if unsupported:
      logger.warning("Skipping unsupported Schwab quote symbols: %s",
                     ", ".join(unsupported))
      results["_unsupported"] = unsupported
    return results

  def get_price_history(
      self,
      symbol: str,
      period_type: str = "month",
      period: int = 2,
      frequency_type: str = "daily",
      frequency: int = 1,
  ) -> pd.DataFrame:
    """Fetches private/local OHLCV candles as a Yahoo-schema DataFrame."""
    columns = ["Date", "Open", "High", "Low", "Close", "Volume"]
    schwab_sym, scale = to_schwab_symbol(symbol)
    if schwab_sym is None:
      return pd.DataFrame(columns=columns)

    payload = self._request(
        "GET",
        f"{SCHWAB_MARKETDATA_BASE_URL}/pricehistory",
        params={
            "symbol": schwab_sym,
            "periodType": period_type,
            "period": period,
            "frequencyType": frequency_type,
            "frequency": frequency,
        },
    )
    candles = payload.get("candles") if isinstance(payload, dict) else []
    rows: List[Dict[str, Any]] = []
    for c in candles or []:
      ts = _to_finite_float(c.get("datetime"))
      if ts is None:
        continue
      rows.append({
          "Date":
              datetime.fromtimestamp(ts / 1000.0,
                                     tz=timezone.utc).strftime("%Y-%m-%d"),
          "Open":
              round((_to_finite_float(c.get("open")) or 0.0) * scale, 2),
          "High":
              round((_to_finite_float(c.get("high")) or 0.0) * scale, 2),
          "Low":
              round((_to_finite_float(c.get("low")) or 0.0) * scale, 2),
          "Close":
              round((_to_finite_float(c.get("close")) or 0.0) * scale, 2),
          "Volume":
              int(round(_to_finite_float(c.get("volume")) or 0.0)),
      })
    if not rows:
      return pd.DataFrame(columns=columns)
    return pd.DataFrame(
        rows, columns=columns).sort_values("Date").reset_index(drop=True)

  def get_option_chain(
      self,
      symbol: str,
      contract_type: str = "ALL",
      strike_count: int = 10,
  ) -> Dict[str, Any]:
    """Fetches private/local options chain with Greeks and IV."""
    schwab_sym, _ = to_schwab_symbol(symbol)
    if schwab_sym is None:
      return {}
    data = self._request(
        "GET",
        f"{SCHWAB_MARKETDATA_BASE_URL}/chains",
        params={
            "symbol": schwab_sym,
            "contractType": contract_type,
            "strikeCount": strike_count,
        },
    )
    return data if isinstance(data, dict) else {}
