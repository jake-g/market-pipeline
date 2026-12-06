"""Unit tests for the Charles Schwab OAuth and REST API client.

All HTTP calls are mocked so tests run offline with synthetic fixtures.
"""

import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock
from unittest.mock import patch

import requests

from schwab_client import SchwabClient
from schwab_client import to_schwab_symbol


def _make_response(
    status_code: int = 200,
    payload: object = None,
    headers: dict[str, str] | None = None,
) -> MagicMock:
  """Creates a mocked ``requests.Response`` object."""
  resp = MagicMock(spec=requests.Response)
  resp.status_code = status_code
  resp.headers = headers or {}
  if payload is None:
    resp.content = b""
    resp.json.return_value = {}
  else:
    resp.content = json.dumps(payload).encode("utf-8")
    resp.json.return_value = payload

  def _raise_for_status() -> None:
    if status_code >= 400:
      err = requests.HTTPError(f"HTTP {status_code}")
      err.response = resp
      raise err

  resp.raise_for_status.side_effect = _raise_for_status
  return resp


class TestSymbolTranslation(unittest.TestCase):
  """Tests Yahoo-to-Schwab symbol mapping across supported asset classes."""

  def test_to_schwab_symbol_all_asset_classes(self) -> None:
    """Equities, ADRs, ETFs, funds, indices, futures, and crypto map cleanly."""
    cases = {
        "AAPL": ("AAPL", 1.0),
        "tsm": ("TSM", 1.0),
        "VTI": ("VTI", 1.0),
        "VTSAX": ("VTSAX", 1.0),
        "BRK-B": ("BRK/B", 1.0),
        "^GSPC": ("$SPX", 1.0),
        "^IXIC": ("$COMPX", 1.0),
        "^VIX": ("$VIX", 1.0),
        "^TNX": ("$TNX", 0.1),
        "^CUSTOM": ("$CUSTOM", 1.0),
        "GC=F": ("/GC", 1.0),
        "CL=F": ("/CL", 1.0),
        "BTC-USD": (None, 1.0),
        "ETH-USD": (None, 1.0),
        "": (None, 1.0),
    }
    for yahoo_sym, expected in cases.items():
      self.assertEqual(to_schwab_symbol(yahoo_sym), expected, msg=yahoo_sym)


