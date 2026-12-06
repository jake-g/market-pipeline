"""Unit tests for the NotebookLM client and its pruning logic."""

import asyncio
import datetime
import os
import shutil
import tempfile
import unittest
from unittest.mock import AsyncMock
from unittest.mock import MagicMock

from reports.notebooklm_client import looks_like_studio_stub
from reports.notebooklm_client import MarketNewsClient
from reports.notebooklm_client import matches_source_title
from reports.notebooklm_client import title_date
from reports.notebooklm_report import build_prompt_quant_brief


class MockSource:
  """A simple mock class for a NotebookLM source."""

  def __init__(self, source_id: str, title: str, created_at: str):
    self.id = source_id
    self.title = title
    self.created_at = created_at


class TestMarketNewsClientPruning(unittest.TestCase):
  """Tests the pruning and categorization logic in MarketNewsClient."""

  def setUp(self):
    self.client = MarketNewsClient(project_name="Test Project")
    self.client.notebook_id = "test-notebook-id"

    # Setup the mock API client structure
    self.mock_client_api = MagicMock()
    self.mock_sources_api = AsyncMock()
    self.mock_client_api.sources = self.mock_sources_api
    self.client.client = self.mock_client_api

  def test_prune_sources_under_threshold(self):
    """Verify that no sources are pruned if count is below threshold."""
    mock_sources = [
        MockSource("1", "2026-05-07 Daily Market Feed", "2026-05-07T09:00:00Z"),
        MockSource("2", "05_MONTHLY_REPORT.pdf", "2026-05-01T00:00:00Z"),
    ]
    self.mock_sources_api.list.return_value = mock_sources

    # Run the async prune method using asyncio
    asyncio.run(self.client._prune_sources_if_needed(threshold=5))

    # Assert no deletion was attempted
    self.mock_sources_api.delete.assert_not_called()

  def test_prune_sources_prioritization(self):
    """Verify daily and weekly sources are deleted first, keeping yearly/monthly."""
    # Create a mock pool of 7 sources
    mock_sources = [
        # Daily
        MockSource("d2", "2026-05-02 Daily Market Feed",
                   "2026-05-02T09:00:00Z"),
        MockSource("d1", "2026-05-01 Daily Market Feed",
                   "2026-05-01T09:00:00Z"),
        # Weekly
        MockSource("w1", "2026-05-01 to 2026-05-07 Market Synthesis",
                   "2026-05-07T18:00:00Z"),
        # Monthly (should be kept)
        MockSource("m1", "05_MONTHLY_REPORT.pdf", "2026-05-01T00:00:00Z"),
        # Yearly (should be kept)
        MockSource("y1", "2025_YEARLY_REPORT.pdf", "2025-12-31T23:59:59Z"),
        # Unknown
        MockSource("u2", "Another random source", "2026-05-04T12:00:00Z"),
        MockSource("u1", "Some random source", "2026-05-03T12:00:00Z"),
    ]
    self.mock_sources_api.list.return_value = mock_sources

    # We have 7 sources. If threshold = 5, we prune 7 - 5 + 2 = 4 sources.
    # Older unknown/custom sources (u1, u2) are retired first, followed by
    # oldest daily/weekly (d1, d2), while keeping m1 (monthly) and y1 (yearly).
    asyncio.run(self.client._prune_sources_if_needed(threshold=5))

    deleted_ids = list(self.mock_sources_api.delete_many.call_args.args[1])

    self.assertEqual(len(deleted_ids), 4)
    self.assertEqual(deleted_ids, ["u1", "u2", "d1", "d2"])
    self.assertNotIn("m1", deleted_ids)
    self.assertNotIn("y1", deleted_ids)

  def test_prune_uses_title_date_when_created_at_missing(self):
    """Server list order is newest-first and created_at is often None.

    Before the fix str(None) sorted everything equal and the NEWEST feeds
    were deleted first (seen live: 10-09, 10-08 pruned before 09-24).
    """
    mock_sources = [
        MockSource("new", "2026-10-09 Daily Market Feed", None),
        MockSource("mid", "2026-10-08 Daily Market Feed", None),
        MockSource("pdf", "10-07_DAILY_REPORT.pdf", None),
        MockSource("old", "2026-09-24 Daily Market Feed", None),
        MockSource("m1", "09_MONTHLY_REPORT.pdf", None),
    ]
    self.mock_sources_api.list.return_value = mock_sources

    # 5 sources, threshold 4 => prune 5-4+2 = 3 oldest dailies.
    asyncio.run(self.client._prune_sources_if_needed(threshold=4))

    deleted_ids = list(self.mock_sources_api.delete_many.call_args.args[1])
    self.assertEqual(deleted_ids, ["old", "pdf", "mid"])
    self.assertNotIn("new", deleted_ids)

  def test_prune_protects_core_living_reports(self):
    """Core Macro/Political/Shipping/Portfolio PDFs must never be pruned."""
    mock_sources = [
        MockSource("c1", "MACRO_REPORT.pdf", None),
        MockSource("c2", "PORTFOLIO_REPORT.pdf", None),
        MockSource("c3", "SHIPPING_REPORT.pdf", None),
        MockSource("c4", "POLITICAL_REPORT.pdf", None),
        MockSource("d1", "2026-09-24 Daily Market Feed", None),
        MockSource("u1", "July Custom Strategy.pdf", None),
    ]
    self.mock_sources_api.list.return_value = mock_sources

    asyncio.run(self.client._prune_sources_if_needed(threshold=5))
    deleted_ids = list(self.mock_sources_api.delete_many.call_args.args[1])
    self.assertEqual(deleted_ids, ["u1", "d1"])
    for cid in ("c1", "c2", "c3", "c4"):
      self.assertNotIn(cid, deleted_ids)


