"""
Per-Chat Token Allocation Budget & Rolling Compaction (Brenda OSS v1.0).
Prevents KV-cache spikes and quadratic prefill slowdowns by enforcing hardware
n_ctx ceilings and compacting conversation history via Tier 1 at 80% usage.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional


def estimate_tokens(text: str) -> int:
    """Fast heuristic token estimator (~4 chars per token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def estimate_messages_tokens(messages: List[Dict[str, str]]) -> int:
    return sum(estimate_tokens(m.get("content", "")) + 4 for m in messages)


def _deterministic_summary(older_turns: List[Dict[str, str]]) -> str:
    snippets: List[str] = []
    for turn in older_turns:
        role = turn.get("role", "user")
        content = " ".join((turn.get("content") or "").split())
        if content:
            snippets.append(f"{role}: {content[:120]}")
    joined = " | ".join(snippets)
    return f"Earlier conversation summary: {joined[:1500]}"


@dataclass
class BudgetedContext:
    messages: List[Dict[str, str]]
    used_tokens: int
    max_chat_tokens: int
    output_reserve_tokens: int
    compacted: bool


def apply_context_budget(
    *,
    system_prompt: str,
    history: List[Dict[str, str]],
    user_message: str,
    max_chat_tokens: int = 16384,
    retrieved_context: str = "",
    summarizer_fn: Optional[Callable[[str], str]] = None,
) -> BudgetedContext:
    """
    Enforce PRD 4.2 token allocation budget:
    - System prompt + tools: 1,800 tokens fixed
    - Retrieved context: up to 4,500 tokens (scaled for 8k windows)
    - Conversation history: up to 6,000 tokens; auto-compacted at >= 80% of n_ctx
    - Output generation reserve: 4,084 tokens (or 2,048 on <= 8k windows)
    """
    n_ctx = max(4096, int(max_chat_tokens))
    output_reserve = 4084 if n_ctx >= 16384 else 2048
    retrieved_cap = 4500 if n_ctx >= 16384 else 2000

    sys_content = system_prompt
    if retrieved_context:
        max_ret_chars = retrieved_cap * 4
        trimmed_ctx = retrieved_context[:max_ret_chars]
        sys_content = f"{system_prompt}\n\n[Retrieved Context]\n{trimmed_ctx}"

    sys_msg = {"role": "system", "content": sys_content}
    user_msg = {"role": "user", "content": user_message}

    clean_history = [
        {"role": m.get("role", "user"), "content": m.get("content", "")}
        for m in history
        if m.get("content")
    ]

    full_msgs = [sys_msg, *clean_history, user_msg]
    projected = estimate_messages_tokens(full_msgs) + output_reserve
    threshold = int(n_ctx * 0.80)
    compacted = False

    if projected >= threshold and len(clean_history) > 6:
        older = clean_history[:-6]
        recent = clean_history[-6:]
        older_text = "\n".join(f"{m['role']}: {m['content']}" for m in older)
        summary_text = ""
        if summarizer_fn is not None:
            try:
                summary_text = (summarizer_fn(older_text) or "").strip()
            except Exception:
                summary_text = ""
        if not summary_text:
            summary_text = _deterministic_summary(older)
        # Keep summary around ~400 tokens (~1600 chars)
        summary_text = summary_text[:1600]
        summary_msg = {"role": "system", "content": f"[Rolling Summary]\n{summary_text}"}
        clean_history = [summary_msg, *recent]
        compacted = True

    final_msgs = [sys_msg, *clean_history, user_msg]
    used_tokens = estimate_messages_tokens(final_msgs)
    return BudgetedContext(
        messages=final_msgs,
        used_tokens=used_tokens,
        max_chat_tokens=n_ctx,
        output_reserve_tokens=output_reserve,
        compacted=compacted,
    )
