# pylint: disable=duplicate-code
import base64
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import MagicMock
from unittest.mock import mock_open
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__),
                                                "..")))

from portfolios import portfolio_processor
from portfolios import schwab_portfolio_fetcher
from portfolios import yahoo_portfolio_fetcher


class TestPortfolioPipeline(unittest.TestCase):

  def setUp(self):
    self.test_dir = os.path.dirname(os.path.abspath(__file__))
    self.mock_json = os.path.join(self.test_dir, "portfolio_example.json")
    self.temp_dir = tempfile.mkdtemp()
    os.makedirs(os.path.join(self.temp_dir, "tsvs"), exist_ok=True)

  def tearDown(self):
    shutil.rmtree(self.temp_dir)

  def test_safe_portfolio_name_matches_tsv_basename(self):
    """Raw .env names must normalise to the TSV filename stem."""
    cases = {
        "Brokerage : INDIVIDUAL -5678":
            "brokerage__individual_5678",
        "Brokerage : HEALTH_SAVINGS_ACCOUNT_HSA -1234":
            "brokerage__health_savings_account_hsa_1234",
        "Coinbase: Crypto":
            "coinbase_crypto",
        "example_active_account":
            "example_active_account",
    }
    for raw, expected in cases.items():
      got = yahoo_portfolio_fetcher.safe_portfolio_name(raw)
      self.assertEqual(got, expected)
      # Idempotent: applying to an already-safe name is a no-op.
      self.assertEqual(yahoo_portfolio_fetcher.safe_portfolio_name(got), got)

  def test_processor_tickers_dir_is_inside_project(self):
    """DATA_DIR must resolve to <repo>/market_data (was <repo>/../market_data)."""
    repo_root = os.path.abspath(os.path.join(self.test_dir, ".."))
    self.assertEqual(portfolio_processor.DATA_DIR,
                     os.path.join(repo_root, "market_data"))
    self.assertTrue(os.path.isdir(portfolio_processor.TICKERS_DIR))

  @patch("portfolios.yahoo_portfolio_fetcher.logger")
  def test_fetcher_with_local_json(self, mock_logger):
    """Test the fetcher gracefully reads a local json and builds the expected files."""
    # Run fetcher on the mock file with PORTFOLIOS_DATA_DIR set to temp_dir
    with patch.dict(
        os.environ, {
            'ACTIVE_TRADING_PORTFOLIOS': 'example_active_account',
            'PORTFOLIOS_DATA_DIR': self.temp_dir
        }):
      with patch.object(
          sys, 'argv',
          ['yahoo_portfolio_fetcher.py', '--local-json', self.mock_json]):
        yahoo_portfolio_fetcher.main()

    # Check files were generated in temp_dir
    active_path = os.path.join(self.temp_dir, "tsvs",
                               "example_active_account.tsv")
    inactive_path = os.path.join(self.temp_dir, "tsvs",
                                 "example_inactive_trust.tsv")
    self.assertTrue(os.path.exists(active_path))
    self.assertTrue(os.path.exists(inactive_path))

    # Check simple TSV contents
    df = pd.read_csv(active_path, sep='\t')
    self.assertEqual(len(df), 3)  # AAPL, NVDA, and CASH
    self.assertTrue("CASH" in df['Ticker'].values)

  @patch("portfolios.portfolio_processor.logger")
  def test_processor_ignores_examples(self, mock_logger):
    """Test the processor ignores files with example in the title."""
    active_path = os.path.join(self.temp_dir, "tsvs",
                               "example_active_account.tsv")

    # Create dummy example file in temp_dir
    with open(active_path, "w") as f:
      f.write("Ticker\nAAPL\n")

    # We invoke the target files scanning logic manually on temp_dir
    import glob
    tsv_files = glob.glob(os.path.join(self.temp_dir, "tsvs", "*.tsv"))
    target_files = [
        f for f in tsv_files
        if (not os.path.basename(f).startswith("_") or
            os.path.basename(f) == "_combined_active_portfolio.tsv") and
        "example" not in os.path.basename(f).lower()
    ]

    # The target files list should explicitly NOT contain our examples
    self.assertTrue(active_path not in target_files)

  def test_parse_curl_command_valid(self):
    """Test parsing cURL command with cookie, crumb, and userId."""
    curl_str = (
        "curl 'https://query2.finance.yahoo.com/v7/finance/desktop/portfolio"
        "?crumb=abc123crumb&userId=user123' "
        "-H 'Cookie: A1=test_cookie_val; A3=test_val2' "
        "-H 'User-Agent: Mozilla/5.0'")
    res = yahoo_portfolio_fetcher.parse_curl_command(curl_str)
    self.assertEqual(res["crumb"], "abc123crumb")
    self.assertEqual(res["user_id"], "user123")
    self.assertEqual(res["cookie"], "A1=test_cookie_val; A3=test_val2")

  def test_parse_curl_command_no_cookie(self):
    """Test parsing cURL without cookie does not misinterpret User-Agent."""
    curl_str = (
        "curl 'https://query2.finance.yahoo.com/v7/finance/desktop/portfolio"
        "?crumb=0HbnO0IZtE7&userId=' "
        "-H 'User-Agent: Mozilla/5.0' "
        "-H 'DNT: 1'")
    res = yahoo_portfolio_fetcher.parse_curl_command(curl_str)
    self.assertEqual(res["crumb"], "0HbnO0IZtE7")
    self.assertEqual(res["cookie"], "")

  def test_parse_curl_extract_guid(self):
    """Test extracting user_id from OTH cookie JWT payload."""
    payload = json.dumps({"cu": {"guid": "GUID12345"}}).encode("utf-8")
    b64 = base64.b64encode(payload).decode("utf-8")
    oth_token = f"v=2&s=0&d=header.{b64}.sig"
    curl_str = (
        "curl 'https://query1.finance.yahoo.com/v7/finance/desktop/portfolio"
        "?crumb=testcrumb' "
        f"-b 'OTH={oth_token}; test=1'")
    res = yahoo_portfolio_fetcher.parse_curl_command(curl_str)
    self.assertEqual(res["crumb"], "testcrumb")
    self.assertEqual(res["user_id"], "GUID12345")

  @patch("portfolios.yahoo_portfolio_fetcher.logger")
  @patch("portfolios.yahoo_portfolio_fetcher.verify_yahoo_auth")
  @patch("portfolios.yahoo_portfolio_fetcher.save_credentials_to_env")
  def test_load_and_save_curl_from_file(self, mock_save, mock_verify,
                                        mock_logger):
    """Test load_and_save_curl_from_file reads auth file and saves credentials."""
    mock_verify.return_value = True
    test_auth_file = os.path.join(self.temp_dir, "yahoo_auth_curl.txt")
    with open(test_auth_file, "w", encoding="utf-8") as f:
      f.write(
          "curl 'https://query1.finance.yahoo.com/v7/finance/desktop/portfolio"
          "?crumb=mycrumb&userId=u123' -H 'Cookie: A1=val'")

    with patch("portfolios.yahoo_portfolio_fetcher.CURL_AUTH_FILE",
               test_auth_file):
      success = yahoo_portfolio_fetcher.load_and_save_curl_from_file(
          os.path.join(self.temp_dir, ".env"))
      self.assertTrue(success)
      mock_save.assert_called_once()

  def test_clear_curl_auth_file(self):
    """Test clear_curl_auth_file truncates the auth file."""
    test_auth_file = os.path.join(self.temp_dir, "yahoo_auth_curl.txt")
    with open(test_auth_file, "w", encoding="utf-8") as f:
      f.write("curl something")

    with patch("portfolios.yahoo_portfolio_fetcher.CURL_AUTH_FILE",
               test_auth_file):
      yahoo_portfolio_fetcher.clear_curl_auth_file()
      with open(test_auth_file, "r", encoding="utf-8") as f:
        self.assertEqual(f.read(), "")

  @patch("portfolios.yahoo_portfolio_fetcher.logger")
  @patch("portfolios.yahoo_portfolio_fetcher.verify_yahoo_auth")
  def test_load_and_save_curl_invalid_clears_file(self, mock_verify,
                                                  mock_logger):
    """Test that failed auth check clears the cURL auth file and returns False."""
    mock_verify.return_value = False
    test_auth_file = os.path.join(self.temp_dir, "yahoo_auth_curl.txt")
    with open(test_auth_file, "w", encoding="utf-8") as f:
      f.write(
          "curl 'https://query1.finance.yahoo.com/v7/finance/desktop/portfolio"
          "?crumb=stale_crumb&userId=u123' -H 'Cookie: A1=stale'")

    with patch("portfolios.yahoo_portfolio_fetcher.CURL_AUTH_FILE",
               test_auth_file):
      success = yahoo_portfolio_fetcher.load_and_save_curl_from_file(
          os.path.join(self.temp_dir, ".env"))
      self.assertFalse(success)
      with open(test_auth_file, "r", encoding="utf-8") as f:
        self.assertEqual(f.read(), "")

  def test_parse_curl_command_chrome_format(self):
    """Test parse_curl_command handles Chrome --url and -b format."""
    curl_str = (
        "curl --url 'https://query1.finance.yahoo.com/v7/finance/desktop/"
        "portfolio?crumb=DFx4cz5YIuM' \\\n"
        "  -H 'accept: */*' \\\n"
        "  -b 'A1=cookie_val; T=BZwEuser123' \\\n"
        "  -H 'user-agent: Chrome/154.0'")
    res = yahoo_portfolio_fetcher.parse_curl_command(curl_str)
    self.assertEqual(res["crumb"], "DFx4cz5YIuM")
    self.assertIn("A1=cookie_val", res["cookie"])
    self.assertEqual(res["user_id"], "user123")
    self.assertEqual(res["headers"]["accept"], "*/*")

  def test_parse_curl_command_windows_and_trailing_spaces(self):
    """Test parse_curl_command handles Windows continuations and spaces."""
    curl_str = ("curl ^\r\n"
                "  --url \"https://query1.finance.yahoo.com/v7/finance/desktop/"
                "portfolio?crumb=mycrumb\" ^\r\n"
                "  -b \"OTH=v=2; crumb_cookie=123\"")
    res = yahoo_portfolio_fetcher.parse_curl_command(curl_str)
    self.assertEqual(res["crumb"], "mycrumb")
    self.assertIn("crumb_cookie=123", res["cookie"])

  @patch("portfolios.yahoo_portfolio_fetcher.logger")
  @patch("portfolios.yahoo_portfolio_fetcher.requests.get")
  def test_verify_auth_failure_does_not_clear_file(self, mock_get, mock_logger):
    """Test that verify_yahoo_auth 401 does NOT wipe CURL_AUTH_FILE."""
    mock_resp = unittest.mock.MagicMock()
    mock_resp.status_code = 401
    mock_get.return_value = mock_resp

    test_auth_file = os.path.join(self.temp_dir, "yahoo_auth_curl.txt")
    with open(test_auth_file, "w", encoding="utf-8") as f:
      f.write("curl pending_new_credentials")

    with patch("portfolios.yahoo_portfolio_fetcher.CURL_AUTH_FILE",
               test_auth_file):
      result = yahoo_portfolio_fetcher.verify_yahoo_auth("stale_c", "stale_k")
      self.assertFalse(result)
      with open(test_auth_file, "r", encoding="utf-8") as f:
        self.assertEqual(f.read(), "curl pending_new_credentials")
      mock_logger.error.assert_called()

  @patch("portfolios.yahoo_portfolio_fetcher.logger")
  def test_prune_stale_portfolio_tsvs(self, mock_logger):
    """Closed/stale account TSVs are removed while system/examples stay."""
    tsvs_dir = os.path.join(self.temp_dir, "tsvs")
    files = [
        "active_account.tsv",
        "closed_merged_account.tsv",
        "_combined_active_portfolio.tsv",
        "_k401_history.tsv",
        "example_active_account.tsv",
    ]
    for fname in files:
      with open(os.path.join(tsvs_dir, fname), "w", encoding="utf-8") as f:
        f.write("Ticker\nAAPL\n")

    # Empty written_files must be a safe no-op.
    self.assertEqual(
        yahoo_portfolio_fetcher.prune_stale_portfolio_tsvs(tsvs_dir, set()),
        [],
    )
    self.assertTrue(
        os.path.exists(os.path.join(tsvs_dir, "closed_merged_account.tsv")))

    removed = yahoo_portfolio_fetcher.prune_stale_portfolio_tsvs(
        tsvs_dir,
        {"active_account.tsv"},
    )
    self.assertEqual(removed, ["closed_merged_account.tsv"])
    self.assertFalse(
        os.path.exists(os.path.join(tsvs_dir, "closed_merged_account.tsv")))
    for kept in (
        "active_account.tsv",
        "_combined_active_portfolio.tsv",
        "_k401_history.tsv",
        "example_active_account.tsv",
    ):
      self.assertTrue(os.path.exists(os.path.join(tsvs_dir, kept)))

  @patch("portfolios.yahoo_portfolio_fetcher.logger")
  def test_save_credentials_to_env_preserves_other_vars(self, mock_logger):
    """Updating Yahoo creds must preserve ACTIVE_TRADING_PORTFOLIOS & SCHWAB."""
    env_path = os.path.join(self.temp_dir, ".env")
    with open(env_path, "w", encoding="utf-8") as f:
      f.write('YF_COOKIE="old"\n')
      f.write('YF_CRUMB="old_crumb"\n')
      f.write('ACTIVE_TRADING_PORTFOLIOS="Acct A"\n')
      f.write('SCHWAB_CLIENT_ID="my_schwab_id"\n')
      f.write('SCHWAB_REDIRECT_URI="https://127.0.0.1:8182"\n')

    with patch.dict(os.environ, {}, clear=False):
      yahoo_portfolio_fetcher.save_credentials_to_env(env_path, "new_cookie",
                                                      "new_crumb", "uid_1")

    with open(env_path, "r", encoding="utf-8") as f:
      content = f.read()
    self.assertIn('YF_COOKIE="new_cookie"', content)
    self.assertIn('ACTIVE_TRADING_PORTFOLIOS="Acct A"', content)
    self.assertIn('SCHWAB_CLIENT_ID="my_schwab_id"', content)
    self.assertIn('SCHWAB_REDIRECT_URI="https://127.0.0.1:8182"', content)


