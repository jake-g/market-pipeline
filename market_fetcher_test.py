import datetime
import logging
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock
from unittest.mock import patch

import pandas as pd

import config
from market_fetcher import MarketFetcher
from shipping_fetcher import ShippingFetcher
from shipping_fetcher import TariffFetcher


class TestMarketFetcherIntegration(unittest.TestCase):
  """
    Unified test suite for MarketFetcher.
    Covers:
    - Pipeline Integration (Fetching Prices, Backfill)
    - Structure Verification (TSV formats, folders)
    - Schema Generation & Audit
    """

  def setUp(self):
    # Configure logging to show actual output during tests if needed, or suppress
    logging.basicConfig(level=logging.ERROR)

    self.test_dir = Path(".test_data")
    self.cache_dir = Path(".test_cache")
    # Clean up start
    if self.test_dir.exists():
      shutil.rmtree(self.test_dir)
    if self.cache_dir.exists():
      shutil.rmtree(self.cache_dir)

    self.fetcher = MarketFetcher(data_dir=str(self.test_dir),
                                 cache_dir=str(self.cache_dir))
    self.ticker = "AAPL"

    # Ensure ticker dir exists for manual setup tests
    self.ticker_dir = self.test_dir / "tickers" / self.ticker
    self.ticker_dir.mkdir(parents=True, exist_ok=True)

  def tearDown(self):
    # Clean up end
    if self.test_dir.exists():
      shutil.rmtree(self.test_dir)
    if self.cache_dir.exists():
      shutil.rmtree(self.cache_dir)
    # Remove generated reports
    for f in ["DATA_SCHEMA.md", "DATA_STATS.md"]:
      if os.path.exists(f):
        os.remove(f)


