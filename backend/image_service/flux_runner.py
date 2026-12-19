"""FLUX.1 Model Runner for Apple Silicon (MLX / mflux)."""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Callable, Optional

from image_service.ram_manager import get_ram_manager

logger = logging.getLogger("FluxRunner")


class FluxRunner:
    def __init__(self) -> None:
        self.uv_path = shutil.which("uv") or os.path.expanduser("~/.local/bin/uv")
        self.ram_mgr = get_ram_manager()
        self._lock = threading.Lock()

    def generate_image(
        self,
        prompt: str,
        output_path: str,
        quantize: int = 4,
        steps: int = 4,
        width: int = 1024,
        height: int = 1024,
        seed: Optional[int] = None,
        image_path: Optional[str] = None,
        image_strength: Optional[float] = None,
        progress_cb: Optional[Callable[[int, str], None]] = None,
    ) -> bool:
        """Runs Apache-2.0 FLUX.1-schnell via Apple MLX (mflux)."""
        if not os.path.exists(self.uv_path):
            raise RuntimeError(f"uv package manager not found at {self.uv_path}")

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        model_arg = "schnell"
        cached = Path(os.path.expanduser("~/.cache/huggingface/hub/models--black-forest-labs--FLUX.1-schnell/snapshots"))
        if cached.exists():
            snaps = [s for s in cached.iterdir() if s.is_dir()]
            if snaps:
                model_arg = str(snaps[0])

        cmd = [
            self.uv_path, "run", "--no-project", "--offline", "--python", "3.11", "--with", "mflux", "mflux-generate",
            "--model", model_arg,
            "--quantize", str(quantize),
            "--steps", str(steps),
            "--width", str(width),
            "--height", str(height),
            "--output", output_path,
            "--prompt", prompt,
        ]
        if seed is not None:
            cmd.extend(["--seed", str(seed)])
        if image_path and os.path.exists(image_path):
            cmd.extend(["--image-path", image_path, "--image-strength", str(image_strength or 0.55)])

        if progress_cb and self._lock.locked():
            progress_cb(5, "Queued: waiting for active diffusion job...")

        with self._lock:
            if progress_cb:
                progress_cb(10, "Freeing memory (unloading other models)...")
            self.ram_mgr.hibernate_all()
            try:
                ok, avail_gb, pressure = self.ram_mgr.check_free_memory(min_free_gb=4.5)
                if not ok:
                    raise RuntimeError(
                        f"Insufficient free memory for image generation ({avail_gb:.1f} GB available, "
                        f"pressure level {pressure}; need >= 4.5 GB free). Close other apps and retry."
                    )
                if progress_cb:
                    progress_cb(25, f"Synthesizing latents ({steps} steps)...")

                clean_env = os.environ.copy()
                for k in (
                    "PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "HF_HUB_OFFLINE",
                    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy",
                    "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE",
                ):
                    clean_env.pop(k, None)
                clean_env["HF_TOKEN"] = ""
                clean_env["HUGGING_FACE_HUB_TOKEN"] = ""

                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=clean_env, cwd="/tmp")
                pct_re = re.compile(r"(\d+)%\|")
                tail: list[str] = []
                assert proc.stdout is not None
                for line in proc.stdout:
                    s = line.strip()
                    if not s:
                        continue
                    tail.append(s)
                    tail = tail[-20:]
                    if progress_cb and (m := pct_re.search(s)):
                        pct = int(m.group(1))
                        progress_cb(int(25 + pct * 0.70), f"Synthesizing... {pct}%")

                proc.wait()
                if proc.returncode != 0:
                    raise RuntimeError(f"mflux-generate exited {proc.returncode}: " + "\n".join(tail))
                if not os.path.exists(output_path):
                    raise RuntimeError("mflux-generate completed without writing output image")
                return True
            finally:
                self.ram_mgr.restore_all()


_flux_runner = FluxRunner()


def get_flux_runner() -> FluxRunner:
    return _flux_runner
