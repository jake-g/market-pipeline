"""Fetches portfolio data from Yahoo Finance."""

import argparse
import base64
import json
import logging
import os
import re
import select
import shlex
import shutil
import subprocess
import sys
import time

# Add the project root to sys.path so 'config' can be resolved
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
  sys.path.insert(0, PROJECT_ROOT)

from pathlib import Path
from typing import Dict, List, Optional, Set
from urllib.parse import parse_qs
from urllib.parse import urlparse

from curl_cffi import requests
from fake_useragent import UserAgent
import pandas as pd

import config

logger = logging.getLogger(__name__)

# Portfolios
IGNORED_PORTFOLIO_PREFIXES = ["wealthfront", "vanguard : employee_retirement"]


def get_ignored_portfolio_prefixes() -> List[str]:
  """Returns lower-cased ignored portfolio prefixes from env or default."""
  raw = os.environ.get("IGNORED_PORTFOLIO_PREFIXES", "").strip()
  if raw:
    return [p.strip().lower() for p in raw.split(",") if p.strip()]
  return [p.lower() for p in IGNORED_PORTFOLIO_PREFIXES]


def safe_portfolio_name(name: str) -> str:
  """Canonical filesystem-safe portfolio name.

  Used for TSV filenames AND for matching ACTIVE_TRADING_PORTFOLIOS, so the
  same function must be applied on both sides. Example:
  'Vanguard : INDIVIDUAL -8479' -> 'vanguard__individual_8479'.

  Args:
    name (str): Raw portfolio display name from Yahoo or .env.

  Returns:
    str: Lower-case name with non-alphanumerics collapsed to underscores.
  """
  safe = "".join(c for c in name if c.isalnum() or c in (" ", "_")).strip()
  return safe.replace(" ", "_").lower().rstrip("_")


def prune_stale_portfolio_tsvs(
    tsvs_dir: str,
    written_files: Set[str],
) -> List[str]:
  """Removes closed or zero-value account TSVs not written in the latest run.

  Preserves underscore-prefixed system/manual files (e.g. combined aggregates
  and 401k historical TSVs) and example fixtures. No-op if ``written_files``
  is empty so transient fetch errors never wipe existing snapshots.

  Args:
    tsvs_dir (str): Directory containing portfolio TSV exports.
    written_files (Set[str]): Basenames (``*.tsv``) written by the current run.

  Returns:
    List[str]: Basenames of pruned TSV files.
  """
  if not written_files or not os.path.isdir(tsvs_dir):
    return []

  removed: List[str] = []
  for existing_name in sorted(os.listdir(tsvs_dir)):
    if not existing_name.endswith(".tsv"):
      continue
    if existing_name.startswith("_"):
      continue
    if "example" in existing_name.lower():
      continue
    if existing_name in written_files:
      continue

    stale_path = os.path.join(tsvs_dir, existing_name)
    try:
      os.remove(stale_path)
      removed.append(existing_name)
      logger.info("Removed closed/stale portfolio TSV: %s", stale_path)
    except OSError as exc:
      logger.warning(
          "Could not remove stale portfolio TSV %s: %s",
          stale_path,
          exc,
      )
  return removed


def save_combined_portfolio_tsv(
    pos_dict: Dict[str, Dict[str, float]],
    out_dir: str,
    filename: str,
) -> None:
  """Aggregates cross-account ticker totals into a combined TSV file.

  Args:
    pos_dict: Mapping of ticker symbol to summed Quantity, Current_Value,
      Unrealized_PnL_Net, and Day_Change_Net totals.
    out_dir: Directory where the combined TSV file should be written.
    filename: Output TSV filename (e.g. ``_combined_active_portfolio.tsv``).
  """
  if not pos_dict:
    return
  rows = []
  for sym, data in pos_dict.items():
    qty = data["Quantity"]
    val = data["Current_Value"]
    unr_net = data["Unrealized_PnL_Net"]
    day_net = data["Day_Change_Net"]

    avg_price = (val / abs(qty)) if qty != 0 else 0.0
    cost_basis = val - unr_net
    unr_pct = (unr_net / cost_basis * 100.0) if cost_basis > 0 else 0.0

    prev_val = val - day_net
    day_pct = (day_net / prev_val * 100.0) if prev_val > 0 else 0.0

    rows.append({
        "Ticker": sym,
        "Price": round(avg_price, 2),
        "Quantity": qty,
        "Current_Value": val,
        "Cost_Basis": cost_basis,
        "Unrealized_PnL_Net": unr_net,
        "Unrealized_PnL_Pct": round(unr_pct, 2),
        "Day_Change_Net": day_net,
        "Day_Change_Pct": round(day_pct, 2),
    })

  df = pd.DataFrame(rows)
  df = df.sort_values(by="Current_Value", ascending=False).round(3)
  path = os.path.join(out_dir, filename)
  df.to_csv(path, sep="\t", index=False)
  logger.info("Saved Combined Portfolio (%d unique tickers) to %s", len(df),
              path)


