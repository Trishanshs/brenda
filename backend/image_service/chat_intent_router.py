"""Conversational Image Intent Router for Brenda Action Chat."""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

from image_service.engine import get_image_engine
from image_service.schemas import JobCreate, JobParams, JobType, QualityTier


class ChatImageIntentRouter:
    def __init__(self) -> None:
        self.engine = get_image_engine()
        self.re_generate = re.compile(
            r"(?:\b(generate|create|draw|make|design|render|illustrate|produce)\b.*?\b"
            r"(logo|image|picture|photo|photograph|icon|artwork|illustration|snapshot)\b)"
            r"|(?:\b(image|picture|photo|photograph|drawing|illustration|icon|snapshot)\s+of\b)",
            re.IGNORECASE,
        )
        self.re_edit = re.compile(
            r"\b(make\s+it|change\s+the|turn\s+it|modify|tweak|bluer|greener|darker|lighter|sharper)\b",
            re.IGNORECASE,
        )

    def route_and_execute(self, message: str, chat_context: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        chat_context = chat_context or {}
        if (
            chat_context.get("origin", "user_direct") != "user_direct"
            or bool(chat_context.get("tainted"))
            or bool(chat_context.get("retrieved_chunks"))
        ):
            return None
        clean = (message or "").strip()
        if not clean:
            return None

        low = clean.lower()
        ref_ids = list(chat_context.get("reference_asset_ids") or [])
        last_id = chat_context.get("last_image_asset_id")
        if last_id and last_id not in ref_ids:
            ref_ids.insert(0, last_id)

        if self.re_edit.search(clean) and ref_ids:
            job = self.engine.create_job(
                JobCreate(
                    type=JobType.EDIT,
                    params=JobParams(
                        instruction=clean,
                        reference_asset_ids=ref_ids,
                        chat_context_id=chat_context.get("session_id"),
                    ),
                    metadata={"source": "chat_router", "trigger": "edit"},
                )
            )
            return {"type": "chat_image_job", "job_id": job.id}

        explicit = low.startswith(("@image", "/image", "/logo", "image:", "sdxl:"))
        if not explicit and not self.re_generate.search(clean):
            return None

        tier = QualityTier.QUALITY if re.search(r"\b(quality|hd|high\s+res|high\s+quality|4k|detailed)\b", low) else QualityTier.FAST
        backend = "flux" if re.search(r"\bflux\b", low) else "sdxl"

        aspect = "1:1"
        if re.search(r"\b(16\s*:\s*9|widescreen|landscape|wide\s+banner)\b", low):
            aspect = "16:9"
        elif re.search(r"\b(9\s*:\s*16|vertical|portrait\s+format|wallpaper)\b", low):
            aspect = "9:16"
        elif re.search(r"\b4\s*:\s*3\b", low):
            aspect = "4:3"
        elif re.search(r"\b3\s*:\s*4\b", low):
            aspect = "3:4"

        prompt = re.sub(r"^(@image|/image|/logo|image:|sdxl:)\s*", "", clean, flags=re.IGNORECASE).strip()
        if not prompt:
            return {"type": "hint", "message": "Usage: `@image <prompt>` (add `16:9`, `quality`, or `sdxl` if desired)."}

        job = self.engine.create_job(
            JobCreate(
                type=JobType.GENERATE,
                params=JobParams(
                    prompt=prompt,
                    quality_tier=tier,
                    aspect_ratio=aspect,
                    backend=backend,
                    chat_context_id=chat_context.get("session_id"),
                ),
                metadata={"source": "chat_router", "trigger": "generate"},
            )
        )
        return {"type": "chat_image_job", "job_id": job.id}