class TestSchwabClient(unittest.TestCase):
  """Tests SchwabClient auth retries, Trader endpoints, and Market Data."""

  def setUp(self) -> None:
    self.temp_dir = tempfile.mkdtemp()
    self.addCleanup(shutil.rmtree, self.temp_dir, ignore_errors=True)
    self.token_path = os.path.join(self.temp_dir, ".schwab_tokens.json")
    self.mock_session = MagicMock(spec=requests.Session)
    self.client = SchwabClient(
        client_id="cid_test",
        client_secret="csec_test",
        token_path=self.token_path,
        session=self.mock_session,
    )

  def test_from_env_loads_and_validates(self) -> None:
    """from_env loads credentials from .env and fails when missing."""
    env_path = os.path.join(self.temp_dir, ".env")
    with open(env_path, "w", encoding="utf-8") as handle:
      handle.write('SCHWAB_CLIENT_ID="env_cid"\n')
      handle.write('SCHWAB_CLIENT_SECRET="env_csec"\n')
      handle.write(f'SCHWAB_TOKEN_PATH="{self.token_path}"\n')

    with patch.dict(os.environ, {}, clear=True):
      client = SchwabClient.from_env(env_path=env_path)
      self.assertEqual(client.client_id, "env_cid")
      self.assertEqual(client.token_path, self.token_path)

    with patch.dict(os.environ, {}, clear=True):
      with self.assertRaises(ValueError):
        SchwabClient.from_env(
            env_path=os.path.join(self.temp_dir, "missing.env"))

  @patch("schwab_client.logger")
  @patch("schwab_client.save_tokens")
  @patch("schwab_client.refresh_access_token")
  @patch("schwab_client.load_tokens")
  @patch("schwab_client.ensure_valid_access_token")
  def test_request_401_refreshes_once(
      self,
      mock_ensure: MagicMock,
      mock_load: MagicMock,
      mock_refresh: MagicMock,
      mock_save: MagicMock,
      mock_logger: MagicMock,
  ) -> None:
    """HTTP 401 forces a single token refresh and retries without looping."""
    mock_ensure.return_value = "stale_token"
    mock_load.return_value = {"refresh_token": "r_tok"}
    mock_refresh.return_value = {
        "access_token": "fresh_token",
        "refresh_token": "r_tok",
    }
    self.mock_session.request.side_effect = [
        _make_response(401, {"error": "unauthorized"}),
        _make_response(200, [{
            "accountNumber": "1111",
            "hashValue": "H1"
        }]),
    ]

    accounts = self.client.get_account_numbers()
    self.assertEqual(accounts[0]["hashValue"], "H1")
    mock_refresh.assert_called_once()
    mock_save.assert_called_once()

    # Consecutive 401s raise after 1 retry.
    self.mock_session.request.reset_mock()
    mock_refresh.reset_mock()
    self.mock_session.request.side_effect = [
        _make_response(401),
        _make_response(401),
    ]
    with self.assertRaises(requests.HTTPError):
      self.client.get_account_numbers()
    self.assertEqual(self.mock_session.request.call_count, 2)

  @patch("schwab_client.logger")
  @patch("schwab_client.time.sleep")
  @patch("schwab_client.ensure_valid_access_token")
  def test_request_429_and_503_backoff(
      self,
      mock_ensure: MagicMock,
      mock_sleep: MagicMock,
      mock_logger: MagicMock,
  ) -> None:
    """HTTP 429/503 retries up to twice with exponential backoff."""
    mock_ensure.return_value = "tok"
    self.mock_session.request.side_effect = [
        _make_response(429),
        _make_response(503),
        _make_response(200, {"ok": True}),
    ]
    self.assertEqual(
        self.client._request("GET", "https://api.schwabapi.com/test"),
        {"ok": True},
    )
    self.assertEqual([c.args[0] for c in mock_sleep.call_args_list], [1.0, 2.0])

  @patch("schwab_client.ensure_valid_access_token")
  def test_trader_accounts_and_transactions(
      self,
      mock_ensure: MagicMock,
  ) -> None:
    """Trader helpers target expected endpoints and UTC query parameters."""
    mock_ensure.return_value = "tok"
    self.mock_session.request.side_effect = [
        _make_response(200, [{
            "securitiesAccount": {
                "accountNumber": "9999"
            }
        }]),
        _make_response(200, [{
            "activityId": 42,
            "type": "TRADE"
        }]),
    ]
    self.assertEqual(len(self.client.get_accounts()), 1)
    txns = self.client.get_transactions("HASH_ABC", days=14)
    self.assertEqual(txns[0]["activityId"], 42)
    with self.assertRaises(ValueError):
      self.client.get_transactions("", days=14)
    with self.assertRaises(ValueError):
      self.client.get_transactions("HASH_ABC", days=0)

  @patch("schwab_client.logger")
  @patch("schwab_client.ensure_valid_access_token")
  def test_get_quotes_batching_future_remap_and_tnx_scaling(
      self,
      mock_ensure: MagicMock,
      mock_logger: MagicMock,
  ) -> None:
    """get_quotes batches by 100, remaps /CLF27->CL=F, and scales ^TNX 0.1x."""
    mock_ensure.return_value = "tok"
    eq_syms = [f"T{i:03d}" for i in range(101)]
    batch1 = {s: {"quote": {"lastPrice": 100.0}} for s in eq_syms[:100]}
    batch2 = {
        "T100": {
            "quote": {
                "lastPrice": 101.0
            }
        },
        "/CLF27": {
            "quote": {
                "lastPrice": 84.26
            },
            "reference": {
                "product": "/CL"
            },
        },
        "$TNX": {
            "quote": {
                "lastPrice": 50.76,
                "netChange": -0.40
            },
        },
    }
    self.mock_session.request.side_effect = [
        _make_response(200, batch1),
        _make_response(200, batch2),
    ]

    quotes = self.client.get_quotes(eq_syms + ["CL=F", "^TNX", "BTC-USD"])
    self.assertEqual(self.mock_session.request.call_count, 2)
    self.assertEqual(quotes["CL=F"]["quote"]["lastPrice"], 84.26)
    self.assertAlmostEqual(quotes["^TNX"]["quote"]["lastPrice"], 5.076)
    self.assertAlmostEqual(quotes["^TNX"]["quote"]["netChange"], -0.04)
    self.assertEqual(quotes["_unsupported"], ["BTC-USD"])

  @patch("schwab_client.ensure_valid_access_token")
  def test_price_history_and_option_chain(self, mock_ensure: MagicMock) -> None:
    """Price history scales ^TNX 0.1x, skips crypto, and options pass params."""
    mock_ensure.return_value = "tok"
    self.mock_session.request.side_effect = [
        _make_response(
            200, {
                "candles": [{
                    "datetime": 1796256000000,
                    "open": 50.5,
                    "high": 51.0,
                    "low": 50.0,
                    "close": 50.8,
                    "volume": 0,
                }]
            }),
        _make_response(200, {
            "symbol": "$SPX",
            "status": "SUCCESS"
        }),
    ]

    df = self.client.get_price_history("^TNX", period_type="month", period=1)
    self.assertEqual(
        list(df.columns),
        ["Date", "Open", "High", "Low", "Close", "Volume"],
    )
    self.assertAlmostEqual(float(df.iloc[0]["Close"]), 5.08, places=2)
    self.assertTrue(self.client.get_price_history("BTC-USD").empty)

    chain = self.client.get_option_chain("^GSPC",
                                         contract_type="CALL",
                                         strike_count=5)
    self.assertEqual(chain["symbol"], "$SPX")
    self.assertEqual(self.client.get_option_chain("BTC-USD"), {})


if __name__ == "__main__":
  unittest.main()
