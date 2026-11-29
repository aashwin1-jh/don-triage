"""A8: turn records.json into digest.csv and one self-contained docs/digest.html."""
import csv
import html
import json

from src import config

COLUMNS = ["date", "disease", "countries", "cases", "deaths", "stage",
           "who_risk_statement", "draft_priority", "rationale", "status", "source_link"]


def row(rec: dict) -> dict:
    """One flat digest row per record."""
    f, tri = rec["fields"], rec.get("triage") or {}
    return {
        "date": rec["report_date"],
        "disease": rec["normalized"]["disease"],
        "countries": "; ".join(rec["normalized"]["countries"]),
        "cases": f["cases_total"]["value"], "deaths": f["deaths_total"]["value"],
        "stage": f["event_stage"]["value"],
        "who_risk_statement": f["who_risk_assessment"]["value"],
        "draft_priority": tri.get("priority", "not assessed"),
        "rationale": tri.get("rationale", ""),
        "status": "needs human" if rec["status"] == "needs_human" else "verified",
        "source_link": rec["url"],
    }


def quotes_html(rec: dict) -> str:
    """Collapsible list of every evidence quote."""
    items = []
    for name, f in rec["fields"].items():
        qs = f.get("evidence_quotes") or ([f["evidence_quote"]] if f.get("evidence_quote") else [])
        shown = html.escape(str(f["value"])) if f["value"] not in ([], "") else "not_stated"
        quote = " / ".join(html.escape(q) for q in qs) or "<i>no quote (not stated)</i>"
        items.append(f"<li><b>{html.escape(name)}</b>: {shown}<br><q>{quote}</q></li>")
    return "<details><summary>evidence quotes</summary><ul>" + "".join(items) + "</ul></details>"


def briefing_html(briefing: str) -> str:
    """The briefing callout, or nothing when there is none."""
    if not briefing:
        return ""
    return ("<div class=\"briefing\"><b>This week's briefing &mdash; generated from verified fields only, "
            f"for human review.</b><br>{html.escape(briefing).replace(chr(10), '<br>')}</div>")


def build_html(records: list, briefing: str = "") -> str:
    """One static page, no external libraries."""
    rows = []
    for rec in records:
        r = row(rec)
        tag = ' <span class="tag">needs human</span>' if rec["status"] == "needs_human" else ""
        rows.append(
            f"<tr><td>{r['date']}</td><td>{html.escape(r['disease'])}{tag}</td>"
            f"<td>{html.escape(r['countries'])}</td><td>{html.escape(r['cases'])}</td>"
            f"<td>{html.escape(r['deaths'])}</td><td>{r['stage']}</td>"
            f"<td>{html.escape(r['who_risk_statement'])}</td>"
            f"<td>{r['draft_priority']}</td><td>{html.escape(r['rationale'])}</td>"
            f"<td><a href=\"{html.escape(r['source_link'])}\">WHO</a></td></tr>"
            f"<tr><td colspan=\"10\">{quotes_html(rec)}</td></tr>")
    head = "".join(f"<th>{c.replace('_', ' ')}</th>" for c in COLUMNS if c != "status")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>DON Triage digest</title>
<style>body{{font:15px system-ui,sans-serif;margin:1rem;color:#1a1a1a}}
.banner{{background:#fff4d6;border:1px solid #e0b84c;padding:.7rem 1rem;border-radius:6px}}
.wrap{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;margin-top:1rem}}
th,td{{border-bottom:1px solid #ddd;padding:.4rem .5rem;text-align:left;vertical-align:top}}
th{{background:#f4f4f4}}.tag{{background:#fde2e1;color:#8a1c14;padding:0 .4rem;border-radius:4px;font-size:.8em}}
q{{color:#444}}.briefing{{background:#eaf2ff;border:1px solid #9db8e8;padding:.7rem 1rem;border-radius:6px;margin-top:1rem}}</style></head><body>
<h1>DON Triage digest</h1><p class="banner">{html.escape(config.DISCLAIMER)}</p>{briefing_html(briefing)}
<div class="wrap"><table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
</body></html>"""


def main() -> None:
    """Write digest.csv and docs/digest.html from records.json."""
    records = json.loads(config.RECORDS_PATH.read_text())
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with config.DIGEST_CSV_PATH.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(row(r) for r in records)
    config.DIGEST_HTML_PATH.parent.mkdir(parents=True, exist_ok=True)
    briefing = config.BRIEFING_PATH.read_text().strip() if config.BRIEFING_PATH.exists() else ""
    config.DIGEST_HTML_PATH.write_text(build_html(records, briefing))
    print(f"wrote {config.DIGEST_CSV_PATH} and {config.DIGEST_HTML_PATH} ({len(records)} records)")


if __name__ == "__main__":
    main()
