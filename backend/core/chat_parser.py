"""
Tier 2 Core: Deterministic Leading-@mention Parser for Brenda Action Chat.
Migrated from chat_router.py — only parses the leading token of the typed
user message; never inspects pasted context or retrieved documents.
"""
from __future__ import annotations

import re
import shlex
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field


class ParsedMention(BaseModel):
    tool_name: str = ""
    args: Dict[str, Any] = Field(default_factory=dict)
    raw_query: str = ""
    is_hint: bool = False
    hint_message: Optional[str] = None


_BRAIN_RE = re.compile(r"^@brain(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)
_LEDGER_RE = re.compile(r"^@ledger(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)
_DRAFT_RE = re.compile(r"^@draft(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)
_REPHRASE_RE = re.compile(r"^@(?:rephrase|repharse|copywriter)(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)
_REPHRASE_SLUG_RE = re.compile(r"^@(?:rephrase|repharse|copywriter)-([a-z0-9-]+)(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)
_DAG_AGENT_RE = re.compile(r"^@dag-([a-z0-9_-]+)(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)
_DAG_RE = re.compile(r"^@dag(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)


def parse_kv_pairs(raw: str) -> Dict[str, str]:
    pairs: Dict[str, str] = {}
    if not raw or not raw.strip():
        return pairs
    try:
        tokens = shlex.split(raw)
    except ValueError:
        tokens = raw.split()
    for tok in tokens:
        if "=" in tok:
            k, v = tok.split("=", 1)
            if k.strip():
                pairs[k.strip()] = v.strip()
    return pairs


def parse_leading_mention(typed_message: str) -> Optional[ParsedMention]:
    if not typed_message:
        return None
    trimmed = typed_message.lstrip()

    # @brain <query>
    if m := _BRAIN_RE.match(trimmed):
        rem = (m.group(1) or "").strip()
        if not rem:
            return ParsedMention(is_hint=True, hint_message="Usage: `@brain <question or search query>`")
        if rem.lower().startswith("search "):
            rem = rem[7:].strip()
        return ParsedMention(tool_name="brain_search", args={"query": rem, "limit": 5}, raw_query=rem)

    # @ledger tables | @ledger add <table> <k=v...> | @ledger <sql>
    if m := _LEDGER_RE.match(trimmed):
        rem = (m.group(1) or "").strip()
        if not rem:
            return ParsedMention(is_hint=True, hint_message="Usage: `@ledger tables`, `@ledger add <table> k=v`, or `@ledger SELECT ...`")
        low = rem.lower()
        if low == "tables":
            return ParsedMention(tool_name="ledger_tables", args={}, raw_query="tables")
        if low.startswith("add "):
            rest = rem[4:].strip()
            try:
                toks = shlex.split(rest)
            except ValueError:
                toks = rest.split()
            if len(toks) < 2:
                return ParsedMention(is_hint=True, hint_message="Usage: `@ledger add <table> Key=Value ...`")
            kv = parse_kv_pairs(" ".join(toks[1:]))
            if not kv:
                return ParsedMention(is_hint=True, hint_message="Provide at least one `Key=Value` pair.")
            return ParsedMention(tool_name="ledger_add_row", args={"table_name": toks[0], "values": kv}, raw_query=rem)
        return ParsedMention(tool_name="ledger_sql", args={"sql": rem}, raw_query=rem)

    # @draft create <title> [| <content>] | @draft append <doc> | <content>
    if m := _DRAFT_RE.match(trimmed):
        rem = (m.group(1) or "").strip()
        if not rem:
            return ParsedMention(is_hint=True, hint_message="Usage: `@draft create <title> | <content>` or `@draft append <doc> | <content>`")
        low = rem.lower()
        if low.startswith("create "):
            body = rem[7:].strip()
            title, _, content = body.partition("|")
            if not title.strip():
                return ParsedMention(is_hint=True, hint_message="Usage: `@draft create <title> | <content>`")
            return ParsedMention(tool_name="draft_create", args={"title": title.strip(), "content": content.strip()}, raw_query=rem)
        if low.startswith("append "):
            body = rem[7:].strip()
            doc_ref, sep, content = body.partition("|")
            if not sep or not doc_ref.strip() or not content.strip():
                return ParsedMention(is_hint=True, hint_message="Usage: `@draft append <doc_title_or_id> | <content>`")
            return ParsedMention(tool_name="draft_append", args={"doc_ref": doc_ref.strip(), "content": content.strip()}, raw_query=rem)
        if low.startswith("rephrase ") or low.startswith("rewrite "):
            prefix_len = 9 if low.startswith("rephrase ") else 8
            body = rem[prefix_len:].strip()
            doc_ref, _, instruction = body.partition("|")
            if not doc_ref.strip():
                return ParsedMention(is_hint=True, hint_message="Usage: `@draft rephrase <doc_title_or_id> | <mode or instruction>`")
            args: Dict[str, Any] = {"doc_ref": doc_ref.strip()}
            instr = instruction.strip()
            if instr:
                if instr.lower() in {"fast", "quality", "fluent", "formal", "simple", "shorten", "expand", "copywriter"}:
                    args["mode"] = instr.lower()
                else:
                    args["instruction"] = instr
            return ParsedMention(tool_name="draft_rephrase", args=args, raw_query=rem)
        return ParsedMention(is_hint=True, hint_message="Usage: `@draft create <title> | <content>`, `@draft append <doc> | <content>`, or `@draft rephrase <doc> | <instruction>`")

    # @rephrase-<slug> [<text|it>] or @copywriter-<slug> [<text|it>]
    if m := _REPHRASE_SLUG_RE.match(trimmed):
        slug = m.group(1).strip().lower()
        body = (m.group(2) or "").strip()
        modes = {"fast", "quality", "fluent", "formal", "simple", "shorten", "expand", "copywriter"}
        pronouns = {"", "it", "that", "this", "the above", "above"}
        if body.lower() in pronouns:
            return None  # Let extract_follow_up_rephrase resolve against last assistant message
        args: Dict[str, Any] = {"text": body}
        if slug in modes:
            args["mode"] = slug
        else:
            args["aura_id"] = slug
            args["mode"] = "copywriter"
        return ParsedMention(tool_name="rephrase_text", args=args, raw_query=trimmed)

    # @rephrase [<mode> |] <text> or @copywriter [<mode> |] <text>
    if m := _REPHRASE_RE.match(trimmed):
        rem = (m.group(1) or "").strip()
        if not rem:
            return ParsedMention(is_hint=True, hint_message="Usage: `@rephrase <mode> | <text>` or `@rephrase <text>`")
        modes = {"fast", "quality", "fluent", "formal", "simple", "shorten", "expand", "copywriter"}
        pronouns = {"it", "that", "this", "the above", "above"}
        if "|" in rem:
            left, _, right = rem.partition("|")
            mode_or_instr = left.strip()
            body = right.strip()
            if not body:
                return ParsedMention(is_hint=True, hint_message="Usage: `@rephrase <mode> | <text>`")
            if body.lower() in pronouns:
                return None  # Let extract_follow_up_rephrase resolve against last assistant message
            args: Dict[str, Any] = {"text": body}
            if mode_or_instr.lower() in modes:
                args["mode"] = mode_or_instr.lower()
            elif mode_or_instr:
                args["aura_id"] = mode_or_instr
                args["instruction"] = f"Write in the style/voice of {mode_or_instr}"
                args["mode"] = "copywriter"
            return ParsedMention(tool_name="rephrase_text", args=args, raw_query=rem)
        if rem.lower() in pronouns:
            return None  # Let extract_follow_up_rephrase resolve "@rephrase it" against history
        return ParsedMention(tool_name="rephrase_text", args={"text": rem, "mode": "copywriter"}, raw_query=rem)

    # @dag-<handle> [<optional instruction>]
    if m := _DAG_AGENT_RE.match(trimmed):
        handle = m.group(1).strip().lower()
        instr = (m.group(2) or "").strip()
        extra_handles = [
            f"@dag-{h.lower()}"
            for h in re.findall(r"@dag-([a-z0-9_-]+)", instr, re.IGNORECASE)
        ]
        return ParsedMention(
            tool_name="dag_agent",
            args={"handle": handle, "instruction": instr, "extra_handles": extra_handles},
            raw_query=trimmed,
        )

    # @dag build <description> | @dag run <workflow_id>
    if m := _DAG_RE.match(trimmed):
        rem = (m.group(1) or "").strip()
        if rem.lower().startswith("build "):
            desc = rem[6:].strip()
            if desc:
                return ParsedMention(tool_name="dag_build", args={"prompt": desc}, raw_query=rem)
        if rem.lower().startswith("run "):
            wf_id = rem[4:].strip()
            if wf_id:
                return ParsedMention(tool_name="dag_run", args={"workflow_id": wf_id}, raw_query=rem)
        return ParsedMention(is_hint=True, hint_message="Usage: `@dag run <workflow_id_or_name>` or `@dag build <agent description>`")

    return None


_DOMAIN_KW_RE = re.compile(
    r"\b(brain|doc|document|documents|file|files|notes|knowledge|ledger|table|tables|row|sql|draft|rephrase|rewrite|copywrite|copywriter|polish|dag|workflow|image|logo|draw|generate)\b",
    re.IGNORECASE,
)


ROUTER_JSON_SCHEMA: Dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "intent_route",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "route": {"type": "string", "enum": ["none", "tool"]},
                "tool_name": {
                    "type": "string",
                    "enum": [
                        "",
                        "brain_search",
                        "ledger_tables",
                        "ledger_sql",
                        "ledger_add_row",
                        "draft_create",
                        "draft_append",
                        "draft_rephrase",
                        "rephrase_text",
                        "dag_run",
                        "image_generate",
                    ],
                },
                "args": {"type": "object"},
            },
            "required": ["route"],
            "additionalProperties": False,
        },
    },
}


def validate_tool_args(tool_name: str, raw_args: Any) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Strictly validate arguments for all 8 registered tools; never guess missing required fields."""
    if not isinstance(raw_args, dict):
        return None, f"Invalid arguments for `{tool_name}`: expected an object."

    if tool_name == "brain_search":
        q = raw_args.get("query")
        if not isinstance(q, str) or not q.strip():
            return None, "Please provide a search query for Brain."
        limit = raw_args.get("limit", 5)
        if not isinstance(limit, int) or isinstance(limit, bool) or not (1 <= limit <= 50):
            limit = 5
        return {"query": q.strip(), "limit": limit}, None

    if tool_name == "ledger_tables":
        return {}, None

    if tool_name == "ledger_sql":
        sql = raw_args.get("sql")
        if not isinstance(sql, str) or not sql.strip():
            return None, "Please provide a SQL SELECT query for Ledger."
        return {"sql": sql.strip()}, None

    if tool_name == "ledger_add_row":
        table = raw_args.get("table_name")
        vals = raw_args.get("values")
        if not isinstance(table, str) or not table.strip():
            return None, "Please specify the Ledger `table_name`."
        if not isinstance(vals, dict) or not vals:
            return None, f"Please provide at least one column=value pair for table `{table.strip()}`."
        clean_vals = {str(k).strip(): v for k, v in vals.items() if str(k).strip()}
        if not clean_vals:
            return None, f"Please provide valid column names for table `{table.strip()}`."
        return {"table_name": table.strip(), "values": clean_vals}, None

    if tool_name == "draft_create":
        title = raw_args.get("title")
        if not isinstance(title, str) or not title.strip():
            return None, "Please provide a `title` for the new Draft."
        content = raw_args.get("content", "")
        if content is None:
            content = ""
        if not isinstance(content, str):
            return None, "Draft `content` must be text."
        return {"title": title.strip(), "content": content.strip()}, None

    if tool_name == "draft_append":
        doc_ref = raw_args.get("doc_ref")
        content = raw_args.get("content")
        if not isinstance(doc_ref, str) or not doc_ref.strip():
            return None, "Please specify which Draft (`doc_ref`) to append to."
        if not isinstance(content, str) or not content.strip():
            return None, "Please specify the `content` to append to the Draft."
        return {"doc_ref": doc_ref.strip(), "content": content.strip()}, None

    if tool_name == "draft_rephrase":
        doc_ref = raw_args.get("doc_ref")
        if not isinstance(doc_ref, str) or not doc_ref.strip():
            return None, "Please specify which Draft (`doc_ref`) to rephrase."
        out: Dict[str, Any] = {"doc_ref": doc_ref.strip()}
        if isinstance(raw_args.get("mode"), str) and raw_args["mode"].strip():
            out["mode"] = raw_args["mode"].strip().lower()
        if isinstance(raw_args.get("instruction"), str) and raw_args["instruction"].strip():
            out["instruction"] = raw_args["instruction"].strip()
        if isinstance(raw_args.get("aura_id"), str) and raw_args["aura_id"].strip():
            out["aura_id"] = raw_args["aura_id"].strip()
        if isinstance(raw_args.get("strength"), int) and not isinstance(raw_args.get("strength"), bool):
            out["strength"] = max(1, min(5, raw_args["strength"]))
        return out, None

    if tool_name == "rephrase_text":
        text = raw_args.get("text")
        if not isinstance(text, str) or not text.strip():
            return None, "Please provide the `text` to rephrase."
        out = {"text": text.strip()}
        if isinstance(raw_args.get("mode"), str) and raw_args["mode"].strip():
            out["mode"] = raw_args["mode"].strip().lower()
        if isinstance(raw_args.get("instruction"), str) and raw_args["instruction"].strip():
            out["instruction"] = raw_args["instruction"].strip()
        if isinstance(raw_args.get("aura_id"), str) and raw_args["aura_id"].strip():
            out["aura_id"] = raw_args["aura_id"].strip()
        if isinstance(raw_args.get("strength"), int) and not isinstance(raw_args.get("strength"), bool):
            out["strength"] = max(1, min(5, raw_args["strength"]))
        return out, None

    if tool_name == "dag_agent":
        handle = raw_args.get("handle")
        if not isinstance(handle, str) or not handle.strip():
            return None, "Please specify a DAG agent handle like `@dag-<handle>`."
        return {
            "handle": handle.strip().lower(),
            "instruction": str(raw_args.get("instruction") or "").strip(),
            "extra_handles": list(raw_args.get("extra_handles") or []),
        }, None

    if tool_name == "dag_build":
        prompt = raw_args.get("prompt")
        if not isinstance(prompt, str) or len(prompt.strip()) < 3:
            return None, "Please describe the agent you want to build (at least 3 characters)."
        return {"prompt": prompt.strip()}, None

    if tool_name == "dag_run":
        wf = raw_args.get("workflow_id")
        if not isinstance(wf, str) or not wf.strip():
            return None, "Please specify the `workflow_id` or workflow name to run."
        return {"workflow_id": wf.strip()}, None

    if tool_name == "image_generate":
        prompt = raw_args.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            return None, "Please provide an image `prompt`."
        return {"prompt": prompt.strip()}, None

    return None, f"Unknown tool `{tool_name}`."


_FOLLOWUP_REPHRASE_RE = re.compile(
    r"^@?(?:please\s+)?(?:rephrase|repharse|rewrite|polish|copywrite|shorten|expand)(?:\s+(?:([^|]+?)\s*\|\s*)?(?:it|that|this|the\s+above))?(?:\s+(?:in|to|as|like)\s+(.+))?[.!?]*$",
    re.IGNORECASE,
)


def extract_follow_up_rephrase(typed_message: str, history: Optional[List[Dict[str, str]]]) -> Optional[ParsedMention]:
    """Resolve short follow-ups like 'Rephrase it' or '@rephrase it' against the previous assistant reply."""
    clean = (typed_message or "").strip()
    if not clean or len(clean.split()) > 10 or not history:
        return None
    last_assistant = next(
        (h.get("content", "").strip() for h in reversed(history) if h.get("role") == "assistant" and (h.get("content") or "").strip()),
        "",
    )
    if not last_assistant:
        return None
    modes = {"fast", "quality", "fluent", "formal", "simple", "shorten", "expand", "copywriter"}
    if sm := _REPHRASE_SLUG_RE.match(clean):
        slug = sm.group(1).strip().lower()
        body = (sm.group(2) or "").strip().lower()
        if body in {"", "it", "that", "this", "the above", "above"}:
            args_slug: Dict[str, Any] = {"text": last_assistant, "mode": slug if slug in modes else "copywriter"}
            if slug not in modes:
                args_slug["aura_id"] = slug
            return ParsedMention(tool_name="rephrase_text", args=args_slug, raw_query=clean)
    m = _FOLLOWUP_REPHRASE_RE.match(clean)
    if not m:
        return None
    args: Dict[str, Any] = {"text": last_assistant, "mode": "copywriter"}
    low = clean.lower().lstrip("@")
    if low.startswith("shorten"):
        args["mode"] = "shorten"
    elif low.startswith("expand"):
        args["mode"] = "expand"
    qual = (m.group(1) or m.group(2) or "").strip()
    if qual:
        qlow = qual.lower()
        for mode_kw in ("formal", "simple", "fluent", "shorten", "expand", "copywriter", "fast", "quality"):
            if mode_kw in qlow:
                args["mode"] = mode_kw
                break
        else:
            args["aura_id"] = qual
            args["instruction"] = qual
    return ParsedMention(tool_name="rephrase_text", args=args, raw_query=clean)


def should_fast_exit_nl(typed_message: str) -> bool:
    """Skip Stage 2 NL router for short greetings/acks (< 3 words with no domain keywords)."""
    if not typed_message or not typed_message.strip():
        return True
    words = typed_message.strip().split()
    return len(words) < 3 and not _DOMAIN_KW_RE.search(typed_message)


def route_nl_intent(
    typed_message: str,
    llm_client: Any,
    registry: Any,
    *,
    use_json_schema: bool = True,
    origin: str = "user_direct",
    retrieved_chunks: Optional[list] = None,
    tainted: bool = False,
) -> Optional[ParsedMention]:
    """Stage 2 NL Intent Router: maps natural language to a single registered tool via local LLM.
    Untrusted text (non-user_direct origin, retrieved chunks, or tainted context) must never reach the router.
    """
    if origin != "user_direct" or bool(retrieved_chunks) or tainted:
        return None
    clean_msg = (typed_message or "").strip()[:600]
    if not clean_msg:
        return None

    catalog = "\n".join(
        f"- {s.name} ({s.access}): {s.description} required={s.args_schema.get('required', [])}"
        for s in registry.list_tools()
    )
    sys_prompt = (
        "You are a strict intent router. Output ONLY valid JSON.\n"
        'Choose {"route": "none"} for general chat, coding, math, or general explanations.\n'
        'Choose {"route": "tool", "tool_name": "<name>", "args": {...}} when the user refers to their Brain docs/notes/files, Ledger tables/SQL, Drafts, DAG workflows, or image generation.\n\n'
        "Examples:\n"
        'User: "what do my notes say about caching?" -> {"route": "tool", "tool_name": "brain_search", "args": {"query": "caching"}}\n'
        'User: "add row to Expenses: Item=Desk, Cost=200" -> {"route": "tool", "tool_name": "ledger_add_row", "args": {"table_name": "Expenses", "values": {"Item": "Desk", "Cost": 200}}}\n'
        'User: "run dag workflow wf_sync" -> {"route": "tool", "tool_name": "dag_run", "args": {"workflow_id": "wf_sync"}}\n'
        'User: "Write a Python function to sort a list" -> {"route": "none"}\n\n'
        f"Registered Tools:\n{catalog}\n"
    )
    msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": clean_msg}]
    try:
        if use_json_schema:
            try:
                out = llm_client.chat(msgs, temperature=0.0, max_tokens=160, response_format=ROUTER_JSON_SCHEMA)
            except TypeError:
                out = llm_client.chat(msgs, temperature=0.0, max_tokens=160)
        else:
            out = llm_client.chat(msgs, temperature=0.0, max_tokens=160)
        from core.llm_client import extract_json_object

        parsed = extract_json_object(out.get("content") or "")
    except Exception:
        return None

    if parsed.get("route") != "tool":
        return None
    tool_name = parsed.get("tool_name")
    if not isinstance(tool_name, str) or not registry.get(tool_name):
        return None

    validated_args, _err = validate_tool_args(tool_name, parsed.get("args") or {})
    if validated_args is None:
        return None

    raw_q = (
        validated_args.get("query")
        or validated_args.get("sql")
        or validated_args.get("workflow_id")
        or validated_args.get("prompt")
        or ("tables" if tool_name == "ledger_tables" else clean_msg)
    )
    return ParsedMention(tool_name=tool_name, args=validated_args, raw_query=str(raw_q))
