"""Brenda Image Engine & Durable Job Orchestrator (FLUX.1-schnell + SDXL-Lightning)."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Tuple

from image_service.flux_prompter import get_flux_prompter
from image_service.flux_runner import get_flux_runner
from image_service.ram_manager import get_ram_manager
from image_service.registry import get_model_registry
from image_service.schemas import JobCreate, JobParams, JobResponse, JobStatus, JobType, QualityTier

logger = logging.getLogger("ImageEngine")

ASPECT_RATIO_MAP: Dict[str, Tuple[int, int]] = {
    "1:1": (1024, 1024),
    "4:3": (1024, 768),
    "3:4": (768, 1024),
    "16:9": (1280, 720),
    "9:16": (720, 1280),
}


class ImageServiceEngine:
    def __init__(self, storage_dir: Optional[str] = None) -> None:
        brenda_home = os.environ.get("BRENDA_HOME")
        base_data = (
            os.path.join(brenda_home, "data", "image_service")
            if brenda_home
            else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "image_service"))
        )
        self.storage_dir = storage_dir or base_data
        self.assets_dir = os.path.join(self.storage_dir, "assets")
        os.makedirs(self.assets_dir, exist_ok=True)

        self.db_path = os.path.join(self.storage_dir, "jobs.db")
        self._db_lock = threading.Lock()
        self._init_jobs_db()

        self.registry = get_model_registry()
        self.jobs: Dict[str, Dict[str, Any]] = self._load_recent_jobs(limit=200)
        self.subscribers: Dict[str, List[Callable[[Dict[str, Any]], None]]] = {}
        self.executor = ThreadPoolExecutor(max_workers=2)
        self._sdxl_pipe = None

    def _init_jobs_db(self) -> None:
        with self._db_lock:
            conn = sqlite3.connect(self.db_path)
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS jobs (
                        id TEXT PRIMARY KEY,
                        type TEXT NOT NULL,
                        status TEXT NOT NULL,
                        created_at REAL NOT NULL,
                        started_at REAL,
                        completed_at REAL,
                        progress INTEGER DEFAULT 0,
                        step TEXT,
                        params_json TEXT NOT NULL,
                        results_json TEXT NOT NULL,
                        error TEXT,
                        provenance_json TEXT NOT NULL,
                        metadata_json TEXT NOT NULL
                    )
                    """
                )
                conn.commit()
            finally:
                conn.close()

    def _persist_job(self, rec: Dict[str, Any]) -> None:
        with self._db_lock:
            conn = sqlite3.connect(self.db_path)
            try:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO jobs (
                        id, type, status, created_at, started_at, completed_at,
                        progress, step, params_json, results_json, error,
                        provenance_json, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rec["id"],
                        rec["type"],
                        rec["status"],
                        rec["created_at"],
                        rec.get("started_at"),
                        rec.get("completed_at"),
                        int(rec.get("progress", 0)),
                        rec.get("step"),
                        json.dumps(rec.get("params", {})),
                        json.dumps(rec.get("results", {})),
                        rec.get("error"),
                        json.dumps(rec.get("provenance", {})),
                        json.dumps(rec.get("metadata", {})),
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def _row_to_record(self, row: tuple) -> Dict[str, Any]:
        return {
            "id": row[0],
            "type": row[1],
            "status": row[2],
            "created_at": row[3],
            "started_at": row[4],
            "completed_at": row[5],
            "progress": row[6] or 0,
            "step": row[7],
            "params": json.loads(row[8] or "{}"),
            "results": json.loads(row[9] or "{}"),
            "error": row[10],
            "provenance": json.loads(row[11] or "{}"),
            "metadata": json.loads(row[12] or "{}"),
        }

    def _load_recent_jobs(self, limit: int = 200) -> Dict[str, Dict[str, Any]]:
        out: Dict[str, Dict[str, Any]] = {}
        with self._db_lock:
            conn = sqlite3.connect(self.db_path)
            try:
                rows = conn.execute(
                    "SELECT id, type, status, created_at, started_at, completed_at, progress, step, "
                    "params_json, results_json, error, provenance_json, metadata_json "
                    "FROM jobs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
                for row in rows:
                    rec = self._row_to_record(row)
                    if rec["status"] in (JobStatus.QUEUED, JobStatus.RUNNING):
                        rec["status"] = JobStatus.FAILED
                        rec["error"] = "Interrupted by server restart"
                    out[rec["id"]] = rec
            finally:
                conn.close()
        return out

    def _format_job(self, rec: Dict[str, Any]) -> JobResponse:
        return JobResponse(
            id=rec["id"],
            type=JobType(rec["type"]),
            status=JobStatus(rec["status"]),
            created_at=rec["created_at"],
            started_at=rec.get("started_at"),
            completed_at=rec.get("completed_at"),
            progress=rec.get("progress", 0),
            step=rec.get("step"),
            params=JobParams(**rec.get("params", {})),
            results=rec.get("results", {}),
            error=rec.get("error"),
            provenance=rec.get("provenance", {}),
            metadata=rec.get("metadata", {}),
        )

    def _emit(self, job_id: str, progress: int, step: str, status: str) -> None:
        rec = self.jobs.get(job_id)
        if rec:
            rec["progress"] = progress
            rec["step"] = step
            rec["status"] = status
            self._persist_job(rec)
        evt = {"job_id": job_id, "progress": progress, "step": step, "status": status}
        for cb in list(self.subscribers.get(job_id, [])):
            try:
                cb(evt)
            except Exception:
                pass

    def create_job(self, req: JobCreate) -> JobResponse:
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        rec = {
            "id": job_id,
            "type": req.type.value,
            "status": JobStatus.QUEUED.value,
            "created_at": time.time(),
            "started_at": None,
            "completed_at": None,
            "progress": 0,
            "step": "Queued",
            "params": req.params.model_dump(),
            "results": {},
            "error": None,
            "provenance": {},
            "metadata": req.metadata,
        }
        self.jobs[job_id] = rec
        self._persist_job(rec)
        self.subscribers[job_id] = []
        self.executor.submit(self._execute_job, job_id)
        return self._format_job(rec)

    def get_job(self, job_id: str) -> Optional[JobResponse]:
        rec = self.jobs.get(job_id)
        if not rec:
            return None
        return self._format_job(rec)

    def cancel_job(self, job_id: str) -> bool:
        rec = self.jobs.get(job_id)
        if not rec or rec["status"] not in (JobStatus.QUEUED.value, JobStatus.RUNNING.value):
            return False
        rec["completed_at"] = time.time()
        self._emit(job_id, rec.get("progress", 0), "Cancelled", JobStatus.CANCELLED.value)
        return True

    def _get_sdxl_pipe(self):
        """Loads local StableDiffusionXLPipeline + SDXL-Lightning 4-step LoRA if cached."""
        if self._sdxl_pipe is not None:
            return self._sdxl_pipe
        import torch
        from diffusers import AutoencoderKL, EulerDiscreteScheduler, StableDiffusionXLPipeline
        from huggingface_hub import hf_hub_download

        device = "mps" if torch.backends.mps.is_available() else "cpu"
        dtype = torch.bfloat16 if device == "mps" else torch.float32
        cache_dir = os.path.expanduser("~/.cache/huggingface/hub")
        vae = AutoencoderKL.from_pretrained(
            "madebyollin/sdxl-vae-fp16-fix",
            cache_dir=cache_dir,
            torch_dtype=dtype,
            local_files_only=True,
            low_cpu_mem_usage=True,
        )
        pipe = StableDiffusionXLPipeline.from_pretrained(
            "stabilityai/stable-diffusion-xl-base-1.0",
            vae=vae,
            cache_dir=cache_dir,
            torch_dtype=dtype,
            local_files_only=True,
            low_cpu_mem_usage=True,
        )
        pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
        lora_path = hf_hub_download(
            "ByteDance/SDXL-Lightning", "sdxl_lightning_4step_lora.safetensors", cache_dir=cache_dir, local_files_only=True
        )
        pipe.load_lora_weights(lora_path)
        pipe.fuse_lora()
        pipe.unload_lora_weights()
        import gc

        gc.collect()
        # Avoid enable_attention_slicing("max") on MPS: it triggers NaN latents at 1024x1024.
        try:
            pipe.vae.enable_slicing()
            pipe.vae.enable_tiling()
        except Exception:
            pass
        if device == "mps":
            # sequential_cpu_offload produces NaN latents on MPS; model-level offload keeps memory bounded cleanly.
            try:
                pipe.enable_model_cpu_offload(device=device)
            except Exception:
                pipe.to(device)
        else:
            pipe.to(device)
        self._sdxl_pipe = pipe
        return self._sdxl_pipe

    def _run_sdxl(
        self,
        prompt: str,
        output_path: str,
        width: int,
        height: int,
        seed: Optional[int],
        progress_cb=None,
    ) -> str:
        import torch

        ram_mgr = get_ram_manager()
        if progress_cb:
            progress_cb(15, "Freeing memory (unloading other models)...")
        ram_mgr.hibernate_all()
        try:
            ok, avail_gb, pressure = ram_mgr.check_free_memory(min_free_gb=4.5)
            if not ok:
                raise RuntimeError(
                    f"Insufficient free memory for image generation ({avail_gb:.1f} GB available, "
                    f"pressure level {pressure}; need >= 4.5 GB free). Close other apps and retry."
                )
            if progress_cb:
                progress_cb(30, "Synthesizing image with SDXL-Lightning (4-step)...")
            pipe = self._get_sdxl_pipe()
            gen = torch.Generator(device="cpu").manual_seed(seed) if seed is not None else None
            image = pipe(
                prompt=prompt,
                num_inference_steps=4,
                guidance_scale=0.0,
                width=width,
                height=height,
                generator=gen,
            ).images[0]
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            image.save(output_path)
            return "SDXL-Lightning (4-step)"
        finally:
            if self._sdxl_pipe is not None:
                try:
                    self._sdxl_pipe.to("cpu")
                except Exception:
                    pass
                self._sdxl_pipe = None
            ram_mgr.restore_all()

    def _execute_job(self, job_id: str) -> None:
        rec = self.jobs[job_id]
        if rec["status"] == JobStatus.CANCELLED.value:
            return
        rec["started_at"] = time.time()
        self._emit(job_id, 5, "Starting image synthesis...", JobStatus.RUNNING.value)

        params = JobParams(**rec["params"])
        raw_prompt = (params.prompt or params.instruction or "").strip() or "a minimalist geometric emblem"
        is_logo = any(w in raw_prompt.lower() for w in ("logo", "icon", "emblem", "brand mark"))
        enhanced = get_flux_prompter().enhance(raw_prompt, is_logo=is_logo)
        width, height = ASPECT_RATIO_MAP.get(params.aspect_ratio, (1024, 1024))
        steps = 6 if params.quality_tier == QualityTier.QUALITY else 4

        asset_name = f"{uuid.uuid4().hex[:12]}.png"
        output_path = os.path.join(self.assets_dir, asset_name)
        ref_path = None
        if params.reference_asset_ids:
            cand = os.path.join(self.assets_dir, os.path.basename(params.reference_asset_ids[0]))
            if os.path.exists(cand):
                ref_path = cand

        def _on_prog(pct: int, step_msg: str) -> None:
            self._emit(job_id, pct, step_msg, JobStatus.RUNNING.value)

        try:
            model_used = None
            errors: List[str] = []
            sdxl_missing_deps = False

            if params.backend in ("auto", "sdxl"):
                try:
                    model_used = self._run_sdxl(enhanced, output_path, width, height, params.seed, progress_cb=_on_prog)
                except ImportError as sdxl_err:
                    sdxl_missing_deps = True
                    errors.append(f"SDXL: {sdxl_err}")
                    logger.warning("SDXL dependencies unavailable (%s); falling back to FLUX.1-schnell", sdxl_err)
                except Exception as sdxl_err:
                    errors.append(f"SDXL: {sdxl_err}")
                    if params.backend == "sdxl" or "Insufficient free memory" in str(sdxl_err):
                        raise

            if model_used is None and (params.backend in ("auto", "flux") or sdxl_missing_deps):
                try:
                    get_flux_runner().generate_image(
                        prompt=enhanced,
                        output_path=output_path,
                        quantize=4,
                        steps=steps,
                        width=width,
                        height=height,
                        seed=params.seed,
                        image_path=ref_path,
                        image_strength=params.image_strength,
                        progress_cb=_on_prog,
                    )
                    model_used = "FLUX.1 [schnell]"
                except Exception as flux_err:
                    errors.append(f"FLUX: {flux_err}")

            if model_used is None or not os.path.exists(output_path):
                raise RuntimeError(" | ".join(errors) or "No diffusion backend succeeded")

            rec["completed_at"] = time.time()
            rec["results"] = {
                "asset_id": asset_name,
                "asset_url": f"/v1/assets/{asset_name}",
                "enhanced_prompt": enhanced,
                "width": width,
                "height": height,
            }
            rec["provenance"] = {"model": model_used, "steps": steps, "aspect_ratio": params.aspect_ratio}
            self._emit(job_id, 100, "Complete", JobStatus.SUCCEEDED.value)
        except Exception as exc:
            rec["completed_at"] = time.time()
            rec["error"] = str(exc)
            self._emit(job_id, 0, "Failed", JobStatus.FAILED.value)


_engine: Optional[ImageServiceEngine] = None


def get_image_engine() -> ImageServiceEngine:
    global _engine
    if _engine is None:
        _engine = ImageServiceEngine()
    return _engine
