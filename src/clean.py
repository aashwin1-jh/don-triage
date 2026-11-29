"""A2: turn the cached HTML sections of a report into one clean plain-text version.

The verifier later checks that every evidence quote is a substring of THIS text,
so there must be exactly one stable text version per report.
"""
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString

BLOCK_TAGS = ["p", "div", "ul", "ol", "table", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "br"]
SECTION_TITLES = {
    "Summary": "Summary",
    "Overview": "Overview",
    "Epidemiology": "Epidemiology",
    "Assessment": "WHO risk assessment",
    "Advice": "WHO advice",
    "Response": "Public health response",
}


def html_to_text(html: str) -> str:
    """Convert one HTML fragment to text, keeping paragraph and list breaks."""
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "noscript"]):
        tag.decompose()
    for li in soup.find_all("li"):
        li.insert(0, NavigableString("- "))
        li.append(NavigableString("\n"))
    for tag in soup.find_all(BLOCK_TAGS):
        tag.append(NavigableString("\n"))
    text = soup.get_text("")
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def clean_report(item: dict) -> dict:
    """Return {id, title, date, url, text} for one cached report."""
    parts = [item["title"]]
    for key, heading in SECTION_TITLES.items():
        body = html_to_text(item["sections"].get(key, ""))
        if body:
            parts.append(f"{heading}\n{body}")
    return {
        "id": item["id"],
        "title": item["title"],
        "date": item["date"][:10],  # publication date comes from metadata, not the model
        "url": item["url"],
        "text": "\n\n".join(parts),
    }


def load_cached(raw_dir: Path) -> list:
    """Load every cached item in raw_dir, newest first."""
    items = [json.loads(p.read_text()) for p in sorted(raw_dir.glob("*.json"))]
    return sorted(items, key=lambda it: it["date"], reverse=True)


if __name__ == "__main__":  # print one cleaned report so you can read it
    from src.config import RAW_DIR

    first = load_cached(RAW_DIR)[0]
    print(clean_report(first)["text"])
