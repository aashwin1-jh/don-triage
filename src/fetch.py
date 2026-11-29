"""A1: fetch WHO Disease Outbreak News items from the public WHO API and cache them.

Plain code, no Claude model, no API key. Run: python -m src.fetch --limit 5
"""
import argparse
import json
import re
import sys
import time

import requests

from src.config import RAW_DIR

API_URL = "https://www.who.int/api/news/diseaseoutbreaknews"
ITEM_URL = "https://www.who.int/emergencies/disease-outbreak-news/item/"
PAGE_SIZE = 50
# Body sections of a DON item. FurtherInformation is only a link list, so we skip it.
BODY_FIELDS = ["Summary", "Overview", "Epidemiology", "Assessment", "Advice", "Response"]


def safe_name(url_name: str) -> str:
    """Make an item's UrlName safe to use as a file name."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", url_name)


def fetch_page(skip: int, top: int) -> list:
    """Ask the WHO API for one page of items, newest first."""
    params = {"$orderby": "PublicationDate desc", "$top": top, "$skip": skip}
    resp = requests.get(API_URL, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()["value"]


def to_cached(item: dict) -> dict:
    """Keep only what we need from a raw API item."""
    title = item.get("OverrideTitle") if item.get("UseOverrideTitle") else item.get("Title")
    return {
        "id": item["UrlName"],
        "title": (title or item.get("Title") or "").strip(),
        "date": item["PublicationDate"],
        "url": ITEM_URL + item["UrlName"],
        "sections": {name: item.get(name) or "" for name in BODY_FIELDS},
    }


def fetch(limit: int) -> int:
    """Cache the `limit` newest items; skip ones already saved. Returns count handled."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    handled = saved = 0
    skip = 0
    while handled < limit:
        page = fetch_page(skip, min(PAGE_SIZE, limit - handled))
        if not page:
            break
        for item in page:
            cached = to_cached(item)
            path = RAW_DIR / f"{safe_name(cached['id'])}.json"
            handled += 1
            if path.exists():
                print(f"already cached: {cached['id']}")
            else:
                path.write_text(json.dumps(cached, ensure_ascii=False, indent=2))
                saved += 1
                print(f"saved: {cached['id']}  {cached['title']}")
        skip += len(page)
        time.sleep(1)  # be polite to the WHO server
    print(f"done: {saved} new, {handled - saved} already cached ({RAW_DIR})")
    return handled


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch WHO DON reports into data/raw/")
    parser.add_argument("--limit", type=int, default=5, help="how many newest items")
    args = parser.parse_args()
    try:
        fetch(args.limit)
    except requests.RequestException as err:
        sys.exit(f"Could not reach the WHO API: {err}\n"
                 "Check your network, or save reports into data/raw/ by hand "
                 "(see README: manual fallback).")


if __name__ == "__main__":
    main()
