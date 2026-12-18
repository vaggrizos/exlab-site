"""Fetch the latest Azure / Microsoft 365 news and save it to assets/news.json.

Runs daily from .github/workflows/news.yml. Browsers cannot read these feeds
directly (no CORS), so the site reads the saved JSON file instead.
Only titles, dates, links and a short summary are stored; every item links
back to Microsoft's original page.

Run it yourself:  python scripts/fetch_news.py
"""
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

FEEDS = [
    {"source": "Azure Updates", "kind": "update",
     "url": "https://www.microsoft.com/releasecommunications/api/v2/azure/rss", "limit": 30},
    {"source": "Azure Blog", "kind": "blog",
     "url": "https://azure.microsoft.com/en-us/blog/feed/", "limit": 10},
    {"source": "Microsoft 365 Blog", "kind": "m365",
     "url": "https://www.microsoft.com/en-us/microsoft-365/blog/feed/", "limit": 10},
]
OUT = Path(__file__).resolve().parent.parent / "assets" / "news.json"
LATEST = OUT.with_name("news-latest.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) exlab-news/1.0"
SUMMARY_LEN = 180


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    if len(text) > SUMMARY_LEN:
        text = text[:SUMMARY_LEN].rsplit(" ", 1)[0] + "…"
    return text


def parse_date(value):
    try:
        d = parsedate_to_datetime((value or "").replace(" Z", " +0000"))
        return d.astimezone(timezone.utc).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


def status_of(item, title):
    """Azure Updates mark each item Launched / In preview / Retirement / In development."""
    cats = [c.text or "" for c in item.findall("category")]
    first = (cats[0] if cats else "").lower()
    if "launched" in first or title.startswith("[Launched]"):
        return "GA"
    if "preview" in first:
        return "Preview"
    if "retire" in first:
        return "Retirement"
    if "development" in first:
        return "Coming"
    return ""


def read_feed(feed):
    root = ET.fromstring(fetch(feed["url"]))
    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        if not title:
            continue
        status = status_of(it, title) if feed["kind"] == "update" else ""
        items.append({
            "title": re.sub(r"^\[[^\]]+\]\s*", "", title),
            "link": (it.findtext("link") or "").strip(),
            "date": parse_date(it.findtext("pubDate")),
            "source": feed["source"],
            "kind": feed["kind"],
            "status": status,
            "summary": clean(it.findtext("description")),
        })
        if len(items) >= feed["limit"]:
            break
    return items


def main():
    all_items, errors = [], []
    for feed in FEEDS:
        try:
            got = read_feed(feed)
            all_items += got
            print(f"{feed['source']}: {len(got)} items")
        except Exception as e:  # keep going if one feed is down
            errors.append(f"{feed['source']}: {e}")
            print(f"WARNING {feed['source']}: {e}")

    if not all_items:
        raise SystemExit("No news fetched; keeping the previous news.json")

    all_items.sort(key=lambda x: x["date"], reverse=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(),
        "items": all_items,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Saved {len(all_items)} items to {OUT}")

    # Small file for the home page, which only shows the newest few items (saves ~20 KB per visit)
    LATEST.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(),
        "items": all_items[:6],
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Saved 6 items to {LATEST}")


if __name__ == "__main__":
    main()
