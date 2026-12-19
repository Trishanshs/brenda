#!/usr/bin/env python3
"""Test 3: 30-minute memory benchmark with continuous chat, RAG, and document ingestion.
Samples every 5 seconds: RSS, phys_footprint, Metal/wired memory, memory pressure, and swap.
"""
from __future__ import annotations

import json
import re
import statistics
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
import psutil

BASE_URL = "http://127.0.0.1:18765"
OUT_PATH = Path("evals/results_20261215/raw/memory_30m.json")
DURATION_S = 1800.0
SAMPLE_INTERVAL_S = 5.0

_FOOTPRINT_RE = re.compile(r"Footprint:\s*([0-9.]+)\s*(B|KB|MB|GB)", re.IGNORECASE)
_SWAP_RE = re.compile(r"total\s*=\s*([0-9.]+)M\s+used\s*=\s*([0-9.]+)M\s+free\s*=\s*([0-9.]+)M")
_FREE_PCT_RE = re.compile(r"System-wide memory free percentage:\s*(\d+)%")


def get_phys_footprint_mb(pid: int) -> Optional[float]:
    try:
        res = subprocess.run(["footprint", "-p", str(pid)], capture_output=True, text=True, timeout=2.5)
        if res.returncode == 0:
            m = _FOOTPRINT_RE.search(res.stdout)
            if m:
                val = float(m.group(1))
                unit = m.group(2).upper()
                if unit == "GB":
                    return round(val * 1024.0, 1)
                if unit == "MB":
                    return round(val, 1)
                if unit == "KB":
                    return round(val / 1024.0, 1)
                return round(val / (1024.0 * 1024.0), 1)
    except Exception:
        pass
    try:
        return round(psutil.Process(pid).memory_full_info().uss / (1024 * 1024), 1)
    except Exception:
        return None


def sample_system_and_brenda(t_rel: float) -> Dict[str, Any]:
    total_rss = 0.0
    total_fp = 0.0
    procs: Dict[str, Dict[str, float]] = {}

    for proc in psutil.process_iter(["pid", "name", "cmdline", "memory_info"]):
        try:
            cmd = " ".join(proc.info["cmdline"] or []).lower()
            name = (proc.info["name"] or "").lower()
            if any(k in cmd or k in name for k in ("brenda", "uvicorn", "llama-server", "sovereign-studio")):
                rss_mb = round(proc.info["memory_info"].rss / (1024 * 1024), 1)
                fp_mb = get_phys_footprint_mb(proc.pid)
                eff_fp = fp_mb if fp_mb is not None else rss_mb
                total_rss += rss_mb
                total_fp += eff_fp
                procs[f"{name}:{proc.pid}"] = {"rss_mb": rss_mb, "phys_footprint_mb": eff_fp}
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    wired_mb = None
    compressed_mb = None
    try:
        vm_out = subprocess.check_output(["vm_stat"], text=True, timeout=2.0)
        page_size = 16384
        m_ps = re.search(r"page size of (\d+) bytes", vm_out)
        if m_ps:
            page_size = int(m_ps.group(1))
        m_w = re.search(r"Pages wired down:\s+(\d+)", vm_out)
        if m_w:
            wired_mb = round(int(m_w.group(1)) * page_size / (1024 * 1024), 1)
        m_c = re.search(r"Pages occupied by compressor:\s+(\d+)", vm_out)
        if m_c:
            compressed_mb = round(int(m_c.group(1)) * page_size / (1024 * 1024), 1)
    except Exception:
        pass

    pressure_level = None
    swap_total_mb = None
    swap_used_mb = None
    try:
        p_out = subprocess.check_output(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], text=True, timeout=2.0).strip()
        pressure_level = int(p_out)
        s_out = subprocess.check_output(["sysctl", "-n", "vm.swapusage"], text=True, timeout=2.0).strip()
        m_s = _SWAP_RE.search(s_out)
        if m_s:
            swap_total_mb = float(m_s.group(1))
            swap_used_mb = float(m_s.group(2))
    except Exception:
        pass

    free_pct = None
    try:
        mp_out = subprocess.check_output(["memory_pressure", "-Q"], text=True, timeout=2.0)
        m_f = _FREE_PCT_RE.search(mp_out)
        if m_f:
            free_pct = int(m_f.group(1))
    except Exception:
        pass

    return {
        "t_s": round(t_rel, 1),
        "brenda_rss_mb": round(total_rss, 1),
        "brenda_phys_footprint_mb": round(total_fp, 1),
        "system_wired_mb": wired_mb,
        "system_compressed_mb": compressed_mb,
        "memory_pressure_level": pressure_level,
        "memory_free_pct": free_pct,
        "swap_used_mb": swap_used_mb,
        "swap_total_mb": swap_total_mb,
        "processes": procs,
    }