def parse_curl_command(curl_text: str) -> dict:
  """Extracts cookie, crumb, and userId from a cURL command."""
  try:
    # First, handle line continuations if the string was copy/pasted
    curl_text = re.sub(r'[\^\\/]?\s*[\r\n]+', ' ', curl_text).strip()

    # Try shlex split, but if it fails due to mismatched quotes, fallback
    try:
      parts = shlex.split(curl_text)
    except ValueError:
      parts = []

    url = ""
    cookie = ""
    headers = {}

    for i, part in enumerate(parts):
      if part in ('--url',) and i + 1 < len(parts):
        url = parts[i + 1]
      elif part.startswith('http'):
        url = part
      elif part in ('-H', '--header') and i + 1 < len(parts):
        header = parts[i + 1]
        if ':' in header:
          key, val = header.split(":", 1)
          headers[key.strip()] = val.strip()
          if key.strip().lower() == 'cookie':
            cookie = val.strip()
      elif part in ('-b', '--cookie') and i + 1 < len(parts):
        cookie = parts[i + 1]
      elif part.startswith('-b') and len(part) > 2:
        cookie = part[2:].strip()
      elif part.startswith('--cookie='):
        cookie = part.split('=', 1)[1].strip()

    # If parsing failed to get URL, fallback to regex
    if not url:
      url_match = re.search(r'(https?://[^\s\'"]+)', curl_text)
      if url_match:
        url = url_match.group(1)

    if not url:
      logger.error("Could not find a URL in the cURL command.")
      return {}

    # If cookie wasn't found or was truncated, extract via regex
    if not cookie:
      cookie_match = re.search(
          r'(?:-b|--cookie)\s+(?:=)?\s*[\'"]([^\'"]+)[\'"]|'
          r'(?:-H|--header)\s+[\'"][Cc]ookie:\s*([^\'"]+)[\'"]',
          curl_text,
          re.IGNORECASE,
      )
      if cookie_match:
        matched = cookie_match.group(1) or cookie_match.group(2)
        if matched:
          cookie = matched.strip()

    # Fallback to extract headers via regex if shlex failed
    if not headers:
      for m in re.finditer(
          r'(?:-H|--header)\s+[\'"]([^:\'"\r\n]+)\s*:\s*([^\'"\r\n]+)[\'"]',
          curl_text):
        headers[m.group(1).strip()] = m.group(2).strip()

    # If cookie wasn't in -b, check headers
    if not cookie and 'cookie' in (k.lower() for k in headers):
      for k, v in headers.items():
        if k.lower() == 'cookie':
          cookie = v
          break

    # Add cookie explicitly if we got it from -b and it's not in headers
    if cookie and 'cookie' not in (k.lower() for k in headers):
      headers['cookie'] = cookie

    parsed_url = urlparse(url)
    query_params = parse_qs(parsed_url.query)

    crumb = query_params.get('crumb', [None])[0]
    user_id = query_params.get('userId', [None])[0]

    # Crumb fallback: check if crumb is in the raw curl text
    if not crumb:
      crumb_match = re.search(r'crumb=([A-Za-z0-9_.~%+-]+)', curl_text)
      if crumb_match:
        crumb = crumb_match.group(1)

    if not user_id and cookie:
      try:
        for part in cookie.split(";"):
          if "OTH=" in part and "d=" in part:
            d_match = re.search(r"d=([^&;]+)", part)
            if d_match:
              jwt_payload = d_match.group(1).split(".")[1]
              padded = jwt_payload + "=" * (-len(jwt_payload) % 4)
              data_str = base64.b64decode(padded).decode("utf-8",
                                                         errors="ignore")
              guid_match = re.search(r'"guid"\s*:\s*"([A-Za-z0-9]+)"', data_str)
              if guid_match:
                user_id = guid_match.group(1)
                break
          if "T=" in part and "BZwE" in part:
            t_match = re.search(r"BZwE([A-Za-z0-9]+)", part)
            if t_match:
              user_id = t_match.group(1)
              break
      except Exception:
        pass

    return {
        "cookie": cookie,
        "crumb": crumb,
        "user_id": user_id,
        "headers": headers
    }
  except Exception as e:
    logger.error("Error parsing cURL: %s", e)
    return {}


