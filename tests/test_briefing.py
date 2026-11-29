import json

import pytest

from src import config
from src.briefing import SYSTEM_PROMPT, BriefingOutput, check_briefing, event_view, write_briefing
from src.pipeline import run
from src.schema import ExtractedFields, Level2Verdict, TriageOutput
from tests.conftest import FakeClient, fields_with

GOOD = ("This run covers 3 events. Two of them have a draft priority of high. "
        "Cholera in Chad has deaths_total not_stated, and Mpox has countries and cases_total not_stated.")


def rec(disease, countries, cases, deaths, stage, priority, status="verified"):
    ns = {"value": "not_stated", "evidence_quote": ""}
    one = lambda v: ns if v == "not_stated" else {"value": v, "evidence_quote": "q"}  # noqa: E731
    return {"status": status, "normalized": {"disease": disease, "countries": countries},
            "triage": {"priority": priority} if priority else None,
            "report_text": "SECRET FULL REPORT TEXT",
            "fields": {"cases_total": one(cases), "deaths_total": one(deaths), "event_stage": one(stage)}}


RECORDS = [
    rec("Cholera", ["Chad"], "100", "not_stated", "ongoing", "high"),
    rec("Measles", ["Canada", "Mexico"], "50", "0", "update", "high"),
    rec("Mpox", [], "not_stated", "2", "new_event", "medium"),
    rec("Ebola disease", ["Kenya"], "9", "2", "ongoing", None, status="needs_human"),  # must be excluded
]


def writer(*answers):
    """Fake model that returns the given briefings in order."""
    queue = list(answers)
    return FakeClient(lambda fmt, kw: BriefingOutput(briefing=queue.pop(0)))


def test_briefing_states_the_right_counts_and_is_saved(tmp_output):
    client = writer(GOOD)
    text = write_briefing(RECORDS, client=client)
    assert text == GOOD and config.BRIEFING_PATH.read_text().strip() == GOOD
    views = [event_view(r) for r in RECORDS if r["status"] == "verified"]
    assert check_briefing(text, views) == []          # says 3 events and 2 high
    assert len(client.calls) == 1                     # one call for the whole run, not per record


def test_writer_sees_only_the_six_fields_of_verified_records(tmp_output):
    client = writer(GOOD)
    write_briefing(RECORDS, client=client)
    sent = client.calls[0]["messages"][0]["content"]
    assert "SECRET FULL REPORT TEXT" not in sent and "Ebola" not in sent   # no report text, no needs_human
    views = json.loads(sent.split("<records>")[1].split("</records>")[0])
    assert len(views) == 3
    assert all(set(v) == {"disease", "countries", "cases_total", "deaths_total", "event_stage", "draft_priority"}
               for v in views)


def test_system_prompt_carries_the_three_hard_rules():
    assert "ONLY the fields given" in SYSTEM_PROMPT
    assert "Never add outside facts" in SYSTEM_PROMPT
    assert "Never make a recommendation" in SYSTEM_PROMPT and "State counts" in SYSTEM_PROMPT


def test_wrong_counts_trigger_one_retry_with_the_reasons(tmp_output):
    wrong = "There are 5 events. Only 1 is high priority. Nothing else stands out."
    client = writer(wrong, GOOD)
    assert write_briefing(RECORDS, client=client) == GOOD
    retry = client.calls[1]["messages"][0]["content"]
    assert "failed these checks" in retry and "number of events (3)" in retry


def test_still_wrong_after_retry_is_saved_with_a_visible_warning(tmp_output):
    wrong = "There are 5 events. Only 1 is high priority. Nothing else stands out."
    text = write_briefing(RECORDS, client=writer(wrong, wrong))
    assert text.startswith("> Warning: automatic check failed")
    assert config.BRIEFING_PATH.read_text().startswith("> Warning")


@pytest.mark.parametrize("text,ok", [
    ("Only one sentence about 3 events and 2 high.", False),
    ("Three events. Two are high. Gaps exist. Fine. Ok. Too many.", False),
    ("There are three events. Two are high priority. Mpox lacks cases_total.", True),
])
def test_check_counts_and_sentence_range(text, ok):
    views = [event_view(r) for r in RECORDS if r["status"] == "verified"]
    assert (check_briefing(text, views) == []) == ok


def test_no_verified_records_means_no_call_and_no_file(tmp_output):
    client = writer(GOOD)
    assert write_briefing([RECORDS[3]], client=client) is None
    assert client.calls == [] and not config.BRIEFING_PATH.exists()


def test_pipeline_run_writes_briefing_once_after_triage(tmp_path, tmp_output, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    for n in ("A", "B"):
        (raw / f"2026-DON{n}.json").write_text(json.dumps({
            "id": f"2026-DON{n}", "title": "Cholera - Chad", "date": f"2026-07-2{ord(n) - 64}T00:00:00Z", "url": "u",
            "sections": {
                "Summary": "<p>Chad reported 1,204 cases of cholera, including 4 deaths. The outbreak is ongoing.</p>",
                "Assessment": "<p>WHO assesses the national risk as high and the global risk as low.</p>",
                "Advice": "<p>WHO advises against any restrictions on travel or trade.</p>"}}))
    monkeypatch.setattr(config, "RAW_DIR", raw)

    def script(fmt, kw):
        if fmt is ExtractedFields:
            return fields_with()
        if fmt is TriageOutput:
            return TriageOutput(priority="high", rationale="cases_total.", follow_up="x", fields_cited=["cases_total"])
        if fmt is BriefingOutput:
            return BriefingOutput(briefing="This run has 2 events. Both, so 2, are draft high priority. No key field is not_stated.")
        return Level2Verdict(verdict="supported", reason="ok")

    client = FakeClient(script)
    run(limit=2, client=client)
    briefing_calls = [c for c in client.calls if c["output_format"] is BriefingOutput]
    assert len(briefing_calls) == 1 and config.BRIEFING_PATH.exists()
    # and it is opt-out
    config.BRIEFING_PATH.unlink()
    client2 = FakeClient(script)
    run(limit=2, force=True, client=client2, briefing=False)
    assert not config.BRIEFING_PATH.exists()