def summarize_series(vals: List[float]) -> Dict[str, Any]:
    if not vals:
        return {"n": 0}
    s = sorted(vals)
    p95_idx = int(0.95 * (len(s) - 1))
    res: Dict[str, Any] = {
        "n": len(s),
        "median": round(statistics.median(s), 2),
        "min": round(min(s), 2),
        "max": round(max(s), 2),
        "start": round(vals[0], 2),
        "end": round(vals[-1], 2),
        "delta": round(vals[-1] - vals[0], 2),
    }
    if len(s) >= 20:
        res["p95"] = round(s[p95_idx], 2)
    return res


def main() -> None:
    samples: List[Dict[str, Any]] = []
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
    history: List[Dict[str, str]] = []
    stats_counts = {"ingests": 0, "rag_searches": 0, "chats": 0, "errors": 0}

    cycle = 0
    try:
        while time.monotonic() - t0 < DURATION_S:
            cycle += 1
            # 1. Document ingestion
            try:
                doc_text = (
                    f"# Memory Test Document {cycle}\n"
                    f"Run cycle {cycle}: Telemetry shard alpha-{cycle % 7} handles {1000 + cycle * 17} events/sec.\n"
                    f"Retention window is {7 + (cycle % 14)} days on NVMe storage with Zstd level 3.\n"
                ) * 6
                r = client.post(
                    "/api/rag/ingest",
                    json={"title": f"mem_bench_doc_{cycle}.md", "content": doc_text, "source": "mem_bench"},
                )
                if r.status_code == 200:
                    did = r.json()["document"]["id"]
                    ingested_ids.append(did)
                    stats_counts["ingests"] += 1
                else:
                    stats_counts["errors"] += 1
            except Exception:
                stats_counts["errors"] += 1

            # Keep Brain tidy by pruning older test docs beyond 20
            while len(ingested_ids) > 20:
                old_id = ingested_ids.pop(0)
                try:
                    client.delete(f"/api/rag/docs/{old_id}")
                except Exception:
                    pass

            # 2. RAG search
            hits_text = ""
            try:
                sr = client.post("/api/rag/search", json={"query": f"shard alpha-{cycle % 7} retention", "limit": 5})
                if sr.status_code == 200:
                    stats_counts["rag_searches"] += 1
                    hits = sr.json().get("hits", [])
                    hits_text = "\n".join(h.get("content", "")[:250] for h in hits[:3])
                else:
                    stats_counts["errors"] += 1
            except Exception:
                stats_counts["errors"] += 1

            # 3. Chat turn (alternating tier1 router and tier2 reasoner)
            tier = "tier2" if cycle % 3 == 0 else "tier1"
            msg = (
                f"Cycle {cycle}: Based on this context, summarize the shard throughput and retention.\n"
                f"Context:\n{hits_text}"
            )
            try:
                cr = client.post(
                    "/api/chat",
                    json={"message": msg, "session_id": "mem_30m", "history": history[-12:], "model_tier": tier},
                )
                if cr.status_code == 200:
                    reply = cr.json().get("reply", "")
                    history.append({"role": "user", "content": msg[:300]})
                    history.append({"role": "assistant", "content": reply[:400]})
                    stats_counts["chats"] += 1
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
