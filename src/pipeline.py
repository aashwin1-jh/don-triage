"""Orchestrator: plain Python that runs the agents in order, retries once, logs, saves.

fetch (code) -> clean (code) -> Agent 1 extract -> Agent 2 verify
  -> [fail: back to Agent 1 once with the reasons; fail again: needs_human]
  -> normalize (code) -> Agent 3 triage (verified records only) -> records.json

Run: python -m src.pipeline --limit 3     (start small; raise to 25 once it looks right)
"""
import argparse
import json
from datetime import datetime, timezone

from src import config
from src.briefing import write_briefing
from src.clean import clean_report, load_cached
from src.extract import extract
from src.llm import RefusalError, StructuredCallError, get_client
from src.normalize import normalize_country, normalize_disease
from src.triage import triage
from src.verify import verify


def process_report(report: dict, *, client, extract_model: str = None, use_level2: bool = True) -> dict:
    """Run one cleaned report through all steps and return its record."""
    ex_meta = {}  # filled with the model that actually answered (differs on a fallback)
    fields = extract(report, client=client, model=extract_model, meta=ex_meta)
    check = verify(report, fields, use_level2=use_level2, client=client)
    attempts, level2_calls = 1, check["level2_calls"]
    level2_served = set(check["level2_served_by"])
    if not check["passed"]:  # one retry, telling Agent 1 exactly what failed
        ex_meta = {}  # the record keeps the retry's fields, so keep the retry's served_by
        fields = extract(report, client=client, model=extract_model,
                         problems=check["problems"], meta=ex_meta)
        check = verify(report, fields, use_level2=use_level2, client=client)
        attempts, level2_calls = 2, level2_calls + check["level2_calls"]
        level2_served |= set(check["level2_served_by"])
    record = {
        "id": report["id"], "title": report["title"], "url": report["url"],
        "report_date": report["date"],
        "report_text": report["text"],  # public WHO text; lets the hosted app highlight quotes
        "fields": fields.model_dump(),
        "normalized": {
            "disease": normalize_disease(fields.disease.value) if not fields.disease.is_not_stated() else "not_stated",
            "countries": [normalize_country(c) for c in fields.countries.value],
        },
        "status": "verified" if check["passed"] else "needs_human",
        "verification": {"passed": check["passed"], "problems": check["problems"],
                         "attempts": attempts, "level2_calls": level2_calls,
                         "level2_served_by": sorted(level2_served)},
        "triage": None,
        "models": {"extract": extract_model or config.EXTRACT_MODEL},  # requested
        "served_by": {"extract": ex_meta["served_by"]},  # who really answered
        "processed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if record["status"] == "verified":  # never draft a priority from unverified facts
        try:
            tri_meta = {}
            record["triage"] = triage(record, client=client, meta=tri_meta)
            record["models"]["triage"] = config.MODEL_DEFAULT
            record["served_by"]["triage"] = tri_meta["served_by"]
        except (RefusalError, StructuredCallError) as err:
            record["triage_error"] = str(err)
    return record


def load_records() -> dict:
    """Existing records keyed by id (empty if none yet)."""
    if config.RECORDS_PATH.exists():
        return {r["id"]: r for r in json.loads(config.RECORDS_PATH.read_text())}
    return {}


def save_records(records: dict) -> None:
    """Write records.json, newest report first."""
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ordered = sorted(records.values(), key=lambda r: r["report_date"], reverse=True)
    config.RECORDS_PATH.write_text(json.dumps(ordered, indent=2, ensure_ascii=False))


def run(limit: int, ids: list = None, force: bool = False, extract_model: str = None,
        use_level2: bool = True, client=None, briefing: bool = True) -> dict:
    """Process up to `limit` reports not yet in records.json. Returns the records dict.

    After triage, one briefing call summarizes THIS run's verified records (not one per record).
    """
    client = client or get_client()
    processed = []  # records handled in this run
    records = load_records()
    queue = [it for it in load_cached(config.RAW_DIR) if not ids or it["id"] in ids]
    queue = [it for it in queue if force or it["id"] not in records][:limit]
    if not queue:
        print("Nothing to do: every cached report is already in records.json "
              "(use --force to redo, or run python -m src.fetch first).")
    for item in queue:
        report = clean_report(item)
        try:
            records[report["id"]] = process_report(
                report, client=client, extract_model=extract_model, use_level2=use_level2)
        except (RefusalError, StructuredCallError) as err:
            print(f"SKIPPED {report['id']}: {err}")  # not saved; retried on the next run
            continue
        rec = records[report["id"]]
        print(f"{rec['id']}: {rec['status']}"
              + (f", draft priority {rec['triage']['priority']}" if rec["triage"] else ""))
        if rec["served_by"]["extract"] != rec["models"]["extract"]:
            print(f"  note: extraction was answered by {rec['served_by']['extract']}, "
                  f"not the requested {rec['models']['extract']} (refusal fallback)")
        processed.append(rec)
        save_records(records)  # save after every report so a crash loses nothing
    if briefing and any(r["status"] == "verified" for r in processed):
        try:
            write_briefing(processed, client=client)
            print(f"wrote briefing: {config.BRIEFING_PATH}")
        except (RefusalError, StructuredCallError) as err:
            print(f"Briefing skipped: {err}")  # the records are already saved
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the DON Triage pipeline")
    parser.add_argument("--limit", type=int, default=3, help="max reports this run (default 3)")
    parser.add_argument("--ids", nargs="*", help="only these report ids, e.g. 2026-DON629")
    parser.add_argument("--force", action="store_true", help="redo reports already processed")
    parser.add_argument("--extract-model", help=f"override extractor (default {config.EXTRACT_MODEL})")
    parser.add_argument("--no-level2", action="store_true", help="skip Opus checks (flags become problems)")
    parser.add_argument("--no-briefing", action="store_true", help="skip the end-of-run briefing call")
    parser.add_argument("--gold", action="store_true",
                        help="process exactly the gold-set reports (data/gold/gold_ids.txt)")
    args = parser.parse_args()
    ids, limit = args.ids, args.limit
    if args.gold:
        ids = gold_ids()
        limit = len(ids)
        print(f"Gold set: {limit} reports (already-processed ones are skipped unless --force)")
    run(limit, ids, args.force, args.extract_model, not args.no_level2, briefing=not args.no_briefing)


def gold_ids() -> list:
    """Ids from data/gold/gold_ids.txt (comments and blank lines ignored)."""
    path = config.GOLD_PATH.parent / "gold_ids.txt"
    if not path.exists():
        raise SystemExit(f"{path} not found.")
    return [ln.strip() for ln in path.read_text().splitlines() if ln.strip() and not ln.startswith("#")]


if __name__ == "__main__":
    main()
