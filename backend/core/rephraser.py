"""
Core Rephraser & Copywriter Engine for Brenda (ported & cleaned from Aura Pipeline 2.0).

Provides:
- Protected span extraction (URLs, emails, currency, percentages, numbers, quotes, dates, named entities)
- Paragraph-boundary chunking
- Compact persona card formatting (<350 tokens)
- Mode/strength/length prompt matrix with temperature capped <= 0.55
- Streaming SSE rephrase pipeline + synchronous helper for Chat copywriter tools
- Post-rewrite verification & single-pass repair for dropped entities/themes
"""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Dict, Iterator, List, Optional, Tuple

logger = logging.getLogger(__name__)

STRENGTH_GUIDELINES: Dict[int, str] = {
    1: "Light polish: Tighten phrasing, convert passive verbs to active verbs, polish punctuation, and streamline wordy expressions. Target 5% to 10% word change. Keep at least 85% of original words and sentence structures verbatim.",
    2: "Gentle touch: Polish awkward phrasing, improve sentence flow, and replace 15% to 20% of words with cleaner synonyms while keeping the original structure.",
    3: "Balanced voice transfer: Paraphrase clauses into an engaging, natural cadence. Actively replace 30% to 40% of words with natural synonyms and restructure clauses. Preserve all facts and numbers.",
    4: "Strong rewrite: Substantially overhaul phrasing across every sentence. Replace roughly 45% to 50% of original words with fresh vocabulary and varied sentence rhythm.",
    5: "Radical stylistic overhaul: Completely reconstruct vocabulary and sentence structures into punchy, dynamic phrasing. Replace at least 50% of original words. Do not reuse full clauses verbatim except protected entities.",
}

STRENGTH_TEMPERATURES: Dict[int, float] = {
    1: 0.15,
    2: 0.25,
    3: 0.35,
    4: 0.45,
    5: 0.55,
}

MODE_DIRECTIVES: Dict[str, str] = {
    "fast": "Balanced, clean rephrasing with natural vocabulary.",
    "quality": "Deep, high-fidelity stylistic prose refinement.",
    "fluent": "Maximize natural fluency, smooth sentence transitions, and melodic cadence.",
    "formal": "Adopt a formal, authoritative, executive business register without slang or colloquialisms.",
    "simple": "Simplify syntax, shorten clauses, use clear plain English, and eliminate convoluted jargon.",
    "shorten": "Make the prose significantly more concise, eliminating fluff while keeping all key facts.",
    "expand": "Elaborate with richer contextual transitions, fuller explanations, and descriptive clarity.",
    "copywriter": "Craft punchy, high-impact, reader-focused copy with strong verbs and clear value framing.",
}

LENGTH_GUIDELINES: Dict[str, str] = {
    "shorter": "Make the output noticeably more concise and compact (approx 20-30% shorter). Remove fluff.",
    "same": "Keep the length approximately equal to the original text.",
    "longer": "Expand slightly with richer descriptive phrasing and elaboration (approx 15-25% longer).",
}


def extract_protected_spans(text: str) -> List[str]:
    """Detect numbers, currency, dates, URLs, emails, quotes, and named entities to preserve verbatim."""
    spans = set()

    for url in re.findall(r'https?://[^\s<>"]+|www\.[^\s<>"]+', text):
        spans.add(url.rstrip(".,;!?"))
    for email in re.findall(r"[\w\.-]+@[\w\.-]+\.\w+", text):
        spans.add(email)

    for num in re.findall(r"[$€£¥]\s*\d+(?:[.,]\d+)*(?:\s*(?:million|billion|k|M|B))?", text, re.IGNORECASE):
        spans.add(num.strip())
    for pct in re.findall(r"\b\d+(?:[.,]\d+)?%", text):
        spans.add(pct.strip())
    for standalone_num in re.findall(r"\b\d{1,4}(?:,\d{3})+\b", text):
        spans.add(standalone_num.strip())

    for quote in re.findall(r'"([^"]{2,80})"', text):
        spans.add(f'"{quote}"')
    for quote in re.findall(r"“([^”]{2,80})”", text):
        spans.add(f"“{quote}”")

    for date in re.findall(
        r"\b(?:Q[1-4]\s*\d{4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}(?:,?\s*\d{4})?|(?:19|20)\d{2}s?)\b",
        text,
        re.IGNORECASE,
    ):
        spans.add(date.strip())

    # Multi-word capitalized/mixed-case entities (e.g., "Acme Ventures", "Google DeepMind")
    for entity in re.findall(r"\b[A-Z][A-Za-z]*(?:\s+[A-Z][A-Za-z]+)+\b", text):
        if entity not in {"However early", "Yesterday today", "In addition", "For example"}:
            spans.add(entity.strip())

    # Single-word internal-capital brand names (e.g., "OpenAI", "DeepMind", "GitHub")
    for brand in re.findall(r"\b[A-Z][a-z]+[A-Z][A-Za-z]*\b", text):
        spans.add(brand.strip())

    cleaned = [s for s in spans if len(s) > 1 and not s.isspace()]
    cleaned.sort(key=len, reverse=True)
    return cleaned[:15]


