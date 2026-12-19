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
