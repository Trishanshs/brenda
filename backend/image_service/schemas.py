"""Pydantic schemas for Brenda Image Service jobs."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class JobType(str, Enum):
    GENERATE = "generate"
    EDIT = "edit"


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class QualityTier(str, Enum):
    FAST = "fast"
    QUALITY = "quality"


class JobParams(BaseModel):
    prompt: Optional[str] = None
    instruction: Optional[str] = None
    quality_tier: QualityTier = QualityTier.FAST
    aspect_ratio: str = "1:1"
    seed: Optional[int] = None
    backend: str = "sdxl"  # "sdxl" | "auto" | "flux"
    reference_asset_ids: List[str] = Field(default_factory=list)
    image_strength: float = 0.55
    chat_context_id: Optional[str] = None


class JobCreate(BaseModel):
    type: JobType = JobType.GENERATE
    params: JobParams = Field(default_factory=JobParams)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class JobResponse(BaseModel):
    id: str
    type: JobType
    status: JobStatus
    created_at: float
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    progress: int = 0
    step: Optional[str] = None
    params: JobParams
    results: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None
    provenance: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
