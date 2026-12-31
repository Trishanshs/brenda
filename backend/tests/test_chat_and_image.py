"""Tests for Brenda Chat Streaming, NL Router, Tool Registry, and Image Service."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core.chat_parser import route_nl_intent, should_fast_exit_nl
from core.tool_registry import ToolRateLimiter, tool_registry
from image_service.chat_intent_router import ChatImageIntentRouter
from image_service.flux_prompter import FluxPrompter
from image_service.registry import ModelRegistry
from main import create_app


class _FakeLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply

    def chat(self, messages, **kwargs):
        return {"content": self.reply, "model": "fake"}


def test_should_fast_exit_nl():
    assert should_fast_exit_nl("hello") is True
    assert should_fast_exit_nl("hi there") is True
    assert should_fast_exit_nl("show tables") is False
    assert should_fast_exit_nl("what is in my brain docs") is False


def test_route_nl_intent_maps_registered_tool():
    llm = _FakeLLM('{"route":"tool","tool_name":"ledger_tables","args":{}}')
    res = route_nl_intent("show me all ledger tables", llm, tool_registry)
    assert res is not None
    assert res.tool_name == "ledger_tables"


def test_tool_rate_limiter_blocks_over_limit():
    rl = ToolRateLimiter(max_per_minute=2)
    rl.check_and_record("s1")
    rl.check_and_record("s1")
    try:
        rl.check_and_record("s1")
        assert False, "Expected ToolLimitError"
    except Exception as exc:
        assert "RATE_LIMIT_EXCEEDED" in str(getattr(exc, "code", ""))


def test_image_registry_and_prompter():
    reg = ModelRegistry()
    roles = reg.list_roles()
    assert "fast_generate" in roles
    assert "sdxl_lightning" in roles

    prompter = FluxPrompter()
    assert prompter.sanitize("cat, 8k, masterpiece") == "cat"
    assert prompter.is_vague("a red fox") is True
    expanded = prompter.enhance("a red fox")
    assert len(expanded.split()) >= 12


def test_chat_image_intent_router_parses_aspect_and_sdxl(monkeypatch):
    router = ChatImageIntentRouter()
    captured = {}

    def _fake_create(req):
        captured["req"] = req
        class _Dummy:
            id = "job_test123"
        return _Dummy()

    monkeypatch.setattr(router.engine, "create_job", _fake_create)
    res = router.route_and_execute("@image 16:9 sdxl futuristic bonsai tree", {"session_id": "s1"})
    assert res == {"type": "chat_image_job", "job_id": "job_test123"}
    assert captured["req"].params.aspect_ratio == "16:9"
    assert captured["req"].params.backend == "sdxl"


def test_chat_image_intent_router_defaults_to_sdxl(monkeypatch):
    router = ChatImageIntentRouter()
    captured = {}

    def _fake_create(req):
        captured["req"] = req
        class _Dummy:
            id = "job_test123"
        return _Dummy()

    monkeypatch.setattr(router.engine, "create_job", _fake_create)
    res = router.route_and_execute("create an image of fox", {"session_id": "s1"})
    assert res == {"type": "chat_image_job", "job_id": "job_test123"}
    assert captured["req"].params.backend == "sdxl"

    res_flux = router.route_and_execute("@image flux futuristic bonsai", {"session_id": "s1"})
    assert res_flux == {"type": "chat_image_job", "job_id": "job_test123"}
    assert captured["req"].params.backend == "flux"


def test_ram_manager_hibernates_and_restores_llama_server(monkeypatch):
    import os
    import signal
    import subprocess
    from image_service.ram_manager import ModelHibernationManager

    mgr = ModelHibernationManager()
    killed = []
    spawned = []

    monkeypatch.setattr(
        subprocess,
        "check_output",
        lambda *a, **kw: "101 /path/to/llama-server -m router.gguf --port 8180\n202 /usr/bin/python3 app.py\n",
    )

    def _fake_kill(pid, sig):
        if sig == 0:
            raise OSError("gone")
        killed.append((pid, sig))

    monkeypatch.setattr(os, "kill", _fake_kill)
    monkeypatch.setattr(mgr, "_unload_ollama_models", lambda: None)
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **kw: spawned.append(argv))

    mgr.hibernate_all()
    assert killed == [(101, signal.SIGTERM)]
    assert mgr._hibernated_llama_cmds == [["/path/to/llama-server", "-m", "router.gguf", "--port", "8180"]]

    mgr.restore_all()
    assert spawned == [["/path/to/llama-server", "-m", "router.gguf", "--port", "8180"]]
    assert mgr._hibernated_llama_cmds == []


def test_api_models_and_chat_stream():
    app = create_app()
    client = TestClient(app)

    r_models = client.get("/v1/models")
    assert r_models.status_code == 200
    assert "fast_generate" in r_models.json()

    r_stream = client.post(
        "/api/chat/stream",
        headers={"X-Brenda-Origin": "user_direct"},
        json={"message": "@ledger tables", "session_id": "test_s", "model_tier": "auto"},
    )
    assert r_stream.status_code == 200
    body = r_stream.text
    assert "data: [DONE]" in body
    assert "Ledger" in body


def test_chat_stream_hackernews_routes_to_web_before_nl(monkeypatch):
    import api.chat as chat_mod
    from runtime import get_runtime

    called = {}
    tier_used = {}

    def _fake_page(url: str, *, max_chars: int = 4000, timeout_s: float = 10.0):
        called["page_url"] = url
        return ("1. Show HN: Local AI (example.com)", [("Hacker News", "https://news.ycombinator.com/"), ("Show HN: Local AI", "https://example.com/local-ai")])

    def _fake_fetch(url: str, *, max_chars: int = 4000, timeout_s: float = 10.0) -> str:
        called["follow_url"] = url
        called["max_chars"] = max_chars
        return "Full article body about Local AI."

    def _fake_reasoner_chat(msgs, **kw):
        tier_used["tier"] = "reasoner"
        tier_used["max_tokens"] = kw.get("max_tokens")
        tier_used["has_article"] = "Full article body about Local AI." in msgs[1]["content"]
        return {"content": "Detailed Tier 2 summary: Show HN: Local AI", "model": "reasoner.gguf"}

    rt = get_runtime()
    # The page is faked, so don't let the SSRF guard do a real DNS lookup.
    monkeypatch.setattr("core.web_fetch.validate_public_url", lambda url, **kw: url)
    monkeypatch.setattr(chat_mod, "fetch_public_page", _fake_page)
    monkeypatch.setattr(chat_mod, "fetch_public_text", _fake_fetch)
    monkeypatch.setattr(rt.reasoner_llm, "chat", _fake_reasoner_chat)

    client = TestClient(create_app())
    r = client.post(
        "/api/chat/stream",
        headers={"X-Brenda-Origin": "user_direct"},
        json={"message": "go to hackernews and get the top story", "session_id": "test_hn", "model_tier": "auto"},
    )
    assert r.status_code == 200
    assert called == {"page_url": "https://news.ycombinator.com", "follow_url": "https://example.com/local-ai", "max_chars": 8000}
    assert tier_used == {"tier": "reasoner", "max_tokens": 1200, "has_article": True}
    assert "Detailed Tier 2 summary: Show HN: Local AI" in r.text


def test_tier6_unloads_reranker_and_refuses_low_memory(monkeypatch):
    import subprocess
    from core.brain_rag_engine import LocalReranker
    from image_service.ram_manager import ModelHibernationManager

    unloaded = []
    monkeypatch.setattr(LocalReranker, "unload_all", classmethod(lambda cls: unloaded.append(True)))
    mgr = ModelHibernationManager()
    monkeypatch.setattr(mgr, "_hibernate_llama_servers", lambda: None)
    monkeypatch.setattr(mgr, "_unload_ollama_models", lambda: None)
    mgr.hibernate_all()
    assert unloaded == [True]

    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: "4\n")
    ok, _, pressure = mgr.check_free_memory(min_free_gb=1.0)
    assert pressure == 4
    assert ok is False

    # Get past the <= 8 GB risk gate so this checks memory pressure on any host.
    from runtime import get_runtime

    monkeypatch.setattr(get_runtime().model_manager, "is_tier6_allowed", lambda: True)

    app = create_app()
    client = TestClient(app)
    r = client.post("/v1/jobs", json={"type": "generate", "params": {"prompt": "logo"}})
    assert r.status_code == 503
    assert "Insufficient free memory" in r.json()["detail"]


def test_sdxl_missing_torch_falls_back_to_flux(tmp_path, monkeypatch):
    from image_service import engine as engine_mod
    from image_service.schemas import JobCreate, JobParams, JobStatus

    eng = engine_mod.ImageServiceEngine(storage_dir=str(tmp_path))

    def _no_torch(*args, **kwargs):
        raise ModuleNotFoundError("No module named 'torch'")

    class _FakeFluxRunner:
        def generate_image(self, *, prompt, output_path, **kwargs):
            with open(output_path, "wb") as f:
                f.write(b"png")
            return True

    monkeypatch.setattr(eng, "_run_sdxl", _no_torch)
    monkeypatch.setattr(engine_mod, "get_flux_runner", lambda: _FakeFluxRunner())
    monkeypatch.setattr(eng.executor, "submit", lambda fn, jid: fn(jid))

    job = eng.create_job(JobCreate(params=JobParams(prompt="a fox", backend="sdxl")))
    done = eng.get_job(job.id)
    assert done is not None
    assert done.status == JobStatus.SUCCEEDED
    assert done.provenance["model"] == "FLUX.1 [schnell]"
