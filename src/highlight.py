"""Highlight each field's evidence quote inside the full report text.

Pure Python (no API, no Streamlit). The output is an HTML string for
st.markdown(unsafe_allow_html=True), so EVERY piece of report text is escaped here.
Never raises: a quote that cannot be found is returned in `missing` and logged.
"""
import html
import logging
import re

log = logging.getLogger("don_triage.highlight")

# One light background per field; text stays dark so it reads in light and dark themes.
FIELD_COLORS = {
    "disease": "#fde047",
    "countries": "#93c5fd",
    "onset_or_notification_date": "#d1d5db",
    "cases_total": "#fdba74",
    "deaths_total": "#f9a8d4",
    "event_stage": "#86efac",
    "who_risk_assessment": "#fca5a5",
    "who_advice": "#5eead4",
}

# Characters that differ only typographically (the verifier treats these as equal too).
_EQUIVALENT = [("'‘’", "['‘’]"), ('"“”', '["“”]'),
               ("-–—", "[-–—]")]


def _char_pattern(c: str) -> str:
    """Regex for one character, treating curly quotes and dashes as equivalent."""
    for chars, cls in _EQUIVALENT:
        if c in chars:
            return cls
    return re.escape(c)


def _loose_pattern(quote: str) -> str:
    """Regex that matches the quote with any whitespace run and typographic variants."""
    parts = []
    for tok in re.split(r"(\s+)", quote.strip()):
        if tok:
            parts.append(r"\s+" if tok.isspace() else "".join(_char_pattern(c) for c in tok))
    return "".join(parts)


def locate(text: str, quote: str):
    """(start, end) of the quote's first occurrence in text, or None if not found."""
    q = (quote or "").strip()
    if not q:
        return None
    i = text.find(q)  # verbatim first
    if i >= 0:
        return i, i + len(q)
    m = re.search(_loose_pattern(q), text)  # same words, different spacing/quote marks
    return m.span() if m else None


def quotes_of(field: dict) -> list:
    """The non-empty evidence quotes of one stored field."""
    if not isinstance(field, dict):
        return []
    quotes = field.get("evidence_quotes") or [field.get("evidence_quote")]
    return [q for q in quotes if isinstance(q, str) and q.strip()]


def collect_spans(fields: dict, text: str, record_id: str = "?") -> tuple:
    """Find every quote. Returns (spans [(start, end, field)], missing [(field, quote)])."""
    spans, missing = [], []
    for name in FIELD_COLORS:
        for quote in quotes_of(fields.get(name)):
            span = locate(text, quote)
            if span:
                spans.append((span[0], span[1], name))
            else:
                missing.append((name, quote))
                log.warning("%s: %s quote not found verbatim in report text: %.80r", record_id, name, quote)
    return spans, missing


def _escape(s: str) -> str:
    """Escape for HTML; keep line breaks; stop '$' from being read as math."""
    return html.escape(s, quote=True).replace("\n", "<br>").replace("$", "&#36;")


def _background(names: list) -> str:
    """One colour, or equal horizontal stripes when several fields share the same words."""
    colors = [FIELD_COLORS[n] for n in names]
    if len(colors) == 1:
        return colors[0]
    step = 100 / len(colors)
    stops = ", ".join(f"{c} {i * step:.0f}%, {c} {(i + 1) * step:.0f}%" for i, c in enumerate(colors))
    return f"linear-gradient(to bottom, {stops})"


def render_html(text: str, spans: list) -> str:
    """The full text as one line of HTML, with <mark> around each located quote."""
    cuts = sorted({0, len(text), *(s for s, _, _ in spans), *(e for _, e, _ in spans)})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        names = [n for n in FIELD_COLORS if any(s <= a and b <= e and n == f for s, e, f in spans)]
        piece = _escape(text[a:b])
        if names:
            out.append(f'<mark style="background:{_background(names)};color:#111;padding:0 1px;'
                       f'border-radius:2px" title="{html.escape(", ".join(names))}">{piece}</mark>')
        else:
            out.append(piece)
    return ('<div style="max-height:480px;overflow-y:auto;padding:.6rem .8rem;line-height:1.55;'
            'font-size:.92rem;border:1px solid rgba(128,128,128,.4);border-radius:6px">'
            + "".join(out) + "</div>")


def highlight_report(record: dict, text: str) -> tuple:
    """Return (html, missing). Never raises: on any error the text is shown unhighlighted."""
    rid = record.get("id", "?") if isinstance(record, dict) else "?"
    try:
        spans, missing = collect_spans(record["fields"], text, rid)
        return render_html(text, spans), missing
    except Exception:  # a display helper must not take the page down
        log.warning("%s: could not highlight report text; showing it plain", rid, exc_info=True)
        return render_html(text, []), []


def legend_html(labels: dict) -> str:
    """A small colour key: one swatch per field."""
    chips = "".join(
        f'<span style="background:{c};color:#111;padding:1px 7px;margin:2px 4px 2px 0;'
        f'border-radius:3px;font-size:.78rem;display:inline-block">{html.escape(labels.get(n, n))}</span>'
        for n, c in FIELD_COLORS.items())
    return f'<div style="line-height:1.9">{chips}<span style="font-size:.78rem;opacity:.75"> striped = one quote supports several fields</span></div>'
