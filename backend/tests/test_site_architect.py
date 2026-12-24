"""Tests for Site Architect /api/generate-tool endpoint."""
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


def test_generate_tool_returns_jsx_and_fallback(tmp_path, monkeypatch) -> None:
    import api.site_architect as sa

    client = _make_client(tmp_path)

    monkeypatch.setattr(
        sa,
        "raw_chat_completion",
        lambda *a, **kw: '```jsx\n<div className="p-4"><textarea value="{"url": "https://example.com"}"></textarea></div>\n```',
    )
    r1 = client.post("/api/generate-tool", json={"prompt": "Expense Claim Tool"})
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["status"] == "success"
    assert d1["jsx_code"].startswith("<div")
    assert "defaultValue={'{\"url\": \"https://example.com\"}'}" in d1["jsx_code"]

    def _boom(*_a, **_kw):
        raise RuntimeError("offline")

    monkeypatch.setattr(sa, "raw_chat_completion", _boom)
    r2 = client.post("/api/generate-tool", json={"prompt": "Expense Claim Tool"})
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["status"] == "success"
    assert "Expense Claim Tool" in d2["jsx_code"]
    assert d2["jsx_code"].startswith("<div")
    assert d2["dag_graph"]["id"]
    wfs = client.get("/api/dag/workflows").json()["workflows"]
    assert any(w["id"] == d2["dag_graph"]["id"] for w in wfs)