def save_credentials_to_env(
    env_path: str,
    cookie: str,
    crumb: str,
    user_id: str,
    headers: Optional[dict] = None,
) -> None:
  """Saves Yahoo Finance credentials to .env file and updates os.environ."""
  preserved_lines: List[str] = []
  yf_prefixes = ("YF_COOKIE=", "YF_CRUMB=", "YF_USER_ID=", "YF_HEADERS=")
  if os.path.exists(env_path):
    with open(env_path, "r", encoding="utf-8") as f:
      for line in f:
        if not line.startswith(yf_prefixes):
          preserved_lines.append(line)

  try:
    with open(env_path, "w", encoding="utf-8") as f:
      f.write(f'YF_COOKIE="{cookie}"\n')
      f.write(f'YF_CRUMB="{crumb}"\n')
      f.write(f'YF_USER_ID="{user_id}"\n')
      if headers:
        f.write(f'YF_HEADERS=\'{json.dumps(headers)}\'\n')
      for line in preserved_lines:
        f.write(line if line.endswith("\n") else f"{line}\n")

    logger.info("Successfully saved credentials to %s", env_path)

    os.environ["YF_COOKIE"] = cookie
    os.environ["YF_CRUMB"] = crumb
    os.environ["YF_USER_ID"] = user_id
    if headers:
      os.environ["YF_HEADERS"] = json.dumps(headers)
  except Exception as e:
    logger.error("Failed to write to .env file: %s", e)
    raise SystemExit(1) from e


CURL_AUTH_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "yahoo_auth_curl.txt")


def clear_curl_auth_file() -> None:
  """Clears the cURL auth file when credentials expire."""
  if os.path.exists(CURL_AUTH_FILE):
    try:
      with open(CURL_AUTH_FILE, "w", encoding="utf-8") as f:
        f.truncate(0)
    except Exception as e:
      logger.debug("Failed to clear %s: %s", CURL_AUTH_FILE, e)


def load_and_save_curl_from_file(env_path: str) -> bool:
  """Reads portfolios/yahoo_auth_curl.txt, parses cURL, and saves to .env."""
  if not os.path.exists(CURL_AUTH_FILE):
    return False

  try:
    with open(CURL_AUTH_FILE, "r", encoding="utf-8") as f:
      curl_text = f.read().strip()
  except Exception as e:
    logger.error("Failed to read %s: %s", CURL_AUTH_FILE, e)
    return False

  if not curl_text:
    return False

  credentials = parse_curl_command(curl_text)
  cookie = credentials.get("cookie", "")
  crumb = credentials.get("crumb")

  if not cookie or not crumb:
    logger.error("❌ Could not extract Cookie and Crumb from %s.",
                 CURL_AUTH_FILE)
    return False

  user_id = credentials.get("user_id") or os.environ.get("YF_USER_ID", "")
  headers = credentials.get("headers")

  if not verify_yahoo_auth(cookie, crumb, custom_headers=headers):
    logger.error("❌ Yahoo Auth verification failed. Clearing %s.",
                 CURL_AUTH_FILE)
    clear_curl_auth_file()
    return False

  save_credentials_to_env(env_path, cookie, crumb, user_id, headers)
  logger.info("✅ Yahoo Finance Auth successfully updated from %s!",
              CURL_AUTH_FILE)
  return True


def update_yahoo_credentials(env_path: str) -> bool:
  """Updates Yahoo Finance credentials using portfolios/yahoo_auth_curl.txt."""
  # 1. Check if user already pasted valid cURL into the file
  if load_and_save_curl_from_file(env_path):
    return True

  # Ensure the file exists so the user can easily paste into it
  if not os.path.exists(CURL_AUTH_FILE):
    try:
      with open(CURL_AUTH_FILE, "w", encoding="utf-8") as f:
        pass
    except Exception:
      pass

  # 2. If interactive, prompt user to paste into file or directly into terminal
  if sys.stdin.isatty():
    print("\n" + "=" * 72)
    print("🔐 Yahoo Finance Auth Expired or Missing")
    print("=" * 72)
    print("1. Sign in at https://finance.yahoo.com/portfolios")
    print("2. In DevTools Network tab, filter for: portfolio?")
    print("3. Refresh, right-click portfolio?... -> Copy -> Copy as cURL")
    print(f"4. Paste into: {CURL_AUTH_FILE}")
    print("=" * 72)
    try:
      entry = input(
          "Press Enter once saved to file (or paste cURL directly here): "
      ).strip()
      if entry.startswith("curl") or "crumb=" in entry or "portfolio" in entry:
        lines = [entry]
        while select.select([sys.stdin], [], [], 0.4)[0]:
          line = sys.stdin.readline()
          if not line:
            break
          lines.append(line)
        full_curl = "".join(lines).strip()
        full_curl = re.sub(r'\x1b\[20[01]~', '', full_curl)
        with open(CURL_AUTH_FILE, "w", encoding="utf-8") as f:
          f.write(full_curl)
      return load_and_save_curl_from_file(env_path)
    except (KeyboardInterrupt, EOFError):
      logger.info("\nAborted by user.")
      return False

  logger.error("Paste your 'Copy as cURL' into %s and rerun.", CURL_AUTH_FILE)
  return False


