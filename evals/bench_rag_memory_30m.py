#!/usr/bin/env python3
"""Item 6: 30-minute memory soak with the chosen RAG stack
(nomic-embed :8183 + bge-reranker-v2-m3 + Qwen3-4B-Instruct-2507 :8182 + router :8180).
Samples every 5s: RSS, phys_footprint, wired/Metal, compressed, swap, and memory pressure.
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from typing import Dict, List

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals"))

from bench_memory_30m import sample_system_and_brenda, summarize_series  # noqa: E402

BASE_URL = "http://127.0.0.1:18765"
OUT_PATH = ROOT / "evals" / "results_20261216_rag" / "memory_30m_packaged_mains.json"
DURATION_S = 1800.0
SAMPLE_INTERVAL_S = 5.0


def main() -> None:
    samples: List[Dict] = []
    stop_evt = threading.Event()
    t0 = time.monotonic()

    def sampler_loop() -> None:
        next_t = t0
        while not stop_evt.is_set():
            now = time.monotonic()
            if now - t0 >= DURATION_S:
                break
            samp = sample_system_and_brenda(now - t0)
            samples.append(samp)
            if len(samples) % 12 == 1:
                print(
                    f"[mem t={samp['t_s']}s] rss={samp['brenda_rss_mb']}MB "
                    f"fp={samp['brenda_phys_footprint_mb']}MB wired={samp['system_wired_mb']}MB "
                    f"swap={samp['swap_used_mb']}MB pressure={samp['memory_pressure_level']} "
                    f"free={samp['memory_free_pct']}%",
                    flush=True,
                )
            next_t += SAMPLE_INTERVAL_S
            sleep_for = max(0.1, next_t - time.monotonic())
            stop_evt.wait(sleep_for)

    sampler = threading.Thread(target=sampler_loop, daemon=True)
    sampler.start()

    client = httpx.Client(base_url=BASE_URL, trust_env=False, timeout=90.0)
    ingested_ids: List[str] = []
    stats_counts = {"ingests": 0, "rag_searches": 0, "rag_answers": 0, "errors": 0}

    cycle = 0
    try:
        while time.monotonic() - t0 < DURATION_S:
            cycle += 1
            try:
                doc_text = (
                    f"# Memory Soak Document {cycle}\n"
                    f"Run cycle {cycle}: Telemetry shard alpha-{cycle % 7} handles {1000 + cycle * 17} events/sec.\n"
                    f"Retention window is {7 + (cycle % 14)} days on NVMe storage with Zstd level 3.\n"
                ) * 6
                r = client.post(
                    "/api/rag/ingest",
                    json={"title": f"mem_soak_doc_{cycle}.md", "content": doc_text, "source": "mem_soak"},
                )
                if r.status_code == 200:
                    ingested_ids.append(r.json()["document"]["id"])
                    stats_counts["ingests"] += 1
                else:
                    stats_counts["errors"] += 1
            except Exception:
                stats_counts["errors"] += 1

            while len(ingested_ids) > 20:
                old_id = ingested_ids.pop(0)
                try:
                    client.delete(f"/api/rag/docs/{old_id}")
                except Exception:
                    pass

            try:
                sr = client.post("/api/rag/search", json={"query": f"shard alpha-{cycle % 7} retention", "limit": 5})
                if sr.status_code == 200:
                    stats_counts["rag_searches"] += 1
                else:
                    stats_counts["errors"] += 1
            except Exception:
                stats_counts["errors"] += 1

            try:
                ar = client.post(
                    "/api/rag/answer",
                    json={
                        "query": f"What is the throughput and retention for shard alpha-{cycle % 7}?",
                        "limit": 5,
                        "model_tier": "tier2",
                        "session_id": "mem_soak_30m",
                    },
                )
                if ar.status_code == 200:
                    stats_counts["rag_answers"] += 1
                else:
                    stats_counts["errors"] += 1
            except Exception:
                stats_counts["errors"] += 1

            time.sleep(2.0)
    finally:
        stop_evt.set()
        sampler.join(timeout=5.0)
        for did in ingested_ids:
            try:
                client.delete(f"/api/rag/docs/{did}")
            except Exception:
                pass
        client.close()

    summary = {
        "duration_s": round(time.monotonic() - t0, 1),
        "sample_count": len(samples),
        "workload": stats_counts,
        "brenda_rss_mb": summarize_series([s["brenda_rss_mb"] for s in samples]),
        "brenda_phys_footprint_mb": summarize_series([s["brenda_phys_footprint_mb"] for s in samples]),
        "system_wired_mb": summarize_series([s["system_wired_mb"] for s in samples if s["system_wired_mb"] is not None]),
        "system_compressed_mb": summarize_series([s["system_compressed_mb"] for s in samples if s["system_compressed_mb"] is not None]),
        "swap_used_mb": summarize_series([s["swap_used_mb"] for s in samples if s["swap_used_mb"] is not None]),
        "memory_free_pct": summarize_series([float(s["memory_free_pct"]) for s in samples if s["memory_free_pct"] is not None]),
        "max_pressure_level": max((s["memory_pressure_level"] or 0) for s in samples) if samples else None,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps({"summary": summary, "samples": samples}, indent=2))
    print("SUMMARY:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
