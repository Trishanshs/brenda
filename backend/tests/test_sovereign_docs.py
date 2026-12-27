"""Regression tests for Sovereign Docs (/api/sovereign/docs) ported from Bonsai Draft."""
from __future__ import annotations

from fastapi.testclient import TestClient

from main import create_app
from runtime import build_runtime, reset_runtime


def _make_client(tmp_path) -> TestClient:
    rt = build_runtime(
        db_path=str(tmp_path / "sovereign.db"),
        chroma_dir=str(tmp_path / "chroma"),
        audit_db_path=str(tmp_path / "audit.db"),
    )
    reset_runtime(rt)
    return TestClient(create_app())


def test_sovereign_docs_crud_versions_comments_and_sync(tmp_path) -> None:
    client = _make_client(tmp_path)

    # Create
    r = client.post("/api/sovereign/docs", json={"title": "Q4 Plan", "markdown": "# Q4 Plan\n\n- Ship Draft"})
    assert r.status_code == 200
    doc = r.json()["doc"]
    doc_id = doc["id"]
    assert doc["title"] == "Q4 Plan"

    # List & Get
    assert any(d["id"] == doc_id for d in client.get("/api/sovereign/docs").json()["docs"])
    fetched = client.get(f"/api/sovereign/docs/{doc_id}").json()["doc"]
    assert fetched["content_json"]["type"] == "doc"

    # Update (auto-creates version snapshot)
    upd = client.patch(
        f"/api/sovereign/docs/{doc_id}",
        json={"title": "Q4 Plan v2", "content_json": {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Updated"}]}]}},
    )
    assert upd.status_code == 200
    assert upd.json()["doc"]["title"] == "Q4 Plan v2"

    versions = client.get(f"/api/sovereign/docs/{doc_id}/versions").json()["versions"]
    assert len(versions) >= 1

    # Comments
    c = client.post(f"/api/sovereign/docs/{doc_id}/comments", json={"comment_text": "Looks good", "quote_text": "Ship Draft"})
    assert c.status_code == 200
    cid = c.json()["comment"]["id"]
    assert len(client.get(f"/api/sovereign/docs/{doc_id}/comments").json()["comments"]) == 1
    assert client.patch(f"/api/sovereign/docs/{doc_id}/comments/{cid}", json={"resolved": True}).json()["status"] == "success"
    assert client.delete(f"/api/sovereign/docs/{doc_id}/comments/{cid}").json()["status"] == "success"

    # Sync markdown
    synced = client.post(f"/api/sovereign/docs/{doc_id}/sync", json={"markdown": "## Next\n\nDone.", "mode": "append"})
    assert synced.status_code == 200

    # Delete
    assert client.delete(f"/api/sovereign/docs/{doc_id}").json()["status"] == "success"
    assert client.get(f"/api/sovereign/docs/{doc_id}").status_code == 404


def test_sovereign_docs_export_pdf(tmp_path, monkeypatch) -> None:
    from pathlib import Path
    from pypdf import PdfReader

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    (tmp_path / "Downloads").mkdir(parents=True, exist_ok=True)
    client = _make_client(tmp_path)

    resp = client.post(
        "/api/sovereign/docs/temp/export-download",
        json={
            "format": "pdf",
            "title": "PDF Check",
            "content": "<h1>Overview</h1><p>Hello &amp; welcome.</p><ul><li>Item 1</li></ul>",
            "reveal": False,
        },
    )
    assert resp.status_code == 200
    out_path = Path(resp.json()["path"])
    assert out_path.exists()
    raw = out_path.read_bytes()
    assert raw.startswith(b"%PDF-")
    reader = PdfReader(str(out_path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "PDF Check" in text
    assert "Overview" in text
    assert "Item 1" in text


def test_extract_tasks_requires_approval_before_writing(tmp_path, monkeypatch) -> None:
    client = _make_client(tmp_path)
    from runtime import get_runtime
    rt = get_runtime()

    llm_calls = 0

    def _fake_chat(*args, **kwargs):
        nonlocal llm_calls
        llm_calls += 1
        return {
            "content": '[{"task": "Send invoice", "due_date": "2026-12-31", "priority": "HIGH", "notes": "Q4"}]'
        }

    monkeypatch.setattr(rt.llm, "chat", _fake_chat)

    doc = client.post("/api/sovereign/docs", json={"title": "Ops", "markdown": "- Send invoice"}).json()["doc"]
    doc_id = doc["id"]

    # Without approval: previews via confirm_store without creating Tasks table or writing rows
    preview = client.post(f"/api/sovereign/docs/{doc_id}/extract-tasks")
    assert preview.status_code == 200
    pbody = preview.json()
    assert pbody["status"] == "approval_required"
    assert pbody["confirm_id"]
    assert pbody["tasks_extracted"] == 0
    assert len(pbody["tasks"]) == 1
    assert llm_calls == 1
    assert not any(t["name"] == "Tasks" for t in rt.db.list_tables())
    assert rt.confirm_store.get(pbody["confirm_id"]) is not None

    # Attempting to approve without confirm_id is rejected
    no_cid = client.post(f"/api/sovereign/docs/{doc_id}/extract-tasks", json={"approved": True})
    assert no_cid.status_code == 400

    # With confirm_id + approved: writes the stored tasks without calling the LLM again
    approved = client.post(
        f"/api/sovereign/docs/{doc_id}/extract-tasks",
        json={"approved": True, "confirm_id": pbody["confirm_id"]},
    )
    assert approved.status_code == 200
    abody = approved.json()
    assert abody["status"] == "success"
    assert abody["tasks_extracted"] == 1
    assert llm_calls == 1
    tasks_table = next(t for t in rt.db.list_tables() if t["name"] == "Tasks")
    rows = client.get(f"/api/sovereign/tables/{tasks_table['id']}/data").json()["data"]
    assert len(rows) == 1
    assert rows[0][0] == "Send invoice"

    # Re-using the same confirm_id is blocked
    replay = client.post(
        f"/api/sovereign/docs/{doc_id}/extract-tasks",
        json={"approved": True, "confirm_id": pbody["confirm_id"]},
    )
    assert replay.status_code == 409
