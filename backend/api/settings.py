"""Tier 2 API: Local Model & Runtime Settings Router."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from api.schemas import UpdateSettingsRequest
from core.llm_client import LocalLLMClient
from runtime import BrendaRuntime, get_runtime

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {
        "llm_base_url": rt.llm.base_url,
        "llm_model": rt.llm.model,
        "llm_health": rt.llm.health(),
    }


@router.put("")
def update_settings(req: UpdateSettingsRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    rt.db.set_setting("llm", {"base_url": req.llm_base_url, "model": req.llm_model})
    rt.llm = LocalLLMClient(base_url=req.llm_base_url, model=req.llm_model)
    return {
        "llm_base_url": rt.llm.base_url,
        "llm_model": rt.llm.model,
        "llm_health": rt.llm.health(),
    }
