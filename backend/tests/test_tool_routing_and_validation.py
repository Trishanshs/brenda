"""Unit tests for all 8 tool dispatches, argument validation, JSON schema, and write confirmations."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from core.chat_parser import ParsedMention, ROUTER_JSON_SCHEMA, route_nl_intent, validate_tool_args
from core.tool_registry import tool_registry
from main import create_app
from runtime import build_runtime, reset_runtime


@pytest.fixture()
def isolated_rt(tmp_path: Path):
    rt = build_runtime(
        db_path=str(tmp_path / "db.sqlite"),
        chroma_dir=str(tmp_path / "chroma"),
        audit_db_path=str(tmp_path / "audit.sqlite"),
    )
    reset_runtime(rt)
    return rt


def test_validate_tool_args_all_8_tools() -> None:
    assert validate_tool_args("brain_search", {"query": "roadmap"})[0] == {"query": "roadmap", "limit": 5}
    assert validate_tool_args("brain_search", {"query": "  "})[0] is None

    assert validate_tool_args("ledger_tables", {})[0] == {}

    assert validate_tool_args("ledger_sql", {"sql": "SELECT * FROM v_deals"})[0] == {"sql": "SELECT * FROM v_deals"}
    assert validate_tool_args("ledger_sql", {})[0] is None

    assert validate_tool_args("ledger_add_row", {"table_name": "Expenses", "values": {"Item": "Desk"}})[0] == {
        "table_name": "Expenses",
        "values": {"Item": "Desk"},
    }
    assert validate_tool_args("ledger_add_row", {"table_name": "Expenses", "values": {}})[0] is None
    assert validate_tool_args("ledger_add_row", {"values": {"Item": "Desk"}})[0] is None

    assert validate_tool_args("draft_create", {"title": "Notes"})[0] == {"title": "Notes", "content": ""}
    assert validate_tool_args("draft_create", {"title": ""})[0] is None

    assert validate_tool_args("draft_append", {"doc_ref": "Notes", "content": "more"})[0] == {
        "doc_ref": "Notes",
        "content": "more",
    }
    assert validate_tool_args("draft_append", {"doc_ref": "Notes", "content": ""})[0] is None

    assert validate_tool_args("dag_run", {"workflow_id": "wf_1"})[0] == {"workflow_id": "wf_1"}
    assert validate_tool_args("dag_run", {"workflow_id": ""})[0] is None

    assert validate_tool_args("image_generate", {"prompt": "a red fox"})[0] == {"prompt": "a red fox"}
    assert validate_tool_args("image_generate", {"prompt": " "})[0] is None


def test_route_nl_intent_dispatches_ledger_add_row_and_passes_schema() -> None:
    seen = {}

    class FakeLLM:
        def chat(self, msgs, **kw):
            seen["response_format"] = kw.get("response_format")
            return {
                "content": json.dumps(
                    {
                        "route": "tool",
                        "tool_name": "ledger_add_row",
                        "args": {"table_name": "Expenses", "values": {"Item": "Host", "Cost": 50}},
                    }
                )
            }

    m = route_nl_intent("add row to Expenses: Item='Host', Cost=50", FakeLLM(), tool_registry)
    assert seen["response_format"] == ROUTER_JSON_SCHEMA
    assert m is not None
    assert m.tool_name == "ledger_add_row"
    assert m.args == {"table_name": "Expenses", "values": {"Item": "Host", "Cost": 50}}


def test_route_nl_intent_rejects_invalid_args_and_falls_back_to_none() -> None:
    class BadArgsLLM:
        def chat(self, msgs, **kw):
            return {"content": json.dumps({"route": "tool", "tool_name": "ledger_add_row", "args": {"table_name": "Expenses"}})}

    assert route_nl_intent("add row to Expenses", BadArgsLLM(), tool_registry) is None


def test_writes_and_dag_run_require_confirmation(isolated_rt, monkeypatch) -> None:
    isolated_rt.db.create_ledger_table("Expenses", ["Item", "Cost"])
    wf = isolated_rt.db.save_workflow(
        name="wf_test",
        graph={"nodes": [{"id": "n1", "type": "trigger", "label": "Start"}], "edges": []},
    )
    executed = []
    monkeypatch.setattr(isolated_rt.dag, "execute", lambda g, workflow_id=None: executed.append(workflow_id) or {"status": "completed"})

    tc = TestClient(create_app())

    # @dag run must propose confirmation instead of executing immediately
    r_dag = tc.post("/api/chat", headers={"X-Brenda-Origin": "user_direct"}, json={"message": f"@dag run {wf['id']}", "session_id": "s1"})
    assert r_dag.status_code == 200
    body = r_dag.json()
    assert body["kind"] == "confirm_proposal"
    assert body["proposal"]["tool_name"] == "dag_run"
    assert executed == []

    # Confirming executes the workflow
    cid = body["proposal"]["confirm_id"]
    r_conf = tc.post(f"/api/security/confirm/{cid}")
    assert r_conf.status_code == 200
    assert r_conf.json()["status"] == "executed"
    assert executed == [wf["id"]]

    # @ledger add, @draft create, @draft append also propose confirmation
    r_add = tc.post("/api/chat", headers={"X-Brenda-Origin": "user_direct"}, json={"message": "@ledger add Expenses Item=Chair Cost=99", "session_id": "s1"})
    assert r_add.json()["kind"] == "confirm_proposal"
    assert r_add.json()["proposal"]["tool_name"] == "ledger_add_row"

    r_dc = tc.post("/api/chat", headers={"X-Brenda-Origin": "user_direct"}, json={"message": "@draft create Plan | Step 1", "session_id": "s1"})
    assert r_dc.json()["kind"] == "confirm_proposal"
    assert r_dc.json()["proposal"]["tool_name"] == "draft_create"
