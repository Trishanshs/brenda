"""Tests for Aura persona storage, rephraser pipeline, Draft AI streaming, and Chat @draft rephrase."""
from __future__ import annotations

import json
from typing import Any, Dict, List

from fastapi.testclient import TestClient

from core.chat_parser import parse_leading_mention, validate_tool_args
from core.rephraser import (
    build_compact_persona_card,
    chunk_text,
    extract_heuristic_themes,
    extract_protected_spans,
    verify_and_repair_rephrase,
)
from main import create_app
from runtime import build_runtime, reset_runtime
from security.toctou import verify_and_execute_write


class _StubLLM:
    def __init__(self, stream_tokens: List[str], chat_reply: str = "") -> None:
        self._tokens = stream_tokens
        self._chat_reply = chat_reply
        self.calls: List[Dict[str, Any]] = []

    def chat_stream(self, messages, *, temperature=0.2, max_tokens=4096):
        self.calls.append({"method": "chat_stream", "messages": messages, "temperature": temperature})
        for tok in self._tokens:
            yield tok

    def chat(self, messages, *, temperature=0.2, max_tokens=512, **_kwargs):
        self.calls.append({"method": "chat", "messages": messages, "temperature": temperature})
        return {"content": self._chat_reply or "".join(self._tokens), "tool_calls": [], "usage": {}, "model": "stub"}


def _make_rt_and_client(tmp_path):
    rt = build_runtime(
        db_path=str(tmp_path / "sovereign.db"),
        chroma_dir=str(tmp_path / "chroma"),
        audit_db_path=str(tmp_path / "audit.db"),
    )
    reset_runtime(rt)
    return rt, TestClient(create_app())


def test_protected_spans_and_chunking() -> None:
    text = (
        'Acme Ventures raised $14.5M on https://horizoncap.io/news with 42% growth by Q3 2026. '
        'Contact press@acme.io and quote "ship fast".'
    )
    spans = extract_protected_spans(text)
    assert "https://horizoncap.io/news" in spans
    assert "$14.5M" in spans
    assert "42%" in spans
    assert "press@acme.io" in spans
    assert '"ship fast"' in spans
    assert "Q3 2026" in spans
    assert "Acme Ventures" in spans

    # Also verify mixed-case brands and bare years
    ai_text = "AI began in 1956. By the 2020s, OpenAI and Google DeepMind led the field."
    ai_spans = extract_protected_spans(ai_text)
    assert "1956" in ai_spans
    assert "2020s" in ai_spans
    assert "OpenAI" in ai_spans
    assert "Google DeepMind" in ai_spans

    themes = extract_heuristic_themes(text, spans)
    assert len(themes) >= 1

    long_text = "\n\n".join(["Paragraph " + ("word " * 120) for _ in range(4)])
    chunks = chunk_text(long_text, max_chars=1200)
    assert len(chunks) > 1
    assert all(len(c) <= 1200 for c in chunks)


def test_verify_and_repair_restores_dropped_entity() -> None:
    stub = _StubLLM([], chat_reply="Acme Ventures raised $14.5M with strong momentum.")
    repaired, missing, was_repaired = verify_and_repair_rephrase(
        "The firm raised capital with strong momentum.",
        ["Acme Ventures", "$14.5M"],
        [],
        stub,
    )
    assert was_repaired is True
    assert missing == []
    assert "Acme Ventures" in repaired and "$14.5M" in repaired


def test_aura_seeded_list_save_delete_and_stream(tmp_path) -> None:
    rt, client = _make_rt_and_client(tmp_path)
    rt.llm = _StubLLM(["Acme Ventures ", "secured $14.5M ", "for Q3 2026."])
    rt.reasoner_llm = rt.llm

    # Default auras seeded automatically
    r = client.get("/api/aura/list")
    assert r.status_code == 200
    auras = r.json()["auras"]
    assert len(auras) >= 5
    card = build_compact_persona_card(auras[0])
    assert "PERSONA:" in card

    # Save & delete custom aura
    saved = client.post(
        "/api/aura/save",
        json={"aura_name": "Custom Voice", "prompt": "Be crisp.", "samples": ["Short sentence."]},
    )
    assert saved.status_code == 200
    aid = saved.json()["aura_id"]
    assert client.get(f"/api/aura/{aid}").status_code == 200

    # Streaming rephrase
    resp = client.post(
        "/api/aura/rephrase/stream",
        json={
            "text": "Acme Ventures raised $14.5M in Q3 2026.",
            "aura_id": aid,
            "mode": "fast",
            "strength": 2,
        },
    )
    assert resp.status_code == 200
    events = [
        json.loads(line[5:].strip())
        for line in resp.text.splitlines()
        if line.startswith("data:") and line[5:].strip() != "[DONE]"
    ]
    stages = [e.get("stage") for e in events]
    assert "analyzing" in stages
    assert "rephrase" in stages
    assert "done" in stages
    done_ev = next(e for e in events if e.get("stage") == "done")
    assert done_ev["protected_spans"]["preserved"] == done_ev["protected_spans"]["total"]

    assert client.delete(f"/api/aura/{aid}").status_code == 200


def test_sovereign_docs_ai_inline_streams_with_doc_aura(tmp_path) -> None:
    rt, client = _make_rt_and_client(tmp_path)
    rt.llm = _StubLLM(["Crisp ", "rewritten ", "copy."])
    rt.reasoner_llm = rt.llm

    doc_res = client.post(
        "/api/sovereign/docs",
        json={"title": "Launch Copy", "markdown": "Original draft text.", "aura_id": "aura-copywriter"},
    )
    doc_id = doc_res.json()["doc"]["id"]

    stream_res = client.post(
        f"/api/sovereign/docs/{doc_id}/ai-inline",
        json={"action": "rewrite", "selected_text": "We are happy to announce our product."},
    )
    assert stream_res.status_code == 200
    assert "Crisp " in stream_res.text
    assert any("Conversion Copywriter" in str(c["messages"]) for c in rt.llm.calls)


