"""Unit tests for portfolios.trade_analytics."""

from pathlib import Path
import tempfile
import unittest

import pandas as pd

from portfolios import trade_analytics as ta


class TradeAnalyticsTest(unittest.TestCase):
  """Tests parsers, deduplication, timeline builder, grading, and audits."""

  def test_parse_schwab_api_transactions(self) -> None:
    raw = [
        {
            "type":
                "TRADE",
            "tradeDate":
                "2026-12-30T05:00:00+0000",
            "description":
                "BUY TRADE",
            "netAmount":
                -652.20,
            "transferItems": [
                {
                    "instrument": {
                        "assetType": "EQUITY",
                        "symbol": "IONQ"
                    },
                    "amount": 20.0,
                    "price": 32.61,
                },
                {
                    "feeType": "SEC_FEE",
                    "amount": 0.02,
                    "instrument": {
                        "assetType": "CURRENCY"
                    },
                },
            ],
        },
        {
            "type": "DIVIDEND_OR_INTEREST",
            "tradeDate": "2026-12-31T05:00:00+0000",
            "description": "SHORT TERM CAP GAIN OZEM",
            "netAmount": 92.37,
            "transferItems": [],
        },
    ]
    df = ta.parse_schwab_api_transactions(raw, "Schwab Individual 1001",
                                          "Taxable")
    self.assertEqual(len(df), 2)
    self.assertEqual(df.iloc[0]["Action"], "BUY")
    self.assertEqual(df.iloc[0]["Ticker"], "IONQ")
    self.assertAlmostEqual(df.iloc[0]["Fees"], 0.02)
    self.assertEqual(df.iloc[1]["Action"], "CAP_GAIN")
    self.assertEqual(df.iloc[1]["Ticker"], "OZEM")

  def test_parse_vanguard_401k_triplet_dedup(self) -> None:
    sample = "\n".join([
        "12/31/2026",
        "VTIFX",
        "Vanguard Total International Bond Index Fund Institutional Shares",
        "ACME CORP 401(K) SAVINGS PLAN - 10001 (Self-managed)",
        "Plan Contribution",
        "8.5170",
        "$28.11",
        "—",
        "$239.42",
        "12/31/2026",
        "VTIFX",
        "Vanguard Total International Bond Index Fund Institutional Shares",
        "ACME CORP 401(K) SAVINGS PLAN - 10001 (Self-managed)",
        "Source to Source/Fund to Fund Transfer In",
        "8.5170",
        "$28.11",
        "—",
        "$239.42",
        "12/31/2026",
        "VTIFX",
        "Vanguard Total International Bond Index Fund Institutional Shares",
        "ACME CORP 401(K) SAVINGS PLAN - 10001 (Self-managed)",
        "Source to Source/Fund to Fund Transfer Out",
        "8.5170",
        "$28.11",
        "—",
        "$239.42",
        "[12/14/2026](https://example.com)",
        "TSM",
        "TAIWAN SEMICONDUCTOR MANUFACTURING",
        "Alex Q. Investor — Brokerage Account — 10001234 (Self-managed)*",
        "Sell",
        "-0.8700",
        "$330.97",
        "Free",
        "$287.94",
    ])
    df = ta.parse_vanguard_web_text(sample)
    self.assertEqual(len(df), 2)
    k401_row = df[df["Tax_Bucket"] == "401k"].iloc[0]
    self.assertEqual(k401_row["Action"], "CONTRIBUTION")
    self.assertAlmostEqual(k401_row["Amount"], 239.42)
    self.assertIn("[Auto-Roth Conv]", k401_row["Description"])
    sell_row = df[df["Action"] == "SELL"].iloc[0]
    self.assertEqual(sell_row["Ticker"], "TSM")
    self.assertAlmostEqual(sell_row["Quantity"], -0.87)

  def test_parse_wealthfront_cash_text(self) -> None:
    sample = "\n".join([
        "[Activity](https://www.wealthfront.com/activity)",
        "December interest",
        "+$1,072.98",
        "Available in 3 days",
        "---",
        "Example Bank (Account ****0001)",
        "-$3,000.00",
        "Dec 26, 2026",
    ])
    df = ta.parse_wealthfront_cash_text(sample)
    self.assertEqual(len(df), 2)
    self.assertEqual(df.iloc[0]["Action"], "INTEREST")
    self.assertAlmostEqual(df.iloc[0]["Amount"], 1072.98)
    self.assertEqual(df.iloc[1]["Date"], "2026-12-26")
    self.assertEqual(df.iloc[1]["Action"], "TRANSFER_OUT")

  def test_parse_schwab_web_and_deduplicate(self) -> None:
    web_txt = "\n".join([
        "11/24/2026",
        "Buy",
        "",
        "CIBR\tFIRST TRUST CYBER\t1\t$94.09\t\t-$94.09\tMore",
        "12/30/2026",
        "Buy",
        "",
        "IONQ\tIONQ INC\t20\t$32.61\t\t-$652.20\tMore",
    ])
    web_df = ta.parse_schwab_web_text(web_txt)
    api_df = ta.parse_schwab_api_transactions(
        [{
            "type":
                "TRADE",
            "tradeDate":
                "2026-12-30T05:00:00+0000",
            "description":
                "BUY TRADE",
            "netAmount":
                -652.20,
            "transferItems": [{
                "instrument": {
                    "assetType": "EQUITY",
                    "symbol": "IONQ"
                },
                "amount": 20.0,
                "price": 32.61,
            }],
        }],
        "Schwab Individual 1001",
        "Taxable",
    )
    merged = ta.deduplicate_transactions(pd.concat([web_df, api_df]))
    self.assertEqual(len(merged), 2)
    ionq_row = merged[merged["Ticker"] == "IONQ"].iloc[0]
    self.assertEqual(ionq_row["Source"], "schwab_api")

  def test_grade_trades_and_anomalies(self) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
      pdir = Path(tmpdir)
      for sym, rows in {
          "VTI": [("2026-12-01", 100.0), ("2026-12-31", 110.0)],
          "AAA": [("2026-12-01", 50.0), ("2026-12-31", 60.0)],
          "BBB": [("2026-12-01", 40.0), ("2026-12-31", 30.0)],
      }.items():
        sdir = pdir / sym
        sdir.mkdir()
        pd.DataFrame(rows, columns=["Date", "Close"]).to_csv(
            sdir / "prices.tsv",
            sep="\t",
            index=False,
        )

      tx_df = pd.DataFrame(
          [
              {
                  "Date": "2026-12-01",
                  "Month": "2026-12",
                  "Account": "Schwab Individual 1001",
                  "Platform": "Charles Schwab",
                  "Tax_Bucket": "Taxable",
                  "Action": "BUY",
                  "Ticker": "AAA",
                  "Quantity": 10.0,
                  "Price": 50.0,
                  "Fees": 0.0,
                  "Amount": -500.0,
                  "Description": "Buy AAA",
                  "Source": "schwab_api",
              },
              {
                  "Date": "2026-12-01",
                  "Month": "2026-12",
                  "Account": "Schwab Individual 1001",
                  "Platform": "Charles Schwab",
                  "Tax_Bucket": "Taxable",
                  "Action": "SELL",
                  "Ticker": "BBB",
                  "Quantity": -5.0,
                  "Price": 40.0,
                  "Fees": 0.01,
                  "Amount": 199.99,
                  "Description": "Sell BBB",
                  "Source": "schwab_api",
              },
              {
                  "Date": "2026-12-10",
                  "Month": "2026-12",
                  "Account": "Schwab Roth 2002",
                  "Platform": "Charles Schwab",
                  "Tax_Bucket": "Roth_IRA",
                  "Action": "BUY",
                  "Ticker": "BBB",
                  "Quantity": 2.0,
                  "Price": 35.0,
                  "Fees": 0.0,
                  "Amount": -70.0,
                  "Description": "Wash test buy",
                  "Source": "schwab_api",
              },
          ],
          columns=ta.CANONICAL_TX_COLUMNS,
      )
      buys, sells = ta.grade_trades_hindsight(tx_df, pdir, "2026-12-31", "VTI")
      self.assertEqual(len(buys), 2)
      aaa = buys[buys["Ticker"] == "AAA"].iloc[0]
      self.assertAlmostEqual(aaa["Return_Pct"], 20.0)
      self.assertAlmostEqual(aaa["Alpha_Pct"], 10.0)
      self.assertEqual(aaa["Grade"], "A")
      bbb = sells[sells["Ticker"] == "BBB"].iloc[0]
      self.assertAlmostEqual(bbb["Relief_USD"], 50.0)
      self.assertEqual(bbb["Grade"], "A")

      anom = ta.detect_trade_anomalies(tx_df)
      self.assertEqual(len(anom["wash_risks"]), 1)
      self.assertEqual(anom["wash_risks"].iloc[0]["Ticker"], "BBB")
      self.assertEqual(len(anom["micro_trades"]), 2)

  def test_build_annual_timeline_events(self) -> None:
    milestones = [{
        "date": "2026-09-08",
        "label": "Legacy Fund Exit",
        "category": "Tax_Gain",
        "amount_usd": 50000.0,
        "detail": "Exit mutual fund",
    }]
    snap_anom = pd.DataFrame([{
        "Date": "2026-12-15",
        "Type": "DATA_DROP",
        "Severity": "HIGH",
        "Detail": "401k drop",
    }])
    tl = ta.build_annual_timeline_events(milestones,
                                         snapshot_anomalies=snap_anom)
    self.assertEqual(len(tl), 2)
    self.assertEqual(tl.iloc[0]["Date"], "2026-09-08")
    self.assertEqual(tl.iloc[1]["Category"], "Anomaly")


if __name__ == "__main__":
  unittest.main()
