import logging
import re

from src.highlight import FIELD_COLORS, collect_spans, highlight_report, legend_html, locate, render_html
from tests.conftest import GOOD_FIELDS, REPORT


def record(**field_overrides):
    return {"id": "2026-DON999", "fields": {**GOOD_FIELDS, **field_overrides}}


def test_locate_exact_and_loose():
    text = "WHO said the risk is “high” – and\nrising  fast."
    assert locate(text, 'the risk is "high" - and rising fast') is not None   # curly quotes, dash, newline, double space
    assert locate(text, "WHO said") == (0, 8)
    assert locate(text, "not in the text") is None
    assert locate(text, "   ") is None


def test_every_field_with_a_quote_gets_its_own_colour_mark():
    html = highlight_report(record(), REPORT["text"])[0]
    for name, color in FIELD_COLORS.items():
        has_quote = GOOD_FIELDS[name]["value"] != "not_stated"
        assert (color in html) == has_quote, name  # no quote (not_stated) -> colour never used


def test_overlapping_quotes_show_stripes_with_both_field_names():
    # cases_total and countries share the words "Chad reported 1,204 cases"
    html = render_html(REPORT["text"], collect_spans(record()["fields"], REPORT["text"])[0])
    assert "linear-gradient" in html
    assert re.search(r'title="[^"]*countries[^"]*cases_total|title="[^"]*cases_total[^"]*countries', html)


def test_report_text_is_escaped_so_html_cannot_be_injected():
    evil = "Chad <script>alert(1)</script> reported $5 cases & more"
    fields = {"disease": {"value": "x", "evidence_quote": "reported"}}
    html = highlight_report({"id": "t", "fields": fields}, evil)[0]
    assert "<script>" not in html and "&lt;script&gt;" in html and "&amp;" in html and "&#36;5" in html
    assert "\n" not in html  # one line, so markdown cannot split the HTML block


def test_missing_quote_is_unhighlighted_listed_and_logged(caplog):
    bad = record(who_advice={"value": "x", "evidence_quote": "This sentence is not in the report."})
    with caplog.at_level(logging.WARNING, logger="don_triage.highlight"):
        html, missing = highlight_report(bad, REPORT["text"])
    assert missing == [("who_advice", "This sentence is not in the report.")]
    assert FIELD_COLORS["who_advice"] not in html           # nothing highlighted for it
    assert "WHO advises against any restrictions" in html   # but the text is still shown
    assert "not found verbatim" in caplog.text and "2026-DON999" in caplog.text


def test_malformed_record_never_crashes_the_page(caplog):
    with caplog.at_level(logging.WARNING, logger="don_triage.highlight"):
        html, missing = highlight_report({"id": "broken"}, "Some report text.")  # no "fields" key
    assert "Some report text." in html and missing == []
    assert "could not highlight" in caplog.text


def test_legend_lists_every_field():
    html = legend_html({"disease": "Disease"})
    assert html.count("border-radius:3px") == len(FIELD_COLORS) and "Disease" in html
