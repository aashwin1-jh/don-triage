"""Check your filled labeling sheet and turn it into data/gold/gold_labels.json.

Run: python -m eval.csv_to_gold            (reads data/gold/gold_labels.csv)
Every cell you need must be filled: write not_stated rather than leaving it blank, so a
blank always means "forgot", never "not stated". Nothing is written if any row has a problem.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

from src import config
from src.schema import EVENT_STAGES, NOT_STATED

LABEL_FIELDS = ["disease", "countries", "onset_or_notification_date", "cases_total", "deaths_total",
                "event_stage", "who_risk_assessment", "who_advice", "priority"]
PRIORITIES = ("high", "medium", "low")
DEFAULT_CSV = config.GOLD_PATH.parent / "gold_labels.csv"


def _number(value: str, field: str, problems: list) -> str:
    """Digits (thousands separators and Excel's trailing .0 allowed) or not_stated."""
    v = value.strip().lower()
    if v == NOT_STATED:
        return NOT_STATED
    v = re.sub(r"\.0+$", "", v.replace(",", "").replace(" ", ""))
    if not v.isdigit():
        problems.append(f"{field}: {value!r} is not a whole number or not_stated")
    return v


def convert_row(row: dict) -> tuple:
    """One CSV row -> (gold entry, problems)."""
    problems, entry = [], {}
    for field in LABEL_FIELDS:
        raw = (row.get(field) or "").strip()
        if not raw:
            problems.append(f"{field}: blank (write not_stated if the report does not say)")
            continue
        if field in ("cases_total", "deaths_total"):
            entry[field] = _number(raw, field, problems)
        elif field == "countries":
            entry[field] = [] if raw.lower() == NOT_STATED else [c.strip() for c in raw.split(";") if c.strip()]
        elif field == "event_stage":
            entry[field] = raw.lower()
            if entry[field] not in EVENT_STAGES:
                problems.append(f"event_stage: {raw!r} must be one of {', '.join(EVENT_STAGES)}")
        elif field == "priority":
            entry[field] = raw.lower()
            if entry[field] not in PRIORITIES:
                problems.append(f"priority: {raw!r} must be high, medium or low")
        else:
            entry[field] = NOT_STATED if raw.lower() == NOT_STATED else raw
    if (row.get("notes") or "").strip():
        entry["_notes"] = row["notes"].strip()
    return entry, problems


def convert(csv_path: Path) -> tuple:
    """Whole sheet -> (gold dict, {row label: problems})."""
    gold, errors = {}, {}
    with csv_path.open(newline="", encoding="utf-8-sig") as fh:
        for n, row in enumerate(csv.DictReader(fh), start=2):  # row 1 is the header
            rid = (row.get("id") or "").strip()
            if not rid:
                continue
            entry, problems = convert_row(row)
            if rid in gold:
                problems.append("duplicate id")
            if problems:
                errors[f"row {n} ({rid})"] = problems
            gold[rid] = entry
    return gold, errors


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", nargs="?", default=str(DEFAULT_CSV))
    args = parser.parse_args()
    path = Path(args.csv)
    if not path.exists():
        sys.exit(f"{path} not found. Fill in data/gold/gold_labels_template.csv and save it under that name.")
    gold, errors = convert(path)
    if errors:
        for where, problems in errors.items():
            print(where)
            for p in problems:
                print(f"   - {p}")
        sys.exit(f"\n{len(errors)} row(s) need fixing. Nothing was written.")
    config.GOLD_PATH.write_text(json.dumps(gold, indent=2, ensure_ascii=False))
    print(f"wrote {config.GOLD_PATH} with {len(gold)} labeled reports.\n"
          "Next: python -m src.pipeline --gold   then   python -m eval.run_eval")


if __name__ == "__main__":
    main()
