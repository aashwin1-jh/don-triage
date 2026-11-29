"""A8b: DON Triage dashboard, BROWSE MODE ONLY.

Reads saved files (records.json, eval/results.json). It never imports the anthropic
library and never calls the Claude API: no key online, no cost, nothing to misuse.
Run: streamlit run app.py
"""
import json

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src import config  # paths only; config imports no API library
from src.highlight import highlight_report, legend_html  # pure Python, no API library
from src.riskview import build_figure, build_points  # pure scoring + plotly, no API library

st.set_page_config(page_title="DON Triage", page_icon="🦠", layout="wide")
FIELD_LABELS = {"disease": "Disease", "countries": "Countries", "onset_or_notification_date": "Onset / notified",
                "cases_total": "Cases", "deaths_total": "Deaths", "event_stage": "Event stage",
                "who_risk_assessment": "WHO risk assessment", "who_advice": "WHO advice"}


# ---- data loading (cached; re-reads when the file changes) -------------------
@st.cache_data
def load_json(path: str, mtime: float):
    """Read a JSON file; mtime is part of the cache key."""
    with open(path) as fh:
        return json.load(fh)


def read(path):
    """Return parsed JSON, or None if the file does not exist yet."""
    return load_json(str(path), path.stat().st_mtime) if path.exists() else None


def banner() -> None:
    """The disclaimer shown on every page."""
    st.warning(config.DISCLAIMER)


# ---- page 1: digest ---------------------------------------------------------
def digest_page() -> None:
    """Briefing callout, filterable table of records, plus every field next to its evidence quote."""
    try:  # no briefing.md yet (step not run) -> simply hide the box
        briefing = config.BRIEFING_PATH.read_text().strip() if config.BRIEFING_PATH.exists() else ""
    except OSError:
        briefing = ""
    if briefing:
        st.info("**This week's briefing — generated from verified fields only, for human review.**\n\n" + briefing)
    records = read(config.RECORDS_PATH)
    if not records:
        st.info("No records yet. Run `python -m src.fetch --limit 5` then `python -m src.pipeline --limit 3`.")
        return
    prio = lambda r: (r.get("triage") or {}).get("priority", "not assessed")  # noqa: E731
    with st.sidebar:
        st.header("Filters")
        diseases = st.multiselect("Disease", sorted({r["normalized"]["disease"] for r in records}))
        countries = st.multiselect("Country", sorted({c for r in records for c in r["normalized"]["countries"]}))
        priorities = st.multiselect("Draft priority", ["high", "medium", "low", "not assessed"])
        only_human = st.checkbox("Only needs_human")
    shown = [r for r in records
             if (not diseases or r["normalized"]["disease"] in diseases)
             and (not countries or set(countries) & set(r["normalized"]["countries"]))
             and (not priorities or prio(r) in priorities)
             and (not only_human or r["status"] == "needs_human")]
    shown.sort(key=lambda r: r["report_date"], reverse=True)  # newest first
    st.subheader(f"{len(shown)} of {len(records)} events")
    if st.toggle("Risk view", help="Scatter chart: spread vs severity, one point per filtered event"):
        risk_view(shown)
    st.dataframe(pd.DataFrame([{
        "date": r["report_date"], "disease": r["normalized"]["disease"],
        "countries": "; ".join(r["normalized"]["countries"]),
        "cases": r["fields"]["cases_total"]["value"], "deaths": r["fields"]["deaths_total"]["value"],
        "stage": r["fields"]["event_stage"]["value"], "draft priority": prio(r), "status": r["status"],
    } for r in shown]), hide_index=True, use_container_width=True)
    if shown:
        record_detail(st.selectbox("Open a record", shown, format_func=lambda r: f"{r['report_date']} · {r['title']}"))


def risk_view(shown: list) -> None:
    """Scatter of the filtered events: spread (x) vs severity (y), bubble = cases, colour = priority."""
    points, unplotted = build_points(shown)
    if points:
        st.plotly_chart(build_figure(points), use_container_width=True)
        st.caption("Bubble size grows with cases_total (square-root scale; not stated = smallest). "
                   "Circles score severity from deaths_total; diamonds from the WHO risk wording because "
                   "deaths were not stated, so the two are not directly comparable. A rule-based display, not a risk model.")
    else:
        st.info("None of the filtered events has deaths or recognizable WHO risk wording to score from.")
    if unplotted:
        st.caption(f"Not plotted (nothing to score from): {'; '.join(unplotted)}")


def record_detail(rec: dict) -> None:
    """One record: draft triage, verification result and every value beside its quote."""
    st.markdown(f"### [{rec['title']}]({rec['url']})  \nPublished {rec['report_date']} · WHO source link above")
    tri = rec.get("triage")
    if tri:
        st.info(f"**{tri['label']}: {tri['priority'].upper()} priority.** {tri['rationale']}  \n"
                f"Follow-up: {tri['follow_up']}  \nFields cited: {', '.join(tri['fields_cited'])}")
        if tri.get("length_warning"):
            st.caption(f"Note: this rationale is longer than the two-sentence rule ({tri['length_warning']}).")
    elif rec["status"] == "needs_human":
        st.error("Needs human review: this record failed verification twice, so no priority was drafted.")
        for problem in rec["verification"]["problems"]:
            st.write(f"- {problem}")
    for name, label in FIELD_LABELS.items():
        f = rec["fields"][name]
        value = f["value"] if f["value"] not in ([], "") else "not_stated"
        quotes = f.get("evidence_quotes") or ([f["evidence_quote"]] if f.get("evidence_quote") else [])
        left, right = st.columns([1, 2])
        left.markdown(f"**{label}**  \n{', '.join(value) if isinstance(value, list) else value}")
        right.markdown("\n".join(f"> {q}" for q in quotes) if quotes else "*no quote: not stated in the report*")
    show_report_text(rec)


