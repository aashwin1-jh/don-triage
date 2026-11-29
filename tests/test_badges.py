import json

import pytest

from eval.run_eval import to_markdown
from scripts.make_badge import END, START, make_badges, read_results, update_readme


def test_green_when_thresholds_met_yellow_otherwise_never_red():
    good = make_badges(94, 0, 25)
    assert good[0].endswith("-brightgreen)") and good[1].endswith("-brightgreen)") and good[2].endswith("-blue)")
    mixed = make_badges(89.9, 2.5, 20)
    assert mixed[0].endswith("-yellow)") and mixed[1].endswith("-yellow)")
    assert make_badges(90, 2, 5)[0].endswith("-brightgreen)") and make_badges(90, 2, 5)[1].endswith("-brightgreen)")  # boundaries
    assert make_badges(None, None, None)[0].endswith("-yellow)")
    assert not any("red" in b.replace("brightgreen", "") for b in make_badges(0, 100, 1))


def test_urls_match_the_shields_io_static_format():
    acc, made_up, gold = make_badges(94, 0, 25)
    assert acc == "![Field accuracy](https://img.shields.io/badge/field%20accuracy-94%25-brightgreen)"
    assert made_up == "![Made-up numbers](https://img.shields.io/badge/made--up%20numbers-0%25-brightgreen)"
    assert gold == "![Gold set](https://img.shields.io/badge/gold%20set-25%20reports-blue)"
    assert "87.5%25" in make_badges(87.5, 0, 1)[0]


def test_reads_json_and_falls_back_to_the_markdown_table(tmp_path):
    res = {"overall_field_accuracy": 92.5, "made_up_number_rate": 1.0, "gold_size": 25}
    j = tmp_path / "results.json"
    j.write_text(json.dumps(res))
    assert read_results(j, tmp_path / "none.md") == (92.5, 1.0, 25)
    full = {"gold_size": 25, "needs_human": 0, "models": ["m"], "requested_models": ["m"], "extract_fallbacks": 0,
            "field_accuracy": {"disease": 92.5}, "overall_field_accuracy": 92.5, "made_up_number_rate": 1.0,
            "made_up_counts": [1, 100], "abstention_accuracy": 90.0, "abstention_counts": [9, 10],
            "quote_validity": 100.0, "quote_counts": [5, 5], "triage_agreement": 80.0, "triage_counts": [4, 5],
            "mismatches": []}
    md = tmp_path / "results.md"
    md.write_text(to_markdown(full))
    assert read_results(tmp_path / "missing.json", md) == (92.5, 1.0, 25)


def test_no_results_exits_with_a_clear_message(tmp_path):
    with pytest.raises(SystemExit) as err:
        read_results(tmp_path / "a.json", tmp_path / "b.md")
    assert "eval.run_eval" in str(err.value)


def test_readme_block_is_inserted_under_the_title_then_replaced_not_duplicated():
    readme = "# DON Triage\n\nIntro text.\n"
    once = update_readme(readme, "BADGES-1")
    assert once.splitlines()[0] == "# DON Triage" and once.splitlines()[2] == START
    assert once.index(START) < once.index("Intro text.")
    twice = update_readme(once, "BADGES-2")
    assert twice.count(START) == 1 and "BADGES-2" in twice and "BADGES-1" not in twice and twice.count("Intro text.") == 1
    assert END in twice
