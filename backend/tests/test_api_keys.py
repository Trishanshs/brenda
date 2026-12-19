"""API Key Generation & Lifecycle Tests for Brenda (brenda_*)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from main import create_app
from runtime import build_runtime, reset_runtime
from security.tool_audit import redact_secrets


@pytest.fixture()
def client(tmp_path):
    rt = build_runtime(
        db_path=str(tmp_path / "sovereign.db"),
        chroma_dir=str(tmp_path / "chroma"),
        audit_db_path=str(tmp_path / "audit.db"),
    )
    reset_runtime(rt)
    return TestClient(create_app())


def test_brenda_api_key_lifecycle(client: TestClient):
    # Generate
    gen = client.post("/api/keys", json={"name": "n8n workflow"})
    assert gen.status_code == 200
    data = gen.json()["data"]
    key_id = data["id"]
    raw_key = data["key"]
    assert raw_key.startswith("brenda_")
    assert data["name"] == "n8n workflow"

    # Secret redaction compatibility
    assert redact_secrets(f"Authorization: Bearer {raw_key}") != f"Authorization: Bearer {raw_key}"
    assert raw_key not in str(redact_secrets({"api_key": raw_key}))

    # List (never returns raw key or hash)
    listed = client.get("/api/keys")
    assert listed.status_code == 200
    keys = listed.json()["keys"]
    assert len(keys) == 1
    assert keys[0]["id"] == key_id
    assert "key" not in keys[0]
    assert "key_hash" not in keys[0]

    # Verify via X-API-Key
    ver = client.post("/api/keys/verify", headers={"X-API-Key": raw_key})
    assert ver.status_code == 200
    assert ver.json()["valid"] is True
    assert ver.json()["key_id"] == key_id

    # Missing or invalid key rejected
    assert client.post("/api/keys/verify").status_code == 401
    assert client.post("/api/keys/verify", headers={"X-API-Key": "finch_wrong"}).status_code == 401

    # Test endpoint reflects usage_count == 1
    tested = client.post(f"/api/keys/{key_id}/test")
    assert tested.status_code == 200
    assert tested.json()["data"]["valid"] is True
    assert tested.json()["data"]["usage_count"] == 1

    # Rotate key: old key fails, new brenda_ key succeeds
    rot = client.post(f"/api/keys/{key_id}/rotate")
    assert rot.status_code == 200
    new_key = rot.json()["data"]["key"]
    assert new_key.startswith("brenda_")
    assert new_key != raw_key
    assert client.post("/api/keys/verify", headers={"X-API-Key": raw_key}).status_code == 401
    assert client.post("/api/keys/verify", headers={"X-API-Key": new_key}).status_code == 200

    # Revoke
    rev = client.post(f"/api/keys/{key_id}/revoke")
    assert rev.status_code == 200
    assert client.post("/api/keys/verify", headers={"X-API-Key": new_key}).status_code == 401
    assert client.get("/api/keys").json()["keys"] == []

    # Delete
    dele = client.delete(f"/api/keys/{key_id}")
    assert dele.status_code == 200
    assert client.post(f"/api/keys/{key_id}/test").json()["data"]["valid"] is False
