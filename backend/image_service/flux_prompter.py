"""FLUX.1 / Diffusion Intelligent Prompter Layer."""
from __future__ import annotations

import logging
import re
from typing import Optional

logger = logging.getLogger("FluxPrompter")


class FluxPrompter:
    OBSOLETE_TAGS = re.compile(
        r"\b(masterpiece|best\s+quality|high\s+quality|highly\s+detailed|8k|4k|hyperrealistic|photorealistic|"
        r"trending\s+on\s+artstation|unreal\s+engine|ultra\s+detailed|black\s+forest\s+labs)\b,?\s*",
        re.IGNORECASE,
    )

    def sanitize(self, prompt: str) -> str:
        clean = self.OBSOLETE_TAGS.sub("", prompt or "")
        clean = re.sub(r",\s*,+", ",", clean)
        return re.sub(r"\s+", " ", clean).strip().strip(",")

    def is_vague(self, prompt: str) -> bool:
        if not prompt or len(prompt.strip().split()) < 18:
            return True
        has_light = bool(re.search(r"\b(lighting|light|shadows|golden\s+hour|backlit|diffused|ambient|sunlight)\b", prompt, re.I))
        has_optics = bool(re.search(r"\b(\d+mm|f/\d|depth\s+of\s+field|lens|bokeh|focus|macro|close-up|wide\s+angle)\b", prompt, re.I))
        has_tex = bool(re.search(r"\b(texture|matte|metallic|surface|grain|reflections|fabric|details)\b", prompt, re.I))
        return (int(has_light) + int(has_optics) + int(has_tex)) < 2

    def enhance(self, prompt: str, is_logo: bool = False) -> str:
        raw = self.sanitize(prompt) or "a modern minimalist emblem"
        if not self.is_vague(raw):
            return raw

        llm_out = self._try_llm_enhance(raw, is_logo)
        if llm_out:
            return llm_out

        if is_logo:
            return (
                f"Minimalist vector-style brand mark of {raw}, centered on a clean matte off-white background, "
                "crisp geometric proportions, balanced negative space, flat studio lighting."
            )
        return (
            f"{raw}, natural diffused side lighting, rich tactile surface textures, "
            "captured on a 50mm f/1.8 lens with shallow depth of field and crisp detail."
        )

    def _try_llm_enhance(self, prompt: str, is_logo: bool) -> Optional[str]:
        try:
            from core.llm_client import LocalLLMClient

            client = LocalLLMClient(timeout_s=3.5)
            style_hint = "clean vector brand mark" if is_logo else "physically descriptive photography/illustration"
            res = client.chat(
                [
                    {
                        "role": "system",
                        "content": (
                            f"Rewrite the user's short image prompt into 1-2 vivid natural-language sentences ({style_hint}) "
                            "with lighting, material textures, and composition. No buzzword tag lists (no 8k/masterpiece). "
                            "Output ONLY the rewritten prompt."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=140,
            )
            text = (res.get("content") or "").strip().strip('"')
            return text if len(text.split()) >= 8 else None
        except Exception:
            return None


_prompter = FluxPrompter()


def get_flux_prompter() -> FluxPrompter:
    return _prompter
