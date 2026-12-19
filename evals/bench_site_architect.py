#!/usr/bin/env python3
"""Test 7: Site Architect benchmark (10 different requests -> generate, inject, build, render)."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List

import httpx
from playwright.sync_api import sync_playwright

BACKEND_URL = "http://127.0.0.1:18765"
STUDIO_URL = "http://127.0.0.1:18108"
WORKSPACE_DIR = Path("apps/sovereign-studio/workspace")
HOME_JSX = WORKSPACE_DIR / "src/pages/Home.jsx"
OUT_PATH = Path("evals/results_20261215/raw/site_architect_10.json")

PROMPTS = [
    "Build a minimalist architectural studio portfolio called Studio Kanso with warm stone tones and a 3-project showcase.",
    "Create a SaaS landing page for MetricPulse, a real-time observability platform for Kubernetes teams, dark slate theme.",
    "Design an artisan coffee roastery website for Ember & Bean with origin stories, roast profiles, and wholesale inquiry CTA.",
    "Build a boutique cybersecurity consultancy site for Bastion Labs featuring SOC2, penetration testing, and incident response.",
    "Create a modern dental clinic website for Harbor Dental Care with patient booking, services grid, and doctor bios.",
    "Design a personal portfolio for a Staff Product Designer named Maya Lin showcasing mobile design systems.",
    "Build a clean fintech treasury dashboard marketing site for VaultFlow with compliance metrics and enterprise pricing.",
    "Create an independent bookshop and cafe site for Paper & Pine in Portland with reading events and curated picks.",
    "Design a robotics hardware startup page for KineticWorks highlighting warehouse automation specs and safety metrics.",
    "Build a climate analytics platform site for TerraGrid tracking grid decarbonization and battery storage capacity.",
]

CLEAN_HOME_JSX = """import React from 'react';

export default function Home() {
  return (
    <div data-ast-id="root-shell" className="min-h-screen">
      <h1>Placeholder</h1>
    </div>
  );
}
"""


def main() -> None:
    original_home = HOME_JSX.read_text() if HOME_JSX.exists() else None
    client = httpx.Client(trust_env=False, timeout=120.0)
    results: List[Dict[str, Any]] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for idx, prompt in enumerate(PROMPTS, start=1):
                    t0 = time.monotonic()
                    HOME_JSX.write_text(CLEAN_HOME_JSX)
                    gen_ok = False
                    inject_ok = False
                    build_ok = False
                    render_ok = False
                    error = None
                    payload = None
                    build_err = ""
                    page_errors: List[str] = []
                    console_errors: List[str] = []
                    text_len = 0
                    has_h1 = False
                    broken_imgs = 0

                    try:
                        gr = client.post(
                            f"{STUDIO_URL}/api/prompter/generate",
                            json={"prompt": prompt, "fileName": "pages/Home.jsx", "targetAstId": "root-shell"},
                        )
                        gbody = gr.json()
                        gen_ok = gr.status_code == 200 and bool(gbody.get("success")) and isinstance(gbody.get("payload"), dict)
                        inject_ok = gen_ok
                        payload = gbody.get("payload")
                        if not gen_ok:
                            error = f"generate/inject failed: {gbody}"
                    except Exception as exc:
                        error = f"generate/inject exception: {exc}"

                    if inject_ok:
                        bres = subprocess.run(
                            ["npm", "run", "build"],
                            cwd=str(WORKSPACE_DIR),
                            capture_output=True,
                            text=True,
                            timeout=60.0,
                        )
                        build_ok = bres.returncode == 0
                        if not build_ok:
                            build_err = (bres.stderr or bres.stdout)[-500:]
                            error = f"vite build failed: {build_err}"

                    if build_ok:
                        srv = subprocess.Popen(
                            ["npx", "vite", "preview", "--port", "18199", "--strictPort", "--host", "127.0.0.1"],
                            cwd=str(WORKSPACE_DIR),
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                        try:
                            time.sleep(1.8)
                            page = browser.new_page()
                            page.on("pageerror", lambda err: page_errors.append(str(err)))
                            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
                            page.goto("http://127.0.0.1:18199/", wait_until="networkidle", timeout=20000)
                            page.wait_for_timeout(500)
                            text_len = page.evaluate("() => document.body.innerText.trim().length")
                            has_h1 = page.evaluate("() => !!document.querySelector('h1')")
                            broken_imgs = page.evaluate(
                                "() => Array.from(document.querySelectorAll('img')).filter(i => !i.complete || i.naturalWidth === 0).length"
                            )
                            page.close()
                            render_ok = (len(page_errors) == 0) and (text_len > 50) and has_h1
                            if not render_ok and error is None:
                                error = f"render check failed: page_errors={page_errors}, text_len={text_len}, has_h1={has_h1}"
                        except Exception as exc:
                            error = f"render exception: {exc}"
                        finally:
                            srv.terminate()
                            srv.wait(timeout=5)

                    elapsed_s = round(time.monotonic() - t0, 2)
                    rec = {
                        "id": f"site_{idx:02d}",
                        "prompt": prompt,
                        "gen_ok": gen_ok,
                        "inject_ok": inject_ok,
                        "build_ok": build_ok,
                        "render_ok": render_ok,
                        "text_len": text_len,
                        "has_h1": has_h1,
                        "broken_imgs": broken_imgs,
                        "page_errors": page_errors,
                        "console_errors": console_errors,
                        "elapsed_s": elapsed_s,
                        "error": error,
                        "payload": payload,
                    }
                    results.append(rec)
                    print(
                        f"[site_{idx:02d}] gen={gen_ok} inject={inject_ok} build={build_ok} "
                        f"render={render_ok} text_len={text_len} broken_imgs={broken_imgs} ({elapsed_s}s)",
                        flush=True,
                    )
            finally:
                browser.close()
    finally:
        if original_home is not None:
            HOME_JSX.write_text(original_home)
        client.close()

    summary = {
        "n": len(results),
        "generated_ok": sum(1 for r in results if r["gen_ok"]),
        "injected_ok": sum(1 for r in results if r["inject_ok"]),
        "built_ok": sum(1 for r in results if r["build_ok"]),
        "rendered_ok": sum(1 for r in results if r["render_ok"]),
        "total_broken_imgs": sum(r["broken_imgs"] for r in results),
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps({"summary": summary, "sites": results}, indent=2))
    print("SUMMARY:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
