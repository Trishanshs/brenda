"""End-to-end tests for DAG Agent Execution Ledger & Draft Artifact Linking."""
from __future__ import annotations

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from main import create_app
from runtime import get_runtime
from security.sql_guard import SQLGuardError, execute_guarded_readonly_sql


@pytest.fixture()
def client():
    return TestClient(create_app())


def _sample_draft_graph(title: str = "Weekly Brief") -> dict:
    return {
        "nodes": [
            {"id": "1", "type": "trigger_manual", "x": 100, "y": 100, "params": {"input": "Hello world"}},
            {"id": "2", "type": "draft_create", "x": 320, "y": 100, "params": {"title": title, "content": "Generated: {{node.1.text}}"}},
        ],
        "edges": [{"from": "1", "to": "2"}],
    }


def test_auto_provision_ledger_and_execute_draft(client: TestClient):
    # AC-1: Saving a DAG agent auto-provisions a Ledger Sheet + v_agent_ledger_<slug> view
    save_res = client.post(
        "/api/dag/workflows",
        json={"name": "Brief Writer", "description": "Writes briefs", "graph": _sample_draft_graph()},
    )
    assert save_res.status_code == 200
    wf = save_res.json()["workflow"]
    agent_id = wf["id"]
    assert wf["ledger_sheet_id"].isdigit()
    assert wf["ledger_view_name"].startswith("v_agent_ledger_")

    # AC-2: Executing draft_create registers dag_runs + dag_artifacts + projects row into Ledger Sheet
    exec_res = client.post("/api/dag/execute", json={"workflow_id": agent_id, "payload": {"input": "Topic A"}})
    assert exec_res.status_code == 200
    run_data = exec_res.json()
    run_id = run_data["run_id"]
    assert run_data["status"] == "completed"
    assert len(run_data["links"]) == 1
    art_id = run_data["links"][0]["artifact_id"]
    brenda_uri = run_data["links"][0]["brenda_uri"]
    assert brenda_uri == f"brenda://agents/{agent_id}/runs/{run_id}/artifacts/{art_id}"

    # Verify Ledger endpoint & SovereignDB table projection
    ledger_res = client.get(f"/api/dag/agents/{agent_id}/ledger")
    assert ledger_res.status_code == 200
    ledger_payload = ledger_res.json()
    assert len(ledger_payload["runs"]) == 1
    assert ledger_payload["runs"][0]["run_id"] == run_id
    assert ledger_payload["runs"][0]["artifacts"][0]["lifecycle_status"] == "Draft Created"

    table_id = int(wf["ledger_sheet_id"])
    sheet_res = client.get(f"/api/sovereign/tables/{table_id}/data")
    assert sheet_res.status_code == 200
    sheet_data = sheet_res.json()
    assert len(sheet_data["data"]) == 1
    col_names = [c["name"] for c in sheet_data["columns"]]
    row_map = dict(zip(col_names, sheet_data["data"][0]))
    assert row_map["run_id"] == run_id
    assert row_map["draft_link"] == brenda_uri
    assert row_map["artifact_status"] == "Draft Created"

    # AC-3 & AC-4: Deep-link resolution for artifact, run, and ledger
    for uri, expected_kind in [
        (brenda_uri, "artifact"),
        (f"brenda://agents/{agent_id}/runs/{run_id}", "run"),
        (f"brenda://agents/{agent_id}/ledger", "ledger"),
    ]:
        r = client.get("/api/dag/resolve-link", params={"uri": uri})
        assert r.status_code == 200
        assert r.json()["kind"] == expected_kind


def test_rerun_links_parent_run_id_and_increments_version(client: TestClient):
    # AC-5: Rerunning creates a new row linked via parent_run_id and increments version
    save_res = client.post("/api/dag/workflows", json={"name": "Rerun Agent", "graph": _sample_draft_graph("Rerun Doc")})
    wf = save_res.json()["workflow"]
    agent_id = wf["id"]

    r1 = client.post("/api/dag/execute", json={"workflow_id": agent_id}).json()
    r2 = client.post(f"/api/dag/runs/{r1['run_id']}/rerun").json()
    assert r2["run_id"] != r1["run_id"]

    ledger = client.get(f"/api/dag/agents/{agent_id}/ledger").json()
    runs_by_id = {r["run_id"]: r for r in ledger["runs"]}
    assert len(runs_by_id) == 2
    assert runs_by_id[r1["run_id"]]["version"] == 1
    assert runs_by_id[r2["run_id"]]["parent_run_id"] == r1["run_id"]
    assert runs_by_id[r2["run_id"]]["version"] == 2


