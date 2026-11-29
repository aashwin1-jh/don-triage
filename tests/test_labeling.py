import csv
import json

import pytest

from eval import make_template
from eval.csv_to_gold import convert
from tests.test_eval import RAW


@pytest.fixture
def raw_dir(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    for rid, item in RAW.items():
        (raw / f"{rid}.json").write_text(json.dumps(item))
    monkeypatch.setattr(make_template.config, "RAW_DIR", raw)
    return raw


def test_template_csv_and_packet_contain_reports_but_no_model_output(tmp_path, raw_dir):
    reports = make_template.select_reports(["2026-DON999"])
    make_template.write_csv(reports, tmp_path / "t.csv")
    make_template.write_packet(reports, tmp_path / "p.html")
    rows = list(csv.DictReader((tmp_path / "t.csv").open(encoding="utf-8-sig")))
    assert list(rows[0]) == make_template.COLUMNS and rows[0]["id"] == "2026-DON999"
    assert rows[0]["cases_total"] == ""                       # blank for you to fill
    packet = (tmp_path / "p.html").read_text()
    assert "Chad reported 1,204 cases" in packet               # full text to read
    assert "evidence_quote" not in packet and "priority high" not in packet.lower()  # blind labeling


def test_missing_id_stops_with_a_clear_message(raw_dir):
    with pytest.raises(SystemExit, match="Not cached yet"):
        make_template.select_reports(["2026-DON000"])


def write_sheet(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=make_template.COLUMNS)
        w.writeheader()
        w.writerows(rows)


GOOD_ROW = {"id": "2026-DON999", "title": "t", "url": "u", "disease": "Cholera", "countries": "Chad; Niger",
            "onset_or_notification_date": "not_stated", "cases_total": "1,204", "deaths_total": "4.0",
            "event_stage": "Ongoing", "who_risk_assessment": "national high, global low",
            "who_advice": "not_stated", "priority": "High", "notes": "two totals; used later"}


def test_valid_sheet_converts_cleanly(tmp_path):
    write_sheet(tmp_path / "g.csv", [GOOD_ROW])
    gold, errors = convert(tmp_path / "g.csv")
    g = gold["2026-DON999"]
    assert errors == {}
    assert g["countries"] == ["Chad", "Niger"] and g["cases_total"] == "1204" and g["deaths_total"] == "4"
    assert g["event_stage"] == "ongoing" and g["priority"] == "high" and g["who_advice"] == "not_stated"
    assert g["_notes"].startswith("two totals")


def test_blanks_and_bad_values_are_reported_and_nothing_slips_through(tmp_path):
    bad = {**GOOD_ROW, "cases_total": "about 50", "event_stage": "spreading", "priority": "urgent", "disease": ""}
    write_sheet(tmp_path / "g.csv", [bad, {**GOOD_ROW}])
    _, errors = convert(tmp_path / "g.csv")
    problems = " | ".join(p for ps in errors.values() for p in ps)
    assert "cases_total" in problems and "event_stage" in problems and "priority" in problems
    assert "disease: blank" in problems and "duplicate id" in problems


def test_not_stated_countries_becomes_empty_list(tmp_path):
    write_sheet(tmp_path / "g.csv", [{**GOOD_ROW, "countries": "not_stated"}])
    gold, errors = convert(tmp_path / "g.csv")
    assert errors == {} and gold["2026-DON999"]["countries"] == []
