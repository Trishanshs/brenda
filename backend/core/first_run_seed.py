"""
First-Run Workspace Seed (Brenda OSS v1.0).
Idempotently populates Brain (welcome-to-brenda.md), Draft (getting-started-notes.md),
and DAG (Brain Summary Gate) on first boot so home cards work out of the box.
"""
from __future__ import annotations

from typing import Any, Dict

WELCOME_BRAIN_MD = """# Welcome to Brenda

Brenda is your local-first, sovereign AI workspace running on Tauri v2, FastAPI, llama-server, SQLite SovereignDB, and ChromaDB.

## Core Tools
- `@brain <query>`: Search your local hybrid FTS5 + ChromaDB knowledge index.
- `@draft create <title> | <content>`: Create or refine sovereign documents with human confirmation.
- `@ledger`: Query structured local tables with read-only SQL Guard protection.
- `@dag`: Run multi-step workflows with human-in-the-loop approval gates.
- `@site`: Generate and edit local web apps in Site Architect.
"""

GETTING_STARTED_DRAFT = """# Getting Started Notes

Try these quick actions from the Brenda workspace:
1. Ask `@brain what can Brenda do?` to test hybrid RAG search.
2. Tighten or expand this note in the Draft editor.
3. Run the **Brain Summary Gate** workflow in the DAG tab.
"""


DEFAULT_AURAS = [
    {
        "aura_id": "aura-executive",
        "aura_name": "Concise Executive",
        "description": "Sharp, high-signal business prose with zero fluff.",
        "voice_personality": "Decisive executive communicator",
        "emotional_tone": "Authoritative and clear",
        "sentence_rhythm": "Short, direct sentences with strong active verbs",
        "signature_phrases": ["Bottom line", "Key takeaway", "Next step"],
        "do_rules": ["Lead with the conclusion", "Use active voice", "Keep numbers and facts exact"],
        "dont_rules": ["Avoid hedging qualifiers", "No corporate buzzwords or filler"],
    },
    {
        "aura_id": "aura-copywriter",
        "aura_name": "Conversion Copywriter",
        "description": "Punchy, persuasive copy built for clarity and momentum.",
        "voice_personality": "High-converting product copywriter",
        "emotional_tone": "Energetic and persuasive",
        "sentence_rhythm": "Varied cadence: short hooks paired with crisp benefit statements",
        "signature_phrases": ["Here is why", "Built for", "Without the friction"],
        "do_rules": ["Focus on concrete outcomes", "Use vivid, specific verbs", "Open with a strong hook"],
        "dont_rules": ["Avoid passive constructions", "Do not invent unstated claims"],
    },
    {
        "aura_id": "aura-storyteller",
        "aura_name": "Narrative Storyteller",
        "description": "Warm, flowing prose that connects ideas through clear narrative.",
        "voice_personality": "Engaging editorial storyteller",
        "emotional_tone": "Warm and insightful",
        "sentence_rhythm": "Smooth, rhythmic transitions with natural pacing",
        "signature_phrases": ["In practice", "What changed was", "Looking closer"],
        "do_rules": ["Create smooth transitions between ideas", "Keep human context intact"],
        "dont_rules": ["Avoid robotic bullet-list phrasing", "Do not over-dramatize"],
    },
    {
        "aura_id": "aura-technical",
        "aura_name": "Technical Authority",
        "description": "Precise, structured engineering prose without unnecessary jargon.",
        "voice_personality": "Principal systems architect",
        "emotional_tone": "Objective and analytical",
        "sentence_rhythm": "Measured, structured sentences with exact terminology",
        "signature_phrases": ["Specifically", "In practice", "Trade-off"],
        "do_rules": ["Preserve technical terms and metrics verbatim", "State cause and effect clearly"],
        "dont_rules": ["Avoid marketing hype", "Never alter numbers, URLs, or identifiers"],
    },
    {
        "aura_id": "aura-casual",
        "aura_name": "Conversational Direct",
        "description": "Natural, human-sounding writing that reads like a smart colleague.",
        "voice_personality": "Approachable, plain-spoken collaborator",
        "emotional_tone": "Friendly and candid",
        "sentence_rhythm": "Conversational, relaxed, easy to scan",
        "signature_phrases": ["Simply put", "Quick note", "Worth noting"],
        "do_rules": ["Use plain English", "Keep sentences easy to read aloud"],
        "dont_rules": ["Avoid stiff academic phrasing", "No forced slang"],
    },
]


def seed_default_auras(db: Any) -> int:
    """Idempotently populate default copywriter/rephraser personas if none exist."""
    if db.list_auras(limit=1):
        return 0
    count = 0
    for item in DEFAULT_AURAS:
        prompt = (
            f"You are a writer with the '{item['aura_name']}' voice.\n"
            f"Personality: {item['voice_personality']}. Tone: {item['emotional_tone']}.\n"
            f"Rhythm: {item['sentence_rhythm']}.\n"
            f"DO: {'; '.join(item['do_rules'])}.\n"
            f"AVOID: {'; '.join(item['dont_rules'])}."
        )
        metadata = {
            "aura_id": item["aura_id"],
            "description": item["description"],
            "sample_count": 0,
            "is_default": True,
            "analysis": {
                "voice_personality": item["voice_personality"],
                "emotional_tone": item["emotional_tone"],
                "sentence_rhythm": item["sentence_rhythm"],
                "signature_phrases": item["signature_phrases"],
                "do_rules": item["do_rules"],
                "dont_rules": item["dont_rules"],
            },
        }
        db.upsert_aura(
            aura_name=item["aura_name"],
            prompt=prompt,
            metadata=metadata,
            aura_id=item["aura_id"],
        )
        count += 1
    return count


def seed_first_run_workspace(rt: Any) -> Dict[str, Any]:
    """Populate starter Brain doc, Draft note, DAG workflow, and default Auras."""
    try:
        seed_default_auras(rt.db)
    except Exception:
        pass

    if rt.db.get_setting("first_run_seeded"):
        return {"seeded": False, "reason": "already_seeded"}

    try:
        rt.rag.ingest_text("welcome-to-brenda.md", WELCOME_BRAIN_MD, source="starter-pack")
    except Exception:
        pass

    try:
        existing_drafts = rt.db.list_drafts()
        if not any(d.get("title") == "getting-started-notes.md" for d in existing_drafts):
            rt.db.create_draft(
                title="getting-started-notes.md",
                content=GETTING_STARTED_DRAFT,
                tags=["starter", "onboarding"],
            )
    except Exception:
        pass

    try:
        existing_wfs = rt.db.list_workflows()
        if not any(w.get("name") == "Brain Summary Gate" for w in existing_wfs):
            rt.db.save_workflow(
                name="Brain Summary Gate",
                description="Manual Trigger -> Brain search -> Human Gate -> Final Output",
                graph={
                    "nodes": [
                        {"id": "n1", "type": "manual_trigger", "label": "Manual Trigger", "config": {}},
                        {"id": "n2", "type": "rag_search", "label": "Brain search", "config": {"query": "Welcome to Brenda"}},
                        {"id": "n3", "type": "human_gate", "label": "Human Gate", "config": {"prompt": "Approve summary?"}},
                        {"id": "n4", "type": "llm_synthesize", "label": "Final Output", "config": {"prompt": "Summarize retrieved context concisely."}},
                    ],
                    "edges": [
                        {"from": "n1", "to": "n2"},
                        {"from": "n2", "to": "n3"},
                        {"from": "n3", "to": "n4"},
                    ],
                },
            )
    except Exception:
        pass

    rt.db.set_setting("first_run_seeded", True)
    return {"seeded": True}
