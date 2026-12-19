"""Tier 2 API: Brenda API Key Generation & Lifecycle Router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException

from api.schemas import GenerateApiKeyRequest
from runtime import BrendaRuntime, get_runtime

router = APIRouter(prefix="/api/keys", tags=["keys"])


def verify_brenda_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    rt: BrendaRuntime = Depends(get_runtime),
) -> str:
    """Validate an X-API-Key header against active brenda_* keys."""
    if not x_api_key:
        raise HTTPException(status_code=401, detail="X-API-Key header required")
    key_id = rt.db.validate_api_key(x_api_key)
    if not key_id:
        raise HTTPException(status_code=401, detail="Invalid Brenda API key")
    return key_id


@router.post("")
def generate_api_key(req: GenerateApiKeyRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    name = req.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Key name is required")
    return {"status": "success", "data": rt.db.create_api_key(name)}


@router.get("")
def list_api_keys(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "keys": rt.db.list_api_keys()}


@router.post("/verify")
def verify_api_key_endpoint(key_id: str = Depends(verify_brenda_api_key)) -> dict:
    return {"status": "success", "valid": True, "key_id": key_id}


@router.post("/{key_id}/test")
def test_api_key(key_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "data": rt.db.test_api_key(key_id)}


@router.post("/{key_id}/rotate")
def rotate_api_key(key_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    rotated = rt.db.rotate_api_key(key_id)
    if not rotated:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"status": "success", "data": rotated}


@router.post("/{key_id}/revoke")
def revoke_api_key(key_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    if not rt.db.revoke_api_key(key_id):
        raise HTTPException(status_code=404, detail="Key not found")
    return {"status": "success", "message": f"Key {key_id} revoked"}


@router.delete("/{key_id}")
def delete_api_key(key_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    if not rt.db.delete_api_key(key_id):
        raise HTTPException(status_code=404, detail="Key not found")
    return {"status": "success", "message": f"Key {key_id} deleted permanently"}
