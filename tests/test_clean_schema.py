import pytest
from pydantic import ValidationError

from src.clean import clean_report, html_to_text
from src.schema import ExtractedFields, NumberField, sample_extracted
from tests.conftest import GOOD_FIELDS


def test_clean_report_has_text_and_no_tags():
    item = {"id": "X", "title": "Cholera - Chad", "date": "2026-07-25T10:00:00Z", "url": "u",
            "sections": {"Summary": "<p>Chad reported <b>12</b> cases.</p><script>x()</script>",
                         "Advice": "<ul><li>Wash hands</li><li>Boil water</li></ul>"}}
    out = clean_report(item)
    assert out["text"] and "<" not in out["text"] and "x()" not in out["text"]
    assert "Chad reported 12 cases." in out["text"]  # inline tags do not break sentences
    assert "- Wash hands" in out["text"]
    assert out["date"] == "2026-07-25"


def test_html_to_text_empty():
    assert html_to_text("") == ""


def test_valid_record_validates():
    assert ExtractedFields.model_validate(GOOD_FIELDS).cases_total.as_int() == 1204
    assert sample_extracted().deaths_total.is_not_stated()


def test_made_up_field_fails():
    with pytest.raises(ValidationError):
        ExtractedFields.model_validate({**GOOD_FIELDS, "mystery": {"value": "x", "evidence_quote": ""}})


def test_number_must_be_digits_or_not_stated():
    with pytest.raises(ValidationError):
        NumberField(value="about fifty", evidence_quote="about fifty cases")
    assert NumberField(value="not_stated", evidence_quote="").as_int() is None
