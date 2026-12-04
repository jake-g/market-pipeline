# Google News RSS Feed Integration Guide

> **Created Date:** `2026-12-03`
> **Source:** Pipeline integration in `market_fetcher.py` and `backfill/historical_news.py`
> **Tags:** #type/guide #topic/finance

**Google News RSS** provides free, keyless XML search feeds for ticker headlines and macroeconomic topics. `market_fetcher.py` parses these feeds with `feedparser`, scores headline sentiment via `TextBlob`, and merges deduplicated entries into `market_data/tickers/<TICKER>/news.tsv` and topic news archives.

---

## 1. Authentication and Access Setup

* **No API Key Required:** Public RSS search endpoints require no registration or key.
* **Caching and Politeness:** `market_fetcher.py` caches raw RSS XML responses locally (`cache/rss_raw_Google_<TICKER>_<hash>.pkl`) to minimize repeat requests and avoid rate limiting.

---

## 2. Core Endpoint and Query Parameters

**Endpoint:** `GET https://news.google.com/rss/search`

| Parameter | Example | Description |
| :--- | :--- | :--- |
| `q` | `NVDA+after:2026-11-25+before:2026-12-03` | URL-encoded search query supporting `after:YYYY-MM-DD` and `before:YYYY-MM-DD` date window operators. |
| `hl` | `en-US` | Interface language. |
| `gl` | `US` | Geographic region. |
| `ceid` | `US:en` | Country and language edition pair. |

### Caveats
* **Opaque Redirect URLs:** Article `<link>` entries use encoded `https://news.google.com/rss/articles/...` redirect tokens rather than canonical publisher URLs.
* **Item Cap per Query:** Each search query returns at most ~100 entries; historical backfills chunk queries into short date windows using `after:` and `before:`.

---

## 3. Quick Start Example (Python)

```python
from urllib.parse import quote_plus
import feedparser
import requests

query = quote_plus("semiconductors after:2026-11-25 before:2026-12-03")
url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"

resp = requests.get(url, timeout=20)
resp.raise_for_status()
feed = feedparser.parse(resp.content)

for entry in feed.entries[:5]:
  print(entry.published, "-", entry.title)
```