class TestMarketFetcherDataIO(unittest.TestCase):

  def setUp(self):
    logging.basicConfig(level=logging.ERROR)
    self.test_dir = Path(".test_data")
    self.cache_dir = Path(".test_cache")
    self.ticker = "AAPL"
    self.ticker_dir = self.test_dir / "tickers" / self.ticker
    self.ticker_dir.mkdir(parents=True, exist_ok=True)
    self.fetcher = MarketFetcher(data_dir=str(self.test_dir),
                                 cache_dir=str(self.cache_dir))

  def tearDown(self):
    if self.test_dir.exists():
      shutil.rmtree(self.test_dir)
    if self.cache_dir.exists():
      shutil.rmtree(self.cache_dir)

  def test_deduplication_and_update(self):
    # print("\n🧪 Testing TSV Deduplication & Append...")
    news_tsv = self.ticker_dir / "news.tsv"

    # 1. create initial file
    df1 = pd.DataFrame([{
        'Date': '2024-01-01',
        'Source': 'Test',
        'Headline': 'Old News',
        'Sentiment': 0.0,
        'URL': 'http://test.com/1',
        'Summary': 'Old'
    }])
    df1.to_csv(news_tsv, sep='\t', index=False)

    # 2. Append Duplicate + New
    new_items = [
        {
            'date_str': '2024-01-01',
            'source': 'Test',
            'title': 'Old News Updated',
            'link': 'http://test.com/1',
            'sentiment': 0.1,
            'summary': 'Updated'
        },  # Duplicate URL
        {
            'date_str': '2024-01-02',
            'source': 'Test',
            'title': 'New News',
            'link': 'http://test.com/2',
            'sentiment': 0.5,
            'summary': 'New'
        }  # New
    ]

    self.fetcher._save_news_tsv(self.ticker, new_items)

    # 3. Verify
    df_final = pd.read_csv(news_tsv, sep='\t')
    self.assertEqual(len(df_final), 2, "Should have 2 items")

    # Check sort order (Newest First, then Highest Sentiment)
    # We expect 2024-01-02 (0.5) first
    # If we had same date, higher sentiment should be first.

    self.assertEqual(df_final.iloc[0]['Date'], '2024-01-02')
    self.assertEqual(df_final.iloc[1]['Date'], '2024-01-01')

  def test_news_sorting_sentiment(self):
    # Specific test for same-day sentiment sorting
    news_tsv = self.ticker_dir / "news.tsv"

    test_cases = [
        ("Sorted Mixed", [
            {
                'date': '2024-01-01',
                'source': 'A',
                'title': 'Bad',
                'sentiment': -0.5,
                'link': '1',
                'summary': ''
            },
            {
                'date': '2024-01-01',
                'source': 'B',
                'title': 'Good',
                'sentiment': 0.9,
                'link': '2',
                'summary': ''
            },
            {
                'date': '2024-01-01',
                'source': 'C',
                'title': 'Neutral',
                'sentiment': 0.0,
                'link': '3',
                'summary': ''
            },
        ], [0.9, 0.0, -0.5]),
        ("All Same", [
            {
                'date': '2024-01-01',
                'source': 'A',
                'title': 'A',
                'sentiment': 0.5,
                'link': '1',
                'summary': ''
            },
            {
                'date': '2024-01-01',
                'source': 'B',
                'title': 'B',
                'sentiment': 0.5,
                'link': '2',
                'summary': ''
            },
        ], [0.5, 0.5]),
    ]

    for name, items, expected_sentiments in test_cases:
      with self.subTest(name=name):
        # Clear previous file
        if news_tsv.exists():
          news_tsv.unlink()

        self.fetcher._save_news_tsv(self.ticker, items)
        df = pd.read_csv(news_tsv, sep='\t')

        self.assertEqual(len(df), len(expected_sentiments))
        for i, exp in enumerate(expected_sentiments):
          self.assertAlmostEqual(df.iloc[i]['Sentiment'], exp)

  def test_fuzzy_deduplicate_quality(self):
    """Test that fuzzy deduplication keeps the higher quality item and penalizes Google."""
    data = {
        'Date': ['2023-01-01', '2023-01-01', '2023-01-01'],
        'Headline': [
            'Market is crashing hard', 'Market is crashing hard today',
            'Market is crashing hard now'
        ],
        'Sentiment': [0.0, 0.5, 0.5],
        'Summary': [
            'Short summary', 'This is a much longer summary with more details',
            'Even more detail here'
        ],
        'Source': ['Blog', 'AlphaVantage',
                   'Google News'],  # Google News should be heavily penalized
        'URL': ['http://a.com', 'http://b.com', 'http://c.com']
    }
    df = pd.DataFrame(data)

    # Run dedup
    deduped = self.fetcher._fuzzy_deduplicate(df, threshold=0.8)

    # Should keep the second one (index 1) because it has Sentiment, longer summary, better source
    # Google News (index 2) should be dropped despite having sentiment and summary
    self.assertEqual(len(deduped), 1)
    self.assertEqual(deduped.iloc[0]['URL'], 'http://b.com')
    self.assertEqual(deduped.iloc[0]['Source'], 'AlphaVantage')

  def test_ticker_naming_preservation(self):
    # Verify ^ and = are kept
    test_tickers = ["^GSPC", "CL=F", "EURUSD=X", "BTC-USD"]
    for ticker in test_tickers:
      with self.subTest(ticker=ticker):
        path = self.fetcher.get_ticker_path(ticker)
        self.assertEqual(path.name, ticker,
                         f"Expected {ticker}, got {path.name}")

  def test_full_pipeline_structure(self):
    # print("\n🧪 Testing Full Pipeline Structure...")

    # 1. Update Prices
    self.fetcher.update_prices([self.ticker], start_date="2024-01-01")
    self.assertTrue((self.ticker_dir / "prices.tsv").exists())

    # 2. Backfill (Skipped - logic moved/removed)
    # self.fetcher.backfill_benzinga_history(...)
    # We manually verify if it creates a file if data found.

    # 3. Mock News for Audit Verification if empty
    news_tsv = self.ticker_dir / "news.tsv"
    if not news_tsv.exists():
      df = pd.DataFrame([{
          'Date': '2024-01-01',
          'Source': 'Mock',
          'Headline': 'Mock',
          'Sentiment': 0.0,
          'URL': 'http://mock',
          'Summary': 'Mock'
      }])
      df.to_csv(news_tsv, sep='\t', index=False)

    # 4. Generate & Audit
    self.fetcher.generate_data_schema()
    self.fetcher.generate_data_stats()

    # Verify Reports
    self.assertTrue(os.path.exists(self.test_dir / "SCHEMA.md"))
    self.assertTrue(os.path.exists(self.test_dir / "STATS.md"))

    with open(self.test_dir / "SCHEMA.md") as f:
      content = f.read()
      self.assertIn("news.tsv", content)
      self.assertIn("Summary", content)

    with open(self.test_dir / "STATS.md") as f:
      content = f.read()
      self.assertIn(self.ticker, content)
      self.assertIn("Global Metrics", content)

  def test_topic_folder_structure(self):
    # print("\n🧪 Testing Topic Folder Structure...")
    topic = "AI"
    topic_dir = self.test_dir / "topics" / topic
    topic_dir.mkdir(parents=True, exist_ok=True)
    (topic_dir / "news.tsv").touch()  # Empty is fine directly or with headers

    # Just check if audit picks it up (it might error on empty TSV but handled gracefully?)
    # Let's write headers to be safe
    with open(topic_dir / "news.tsv", 'w') as f:
      f.write("Date\tSource\tHeadline\tSentiment\tURL\tSummary\n")

    self.fetcher.generate_data_stats()
    with open(self.test_dir / "STATS.md") as f:
      content = f.read()
      self.assertIn("AI", content)

  @patch("market_fetcher.Downloader")
  def test_insider_trading(self, mock_downloader_cls):
    # Setup mock
    mock_dl = mock_downloader_cls.return_value
    mock_dl.get.return_value = None  # create_mock_filings would be better but simple pass is enough to test flow

    # We need to mock the file system part effectively or just test that interactions happen
    # Since logic depends on downloaded files, we might need to fake the file existence
    # or just trust the mock is called correctly.
    # Let's just verify it calls downloader.get

    self.fetcher.update_insider_trading([self.ticker])

    # Verify it tried to parse/download
    # Since we didn't create fake files, it won't produce output, but shouldn't crash
    mock_dl.get.assert_called()

  def test_insider_trading_cached(self):
    # Verify downloader is NOT called if cached
    cache_key = f"insider_meta_{self.ticker}"
    self.fetcher._save_cache(cache_key, True)

    with patch("market_fetcher.Downloader") as mock_dl_cls:
      self.fetcher.update_insider_trading([self.ticker])
      mock_dl_cls.assert_not_called()