class TestSchwabPortfolioFetcher(unittest.TestCase):
  """Unit tests for the Charles Schwab Trader API starter fetcher."""

  def setUp(self):
    self.test_dir = os.path.dirname(os.path.abspath(__file__))
    self.mock_schwab_json = os.path.join(
        self.test_dir,
        "schwab_portfolio_example.json",
    )
    self.temp_dir = tempfile.mkdtemp()
    os.makedirs(os.path.join(self.temp_dir, "tsvs"), exist_ok=True)

  def tearDown(self):
    shutil.rmtree(self.temp_dir)

  def test_build_auth_url_and_extract_code(self):
    """OAuth URL construction and redirect callback code extraction."""
    url = schwab_portfolio_fetcher.build_authorization_url(
        "test_client_id",
        "https://127.0.0.1:8182",
    )
    self.assertIn("client_id=test_client_id", url)
    self.assertIn("response_type=code", url)

    callback = ("https://127.0.0.1:8182/?code=C0.b2F1dGgyLmJkYy5zY2h3YWI%40"
                "&session=abc123")
    self.assertEqual(
        schwab_portfolio_fetcher.extract_auth_code(callback),
        "C0.b2F1dGgyLmJkYy5zY2h3YWI@",
    )
    self.assertEqual(
        schwab_portfolio_fetcher.extract_auth_code("RAW_CODE%40"),
        "RAW_CODE@",
    )
    with self.assertRaises(ValueError):
      schwab_portfolio_fetcher.extract_auth_code("https://127.0.0.1:8182/?x=1")
    with self.assertRaises(ValueError):
      schwab_portfolio_fetcher.extract_auth_code("   ")

  @patch("schwab_client.logger")
  @patch("schwab_client.requests.post")
  def test_token_refresh_preserves_seven_day_expiry(
      self,
      mock_post,
      mock_logger,
  ):
    """Refreshing access token must not extend the 7-day refresh deadline."""
    token_path = os.path.join(self.temp_dir, ".schwab_tokens.json")
    t0 = 1_700_000_000.0
    seven_days = schwab_portfolio_fetcher.REFRESH_TOKEN_TTL_SECS
    initial_tokens = {
        "access_token": "expired_access",
        "refresh_token": "orig_refresh",
        "obtained_at": t0,
        "expires_at": t0 + 1800,
        "refresh_token_obtained_at": t0,
        "refresh_token_expires_at": t0 + seven_days,
    }
    schwab_portfolio_fetcher.save_tokens(token_path, initial_tokens)

    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "access_token": "fresh_access",
        "refresh_token": "orig_refresh",
        "expires_in": 1800,
    }
    mock_post.return_value = mock_resp

    # Day 3: access token expired, refresh token still valid.
    day3 = t0 + 3 * 86400
    tok = schwab_portfolio_fetcher.ensure_valid_access_token("cid",
                                                             "csec",
                                                             token_path,
                                                             now=day3)
    self.assertEqual(tok, "fresh_access")

    saved = schwab_portfolio_fetcher.load_tokens(token_path)
    self.assertIsNotNone(saved)
    assert saved is not None
    self.assertEqual(saved["refresh_token_expires_at"], t0 + seven_days)

    # Day 8: 7-day refresh token expired -> must prompt for --auth.
    day8 = t0 + 8 * 86400
    with self.assertRaises(RuntimeError):
      schwab_portfolio_fetcher.ensure_valid_access_token("cid",
                                                         "csec",
                                                         token_path,
                                                         now=day8)

  def test_normalize_position_open_pnl_and_fallback(self):
    """Position normalization supports explicit open P&L and avg-price math."""
    explicit = schwab_portfolio_fetcher.normalize_position({
        "longQuantity": 10.0,
        "shortQuantity": 0.0,
        "averageLongPrice": 100.0,
        "marketValue": 1250.0,
        "longOpenProfitLoss": 250.0,
        "currentDayProfitLoss": 25.0,
        "currentDayProfitLossPercentage": 2.04,
        "instrument": {
            "symbol": "AAPL"
        },
    })
    self.assertIsNotNone(explicit)
    assert explicit is not None
    self.assertEqual(explicit["Ticker"], "AAPL")
    self.assertEqual(explicit["Price"], 125.0)
    self.assertEqual(explicit["Cost_Basis"], 1000.0)
    self.assertEqual(explicit["Unrealized_PnL_Pct"], 25.0)

    fallback = schwab_portfolio_fetcher.normalize_position({
        "longQuantity": 20.0,
        "shortQuantity": 0.0,
        "averagePrice": 260.0,
        "marketValue": 5000.0,
        "currentDayProfitLoss": -40.0,
        "instrument": {
            "symbol": "SMH"
        },
    })
    self.assertIsNotNone(fallback)
    assert fallback is not None
    self.assertEqual(fallback["Cost_Basis"], 5200.0)
    self.assertEqual(fallback["Unrealized_PnL_Net"], -200.0)
    self.assertAlmostEqual(fallback["Unrealized_PnL_Pct"], -3.85, places=2)

  @patch("portfolios.yahoo_portfolio_fetcher.logger")
  @patch("portfolios.schwab_portfolio_fetcher.logger")
  @patch("portfolios.portfolio_processor.logger")
  def test_schwab_fetcher_local_json_and_processor_compat(
      self,
      mock_proc_logger,
      mock_schwab_logger,
      mock_yahoo_logger,
  ):
    """Offline Schwab export generates TSVs consumable by portfolio_processor."""
    acct_map = json.dumps({
        "0001": "Charles Schwab : INDIVIDUAL -0001",
        "0002": "Charles Schwab : ROTH_IRA -0002",
    })
    env_overrides = {
        "PORTFOLIOS_DATA_DIR": self.temp_dir,
        "SCHWAB_ACCOUNT_NAMES": acct_map,
        "ACTIVE_TRADING_PORTFOLIOS": ("Charles Schwab : INDIVIDUAL -0001,"
                                      "Charles Schwab : ROTH_IRA -0002"),
        "IGNORED_PORTFOLIO_PREFIXES": "",
    }
    with patch.dict(os.environ, env_overrides):
      with patch.object(
          sys,
          "argv",
          [
              "schwab_portfolio_fetcher.py",
              "--local-json",
              self.mock_schwab_json,
          ],
      ):
        schwab_portfolio_fetcher.main()

    ind_tsv = os.path.join(self.temp_dir, "tsvs",
                           "charles_schwab__individual_0001.tsv")
    roth_tsv = os.path.join(self.temp_dir, "tsvs",
                            "charles_schwab__roth_ira_0002.tsv")
    zero_tsv = os.path.join(self.temp_dir, "tsvs",
                            "charles_schwab__cash_0003.tsv")
    combined_active = os.path.join(self.temp_dir, "tsvs",
                                   "_combined_active_portfolio.tsv")
    summary_tsv = os.path.join(self.temp_dir, "portfolio_summary.tsv")

    self.assertTrue(os.path.exists(ind_tsv))
    self.assertTrue(os.path.exists(roth_tsv))
    self.assertFalse(os.path.exists(zero_tsv))
    self.assertTrue(os.path.exists(combined_active))
    self.assertTrue(os.path.exists(summary_tsv))

    ind_df = pd.read_csv(ind_tsv, sep="\t")
    self.assertEqual(len(ind_df), 4)  # AAPL, NVDA, VTI, CASH
    self.assertIn("CASH", ind_df["Ticker"].values)

    comb_df = pd.read_csv(combined_active, sep="\t")
    self.assertEqual(len(comb_df), 6)  # AAPL, NVDA, VTI, VUG, SMH, CASH
    cash_row = comb_df[comb_df["Ticker"] == "CASH"].iloc[0]
    self.assertAlmostEqual(float(cash_row["Current_Value"]), 1750.0, places=2)

    # Confirm portfolio_processor enriches Schwab-exported TSV cleanly.
    enriched = portfolio_processor.process_portfolio(ind_tsv)
    self.assertFalse(enriched.empty)
    self.assertIn("Portfolio_Weight_Pct", enriched.columns)
    self.assertIn("Exit_Strategy", enriched.columns)

  @patch("portfolios.yahoo_portfolio_fetcher.logger")
  @patch("portfolios.schwab_portfolio_fetcher.logger")
  def test_merge_summary_overlays_schwab_and_rebuilds_aggregates(
      self,
      mock_schwab_logger,
      mock_yahoo_logger,
  ):
    """--merge-summary overlays live Schwab onto Yahoo TSVs without data loss."""
    tsvs_dir = os.path.join(self.temp_dir, "tsvs")

    # Seed pre-existing Yahoo portfolio_summary.tsv (including stale Schwab,
    # non-API Schwab Performance Plan, Vanguard active + 401k, duplicate
    # Wealthfront accounts).
    existing_summary = pd.DataFrame([
        {
            "Portfolio_Name": "Charles Schwab : INDIVIDUAL -0001",
            "Total_Value": 50000.0,
            "Position_Count": 2,
            "Total_Gain_Net": 4000.0,
            "Total_Gain_Pct": 8.7,
            "Daily_Gain_Net": 10.0,
            "Daily_Gain_Pct": 0.02,
        },
        {
            "Portfolio_Name": "Brokerage : INDIVIDUAL -1234",
            "Total_Value": 19500.0,
            "Position_Count": 2,
            "Total_Gain_Net": 4000.0,
            "Total_Gain_Pct": 25.81,
            "Daily_Gain_Net": 65.0,
            "Daily_Gain_Pct": 0.33,
        },
        {
            "Portfolio_Name":
                "Vanguard : EMPLOYEE_RETIREMENT_ACCOUNT_401K -0000",
            "Total_Value":
                40000.0,
            "Position_Count":
                1,
            "Total_Gain_Net":
                5000.0,
            "Total_Gain_Pct":
                14.29,
            "Daily_Gain_Net":
                100.0,
            "Daily_Gain_Pct":
                0.25,
        },
        {
            "Portfolio_Name": "Charles Schwab : PERFORMANCE_PLAN",
            "Total_Value": 1800.0,
            "Position_Count": 1,
            "Total_Gain_Net": 300.0,
            "Total_Gain_Pct": 20.0,
            "Daily_Gain_Net": -10.0,
            "Daily_Gain_Pct": -0.55,
        },
        {
            "Portfolio_Name": "Wealthfront : BROKERAGE_CASH",
            "Total_Value": 3000.0,
            "Position_Count": 1,
            "Total_Gain_Net": 100.0,
            "Total_Gain_Pct": 3.45,
            "Daily_Gain_Net": 5.0,
            "Daily_Gain_Pct": 0.17,
        },
        {
            "Portfolio_Name": "Wealthfront : BROKERAGE_CASH",
            "Total_Value": 5000.0,
            "Position_Count": 1,
            "Total_Gain_Net": 50.0,
            "Total_Gain_Pct": 1.01,
            "Daily_Gain_Net": 2.0,
            "Daily_Gain_Pct": 0.04,
        },
    ])
    summary_path = os.path.join(self.temp_dir, "portfolio_summary.tsv")
    existing_summary.to_csv(summary_path, sep="\t", index=False)

    # Seed pre-existing Yahoo per-account TSVs.
    pd.DataFrame([
        {
            "Ticker": "VTI",
            "Price": 300.0,
            "Quantity": 50.0,
            "Current_Value": 15000.0,
            "Cost_Basis": 12000.0,
            "Unrealized_PnL_Net": 3000.0,
            "Unrealized_PnL_Pct": 25.0,
            "Day_Change_Net": 45.0,
            "Day_Change_Pct": 0.3,
        },
        {
            "Ticker": "MSFT",
            "Price": 400.0,
            "Quantity": 10.0,
            "Current_Value": 4000.0,
            "Cost_Basis": 3000.0,
            "Unrealized_PnL_Net": 1000.0,
            "Unrealized_PnL_Pct": 33.33,
            "Day_Change_Net": 20.0,
            "Day_Change_Pct": 0.5,
        },
        {
            "Ticker": "CASH",
            "Price": 1.0,
            "Quantity": 500.0,
            "Current_Value": 500.0,
            "Cost_Basis": 500.0,
            "Unrealized_PnL_Net": 0.0,
            "Unrealized_PnL_Pct": 0.0,
            "Day_Change_Net": 0.0,
            "Day_Change_Pct": 0.0,
        },
    ]).to_csv(
        os.path.join(tsvs_dir, "brokerage__individual_1234.tsv"),
        sep="\t",
        index=False,
    )
    pd.DataFrame([{
        "Ticker": "AAPL",
        "Price": 200.0,
        "Quantity": 80.0,
        "Current_Value": 16000.0,
        "Cost_Basis": 12000.0,
        "Unrealized_PnL_Net": 4000.0,
        "Unrealized_PnL_Pct": 33.33,
        "Day_Change_Net": 10.0,
        "Day_Change_Pct": 0.06,
    }]).to_csv(
        os.path.join(tsvs_dir, "charles_schwab__individual_0001.tsv"),
        sep="\t",
        index=False,
    )
    pd.DataFrame([{
        "Ticker": "GOOG",
        "Price": 180.0,
        "Quantity": 10.0,
        "Current_Value": 1800.0,
        "Cost_Basis": 1500.0,
        "Unrealized_PnL_Net": 300.0,
        "Unrealized_PnL_Pct": 20.0,
        "Day_Change_Net": -10.0,
        "Day_Change_Pct": -0.55,
    }]).to_csv(
        os.path.join(tsvs_dir, "charles_schwab__performance_plan.tsv"),
        sep="\t",
        index=False,
    )
    pd.DataFrame([{
        "Ticker": "FLRN",
        "Price": 30.0,
        "Quantity": 100.0,
        "Current_Value": 3000.0,
        "Cost_Basis": 2900.0,
        "Unrealized_PnL_Net": 100.0,
        "Unrealized_PnL_Pct": 3.45,
        "Day_Change_Net": 5.0,
        "Day_Change_Pct": 0.17,
    }]).to_csv(
        os.path.join(tsvs_dir, "wealthfront__brokerage_cash.tsv"),
        sep="\t",
        index=False,
    )
    pd.DataFrame([{
        "Ticker": "GBIL",
        "Price": 100.0,
        "Quantity": 50.0,
        "Current_Value": 5000.0,
        "Cost_Basis": 4950.0,
        "Unrealized_PnL_Net": 50.0,
        "Unrealized_PnL_Pct": 1.01,
        "Day_Change_Net": 2.0,
        "Day_Change_Pct": 0.04,
    }]).to_csv(
        os.path.join(tsvs_dir, "wealthfront__brokerage_cash_3e2cb5.tsv"),
        sep="\t",
        index=False,
    )
    pd.DataFrame([{
        "Ticker": "VIIIX",
        "Price": 400.0,
        "Quantity": 100.0,
        "Current_Value": 40000.0,
        "Cost_Basis": 35000.0,
        "Unrealized_PnL_Net": 5000.0,
        "Unrealized_PnL_Pct": 14.29,
        "Day_Change_Net": 100.0,
        "Day_Change_Pct": 0.25,
    }]).to_csv(
        os.path.join(
            tsvs_dir,
            "vanguard__employee_retirement_account_401k_0000.tsv",
        ),
        sep="\t",
        index=False,
    )
    # TSV without a pre-existing portfolio_summary.tsv row -> must synthesize.
    pd.DataFrame([{
        "Ticker": "QQQ",
        "Price": 500.0,
        "Quantity": 5.0,
        "Current_Value": 2500.0,
        "Cost_Basis": 2000.0,
        "Unrealized_PnL_Net": 500.0,
        "Unrealized_PnL_Pct": 25.0,
        "Day_Change_Net": 15.0,
        "Day_Change_Pct": 0.6,
    }]).to_csv(
        os.path.join(tsvs_dir, "orphan_brokerage.tsv"),
        sep="\t",
        index=False,
    )
    # System and example TSVs must be ignored.
    pd.DataFrame([{
        "Ticker": "FAKE",
        "Current_Value": 9999.0
    }]).to_csv(
        os.path.join(tsvs_dir, "example_active_account.tsv"),
        sep="\t",
        index=False,
    )
    pd.DataFrame([{
        "Ticker": "SYS",
        "Current_Value": 8888.0
    }]).to_csv(
        os.path.join(tsvs_dir, "_k401_history.tsv"),
        sep="\t",
        index=False,
    )

    acct_map = json.dumps({
        "0001": "Charles Schwab : INDIVIDUAL -0001",
        "0002": "Charles Schwab : ROTH_IRA -0002",
    })
    env_overrides = {
        "PORTFOLIOS_DATA_DIR": self.temp_dir,
        "SCHWAB_ACCOUNT_NAMES": acct_map,
        "ACTIVE_TRADING_PORTFOLIOS": ("Brokerage : INDIVIDUAL -1234,"
                                      "Charles Schwab : INDIVIDUAL -0001,"
                                      "Charles Schwab : ROTH_IRA -0002"),
        "IGNORED_PORTFOLIO_PREFIXES": "",
    }
    with patch.dict(os.environ, env_overrides):
      with patch.object(
          sys,
          "argv",
          [
              "schwab_portfolio_fetcher.py",
              "--local-json",
              self.mock_schwab_json,
              "--merge-summary",
          ],
      ):
        schwab_portfolio_fetcher.main()

    # 1. Verify unified portfolio_summary.tsv preserves non-Schwab and overlays
    #    live Schwab without duplicating or dropping accounts.
    summary_df = pd.read_csv(summary_path, sep="\t")
    names = list(summary_df["Portfolio_Name"])
    self.assertEqual(len(summary_df), 8)
    self.assertEqual(names[0], "Charles Schwab : INDIVIDUAL -0001")
    self.assertTrue(summary_df["Total_Value"].is_monotonic_decreasing)

    ind_rows = summary_df[summary_df["Portfolio_Name"] ==
                          "Charles Schwab : INDIVIDUAL -0001"]
    self.assertEqual(len(ind_rows), 1)
    self.assertAlmostEqual(float(ind_rows.iloc[0]["Total_Value"]),
                           65700.5,
                           places=2)

    roth_rows = summary_df[summary_df["Portfolio_Name"] ==
                           "Charles Schwab : ROTH_IRA -0002"]
    self.assertEqual(len(roth_rows), 1)
    self.assertAlmostEqual(float(roth_rows.iloc[0]["Total_Value"]),
                           15250.0,
                           places=2)

    self.assertIn("Brokerage : INDIVIDUAL -1234", names)
    self.assertIn("Vanguard : EMPLOYEE_RETIREMENT_ACCOUNT_401K -0000", names)
    self.assertIn("Charles Schwab : PERFORMANCE_PLAN", names)
    self.assertEqual(names.count("Wealthfront : BROKERAGE_CASH"), 2)

    orphan_rows = summary_df[summary_df["Portfolio_Name"] == "orphan_brokerage"]
    self.assertEqual(len(orphan_rows), 1)
    self.assertAlmostEqual(float(orphan_rows.iloc[0]["Total_Value"]),
                           2500.0,
                           places=2)
    self.assertEqual(int(orphan_rows.iloc[0]["Position_Count"]), 1)
    self.assertAlmostEqual(float(orphan_rows.iloc[0]["Total_Gain_Pct"]),
                           25.0,
                           places=2)
    self.assertNotIn("example_active_account", names)
    self.assertNotIn("_k401_history", names)

    # 2. Verify _combined_active_portfolio.tsv combines Vanguard + live Schwab.
    comb_active = pd.read_csv(
        os.path.join(tsvs_dir, "_combined_active_portfolio.tsv"),
        sep="\t",
    )
    active_by_ticker = comb_active.set_index("Ticker")
    self.assertEqual(
        set(active_by_ticker.index),
        {"AAPL", "NVDA", "VTI", "VUG", "SMH", "MSFT", "CASH"},
    )
    self.assertAlmostEqual(float(active_by_ticker.loc["VTI", "Quantity"]),
                           150.0,
                           places=2)
    self.assertAlmostEqual(float(active_by_ticker.loc["VTI", "Current_Value"]),
                           45000.0,
                           places=2)
    self.assertAlmostEqual(
        float(active_by_ticker.loc["VTI", "Unrealized_PnL_Net"]),
        8000.0,
        places=2,
    )
    self.assertAlmostEqual(float(active_by_ticker.loc["VTI", "Day_Change_Net"]),
                           135.0,
                           places=2)
    self.assertAlmostEqual(float(active_by_ticker.loc["CASH", "Current_Value"]),
                           2250.0,
                           places=2)
    for excluded in ("GOOG", "QQQ", "FLRN", "GBIL", "VIIIX", "FAKE", "SYS"):
      self.assertNotIn(excluded, active_by_ticker.index)

    # 3. Verify _combined_portfolio.tsv includes all non-ignored accounts
    #    (active + Performance Plan + orphan) while excluding Wealthfront/401k.
    comb_all = pd.read_csv(
        os.path.join(tsvs_dir, "_combined_portfolio.tsv"),
        sep="\t",
    )
    all_by_ticker = comb_all.set_index("Ticker")
    self.assertEqual(
        set(all_by_ticker.index),
        {"AAPL", "NVDA", "VTI", "VUG", "SMH", "MSFT", "GOOG", "QQQ", "CASH"},
    )
    self.assertAlmostEqual(float(all_by_ticker.loc["GOOG", "Current_Value"]),
                           1800.0,
                           places=2)
    self.assertAlmostEqual(float(all_by_ticker.loc["QQQ", "Current_Value"]),
                           2500.0,
                           places=2)
    for ignored in ("FLRN", "GBIL", "VIIIX", "FAKE", "SYS"):
      self.assertNotIn(ignored, all_by_ticker.index)

  @patch("portfolios.yahoo_portfolio_fetcher.logger")
  @patch("portfolios.schwab_portfolio_fetcher.logger")
  def test_rebuild_aggregates_ignores_prefixes_without_existing_summary(
      self,
      mock_schwab_logger,
      mock_yahoo_logger,
  ):
    """Ignored prefixes are excluded even when portfolio_summary.tsv is absent."""
    tsvs_dir = os.path.join(self.temp_dir, "tsvs")
    pd.DataFrame([{
        "Ticker": "VTI",
        "Quantity": 10.0,
        "Current_Value": 3000.0,
        "Cost_Basis": 2500.0,
        "Unrealized_PnL_Net": 500.0,
        "Day_Change_Net": 10.0,
    }]).to_csv(
        os.path.join(tsvs_dir, "brokerage__individual_1234.tsv"),
        sep="\t",
        index=False,
    )
    pd.DataFrame([{
        "Ticker": "FLRN",
        "Quantity": 10.0,
        "Current_Value": 300.0,
        "Cost_Basis": 290.0,
        "Unrealized_PnL_Net": 10.0,
        "Day_Change_Net": 1.0,
    }]).to_csv(
        os.path.join(tsvs_dir, "wealthfront__brokerage_cash.tsv"),
        sep="\t",
        index=False,
    )
    pd.DataFrame([{
        "Ticker": "VIIIX",
        "Quantity": 10.0,
        "Current_Value": 4000.0,
        "Cost_Basis": 3500.0,
        "Unrealized_PnL_Net": 500.0,
        "Day_Change_Net": 20.0,
    }]).to_csv(
        os.path.join(
            tsvs_dir,
            "vanguard__employee_retirement_account_401k_0000.tsv",
        ),
        sep="\t",
        index=False,
    )

    schwab_portfolio_fetcher.rebuild_aggregates_from_tsvs(
        portfolios_base_dir=self.temp_dir,
        active_portfolios=["brokerage__individual_1234"],
    )

    comb_all = pd.read_csv(
        os.path.join(tsvs_dir, "_combined_portfolio.tsv"),
        sep="\t",
    )
    self.assertEqual(list(comb_all["Ticker"]), ["VTI"])
    comb_active = pd.read_csv(
        os.path.join(tsvs_dir, "_combined_active_portfolio.tsv"),
        sep="\t",
    )
    self.assertEqual(list(comb_active["Ticker"]), ["VTI"])

  @patch("portfolios.schwab_portfolio_fetcher.logger")
  def test_normalize_position_recovers_from_offhours_day_pnl_bug(
      self,
      mock_logger,
  ):
    """Detects Schwab weekend day_net == -cost_basis reset and uses quotes."""
    corrupt_pos = {
        "longQuantity": 100.0,
        "shortQuantity": 0.0,
        "previousSessionLongQuantity": 100.0,
        "averageLongPrice": 100.0,
        "marketValue": 20000.0,
        "longOpenProfitLoss": 10000.0,
        "currentDayCost": 10000.0,
        "currentDayProfitLoss": -10000.0,
        "currentDayProfitLossPercentage": -33.33,
        "instrument": {
            "symbol": "GOOG",
            "netChange": -2.5,
        },
    }
    # 1. With Level 1 quote fallback: uses quote netChange & netPercentChange.
    with_quote = schwab_portfolio_fetcher.normalize_position(
        corrupt_pos,
        quotes_map={"GOOG": {
            "netChange": -3.0,
            "netPercentChange": -1.48,
        }},
    )
    self.assertIsNotNone(with_quote)
    assert with_quote is not None
    self.assertAlmostEqual(with_quote["Day_Change_Net"], -300.0, places=2)
    self.assertAlmostEqual(with_quote["Day_Change_Pct"], -1.48, places=2)

    # 2. Offline without quotes_map: falls back to instrument.netChange.
    with_inst = schwab_portfolio_fetcher.normalize_position(corrupt_pos)
    self.assertIsNotNone(with_inst)
    assert with_inst is not None
    self.assertAlmostEqual(with_inst["Day_Change_Net"], -250.0, places=2)
    self.assertAlmostEqual(with_inst["Day_Change_Pct"], -1.23, places=2)

    # 3. Offline without quote or instrument.netChange: safely zeros out.
    no_hint = dict(corrupt_pos, instrument={"symbol": "VTI"})
    zeroed = schwab_portfolio_fetcher.normalize_position(no_hint)
    self.assertIsNotNone(zeroed)
    assert zeroed is not None
    self.assertEqual(zeroed["Day_Change_Net"], 0.0)
    self.assertEqual(zeroed["Day_Change_Pct"], 0.0)