def load_env_file(filepath: str):
  """Simple manual .env loader."""
  if not os.path.exists(filepath):
    return
  with open(filepath, 'r') as f:
    for line in f:
      line = line.strip()
      if not line or line.startswith('#'):
        continue
      if '=' in line:
        key, value = line.split('=', 1)
        val_clean = value.strip()
        # Remove surrounding single or double quotes
        if val_clean.startswith("'") and val_clean.endswith("'"):
          val_clean = val_clean[1:-1]
        elif val_clean.startswith('"') and val_clean.endswith('"'):
          val_clean = val_clean[1:-1]

        if key.strip() not in os.environ:
          os.environ[key.strip()] = val_clean


def verify_yahoo_auth(cookie: str,
                      crumb: str,
                      custom_headers: Optional[dict] = None) -> bool:
  """Quick pre-flight check to fail-fast if Yahoo auth cookie/crumb is stale."""
  logger.info("Running pre-flight Yahoo Finance Auth test...")
  url = "https://query1.finance.yahoo.com/v7/finance/desktop/portfolio"
  params = {"crumb": crumb}

  headers = {
      "User-Agent": UserAgent().random,
      "Accept": "*/*",
      "Cookie": cookie
  }
  if custom_headers:
    headers.update(custom_headers)

  # Ensure we have the minimum required
  if 'User-Agent' not in headers and 'user-agent' not in headers:
    headers["User-Agent"] = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:101.0) "
        "Gecko/20100101 Firefox/101.0")

  try:
    r = requests.get(url,
                     headers=headers,
                     params=params,
                     allow_redirects=False,
                     impersonate="chrome")
    if r.status_code in (401, 403):
      logger.error("Yahoo Auth Failed - HTTP %d. Credentials likely stale.",
                   r.status_code)
      logger.error("To update credentials:")
      logger.error("  1. Sign in at finance.yahoo.com/portfolios, open "
                   "DevTools Network tab, and filter for: 'portfolio?'")
      logger.error("  2. Refresh; right-click 'portfolio?...' -> Copy as cURL")
      logger.error("  3. Paste into: %s", CURL_AUTH_FILE)
      logger.error("  4. Run 'make yahoo-creds' to update them.")
      return False
    if r.status_code == 200:
      logger.info("✅ Yahoo Auth Test Passed (HTTP 200)")
      return True
    logger.warning("Yahoo Auth Test returned unexpected Status Code: %d",
                   r.status_code)
    return False
  except Exception as e:
    logger.error("Auth Test failed due to network error: %s", e)
    return False


def fetch_yahoo_portfolios(cookie: str,
                           crumb: str,
                           user_id: str,
                           custom_headers: Optional[dict] = None) -> dict:
  """Fetches portfolios from Yahoo Finance using user credentials.

  Args:
      cookie (str): The Yahoo Finance session cookie.
      crumb (str): The Yahoo Finance crumb.
      user_id (str): The Yahoo Finance user ID.
      custom_headers (dict): Optional dict of headers parsed from cURL.

  Returns:
      dict: The JSON response containing portfolio data.
  """
  if user_id:
    url = (f"https://query1.finance.yahoo.com/v7/finance/desktop/portfolio"
           f"?formatted=true&crumb={crumb}&lang=en-US&region=US"
           f"&userId={user_id}&corsDomain=finance.yahoo.com")
  else:
    # Use the exact URL format that doesn't strictly need a userId
    url = (
        f"https://query1.finance.yahoo.com/v7/finance/desktop/portfolio"
        f"?formatted=true&includeBetaVersion=1"
        f"&keyMetricsModules=portfolioReturns%2CdividendPayouts%2CassetAllocation%2CsectorAllocation"
        f"&lang=en-US&region=US&crumb={crumb}")

  headers = custom_headers if custom_headers else {}

  # Ensure we have the minimum required
  if 'Cookie' not in headers and 'cookie' not in headers:
    headers['Cookie'] = cookie
  if 'User-Agent' not in headers and 'user-agent' not in headers:
    headers["User-Agent"] = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:101.0) "
        "Gecko/20100101 Firefox/101.0")

  # Ensure we ask for JSON explicitly
  headers["Accept"] = "application/json"

  logger.info("Fetching portfolios for user %s", user_id)

  try:
    response = requests.get(url, headers=headers, impersonate="chrome")
    response.raise_for_status()
  except Exception as e:
    logger.error("Failed to fetch portfolios from Yahoo Finance: %s", e)
    raise

  return response.json()


