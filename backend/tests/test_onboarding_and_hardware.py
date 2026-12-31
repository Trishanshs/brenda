"""Tests for Brenda OSS v1.0 Zero-Friction Onboarding & Adaptive Hardware Profiling."""
from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from core.context_budget import apply_context_budget
from core.hardware_profiler import HardwareProfiler
from core.llm_client import LocalLLMClient
from core.model_downloader import ModelDownloader
from core.model_manager import CODE_MODIFIER_PROMPT, ModelManager, Tier6LockedError
from main import create_app
from runtime import build_runtime, reset_runtime


@pytest.fixture()
def isolated_runtime(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("BRENDA_HOME", str(tmp_path / "brenda_home"))
    monkeypatch.setenv("BRENDA_MODELS_DIR", str(tmp_path / "brenda_home" / "models"))
    rt = build_runtime(
        db_path=str(tmp_path / "sovereign.db"),
        chroma_dir=str(tmp_path / "chroma"),
        audit_db_path=str(tmp_path / "audit.db"),
    )
    reset_runtime(rt)
    return rt


def test_hardware_profiler_tiers_and_persistence(tmp_path: Path, isolated_runtime, monkeypatch):
    # These expectations describe Apple Silicon unified memory; pin the host so CI on Linux agrees.
    monkeypatch.setattr("core.hardware_profiler.platform.system", lambda: "Darwin")
    monkeypatch.setattr("core.hardware_profiler.platform.machine", lambda: "arm64")
    prof_path = tmp_path / "hw.json"
    p8 = HardwareProfiler.scan(
        models_dir=tmp_path / "models",
        profile_path=prof_path,
        db=isolated_runtime.db,
        override_ram_gb=8.0,
        override_vram_gb=4.0,
    )
    assert p8["hardware"]["profile_class"] == "entry_8gb"
    assert p8["policy"]["max_chat_tokens"] == 8192
    assert p8["policy"]["kv_cache_quant"] == "q8_0"
    assert p8["policy"]["tier_3_aliased_to"] == "tier_2"
    assert p8["policy"]["tier_6_requires_risk_ack"] is True
    assert p8["tiers"]["tier_3"]["alias"] == "tier_2"
    assert p8["tiers"]["tier_6"]["enabled"] is False
    assert prof_path.exists()
    assert json.loads(prof_path.read_text())["hardware"]["profile_class"] == "entry_8gb"

    p16 = HardwareProfiler.scan(
        models_dir=tmp_path / "models",
        profile_path=prof_path,
        override_ram_gb=16.0,
        override_vram_gb=8.0,
    )
    assert p16["hardware"]["profile_class"] == "standard_16gb"
    assert p16["policy"]["max_chat_tokens"] == 16384
    assert p16["tiers"]["tier_2"]["model"] == "Qwen3-4B-Instruct-2507-Q4_K_M"

    p24 = HardwareProfiler.scan(
        models_dir=tmp_path / "models",
        profile_path=prof_path,
        override_ram_gb=24.0,
        override_vram_gb=24.0,
    )
    assert p24["hardware"]["profile_class"] == "pro_24gb"
    assert p24["policy"]["swap_mode"] == "balanced"

    p64 = HardwareProfiler.scan(
        models_dir=tmp_path / "models",
        profile_path=prof_path,
        override_ram_gb=64.0,
        override_vram_gb=64.0,
    )
    assert p64["hardware"]["profile_class"] == "workstation_36gb"
    assert p64["policy"]["swap_mode"] == "all_resident"


def test_8gb_tier3_aliasing_kv_quant_and_tier6_gate(tmp_path: Path, isolated_runtime):
    p8 = HardwareProfiler.scan(
        models_dir=tmp_path / "models",
        profile_path=tmp_path / "hw.json",
        db=isolated_runtime.db,
        override_ram_gb=8.0,
        override_vram_gb=4.0,
    )
    isolated_runtime.hardware_profile = p8
    mgr = ModelManager(profile=p8, db=isolated_runtime.db)
    isolated_runtime.model_manager = mgr

    t1 = LocalLLMClient(base_url="http://127.0.0.1:8180/v1", model="t1")
    t2 = LocalLLMClient(base_url="http://127.0.0.1:8181/v1", model="t2")
    t3 = LocalLLMClient(base_url="http://127.0.0.1:8182/v1", model="t3")

    client, eff, suffix = mgr.resolve_tier("coder", tier1_llm=t1, tier2_llm=t2, tier3_llm=t3)
    assert client is t2
    assert eff == "tier_2"
    assert CODE_MODIFIER_PROMPT in suffix

    t2_args = mgr.build_llama_server_args(tier="tier_2", model_path=tmp_path / "m.gguf", port=8181)
    assert "--cache-type-k" in t2_args and "q8_0" in t2_args
    assert "--cache-type-v" in t2_args
    assert "-c" in t2_args and "8192" in t2_args

    t1_args = mgr.build_llama_server_args(tier="tier_1", model_path=tmp_path / "r.gguf", port=8180)
    assert "4096" in t1_args
    assert "--cache-type-k" not in t1_args

    with pytest.raises(Tier6LockedError):
        mgr.run_tier6_exclusive(lambda: "should-not-run")

    app = create_app()
    tc = TestClient(app)

    blocked = tc.post("/v1/jobs", json={"prompt": "a red fox", "width": 512, "height": 512})
    assert blocked.status_code == 403

    ack = tc.post("/api/system/tier6-acknowledge", json={"acknowledged": True, "ram_gb": 8.0})
    assert ack.status_code == 200
    assert ack.json()["acknowledged"] is True
    assert mgr.is_tier6_allowed() is True


def test_resumable_download_range_and_sha256(tmp_path: Path):
    payload = b"BRENDA_GGUF_WEIGHT_DATA_" * 4096
    expected_sha = hashlib.sha256(payload).hexdigest()
    split_at = len(payload) // 2

    models_dir = tmp_path / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    part_file = models_dir / "Gemma-2-9B-Instruct-Q4_K_M.gguf.part"
    part_file.write_bytes(payload[:split_at])

    seen_ranges = []

    def handler(request: httpx.Request) -> httpx.Response:
        rng = request.headers.get("Range")
        seen_ranges.append(rng)
        assert rng == f"bytes={split_at}-"
        rem = payload[split_at:]
        return httpx.Response(
            206,
            headers={
                "Content-Length": str(len(rem)),
                "Content-Range": f"bytes {split_at}-{len(payload) - 1}/{len(payload)}",
            },
            content=rem,
        )

    dl = ModelDownloader(models_dir=models_dir)
    res = asyncio.run(
        dl.download_file(
            tier="tier_2",
            filename="Gemma-2-9B-Instruct-Q4_K_M.gguf",
            url="https://example.invalid/gemma.gguf",
            expected_sha256=expected_sha,
            size_gb=0.001,
            transport=httpx.MockTransport(handler),
        )
    )
    assert res["status"] == "ready"
    assert seen_ranges == [f"bytes={split_at}-"]
    final_file = models_dir / "Gemma-2-9B-Instruct-Q4_K_M.gguf"
    assert final_file.exists()
    assert final_file.read_bytes() == payload
    assert not part_file.exists()


def test_context_budget_rolling_compaction():
    long_turns = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"Turn {i} " + ("x" * 1600)}
        for i in range(14)
    ]
    summarizer_calls = []

    def fake_summarizer(text: str) -> str:
        summarizer_calls.append(len(text))
        return "Condensed earlier turns summary."

    res = apply_context_budget(
        system_prompt="System prompt",
        history=long_turns,
        user_message="Latest question",
        max_chat_tokens=8192,
        summarizer_fn=fake_summarizer,
    )
    assert res.compacted is True
    assert len(summarizer_calls) == 1
    assert any("[Rolling Summary]" in m["content"] for m in res.messages)
    # 1 system + 1 rolling summary + 6 recent turns + 1 user message = 9
    assert len(res.messages) == 9


