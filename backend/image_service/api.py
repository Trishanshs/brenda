"""FastAPI Router for Brenda Image Service (/v1/models, /v1/jobs, /v1/assets)."""
from __future__ import annotations

import asyncio
import json
import os
from typing import List

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from image_service.chat_intent_router import ChatImageIntentRouter
from image_service.engine import get_image_engine
from image_service.registry import get_model_registry
from image_service.schemas import JobCreate, JobResponse, JobStatus

router = APIRouter(prefix="/v1", tags=["Image Engine"])
engine = get_image_engine()
registry = get_model_registry()
chat_image_router = ChatImageIntentRouter()


@router.get("/models")
def list_models() -> dict:
    return registry.list_roles()


@router.get("/jobs", response_model=List[JobResponse])
def list_jobs(limit: int = 50) -> List[JobResponse]:
    items = sorted(engine.jobs.values(), key=lambda j: j.get("created_at", 0), reverse=True)
    return [engine._format_job(j) for j in items[: max(1, min(200, limit))]]


@router.post("/jobs", response_model=JobResponse)
def create_job(req: JobCreate) -> JobResponse:
    from runtime import get_runtime

    rt = get_runtime()
    if not rt.model_manager.is_tier6_allowed():
        raise HTTPException(
            status_code=403,
            detail="Tier 6 image generation requires acknowledging the <= 8 GB RAM risk warning in Settings -> Neural & Models.",
        )
    from image_service.ram_manager import get_ram_manager

    _, avail_gb, pressure = get_ram_manager().check_free_memory(min_free_gb=0.0)
    if pressure >= 4:
        raise HTTPException(
            status_code=503,
            detail=f"Insufficient free memory (macOS pressure level {pressure}, {avail_gb:.1f} GB available). Close other apps before generating images.",
        )
    return engine.create_job(req)


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: str) -> JobResponse:
    job = engine.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str) -> dict:
    if not engine.cancel_job(job_id):
        raise HTTPException(status_code=400, detail="Job could not be cancelled")
    return {"status": "cancelled", "job_id": job_id}


@router.get("/jobs/{job_id}/events")
async def stream_job_events(job_id: str):
    job = engine.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    async def event_gen():
        queue: asyncio.Queue = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def on_prog(evt: dict) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, evt)

        engine.subscribers.setdefault(job_id, []).append(on_prog)
        try:
            yield f"data: {json.dumps({'job_id': job_id, 'progress': job.progress, 'step': job.step, 'status': job.status.value})}\n\n"
            while True:
                cur = engine.get_job(job_id)
                if cur and cur.status in (JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED):
                    break
                try:
                    evt = await asyncio.wait_for(queue.get(), timeout=1.0)
                    yield f"data: {json.dumps(evt)}\n\n"
                except asyncio.TimeoutError:
                    continue
        finally:
            subs = engine.subscribers.get(job_id, [])
            if on_prog in subs:
                subs.remove(on_prog)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.get("/assets/{filename}")
def get_asset(filename: str):
    safe = os.path.basename(filename)
    path = os.path.join(engine.assets_dir, safe)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Asset not found")
    return FileResponse(path, media_type="image/png")