def chunk_text(text: str, max_chars: int = 3500) -> List[str]:
    """Split text on paragraph boundaries to prevent context overflow."""
    if len(text) <= max_chars:
        return [text]

    paragraphs = text.split("\n\n")
    chunks: List[str] = []
    current_chunk: List[str] = []
    current_len = 0

    for p in paragraphs:
        p_len = len(p)
        if current_len + p_len + 2 > max_chars and current_chunk:
            chunks.append("\n\n".join(current_chunk).strip())
            current_chunk = [p]
            current_len = p_len
        else:
            current_chunk.append(p)
            current_len += p_len + 2

    if current_chunk:
        chunks.append("\n\n".join(current_chunk).strip())

    return [c for c in chunks if c.strip()]


def extract_heuristic_themes(text: str, protected_spans: List[str]) -> List[str]:
    """Zero-latency heuristic theme extractor (<1ms) avoiding an extra serial LLM round-trip."""
    themes: List[str] = []
    for span in protected_spans:
        cleaned = span.strip("\"'“”")
        if len(cleaned.split()) >= 2 and not cleaned.startswith("http") and "@" not in cleaned:
            themes.append(cleaned)
    first_sentence = re.split(r"[.!?]", text.strip())[0].strip()
    if first_sentence:
        words = first_sentence.split()
        if len(words) > 6:
            themes.append(" ".join(words[:6]))
    seen = set()
    deduped: List[str] = []
    for t in themes:
        if t.lower() not in seen:
            seen.add(t.lower())
            deduped.append(t)
    return deduped[:5]


def build_compact_persona_card(aura: Optional[Dict[str, Any]]) -> str:
    """Build a compact (<350 token) persona card from an Aura record."""
    if not aura:
        return "STYLE: Clear, compelling, intelligent, and natural."

    meta = aura.get("metadata") or {}
    analysis = meta.get("analysis") or {}
    if isinstance(analysis, str):
        try:
            analysis = json.loads(analysis)
        except Exception:
            analysis = {}

    name = aura.get("aura_name") or meta.get("aura_name") or "Aura Persona"
    voice = analysis.get("voice_personality") or "Authentic and direct writer"
    tone = analysis.get("emotional_tone") or "Engaging"
    rhythm = analysis.get("sentence_rhythm") or "Punchy, mixed sentence cadence"

    sig = analysis.get("signature_phrases") or []
    sig_str = ", ".join(f'"{s}"' for s in sig[:6]) if (isinstance(sig, list) and sig) else "Natural domain vocabulary"

    do_rules = analysis.get("do_rules") or ["Write with authentic rhythm", "Preserve essential facts and numbers"]
    dont_rules = analysis.get("dont_rules") or ["Avoid corporate filler phrases", "Do not introduce unmentioned claims"]

    exemplars = analysis.get("exemplars") or []
    exemplar_block = ""
    if exemplars and isinstance(exemplars, list):
        exemplar_block = "\nAuthentic Voice Exemplars (mimic this phrasing):\n" + "\n".join(
            f'- "{e}"' for e in exemplars[:3]
        )

    return (
        f"PERSONA: {name}\n"
        f"Voice: {voice}\n"
        f"Tone: {tone} | Rhythm: {rhythm}\n"
        f"Signature Terms: {sig_str}\n"
        f"Guidelines:\n"
        f"- DO: {'; '.join(do_rules[:3])}\n"
        f"- AVOID: {'; '.join(dont_rules[:3])}"
        f"{exemplar_block}"
    ).strip()


