"""Unit tests for --cache-ram 0 flags and on-demand ReasonerProcessManager lifecycle."""
from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import MagicMock

from core.llm_client import LocalLLMClient
from core.model_manager import ModelManager, ReasonerProcessManager


def _make_profile() -> dict:
    return {
        "hardware": {"backend": "metal", "ram_gb": 16.0},
        "policy": {"router_max_tokens": 4096, "max_chat_tokens": 8192, "kv_cache_quant": "q8_0"},
    }


def test_build_llama_server_args_includes_cache_ram_zero(tmp_path: Path) -> None:
    mgr = ModelManager(profile=_make_profile())
    t1_args = mgr.build_llama_server_args(tier="tier_1", model_path=tmp_path / "router.gguf", port=8180)
    assert "--cache-ram" in t1_args
    assert t1_args[t1_args.index("--cache-ram") + 1] == "0"
    assert "-np" not in t1_args

    t2_args = mgr.build_llama_server_args(tier="tier_2", model_path=tmp_path / "reasoner.gguf", port=8181)
    assert "--cache-ram" in t2_args
    assert t2_args[t2_args.index("--cache-ram") + 1] == "0"
    assert "-np" in t2_args and t2_args[t2_args.index("-np") + 1] == "1"


def test_reasoner_manager_lazy_load_reuse_and_idle_unload(tmp_path: Path, monkeypatch) -> None:
    fake_bin = tmp_path / "llama-server"
    fake_bin.write_text("#!/bin/sh\n")
    fake_model = tmp_path / "reasoner.gguf"
    fake_model.write_bytes(b"gguf")

    spawned_cmds = []

    class FakeProc:
        def __init__(self) -> None:
            self.terminated = False
            self.returncode = 0

        def poll(self):
            return 0 if self.terminated else None

        def terminate(self) -> None:
            self.terminated = True

        def kill(self) -> None:
            self.terminated = True

        def wait(self, timeout=None) -> int:
            return 0

    def fake_popen(cmd, **kwargs):
        spawned_cmds.append(cmd)
        return FakeProc()

    monkeypatch.setattr("core.model_manager.subprocess.Popen", fake_popen)

    mgr = ModelManager(profile=_make_profile())
    rmgr = ReasonerProcessManager(
        mgr,
        llama_bin=fake_bin,
        model_path=fake_model,
        port=18181,
        idle_timeout_s=0.15,
        startup_timeout_s=2.0,
        cache_ram=0,
    )
    # Healthy only when our FakeProc is running
    monkeypatch.setattr(rmgr, "_is_healthy", lambda: rmgr._proc is not None and rmgr._proc.poll() is None)

    with rmgr.use():
        assert len(spawned_cmds) == 1
        assert "--cache-ram" in spawned_cmds[0]
        assert spawned_cmds[0][spawned_cmds[0].index("--cache-ram") + 1] == "0"
        # Should not unload while in use even if we sleep past idle_timeout_s
        time.sleep(0.25)
        assert rmgr._proc is not None and rmgr._proc.poll() is None

    # Second call reuses existing process
    with rmgr.use():
        assert len(spawned_cmds) == 1

    # After release + idle timeout, reaper unloads it
    deadline = time.monotonic() + 2.0
    while rmgr._proc is not None and time.monotonic() < deadline:
        time.sleep(0.05)
    assert rmgr._proc is None


def test_local_llm_client_uses_lifecycle_manager(monkeypatch) -> None:
    events = []

    class FakeLifecycle:
        from contextlib import contextmanager

        @contextmanager
        def use(self):
            events.append("enter")
            try:
                yield
            finally:
                events.append("exit")

    mock_resp = MagicMock()
    mock_resp.json.return_value = {"choices": [{"message": {"content": "hi"}}], "usage": {}}
    mock_resp.raise_for_status.return_value = None

    class FakeHttpxClient:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, json):
            events.append("post")
            return mock_resp

    monkeypatch.setattr("core.llm_client.httpx.Client", FakeHttpxClient)
    client = LocalLLMClient(base_url="http://127.0.0.1:8181/v1", model="reasoner.gguf", lifecycle_manager=FakeLifecycle())
    res = client.chat([{"role": "user", "content": "hello"}])
    assert res["content"] == "hi"
    assert events == ["enter", "post", "exit"]