def main():
  """Main entry point for the script."""
  portfolios_base_dir = os.environ.get(
      "PORTFOLIOS_DATA_DIR") or os.path.dirname(__file__)
  parser = argparse.ArgumentParser(description="Fetch Yahoo Finance Portfolios")
  parser.add_argument(
      "--dump",
      action="store_true",
      help="Dump the raw JSON response to a file for inspection.",
  )
  parser.add_argument(
      "--update-creds",
      action="store_true",
      help=
      "Force update of Yahoo Finance credentials (prompts for new cURL string).",
  )
  parser.add_argument(
      "--local-json",
      type=str,
      help="Path to a manually saved portfolio.json file (skips fetching).",
  )
  parser.add_argument(
      "--force",
      action="store_true",
      help="Force a fresh fetch from Yahoo Finance, bypassing the 1-hour cache."
  )
  parser.add_argument("--check-auth",
                      action="store_true",
                      help="Verify Yahoo Finance credentials and exit.")
  parser.add_argument(
      "--curl",
      type=str,
      help="Directly pass a cURL command string to parse and save credentials.",
  )
  parser.add_argument(
      "--no-prompt",
      action="store_true",
      help="Fail fast instead of blocking on interactive credential prompts.",
  )
  args = parser.parse_args()

  logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

  env_path = os.path.join(os.path.dirname(__file__), ".env")
  load_env_file(env_path)

  if args.curl:
    with open(CURL_AUTH_FILE, "w", encoding="utf-8") as f:
      f.write(args.curl)
    if load_and_save_curl_from_file(env_path):
      if args.check_auth or args.update_creds:
        sys.exit(0)
      load_env_file(env_path)
    else:
      logger.error("Failed to apply credentials passed via --curl.")
      sys.exit(1)

  cookie = os.environ.get("YF_COOKIE")
  crumb = os.environ.get("YF_CRUMB")
  user_id = os.environ.get("YF_USER_ID")
  headers_str = os.environ.get("YF_HEADERS")

  custom_headers = None
  if headers_str:
    try:
      custom_headers = json.loads(headers_str)
    except Exception:
      pass

  if args.check_auth:
    has_creds = cookie and crumb
    authed = False
    if has_creds:
      authed = verify_yahoo_auth(cookie, crumb, custom_headers=custom_headers)

    if not authed:
      if os.path.exists(CURL_AUTH_FILE) and os.path.getsize(CURL_AUTH_FILE) > 0:
        logger.info("Found credentials in %s; attempting auto-update...",
                    CURL_AUTH_FILE)
        if load_and_save_curl_from_file(env_path):
          load_env_file(env_path)
          cookie = os.environ.get("YF_COOKIE")
          crumb = os.environ.get("YF_CRUMB")
          headers_str = os.environ.get("YF_HEADERS")
          if headers_str:
            try:
              custom_headers = json.loads(headers_str)
            except Exception:
              pass
          if cookie and crumb and verify_yahoo_auth(
              cookie, crumb, custom_headers=custom_headers):
            authed = True

    if authed:
      logger.info("✅ Yahoo Finance Auth Valid")
      sys.exit(0)

    if not has_creds:
      logger.error("Yahoo Finance credentials missing in .env")
      logger.error("To configure credentials:")
    else:
      logger.error("❌ Yahoo Finance Auth Expired or Invalid")
      logger.error("To update credentials:")

    logger.error("  1. Sign in at finance.yahoo.com/portfolios, open "
                 "DevTools Network tab, and filter for: 'portfolio?'")
    logger.error("  2. Refresh; right-click 'portfolio?...' -> Copy as cURL")
    logger.error("  3. Paste into: %s", CURL_AUTH_FILE)
    logger.error("  4. Run 'make yahoo-creds' to update them.")

    if sys.stdin.isatty():
      logger.info("\n🔄 Interactive session detected. Starting update flow...")
      success = update_yahoo_credentials(env_path)
      if success:
        logger.info("✅ Yahoo Finance Auth Valid after update")
        sys.exit(0)
      else:
        logger.error("❌ Yahoo Finance Auth still invalid after update.")
        sys.exit(1)
    else:
      sys.exit(1)
  json_cache_path = os.path.join(portfolios_base_dir, "portfolio.json")

  # Auto-inject the cached file if it's less than 1 hour old and we aren't forcing an update
  if not args.local_json and not args.force and not args.dump:
    if os.path.exists(json_cache_path):
      age_seconds = time.time() - os.path.getmtime(json_cache_path)
      max_age = config.CACHE_YAHOO_PORTFOLIO_HOURS * 3600
      if age_seconds < max_age:
        logger.info(
            f"portfolio.json is only {int(age_seconds/60)} minutes old (Cache max: {config.CACHE_YAHOO_PORTFOLIO_HOURS}h). Using cached version. Use --force to override."
        )
        args.local_json = json_cache_path

  try:
    if args.local_json:
      logger.info(f"Loading local JSON from {args.local_json}")
      with open(args.local_json, 'r', encoding='utf-8') as f:
        data = json.load(f)
    else:
      needs_update = args.update_creds

      if not cookie or not crumb:
        logger.warning("Missing Cookie or Crumb in .env.")
        needs_update = True
      elif not verify_yahoo_auth(cookie, crumb, custom_headers=custom_headers):
        logger.warning(
            "Yahoo Auth check failed with existing credentials in .env.")
        needs_update = True

      if needs_update:
        if args.no_prompt or not sys.stdin.isatty():
          updated = False
          if (os.path.exists(CURL_AUTH_FILE) and
              os.path.getsize(CURL_AUTH_FILE) > 0):
            logger.info("Found credentials in %s; attempting auto-update...",
                        CURL_AUTH_FILE)
            updated = load_and_save_curl_from_file(env_path)
          if not updated:
            logger.error("Yahoo Finance auth expired in non-interactive mode; "
                         "run 'make yahoo-creds' to refresh.")
            sys.exit(1)
        else:
          logger.info("Prompting for new credentials...")
          success = update_yahoo_credentials(env_path)
          if not success:
            logger.error("Failed to update credentials. Exiting.")
            sys.exit(1)
        # Reload env vars
        load_env_file(env_path)
        cookie = os.environ.get("YF_COOKIE")
        crumb = os.environ.get("YF_CRUMB")
        user_id = os.environ.get("YF_USER_ID", "")
        headers_str = os.environ.get("YF_HEADERS")
        if headers_str:
          try:
            custom_headers = json.loads(headers_str)
          except Exception:
            pass

        if not cookie or not crumb:
          logger.error("Still missing Cookie and Crumb after capture. Exiting.")
          sys.exit(1)

        # Pre-flight check after update
        if not verify_yahoo_auth(cookie, crumb, custom_headers=custom_headers):
          logger.error(
              "Yahoo Auth check failed with newly captured credentials! IP may be strictly banned (429)."
          )
          sys.exit(1)

      # Fail gracefully if user_id missing and required by API structure
      if not user_id:
        logger.error(
            "YF_USER_ID is completely missing. Please add it to reports/portfolios/.env"
        )
        sys.exit(1)

      # No fallback: if live fetch fails, crash the script so pipeline breaks explicitly
      data = fetch_yahoo_portfolios(cookie, crumb, user_id, custom_headers)

      # Diff against existing local portfolio.json (if present)
      if os.path.exists(json_cache_path):
        try:
          with open(json_cache_path, 'r', encoding="utf-8") as f:
            old_data = json.load(f)

          old_portfolios = old_data.get("finance",
                                        {}).get("result",
                                                [{}])[0].get("portfolios", [])
          new_portfolios = data.get("finance",
                                    {}).get("result",
                                            [{}])[0].get("portfolios", [])

          def _pf_key(item: dict) -> str:
            return str(
                item.get("pfId") or item.get("id") or
                item.get("pfName", item.get("name", "Unknown")))

          old_map = {_pf_key(p): p for p in old_portfolios}

          live_quotes = {}
          for np_item in new_portfolios:
            for npos in np_item.get("positions", []):
              nsym = npos.get("symbol")
              nqty = npos.get("quantity", 0)
              nval = npos.get("currentMarketValue", 0)
              if nsym and nqty > 0 and nval > 0:
                live_quotes[nsym] = (
                    nval / nqty,
                    npos.get("dailyPercentGain", 0.0),
                )

          logger.info("========== Live vs Local Cache Sync Check ==========")
          for p in new_portfolios:
            name = p.get("pfName", p.get("name", "Unknown"))
            p_key = _pf_key(p)
            la = p.get("linkedAccount") or {}
            status = la.get("status") or {}
            new_sync = la.get("lastSynchronizedAt") or p.get("lastUpdated", 0)
            if status.get("stale"):
              logger.warning(
                  "Yodlee link for '%s' is marked STALE (action: %s). "
                  "Reconnect at https://finance.yahoo.com/portfolios",
                  name,
                  status.get("actionToRefresh", "REFRESH"),
              )
            if p_key in old_map:
              old_p = old_map[p_key]
              old_la = old_p.get("linkedAccount") or {}
              old_sync = old_la.get("lastSynchronizedAt") or old_p.get(
                  "lastUpdated", 0)
              if old_sync and new_sync and old_sync > new_sync:
                logger.warning(
                    "Preserving newer local positions for '%s' "
                    "(local sync %d > Yahoo Yodlee sync %d).",
                    name,
                    old_sync,
                    new_sync,
                )
                updated_positions = []
                total_mkt_val = float(old_p.get("cashPosition", 0.0))
                for opos in old_p.get("positions", []):
                  pos_copy = dict(opos)
                  osym = pos_copy.get("symbol")
                  oqty = float(pos_copy.get("quantity", 0.0))
                  if osym in live_quotes and oqty > 0 and osym != "VMFXX":
                    u_price, day_pct = live_quotes[osym]
                    old_cost = float(pos_copy.get(
                        "currentMarketValue", 0.0)) - float(
                            pos_copy.get("totalGain", 0.0))
                    new_val = round(oqty * u_price, 2)
                    new_gain = round(new_val - old_cost, 2)
                    new_pct = (round((new_gain / old_cost) *
                                     100, 2) if old_cost > 0 else 0.0)
                    prev_val = (new_val / (1.0 + day_pct / 100.0)
                                if day_pct != -100.0 else new_val)
                    pos_copy["currentMarketValue"] = new_val
                    pos_copy["totalGain"] = new_gain
                    pos_copy["totalPercentGain"] = new_pct
                    pos_copy["dailyGain"] = round(new_val - prev_val, 2)
                    pos_copy["dailyPercentGain"] = round(day_pct, 2)
                  total_mkt_val += float(pos_copy.get("currentMarketValue",
                                                      0.0))
                  updated_positions.append(pos_copy)
                p["positions"] = updated_positions
                p["cashPosition"] = old_p.get("cashPosition",
                                              p.get("cashPosition", 0))
                p["currentMarketValue"] = round(total_mkt_val, 2)
                p["lastUpdated"] = old_sync
                if "linkedAccount" in p and isinstance(p["linkedAccount"],
                                                       dict):
                  p["linkedAccount"]["lastSynchronizedAt"] = old_sync
          logger.info("====================================================")
        except Exception as e:
          logger.warning(
              "Could not compute structural diff against portfolio.json: %s", e)
    if not args.local_json:
      with open(json_cache_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
      logger.info(f"Updated local portfolio cache at {json_cache_path}")

    if args.dump:
      logger.info(
          "Dump mode active: Updated cache and exiting early without processing TSVs."
      )
      sys.exit(0)
    else:
      try:

        portfolios = data.get("finance", {}).get("result",
                                                 [{}])[0].get("portfolios", [])
        logger.info("Found %d portfolios.", len(portfolios))

        meta_report_rows = []
        combined_positions = {}
        combined_active_positions = {}
        seen_safe_names: Set[str] = set()
        written_tsv_files: Set[str] = set()

        # Parse Active config from env; normalise with the SAME helper used
        # for TSV filenames so matching is exact.
        env_active = os.environ.get("ACTIVE_TRADING_PORTFOLIOS", "")
        active_list = [
            safe_portfolio_name(p) for p in env_active.split(",") if p.strip()
        ] if env_active else []

        # Get ignored portfolio prefixes
        ignored_prefixes = get_ignored_portfolio_prefixes()

        # Ensure tsvs dir exists
        out_dir = os.path.join(portfolios_base_dir, "tsvs")
        os.makedirs(out_dir, exist_ok=True)

        for p in portfolios:
          name = p.get("pfName", p.get("name", "Unknown"))
          pf_id = p.get("pfId", p.get("id", "Unknown"))
          positions = p.get("positions", [])
          current_market_value = p.get("currentMarketValue", 0)

          if current_market_value == 0:
            logger.warning(
                "Skipping Portfolio '%s' (ID: %s) because its Current Market Value is 0.",
                name, pf_id)
            continue

          logger.info("Portfolio: %s (ID: %s) - %d positions", name, pf_id,
                      len(positions))

          safe_name = safe_portfolio_name(name)
          if safe_name in seen_safe_names:
            # Two Yahoo portfolios can share a display name; keep both.
            suffix = re.sub(r"[^a-z0-9]", "", str(pf_id).lower())[-6:]
            safe_name = f"{safe_name}_{suffix}"
            logger.warning("Duplicate portfolio name '%s'; saving as %s", name,
                           safe_name)
          seen_safe_names.add(safe_name)
          is_active = safe_name in active_list

          # Check if this portfolio should be ignored for combining
          should_ignore = False
          for prefix in ignored_prefixes:
            if name.lower().startswith(prefix):
              should_ignore = True
              break

          if should_ignore:
            logger.info("Ignoring portfolio '%s' in combined aggregates.", name)

          if positions:
            # Flatten the position data into a DataFrame
            rows = []
            for pos in positions:
              sym = pos.get("symbol")
              lots = pos.get("lots", [])

              # Use the aggregate position total
              qty = pos.get("quantity", 0)
              cost_basis = pos.get("purchasePrice", 0)
              pos_current_value = pos.get("currentMarketValue", 0)
              current_price = round(pos_current_value /
                                    qty, 2) if qty > 0 else 0

              rows.append({
                  "Ticker": sym,
                  "Price": current_price,
                  "Quantity": qty,
                  "Current_Value": pos_current_value,
                  "Cost_Basis": pos_current_value - pos.get("totalGain", 0),
                  "Unrealized_PnL_Net": pos.get("totalGain", 0),
                  "Unrealized_PnL_Pct": pos.get("totalPercentGain", 0),
                  "Day_Change_Net": pos.get("dailyGain", 0),
                  "Day_Change_Pct": pos.get("dailyPercentGain", 0)
              })

              # Add to combined dictionaries
              if not should_ignore:
                if sym not in combined_positions:
                  combined_positions[sym] = {
                      "Quantity": 0.0,
                      "Current_Value": 0.0,
                      "Unrealized_PnL_Net": 0.0,
                      "Day_Change_Net": 0.0
                  }
                combined_positions[sym]["Quantity"] += qty
                combined_positions[sym]["Current_Value"] += pos_current_value
                combined_positions[sym]["Unrealized_PnL_Net"] += pos.get(
                    "totalGain", 0)
                combined_positions[sym]["Day_Change_Net"] += pos.get(
                    "dailyGain", 0)

                if is_active:
                  if sym not in combined_active_positions:
                    combined_active_positions[sym] = {
                        "Quantity": 0.0,
                        "Current_Value": 0.0,
                        "Unrealized_PnL_Net": 0.0,
                        "Day_Change_Net": 0.0
                    }
                  combined_active_positions[sym]["Quantity"] += qty
                  combined_active_positions[sym][
                      "Current_Value"] += pos_current_value
                  combined_active_positions[sym][
                      "Unrealized_PnL_Net"] += pos.get("totalGain", 0)
                  combined_active_positions[sym]["Day_Change_Net"] += pos.get(
                      "dailyGain", 0)

            # Check if there's a cash position
            cash = p.get("cashPosition", 0)
            if cash > 0:
              rows.append({
                  "Ticker": "CASH",
                  "Price": 1.0,
                  "Quantity": round(cash, 2),
                  "Current_Value": round(cash, 2),
                  "Cost_Basis": round(cash, 2),
                  "Unrealized_PnL_Net": 0.0,
                  "Unrealized_PnL_Pct": 0.0,
                  "Day_Change_Net": 0.0,
                  "Day_Change_Pct": 0.0
              })

              if not should_ignore:
                if "CASH" not in combined_positions:
                  combined_positions["CASH"] = {
                      "Quantity": 0.0,
                      "Current_Value": 0.0,
                      "Unrealized_PnL_Net": 0.0,
                      "Day_Change_Net": 0.0
                  }
                combined_positions["CASH"]["Quantity"] += cash
                combined_positions["CASH"]["Current_Value"] += cash

                if is_active:
                  if "CASH" not in combined_active_positions:
                    combined_active_positions["CASH"] = {
                        "Quantity": 0.0,
                        "Current_Value": 0.0,
                        "Unrealized_PnL_Net": 0.0,
                        "Day_Change_Net": 0.0
                    }
                  combined_active_positions["CASH"]["Quantity"] += cash
                  combined_active_positions["CASH"]["Current_Value"] += cash

            df = pd.DataFrame(rows)
            if not df.empty:
              df = df.round(3)

            # Record metadata for this portfolio
            meta_report_rows.append({
                "Portfolio_Name": name,
                "Total_Value": current_market_value,
                "Position_Count": len(positions),
                "Total_Gain_Net": p.get("totalGain", 0),
                "Total_Gain_Pct": p.get("totalPercentGain", 0),
                "Daily_Gain_Net": p.get("dailyGain", 0),
                "Daily_Gain_Pct": p.get("dailyPercentGain", 0)
            })

            output_filename = f"{safe_name}.tsv"
            output_file = os.path.join(out_dir, output_filename)
            df.to_csv(output_file, sep="\t", index=False)
            written_tsv_files.add(output_filename)
            logger.info("Saved %s positions to %s", len(df), output_file)

        prune_stale_portfolio_tsvs(out_dir, written_tsv_files)

        # Write out Meta Summary report
        if meta_report_rows:
          meta_df = pd.DataFrame(meta_report_rows)
          meta_df = meta_df.sort_values(by="Total_Value",
                                        ascending=False).round(2)
          meta_path = os.path.join(portfolios_base_dir, "portfolio_summary.tsv")
          meta_df.to_csv(meta_path, sep="\t", index=False)
          logger.info("Saved Meta Report to %s", meta_path)

        save_combined_portfolio_tsv(combined_positions, out_dir,
                                    "_combined_portfolio.tsv")
        save_combined_portfolio_tsv(combined_active_positions, out_dir,
                                    "_combined_active_portfolio.tsv")

      except (IndexError, KeyError) as e:
        logger.error(
            "Failed to parse portfolios from response. Run with --dump to inspect."
        )
  except Exception as e:
    logger.error("Error during execution: %s", e)
    sys.exit(1)


if __name__ == "__main__":
  main()