def find_missing_elements(
    output_text: str,
    protected_spans: List[str],
    themes: List[str],
) -> Tuple[List[str], List[str]]:
    """Return (missing_spans, missing_themes) not present in output_text."""
    low_out = output_text.lower()
    missing_spans: List[str] = []
    for span in protected_spans:
        core = span.strip("\"'“”")
        if core.lower() in low_out:
            continue
        clean_url = core.replace("https://", "").replace("http://", "").rstrip("/")
        if clean_url and clean_url.lower() in low_out:
            continue
        missing_spans.append(span)

    missing_themes: List[str] = []
    for theme in themes:
        theme_words = [w.lower() for w in theme.split() if len(w) > 3]
        if theme_words and not any(w in low_out for w in theme_words):
            missing_themes.append(theme)

    return missing_spans, missing_themes


_PREAMBLE_RE = re.compile(
    r"^\s*(?:#{1,4}\s*|\*{1,2})?(?:rewritten\s+(?:text|version|copy)|here(?:\s+is|'s)\s+the\s+(?:rewritten|revised|polished)\s+(?:text|version|copy))\s*:?\*{0,2}\s*",
    re.IGNORECASE,
)


def _clean_output(text: str) -> str:
    cleaned = (text or "").strip()
    if "</think>" in cleaned:
        cleaned = cleaned.split("</think>")[-1].strip()
    cleaned = _PREAMBLE_RE.sub("", cleaned).strip()
    return cleaned


def _select_llm(rt: Any, mode: str, strength: int, has_persona: bool = False):
    use_reasoner = has_persona or strength >= 2 or mode != "fast"
    if use_reasoner and getattr(rt, "reasoner_llm", None) is not None:
        return rt.reasoner_llm, "tier2"
    return rt.llm, "tier1"


def _build_rephrase_prompt(
    chunk: str,
    *,
    persona_card: str,
    mode: str,
    strength: int,
    length: str,
    protected_spans: List[str],
    theme_bullets: List[str],
    instruction: Optional[str] = None,
) -> str:
    strength_guide = STRENGTH_GUIDELINES.get(strength, "Rewrite cleanly in the chosen style.")
    mode_dir = MODE_DIRECTIVES.get(mode.lower(), "Refine text cleanly.")
    length_guide = LENGTH_GUIDELINES.get(length, "Maintain consistent length.")

    few_shot = ""
    if strength == 1:
        few_shot = (
            "\nFEW-SHOT CONTRAST (Light polish):\n"
            "Original: 'In order to facilitate the completion of the project, we made the choice to hire contractors.'\n"
            "Rewrite: 'To facilitate project completion, we chose to hire contractors.'\n"
        )
    elif strength == 5:
        few_shot = (
            "\nFEW-SHOT CONTRAST (Radical overhaul):\n"
            "Original: 'In order to facilitate the completion of the project, we made the choice to hire contractors.'\n"
            "Rewrite: 'We brought in outside specialists to accelerate momentum and crush our delivery milestones.'\n"
        )

    custom_line = f"\n- CUSTOM INSTRUCTION: {instruction.strip()}" if instruction and instruction.strip() else ""

    return f"""You are an elite copywriter and rephrasing engine.
Rewrite the text below strictly adhering to the specified style guidelines.

{persona_card}

REWRITE GUIDELINES:
- Mode Directive ({mode}): {mode_dir}
- Strength Level ({strength}/5): {strength_guide}
- Length Constraint: {length_guide}{custom_line}
{few_shot}- PROTECTED ENTITIES (MUST PRESERVE VERBATIM): {', '.join(protected_spans) if protected_spans else 'None'}
- KEY THEMES TO PRESERVE: {', '.join(theme_bullets) if theme_bullets else 'Maintain original concepts'}

RULES:
1. Output ONLY the final rewritten text.
2. Do NOT wrap in quotes or markdown code blocks.
3. Do NOT add conversational preamble, pleasantries, thinking process, or explanatory notes.
4. Preserve all numbers, names, URLs, emails, @handles, and quotes VERBATIM without reformatting or dropping.

TEXT TO REWRITE:
\"\"\"
{chunk}
\"\"\""""


