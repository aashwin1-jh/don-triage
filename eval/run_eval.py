"""A9: score records.json against YOUR hand-labeled gold set. Never edits the gold file.

Metrics: per-field accuracy, made-up-number rate, abstention accuracy, quote validity,
triage agreement. Writes eval/results.md and eval/results.json (read by the Streamlit app).

Run: python -m eval.run_eval
"""
import json
import re
import sys

from src import config
from src.clean import clean_report, load_cached
from src.normalize import normalize_country, normalize_disease
from src.schema import FIELD_NAMES, NOT_STATED, NUMBER_FIELDS
from src.verify import normalize_text

FREE_TEXT = ("who_risk_assessment", "who_advice")  # scored on presence only, see README


def _num(v: str):
    """Digits as int, 'not_stated' as None; anything else as the cleaned string."""
    v = str(v).strip().lower()
    if v == NOT_STATED or v == "":
        return None
    return int(re.sub(r"[, ]", "", v)) if re.fullmatch(r"\d[\d, ]*", v) else v


def _val(rec_fields: dict, name: str):
    """The tool's value for a field in a comparable form."""
    v = rec_fields[name]["value"]
    if name == "countries":
        return {normalize_country(c, log=False).lower() for c in v}
    if name == "disease":
        return normalize_disease(v, log=False).lower() if v != NOT_STATED else None
    if name in NUMBER_FIELDS:
        return _num(v)
    return None if v == NOT_STATED else normalize_text(v).lower()


def _gold(g: dict, name: str):
    """Your gold label for a field in the same comparable form."""
    v = g[name]
    if name == "countries":
        return {normalize_country(c, log=False).lower() for c in v if c != NOT_STATED}
    if name == "disease":
        return normalize_disease(v, log=False).lower() if v and v != NOT_STATED else None
    if name in NUMBER_FIELDS:
        return _num(v)
    return None if v in ("", NOT_STATED) else normalize_text(v).lower()


def is_empty(v) -> bool:
    """True for a not_stated value (None, or no countries)."""
    return v is None or v == set()


def matches(name: str, tool, gold) -> bool:
    """Exact match; free-text fields only need to agree on stated vs not_stated."""
    if name in FREE_TEXT:
        return is_empty(tool) == is_empty(gold)
    return tool == gold


def evaluate(records: list, gold: dict, raw_items: dict) -> dict:
    """Compute every metric. Only reports present in both files are scored."""
    ids = [r["id"] for r in records if r["id"] in gold and not r["id"].startswith("_")]
    by_id = {r["id"]: r for r in records}
    hits = {n: [0, 0] for n in FIELD_NAMES}
    mismatches, made_up, tool_numbers, abstain = [], 0, 0, [0, 0]
    quote_ok = quote_total = tri_ok = tri_total = needs_human = 0
    for rid in ids:
        rec, g = by_id[rid], gold[rid]
        needs_human += rec["status"] == "needs_human"
        text = normalize_text(clean_report(raw_items[rid])["text"]) if rid in raw_items else None
        for name in FIELD_NAMES:
            tool, want = _val(rec["fields"], name), _gold(g, name)
            ok = matches(name, tool, want)
            hits[name][0] += ok
            hits[name][1] += 1
            if not ok:
                mismatches.append({"id": rid, "field": name, "tool": str(tool), "gold": str(want)})
            if is_empty(want):  # gold says not_stated
                abstain[1] += 1
                abstain[0] += is_empty(tool)
            if name in NUMBER_FIELDS and tool is not None:
                tool_numbers += 1
                made_up += want is None
            f = rec["fields"][name]
            for q in (f.get("evidence_quotes") or [f.get("evidence_quote", "")]):
                if q.strip() and text is not None:
                    quote_total += 1
                    quote_ok += normalize_text(q) in text
        if rec.get("triage") and g.get("priority"):
            tri_total += 1
            tri_ok += rec["triage"]["priority"] == g["priority"].strip().lower()
    pct = lambda a, b: round(100 * a / b, 1) if b else None  # noqa: E731
    requested = [by_id[i]["models"]["extract"] for i in ids]
    served = [by_id[i].get("served_by", {}).get("extract", q) for i, q in zip(ids, requested)]
    return {
        "gold_size": len(ids), "needs_human": needs_human,
        # attribute scores to the model that ACTUALLY answered, not the one requested
        "models": sorted(set(served)), "requested_models": sorted(set(requested)),
        "extract_fallbacks": sum(s != q for s, q in zip(served, requested)),
        "field_accuracy": {n: pct(*hits[n]) for n in FIELD_NAMES},
        "overall_field_accuracy": pct(sum(h[0] for h in hits.values()), sum(h[1] for h in hits.values())),
        "made_up_number_rate": pct(made_up, tool_numbers), "made_up_counts": [made_up, tool_numbers],
        "abstention_accuracy": pct(*abstain), "abstention_counts": abstain,
        "quote_validity": pct(quote_ok, quote_total), "quote_counts": [quote_ok, quote_total],
        "triage_agreement": pct(tri_ok, tri_total), "triage_counts": [tri_ok, tri_total],
        "mismatches": mismatches,
    }


