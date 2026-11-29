"""A12: a read-only MCP connector so Claude can query DON Triage records directly.

Three tools: list_events, get_event, search_events. It reads data/output/records.json only:
no writing, no network calls, no API key. Every answer carries the disclaimer.

Run (stdio):   python src/mcp_server.py      (works from any folder)
Register:      see README "Connector (MCP)".
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # lets `python /full/path/src/mcp_server.py` find the src package
    sys.path.insert(0, str(ROOT))

from mcp.server.mcpserver import MCPServer  # noqa: E402  (mcp 2.x; FastMCP was renamed)
from mcp_types import ToolAnnotations  # noqa: E402

from src import config  # noqa: E402

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False,
                            idempotent_hint=True, open_world_hint=False)
server = MCPServer(
    name="don-triage",
    instructions=("Read-only access to DON Triage: structured, source-quoted facts from public WHO "
                  "Disease Outbreak News reports. Priorities are AI drafts for human review, not "
                  "official guidance. Quote evidence_quote values when citing a fact."),
)


def _records() -> list:
    """All saved records, newest first (empty if the pipeline has not run)."""
    if not config.RECORDS_PATH.exists():
        return []
    recs = json.loads(config.RECORDS_PATH.read_text())
    return sorted(recs, key=lambda r: r["report_date"], reverse=True)


def _summary(rec: dict) -> dict:
    """The short form of one event."""
    f, tri = rec["fields"], rec.get("triage") or {}
    return {"id": rec["id"], "title": rec["title"], "report_date": rec["report_date"],
            "disease": rec["normalized"]["disease"], "countries": rec["normalized"]["countries"],
            "cases_total": f["cases_total"]["value"], "deaths_total": f["deaths_total"]["value"],
            "event_stage": f["event_stage"]["value"], "status": rec["status"],
            "draft_priority": tri.get("priority", "not assessed"), "source_url": rec["url"]}


def _wrap(**payload) -> dict:
    """Every answer carries the disclaimer."""
    return {"disclaimer": config.DISCLAIMER, **payload}


@server.tool(annotations=READ_ONLY)
def list_events(since_date: str = "", priority: str = "") -> dict:
    """List outbreak events published on or after since_date (YYYY-MM-DD; default: the last 7 days),
    newest first. Optional priority filter: high, medium, low or "not assessed"."""
    since = since_date or (date.today() - timedelta(days=7)).isoformat()
    try:
        date.fromisoformat(since)
    except ValueError:
        return _wrap(error=f"since_date must be YYYY-MM-DD, got {since_date!r}")
    events = [_summary(r) for r in _records() if r["report_date"] >= since]
    if priority:
        events = [e for e in events if e["draft_priority"] == priority.strip().lower()]
    return _wrap(since=since, count=len(events), events=events)


@server.tool(annotations=READ_ONLY)
def get_event(event_id: str) -> dict:
    """One event in full: every extracted value with its exact evidence quote from the WHO report,
    the draft priority and rationale, and any verification problems."""
    rec = next((r for r in _records() if r["id"] == event_id), None)
    if rec is None:
        return _wrap(error=f"no event with id {event_id!r}; use list_events or search_events to find ids")
    fields = {name: {"value": f["value"],
                     "evidence": f.get("evidence_quotes") or ([f["evidence_quote"]] if f.get("evidence_quote") else [])}
              for name, f in rec["fields"].items()}
    return _wrap(**_summary(rec), fields=fields, triage=rec.get("triage"),
                 verification_problems=rec["verification"]["problems"])


@server.tool(annotations=READ_ONLY)
def search_events(query: str) -> dict:
    """Find events whose disease or country contains the query (case-insensitive),
    e.g. "ebola", "H5N1", "Kenya". Newest first."""
    q = query.strip().lower()
    if not q:
        return _wrap(error="query is empty")
    hits = []
    for r in _records():
        names = [r["normalized"]["disease"], r["fields"]["disease"]["value"], *r["normalized"]["countries"]]
        if any(q in str(n).lower() for n in names):
            hits.append(_summary(r))
    return _wrap(query=query, count=len(hits), events=hits)


if __name__ == "__main__":
    server.run()  # stdio transport