def report_text(rec: dict):
    """Full cleaned report text: stored on the record, else rebuilt from the local cache."""
    if rec.get("report_text"):
        return rec["report_text"]
    try:  # older records (made before text was stored); the hosted app has no cache
        from src.clean import clean_report
        path = config.RAW_DIR / f"{rec['id']}.json"
        return clean_report(json.loads(path.read_text()))["text"] if path.exists() else None
    except Exception:
        return None


def show_report_text(rec: dict) -> None:
    """Full report with every evidence quote highlighted in its field's colour."""
    st.subheader("Full report text, evidence highlighted")
    text = report_text(rec)
    if not text:
        st.info("The full text is not stored for this record. Re-run the pipeline with `--force` to add it.")
        return
    body, missing = highlight_report(rec, text)
    st.markdown(legend_html(FIELD_LABELS), unsafe_allow_html=True)
    st.markdown(body, unsafe_allow_html=True)
    for name, quote in missing:  # rare: the verifier already checks quotes are in the text
        st.caption(f"Quote for **{FIELD_LABELS.get(name, name)}** was not found verbatim, so it is not highlighted: {quote}")


# ---- page 2: evaluation ------------------------------------------------------
def evaluation_page() -> None:
    """Headline metrics from eval/results.json (written by python -m eval.run_eval)."""
    res = read(config.EVAL_JSON_PATH)
    if not res:
        st.info("No evaluation yet. Label your gold set by hand (`python -m eval.make_template`), "
                "save it as data/gold/gold_labels.json, then run `python -m eval.run_eval`.")
        return
    st.caption(f"Gold set size: {res['gold_size']} hand-labeled reports · models: {', '.join(res['models'])}")
    if res.get("extract_fallbacks"):
        st.warning(f"{res['extract_fallbacks']} extraction(s) were answered by a different model than "
                   "requested (refusal fallback); scores are not a clean single-model result.")
    show = lambda v: "n/a" if v is None else f"{v}%"  # noqa: E731
    top, bottom = st.columns(3), st.columns(3)  # two rows so labels never get cut off
    top[0].metric("Field accuracy", show(res["overall_field_accuracy"]))
    top[1].metric("Made-up numbers", show(res["made_up_number_rate"]), help="Lower is better")
    top[2].metric("Abstention accuracy", show(res["abstention_accuracy"]))
    bottom[0].metric("Quote validity", show(res["quote_validity"]))
    bottom[1].metric("Triage agreement", show(res["triage_agreement"]))
    st.subheader("Accuracy per field")
    st.bar_chart(pd.Series(res["field_accuracy"], name="accuracy %").dropna())
    st.caption("who_risk_assessment and who_advice are free text: scored on stated vs not_stated only.")
    with st.expander(f"{len(res['mismatches'])} mismatches"):
        st.dataframe(pd.DataFrame(res["mismatches"]), hide_index=True, use_container_width=True)


# ---- page 3: about -----------------------------------------------------------
def about_page() -> None:
    """Flowchart, agent roles and governance documents."""
    st.markdown("""**DON Triage** reads WHO Disease Outbreak News reports and drafts structured, source-verified
records for a human analyst. Every value must be backed by an exact quote; if WHO did not state it, the answer is `not_stated`.

| Agent | Job | Model |
|---|---|---|
| 1 Extractor | Fill a fixed form from one report, with a quote per value | Sonnet 5.5 |
| 2 Verifier | Code checks every quote; Opus only judges flagged fields | code, then Opus 5.5 |
| 3 Triage | Draft a priority from the verified record and an audience profile | Sonnet 5.5 |

A plain-Python orchestrator runs them in order, retries a failed record once, and sends repeat failures to a person.""")
    png = config.ROOT / "docs" / "flowchart.png"
    mmd = config.ROOT / "docs" / "flowchart.mmd"
    if png.exists():
        st.image(str(png))
    elif mmd.exists():
        code = mmd.read_text()
        components.html(f"""<pre class="mermaid">{code}</pre><script type="module">
import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.esm.min.mjs';
mermaid.initialize({{startOnLoad: true}});</script>""", height=700, scrolling=True)
        with st.expander("Flowchart source (Mermaid)"):
            st.code(code, language="text")
    for name in ("REFERENCE_DESIGN.md", "GOVERNANCE.md", "TABLETOP.md"):
        path = config.ROOT / "docs" / name
        if path.exists():
            with st.expander(name):
                st.markdown(path.read_text())


# ---- router ------------------------------------------------------------------
st.title("DON Triage")
page = st.sidebar.radio("Page", ["Digest", "Evaluation", "About"])
banner()
{"Digest": digest_page, "Evaluation": evaluation_page, "About": about_page}[page]()
