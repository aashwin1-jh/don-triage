from eval.run_eval import evaluate, to_markdown
from tests.conftest import GOOD_FIELDS, fields_with

RAW = {"2026-DON999": {
    "id": "2026-DON999", "title": "Cholera - Chad", "date": "2026-07-25T00:00:00Z", "url": "u",
    "sections": {
        "Summary": "<p>Chad reported 1,204 cases of cholera, including 4 deaths. The outbreak is ongoing.</p>",
        "Assessment": "<p>WHO assesses the national risk as high and the global risk as low.</p>",
        "Advice": "<p>WHO advises against any restrictions on travel or trade.</p>"}}}

GOLD = {"2026-DON999": {
    "disease": "cholera", "countries": ["Chad"], "onset_or_notification_date": "not_stated",
    "cases_total": "1204", "deaths_total": "not_stated",  # tool says 4 -> made-up number
    "event_stage": "ongoing", "who_risk_assessment": "x", "who_advice": "x", "priority": "high"}}


def record(fields):
    return {"id": "2026-DON999", "status": "verified", "models": {"extract": "m"},
            "fields": fields.model_dump(),
            "triage": {"priority": "high"}}


def test_metrics_with_one_made_up_number():
    res = evaluate([record(fields_with())], GOLD, RAW)
    assert res["gold_size"] == 1
    assert res["field_accuracy"]["cases_total"] == 100.0
    assert res["field_accuracy"]["deaths_total"] == 0.0
    assert res["made_up_counts"] == [1, 2]          # 2 numbers given, 1 where gold says not_stated
    assert res["abstention_counts"] == [1, 2]       # gold not_stated: deaths (missed), onset date (kept)
    assert res["quote_counts"][0] == res["quote_counts"][1] > 0  # every quote is an exact substring
    assert res["triage_counts"] == [1, 1]
    assert [m["field"] for m in res["mismatches"]] == ["deaths_total"]
    assert "Made-up-number rate" in to_markdown(res)


def test_fallback_is_attributed_and_warned_about():
    clean = evaluate([record(fields_with())], GOLD, RAW)
    assert clean["extract_fallbacks"] == 0 and clean["models"] == ["m"]
    assert "Warning" not in to_markdown(clean)

    rec = record(fields_with())
    rec["served_by"] = {"extract": "fallback-model"}
    res = evaluate([rec], GOLD, RAW)
    assert res["models"] == ["fallback-model"] and res["requested_models"] == ["m"]
    assert res["extract_fallbacks"] == 1
    assert "Do not use these numbers for a model-vs-model comparison" in to_markdown(res)


def test_invented_quote_lowers_quote_validity():
    bad = fields_with(who_advice={"value": "x", "evidence_quote": "This sentence is not in the report."})
    res = evaluate([record(bad)], GOLD, RAW)
    assert res["quote_counts"][0] == res["quote_counts"][1] - 1


def test_reports_not_in_gold_are_ignored():
    rec = record(fields_with())
    rec["id"] = "2026-DON000"
    assert evaluate([rec], GOLD, RAW)["gold_size"] == 0