def test_edit_and_soft_delete_draft_preserves_ledger_row(client: TestClient):
    # AC-6: Editing a draft marks Edited; deleting soft-deletes in dag_artifacts and shows Draft deleted
    wf = client.post("/api/dag/workflows", json={"name": "Lifecycle Agent", "graph": _sample_draft_graph("Lifecycle Doc")}).json()["workflow"]
    agent_id = wf["id"]
    run = client.post("/api/dag/execute", json={"workflow_id": agent_id}).json()
    doc_id = run["links"][0]["id"]
    art_id = run["links"][0]["artifact_id"]

    # Open artifact -> emits audit log
    art_res = client.get(f"/api/dag/artifacts/{art_id}")
    assert art_res.status_code == 200

    # Edit draft in TipTap
    patch_res = client.patch(
        f"/api/sovereign/docs/{doc_id}",
        json={"content_json": {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Edited content"}]}]}},
    )
    assert patch_res.status_code == 200
    assert client.get(f"/api/dag/artifacts/{art_id}").json()["artifact"]["lifecycle_status"] == "Edited"

    # Delete draft
    del_res = client.delete(f"/api/sovereign/docs/{doc_id}")
    assert del_res.status_code == 200

    art_after = client.get(f"/api/dag/artifacts/{art_id}").json()["artifact"]
    assert art_after["is_deleted"] == 1
    assert art_after["lifecycle_status"] == "Deleted"

    # Ledger row remains intact with Draft deleted
    sheet = client.get(f"/api/sovereign/tables/{int(wf['ledger_sheet_id'])}/data").json()
    assert len(sheet["data"]) == 1
    col_names = [c["name"] for c in sheet["columns"]]
    row_map = dict(zip(col_names, sheet["data"][0]))
    assert row_map["run_id"] == run["run_id"]
    assert row_map["artifact_status"] == "Draft deleted"


def test_toctou_blocks_tampered_artifact_and_sql_guard_enforces_readonly_view(client: TestClient):
    # AC-7: Tampering with a linked draft invalidates SHA-256 check on approval & blocks
    wf = client.post("/api/dag/workflows", json={"name": "Secure Agent", "graph": _sample_draft_graph("Secure Doc")}).json()["workflow"]
    agent_id = wf["id"]
    run = client.post("/api/dag/execute", json={"workflow_id": agent_id}).json()
    doc_id = run["links"][0]["id"]
    art_id = run["links"][0]["artifact_id"]

    # Tamper directly in SQLite (simulating external modification outside Brenda)
    rt = get_runtime()
    with sqlite3.connect(rt.db.db_path) as conn:
        conn.execute(
            "UPDATE sd_docs SET content_json = ? WHERE id = ?",
            (json.dumps({"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "TAMPERED"}]}]}), doc_id),
        )
        conn.commit()

    assert client.get(f"/api/dag/artifacts/{art_id}").status_code == 200
    dec_res = client.post(f"/api/dag/artifacts/{art_id}/decision", json={"decision": "approve"})
    assert dec_res.status_code == 409
    assert "TOCTOU" in dec_res.json()["detail"]

    # Read-only SQL guard allows v_agent_ledger_<slug> and blocks dag_runs / dag_artifacts
    rows = execute_guarded_readonly_sql(rt.db.db_path, f"SELECT run_id, status FROM {wf['ledger_view_name']}")
    assert len(rows["rows"]) == 1
    with pytest.raises(SQLGuardError):
        execute_guarded_readonly_sql(rt.db.db_path, "SELECT * FROM dag_runs")
    with pytest.raises(SQLGuardError):
        execute_guarded_readonly_sql(rt.db.db_path, "SELECT * FROM dag_artifacts")

    # Audit logs recorded open + blocked TOCTOU
    logs = rt.audit_repo.list_logs(limit=20)
    tool_names = [l["tool_name"] for l in logs]
    assert "artifact_open" in tool_names
    assert "artifact_approve" in tool_names


def test_taint_propagation_and_multi_artifact_drawer(client: TestClient):
    graph = {
        "nodes": [
            {"id": "1", "type": "trigger_manual", "x": 80, "y": 100, "params": {"input": "A"}},
            {"id": "2", "type": "draft_create", "x": 260, "y": 100, "params": {"title": "Doc One", "content": "One"}},
            {"id": "3", "type": "draft_create", "x": 440, "y": 100, "params": {"title": "Doc Two", "content": "Two"}},
        ],
        "edges": [{"from": "1", "to": "2"}, {"from": "2", "to": "3"}],
    }
    wf = client.post("/api/dag/workflows", json={"name": "Multi Art Agent", "graph": graph}).json()["workflow"]
    rt = get_runtime()
    run = rt.dag.execute(graph, workflow_id=wf["id"])
    assert run["status"] == "completed"

    arts_res = client.get(f"/api/dag/runs/{run['run_id']}/artifacts")
    assert arts_res.status_code == 200
    arts = arts_res.json()["artifacts"]
    assert len(arts) == 2
    assert all(a["taint_level"] == "clean" for a in arts)

    sheet = client.get(f"/api/sovereign/tables/{int(wf['ledger_sheet_id'])}/data").json()
    col_names = [c["name"] for c in sheet["columns"]]
    row_map = dict(zip(col_names, sheet["data"][0]))
    assert "(+1 more)" in row_map["draft_link"]
    assert row_map["taint_level"] == "clean"


def test_auto_run_blocked_on_tainted_dag(client: TestClient):
    import pytest

    graph = {
        "nodes": [
            {"id": "1", "type": "trigger_manual", "x": 80, "y": 100, "params": {"input": "A"}},
            {"id": "2", "type": "draft_create", "x": 260, "y": 100, "params": {"title": "Tainted Doc", "content": "Blocked", "auto_run": True}},
        ],
        "edges": [{"from": "1", "to": "2"}],
    }
    wf = client.post("/api/dag/workflows", json={"name": "Tainted AutoRun Agent", "graph": graph}).json()["workflow"]
    rt = get_runtime()
    with pytest.raises(PermissionError, match="without a human_gate"):
        rt.dag.execute(graph, workflow_id=wf["id"], initial_tainted=True, initial_taint_reason="web_fetch")
    assert not any(d["title"] == "Tainted Doc" for d in rt.db.list_docs())
