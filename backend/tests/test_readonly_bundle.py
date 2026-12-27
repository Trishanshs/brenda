"""Verify zero runtime writes occur inside a read-only app bundle."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def test_runtime_writes_stay_out_of_readonly_bundle(tmp_path: Path):
    backend_src = Path(__file__).resolve().parents[1]
    bundle_dir = tmp_path / "Brenda.app" / "Contents" / "Resources" / "backend"
    bundle_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        backend_src,
        bundle_dir,
        ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "data"),
    )

    fake_home = tmp_path / "user_home"
    fake_home.mkdir(parents=True, exist_ok=True)

    # Lock down the entire bundle tree as read-only (0555 dirs, 0444 files)
    for root, dirs, files in os.walk(bundle_dir, topdown=False):
        for fn in files:
            os.chmod(os.path.join(root, fn), 0o444)
        for dn in dirs:
            os.chmod(os.path.join(root, dn), 0o555)
    os.chmod(bundle_dir, 0o555)

    try:
        script = """
import os, sys
from pathlib import Path
from core.app_paths import get_brenda_home, get_data_dir
from runtime import build_runtime
from image_service.engine import ImageServiceEngine
from core.tunnel_manager import TunnelManager
from core.site_architect.image_sourcer import get_storage_path

home = get_brenda_home()
data = get_data_dir()
if sys.platform == "darwin":
    assert "Library/Application Support/Brenda" in str(home), home

rt = build_runtime()
rt.rag.ingest_file_bytes(filename="note.txt", raw_bytes=b"Quarterly revenue was $42M in Q3.")
img_eng = ImageServiceEngine()
t_dir = TunnelManager()._tunnels_dir()
cache_dir = get_storage_path("image-cache")

for p in [Path(rt.db.db_path), Path(rt.audit_repo.db_path), Path(rt.vector_store.persist_dir),
          Path(img_eng.db_path), Path(t_dir), Path(cache_dir)]:
    assert str(data) in str(p), f"{p} not under {data}"
print("OK")
"""
        env = os.environ.copy()
        env["HOME"] = str(fake_home)
        env["PYTHONPATH"] = str(bundle_dir)
        for k in ("BRENDA_HOME", "BRENDA_DATA_DIR", "BRENDA_DB_PATH", "BRENDA_CHROMA_DIR", "BRENDA_AUDIT_DB_PATH", "PYTEST_CURRENT_TEST"):
            env.pop(k, None)
        env["BRENDA_EMBED_BACKEND"] = "hash"
        env["BRENDA_RERANK_BACKEND"] = "heuristic"

        proc = subprocess.run(
            [sys.executable, "-c", script],
            env=env,
            cwd=str(bundle_dir),
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        assert "OK" in proc.stdout
    finally:
        os.chmod(bundle_dir, 0o755)
        for root, dirs, files in os.walk(bundle_dir):
            for dn in dirs:
                os.chmod(os.path.join(root, dn), 0o755)
            for fn in files:
                os.chmod(os.path.join(root, fn), 0o644)