def test_chat_draft_rephrase_parser_and_confirmation_gate(tmp_path) -> None:
    m = parse_leading_mention("@draft rephrase Q4 Plan | formal")
    assert m is not None
    assert m.tool_name == "draft_rephrase"
    assert m.args["doc_ref"] == "Q4 Plan"
    assert m.args["mode"] == "formal"

    v, err = validate_tool_args("rephrase_text", {"text": "Hello world", "strength": 9})
    assert err is None and v is not None and v["strength"] == 5

    rt, client = _make_rt_and_client(tmp_path)
    rt.llm = _StubLLM(["Polished Q4 Plan copy."], chat_reply="Polished Q4 Plan copy.")
    rt.reasoner_llm = rt.llm
    draft = rt.db.create_draft(title="Q4 Plan", content="Rough Q4 Plan notes.")

    res = client.post(
        "/api/chat",
        json={"message": "@draft rephrase Q4 Plan | copywriter", "session_id": "s1"},
        headers={"x-brenda-origin": "user_direct"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["kind"] == "confirm_proposal"
    proposal = body["proposal"]

    # Draft unchanged before confirmation
    assert rt.db.get_draft(draft["id"])["content"] == "Rough Q4 Plan notes."

    # Execute confirmation via TOCTOU gate
    executed = verify_and_execute_write(
        confirm_id=proposal["confirm_id"],
        db=rt.db,
        store=rt.confirm_store,
        expected_tool_name="draft_rephrase",
        expected_action_hash=proposal["action_hash"],
    )
    assert executed["status"] == "executed"
    assert rt.db.get_draft(draft["id"])["content"] == "Polished Q4 Plan copy."


def test_chat_followup_rephrase_it_and_at_rephrase(tmp_path) -> None:
    m = parse_leading_mention("@rephrase formal | Notice reduced from 72 hours to 48 hours.")
    assert m is not None and m.tool_name == "rephrase_text"
    assert m.args["mode"] == "formal"

    rt, client = _make_rt_and_client(tmp_path)
    rt.llm = _StubLLM(["Shorten shift-swap notice to 48 hours instead of 72 hours."])
    rt.reasoner_llm = rt.llm

    res = client.post(
        "/api/chat",
        json={
            "message": "@rephrase it",
            "session_id": "s2",
            "history": [
                {"role": "user", "content": "@brain how should we swap shift?"},
                {"role": "assistant", "content": "The shift swap notice should be reduced from 72 hours to 48 hours."},
            ],
        },
        headers={"x-brenda-origin": "user_direct"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["kind"] == "rephrase"
    assert body["rephrase_meta"]["mode"] == "copywriter"
    assert "48 hours" in body["reply"]
    assert any("72 hours" in str(c["messages"]) for c in rt.llm.calls)


def test_aura_generate_from_samples_and_use_by_name(tmp_path) -> None:
    rt, client = _make_rt_and_client(tmp_path)
    analysis_json = json.dumps({
        "voice_personality": "Punchy LinkedIn founder voice",
        "hook_patterns": ["Short contrarian opener"],
        "signature_phrases": ["Here's the truth"],
        "sentence_rhythm": "Short one-line paragraphs",
        "emotional_tone": "Direct and candid",
        "do_rules": ["Use crisp line breaks"],
        "dont_rules": ["Avoid corporate jargon"],
    })
    rt.llm = _StubLLM(["Here's the truth: ship fast."], chat_reply=analysis_json)
    rt.reasoner_llm = rt.llm

    gen = client.post(
        "/api/aura/generate",
        json={
            "aura_name": "Vaibhav",
            "contents": [
                "Most teams overthink launch day. Ship the smallest version first. Here's the truth: speed compounds.",
            ],
            "traits": ["LinkedIn-style", "Direct"],
            "save": True,
        },
    )
    assert gen.status_code == 200
    gbody = gen.json()
    assert gbody["aura_name"] == "Vaibhav"
    assert gbody["analysis"]["sample_count"] == 1

    # Verify it's persisted and usable by name in Chat
    auras = client.get("/api/aura/list").json()["auras"]
    assert any(a["aura_name"] == "Vaibhav" for a in auras)

    chat_res = client.post(
        "/api/chat",
        json={"message": "@rephrase Vaibhav | We should launch quickly.", "session_id": "s3"},
        headers={"x-brenda-origin": "user_direct"},
    )
    assert chat_res.status_code == 200
    assert chat_res.json()["kind"] == "rephrase"
    assert any("Vaibhav" in str(c["messages"]) for c in rt.llm.calls)

    # Hyphenated @rephrase-<slug> without "|" + slug matching multi-word names
    m_slug = parse_leading_mention("@rephrase-concise-executive We should ship faster.")
    assert m_slug is not None and m_slug.tool_name == "rephrase_text"
    assert m_slug.args["aura_id"] == "concise-executive"

    m_mode = parse_leading_mention("@rephrase-formal We should ship faster.")
    assert m_mode is not None and m_mode.args["mode"] == "formal"

    followup_slug = client.post(
        "/api/chat",
        json={
            "message": "@rephrase-concise-executive it",
            "session_id": "s4",
            "history": [
                {"role": "user", "content": "summarize"},
                {"role": "assistant", "content": "We should ship faster and measure results."},
            ],
        },
        headers={"x-brenda-origin": "user_direct"},
    )
    assert followup_slug.status_code == 200
    assert followup_slug.json()["kind"] == "rephrase"
    assert any("Concise Executive" in str(c["messages"]) for c in rt.llm.calls)
