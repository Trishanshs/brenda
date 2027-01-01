"""LLM shim for imported Site Architect prompter_layer using Brenda's LocalLLMClient."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from runtime import get_runtime


def raw_chat_completion(
    messages: List[Dict[str, str]],
    tier: str = "tier2",
    clean_response: bool = True,
    temperature: float = 0.7,
    max_tokens: int = 4096,
    response_format: Optional[Dict[str, Any]] = None,
    seed: Optional[int] = None,
) -> str:
    """Route chat completions to Brenda's LocalLLMClient (coder_llm for tier2/3, llm for tier1)."""
    rt = get_runtime()
    client = rt.llm if tier == "tier1" else rt.coder_llm
    try:
        res = client.chat(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format=response_format,
            seed=seed,
        )
        return res.get("content") or ""
    except Exception:
        # Fallback to primary llm if coder_llm fails
        if client is not rt.llm:
            res = rt.llm.chat(
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                seed=seed,
            )
            return res.get("content") or ""
        raise


def extract_best_json(text: str) -> Optional[Dict[str, Any]]:
    """Extract the first valid JSON object from an LLM response."""
    if not text:
        return None
    cleaned = text.strip()
    match = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL | re.IGNORECASE)
    if match:
        cleaned = match.group(1).strip()
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        candidate = re.sub(r",\s*([\]}])", r"\1", cleaned[start : end + 1])
        try:
            obj = json.loads(candidate)
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None
    return None
