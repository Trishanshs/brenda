"""
Model Manager & Tier Aliasing Engine (Brenda OSS v1.0).
Handles 8 GB Tier 3 -> Tier 2 consolidation, dynamic llama-server CLI flags
(including KV cache quantization), and Tier 6 exclusive memory gating.
"""
from __future__ import annotations

from contextlib import contextmanager
import logging
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

import httpx

from core.llm_client import LocalLLMClient
from image_service.ram_manager import get_ram_manager

logger = logging.getLogger("ModelManager")

CODE_MODIFIER_PROMPT = (
    "\n[Code & Site Architect Mode]: Prioritize clean, complete, production-ready code, "
    "strict syntax validity, and minimal prose."
)


class Tier6LockedError(PermissionError):
    """Raised when Tier 6 is invoked on <= 8 GB hardware without explicit user consent."""


class ModelManager:
    """Resolves active LLM tiers, llama-server launch flags, and Tier 6 exclusive execution."""

    def __init__(self, profile: Dict[str, Any], db: Any = None) -> None:
        self.profile = profile
        self.db = db

    @property
    def policy(self) -> Dict[str, Any]:
        return self.profile.get("policy") or {}

    @property
    def hardware(self) -> Dict[str, Any]:
        return self.profile.get("hardware") or {}

    def resolve_tier(
        self,
        requested_tier: str,
        *,
        tier1_llm: LocalLLMClient,
        tier2_llm: LocalLLMClient,
        tier3_llm: LocalLLMClient,
    ) -> Tuple[LocalLLMClient, str, str]:
        """Return (client, effective_tier, system_prompt_suffix)."""
        norm = (requested_tier or "auto").lower().strip()
        if norm in ("tier1", "tier_1", "router"):
            return tier1_llm, "tier_1", ""

        if norm in ("tier3", "tier_3", "coder"):
            if self.policy.get("tier_3_aliased_to") == "tier_2":
                return tier2_llm, "tier_2", CODE_MODIFIER_PROMPT
            return tier3_llm, "tier_3", ""

        if norm in ("tier2", "tier_2", "reasoner"):
            return tier2_llm, "tier_2", ""

        return tier1_llm, "tier_1", ""

    def build_llama_server_args(
        self,
        *,
        tier: str,
        model_path: Path,
        port: int,
        gpu_layers: int = 99,
        cache_ram: int = 0,
    ) -> List[str]:
        """Build llama-server CLI flags enforcing hardware n_ctx, cache-ram cap, and KV cache quantization."""
        if tier == "tier_1":
            n_ctx = int(self.policy.get("router_max_tokens") or 4096)
        else:
            n_ctx = int(self.policy.get("max_chat_tokens") or 16384)

        backend = (self.hardware.get("backend") or "").lower()
        ngl = 0 if backend.startswith("cpu") else gpu_layers

        args = [
            "-m",
            str(model_path),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "-ngl",
            str(ngl),
            "-c",
            str(n_ctx),
            "--cache-ram",
            str(cache_ram),
            "--metrics",
        ]

        if tier != "tier_1":
            args.extend(["-np", "1"])
        if tier != "tier_1" and self.policy.get("kv_cache_quant") == "q8_0":
            args.extend(["--cache-type-k", "q8_0", "--cache-type-v", "q8_0"])

        return args

    def is_tier6_allowed(self) -> bool:
        """Check whether Tier 6 diffusion is unlocked on this machine."""
        if not self.policy.get("tier_6_requires_risk_ack"):
            return True
        if self.db is None:
            return False
        ack = self.db.get_setting("tier6_ack", {}) or {}
        return bool(ack.get("acknowledged"))

    def run_tier6_exclusive(self, fn: Callable[[], Any]) -> Any:
        """Execute Tier 6 diffusion exclusively by unloading Tier 2/3 before and restoring after."""
        if not self.is_tier6_allowed():
            raise Tier6LockedError(
                "Tier 6 image generation is locked on <= 8 GB machines until the RAM risk warning is acknowledged."
            )
        ram_mgr = get_ram_manager()
        ram_mgr.hibernate_all()
        try:
            return fn()
        finally:
            ram_mgr.restore_all()


def _resolve_llama_bin(repo_root: Path) -> Path:
    env_bin = os.environ.get("BRENDA_LLAMA_BIN")
    if env_bin:
        return Path(env_bin)
    exe_sibling = Path(sys.executable).resolve().parents[1] / "brenda_llm/llama-server"
    if exe_sibling.exists():
        return exe_sibling
    return repo_root / "desktop/src-tauri/resources/brenda_llm/llama-server"


