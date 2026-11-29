"""Make the BLANK labeling kit for your hand-labeled gold set.

Writes two files (no model output in either: label blind):
  data/gold/gold_labels_template.csv  one row per report; fill it in (Excel, Numbers, Sheets)
  data/gold/labeling_packet.html      the same reports' full text to read in a browser

Which reports: the ids in data/gold/gold_ids.txt (edit that file), else the newest --limit.
Then: save your filled sheet as data/gold/gold_labels.csv and run python -m eval.csv_to_gold
See docs/LABELING_GUIDE.md for the rules.
"""
import argparse
import csv
import html

from src import config
from src.clean import clean_report, load_cached

GOLD_DIR = config.GOLD_PATH.parent
IDS_PATH = GOLD_DIR / "gold_ids.txt"
TEMPLATE_CSV = GOLD_DIR / "gold_labels_template.csv"
PACKET_HTML = GOLD_DIR / "labeling_packet.html"
COLUMNS = ["id", "title", "url", "disease", "countries", "onset_or_notification_date",
           "cases_total", "deaths_total", "event_stage", "who_risk_assessment", "who_advice",
           "priority", "notes"]
CHECKLIST = [
    ("disease", "as named in the report"),
    ("countries", "where cases are reported; separate with ;  e.g. Kenya; Nigeria"),
    ("onset_or_notification_date", "when it began or WHO was notified, as written"),
    ("cases_total", "digits only; only if the report gives a total"),
    ("deaths_total", "digits only; only if the report gives a total"),
    ("event_stage", "new_event | ongoing | update | closing | not_stated"),
    ("who_risk_assessment", "WHO's stated risk level(s), short"),
    ("who_advice", "short summary of WHO's advice"),
    ("priority", "high | medium | low for the profile in config/country_profile.yaml"),
]


def read_ids():
    """Ids listed in gold_ids.txt (comments and blanks ignored), or None if the file is absent."""
    if not IDS_PATH.exists():
        return None
    return [ln.strip() for ln in IDS_PATH.read_text().splitlines() if ln.strip() and not ln.startswith("#")]


def select_reports(ids=None, limit: int = 25) -> list:
    """Cleaned reports in the order of `ids`, or the newest `limit`. Missing ids are reported."""
    cached = {it["id"]: it for it in load_cached(config.RAW_DIR)}
    if ids is None:
        return [clean_report(it) for it in list(cached.values())[:limit]]
    missing = [i for i in ids if i not in cached]
    if missing:
        raise SystemExit(f"Not cached yet: {missing}. Run python -m src.fetch --limit 40 first.")
    return [clean_report(cached[i]) for i in ids]


def write_csv(reports: list, path=TEMPLATE_CSV) -> None:
    """Blank sheet; utf-8 with BOM so Excel shows names like Türkiye correctly."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        for r in reports:
            writer.writerow({"id": r["id"], "title": r["title"], "url": r["url"]})


def write_packet(reports: list, path=PACKET_HTML) -> None:
    """One readable page with every report's full text and a field checklist."""
    rules = "".join(f"<li><b>{n}</b>: {html.escape(h)}</li>" for n, h in CHECKLIST)
    toc = "".join(f'<li><a href="#r{i}">{html.escape(r["id"])}</a> {html.escape(r["title"])}</li>'
                  for i, r in enumerate(reports, 1))
    body = "".join(
        f'<section id="r{i}"><h2>{i}. {html.escape(r["title"])}</h2>'
        f'<p class="meta">id <code>{html.escape(r["id"])}</code> · published {r["date"]} · '
        f'<a href="{html.escape(r["url"])}">WHO page</a></p>'
        f'<div class="text">{html.escape(r["text"])}</div></section>'
        for i, r in enumerate(reports, 1))
    path.write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Gold-set labeling packet</title>
<style>body{{font:16px/1.55 Georgia,serif;max-width:46rem;margin:1.5rem auto;padding:0 1rem;color:#1a1a1a}}
.box{{background:#f6f3ea;border:1px solid #d9cfb4;padding:.8rem 1rem;border-radius:6px}}
section{{border-top:2px solid #ccc;margin-top:2rem}}.text{{white-space:pre-wrap}}.meta{{color:#555;font-size:.9em}}
@media (prefers-color-scheme:dark){{body{{background:#1b1b1b;color:#e6e6e6}}.box{{background:#2a2720;border-color:#544b35}}.meta{{color:#aaa}}a{{color:#8ab4f8}}}}</style>
</head><body><h1>Gold-set labeling packet ({len(reports)} reports)</h1>
<div class="box"><p><b>Label from the report text only.</b> Do not look at the tool's output while labeling.
Write <code>not_stated</code> whenever the report does not state a value. Rules: docs/LABELING_GUIDE.md.</p>
<ul>{rules}</ul></div><h2>Reports</h2><ol>{toc}</ol>{body}</body></html>""")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=25, help="used only if gold_ids.txt is absent")
    args = parser.parse_args()
    reports = select_reports(read_ids(), args.limit)
    write_csv(reports)
    write_packet(reports)
    print(f"wrote {TEMPLATE_CSV}\nwrote {PACKET_HTML}\n{len(reports)} reports. "
          "Fill in the CSV, save it as data/gold/gold_labels.csv, then run: python -m eval.csv_to_gold")


if __name__ == "__main__":
    main()