class TestMarketFetcherExtraction(unittest.TestCase):  # pylint: disable=too-many-public-methods

  def setUp(self):
    logging.basicConfig(level=logging.ERROR)
    self.test_dir = Path(".test_data")
    self.cache_dir = Path(".test_cache")
    self.ticker = "AAPL"
    self.ticker_dir = self.test_dir / "tickers" / self.ticker
    self.ticker_dir.mkdir(parents=True, exist_ok=True)
    self.fetcher = MarketFetcher(data_dir=str(self.test_dir),
                                 cache_dir=str(self.cache_dir))

  def tearDown(self):
    if self.test_dir.exists():
      shutil.rmtree(self.test_dir)
    if self.cache_dir.exists():
      shutil.rmtree(self.cache_dir)

  @patch("market_fetcher.cffi_requests.get")
  def test_fetch_article_text(self, mock_get):
    import asyncio

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.content = b"<html><body><header>Bad</header><p>This is paragraph 1 with enough length to be collected.</p><p>This is paragraph 2 also with enough length to be collected.</p></body></html>"
    mock_get.return_value = mock_response

    result = asyncio.run(
        MarketFetcher.fetch_article_text("https://news.google.com/rss/fake"))

    self.assertIsNotNone(result)
    self.assertIn("This is paragraph 1", result)
    self.assertIn("This is paragraph 2", result)
    self.assertNotIn("Bad", result)

  @patch("market_fetcher.requests.get")
  def test_alphavantage_sentiment(self, mock_get):
    # Mock Response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "feed": [{
            "time_published": "20240101T000000",
            "title": "Mock AV News",
            "url": "http://av.mock",
            "overall_sentiment_score": 0.5,
            "summary": "Mock Summary"
        }]
    }
    mock_get.return_value = mock_response

    # Run
    # Run
    items = self.fetcher._fetch_alphavantage_news([self.ticker])

    # Verify
    self.assertEqual(len(items), 1)
    self.assertEqual(items[0]['title'], "Mock AV News")
    self.assertEqual(items[0]['sentiment'], 0.5)

  @patch("market_fetcher.yf.download")
  def test_update_prices(self, mock_download):
    # Setup
    mock_df = pd.DataFrame(
        {
            'Open': [150.0],
            'High': [155.0],
            'Low': [149.0],
            'Close': [152.0],
            'Volume': [1000]
        },
        index=pd.to_datetime(['2024-01-01']))
    mock_download.return_value = mock_df

    # Run
    self.fetcher.update_prices([self.ticker])

    # Verify
    files = list(self.ticker_dir.glob("prices.tsv"))
    self.assertEqual(len(files), 1)
    df = pd.read_csv(files[0], sep='\t', index_col=0)
    self.assertIn('Close', df.columns)
    self.assertEqual(df.index[0], '2024-01-01')

  @patch("market_fetcher.yf.download")
  def test_update_prices_nan_adj_close_falls_back_to_close(self, mock_download):
    """Yahoo returns NaN 'Adj Close' for the live session; keep raw Close."""
    mock_download.return_value = pd.DataFrame(
        {
            'Open': [150.0, 151.0],
            'High': [155.0, 156.0],
            'Low': [149.0, 150.0],
            'Close': [152.0, 153.0],
            'Adj Close': [151.5, float('nan')],
            'Volume': [1000, 900]
        },
        index=pd.to_datetime(['2024-01-01', '2024-01-02']))

    self.fetcher.update_prices([self.ticker])

    df = pd.read_csv(self.ticker_dir / "prices.tsv", sep='\t', index_col=0)
    self.assertEqual(len(df), 2)
    self.assertFalse(df['Close'].isna().any())
    self.assertAlmostEqual(df.loc['2024-01-01', 'Close'], 151.5)
    self.assertAlmostEqual(df.loc['2024-01-02', 'Close'], 153.0)

  @patch("market_fetcher.yf.download")
  def test_update_prices_refetches_row_with_empty_close(self, mock_download):
    """A persisted partial row (empty Close) must be re-fetched, not frozen."""
    today = pd.Timestamp.now().normalize()
    stale_day = today - pd.Timedelta(days=1)
    good_day = today - pd.Timedelta(days=4)
    prices_file = self.ticker_dir / "prices.tsv"
    pd.DataFrame(
        {
            'Open': [100.0, 101.0],
            'High': [101.0, 102.0],
            'Low': [99.0, 100.0],
            'Close': [100.5, float('nan')],
            'Volume': [10, 20]
        },
        index=pd.DatetimeIndex([good_day, stale_day],
                               name='Date')).to_csv(prices_file, sep='\t')
    mock_download.return_value = pd.DataFrame(
        {
            'Open': [101.0],
            'High': [102.0],
            'Low': [100.0],
            'Close': [101.5],
            'Adj Close': [101.5],
            'Volume': [20]
        },
        index=pd.DatetimeIndex([stale_day]))

    # start_date == first existing row so we hit the incremental branch.
    self.fetcher.update_prices([self.ticker],
                               start_date=good_day.strftime('%Y-%m-%d'))

    # Without the fix, existing_max == yesterday => no download at all.
    mock_download.assert_called_once()
    df = pd.read_csv(prices_file, sep='\t', index_col=0, parse_dates=True)
    self.assertFalse(df['Close'].isna().any())
    self.assertAlmostEqual(df.loc[stale_day, 'Close'], 101.5)

  @patch("market_fetcher.yf.download")
  def test_update_prices_fetches_today_when_yesterday_exists(
      self, mock_download):
    """Having yesterday's valid close must NOT skip fetching today's session."""
    # Pick a crypto ticker (-USD) so the test is deterministic 7 days/week.
    crypto = "BTC-USD"
    crypto_dir = self.test_dir / "tickers" / crypto
    crypto_dir.mkdir(parents=True, exist_ok=True)
    today = pd.Timestamp.now().normalize()
    yesterday = today - pd.Timedelta(days=1)
    first_day = today - pd.Timedelta(days=5)
    prices_file = crypto_dir / "prices.tsv"
    pd.DataFrame(
        {
            'Open': [90.0, 95.0],
            'High': [92.0, 96.0],
            'Low': [89.0, 94.0],
            'Close': [91.0, 95.5],
            'Volume': [100, 120]
        },
        index=pd.DatetimeIndex([first_day, yesterday],
                               name='Date')).to_csv(prices_file, sep='\t')
    mock_download.return_value = pd.DataFrame(
        {
            'Open': [95.0, 96.0],
            'High': [96.0, 99.0],
            'Low': [94.0, 95.5],
            'Close': [95.5, 98.25],
            'Adj Close': [95.5, 98.25],
            'Volume': [120, 150]
        },
        index=pd.DatetimeIndex([yesterday, today]))

    self.fetcher.update_prices([crypto],
                               start_date=first_day.strftime('%Y-%m-%d'))

    mock_download.assert_called_once()
    df = pd.read_csv(prices_file, sep='\t', index_col=0, parse_dates=True)
    self.assertIn(today, df.index)
    self.assertAlmostEqual(df.loc[today, 'Close'], 98.25)

  @patch("market_fetcher.yf.download")
  def test_update_prices_skips_full_refetch_on_holiday_default_start(
      self, mock_download):
    """Existing data starting 2018-01-02 must NOT trigger 8-yr refetch."""
    crypto = "ETH-USD"
    crypto_dir = self.test_dir / "tickers" / crypto
    crypto_dir.mkdir(parents=True, exist_ok=True)
    today = pd.Timestamp.now().normalize()
    yesterday = today - pd.Timedelta(days=1)
    prices_file = crypto_dir / "prices.tsv"
    pd.DataFrame(
        {
            'Open': [100.0, 200.0],
            'High': [105.0, 205.0],
            'Low': [95.0, 195.0],
            'Close': [102.0, 202.0],
            'Volume': [100, 200],
        },
        index=pd.DatetimeIndex([pd.Timestamp('2018-01-02'), yesterday],
                               name='Date')).to_csv(prices_file, sep='\t')
    mock_download.return_value = pd.DataFrame(
        {
            'Open': [200.0, 203.0],
            'High': [205.0, 210.0],
            'Low': [195.0, 199.0],
            'Close': [202.0, 208.0],
            'Adj Close': [202.0, 208.0],
            'Volume': [200, 250],
        },
        index=pd.DatetimeIndex([yesterday, today]))

    self.fetcher.update_prices([crypto], start_date="2018-01-01")

    mock_download.assert_called_once()
    _, kwargs = mock_download.call_args
    self.assertEqual(kwargs['start'], yesterday.strftime('%Y-%m-%d'))

  @patch("market_fetcher.yf.download")
  def test_update_prices_refreshes_full_history_on_split(self, mock_download):
    """A >=15% retroactive adjustment on the anchor bar triggers full reload."""
    crypto = "SOL-USD"
    crypto_dir = self.test_dir / "tickers" / crypto
    crypto_dir.mkdir(parents=True, exist_ok=True)
    today = pd.Timestamp.now().normalize()
    yesterday = today - pd.Timedelta(days=1)
    prices_file = crypto_dir / "prices.tsv"
    pd.DataFrame(
        {
            'Open': [200.0, 210.0],
            'High': [205.0, 215.0],
            'Low': [195.0, 205.0],
            'Close': [200.0, 210.0],
            'Volume': [100, 100],
        },
        index=pd.DatetimeIndex([pd.Timestamp('2020-01-02'), yesterday],
                               name='Date')).to_csv(prices_file, sep='\t')
    inc_df = pd.DataFrame(
        {
            'Open': [105.0, 106.0],
            'High': [107.0, 108.0],
            'Low': [104.0, 105.0],
            'Close': [105.0, 107.0],
            'Adj Close': [105.0, 107.0],
            'Volume': [200, 200],
        },
        index=pd.DatetimeIndex([yesterday, today]))
    full_df = pd.DataFrame(
        {
            'Open': [100.0, 105.0, 106.0],
            'High': [102.5, 107.0, 108.0],
            'Low': [97.5, 104.0, 105.0],
            'Close': [100.0, 105.0, 107.0],
            'Adj Close': [100.0, 105.0, 107.0],
            'Volume': [200, 200, 200],
        },
        index=pd.DatetimeIndex([pd.Timestamp('2020-01-02'), yesterday, today]))
    mock_download.side_effect = [inc_df, full_df]

    self.fetcher.update_prices([crypto], start_date="2018-01-01")

    self.assertEqual(mock_download.call_count, 2)
    df = pd.read_csv(prices_file, sep='\t', index_col=0, parse_dates=True)
    self.assertAlmostEqual(df.loc[pd.Timestamp('2020-01-02'), 'Close'], 100.0)

  @patch("market_fetcher.yf.Ticker")
  def test_update_fundamentals(self, mock_ticker_cls):
    # Setup
    mock_ticker = mock_ticker_cls.return_value
    mock_ticker.info = {
        "pegRatio": 1.5,
        "forwardPE": 20,
        "earningsGrowth": 0.15,
        "sector": "Technology",
        "trailingEps": 5.0,
        "currentPrice": 150.0
    }
    mock_ticker.get_earnings_dates.return_value = pd.DataFrame(
        {
            "EPS Estimate": [1.0],
            "Reported EPS": [1.1]
        },
        index=pd.to_datetime(['2024-01-01']))

    # Provide 10 quarters of increasing EPS to generate positive growth
    dates = pd.date_range(end='2024-01-01', periods=10, freq='D')
    eps_vals = [1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8,
                1.9]  # Reverse order (newest to oldest index)
    mock_ticker.quarterly_financials = pd.DataFrame(
        {
            "Basic EPS": eps_vals[::-1]
        }, index=pd.Index(dates[::-1], name='Date')).T

    mock_ticker.quarterly_cashflow = pd.DataFrame(
        {"Capital Expenditures": [-1000]}, index=pd.to_datetime(['2024-01-01']))

    # Run
    self.fetcher.update_fundamentals([self.ticker])

    # Verify
    self.assertTrue((self.ticker_dir / "fundamentals.tsv").exists())
    self.assertTrue((self.ticker_dir / "earnings.tsv").exists())
    # Financials are now handled by update_financials, so we don't expect it here
    # self.assertTrue((self.ticker_dir / "financials_quarterly.tsv").exists())

    # Check content
    with open(self.ticker_dir / "fundamentals.tsv") as f:
      content = f.read()
      self.assertIn("pegRatio", content)
      self.assertIn("graham_intrinsic_value", content)
      self.assertIn("discount_to_intrinsic_value", content)

  @patch("market_fetcher.yf.Ticker")
  def test_update_fundamentals_skips_etf_earnings(self, mock_ticker_cls):
    """Verify ETFs and SKIP_EARNINGS tickers do not call get_earnings_dates."""
    mock_ticker = mock_ticker_cls.return_value
    mock_ticker.info = {"quoteType": "ETF", "previousClose": 25.0}

    self.fetcher.update_fundamentals(["DRAM"])

    mock_ticker.get_earnings_dates.assert_not_called()
    self.assertTrue(
        (self.test_dir / "tickers" / "DRAM" / "fundamentals.tsv").exists())
    self.assertFalse(
        (self.test_dir / "tickers" / "DRAM" / "earnings.tsv").exists())

  @patch("market_fetcher.yf.Ticker")
  def test_update_financials(self, mock_ticker_cls):
    # Setup
    mock_ticker = mock_ticker_cls.return_value

    # Mock Yahoo Data (Metrics x Date) - needs transposition
    dates = pd.to_datetime(['2024-01-01', '2023-10-01'])
    mock_fin = pd.DataFrame({
        dates[0]: [100.0, 50.0],
        dates[1]: [90.0, 45.0]
    },
                            index=["Total Revenue", "Net Income"])

    mock_ticker.quarterly_financials = mock_fin
    mock_ticker.quarterly_balance_sheet = pd.DataFrame()
    mock_ticker.quarterly_cashflow = pd.DataFrame(
    )  # Empty to test partial data

    # Run
    self.fetcher.update_financials([self.ticker], include_alphavantage=False)

    # Verify
    fin_file = self.ticker_dir / "financials_quarterly.tsv"
    self.assertTrue(fin_file.exists())

    df = pd.read_csv(fin_file, sep='\t', index_col=0)
    # Check Transposition: Index should be Date, Columns should be Metrics
    self.assertIn("Total Revenue", df.columns)
    self.assertIn("2024-01-01", df.index)
    self.assertEqual(df.loc["2024-01-01", "Total Revenue"], 100.0)

  def test_update_macro(self):
    # Mock FRED response
    mock_df = pd.DataFrame({"CPIAUCSL": [300.0]},
                           index=pd.to_datetime(['2024-01-01']))

    # Patch read_csv ONLY for the fetcher call
    with patch("market_fetcher.pd.read_csv", return_value=mock_df):
      # Patch config to avoid loop
      with patch("market_fetcher.FRED_SERIES", {"CPI": "CPIAUCSL"}):
        self.fetcher.update_macro()

    # Verify (read_csv is real here)
    macro_file = self.test_dir / "macro" / "economic_indicators.tsv"
    self.assertTrue(macro_file.exists())
    df = pd.read_csv(macro_file, sep='\t', index_col=0)
    self.assertIn("CPI", df.columns)

  def test_update_macro_drops_future_projection_rows(self):
    """FRED projections (e.g. POP) must not create future rows for all."""
    future = (pd.Timestamp.today().normalize() +
              pd.Timedelta(days=60)).strftime('%Y-%m-%d')
    mock_df = pd.DataFrame({"POPTHM": [340000.0, 341000.0]},
                           index=pd.to_datetime(['2024-01-01', future]))
    with patch("market_fetcher.pd.read_csv", return_value=mock_df):
      with patch("market_fetcher.FRED_SERIES", {"US_POPULATION": "POPTHM"}):
        self.fetcher.update_macro()
    macro_file = self.test_dir / "macro" / "economic_indicators.tsv"
    df = pd.read_csv(macro_file, sep='\t', index_col=0, parse_dates=True)
    self.assertLessEqual(df.index.max(), pd.Timestamp.today().normalize())

  def test_update_macro_stores_sparse_observations(self):
    """economic_indicators.tsv stores native sparse dates without ffill."""
    cpi_df = pd.DataFrame({"CPIAUCSL": [300.0, 301.0]},
                          index=pd.to_datetime(['2024-01-01', '2024-02-01']))
    rate_df = pd.DataFrame({"DGS10": [4.1, 4.2, 4.3]},
                           index=pd.to_datetime(
                               ['2024-01-01', '2024-01-15', '2024-02-01']))
    with patch("market_fetcher.fetch_fred_series",
               side_effect=[cpi_df, rate_df]):
      with patch("market_fetcher.FRED_SERIES", {
          "CPI": "CPIAUCSL",
          "US10Y": "DGS10",
      }):
        self.fetcher.update_macro()

    macro_file = self.test_dir / "macro" / "economic_indicators.tsv"
    df = pd.read_csv(macro_file, sep='\t', index_col=0, parse_dates=True)
    self.assertTrue(pd.isna(df.loc[pd.Timestamp('2024-01-15'), "CPI"]))
    self.assertAlmostEqual(df.loc[pd.Timestamp('2024-01-15'), "US10Y"], 4.2)

  def test_update_news_sentiment_overwrites_existing_date(self):
    """Intraday news updates must overwrite existing sentiment/volume."""
    sent_file = self.ticker_dir / "news_sentiment.tsv"
    existing = pd.DataFrame({
        "Date": ["2026-10-01", "2026-10-12"],
        "Sentiment_Daily": [0.5000, 0.1000],
        "News_Volume": [2, 1]
    })
    existing.to_csv(sent_file, sep='\t', index=False)

    news_file = self.ticker_dir / "news.tsv"
    new_news = pd.DataFrame({
        "Date": ["2026-10-12", "2026-10-12"],
        "Sentiment": [0.8000, 1.0000],
        "Title": ["Story 1", "Story 2"]
    })
    new_news.to_csv(news_file, sep='\t', index=False)

    self.fetcher.update_daily_sentiment([self.ticker])

    res = pd.read_csv(sent_file, sep='\t', index_col='Date')
    # 2026-10-12 should be updated to mean 0.9000 and count 2
    self.assertAlmostEqual(res.loc["2026-10-12", "Sentiment_Daily"],
                           0.9000,
                           places=3)
    self.assertEqual(int(res.loc["2026-10-12", "News_Volume"]), 2)
    # Historical date preserved
    self.assertAlmostEqual(res.loc["2026-10-01", "Sentiment_Daily"],
                           0.5000,
                           places=3)
    self.assertEqual(int(res.loc["2026-10-01", "News_Volume"]), 2)

  def test_generate_data_stats_macro_date_range_not_question_marks(self):
    """STATS.md macro section must report real date ranges, not '?'."""
    macro_dir = self.test_dir / "macro"
    macro_dir.mkdir(parents=True, exist_ok=True)
    macro_file = macro_dir / "economic_indicators.tsv"
    df = pd.DataFrame({
        "DATE": ["2024-01-01", "2024-02-01", "2024-03-01"],
        "CPI": [308.5, 310.2, 312.1]
    })
    df.to_csv(macro_file, sep='\t', index=False)

    self.fetcher.generate_data_stats()

    stats_file = self.test_dir / "STATS.md"
    self.assertTrue(stats_file.exists())
    content = stats_file.read_text()
    self.assertIn("## 4. Macro Data", content)
    # DATE should not be listed as an indicator
    self.assertNotIn("| DATE |", content)
    # CPI should have real start and end dates
    self.assertIn("| CPI | 3 | 2024-01-01 | 2024-03-01 |", content)
    self.assertNotIn("| CPI | 3 | ? | ? |", content)

  @patch("market_fetcher.requests.get")
  def test_alphavantage_sentiment_missing_date(self, mock_get):
    # Mock Response with one valid and one invalid date
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "feed": [
            {
                "time_published": "20240101T000000",
                "title": "Valid News",
                "url": "http://av.mock/1",
                "overall_sentiment_score": 0.5,
                "summary": "Valid Summary"
            },
            {
                "time_published": "",  # Invalid
                "title": "Invalid News",
                "url": "http://av.mock/2",
                "overall_sentiment_score": -0.5,
                "summary": "Invalid Summary"
            }
        ]
    }
    mock_get.return_value = mock_response

    # Run
    # Run
    items = self.fetcher._fetch_alphavantage_news([self.ticker])

    # Verify
    # Should only have 1 item
    self.assertEqual(len(items), 1)
    self.assertEqual(items[0]['title'], "Valid News")

    # Ensure invalid one is gone
    invalid = [i for i in items if i['title'] == "Invalid News"]
    self.assertFalse(
        invalid, "Invalid news item with missing date should be filtered out")

  def test_alphavantage_date_parsing(self):
    """Basic test for AlphaVantage date parsing with various formats."""
    test_cases = [
        ("Standard", "20260219T143000", "2026-02-19"),
        ("No Time", "20260219T000000", "2026-02-19"),
        ("Old Year", "20200101T120000", "2020-01-01"),
    ]

    for name, input_date, expected_date_str in test_cases:
      with self.subTest(name=name):
        with patch("market_fetcher.requests.get") as mock_get:
          mock_response = MagicMock()
          mock_response.status_code = 200
          mock_response.json.return_value = {
              "feed": [{
                  "time_published": input_date,
                  "title": "AV News",
                  "url": "http://av.com",
                  "overall_sentiment_score": 0.5,
                  "source": "AlphaVantage"
              }]
          }
          mock_get.return_value = mock_response

          # Use unique ticker per subTest to ensure cache safety
          test_ticker = f"AV_DATE_{name.replace(' ', '_')}"
          (self.test_dir / "tickers" / test_ticker).mkdir(parents=True,
                                                          exist_ok=True)

          items = self.fetcher._fetch_alphavantage_news([test_ticker])

          self.assertTrue(len(items) > 0)
          self.assertEqual(items[0]['date_str'], expected_date_str)

  @patch("market_fetcher.requests.get")
  @patch("market_fetcher.yf.Ticker")
  def test_update_fundamentals_with_av_refined(self, mock_ticker_cls, mock_get):
    # Setup Yahoo
    mock_ticker = mock_ticker_cls.return_value
    mock_ticker.info = {"pegRatio": 1.5, "trailingPE": 20.0}

    # Setup AV
    self.fetcher._av_keys = ["DUMMY_KEY"]
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "Symbol": self.ticker,
        "MarketCapitalization": "1000000",
        "PERatio": "25.0",  # Divergent (25 vs 20)
        "PEGRatio": "1.2",  # Divergent (1.2 vs 1.5)
        "ForwardPE": "18.0"  # New field
    }
    mock_get.return_value = mock_response

    # Run with AV enabled
    # We no longer expect a divergence warning here.
    self.fetcher.update_fundamentals([self.ticker], include_alphavantage=True)

    # Verify File Content
    fund_file = self.ticker_dir / "fundamentals.tsv"
    self.assertTrue(fund_file.exists())

    with open(fund_file) as f:
      content = f.read()
      # Yahoo values should be preserved
      self.assertIn("pegRatio\t1.5", content)
      self.assertIn("trailingPE\t20.0", content)

      # AV value added WITHOUT prefix
      self.assertIn("forwardPE\t18.0", content)

      # Ensure NO AV_ prefix
      self.assertNotIn("AV_forwardPE", content)

  @patch("market_fetcher.requests.get")
  def test_fetch_historical_news_premium(self, mock_get):
    self.fetcher._av_keys = ["DUMMY_KEY"]
    # Mock AV Response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "feed": [{
            "time_published": "20200101T000000",
            "title": "Old News",
            "url": "http://old.news",
            "overall_sentiment_score": 0.5,
            "summary": "Summary"
        }]
    }
    mock_get.return_value = mock_response

    # Test Disabled
    count = self.fetcher.fetch_historical_news_premium(
        self.ticker,
        datetime.date(2020, 1, 1),
        datetime.date(2020, 1, 7),
        include_alphavantage=False)
    self.assertEqual(count, 0)

    # Test Enabled - Use a dedicated ticker to avoid cache issues
    hist_ticker = "HIST_TEST"
    (self.test_dir / "tickers" / hist_ticker).mkdir(parents=True, exist_ok=True)

    count = self.fetcher.fetch_historical_news_premium(
        hist_ticker,
        datetime.date(2020, 1, 1),
        datetime.date(2020, 1, 7),
        include_alphavantage=True)
    self.assertEqual(count, 1)

    # Verify File
    news_file = self.test_dir / "tickers" / hist_ticker / "news.tsv"
    self.assertTrue(news_file.exists())
    with open(news_file) as f:
      content = f.read()
      self.assertIn("(AV-Hist)", content)

  @patch("market_fetcher.MarketFetcher._load_cache")
  @patch("market_fetcher.requests.get")
  def test_fetch_historical_news_premium_cached(self, mock_get,
                                                mock_load_cache):
    self.fetcher._av_keys = ["DUMMY_KEY"]
    # Setup Cache Hit
    mock_load_cache.return_value = {
        "feed": [{
            "time_published": "20200101T000000",
            "title": "Cached News",
            "url": "http://cached.news",
            "overall_sentiment_score": 0.9,
            "summary": "Cached"
        }]
    }

    # Run
    hist_ticker = "HIST_CACHE_TEST"
    (self.test_dir / "tickers" / hist_ticker).mkdir(parents=True, exist_ok=True)

    count = self.fetcher.fetch_historical_news_premium(
        hist_ticker,
        datetime.date(2020, 1, 1),
        datetime.date(2020, 1, 7),
        include_alphavantage=True)

    # Verify
    self.assertEqual(count, 1)
    mock_get.assert_not_called()  # Should NOT fetch if cached

  def test_caching_empty_data_and_expiry(self):
    """Test that missing data is cached as empty and expiration is honored."""
    test_ticker = "CACHE_EMPTY_TEST"
    (self.test_dir / "tickers" / test_ticker).mkdir(parents=True, exist_ok=True)

    cache_key = f"yf_quarterly_financials_{test_ticker}"

    # 1. First run: Mock Yahoo to fail, should cache empty DataFrame
    with patch("market_fetcher.yf.Ticker") as mock_ticker_cls:
      mock_ticker = mock_ticker_cls.return_value
      # Emulate missing data by throwing an exception
      type(mock_ticker).quarterly_financials = property(
          lambda self: getattr(self, "missing", None))

      self.fetcher.update_financials([test_ticker], include_alphavantage=False)

      # Verify empty DataFrame is cached
      data = self.fetcher._load_cache(cache_key)
      self.assertIsNotNone(data)
      self.assertTrue(data.empty)

    # 2. Second run: Mock Yahoo to return data, but cache shouldn't be expired yet
    with patch("market_fetcher.yf.Ticker") as mock_ticker_cls:
      mock_ticker_cls.side_effect = Exception(
          "Should not be called, cache hit expected")

      self.fetcher.update_financials([test_ticker], include_alphavantage=False)

      # Cache should still be the empty DataFrame
      data = self.fetcher._load_cache(cache_key)
      self.assertTrue(data.empty)

    # 3. Third run: Expire the cache manually
    import time
    cache_path = self.fetcher._get_cache_path(cache_key)
    # set modification time to old (expired)
    old_time = time.time() - 90000  # expire config.CACHE_EXPIRY_FUNDAMENTALS
    os.utime(cache_path, (old_time, old_time))

    # Now mock Yahoo to return real data
    with patch("market_fetcher.yf.Ticker") as mock_ticker_cls:
      mock_ticker = mock_ticker_cls.return_value
      mock_ticker.quarterly_financials = pd.DataFrame(
          {pd.to_datetime('2024-01-01'): [100.0]}, index=["Revenue"])
      mock_ticker.quarterly_balance_sheet = pd.DataFrame()
      mock_ticker.quarterly_cashflow = pd.DataFrame()

      self.fetcher.update_financials([test_ticker], include_alphavantage=False)

      # Verify the new data is fetched and cached
      data = self.fetcher._load_cache(cache_key)
      self.assertFalse(data.empty)
      self.assertEqual(data.loc["Revenue", pd.to_datetime('2024-01-01')], 100.0)


