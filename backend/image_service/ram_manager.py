"""Unified Memory & Cache Hibernation Manager for Apple Silicon Diffusion."""
from __future__ import annotations

import gc
import json
import logging
import os
import shlex
import signal
import subprocess
import threading
import time
import urllib.request
from typing import List

logger = logging.getLogger("RAMManager")


class ModelHibernationManager:
    """Frees Unified RAM (Tier 2/3 llama-server, Ollama, PyTorch MPS cache) before diffusion synthesis."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hibernated_llama_cmds: List[List[str]] = []

    def hibernate_all(self) -> None:
        with self._lock:
            self._hibernate_llama_servers()
            self._unload_ollama_models()
        try:
            from core.brain_rag_engine import LocalReranker

            LocalReranker.unload_all()
        except Exception:
            pass
        gc.collect()
        try:
            import torch

            if torch.backends.mps.is_available():
                torch.mps.empty_cache()
        except Exception:
            pass
        time.sleep(0.4)

    def check_free_memory(self, min_free_gb: float = 4.5) -> tuple[bool, float, int]:
        """Return (ok, available_gb, macos_pressure_level). Level 4 is critical."""
        avail_gb = 0.0
        try:
            import psutil

            avail_gb = psutil.virtual_memory().available / (1024 ** 3)
        except Exception:
            avail_gb = min_free_gb
        pressure = 1
        try:
            out = subprocess.check_output(
                ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
                text=True,
                timeout=1,
            ).strip()
            pressure = int(out)
        except Exception:
            pass
        ok = (pressure < 4) and (avail_gb >= min_free_gb)
        return ok, avail_gb, pressure

    def restore_all(self) -> None:
        gc.collect()
        try:
            import torch

            if torch.backends.mps.is_available():
                torch.mps.empty_cache()
        except Exception:
            pass
        with self._lock:
            self._restore_llama_servers()

    def _hibernate_llama_servers(self) -> None:
        """Stop Tier 2/3 llama-server processes to free Unified RAM and remember their commands."""
        try:
            out = subprocess.check_output(["ps", "-axo", "pid=,command="], text=True, timeout=2)
        except Exception:
            return

        targets: List[tuple[int, List[str]]] = []
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                continue
            try:
                pid = int(parts[0])
                argv = shlex.split(parts[1])
            except Exception:
                continue
            if argv and os.path.basename(argv[0]) == "llama-server":
                targets.append((pid, argv))

        for pid, argv in targets:
            try:
                os.kill(pid, signal.SIGTERM)
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline:
                    try:
                        os.kill(pid, 0)
                        time.sleep(0.1)
                    except OSError:
                        break
                else:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except OSError:
                        pass
                self._hibernated_llama_cmds.append(argv)
                logger.info("Hibernated llama-server PID %s (%s)", pid, " ".join(argv))
            except OSError:
                pass

    def _restore_llama_servers(self) -> None:
        """Restart previously hibernated Tier 2/3 llama-server processes."""
        if not self._hibernated_llama_cmds:
            return
        cmds = list(self._hibernated_llama_cmds)
        self._hibernated_llama_cmds.clear()
        for argv in cmds:
            try:
                subprocess.Popen(
                    argv,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                logger.info("Restored llama-server (%s)", " ".join(argv))
            except Exception as exc:
                logger.warning("Failed to restore llama-server (%s): %s", " ".join(argv), exc)

    def _unload_ollama_models(self) -> None:
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            req = urllib.request.Request("http://127.0.0.1:11434/api/ps", method="GET")
            with opener.open(req, timeout=0.5) as resp:
                data = json.loads(resp.read().decode())
            for m in data.get("models", []):
                m_name = m.get("name")
                if not m_name:
                    continue
                payload = json.dumps({"model": m_name, "keep_alive": 0}).encode("utf-8")
                ureq = urllib.request.Request(
                    "http://127.0.0.1:11434/api/generate",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                )
                with opener.open(ureq, timeout=1):
                    pass
                logger.info("Unloaded Ollama model '%s' before diffusion", m_name)
        except Exception:
            pass


_ram_mgr = ModelHibernationManager()


def get_ram_manager() -> ModelHibernationManager:
    return _ram_mgr