def test_onboarding_plan_and_first_run_seed(isolated_runtime):
    app = create_app()
    tc = TestClient(app)

    plan = tc.get("/api/system/onboarding-plan")
    assert plan.status_code == 200
    body = plan.json()
    assert "hardware" in body and "policy" in body and "tiers" in body
    assert body["tiers"]["tier_1"]["model"] == "brenda-operator-1.5b-4bit"

    drafts = isolated_runtime.db.list_drafts()
    assert any(d["title"] == "getting-started-notes.md" for d in drafts)
    wfs = isolated_runtime.db.list_workflows()
    assert any(w["name"] == "Brain Summary Gate" for w in wfs)


def test_sequential_disk_guard_skips_tier3_on_low_disk(tmp_path: Path):
    plan = HardwareProfiler.scan(
        models_dir=tmp_path / "models",
        profile_path=tmp_path / "hw_disk.json",
        override_ram_gb=16.0,
        override_vram_gb=8.0,
        override_free_disk_gb=10.5,
    )
    assert plan["tiers"]["tier_1"]["status"] == "queued"
    assert plan["tiers"]["tier_2"]["status"] == "queued"
    assert plan["tiers"]["tier_3"]["status"] == "skipped_insufficient_disk"
    assert plan["tiers"]["tier_3"]["free_disk_gb"] < plan["tiers"]["tier_3"]["required_disk_gb"]