class TestStudioStubHandling(unittest.TestCase):
  """NotebookLM may answer with a Studio confirmation instead of the report."""

  STUB = ("The **Daily Market Intelligence Report for October 8, 2026** has "
          "been generated and published to your Studio panel.\n\nThis report "
          "examines Thursday's technology retrenchment...")
  GOOD = (
      "# Daily Market Intelligence Report\n\n## Top AI Thematic Insights\n" +
      ("* bullet with numbers +4.7% [1]\n" * 120) +
      "\n## References\n1. Headline - https://example.com\n")

  def test_detects_stub_and_accepts_report(self):
    self.assertTrue(looks_like_studio_stub(self.STUB))
    self.assertTrue(looks_like_studio_stub(""))
    self.assertFalse(looks_like_studio_stub(self.GOOD))
    self.assertFalse(
        looks_like_studio_stub(self.GOOD, required_markers=["## References"]))
    self.assertTrue(
        looks_like_studio_stub(self.GOOD.replace("## References", "## Refs"),
                               required_markers=["## References"]))

  def test_title_date(self):
    self.assertEqual(title_date("2026-10-08 Daily Market Feed"),
                     datetime.date(2026, 10, 8))
    self.assertEqual(title_date("2026-10-04 to 2026-10-10 Market Synthesis"),
                     datetime.date(2026, 10, 4))
    self.assertIsNotNone(title_date("10-08_DAILY_REPORT.pdf"))
    self.assertIsNone(title_date("Historical Context: Recent Reports"))

  def test_ask_question_recovers_from_studio_artifact(self):
    """A stub answer triggers download of the newest report artifact."""
    client = MarketNewsClient(project_name="Test")
    client.notebook_id = "nb"
    api = MagicMock()
    api.chat = AsyncMock()
    api.chat.get_conversation_id.return_value = "conv-1"
    api.chat.ask.return_value = MagicMock(answer=self.STUB)
    api.artifacts = AsyncMock()
    art = MagicMock(id="art-1", status="completed", created_at="2026-10-12")
    api.artifacts.list_reports.return_value = [art]

    async def _download(_nb, path, _aid):
      with open(path, "w", encoding="utf-8") as f:
        f.write(self.GOOD)
      return path

    api.artifacts.download_report.side_effect = _download
    client.client = api

    answer = asyncio.run(
        client.ask_question("write it",
                            source_ids=["s1"],
                            required_markers=["## References"]))

    self.assertEqual(answer, self.GOOD)
    self.assertIsNotNone(api.chat.ask.call_args.kwargs["conversation_id"])
    api.chat.ask.assert_awaited_once()
    self.assertEqual(api.chat.ask.call_args.kwargs["source_ids"], ["s1"])
    api.artifacts.delete.assert_awaited_with("nb", "art-1")

  def test_synthesize_report_prefers_artifact_api(self):
    """generate_report (CUSTOM) -> wait -> download -> delete; no chat."""
    client = MarketNewsClient(project_name="Test")
    client.notebook_id = "nb"
    api = MagicMock()
    api.chat = AsyncMock()
    api.artifacts = AsyncMock()
    api.artifacts.generate_report.return_value = MagicMock(task_id="t-1")
    api.artifacts.wait_for_completion.return_value = MagicMock(
        status="completed")

    async def _download(_nb, path, _aid):
      with open(path, "w", encoding="utf-8") as f:
        f.write(self.GOOD)
      return path

    api.artifacts.download_report.side_effect = _download
    client.client = api

    answer = asyncio.run(
        client.synthesize_report("prompt",
                                 source_ids=["s1"],
                                 required_markers=["## References"]))

    self.assertEqual(answer, self.GOOD)
    kwargs = api.artifacts.generate_report.call_args.kwargs
    self.assertEqual(kwargs["source_ids"], ["s1"])
    self.assertEqual(kwargs["custom_prompt"], "prompt")
    api.artifacts.delete.assert_awaited_with("nb", "t-1")
    api.chat.ask.assert_not_called()


