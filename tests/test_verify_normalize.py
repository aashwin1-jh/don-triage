from src import normalize
from src.schema import Level2Verdict
from src.verify import level1, verify
from tests.conftest import FakeClient, fields_with


def test_correct_record_passes(report):
    result = verify(report, fields_with(), use_level2=False)
    assert result["passed"] and result["problems"] == []


def test_invented_quote_fails(report):
    bad = fields_with(who_advice={"value": "Close borders",
                                  "evidence_quote": "WHO recommends closing all borders immediately."})
    result = verify(report, bad, use_level2=False)
    assert not result["passed"]
    assert any("quote not found" in p for p in result["problems"])


def test_wrong_number_fails(report):
    bad = fields_with(deaths_total={"value": "40", "evidence_quote": "including 4 deaths"})
    result = verify(report, bad, use_level2=False)
    assert not result["passed"]
    assert any("deaths_total" in p for p in result["problems"])


def test_not_stated_with_quote_is_a_hard_failure(report):
    bad = fields_with(onset_or_notification_date={"value": "not_stated", "evidence_quote": "1 July"})
    hard, _ = level1(report["text"], bad)
    assert any(p["field"] == "onset_or_notification_date" for p in hard)


def test_value_without_quote_fails(report):
    bad = fields_with(deaths_total={"value": "4", "evidence_quote": ""})
    assert not verify(report, bad, use_level2=False)["passed"]


def test_thousands_separator_and_curly_quotes_are_tolerated(report):
    ok = fields_with(cases_total={"value": "1204", "evidence_quote": "Chad reported 1,204 cases"})
    assert verify(report, ok, use_level2=False)["passed"]


def test_level2_can_rescue_a_soft_flag_but_not_a_hard_one(report):
    words = fields_with(deaths_total={"value": "4", "evidence_quote": "including 4 deaths"},
                        cases_total={"value": "1", "evidence_quote": "The outbreak is ongoing."})
    # cases_total=1 is not digits in its quote -> soft flag -> Level 2 decides
    yes = FakeClient(lambda fmt, kw: Level2Verdict(verdict="supported", reason="ok"))
    no = FakeClient(lambda fmt, kw: Level2Verdict(verdict="not_supported", reason="no"))
    assert verify(report, words, client=yes)["passed"]
    failed = verify(report, words, client=no)
    assert not failed["passed"] and failed["level2_calls"] == 1


def test_five_variants_map_to_one_canonical_name(tmp_output):
    variants = ["Ebola virus disease", "EVD", "ebola", "  Ebola   Virus Disease ", "Bundibugyo virus disease"]
    assert {normalize.normalize_disease(v) for v in variants} == {"Ebola disease"}


def test_trailing_parenthetical_note_is_ignored_but_inner_parens_are_kept(tmp_output):
    assert normalize.normalize_disease(
        "Ebola disease caused by Bundibugyo virus (Bundibugyo virus disease, BVD)") == "Ebola disease"
    assert normalize.normalize_disease(
        "Circulating vaccine-derived poliovirus type 1 (cVDPV1)") == "Poliomyelitis"
    assert normalize.normalize_disease("Influenza A(H5N1)") == "Avian influenza A(H5N1)"  # no space: untouched


def test_unknown_name_is_logged_not_guessed(tmp_output):
    assert normalize.normalize_disease("Zorblax fever") == "Zorblax fever"
    normalize.normalize_disease("Zorblax fever")  # second time: not duplicated
    assert (tmp_output / "unmapped_names.txt").read_text().splitlines() == ["diseases: Zorblax fever"]


def test_country_aliases(tmp_output):
    assert normalize.normalize_country("Turkey") == "Türkiye"
    assert normalize.normalize_country("DRC") == "Democratic Republic of the Congo"
