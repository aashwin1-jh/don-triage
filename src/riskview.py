"""Risk view: one scatter point per event. Scoring is plain rules, no model.

x = number of countries reporting cases
y = severity score 0-10:
      deaths_total stated  -> 2 * log10(1 + deaths), capped at 10   (1 death ~0.6, 100 ~4, 5,678 ~7.5)
      deaths not_stated    -> highest level in the WHO risk wording: very high 9, high 7, moderate 5, low 2
bubble = cases_total (square-root scale); colour = draft priority.
The two score bases are different yardsticks, so each point's marker shows which one was used.
"""
import math
import re

PRIORITY_COLORS = {"high": "#c2410c", "medium": "#d4a017", "low": "#2f855a", "not assessed": "#6b7280"}
BASIS_DEATHS, BASIS_RISK = "deaths (log scale)", "WHO risk wording"
_RISK_RULES = [(r"\bvery high\b", 9), (r"\bhigh\b", 7), (r"\bmoderate\b", 5), (r"\blow\b", 2)]


def _number(value: str):
    """A stored count as int, or None if not stated / not a number."""
    digits = re.sub(r"[, ]", "", str(value))
    return int(digits) if digits.isdigit() else None


def severity(record: dict):
    """Return (score, basis) for one record, or (None, None) if nothing to score from."""
    fields = record["fields"]
    deaths = _number(fields["deaths_total"]["value"])
    if deaths is not None:
        return min(10.0, round(2 * math.log10(1 + deaths), 1)), BASIS_DEATHS
    text = str(fields["who_risk_assessment"]["value"]).lower()
    for pattern, score in _RISK_RULES:  # first rule that matches is the highest level
        if re.search(pattern, text):
            return float(score), BASIS_RISK
    return None, None


def build_points(records: list) -> tuple:
    """Returns (points, unplotted). `unplotted` lists titles that could not be scored."""
    points, unplotted = [], []
    for rec in records:
        score, basis = severity(rec)
        if score is None:
            unplotted.append(rec["title"])
            continue
        cases = _number(rec["fields"]["cases_total"]["value"])
        deaths = _number(rec["fields"]["deaths_total"]["value"])
        points.append({
            "disease": rec["normalized"]["disease"],
            "countries_n": len(rec["fields"]["countries"]["value"]),
            "severity": score, "basis": basis,
            "priority": (rec.get("triage") or {}).get("priority", "not assessed"),
            "bubble": math.sqrt(cases) if cases else 1.0,  # not stated -> smallest bubble
            "detail": f"{rec['report_date']} · cases: {cases if cases is not None else 'not stated'}"
                      f" · deaths: {deaths if deaths is not None else 'not stated'}"
                      f"<br>severity {score} from {basis}",
        })
    return points, unplotted


def build_figure(points: list):
    """The Plotly scatter. Imported lazily so tests and the pipeline never need plotly."""
    import pandas as pd
    import plotly.express as px

    fig = px.scatter(
        pd.DataFrame(points), x="countries_n", y="severity", size="bubble", color="priority",
        symbol="basis", hover_name="disease", custom_data=["detail"], size_max=48,
        color_discrete_map=PRIORITY_COLORS, symbol_map={BASIS_DEATHS: "circle", BASIS_RISK: "diamond"},
        category_orders={"priority": list(PRIORITY_COLORS)},
        labels={"priority": "Draft priority", "basis": "Score based on"},
    )
    fig.update_traces(hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]}<extra></extra>",
                      marker=dict(line=dict(width=1, color="rgba(0,0,0,0.4)"), opacity=0.8))
    fig.update_xaxes(title="Number of countries reporting cases<br><sup>geographic spread</sup>", dtick=1, rangemode="tozero")
    fig.update_yaxes(title="Severity score (0-10)<br><sup>from deaths (log scale), else WHO risk wording</sup>",
                     range=[0, 10.5])
    fig.update_layout(height=440, margin=dict(l=10, r=10, t=10, b=10), legend_title_text="")
    return fig