class ReasonerProcessManager:
    """Loads the Tier 2 reasoner llama-server on demand and unloads it after idle timeout."""

    def __init__(
        self,
        model_manager: ModelManager,
        *,
        llama_bin: Optional[Path] = None,
        model_path: Optional[Path] = None,
        port: int = 8181,
        idle_timeout_s: float = 60.0,
        startup_timeout_s: float = 30.0,
        cache_ram: int = 0,
    ) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        self.model_manager = model_manager
        self.llama_bin = llama_bin or _resolve_llama_bin(repo_root)
        from core.app_paths import get_brenda_home

        brenda_t2 = get_brenda_home() / "models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
        repo_qwen3 = repo_root / "models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
        default_t2 = brenda_t2 if brenda_t2.exists() else (repo_qwen3 if repo_qwen3.exists() else repo_root / "models/reasoner.gguf")
        self.model_path = model_path or Path(
            os.environ.get("BRENDA_REASONER_MODEL_PATH") or default_t2
        )
        self.port = port
        self.idle_timeout_s = idle_timeout_s
        self.startup_timeout_s = startup_timeout_s
        self.cache_ram = cache_ram

        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None
        self._log_file: Any = None
        self._in_use: int = 0
        self._last_used: float = 0.0
        self._reaper_started: bool = False

    def _is_healthy(self) -> bool:
        try:
            with httpx.Client(timeout=1.5, trust_env=False) as client:
                r = client.get(f"http://127.0.0.1:{self.port}/health")
                return r.status_code == 200
        except Exception:
            return False

    def _start_reaper_locked(self) -> None:
        if self._reaper_started or self.idle_timeout_s <= 0:
            return
        self._reaper_started = True
        poll_s = min(5.0, max(0.05, self.idle_timeout_s / 2.0))

        def _reap_loop() -> None:
            while True:
                time.sleep(poll_s)
                with self._lock:
                    if (
                        self._proc is not None
                        and self._proc.poll() is None
                        and self._in_use == 0
                        and (time.monotonic() - self._last_used) >= self.idle_timeout_s
                    ):
                        logger.info("Unloading idle reasoner llama-server after %.1fs", self.idle_timeout_s)
                        self._unload_locked()

        threading.Thread(target=_reap_loop, daemon=True, name="reasoner-idle-reaper").start()

    def ensure_running(self) -> None:
        with self._lock:
            self._last_used = time.monotonic()
            if self._proc is not None and self._proc.poll() is None:
                if self._is_healthy():
                    return
            elif self._is_healthy():
                return

            if not self.llama_bin.exists() or not self.model_path.exists():
                raise FileNotFoundError(
                    f"Reasoner binary or model missing: {self.llama_bin} / {self.model_path}"
                )

            args = self.model_manager.build_llama_server_args(
                tier="tier_2",
                model_path=self.model_path,
                port=self.port,
                cache_ram=self.cache_ram,
            )
            try:
                self._log_file = open("/tmp/brenda_reasoner.log", "a")
                out_stream = self._log_file
            except OSError:
                out_stream = subprocess.DEVNULL

            self._proc = subprocess.Popen(
                [str(self.llama_bin), *args],
                cwd=str(self.llama_bin.parent),
                stdout=out_stream,
                stderr=out_stream,
                start_new_session=True,
            )
            self._start_reaper_locked()

        deadline = time.monotonic() + self.startup_timeout_s
        while time.monotonic() < deadline:
            if self._proc is not None and self._proc.poll() is not None:
                raise RuntimeError(f"Reasoner llama-server exited early with code {self._proc.returncode}")
            if self._is_healthy():
                with self._lock:
                    self._last_used = time.monotonic()
                return
            time.sleep(0.25)
        self.unload()
        raise TimeoutError(f"Reasoner llama-server on :{self.port} did not become healthy within {self.startup_timeout_s}s")

    @contextmanager
    def use(self) -> Iterator[None]:
        with self._lock:
            self._in_use += 1
        try:
            self.ensure_running()
            yield
        finally:
            with self._lock:
                self._in_use = max(0, self._in_use - 1)
                self._last_used = time.monotonic()

    def _unload_locked(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2.0)
        if self._log_file is not None:
            try:
                self._log_file.close()
            except Exception:
                pass
            self._log_file = None

    def unload(self) -> None:
        with self._lock:
            self._unload_locked()


_TIER1_LOCK = threading.Lock()
_TIER1_PROC: Optional[subprocess.Popen] = None
_TIER1_LOG: Any = None


def is_tier1_healthy(port: int = 8180) -> bool:
    try:
        with httpx.Client(timeout=0.5, trust_env=False) as client:
            return client.get(f"http://127.0.0.1:{port}/health").status_code == 200
    except Exception:
        return False


def _is_port_listening(port: int) -> bool:
    import socket
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            return True
    except OSError:
        return False


