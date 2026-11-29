import json

from src import config
from src.pipeline import process_report
from src.schema import ExtractedFields, Level2Verdict, TriageOutput
from tests.conftest import FakeClient, fields_with

BAD = {"who_advice": {"value": "Close borders", "evidence_quote": "WHO recommends closing borders."}}


def scripted(extract_results, served_model=None):
    """Fake model: successive extractor answers, fixed triage and Level 2 answers."""
    queue = list(extract_results)

    def script(fmt, kwargs):
        if fmt is ExtractedFields:
            return queue.pop(0)
        if fmt is TriageOutput:
            return TriageOutput(priority="high", rationale="cases_total is large.",
                                follow_up="Check travel links.", fields_cited=["cases_total"])
        return Level2Verdict(verdict="supported", reason="ok")
    return FakeClient(script, served_model=served_model)


def test_good_record_is_verified_and_triaged(report, tmp_output):
    rec = process_report(report, client=scripted([fields_with()]))
    assert rec["status"] == "verified" and rec["verification"]["attempts"] == 1
    assert rec["triage"]["priority"] == "high" and rec["triage"]["label"].startswith("DRAFT")
    assert rec["normalized"]["countries"] == ["Chad"]


def test_failure_retries_once_with_reasons_then_passes(report, tmp_output):
    client = scripted([fields_with(**BAD), fields_with()])
    rec = process_report(report, client=client)
    assert rec["status"] == "verified" and rec["verification"]["attempts"] == 2
    retry_prompt = [c for c in client.calls if c["output_format"] is ExtractedFields][1]["messages"][0]["content"]
    assert "quote not found" in retry_prompt  # Agent 1 was told what failed


def test_two_failures_mark_needs_human_and_skip_triage(report, tmp_output):
    client = scripted([fields_with(**BAD), fields_with(**BAD)])
    rec = process_report(report, client=client)
    assert rec["status"] == "needs_human" and rec["triage"] is None
    assert not any(c["output_format"] is TriageOutput for c in client.calls)


def test_audit_log_has_one_line_per_call(report, tmp_output):
    process_report(report, client=scripted([fields_with()]))
    lines = [json.loads(x) for x in config.AUDIT_LOG_PATH.read_text().splitlines()]
    assert [x["step"] for x in lines] == ["extract", "triage"]
    assert all(x["report_id"] == report["id"] and x["input_tokens"] == 100 for x in lines)


def test_record_stores_who_actually_answered(report, tmp_output):
    plain = process_report(report, client=scripted([fields_with()]))
    assert plain["served_by"] == {"extract": config.EXTRACT_MODEL, "triage": config.MODEL_DEFAULT}

    fell_back = process_report(report, client=scripted([fields_with()], served_model="some-fallback-model"))
    assert fell_back["models"]["extract"] == config.EXTRACT_MODEL        # what was requested
    assert fell_back["served_by"]["extract"] == "some-fallback-model"    # what really answered
    assert fell_back["served_by"]["triage"] == "some-fallback-model"
    assert fell_back["verification"]["level2_served_by"] == []           # no Level 2 call was needed
    log = [json.loads(x) for x in config.AUDIT_LOG_PATH.read_text().splitlines()]
    assert [x["fallback_used"] for x in log[-2:]] == [True, True]


def test_retry_keeps_the_retrys_served_by(report, tmp_output):
    """The record keeps the retry's fields, so served_by must come from the retry too."""
    models = iter(["first-model", "retry-model"])

    class Switching(FakeClient):  # first extract answered by one model, the retry by another
        def _handler(self, script):
            inner = super()._handler(script)

            def parse(**kwargs):
                resp = inner(**kwargs)
                if kwargs["output_format"] is ExtractedFields:
                    resp.model = next(models)
                return resp
            return parse

    queue = [fields_with(**BAD), fields_with()]

    def script(fmt, kwargs):
        if fmt is ExtractedFields:
            return queue.pop(0)
        if fmt is TriageOutput:
            return TriageOutput(priority="low", rationale="cases_total.", follow_up="x", fields_cited=["cases_total"])
        return Level2Verdict(verdict="supported", reason="ok")

    rec = process_report(report, client=Switching(script))
    assert rec["verification"]["attempts"] == 2 and rec["served_by"]["extract"] == "retry-model"


def test_no_sampling_params_and_fallback_only_for_supported_models(report, tmp_output):
    client = scripted([fields_with()])
    process_report(report, client=client)
    for call in client.calls:
        assert "temperature" not in call and "thinking" not in call
    haiku = scripted([fields_with()])
    process_report(report, client=haiku, extract_model=config.MODEL_FAST)
    assert "fallbacks" not in haiku.calls[0]  # Haiku 5.5 has no server-side fallback
    assert client.calls[0].get("fallbacks") == "default"
