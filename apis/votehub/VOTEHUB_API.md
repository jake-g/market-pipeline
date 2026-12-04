# VoteHub Polls API Integration Guide

> **Created Date:** `2026-12-03`
> **Source:** Pipeline integration in `political_fetcher.py`
> **Tags:** #type/guide #topic/finance

The **VoteHub Polls API** provides free, keyless JSON access to US political polling series. `political_fetcher.py` uses it alongside Polymarket odds to track presidential job approval as a 14-day rolling daily average inside `market_data/political/political_odds.tsv`.

---

## 1. Authentication and Access Setup

* **No API Key Required:** The public endpoint is free and keyless.
* **Request Headers:** Send `config.HTTP_USER_AGENT` and cache daily responses under `cache/political/votehub_YYYYMMDD.joblib` (`config.CACHE_EXPIRY_POLITICAL`).

---

## 2. Core Endpoint and Schema

**Endpoint:** `GET https://api.votehub.com/polls`

| Parameter | Example Value | Description |
| :--- | :--- | :--- |
| `poll_type` | `approval` | Selects job-approval poll series. |
| `subject` | `Trump` | Political figure or subject name (`APPROVAL_SUBJECT`). |

### Response Structure
Returns a JSON array of poll objects. `parse_approval_polls()` consumes:
* `end_date` (`YYYY-MM-DD`): Fieldwork end date used as the daily observation key.
* `answers[]`: List of `{choice, pct}` entries; the pipeline extracts `"Approve"` and `"Disapprove"`, normalizes percentages (`pct / 100.0`), averages per calendar day, and computes a 14-day rolling mean (`APPROVAL_WINDOW_DAYS = 14`).

---

## 3. Quick Start Example (Python)

```python
import requests

resp = requests.get(
    "https://api.votehub.com/polls",
    params={"poll_type": "approval", "subject": "Trump"},
    timeout=20,
)
resp.raise_for_status()
polls = resp.json()

for poll in polls[:3]:
  answers = {a["choice"]: a["pct"] for a in poll.get("answers", [])}
  print(poll["end_date"], answers.get("Approve"), answers.get("Disapprove"))
```
