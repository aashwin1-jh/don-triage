"""Shared test helpers: a sample report, a good record, and a scripted fake Claude client."""
from types import SimpleNamespace

import pytest

from src import config
from src.schema import ExtractedFields

REPORT = {
    "id": "2026-DON999",
    "title": "Cholera - Chad",
    "date": "2026-07-25",
    "url": "https://www.who.int/emergencies/disease-outbreak-news/item/2026-DON999",
    "text": (
        "Cholera - Chad\n\nSummary\n"
        "Between 1 and 20 July 2026, Chad reported 1,204 cases of cholera, including 4 deaths. "
        "The outbreak is ongoing.\n\nWHO risk assessment\n"
        "WHO assesses the national risk as high and the global risk as low.\n\n"
        "WHO advice\nWHO advises against any restrictions on travel or trade."
    ),
}

GOOD_FIELDS = {
    "disease": {"value": "Cholera", "evidence_quote": "1,204 cases of cholera"},
    "countries": {"value": ["Chad"], "evidence_quotes": ["Chad reported 1,204 cases"]},
    "onset_or_notification_date": {"value": "not_stated", "evidence_quote": ""},
    "cases_total": {"value": "1,204", "evidence_quote": "Chad reported 1,204 cases of cholera"},
    "deaths_total": {"value": "4", "evidence_quote": "including 4 deaths"},
    "event_stage": {"value": "ongoing", "evidence_quote": "The outbreak is ongoing."},
    "who_risk_assessment": {"value": "National risk high; global risk low",
                            "evidence_quote": "WHO assesses the national risk as high and the global risk as low."},
    "who_advice": {"value": "No travel or trade restrictions",
                   "evidence_quote": "WHO advises against any restrictions on travel or trade."},
}


def fields_with(**overrides) -> ExtractedFields:
    """GOOD_FIELDS with some fields replaced."""
    data = {**GOOD_FIELDS, **overrides}
    return ExtractedFields.model_validate(data)


class FakeClient:
    """Stands in for anthropic.Anthropic; `script(output_format, kwargs)` returns the parsed object."""

    def __init__(self, script, served_model=None):
        self.calls = []
        self.served_model = served_model  # pretend a fallback model answered
        handler = self._handler(script)
        self.messages = SimpleNamespace(parse=handler)
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=handler))

    def _handler(self, script):
        def parse(**kwargs):
            self.calls.append(kwargs)
            parsed = script(kwargs["output_format"], kwargs)
            return SimpleNamespace(
                parsed_output=parsed, stop_reason="end_turn",
                model=self.served_model or kwargs["model"],
                usage=SimpleNamespace(input_tokens=100, output_tokens=50), _request_id="req_fake")
        return parse


@pytest.fixture
def report():
    return dict(REPORT)


@pytest.fixture(autouse=True)
def tmp_output(tmp_path, monkeypatch):
    """Point every output path at a temp folder so tests never touch real data."""
    out = tmp_path / "output"
    monkeypatch.setattr(config, "OUTPUT_DIR", out)
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", out / "audit_log.jsonl")
    monkeypatch.setattr(config, "RECORDS_PATH", out / "records.json")
    monkeypatch.setattr(config, "UNMAPPED_PATH", out / "unmapped_names.txt")
    monkeypatch.setattr(config, "BRIEFING_PATH", out / "briefing.md")
    return out