class TestMarketNewsClientSync(unittest.TestCase):
  """Tests the automatic syncing of yearly/monthly reports."""

  def setUp(self):
    self.client = MarketNewsClient(project_name="Market Reports")
    self.client.notebook_id = "test-notebook-id"

    self.mock_client_api = MagicMock()
    self.mock_sources_api = AsyncMock()
    self.mock_client_api.sources = self.mock_sources_api
    self.client.client = self.mock_client_api

    # Mock upload_file to verify calls
    self.client.upload_file = AsyncMock()

  @unittest.mock.patch("os.path.exists")
  @unittest.mock.patch("os.listdir")
  def test_sync_missing_yearly_monthly(self, mock_listdir, mock_exists):
    """Verify missing local yearly/monthly reports are synced."""
    mock_exists.return_value = True
    mock_listdir.return_value = [
        "2025_YEARLY_REPORT.pdf",
        "05_MONTHLY_REPORT.pdf",
        "05-07_DAILY_REPORT.pdf",
        "05-07_WEEKLY_REPORT.pdf",
    ]

    # Only 2025_YEARLY_REPORT.pdf is already in NotebookLM
    mock_sources = [
        MockSource("1", "2025_YEARLY_REPORT.pdf", "2026-01-01T00:00:00Z")
    ]
    self.mock_sources_api.list.return_value = mock_sources

    asyncio.run(self.client.sync_yearly_monthly_reports())

    # It should only call upload_file for 05_MONTHLY_REPORT.pdf
    # (2025_YEARLY is already uploaded, DAILY and WEEKLY are skipped)
    self.client.upload_file.assert_called_once()
    uploaded_path = self.client.upload_file.call_args[0][0]
    self.assertTrue(uploaded_path.endswith("05_MONTHLY_REPORT.pdf"))

  def test_chunked_source_matching_and_scoping(self):
    """Chunked '(part i/N)' sources match base titles and day-grouped feeds."""
    base = "2026-11-23 Daily Market Feed"
    self.assertTrue(matches_source_title(base, base))
    self.assertTrue(matches_source_title(f"{base} (part 1/4)", base))
    self.assertFalse(
        matches_source_title(f"{base} - Quantitative Price Action Summary",
                             base))

    self.mock_sources_api.list.return_value = [
        MockSource("c1", "2026-11-23 Daily Market Feed (part 1/2)", None),
        MockSource("c2", "2026-11-23 Daily Market Feed (part 2/2)", None),
        MockSource("d2", "2026-11-22 Daily Market Feed (part 1/2)", None),
        MockSource("d3", "2026-11-21 Daily Market Feed", None),
    ]
    found = asyncio.run(self.client.find_source_ids([base]))
    self.assertEqual(found, ["c1", "c2"])

    recent = asyncio.run(self.client.recent_feed_source_ids(days=2))
    self.assertEqual(recent, ["c2", "c1", "d2"])


class TestQuantBriefAndMovers(unittest.TestCase):
  """Tests ground-truth quant brief session alignment and mover filtering."""

  def setUp(self):
    self.tmp_dir = tempfile.mkdtemp()

  def tearDown(self):
    shutil.rmtree(self.tmp_dir)

  def _write_prices(self, ticker: str, rows: list[tuple[str, float]]) -> None:
    t_dir = os.path.join(self.tmp_dir, "tickers", ticker)
    os.makedirs(t_dir, exist_ok=True)
    with open(os.path.join(t_dir, "prices.tsv"), "w", encoding="utf-8") as f:
      f.write("Date\tOpen\tHigh\tLow\tClose\tVolume\n")
      for dt_str, px in rows:
        f.write(f"{dt_str}\t{px}\t{px}\t{px}\t{px}\t1000\n")

  def test_excludes_stale_mutual_funds_and_inverse_etfs(self):
    """Delayed prior-session mutual funds and MUZ do not pollute movers."""
    self._write_prices("SPY", [("2026-11-20", 100.0), ("2026-11-23", 105.0)])
    self._write_prices("NVDA", [("2026-11-20", 100.0), ("2026-11-23", 130.0)])
    self._write_prices("CRWD", [("2026-11-20", 100.0), ("2026-11-23", 91.0)])
    self._write_prices("MUZ", [("2026-11-20", 20.0), ("2026-11-23", 12.0)])
    # Delayed mutual fund with Friday's bar only
    self._write_prices("FAGOX", [("2026-11-19", 50.0), ("2026-11-20", 46.0)])

    dt = datetime.datetime(2026, 11, 23)
    brief = build_prompt_quant_brief(self.tmp_dir, dt, dt)
    self.assertIn("SPY +5.00%", brief)
    self.assertIn("NVDA +30.00%", brief)
    self.assertIn("CRWD -9.00%", brief)
    self.assertNotIn("FAGOX", brief)
    self.assertNotIn("MUZ", brief)