def to_markdown(r: dict) -> str:
    """Render results as the table that goes into the README."""
    def line(label, key, counts=None):
        c = f" ({counts[0]}/{counts[1]})" if counts else ""
        return f"| {label} | {r[key]}%{c} |" if r[key] is not None else f"| {label} | n/a |"
    out = [f"# Evaluation results\n", f"Gold set: **{r['gold_size']}** hand-labeled reports. "
           f"Models: {', '.join(r['models']) or 'n/a'}. Records marked needs_human: {r['needs_human']}.\n",
           *([f"> **Warning:** {r['extract_fallbacks']} of {r['gold_size']} extractions were answered by a "
              f"different model than requested ({', '.join(r['requested_models'])}) because a refusal "
              "fallback ran. Do not use these numbers for a model-vs-model comparison.\n"]
             if r["extract_fallbacks"] else []),
           "| Metric | Result |", "|---|---|",
           line("Overall field accuracy", "overall_field_accuracy"),
           line("Made-up-number rate (lower is better)", "made_up_number_rate", r["made_up_counts"]),
           line("Abstention accuracy", "abstention_accuracy", r["abstention_counts"]),
           line("Quote validity (exact substring)", "quote_validity", r["quote_counts"]),
           line("Triage agreement with my labels", "triage_agreement", r["triage_counts"]),
           "\n## Accuracy per field\n", "| Field | Accuracy |", "|---|---|"]
    for name, acc in r["field_accuracy"].items():
        note = " (stated vs not_stated only)" if name in FREE_TEXT else ""
        out.append(f"| {name}{note} | {acc}% |")
    out.append("\n## Mismatches\n")
    out.append("| Report | Field | Tool | Gold |\n|---|---|---|---|")
    out += [f"| {m['id']} | {m['field']} | {m['tool']} | {m['gold']} |" for m in r["mismatches"]]
    return "\n".join(out) + "\n"


def main() -> None:
    if not config.GOLD_PATH.exists():
        sys.exit(f"No gold labels at {config.GOLD_PATH}.\nRun: python -m eval.make_template --limit 25, "
                 "label the reports yourself, then save as data/gold/gold_labels.json.")
    gold = json.loads(config.GOLD_PATH.read_text())
    records = json.loads(config.RECORDS_PATH.read_text())
    raw = {it["id"]: it for it in load_cached(config.RAW_DIR)}
    results = evaluate(records, gold, raw)
    if not results["gold_size"]:
        sys.exit("No report appears in both records.json and the gold file.")
    config.EVAL_JSON_PATH.write_text(json.dumps(results, indent=2))
    config.EVAL_MD_PATH.write_text(to_markdown(results))
    print(to_markdown(results))


if __name__ == "__main__":
    main()
