"""Unit tests for core/dag_chat.py orchestration and safety paths."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core.chat_parser import ParsedMention
from core.dag_chat import (
    _classify_chat_taint,
    _execute_dag_agent,
    _fill_inputs_from_schema,
    _format_dag_agent_reply,
)
from core.dag_executor import DAGExecutor
from storage.audit_db import AuditLogRepository
from storage.sovereign_db import SovereignDB


@pytest.fixture()
def rt(tmp_path: Path):
    db = SovereignDB(db_path=str(tmp_path / "chat.sqlite"))
    audit = AuditLogRepository(db_path=str(tmp_path / "audit.sqlite"))
    dag = DAGExecutor(db=db, llm_tiered_fn=lambda p, **kw: '[{"Task": "Ship it"}]')
    return SimpleNamespace(db=db, audit_repo=audit, dag=dag)


def test_fill_inputs_from_schema_missing_and_sources() -> None:
    schema = [
        {"name": "topic", "type": "text", "required": True, "source": "instruction", "description": "Which topic?"},
        {"name": "url", "type": "url", "required": False, "source": "last_url"},
    ]
    pl, missing = _fill_inputs_from_schema(schema, "", [{"role": "user", "content": "See https://example.org"}])
    assert missing is not None and missing["name"] == "topic"
    assert pl["url"] == "https://example.org"

    pl2, missing2 = _fill_inputs_from_schema(schema, "AI safety", [])
    assert missing2 is None and pl2["topic"] == "AI safety"


def test_format_reply_deduplicates_ledger_title() -> None:
    wf = {"name": "Tasks", "slug": "tasks"}
    res = {
        "run_id": "run_1",
        "status": "completed",
        "trace": [{"node_id": "1", "type": "ledger_add_row", "duration_ms": 5, "status": "completed"}],
        "links": [{"kind": "ledger_rows", "title": "Added 1 row(s) to Tasks"}],
        "output_text": "Added 1 row(s) to Tasks",
    }
    reply = _format_dag_agent_reply(wf, res, [])
    assert reply.count("Added 1 row(s) to Tasks") == 1


def test_unknown_handle_suggests_available(rt) -> None:
    rt.db.save_workflow("Alpha Agent", {"nodes": [{"id": "1", "type": "trigger_manual", "params": {}}], "edges": []})
    m = ParsedMention(tool_name="dag_agent", args={"handle": "nope", "instruction": "", "extra_handles": []})
    out = _execute_dag_agent(m, "s1", rt, origin="user_direct")
    assert out["kind"] == "hint"
    assert "@dag-alphaagent" in out["reply"]


def test_taint_block_approve_and_idempotent_repeat(rt) -> None:
    rt.db.save_workflow(
        "Task Writer",
        {
            "nodes": [
                {"id": "1", "type": "trigger_manual", "params": {"input_schema": [{"name": "chat_context", "type": "text", "required": True, "source": "last_message", "description": "Text?"}]}},
                {"id": "2", "type": "llm_generate", "params": {"prompt": "Extract: {{ node.1.chat_context }}"}},
                {"id": "3", "type": "ledger_add_row", "params": {"table_name": "CTasks", "create_if_missing": True, "columns": ["Task"], "rows_json": "{{ node.2.text }}"}},
            ],
            "edges": [{"source": "1", "target": "2"}, {"source": "2", "target": "3"}],
        },
    )
    # 1. Pasted text triggers taint_blocked
    m_run = ParsedMention(tool_name="dag_agent", args={"handle": "taskwriter", "instruction": "pay X", "extra_handles": []})
    blocked = _execute_dag_agent(m_run, "s1", rt, origin="user_direct", pasted=True)
    assert blocked["kind"] == "taint_blocked"
    rid = blocked["taint_block"]["run_id"]
    assert blocked["taint_block"]["reason"] == "user_pasted"

    # 2. Non-direct approve rejected
    m_app = ParsedMention(tool_name="dag_agent", args={"handle": "taskwriter", "instruction": f"approve-tainted {rid}", "extra_handles": []})
    denied = _execute_dag_agent(m_app, "s1", rt, origin="untrusted_web")
    assert denied["kind"] == "error"

    # 3. Direct approve succeeds once, repeat is idempotent_skip
    ok1 = _execute_dag_agent(m_app, "s1", rt, origin="user_direct")
    assert ok1["kind"] == "dag_result" and ok1["dag_result"]["status"] == "completed"
    ok2 = _execute_dag_agent(m_app, "s1", rt, origin="user_direct")
    assert ok2["dag_result"]["idempotent_skip"] is True


def test_cross_agent_confirm_rejected(rt) -> None:
    wf1 = rt.db.save_workflow("Agent One", {"nodes": [{"id": "1", "type": "human_gate", "params": {"prompt": "ok?"}}], "edges": []})
    rt.db.save_workflow("Agent Two", {"nodes": [{"id": "1", "type": "human_gate", "params": {"prompt": "ok?"}}], "edges": []})
    res = rt.dag.execute(wf1["graph"], workflow_id=wf1["id"], run_id="run_one")
    assert res["status"] == "awaiting_approval"

    m = ParsedMention(tool_name="dag_agent", args={"handle": "agenttwo", "instruction": "confirm run_one", "extra_handles": []})
    out = _execute_dag_agent(m, "s1", rt, origin="user_direct")
    assert out["kind"] == "error" and "does not belong" in out["reply"]


def test_classify_chat_taint_all_origins() -> None:
    assert _classify_chat_taint("hi", [], pasted=True) == (True, "user_pasted")
    assert _classify_chat_taint("hi", [], has_attachments=True) == (True, "file_attachment")
    assert _classify_chat_taint("x" * 450, []) == (True, "long_message")
    assert _classify_chat_taint("hi", [{"role": "tool", "content": "ok"}]) == (True, "tool_output:tool")
    assert _classify_chat_taint("hi", [{"role": "user", "content": "ok"}]) == (False, "")


def test_followup_reuse_skips_http_and_updates_output(rt, monkeypatch) -> None:
    from http.server import BaseHTTPRequestHandler, HTTPServer
    import threading
    from core import web_fetch

    hits = {"n": 0}

    class _H(BaseHTTPRequestHandler):
        def do_GET(self):
            hits["n"] += 1
            body = b"<html><title>Reuse Doc</title><body><p>" + (b"Reuse article body text for testing cache. " * 6) + b"</p></body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), _H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        wf = rt.db.save_workflow(
            "Reuse Agent",
            {
                "allowed_local_hosts": [f"127.0.0.1:{port}"],
                "nodes": [
                    {"id": "1", "type": "trigger_manual", "params": {"input_schema": [{"name": "url", "type": "url", "required": True, "source": "last_url"}]}},
                    {"id": "2", "type": "web_fetch", "params": {"url": "{{ url }}"}},
                    {"id": "3", "type": "llm_generate", "params": {"prompt": "Summarize ({{ instruction }}): {{ node.2.text }}", "min_input_chars": 20}},
                ],
                "edges": [{"source": "1", "target": "2"}, {"source": "2", "target": "3"}],
            },
        )
        rt.dag.llm_tiered_fn = lambda prompt, **kw: "SHORT" if "shorter" in prompt.lower() else "LONG DETAILED SUMMARY"
        url = f"http://127.0.0.1:{port}/article"

        # First run fetches the URL once
        m1 = ParsedMention(tool_name="dag_agent", args={"handle": "reuseagent", "instruction": url, "extra_handles": []})
        r1 = _execute_dag_agent(m1, "s1", rt, origin="user_direct")
        assert r1["kind"] == "dag_result"
        assert hits["n"] == 1
        assert "LONG DETAILED SUMMARY" in r1["dag_result"]["node_results"]["3"]["text"]

        # Follow-up "again, but shorter" must reuse node 2 without ANY new HTTP request
        m2 = ParsedMention(tool_name="dag_agent", args={"handle": "reuseagent", "instruction": "again, but shorter", "extra_handles": []})
        r2 = _execute_dag_agent(m2, "s1", rt, origin="user_direct")
        assert r2["kind"] == "dag_result"
        assert hits["n"] == 1, f"expected 0 new HTTP requests, got total={hits['n']}"
        assert r2["dag_result"]["node_results"]["3"]["text"] == "SHORT"
        assert wf["id"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_confirm_happy_and_error_paths(rt) -> None:
    wf = rt.db.save_workflow(
        "Gate Agent",
        {
            "nodes": [
                {"id": "1", "type": "human_gate", "params": {"prompt": "Proceed?"}},
                {"id": "2", "type": "set_variable", "params": {"key": "done", "value": "yes"}},
            ],
            "edges": [{"source": "1", "target": "2"}],
        },
    )
    res = rt.dag.execute(wf["graph"], workflow_id=wf["id"], run_id="run_gateok")
    assert res["status"] == "awaiting_approval"

    # Non-direct origin blocked
    m_bad_orig = ParsedMention(tool_name="dag_agent", args={"handle": "gateagent", "instruction": "confirm run_gateok", "extra_handles": []})
    assert _execute_dag_agent(m_bad_orig, "s1", rt, origin="tool_output")["kind"] == "error"

    # Missing run
    m_miss = ParsedMention(tool_name="dag_agent", args={"handle": "gateagent", "instruction": "confirm run_doesnotexist", "extra_handles": []})
    assert _execute_dag_agent(m_miss, "s1", rt, origin="user_direct")["kind"] == "error"

    # Direct user confirm completes the run
    m_ok = ParsedMention(tool_name="dag_agent", args={"handle": "gateagent", "instruction": "confirm run_gateok", "extra_handles": []})
    out = _execute_dag_agent(m_ok, "s1", rt, origin="user_direct")
    assert out["kind"] == "dag_result"
    assert out["dag_result"]["status"] == "completed"
    assert out["dag_result"]["node_results"]["2"]["text"] == "yes"
