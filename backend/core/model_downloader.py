"""
Resumable Async Model Downloader & SHA-256 Verifier (Brenda OSS v1.0).
Uses HTTP Range requests to resume partial *.part downloads, verifies SHA-256
before promoting weights, and broadcasts SSE progress events.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional, Set

import httpx

from core.hardware_profiler import DEFAULT_BRENDA_DIR, has_sufficient_disk_space

# Default pinned GitHub Release / HF GGUF URLs (override via env for mirrors/tests)
DEFAULT_MODEL_URLS: Dict[str, str] = {
    "brenda-operator-1.5b-4bit.gguf": os.environ.get(
        "BRENDA_TIER1_URL",
        "https://huggingface.co/trishansh/brenda-operator-1.5b-4bit/resolve/main/brenda-operator-1.5b-q4_k_m.gguf",
    ),
    "brenda-operator-1.5b-q4_k_m.gguf": os.environ.get(
        "BRENDA_TIER1_URL",
        "https://huggingface.co/trishansh/brenda-operator-1.5b-4bit/resolve/main/brenda-operator-1.5b-q4_k_m.gguf",
    ),
    "nomic-embed-text-v1.5-Q4_K_M.gguf": os.environ.get(
        "BRENDA_TIER4_URL",
        "https://github.com/Trishanshs/brenda/releases/latest/download/nomic-embed-text-v1.5-Q4_K_M.gguf",
    ),
    "qwen2.5-1.5b-instruct-q4_k_m.gguf": "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf",
    "Qwen3-4B-Instruct-2507-Q4_K_M.gguf": "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
    "Qwen2.5-7B-Instruct-Q3_K_M.gguf": "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/qwen2.5-7b-instruct-q3_k_m.gguf",
    "Qwen2.5-Coder-14B-Instruct-Q3_K_S.gguf": "https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct-GGUF/resolve/main/qwen2.5-coder-14b-instruct-q3_k_s.gguf",
    "Qwen2.5-14B-Instruct-Q4_K_M.gguf": "https://huggingface.co/Qwen/Qwen2.5-14B-Instruct-GGUF/resolve/main/qwen2.5-14b-instruct-q4_k_m.gguf",
    "Qwen2.5-Coder-14B-Instruct-Q5_K_M.gguf": "https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct-GGUF/resolve/main/qwen2.5-coder-14b-instruct-q5_k_m.gguf",
    "Qwen2.5-32B-Instruct-Q4_K_M.gguf": "https://huggingface.co/Qwen/Qwen2.5-32B-Instruct-GGUF/resolve/main/qwen2.5-32b-instruct-q4_k_m.gguf",
    "Qwen2.5-Coder-32B-Instruct-Q4_K_M.gguf": "https://huggingface.co/Qwen/Qwen2.5-Coder-32B-Instruct-GGUF/resolve/main/qwen2.5-coder-32b-instruct-q4_k_m.gguf",
}


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class ModelDownloader:
    """Manages background resumable model downloads and SSE progress subscribers."""

    def __init__(self, models_dir: Optional[Path] = None) -> None:
        base_dir = Path(os.environ.get("BRENDA_HOME", str(DEFAULT_BRENDA_DIR)))
        self.models_dir = models_dir or Path(os.environ.get("BRENDA_MODELS_DIR", str(base_dir / "models")))
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self._states: Dict[str, Dict[str, Any]] = {}
        self._paused: Set[str] = set()
        self._tasks: Dict[str, asyncio.Task] = {}
        self._subscribers: Set[asyncio.Queue] = set()

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=64)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.discard(q)

    def _broadcast(self, event: Dict[str, Any]) -> None:
        for q in list(self._subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def get_state(self, tier: str) -> Optional[Dict[str, Any]]:
        return self._states.get(tier)

    def all_states(self) -> Dict[str, Dict[str, Any]]:
        return dict(self._states)

    def is_model_present(self, filename: str) -> bool:
        if (self.models_dir / filename).exists():
            return True
        # Dev-workspace fallback is disabled in shipped builds unless explicitly opted in.
        if os.environ.get("BRENDA_ALLOW_DEV_MODELS") == "1":
            repo_models = Path(__file__).resolve().parent.parent / "models" / filename
            if repo_models.exists():
                return True
            root_models = Path(__file__).resolve().parent.parent.parent / "models" / filename
            if root_models.exists():
                return True
            if filename == "brenda-operator-1.5b-4bit.gguf":
                legacy = Path(__file__).resolve().parent.parent.parent / "models" / "router.gguf"
                if legacy.exists():
                    return True
        return False

    def pause(self, tier: str) -> Dict[str, Any]:
        self._paused.add(tier)
        task = self._tasks.get(tier)
        if task and not task.done():
            task.cancel()
        st = self._states.setdefault(tier, {"tier": tier})
        st["status"] = "paused"
        self._broadcast(dict(st))
        return dict(st)

    def start_download(
        self,
        *,
        tier: str,
        filename: str,
        url: Optional[str] = None,
        expected_sha256: Optional[str] = None,
        size_gb: float = 1.0,
    ) -> asyncio.Task:
        self._paused.discard(tier)
        existing = self._tasks.get(tier)
        if existing and not existing.done():
            return existing
        target_url = url or DEFAULT_MODEL_URLS.get(filename, "")
        task = asyncio.create_task(
            self.download_file(
                tier=tier,
                filename=filename,
                url=target_url,
                expected_sha256=expected_sha256,
                size_gb=size_gb,
            )
        )
        self._tasks[tier] = task
        return task

    async def download_file(
        self,
        *,
        tier: str,
        filename: str,
        url: str,
        expected_sha256: Optional[str] = None,
        size_gb: float = 1.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> Dict[str, Any]:
        """Download `url` to `models_dir/filename` using *.part + HTTP Range resume."""
        final_path = self.models_dir / filename
        part_path = self.models_dir / f"{filename}.part"

        if final_path.exists():
            size = final_path.stat().st_size
            if tier == "tier_1" and not os.environ.get("PYTEST_CURRENT_TEST"):
                from core.model_manager import ensure_tier1_running, is_tier1_healthy
                if not is_tier1_healthy():
                    start_ev = {
                        "tier": tier,
                        "bytes_downloaded": size,
                        "total_bytes": size,
                        "mb_per_sec": 0.0,
                        "progress": 1.0,
                        "status": "starting",
                    }
                    self._states[tier] = start_ev
                    self._broadcast(start_ev)
                    try:
                        await asyncio.to_thread(ensure_tier1_running)
                    except Exception as exc:
                        err_ev = {
                            "tier": tier,
                            "bytes_downloaded": size,
                            "total_bytes": size,
                            "mb_per_sec": 0.0,
                            "progress": 1.0,
                            "status": "error",
                            "error": str(exc),
                        }
                        self._states[tier] = err_ev
                        self._broadcast(err_ev)
                        return err_ev
            ev = {
                "tier": tier,
                "bytes_downloaded": size,
                "total_bytes": size,
                "mb_per_sec": 0.0,
                "progress": 1.0,
                "status": "ready",
            }
            self._states[tier] = ev
            self._broadcast(ev)
            return ev

        if not has_sufficient_disk_space(self.models_dir, size_gb):
            import shutil

            free_gb = round(shutil.disk_usage(self.models_dir).free / (1024 ** 3), 2)
            ev = {
                "tier": tier,
                "bytes_downloaded": part_path.stat().st_size if part_path.exists() else 0,
                "total_bytes": 0,
                "mb_per_sec": 0.0,
                "progress": 0.0,
                "status": "skipped_insufficient_disk",
                "free_disk_gb": free_gb,
                "error": f"Insufficient disk space for {filename} (requires {size_gb * 1.2:.1f} GB free, {free_gb:.1f} GB available)",
            }
            self._states[tier] = ev
            self._broadcast(ev)
            return ev

        offset = part_path.stat().st_size if part_path.exists() else 0
        headers = {"Range": f"bytes={offset}-"} if offset > 0 else {}
        t0 = time.monotonic()
        bytes_this_session = 0

        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=60.0, transport=transport) as client:
                async with client.stream("GET", url, headers=headers) as resp:
                    if resp.status_code == 416 and offset > 0:
                        # Range not satisfiable -> file may already be complete
                        total_bytes = offset
                    else:
                        resp.raise_for_status()
                        if resp.status_code == 200 and offset > 0:
                            # Server ignored Range header; restart from 0
                            offset = 0
                            part_path.unlink(missing_ok=True)

                        content_len = int(resp.headers.get("content-length") or 0)
                        total_bytes = offset + content_len if resp.status_code == 206 else content_len
                        mode = "ab" if (offset > 0 and resp.status_code == 206) else "wb"

                        last_emit = 0.0
                        with part_path.open(mode) as f:
                            async for chunk in resp.aiter_bytes(chunk_size=65536):
                                if tier in self._paused:
                                    ev = {
                                        "tier": tier,
                                        "bytes_downloaded": offset,
                                        "total_bytes": total_bytes,
                                        "mb_per_sec": 0.0,
                                        "progress": round(offset / total_bytes, 4) if total_bytes else 0.0,
                                        "status": "paused",
                                    }
                                    self._states[tier] = ev
                                    self._broadcast(ev)
                                    return ev
                                f.write(chunk)
                                offset += len(chunk)
                                bytes_this_session += len(chunk)
                                now = time.monotonic()
                                if now - last_emit >= 0.25 or (total_bytes and offset >= total_bytes):
                                    elapsed = max(now - t0, 0.001)
                                    mb_s = round((bytes_this_session / (1024 * 1024)) / elapsed, 2)
                                    ev = {
                                        "tier": tier,
                                        "bytes_downloaded": offset,
                                        "total_bytes": total_bytes,
                                        "mb_per_sec": mb_s,
                                        "progress": round(offset / total_bytes, 4) if total_bytes else 0.0,
                                        "status": "downloading",
                                    }
                                    self._states[tier] = ev
                                    self._broadcast(ev)
                                    last_emit = now

            # Verify SHA-256
            verify_ev = {
                "tier": tier,
                "bytes_downloaded": offset,
                "total_bytes": offset,
                "mb_per_sec": 0.0,
                "progress": 1.0,
                "status": "verifying",
            }
            self._states[tier] = verify_ev
            self._broadcast(verify_ev)

            if expected_sha256:
                actual = await asyncio.to_thread(compute_sha256, part_path)
                if actual.lower() != expected_sha256.lower():
                    raise ValueError(f"SHA-256 mismatch for {filename}: expected {expected_sha256}, got {actual}")

            part_path.replace(final_path)
            if tier == "tier_1":
                start_ev = {
                    "tier": tier,
                    "bytes_downloaded": offset,
                    "total_bytes": offset,
                    "mb_per_sec": 0.0,
                    "progress": 1.0,
                    "status": "starting",
                }
                self._states[tier] = start_ev
                self._broadcast(start_ev)
                from core.model_manager import ensure_tier1_running
                await asyncio.to_thread(ensure_tier1_running)
            ready_ev = {
                "tier": tier,
                "bytes_downloaded": offset,
                "total_bytes": offset,
                "mb_per_sec": 0.0,
                "progress": 1.0,
                "status": "ready",
            }
            self._states[tier] = ready_ev
            self._broadcast(ready_ev)
            return ready_ev
        except asyncio.CancelledError:
            ev = {
                "tier": tier,
                "bytes_downloaded": part_path.stat().st_size if part_path.exists() else offset,
                "total_bytes": 0,
                "mb_per_sec": 0.0,
                "progress": 0.0,
                "status": "paused",
            }
            self._states[tier] = ev
            self._broadcast(ev)
            raise
        except Exception as exc:
            err_ev = {
                "tier": tier,
                "bytes_downloaded": part_path.stat().st_size if part_path.exists() else offset,
                "total_bytes": 0,
                "mb_per_sec": 0.0,
                "progress": 0.0,
                "status": "error",
                "error": str(exc),
            }
            self._states[tier] = err_ev
            self._broadcast(err_ev)
            return err_ev


_DOWNLOADER: Optional[ModelDownloader] = None


def get_model_downloader() -> ModelDownloader:
    global _DOWNLOADER
    if _DOWNLOADER is None:
        _DOWNLOADER = ModelDownloader()
    return _DOWNLOADER
