"""Make a BLANK labeling template for your hand-labeled gold set.

You fill it in yourself by reading each report. Do not look at the tool's output while
labeling, and do not let Claude fill it in: a model grading its own answers proves nothing.

Run: python -m eval.make_template --limit 25
Then edit data/gold/gold_labels.template.json and save it as data/gold/gold_labels.json.
"""
import argparse
import json

from src import config
from src.clean import clean_report, load_cached

BLANK = {
    "disease": "", "countries": [], "onset_or_notification_date": "",
    "cases_total": "", "deaths_total": "", "event_stage": "",
    "who_risk_assessment": "", "who_advice": "", "priority": "",
}
HELP = {
    "_how_to_fill": "Use 'not_stated' where the report is silent. cases_total/deaths_total: digits only. "
                    "event_stage: new_event|ongoing|update|closing|not_stated. priority: high|medium|low "
                    "for the profile in config/country_profile.yaml. For the two free-text fields, "
                    "write the real text or 'not_stated'.",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=25)
    args = parser.parse_args()
    items = load_cached(config.RAW_DIR)[: args.limit]
    template = dict(HELP)
    for item in items:
        rep = clean_report(item)
        template[rep["id"]] = {"_title": rep["title"], "_url": rep["url"], **BLANK}
    out = config.GOLD_PATH.with_name("gold_labels.template.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(template, indent=2, ensure_ascii=False))
    print(f"wrote {out} with {len(items)} reports. Fill it in by hand, then save as gold_labels.json")


if __name__ == "__main__":
    main()
