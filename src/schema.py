"""A3: the fixed form. Every field carries a value AND the exact quote that proves it.

"not_stated" is a valid answer; when a value is not_stated the quote must be empty.
`report_date` is deliberately absent: it comes from WHO metadata, not from the model.
"""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

NOT_STATED = "not_stated"
EVENT_STAGES = ("new_event", "ongoing", "update", "closing", NOT_STATED)
NUMBER_RE = re.compile(r"\d(?:[\d, ]*\d)?")  # digits, optionally with thousands separators


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a made-up field fails validation


class TextField(_Strict):
    value: str
    evidence_quote: str

    def quotes(self) -> list:
        return [self.evidence_quote] if self.evidence_quote.strip() else []

    def is_not_stated(self) -> bool:
        return self.value.strip() == NOT_STATED


class ListField(_Strict):
    value: list[str]  # empty list means not stated
    evidence_quotes: list[str]

    def quotes(self) -> list:
        return [q for q in self.evidence_quotes if q.strip()]

    def is_not_stated(self) -> bool:
        return not self.value


class NumberField(_Strict):
    value: str  # digits as written in the report (e.g. "1,234") or "not_stated"
    evidence_quote: str

    @field_validator("value")
    @classmethod
    def _digits_or_not_stated(cls, v: str) -> str:
        v = v.strip()
        if v != NOT_STATED and not NUMBER_RE.fullmatch(v):
            raise ValueError(f"must be digits or '{NOT_STATED}', got {v!r}")
        return v

    def as_int(self):
        """The number as an int, or None when not stated."""
        return None if self.is_not_stated() else int(re.sub(r"[, ]", "", self.value))

    def quotes(self) -> list:
        return [self.evidence_quote] if self.evidence_quote.strip() else []

    def is_not_stated(self) -> bool:
        return self.value == NOT_STATED


class StageField(_Strict):
    value: Literal["new_event", "ongoing", "update", "closing", "not_stated"]
    evidence_quote: str

    def quotes(self) -> list:
        return [self.evidence_quote] if self.evidence_quote.strip() else []

    def is_not_stated(self) -> bool:
        return self.value == NOT_STATED


class ExtractedFields(_Strict):
    """The ~8 fields the Extractor must fill from one report."""

    disease: TextField
    countries: ListField
    onset_or_notification_date: TextField
    cases_total: NumberField
    deaths_total: NumberField
    event_stage: StageField
    who_risk_assessment: TextField
    who_advice: TextField


FIELD_NAMES = list(ExtractedFields.model_fields)
NUMBER_FIELDS = ("cases_total", "deaths_total")


class TriageOutput(_Strict):
    """Agent 3's draft. Always labelled DRAFT; a human decides."""

    priority: Literal["high", "medium", "low"]
    rationale: str  # max two sentences, must refer to record fields
    follow_up: str  # one sentence
    fields_cited: list[Literal[
        "disease", "countries", "onset_or_notification_date", "cases_total",
        "deaths_total", "event_stage", "who_risk_assessment", "who_advice",
    ]]

    @field_validator("fields_cited")
    @classmethod
    def _must_cite(cls, v: list) -> list:
        if not v:
            raise ValueError("rationale must cite at least one record field")
        return v


class Level2Verdict(_Strict):
    """Opus's judgement on one flagged field."""

    verdict: Literal["supported", "not_supported", "unclear"]
    reason: str  # one sentence


def sample_extracted() -> ExtractedFields:
    """A tiny valid example (used in tests and docs)."""
    return ExtractedFields.model_validate({
        "disease": {"value": "Cholera", "evidence_quote": "an outbreak of cholera"},
        "countries": {"value": ["Chad"], "evidence_quotes": ["reported in Chad"]},
        "onset_or_notification_date": {"value": NOT_STATED, "evidence_quote": ""},
        "cases_total": {"value": "120", "evidence_quote": "120 cases"},
        "deaths_total": {"value": NOT_STATED, "evidence_quote": ""},
        "event_stage": {"value": "ongoing", "evidence_quote": "the outbreak is ongoing"},
        "who_risk_assessment": {"value": NOT_STATED, "evidence_quote": ""},
        "who_advice": {"value": NOT_STATED, "evidence_quote": ""},
    })