def test_tier1_default_url_points_to_huggingface():
    from core.model_downloader import DEFAULT_MODEL_URLS

    expected = "https://huggingface.co/trishansh/brenda-operator-1.5b-4bit/resolve/main/brenda-operator-1.5b-q4_k_m.gguf"
    assert DEFAULT_MODEL_URLS["brenda-operator-1.5b-4bit.gguf"] == expected
    assert DEFAULT_MODEL_URLS["brenda-operator-1.5b-q4_k_m.gguf"] == expected


def test_default_model_urls_point_to_valid_hf_single_files():
    from core.model_downloader import DEFAULT_MODEL_URLS

    for name, url in DEFAULT_MODEL_URLS.items():
        assert url.startswith("https://huggingface.co/")
        assert "/resolve/main/" in url
        assert not url.endswith("-00001-of-00003.gguf")
        assert "github.com/Trishanshs/brenda/releases" not in url
    assert "nomic-ai/nomic-embed-text-v1.5-GGUF" in DEFAULT_MODEL_URLS["nomic-embed-text-v1.5-Q4_K_M.gguf"]
    assert "bartowski/Qwen2.5-Coder-14B-Instruct-GGUF" in DEFAULT_MODEL_URLS["Qwen2.5-Coder-14B-Instruct-Q3_K_S.gguf"]
    assert "bartowski/Qwen2.5-14B-Instruct-GGUF" in DEFAULT_MODEL_URLS["Qwen2.5-14B-Instruct-Q4_K_M.gguf"]
    assert "bartowski/Qwen2.5-32B-Instruct-GGUF" in DEFAULT_MODEL_URLS["Qwen2.5-32B-Instruct-Q4_K_M.gguf"]


def test_in_app_download_control_enforces_sha256(isolated_runtime, monkeypatch, tmp_path: Path):
    """Real /api/system/download-control -> ModelDownloader.start_download rejects SHA-256 mismatch."""
    import core.model_downloader as md_mod

    models_dir = tmp_path / "models_sha_check"
    dl = md_mod.ModelDownloader(models_dir=models_dir)
    monkeypatch.setattr(md_mod, "get_model_downloader", lambda: dl)
    import api.system as sys_mod
    monkeypatch.setattr(sys_mod, "get_model_downloader", lambda: dl)

    class _FakeResp:
        status_code = 200
        headers = {"content-length": "12"}
        def raise_for_status(self): pass
        async def aiter_bytes(self, chunk_size=65536):
            yield b"corrupt-data"
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False

    class _FakeClient:
        def __init__(self, *a, **kw): pass
        def stream(self, method, url, headers=None): return _FakeResp()
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False

    monkeypatch.setattr(md_mod.httpx, "AsyncClient", _FakeClient)

    app = create_app()
    with TestClient(app) as tc:
        res = tc.post("/api/system/download-control", json={"tier": "tier_4", "action": "start"})
        assert res.status_code == 200
        # Wait briefly for background asyncio task to finish verification
        import time
        for _ in range(40):
            st = dl.get_state("tier_4")
            if st and st.get("status") == "error":
                break
            time.sleep(0.05)
        st = dl.get_state("tier_4")
        assert st is not None
        assert st["status"] == "error", st
        assert "SHA-256 mismatch" in st.get("error", ""), st
        assert not (models_dir / "nomic-embed-text-v1.5-Q4_K_M.gguf").exists()