def verify_and_repair_rephrase(
    rephrased_text: str,
    protected_spans: List[str],
    themes: List[str],
    llm: Any,
) -> Tuple[str, List[str], bool]:
    """Check if protected spans/themes survived; run one repair pass if any dropped."""
    missing_spans, missing_themes = find_missing_elements(rephrased_text, protected_spans, themes)
    all_missing = missing_spans + missing_themes
    if not all_missing:
        return rephrased_text, [], False

    repair_prompt = (
        "You are an exacting editor. The rephrased text below accidentally omitted some critical facts/entities.\n"
        "Re-insert the missing items naturally while keeping the active writing voice and style intact.\n\n"
        f"MISSING ITEMS (RESTORE VERBATIM):\n{', '.join(all_missing[:6])}\n\n"
        f"DRAFT TEXT:\n{rephrased_text}\n\n"
        "Return ONLY the corrected text without notes."
    )
    try:
        res = llm.chat([{"role": "user", "content": repair_prompt}], temperature=0.15, max_tokens=2048)
        repaired = (res.get("content") or "").strip()
        if repaired and len(repaired) > len(rephrased_text) * 0.5:
            still_spans, still_themes = find_missing_elements(repaired, protected_spans, themes)
            return repaired, still_spans + still_themes, True
    except Exception as err:
        logger.warning("Repair pass failed: %s", err)

    return rephrased_text, all_missing, False


def _normalize_params(mode: str, strength: int, length: str) -> Tuple[str, int, str, float]:
    m = (mode or "fast").lower().strip()
    s = max(1, min(5, int(strength or 3)))
    ln = (length or "same").lower().strip()
    if m == "shorten" and ln == "same":
        ln = "shorter"
    elif m == "expand" and ln == "same":
        ln = "longer"
    temp = STRENGTH_TEMPERATURES.get(s, 0.35)
    return m, s, ln, temp


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def _load_persona_card(rt: Any, aura_id: Optional[str]) -> str:
    if not aura_id:
        return build_compact_persona_card(None)
    try:
        aura = rt.db.get_aura(aura_id)
        if not aura:
            # Match by aura_name or slugified aura_name (e.g. "concise-executive" -> "Concise Executive")
            target = _slug(aura_id)
            aura = next(
                (a for a in rt.db.list_auras(limit=100) if _slug(a.get("aura_name") or "") == target),
                None,
            )
        return build_compact_persona_card(aura)
    except Exception as err:
        logger.warning("Could not load aura %s: %s", aura_id, err)
        return build_compact_persona_card(None)


def stream_rephrase_pipeline(
    text: str,
    rt: Any,
    *,
    aura_id: Optional[str] = None,
    mode: str = "fast",
    strength: int = 3,
    length: str = "same",
    instruction: Optional[str] = None,
) -> Iterator[str]:
    """Streaming SSE rephrase generator yielding `data: {...}\\n\\n` events."""
    def _sse(payload: Dict[str, Any]) -> str:
        return f"data: {json.dumps(payload)}\n\n"

    t_start = time.time()
    mode, strength, length, effective_temp = _normalize_params(mode, strength, length)

    yield _sse({"stage": "analyzing", "msg": "Analyzing structure & protected entities..."})
    t0 = time.time()
    protected_spans = extract_protected_spans(text)
    theme_bullets = extract_heuristic_themes(text, protected_spans)
    analyze_ms = max(1, int((time.time() - t0) * 1000))

    yield _sse({
        "stage": "extracted",
        "protected_spans": protected_spans,
        "themes": theme_bullets,
        "analyze_ms": analyze_ms,
    })

    persona_card = _load_persona_card(rt, aura_id)
    llm, target_tier = _select_llm(rt, mode, strength, has_persona=bool(aura_id))
    calc_max_tokens = max(256, min(int(len(text.split()) * 2.2) + 150, 4096))
    chunks = chunk_text(text, max_chars=3500)

    yield _sse({
        "stage": "rewriting_start",
        "msg": f"Rewriting with {target_tier.upper()} model...",
        "tier": target_tier,
        "chunks_count": len(chunks),
    })

    total_wait_ms = 0
    total_rewrite_ms = 0
    rephrased_chunks: List[str] = []

    for idx, chunk in enumerate(chunks):
        t_chunk = time.time()
        first_tok_t: Optional[float] = None
        prompt = _build_rephrase_prompt(
            chunk,
            persona_card=persona_card,
            mode=mode,
            strength=strength,
            length=length,
            protected_spans=protected_spans,
            theme_bullets=theme_bullets,
            instruction=instruction,
        )
        messages = [{"role": "user", "content": prompt}]
        chunk_out = ""

        try:
            for token in llm.chat_stream(messages, temperature=effective_temp, max_tokens=calc_max_tokens):
                now = time.time()
                if first_tok_t is None:
                    first_tok_t = now
                    total_wait_ms += max(1, int((now - t_chunk) * 1000))
                chunk_out += token
                yield _sse({"stage": "rephrase", "token": token, "chunk_index": idx})
            if first_tok_t is not None:
                total_rewrite_ms += max(1, int((time.time() - first_tok_t) * 1000))
        except Exception as err:
            # Fallback to tier1 rt.llm if reasoner failed
            if llm is not rt.llm:
                try:
                    for token in rt.llm.chat_stream(messages, temperature=effective_temp, max_tokens=calc_max_tokens):
                        chunk_out += token
                        yield _sse({"stage": "rephrase", "token": token, "chunk_index": idx})
                except Exception as fallback_err:
                    logger.error("Rephrase stream fallback failed: %s", fallback_err)
                    chunk_out = chunk
                    yield _sse({"stage": "rephrase_warning", "msg": str(fallback_err)})
            else:
                logger.error("Rephrase stream failed: %s", err)
                chunk_out = chunk
                yield _sse({"stage": "rephrase_warning", "msg": str(err)})

        cleaned = _clean_output(chunk_out)
        rephrased_chunks.append(cleaned)

    raw_output = "\n\n".join(rephrased_chunks).strip()

    yield _sse({"stage": "verifying", "msg": "Verifying entity & meaning preservation..."})
    t_verify = time.time()
    final_output, missing_entities, was_repaired = verify_and_repair_rephrase(
        raw_output,
        protected_spans,
        theme_bullets,
        rt.llm,
    )
    verify_ms = max(1, int((time.time() - t_verify) * 1000))
    total_ms = max(1, int((time.time() - t_start) * 1000))

    yield _sse({
        "stage": "done",
        "status": "success",
        "rephrased_text": final_output,
        "protected_spans": {
            "total": len(protected_spans),
            "preserved": max(0, len(protected_spans) - len([m for m in missing_entities if m in protected_spans])),
            "items": protected_spans,
        },
        "missing_entities": missing_entities,
        "was_repaired": was_repaired,
        "verify_type": "regex_and_repair" if was_repaired else "regex_only",
        "timings": {
            "analyze_ms": analyze_ms,
            "model_wait_ms": max(1, total_wait_ms),
            "rewrite_ms": max(1, total_rewrite_ms),
            "verify_ms": verify_ms,
            "total_ms": total_ms,
        },
    })