class TestShippingFetcher(unittest.TestCase):
  """
  Unified test suite for ShippingFetcher.
  Covers API mocking, joblib caching isolation, and Pandas dataframe outputs.
  """

  def setUp(self):
    logging.basicConfig(level=logging.ERROR)

    self.test_dir = Path(".test_shipping_data")
    self.cache_dir = Path(".test_shipping_cache")
    if self.test_dir.exists():
      shutil.rmtree(self.test_dir)
    if self.cache_dir.exists():
      shutil.rmtree(self.cache_dir)

    self.fetcher = ShippingFetcher(data_dir=str(self.test_dir),
                                   cache_dir=str(self.cache_dir))

  def tearDown(self):
    # Complete environmental cleanup
    if self.test_dir.exists():
      shutil.rmtree(self.test_dir)
    if self.cache_dir.exists():
      shutil.rmtree(self.cache_dir)

  @patch("shipping_fetcher.ShippingFetcher._stream_ais_data",
         new_callable=unittest.mock.AsyncMock)
  def test_fetch_chokepoint_vessels_with_key(self, mock_stream):
    """Ensure the API payload parses correctly via streaming when a key exists."""
    config.AISSTREAM_API_KEY = "test_mock_key"
    mock_msg1 = {
        "MessageType": "PositionReport",
        "MetaData": {
            "MMSI": 99,
            "latitude": 26.5,
            "longitude": 56.4,
            "ShipName": "Mock1"
        },
        "Message": {
            "PositionReport": {
                "Type": 80
            }
        }
    }
    mock_msg2 = {
        "MessageType": "PositionReport",
        "MetaData": {
            "MMSI": 100,
            "latitude": 26.6,
            "longitude": 56.5,
            "ShipName": "Mock2"
        },
        "Message": {
            "PositionReport": {
                "Type": 70
            }
        }
    }

    async def mock_stream_effect(*args, **kwargs):
      self.fetcher.latest_stream_cache = [mock_msg1, mock_msg2]
      return [mock_msg1, mock_msg2]

    mock_stream.side_effect = mock_stream_effect

    # Force cache miss
    res = self.fetcher.fetch_chokepoint_vessels("TestMux", {
        "min_lat": 26.2,
        "max_lat": 26.8,
        "min_lon": 56.1,
        "max_lon": 56.6
    })
    self.assertIsNotNone(res)
    self.assertEqual(len(res["data"]), 2)
    mock_stream.assert_called_once()

  def test_fetch_chokepoint_vessels_missing_key_mock(self):
    """Ensure pipelines don't collapse when the key is entirely missing, falling back to mock data."""
    config.AISSTREAM_API_KEY = None
    with patch.object(self.fetcher.logger, "warning"):
      res = self.fetcher.fetch_chokepoint_vessels("Panama", {
          "min_lat": 8.5,
          "max_lat": 9.5,
          "min_lon": -80.0,
          "max_lon": -79.0
      })

    self.assertIsNotNone(res)
    # Panama mock is only 1 entry out of the 3 in _stream_ais_data mock!
    self.assertEqual(len(res["data"]), 1)

  @patch("shipping_fetcher.ShippingFetcher._stream_ais_data",
         new_callable=unittest.mock.AsyncMock)
  def test_joblib_cache_hit_prevents_request(self, mock_stream):
    """Test that joblib caches short-circuit API calls."""
    config.AISSTREAM_API_KEY = "test_mock_key"

    async def mock_stream_effect(*args, **kwargs):
      self.fetcher.latest_stream_cache = []
      return []

    mock_stream.side_effect = mock_stream_effect

    # Fetch 1 - Network Call
    self.fetcher.fetch_chokepoint_vessels("Malacca", {"min_lat": 2})
    self.assertEqual(mock_stream.call_count, 1)

    # Fetch 2 - JobLib Cache Hit
    self.fetcher.fetch_chokepoint_vessels("Malacca", {"min_lat": 2})
    self.assertEqual(mock_stream.call_count, 1)  # Still 1!

  def test_calculate_congestion_index(self):
    """Verify congestion algorithms are scaling and capping properly."""
    # Standard scale
    val = self.fetcher.calculate_congestion_index({"data": [1, 2, 3]}, 1.5)
    self.assertEqual(val, 2.0)

    # Cap logic preventing massive 5.0+ anomalies
    val_cap = self.fetcher.calculate_congestion_index({"data": [1] * 20}, 1.0)
    self.assertEqual(val_cap, 5.0)

  def test_generate_daily_shipping_report(self):
    """PortWatch down + no AIS key: no rows written, warning logged."""
    config.AISSTREAM_API_KEY = None
    with patch.object(self.fetcher, "fetch_portwatch_metrics",
                      return_value=None), \
        patch.object(self.fetcher.logger, "warning") as mock_warn:
      self.fetcher.generate_daily_shipping_report()

    tsv_file = self.test_dir / "shipping" / "chokepoint_metrics.tsv"
    self.assertFalse(tsv_file.exists())
    msgs = [str(c.args[0]) for c in mock_warn.call_args_list]
    self.assertTrue(any("PortWatch chokepoints unavailable" in m for m in msgs))