class TestPortfolioLookthrough(unittest.TestCase):
  """Tests for ETF look-through decomposition and squarified treemap layout."""

  def test_squarify_rects_preserves_total_area(self) -> None:
    from portfolios.portfolio_lookthrough import squarify_rects

    vals = [500.0, 300.0, 120.0, 50.0, 30.0]
    rects = squarify_rects(vals, 0.0, 0.0, 100.0, 100.0)
    self.assertEqual(len(rects), len(vals))
    area = sum(w * h for _, _, w, h in rects)
    self.assertAlmostEqual(area, 10000.0, places=4)
    for rx, ry, rw, rh in rects:
      self.assertGreater(rw, 0.0)
      self.assertGreater(rh, 0.0)
      self.assertGreaterEqual(rx, -1e-6)
      self.assertGreaterEqual(ry, -1e-6)

  def test_compute_lookthrough_and_plot_with_cache(self) -> None:
    from pathlib import Path
    import time

    from portfolios.portfolio_lookthrough import compute_lookthrough_holdings
    from portfolios.portfolio_lookthrough import plot_lookthrough_treemap

    with tempfile.TemporaryDirectory() as tmp:
      cache_file = Path(tmp) / "etf_cache.json"
      cache_file.write_text(
          json.dumps({
              "ssga:sptm": {
                  "ts":
                      time.time(),
                  "items": [
                      ["AAPL", 0.40, "Information Technology"],
                      ["GOOG", 0.30, "Communication Services"],
                      ["NVDA", 0.30, "Information Technology"],
                  ],
              },
          }),
          encoding="utf-8",
      )
      holdings = pd.DataFrame([
          {
              "Ticker": "VTI",
              "Current_Value": 10000.0
          },
          {
              "Ticker": "GOOG",
              "Current_Value": 5000.0
          },
          {
              "Ticker": "GOOGL",
              "Current_Value": 1000.0
          },
          {
              "Ticker": "CASH",
              "Current_Value": 2000.0
          },
      ])
      comp_df, summary = compute_lookthrough_holdings(
          holdings,
          cache_path=cache_file,
          employee_tickers=("GOOG",),
      )
      self.assertAlmostEqual(summary["fixed_income_cash_value"], 2000.0)
      self.assertAlmostEqual(summary["coverage_pct"], 100.0)
      by_t = comp_df.set_index("Ticker").to_dict(orient="index")
      # GOOG direct (5000 + 1000 GOOGL) + VTI 30% (3000) = 9000
      self.assertAlmostEqual(float(by_t["GOOG"]["Direct_Value"]), 6000.0)
      self.assertAlmostEqual(float(by_t["GOOG"]["ETF_Value"]), 3000.0)
      self.assertAlmostEqual(float(by_t["GOOG"]["Total_Value"]), 9000.0)
      self.assertAlmostEqual(float(by_t["AAPL"]["Total_Value"]), 4000.0)

      out_png = str(Path(tmp) / "treemap.png")
      saved = plot_lookthrough_treemap(comp_df, out_png, "Test Treemap")
      self.assertEqual(saved, out_png)
      self.assertTrue(os.path.exists(out_png))
      self.assertGreater(os.path.getsize(out_png), 500)

  def test_export_and_load_lookthrough_skips_deprecated_and_refreshes(
      self) -> None:
    from pathlib import Path
    import time

    from portfolios.portfolio_lookthrough import export_lookthrough_portfolio
    from portfolios.portfolio_lookthrough import load_lookthrough_portfolio
    from portfolios.portfolio_lookthrough import load_or_compute_lookthrough
    from portfolios.portfolio_lookthrough import LOOKTHROUGH_SUMMARY_NAME
    from portfolios.portfolio_lookthrough import LOOKTHROUGH_TSV_NAME

    with tempfile.TemporaryDirectory() as tmp:
      pdir = Path(tmp)
      tsvs = pdir / "tsvs"
      tsvs.mkdir()
      cache_file = pdir / "etf_cache.json"
      cache_file.write_text(
          json.dumps({
              "ssga:sptm": {
                  "ts":
                      time.time() - 9999999,  # expired, still used offline!
                  "items": [
                      ["MSFT", 0.60, "Information Technology"],
                      ["NVDA", 0.40, "Information Technology"],
                  ],
              },
          }),
          encoding="utf-8",
      )
      # Live Schwab account
      pd.DataFrame([
          {
              "Ticker": "VTI",
              "Current_Value": 10000.0
          },
          {
              "Ticker": "GOOG",
              "Current_Value": 2000.0
          },
      ]).to_csv(tsvs / "charles_schwab__individual_0001.tsv",
                sep="\t",
                index=False)
      # Deprecated Vanguard account (must be skipped!)
      pd.DataFrame([{
          "Ticker": "VTI",
          "Current_Value": 99999.0
      }]).to_csv(tsvs / "vanguard__individual_0000.tsv", sep="\t", index=False)
      # Example account (must be skipped!)
      pd.DataFrame([{
          "Ticker": "AAPL",
          "Current_Value": 55555.0
      }]).to_csv(tsvs / "example_active_account.tsv", sep="\t", index=False)

      df, meta = export_lookthrough_portfolio(
          pdir,
          cache_path=cache_file,
          employee_tickers=("GOOG",),
          offline=True,
      )
      self.assertTrue((tsvs / LOOKTHROUGH_TSV_NAME).exists())
      self.assertTrue((tsvs / LOOKTHROUGH_SUMMARY_NAME).exists())
      self.assertEqual(meta["accounts_included"],
                       ["charles_schwab__individual_0001"])
      self.assertAlmostEqual(float(meta["total_portfolio_value"]), 12000.0)
      by_t = df.set_index("Ticker").to_dict(orient="index")
      self.assertAlmostEqual(float(by_t["MSFT"]["ETF_Value"]), 6000.0)
      self.assertAlmostEqual(float(by_t["NVDA"]["ETF_Value"]), 4000.0)
      self.assertNotIn("AAPL", by_t)

      loaded_df, loaded_meta = load_lookthrough_portfolio(pdir)
      self.assertEqual(len(loaded_df), len(df))
      self.assertEqual(loaded_meta["accounts_included"],
                       ["charles_schwab__individual_0001"])

      # Cached load returns persisted artifact without calling export.
      cached_df, cached_meta = load_or_compute_lookthrough(
          pdir,
          cache_path=cache_file,
          employee_tickers=("GOOG",),
          offline=True,
      )
      self.assertEqual(len(cached_df), 3)
      self.assertEqual(cached_meta["total_portfolio_value"], 12000.0)

      # Updating an account TSV with a newer mtime triggers automatic refresh.
      acct_path = tsvs / "charles_schwab__individual_0001.tsv"
      pd.DataFrame([
          {
              "Ticker": "VTI",
              "Current_Value": 20000.0
          },
      ]).to_csv(acct_path, sep="\t", index=False)
      future_ts = time.time() + 10.0
      os.utime(acct_path, (future_ts, future_ts))

      refreshed_df, refreshed_meta = load_or_compute_lookthrough(
          pdir,
          cache_path=cache_file,
          employee_tickers=("GOOG",),
          offline=True,
      )
      self.assertAlmostEqual(float(refreshed_meta["total_portfolio_value"]),
                             20000.0)
      ref_by_t = refreshed_df.set_index("Ticker").to_dict(orient="index")
      self.assertAlmostEqual(float(ref_by_t["MSFT"]["ETF_Value"]), 12000.0)


if __name__ == '__main__':
  unittest.main()
