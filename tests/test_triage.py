from src.schema import TriageOutput
from src.triage import rationale_problems, strip_label, triage
from tests.conftest import FakeClient

RECORD = {"id": "2026-DON999", "report_date": "2026-07-25",
          "normalized": {"disease": "Cholera", "countries": ["Chad"]},
          "fields": {n: {"value": "not_stated", "evidence_quote": ""} for n in (
              "disease", "onset_or_notification_date", "cases_total", "deaths_total",
              "event_stage", "who_risk_assessment", "who_advice")} | {"countries": {"value": ["Chad"], "evidence_quotes": []}}}
PROFILE = {"name": "test"}
SHORT = "cases_total is not_stated, which limits the assessment. Cholera is a priority disease in the profile."
LONG = ("DRAFT for human review: The record shows cholera in Chad. Cases are not stated. Deaths are not stated. "
        "The profile lists cholera as a priority disease, so the event matters.")


def answers(*rationales):
    queue = list(rationales)
    return FakeClient(lambda fmt, kw: TriageOutput(priority="medium", rationale=queue.pop(0),
                                                   follow_up="Check next week.", fields_cited=["cases_total"]))


def test_length_rule():
    assert rationale_problems(SHORT) == []
    assert "sentences" in rationale_problems(LONG)[0]
    assert any("words" in p for p in rationale_problems("word " * 61))
    assert rationale_problems("Influenza A(H5N1) in the U.S. matters. It is on the list.") == []  # abbreviations


def test_label_prefix_is_stripped():
    assert strip_label("DRAFT for human review: Cases are high.") == "Cases are high."
    assert strip_label("Cases are high.") == "Cases are high."


def test_too_long_retries_once_with_the_reason(tmp_output):
    client = answers(LONG, SHORT)
    out = triage(RECORD, PROFILE, client=client)
    assert out["rationale"] == SHORT and "length_warning" not in out and out["label"].startswith("DRAFT")
    assert len(client.calls) == 2 and "broke the length rule" in client.calls[1]["messages"][0]["content"]


def test_still_too_long_is_kept_whole_and_flagged(tmp_output):
    out = triage(RECORD, PROFILE, client=answers(LONG, LONG))
    assert out["rationale"] == strip_label(LONG)   # never cut mid-thought
    assert "sentences" in out["length_warning"]