def rephrase_text(
    text: str,
    rt: Any,
    *,
    aura_id: Optional[str] = None,
    mode: str = "fast",
    strength: int = 3,
    length: str = "same",
    instruction: Optional[str] = None,
) -> Dict[str, Any]:
    """Synchronous rephrase helper for Chat copywriter tools and non-streaming endpoints."""
    mode, strength, length, effective_temp = _normalize_params(mode, strength, length)
    protected_spans = extract_protected_spans(text)
    theme_bullets = extract_heuristic_themes(text, protected_spans)
    persona_card = _load_persona_card(rt, aura_id)
    llm, target_tier = _select_llm(rt, mode, strength, has_persona=bool(aura_id))
    calc_max_tokens = max(256, min(int(len(text.split()) * 2.2) + 150, 4096))
    chunks = chunk_text(text, max_chars=3500)

    out_chunks: List[str] = []
    for chunk in chunks:
        prompt = _build_rephrase_prompt(
            chunk,
            persona_card=persona_card,
            mode=mode,
            strength=strength,
            length=length,
            protected_spans=protected_spans,
            theme_bullets=theme_bullets,
            instruction=instruction,
        )
        messages = [{"role": "user", "content": prompt}]
        try:
            res = llm.chat(messages, temperature=effective_temp, max_tokens=calc_max_tokens)
        except Exception:
            if llm is not rt.llm:
                res = rt.llm.chat(messages, temperature=effective_temp, max_tokens=calc_max_tokens)
            else:
                raise
        cleaned = _clean_output(res.get("content") or "")
        out_chunks.append(cleaned or chunk)

    raw_output = "\n\n".join(out_chunks).strip()
    final_output, missing_entities, was_repaired = verify_and_repair_rephrase(
        raw_output,
        protected_spans,
        theme_bullets,
        rt.llm,
    )

    return {
        "rephrased_text": final_output,
        "tier": target_tier,
        "mode": mode,
        "strength": strength,
        "length": length,
        "protected_spans_total": len(protected_spans),
        "protected_spans_preserved": max(0, len(protected_spans) - len([m for m in missing_entities if m in protected_spans])),
        "missing_entities": missing_entities,
        "was_repaired": was_repaired,
    }


