"""
Tier 2 Core: Local Inference Client (llama.cpp llama-server & Ollama).
Pure OpenAI-compatible HTTP client — zero cloud SDKs.
"""
from __future__ import annotations

from contextlib import nullcontext
import json
import os
import re
from typing import Any, Dict, List, Optional

import httpx


class LocalLLMClient:
    """OpenAI-compatible client for llama-server (llama.cpp) or Ollama."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout_s: float = 30.0,
        lifecycle_manager: Any = None,
    ) -> None:
        self.base_url = (base_url or os.environ.get("BRENDA_LLM_URL") or "http://127.0.0.1:8180/v1").rstrip("/")
        self.model = model or os.environ.get("BRENDA_LLM_MODEL") or "router.gguf"
        self.timeout_s = timeout_s
        self.lifecycle_manager = lifecycle_manager

    def chat(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 512,
        tools: Optional[List[Dict[str, Any]]] = None,
        response_format: Optional[Dict[str, Any]] = None,
        seed: Optional[int] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if seed is not None:
            payload["seed"] = seed
        if tools:
            payload["tools"] = tools
        if response_format is not None:
            payload["response_format"] = response_format

        url = f"{self.base_url}/chat/completions"
        ctx = self.lifecycle_manager.use() if self.lifecycle_manager is not None else nullcontext()
        with ctx:
            with httpx.Client(timeout=self.timeout_s, trust_env=False) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()

        choices = data.get("choices") or []
        msg = choices[0].get("message", {}) if choices else {}
        return {
            "content": msg.get("content") or "",
            "tool_calls": msg.get("tool_calls") or [],
            "usage": data.get("usage") or {},
            "model": data.get("model") or self.model,
        }

    def chat_stream(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ):
        """Yield text delta chunks from OpenAI-compatible SSE /chat/completions."""
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        url = f"{self.base_url}/chat/completions"
        ctx = self.lifecycle_manager.use() if self.lifecycle_manager is not None else nullcontext()
        with ctx:
            with httpx.Client(timeout=self.timeout_s, trust_env=False) as client:
                with client.stream("POST", url, json=payload) as resp:
                    resp.raise_for_status()
                    for line in resp.iter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if raw == "[DONE]":
                            break
                        try:
                            chunk = json.loads(raw)
                            delta = (chunk.get("choices") or [{}])[0].get("delta", {}).get("content")
                            if delta:
                                yield delta
                        except Exception:
                            continue

    def health(self) -> Dict[str, Any]:
        base_root = self.base_url[:-3] if self.base_url.endswith("/v1") else self.base_url
        for path in ("/health", "/v1/models"):
            try:
                with httpx.Client(timeout=2.0, trust_env=False) as client:
                    r = client.get(f"{base_root}{path}")
                    if r.status_code < 400:
                        return {"reachable": True, "endpoint": self.base_url, "model": self.model}
            except Exception:
                continue
        return {"reachable": False, "endpoint": self.base_url, "model": self.model}


def extract_json_object(text: str) -> Dict[str, Any]:
    """Extract first valid JSON object from noisy LLM output (handles <think> and markdown fences)."""
    if not text:
        return {}
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    cleaned = re.sub(r"```(?:json)?|```", "", cleaned).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except Exception:
        pass
    m = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if m:
        try:
            parsed = json.loads(m.group(0))
            return parsed if isinstance(parsed, dict) else {"value": parsed}
        except Exception:
            pass
    return {}


def query_chairman(
    prompt: str,
    system: str = "",
    tier: str = "tier2",
    temperature: float = 0.2,
    max_tokens: int = 4096,
    **_: Any,
) -> str:
    """Adapter for Ledger Architect / Interactive Builder using Brenda's LocalLLMClient."""
    from runtime import get_runtime

    rt = get_runtime()
    client = LocalLLMClient(base_url=rt.llm.base_url, model=rt.llm.model, timeout_s=120.0)
    messages: List[Dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    res = client.chat(messages, temperature=temperature, max_tokens=max_tokens)
    return res.get("content") or ""
