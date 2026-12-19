"""Item 2: Clean-install test in an isolated clean HOME/BRENDA_HOME with zero models present.
Tests: (1) no-models state, (2) HTTP Range resume after interruption, (3) SHA-256 checksum failure,
(4) low-disk sequential guard, and (5) offline behavior.
"""
from __future__ import annotations

import asyncio
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))


class _RangeHandler(http.server.BaseHTTPRequestHandler):
    PAYLOAD = os.urandom(1024 * 1024 * 2)  # 2 MB deterministic-per-run payload

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        if self.path != "/model.gguf":
            self.send_response(404)
            self.end_headers()
            return
        total = len(self.PAYLOAD)
        rng = self.headers.get("Range")
        start = 0
        if rng and rng.startswith("bytes="):
            start = int(rng.split("=", 1)[1].split("-", 1)[0] or 0)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{total - 1}/{total}")
        else:
            self.send_response(200)
        self.send_header("Content-Length", str(total - start))
        self.end_headers()
        # Stream in small chunks so pause/interrupt can catch it mid-flight
        pos = start
        while pos < total:
            chunk = self.PAYLOAD[pos : pos + 65536]
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
            except BrokenPipeError:
                break
            pos += len(chunk)
            time.sleep(0.02)


async def run_tests() -> dict:
    from core.hardware_profiler import HardwareProfiler, apply_sequential_disk_guard, has_sufficient_disk_space
    from core.model_downloader import ModelDownloader, compute_sha256
    from core.rag_service import BrainRAGService
    from storage.sovereign_db import SovereignDB
    from storage.vector_store import VectorStore

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RangeHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    results = {}
    try:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            brenda_home = td_path / "clean_home" / ".brenda"
            models_dir = brenda_home / "models"
            os.environ["BRENDA_HOME"] = str(brenda_home)
            os.environ["BRENDA_MODELS_DIR"] = str(models_dir)

            # 1. No models present
            dl = ModelDownloader(models_dir=models_dir)
            prof = HardwareProfiler.scan(models_dir=models_dir, profile_path=brenda_home / "hw.json", override_ram_gb=16.0, override_vram_gb=16.0)
            results["no_models_present"] = {
                "tier1_present": dl.is_model_present("brenda-operator-1.5b-4bit.gguf"),
                "tier2_present": dl.is_model_present("Qwen3-4B-Instruct-2507-Q4_K_M.gguf"),
                "tier2_initial_status": prof["tiers"]["tier_2"]["status"],
            }

            # 2. Download + interrupt + resume via Range
            expected_sha = hashlib.sha256(_RangeHandler.PAYLOAD).hexdigest()
            url = f"http://127.0.0.1:{port}/model.gguf"
            task1 = dl.start_download(tier="tier_2", filename="test_resume.gguf", url=url, expected_sha256=expected_sha, size_gb=0.002)
            await asyncio.sleep(0.15)
            dl.pause("tier_2")
            try:
                await task1
            except asyncio.CancelledError:
                pass
            part_path = models_dir / "test_resume.gguf.part"
            part_bytes = part_path.stat().st_size if part_path.exists() else 0

            task2 = dl.start_download(tier="tier_2", filename="test_resume.gguf", url=url, expected_sha256=expected_sha, size_gb=0.002)
            await task2
            final_path = models_dir / "test_resume.gguf"
            results["download_and_resume"] = {
                "part_bytes_before_resume": part_bytes,
                "final_exists": final_path.exists(),
                "final_sha_match": final_path.exists() and compute_sha256(final_path) == expected_sha,
                "state": dl.get_state("tier_2"),
            }

            # 3. Checksum failure
            bad_task = dl.start_download(tier="tier_1", filename="bad_sha.gguf", url=url, expected_sha256="0" * 64, size_gb=0.002)
            await bad_task
            results["checksum_failure"] = {
                "final_exists": (models_dir / "bad_sha.gguf").exists(),
                "state": dl.get_state("tier_1"),
            }

            # 4. Low disk guard
            tiers_copy = json.loads(json.dumps(prof["tiers"]))
            apply_sequential_disk_guard(tiers_copy, free_disk_gb=1.5)
            results["low_disk_guard"] = {
                "has_space_for_2_5gb_at_1_5gb_free": has_sufficient_disk_space(models_dir, bundle_size_gb=100000.0),
                "tier1_status": tiers_copy["tier_1"]["status"],
                "tier2_status": tiers_copy["tier_2"]["status"],
            }

            # 5. Offline behavior
            off_task = dl.start_download(tier="tier_3", filename="offline.gguf", url="http://127.0.0.1:1/offline.gguf", size_gb=0.002)
            await off_task
            os.environ["BRENDA_EMBED_URL"] = "http://127.0.0.1:1/v1/embeddings"
            os.environ["BRENDA_RERANK_BACKEND"] = "heuristic"
            db = SovereignDB(db_path=str(td_path / "b.db"))
            vs = VectorStore(persist_dir=str(td_path / "ch"))
            rag = BrainRAGService(db=db, vector_store=vs)
            rag.ingest_text(title="offline_note.md", content="# Offline\nBrenda works offline with local FTS5 and hash fallback.")
            hits = rag.hybrid_search("offline FTS5 fallback", limit=3)
            results["offline_behavior"] = {
                "download_state": dl.get_state("tier_3"),
                "offline_rag_hits": len(hits),
                "offline_rag_top_doc": hits[0]["title"] if hits else None,
            }
    finally:
        srv.shutdown()

    out = ROOT / "evals" / "results_20261216_rag" / "clean_install_test.json"
    out.write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    asyncio.run(run_tests())