class TestTariffFetcher(unittest.TestCase):

  def setUp(self):
    self.test_dir = Path(tempfile.mkdtemp(prefix=".test_tariff_"))
    self.data_dir = self.test_dir / "data"
    self.cache_dir = self.test_dir / "cache"

    # Save old API key
    self.old_api_key = config.FRED_API_KEY
    config.FRED_API_KEY = "dummy_key"

    self.fetcher = TariffFetcher(data_dir=str(self.data_dir),
                                 cache_dir=str(self.cache_dir))

  def tearDown(self):
    # Restore key
    config.FRED_API_KEY = self.old_api_key
    shutil.rmtree(self.test_dir, ignore_errors=True)

  @patch("shipping_fetcher.requests.get")
  def test_fetch_fred_series_success(self, mock_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "observations": [{
            "date": "2024-01-01",
            "value": "100.5"
        }, {
            "date": "2024-02-01",
            "value": "101.2"
        }]
    }
    mock_get.return_value = mock_response

    res = self.fetcher.fetch_fred_series("TEST_ID", start_date="2024-01-01")
    self.assertEqual(len(res), 2)
    self.assertEqual(res[0]["value"], 100.5)

  @patch("shipping_fetcher.requests.get")
  @patch("market_fetcher.fetch_fred_series", return_value=None)
  def test_fetch_fred_series_missing_key(self, mock_client_fetch, mock_get):
    config.FRED_API_KEY = None
    with patch.object(self.fetcher.logger, "warning"):
      res = self.fetcher.fetch_fred_series("TEST_ID")
    self.assertEqual(res, [])
    mock_get.assert_not_called()

  @patch("shipping_fetcher.requests.get")
  def test_generate_tariff_report(self, mock_get):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "observations": [{
            "date": "2024-01-01",
            "value": "100.5"
        }]
    }
    mock_get.return_value = mock_response

    self.fetcher.generate_tariff_report(backfill=True)
    # Verify macro
    out_file_macro = self.data_dir / "shipping" / "shipping_macro.tsv"
    self.assertTrue(out_file_macro.exists())

    df_macro = pd.read_csv(out_file_macro, sep='\t')
    self.assertIn("Date", df_macro.columns)
    self.assertIn("US Customs Duties (B235RC1Q027SBEA)",
                  df_macro["Name"].values)


if __name__ == "__main__":
  unittest.main()
