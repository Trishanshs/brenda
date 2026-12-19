"""Regression tests for the ported Sovereign Ledger & Interactive Builder routes."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from main import create_app
from runtime import build_runtime, reset_runtime


@pytest.fixture()
def client(tmp_path):
    rt = build_runtime(
        db_path=str(tmp_path / "sovereign.db"),
        chroma_dir=str(tmp_path / "chroma"),
        audit_db_path=str(tmp_path / "audit.db"),
    )
    reset_runtime(rt)
    app = create_app()
    return TestClient(app)


def test_sovereign_ledger_crud_and_export(client: TestClient):
    res = client.post("/api/sovereign/tables", json={"name": "Deals", "columns": ["Account", "ARR"]})
    assert res.status_code == 200
    tbl = res.json()["table"]
    tid = tbl["id"]

    row_res = client.post(f"/api/sovereign/tables/{tid}/rows", json={"values": ["Acme", "12000"]})
    assert row_res.status_code == 200
    row_id = row_res.json()["row_id"]

    data_res = client.get(f"/api/sovereign/tables/{tid}/data")
    assert data_res.status_code == 200
    payload = data_res.json()
    assert len(payload["data"]) == 1
    col_id = payload["columns"][1]["id"]

    cell_res = client.patch("/api/sovereign/cell", json={"row_id": row_id, "col_id": col_id, "value": "15000"})
    assert cell_res.status_code == 200

    csv_res = client.get(f"/api/sovereign/tables/{tid}/export-csv")
    assert csv_res.status_code == 200
    assert "15000" in csv_res.text

    doc_res = client.post("/api/sovereign/docs", json={"title": "Deals Report", "content": "# Deals"})
    assert doc_res.status_code == 200
    assert doc_res.json()["doc"]["title"] == "Deals Report"


def test_sovereign_projects_and_builder_sources(client: TestClient):
    proj_res = client.get("/api/sovereign/projects")
    assert proj_res.status_code == 200
    assert proj_res.json()["projects"] == []

    src_res = client.get("/api/builder/sources")
    assert src_res.status_code == 200
    body = src_res.json()
    assert "brain_docs" in body and "ledger_tables" in body and "draft_docs" in body