def extract_exemplar_sentences(contents: List[str], max_count: int = 4) -> List[str]:
    """Extract 2-4 clean, representative sentences directly from writing samples."""
    candidates: List[str] = []
    for c in contents:
        for sent in re.split(r"(?<=[.!?])\s+", c.strip()):
            clean = sent.strip().strip("\"'“”`")
            if 25 <= len(clean) <= 180 and not clean.startswith(("http", "www", "@", "#")):
                candidates.append(clean)
    seen = set()
    exemplars: List[str] = []
    for s in candidates:
        if s not in seen:
            seen.add(s)
            exemplars.append(s)
        if len(exemplars) >= max_count:
            break
    return exemplars


def analyze_and_generate_aura(
    aura_name: str,
    contents: List[str],
    rt: Any,
    traits: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Analyze writing samples/traits and generate a reusable Aura profile + RTCF master prompt."""
    from core.llm_client import extract_json_object

    clean_samples = [c.strip() for c in (contents or []) if c and c.strip()][:10]
    clean_traits = [t.strip() for t in (traits or []) if t and t.strip()][:10]
    if not clean_samples and not clean_traits:
        raise ValueError("At least one writing sample or personality trait is required")

    analysis: Dict[str, Any] = {}
    exemplars: List[str] = []
    if clean_samples:
        combined = "\n\n---\n\n".join(clean_samples)
        analysis_prompt = (
            f"Analyze these {len(clean_samples)} writing samples to extract the author's unique voice and style.\n"
            "Return ONLY a valid JSON object matching:\n"
            '{\n'
            '  "voice_personality": "string",\n'
            '  "hook_patterns": ["string"],\n'
            '  "signature_phrases": ["string"],\n'
            '  "sentence_rhythm": "string",\n'
            '  "emotional_tone": "string",\n'
            '  "do_rules": ["string"],\n'
            '  "dont_rules": ["string"]\n'
            '}\n\n'
            f"CONTENT SAMPLES:\n{combined[:6000]}"
        )
        raw = rt.llm.chat([{"role": "user", "content": analysis_prompt}], temperature=0.2, max_tokens=700)
        parsed = extract_json_object(raw.get("content") or "")
        for key in ("hook_patterns", "signature_phrases", "do_rules", "dont_rules"):
            val = parsed.get(key, [])
            if isinstance(val, str):
                parsed[key] = [val]
            elif not isinstance(val, list):
                parsed[key] = []
        exemplars = extract_exemplar_sentences(clean_samples, max_count=4)
        parsed["exemplars"] = exemplars
        analysis = parsed
    else:
        analysis = {
            "voice_personality": ", ".join(clean_traits),
            "emotional_tone": clean_traits[0] if clean_traits else "Engaging",
            "sentence_rhythm": "Natural, varied cadence",
            "hook_patterns": [],
            "signature_phrases": [],
            "do_rules": [f"Embody these traits: {', '.join(clean_traits)}"],
            "dont_rules": ["Avoid generic corporate filler"],
            "exemplars": [],
        }

    traits_str = f"Core personality traits: {', '.join(clean_traits)}.\n" if clean_traits else ""
    samples_block = "\n\n---\n\n".join(clean_samples)[:6000] if clean_samples else "(No samples provided; rely on traits.)"
    prompt_gen = (
        f'Create a concise CustomGPT-style system prompt capturing the writing personality "{aura_name}".\n'
        f"{traits_str}"
        "Structure it using Role, Task (generic: rewrite content to match this voice without hardcoding topics), "
        "Context & Constraints (hooks, signature phrases, rhythm, what NOT to do), and Format.\n"
        "Output ONLY the system prompt text in English.\n\n"
        f"WRITING SAMPLES:\n{samples_block}"
    )
    gen_res = rt.llm.chat([{"role": "user", "content": prompt_gen}], temperature=0.3, max_tokens=900)
    master_prompt = (gen_res.get("content") or "").strip()
    if not master_prompt:
        master_prompt = build_compact_persona_card({"aura_name": aura_name, "metadata": {"analysis": analysis}})

    return {
        "status": "success",
        "aura_name": aura_name,
        "master_prompt": master_prompt,
        "analysis": {**analysis, "sample_count": len(clean_samples)},
        "samples": clean_samples,
        "traits": clean_traits,
    }