class TestOverhaulHelpers(unittest.TestCase):
  """Covers Phase 1-3 correctness, dedupe, holiday, and deep-fetch fixes."""

  def test_nyse_holiday_detection(self):
    from reports.generate_periodic_reports import is_nyse_holiday

    # Thanksgiving 2026 (4th Thu Nov = Nov 26), Good Friday 2026 (Apr 3)
    self.assertTrue(is_nyse_holiday(datetime.date(2026, 11, 26)))
    self.assertTrue(is_nyse_holiday(datetime.date(2026, 4, 3)))
    self.assertTrue(is_nyse_holiday(datetime.date(2026, 7, 3)))  # Jul 4 Sat
    self.assertFalse(is_nyse_holiday(datetime.date(2026, 12, 4)))

  def test_headline_signature_and_redirect_filter(self):
    from reports.report_utils import _headline_signature
    from reports.report_utils import _is_google_redirect_url
    s1 = _headline_signature("Nvidia surges 5% on AI demand - Bloomberg")
    s2 = _headline_signature("Nvidia surges 5% on AI demand | Reuters")
    self.assertEqual(s1, s2)
    self.assertTrue(
        _is_google_redirect_url("https://news.google.com/rss/articles/CBMi" +
                                "A" * 100))
    self.assertFalse(
        _is_google_redirect_url("https://www.reuters.com/markets/nvda"))

  def test_select_deep_fetch_urls_filters_spam_and_balances(self):
    import pandas as pd

    from reports.notebooklm_report import _select_deep_fetch_urls
    df = pd.DataFrame([
        {
            "Headline": "Harbor Freight Black Friday coupon",
            "URL": "https://spam.example.com/1",
            "Source_Label": "Retail",
            "Sentiment": 0.99,
        },
        {
            "Headline": "NVDA guides lower on export curbs",
            "URL": "https://news.example.com/nvda",
            "Source_Label": "NVDA (Semis)",
            "Sentiment": -0.85,
        },
        {
            "Headline": "Fed signals rate hold",
            "URL": "https://news.example.com/fed",
            "Source_Label": "Topic: Federal Reserve",
            "Sentiment": 0.40,
        },
    ])
    urls = _select_deep_fetch_urls(df, ("NVDA",), limit=5)
    self.assertNotIn("https://spam.example.com/1", urls)
    self.assertEqual(urls[0], "https://news.example.com/nvda")
    self.assertIn("https://news.example.com/fed", urls)

  def test_collect_historical_reports_uses_filename_dates(self):
    from reports.notebooklm_report import _collect_historical_reports
    with tempfile.TemporaryDirectory() as tmp:
      news_dir = os.path.join(tmp, "news")
      os.makedirs(news_dir, exist_ok=True)
      for name in ("11-28_WEEKLY_REPORT.md", "12-01_DAILY_REPORT.md",
                   "12-02_DAILY_REPORT.md", "11-10_DAILY_REPORT.md"):
        with open(os.path.join(news_dir, name), "w", encoding="utf-8") as f:
          f.write("# Report\n")
      picked = [
          fn for _, fn in _collect_historical_reports(
              mode="weekly",
              reports_dir=tmp,
              target_start=datetime.datetime(2026, 11, 29),
              target_end=datetime.datetime(2026, 12, 5),
          )
      ]
      self.assertIn("11-28_WEEKLY_REPORT.md", picked)
      self.assertIn("12-01_DAILY_REPORT.md", picked)
      self.assertIn("12-02_DAILY_REPORT.md", picked)
      self.assertNotIn("11-10_DAILY_REPORT.md", picked)


if __name__ == "__main__":
  unittest.main()