def ensure_tier1_running(port: int = 8180, startup_timeout_s: float = 30.0) -> None:
    """Start Tier 1 router llama-server on `port` if not already healthy."""
    global _TIER1_PROC, _TIER1_LOG
    if is_tier1_healthy(port):
        return

    with _TIER1_LOCK:
        if is_tier1_healthy(port):
            return
        if not _is_port_listening(port) and (_TIER1_PROC is None or _TIER1_PROC.poll() is not None):
            repo_root = Path(__file__).resolve().parents[2]
            llama_bin = _resolve_llama_bin(repo_root)
            if not llama_bin.exists():
                raise FileNotFoundError(f"llama-server binary not found at {llama_bin}")

            from core.app_paths import get_brenda_home

            base_dir = get_brenda_home()
            models_dir = Path(os.environ.get("BRENDA_MODELS_DIR", str(base_dir / "models")))
            candidates = [
                models_dir / "brenda-operator-1.5b-4bit.gguf",
                models_dir / "brenda-operator-1.5b-q4_k_m.gguf",
            ]
            if os.environ.get("BRENDA_ALLOW_DEV_MODELS") == "1":
                candidates.append(repo_root / "models/router.gguf")
            model_path = next((p for p in candidates if p.exists()), None)
            if model_path is None:
                raise FileNotFoundError(f"Tier 1 model not found in {models_dir}")

            try:
                _TIER1_LOG = open("/tmp/brenda_llm.log", "a")
                out_stream: Any = _TIER1_LOG
            except OSError:
                out_stream = subprocess.DEVNULL
            _TIER1_PROC = subprocess.Popen(
                [
                    str(llama_bin),
                    "-m", str(model_path),
                    "--host", "127.0.0.1",
                    "--port", str(port),
                    "-ngl", "99",
                    "-c", "4096",
                    "--cache-ram", "0",
                    "--metrics",
                ],
                cwd=str(llama_bin.parent),
                stdout=out_stream,
                stderr=out_stream,
                start_new_session=True,
            )

    deadline = time.monotonic() + startup_timeout_s
    while time.monotonic() < deadline:
        if _TIER1_PROC is not None and _TIER1_PROC.poll() is not None:
            raise RuntimeError(f"Tier 1 llama-server exited early with code {_TIER1_PROC.returncode}")
        if is_tier1_healthy(port):
            return
        time.sleep(0.25)
    raise TimeoutError(f"Tier 1 llama-server on :{port} did not become healthy within {startup_timeout_s}s")


def stop_tier1_server() -> None:
    global _TIER1_PROC, _TIER1_LOG
    with _TIER1_LOCK:
        proc = _TIER1_PROC
        _TIER1_PROC = None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2.0)
        if _TIER1_LOG is not None:
            try:
                _TIER1_LOG.close()
            except Exception:
                pass
            _TIER1_LOG = None


_EMBED_PROC: Optional[subprocess.Popen] = None
_EMBED_LOCK = threading.Lock()


def ensure_embed_running(port: int = 8183, startup_timeout_s: float = 20.0) -> None:
    """Start nomic-embed llama-server on `port` if not already listening."""
    global _EMBED_PROC
    if is_tier1_healthy(port):
        return
    with _EMBED_LOCK:
        if is_tier1_healthy(port):
            return
        if not _is_port_listening(port) and (_EMBED_PROC is None or _EMBED_PROC.poll() is not None):
            from core.app_paths import get_brenda_home

            repo_root = Path(__file__).resolve().parents[2]
            llama_bin = _resolve_llama_bin(repo_root)
            if not llama_bin.exists():
                raise FileNotFoundError(f"llama-server binary not found at {llama_bin}")
            models_dir = Path(os.environ.get("BRENDA_MODELS_DIR", str(get_brenda_home() / "models")))
            candidates = [
                models_dir / "nomic-embed-text-v1.5-Q4_K_M.gguf",
                models_dir / "nomic-embed.gguf",
            ]
            if os.environ.get("BRENDA_ALLOW_DEV_MODELS") == "1":
                candidates.append(repo_root / "models/nomic-embed.gguf")
            model_path = next((p for p in candidates if p.exists()), None)
            if model_path is None:
                raise FileNotFoundError(f"Nomic embed model not found in {models_dir}")
            try:
                log_f: Any = open("/tmp/brenda_embed.log", "a")
            except OSError:
                log_f = subprocess.DEVNULL
            _EMBED_PROC = subprocess.Popen(
                [
                    str(llama_bin),
                    "-m", str(model_path),
                    "--host", "127.0.0.1",
                    "--port", str(port),
                    "--embeddings",
                    "-ngl", "99",
                    "-c", "2048",
                    "--cache-ram", "0",
                ],
                cwd=str(llama_bin.parent),
                stdout=log_f,
                stderr=log_f,
                start_new_session=True,
            )
    deadline = time.monotonic() + startup_timeout_s
    while time.monotonic() < deadline:
        if _EMBED_PROC is not None and _EMBED_PROC.poll() is not None:
            raise RuntimeError(f"Embed llama-server exited early with code {_EMBED_PROC.returncode}")
        if is_tier1_healthy(port):
            return
        time.sleep(0.25)
    raise TimeoutError(f"Embed llama-server on :{port} did not become healthy within {startup_timeout_s}s")
