from src.riskview import BASIS_DEATHS, BASIS_RISK, build_figure, build_points, severity


def rec(deaths="not_stated", cases="not_stated", risk="not_stated", countries=("Chad",), priority="high", title="T"):
    ns = {"value": "not_stated", "evidence_quote": ""}
    return {"title": title, "report_date": "2026-11-01", "normalized": {"disease": "Cholera"},
            "triage": {"priority": priority} if priority else None,
            "fields": {"deaths_total": {"value": deaths, "evidence_quote": ""} if deaths != "not_stated" else ns,
                       "cases_total": {"value": cases, "evidence_quote": ""} if cases != "not_stated" else ns,
                       "who_risk_assessment": {"value": risk, "evidence_quote": ""} if risk != "not_stated" else ns,
                       "countries": {"value": list(countries), "evidence_quotes": []}}}


def test_deaths_drive_the_score_on_a_log_scale():
    assert severity(rec(deaths="0")) == (0.0, BASIS_DEATHS)
    assert severity(rec(deaths="100")) == (4.0, BASIS_DEATHS)
    assert severity(rec(deaths="5,678"))[0] == 7.5
    assert severity(rec(deaths="999999999"))[0] == 10.0            # capped


def test_risk_wording_is_used_only_when_deaths_not_stated():
    assert severity(rec(risk="WHO assesses the risk as very high"))== (9.0, BASIS_RISK)
    assert severity(rec(risk="Low to moderate for exposed workers"))[0] == 5.0   # highest level named
    assert severity(rec(risk="The risk is low"))[0] == 2.0
    assert severity(rec(deaths="10", risk="very high"))[1] == BASIS_DEATHS      # deaths win


def test_highly_pathogenic_is_not_read_as_high():
    assert severity(rec(risk="a highly pathogenic virus"))== (None, None)


def test_unscorable_events_are_listed_not_dropped_silently():
    points, unplotted = build_points([rec(title="A", deaths="3"), rec(title="B")])
    assert len(points) == 1 and unplotted == ["B"]


def test_points_carry_axes_size_colour_and_hover_name():
    (p,), _ = build_points([rec(deaths="10", cases="400", countries=("Chad", "Niger"), priority="medium")])
    assert p["countries_n"] == 2 and p["bubble"] == 20.0 and p["priority"] == "medium" and p["disease"] == "Cholera"
    (q,), _ = build_points([rec(deaths="10", priority=None)])
    assert q["priority"] == "not assessed" and q["bubble"] == 1.0 and "cases: not stated" in q["detail"]


def test_figure_builds_with_axis_labels_and_one_trace_per_priority_and_basis():
    points, _ = build_points([rec(deaths="10", priority="high"), rec(risk="high", priority="low")])
    fig = build_figure(points)
    assert "countries" in fig.layout.xaxis.title.text.lower() and "severity" in fig.layout.yaxis.title.text.lower()
    assert len(fig.data) == 2
