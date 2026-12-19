#!/usr/bin/env python3
"""Test 1: Cold start benchmark (5 runs, app fully quit between each)."""
from __future__ import annotations

import json
import socket
import statistics
import subprocess
import time
from pathlib import Path

import httpx

OUT_PATH = Path("evals/results_20261215/raw/cold_start.json")
PORTS = [18765, 8180, 8181, 18108]


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.2)
        return s.connect_ex(("127.0.0.1", port)) == 0


def kill_all_brenda() -> None:
    subprocess.run(["osascript", "-e", 'tell application "Brenda" to quit'], capture_output=True)
    time.sleep(1.5)
    for pat in [
        "/Applications/Brenda.app",
        "uvicorn main:app",
        "llama-server",
        "sovereign-studio/server/index.js",
    ]:
        subprocess.run(["pkill", "-9", "-f", pat], capture_output=True)
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        if not any(port_open(p) for p in PORTS):
            break
        time.sleep(0.25)
    time.sleep(2.0)


def has_brenda_window() -> bool:
    res = subprocess.run(
        ["osascript", "-e", 'tell application "System Events" to count windows of process "brenda"'],
        capture_output=True,
        text=True,
        timeout=2.0,
    )
    if res.returncode == 0:
        try:
            return int(res.stdout.strip()) >= 1
        except ValueError:
            return False
    return False


def run_once(run_idx: int) -> dict:
    kill_all_brenda()
    t0 = time.monotonic()
    subprocess.run(["open", "-a", "/Applications/Brenda.app"], check=True)

    window_s = None
    backend_s = None
    router_s = None
    reasoner_s = None
    first_resp_s = None
    first_reply = None
    error = None

    client = httpx.Client(trust_env=False, timeout=10.0)
    try:
        deadline = t0 + 120.0
        while time.monotonic() < deadline:
            now = time.monotonic() - t0
            if window_s is None and has_brenda_window():
                window_s = round(now, 3)
            if backend_s is None:
                try:
                    r = client.get("http://127.0.0.1:18765/health", timeout=0.5)
                    if r.status_code == 200:
                        backend_s = round(time.monotonic() - t0, 3)
                except Exception:
                    pass
            if router_s is None:
                try:
                    r = client.get("http://127.0.0.1:8180/health", timeout=0.5)
                    if r.status_code == 200:
                        router_s = round(time.monotonic() - t0, 3)
                except Exception:
                    pass
            if reasoner_s is None:
                try:
                    r = client.get("http://127.0.0.1:8181/health", timeout=0.5)
                    if r.status_code == 200:
                        reasoner_s = round(time.monotonic() - t0, 3)
                except Exception:
                    pass

            if backend_s is not None and router_s is not None and first_resp_s is None:
                try:
                    r = client.post(
                        "http://127.0.0.1:18765/api/chat",
                        json={"message": "Reply with one word: ready.", "session_id": f"cold_{run_idx}"},
                        timeout=60.0,
                    )
                    if r.status_code == 200:
                        first_resp_s = round(time.monotonic() - t0, 3)
                        first_reply = r.json().get("reply")
                    else:
                        error = f"HTTP {r.status_code}: {r.text[:200]}"
                except Exception as exc:
                    error = str(exc)

            if all(x is not None for x in (window_s, backend_s, router_s, reasoner_s, first_resp_s)):
                break
            time.sleep(0.1)
    finally:
        client.close()

    ui_usable_s = round(max(window_s or 0.0, backend_s or 0.0), 3) if (window_s is not None and backend_s is not None) else None
    return {
        "run": run_idx,
        "window_ready_s": window_s,
        "backend_health_s": backend_s,
        "ui_usable_s": ui_usable_s,
        "router_health_s": router_s,
        "reasoner_health_s": reasoner_s,
        "first_response_s": first_resp_s,
        "first_reply": first_reply,
        "error": error,
    }


def summarize(vals: list[float]) -> dict:
    if not vals:
        return {"n": 0}
    return {
        "n": len(vals),
        "median": round(statistics.median(vals), 3),
        "min": round(min(vals), 3),
        "max": round(max(vals), 3),
    }


def main() -> None:
    runs = []
    for i in range(1, 6):
        res = run_once(i)
        print(json.dumps(res), flush=True)
        runs.append(res)

    out = {
        "os_file_cache_cleared": False,
        "os_file_cache_note": "sudo purge not run (no interactive sudo)",
        "runs": runs,
        "summary": {
            "window_ready_s": summarize([r["window_ready_s"] for r in runs if r["window_ready_s"] is not None]),
            "backend_health_s": summarize([r["backend_health_s"] for r in runs if r["backend_health_s"] is not None]),
            "ui_usable_s": summarize([r["ui_usable_s"] for r in runs if r["ui_usable_s"] is not None]),
            "router_health_s": summarize([r["router_health_s"] for r in runs if r["router_health_s"] is not None]),
            "reasoner_health_s": summarize([r["reasoner_health_s"] for r in runs if r["reasoner_health_s"] is not None]),
            "first_response_s": summarize([r["first_response_s"] for r in runs if r["first_response_s"] is not None]),
            "failures": sum(1 for r in runs if r["error"] is not None or r["first_response_s"] is None),
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2))
    print("SUMMARY:", json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
