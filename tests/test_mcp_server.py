import ast
import json
from pathlib import Path

import pytest

from src import config, mcp_server
from tests.conftest import fields_with


def rec(rid, date, disease, countries, priority):
    return {"id": rid, "title": f"{disease} - {', '.join(countries)}", "report_date": date, "url": f"https://who/{rid}",
            "status": "verified", "normalized": {"disease": disease, "countries": countries},
            "fields": fields_with().model_dump(), "verification": {"problems": []},
            "triage": {"priority": priority, "rationale": "r"} if priority else None}


@pytest.fixture
def records(tmp_output):
    data = [rec("A", "2026-11-24", "Avian influenza A(H5N1)", ["United States of America"], "high"),
            rec("B", "2026-11-20", "Ebola disease", ["Kenya", "Nigeria"], "medium"),
            rec("C", "2026-10-01", "Cholera", ["Chad"], None)]
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    config.RECORDS_PATH.write_text(json.dumps(data))
    return data


def test_list_events_since_date_and_priority(records):
    out = mcp_server.list_events(since_date="2026-11-01")
    assert [e["id"] for e in out["events"]] == ["A", "B"] and out["disclaimer"] == config.DISCLAIMER
    assert [e["id"] for e in mcp_server.list_events("2026-01-01", "high")["events"]] == ["A"]
    assert mcp_server.list_events("2026-01-01", "not assessed")["events"][0]["id"] == "C"
    assert "error" in mcp_server.list_events("last week")


def test_get_event_returns_values_with_their_quotes(records):
    out = mcp_server.get_event("B")
    assert out["fields"]["cases_total"] == {"value": "1,204", "evidence": ["Chad reported 1,204 cases of cholera"]}
    assert out["fields"]["onset_or_notification_date"]["evidence"] == []   # not_stated -> no quote
    assert "error" in mcp_server.get_event("nope")


def test_search_by_disease_alias_or_country(records):
    assert [e["id"] for e in mcp_server.search_events("ebola")["events"]] == ["B"]
    assert [e["id"] for e in mcp_server.search_events("kenya")["events"]] == ["B"]
    assert mcp_server.search_events("H5N1")["count"] == 1
    assert "error" in mcp_server.search_events("  ")


def test_no_records_yet_is_an_empty_answer_not_a_crash(tmp_output):
    assert mcp_server.list_events("2026-01-01")["count"] == 0


def test_connector_is_read_only_and_offline():
    src = Path(mcp_server.__file__).read_text()
    imported = {n.names[0].name.split(".")[0] if isinstance(n, ast.Import) else (n.module or "").split(".")[0]
                for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom))}
    assert not imported & {"anthropic", "requests", "httpx", "urllib", "socket"}
    assert ".write_text(" not in src and "open(" not in src
