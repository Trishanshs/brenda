"""Tier 2 API: Draft Router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from api.schemas import CreateDraftRequest, UpdateDraftRequest
from runtime import BrendaRuntime, get_runtime

router = APIRouter(prefix="/api/draft", tags=["draft"])


@router.get("/docs")
def list_drafts(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"drafts": rt.db.list_drafts()}


@router.post("/docs")
def create_draft(req: CreateDraftRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.create_draft(title=req.title, content=req.content, tags=req.tags)
    return {"draft": doc}


@router.get("/docs/{doc_id}")
def get_draft(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.get_draft(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Draft not found")
    return {"draft": doc}


@router.patch("/docs/{doc_id}")
def update_draft(doc_id: str, req: UpdateDraftRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.update_draft(doc_id, title=req.title, content=req.content)
    if not doc:
        raise HTTPException(status_code=404, detail="Draft not found")
    return {"draft": doc}


@router.delete("/docs/{doc_id}")
def delete_draft(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    if not rt.db.delete_draft(doc_id):
        raise HTTPException(status_code=404, detail="Draft not found")
    return {"deleted": True, "doc_id": doc_id}
