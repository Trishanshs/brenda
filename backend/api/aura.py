"""Tier 2 API: Aura Personas & Streaming Rephraser Router."""
from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from core.rephraser import analyze_and_generate_aura, stream_rephrase_pipeline
from runtime import BrendaRuntime, get_runtime

router = APIRouter(prefix="/api/aura", tags=["aura"])


class AuraRephraseStreamRequest(BaseModel):
    text: str = Field(min_length=1)
    aura_id: Optional[str] = None
    mode: str = "fast"
    strength: int = Field(default=3, ge=1, le=5)
    length: str = "same"
    instruction: Optional[str] = None


class AuraSaveRequest(BaseModel):
    aura_id: Optional[str] = None
    aura_name: str = Field(min_length=1, max_length=120)
    prompt: str = Field(min_length=1)
    samples: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AuraGenerateRequest(BaseModel):
    aura_name: str = Field(min_length=1, max_length=120)
    contents: List[str] = Field(default_factory=list)
    traits: List[str] = Field(default_factory=list)
    save: bool = False


@router.get("/list")
def list_auras(limit: int = 50, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    auras = rt.db.list_auras(limit=limit)
    return {"status": "success", "auras": auras, "count": len(auras)}


@router.post("/generate")
def generate_aura(req: AuraGenerateRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    try:
        res = analyze_and_generate_aura(req.aura_name, req.contents, rt, traits=req.traits)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as err:
        raise HTTPException(status_code=500, detail=str(err))

    aura_id = uuid.uuid4().hex
    res["aura_id"] = aura_id
    if req.save:
        meta = {
            "aura_id": aura_id,
            "description": res["analysis"].get("voice_personality", ""),
            "sample_count": len(res["samples"]),
            "samples": res["samples"],
            "traits": res["traits"],
            "analysis": res["analysis"],
        }
        rt.db.upsert_aura(aura_name=req.aura_name, prompt=res["master_prompt"], metadata=meta, aura_id=aura_id)
    return res


@router.post("/save")
def save_aura(req: AuraSaveRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    meta = dict(req.metadata or {})
    if req.samples:
        meta["samples"] = req.samples
        meta["sample_count"] = len(req.samples)
    saved = rt.db.upsert_aura(
        aura_name=req.aura_name,
        prompt=req.prompt,
        metadata=meta,
        aura_id=req.aura_id or uuid.uuid4().hex,
    )
    return {"status": "success", "aura_id": saved["aura_id"], "aura": saved}


@router.post("/rephrase/stream")
async def aura_rephrase_stream(
    req: AuraRephraseStreamRequest,
    rt: BrendaRuntime = Depends(get_runtime),
) -> StreamingResponse:
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text to rephrase cannot be empty")

    def event_generator():
        try:
            yield from stream_rephrase_pipeline(
                req.text,
                rt,
                aura_id=req.aura_id or None,
                mode=req.mode,
                strength=req.strength,
                length=req.length,
                instruction=req.instruction,
            )
        except Exception as err:
            yield f"data: {json.dumps({'stage': 'error', 'msg': str(err)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.get("/{aura_id}")
def get_aura(aura_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    aura = rt.db.get_aura(aura_id)
    if not aura:
        raise HTTPException(status_code=404, detail="Aura not found")
    return {"status": "success", "aura": aura}


@router.delete("/{aura_id}")
def delete_aura(aura_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    if not rt.db.delete_aura(aura_id):
        raise HTTPException(status_code=404, detail="Aura not found")
    return {"status": "success", "aura_id": aura_id}
