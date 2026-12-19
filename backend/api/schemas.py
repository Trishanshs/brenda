"""
Tier 2 Strict Pydantic v2 Request/Response Schemas.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ── Brain (RAG) ──────────────────────────────────────────────────────────────

class IngestDocRequest(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    source: str = "manual"


class SearchRagRequest(StrictModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=6, ge=1, le=30)


class AnswerRagRequest(StrictModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=5, ge=1, le=20)
    model_tier: str = Field(default="tier2")
    session_id: str = Field(default="default")


# ── Draft ────────────────────────────────────────────────────────────────────

class CreateDraftRequest(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = ""
    tags: List[str] = Field(default_factory=list)


class UpdateDraftRequest(StrictModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    content: Optional[str] = None


class ProposeWriteRequest(StrictModel):
    tool_name: str = Field(min_length=1)
    args: Dict[str, Any]
    origin: str = "user_direct"
    retrieved_chunks: List[str] = Field(default_factory=list)
    source_labels: List[str] = Field(default_factory=list)
    session_id: str = "default"


class ConfirmWriteRequest(StrictModel):
    approved_by: str = "user"
    expected_tool_name: Optional[str] = None
    expected_resolved_args: Optional[Dict[str, Any]] = None
    expected_destination: Optional[str] = None
    expected_action_hash: Optional[str] = None


# ── Ledger ───────────────────────────────────────────────────────────────────

class CreateTableRequest(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    columns: List[str] = Field(min_length=1, max_length=50)


class AddRowRequest(StrictModel):
    values: Dict[str, Any]


class UpdateRowRequest(StrictModel):
    updates: Dict[str, Any]


class ReadOnlySQLRequest(StrictModel):
    sql: str = Field(min_length=1, max_length=2000)
    row_cap: int = Field(default=100, ge=1, le=100)


# ── DAG Engine ───────────────────────────────────────────────────────────────

class SaveWorkflowRequest(StrictModel):
    id: Optional[str] = None
    name: str = Field(min_length=1, max_length=150)
    description: str = ""
    graph: Dict[str, Any]


class ExecuteDAGRequest(StrictModel):
    workflow_id: Optional[str] = None
    graph: Optional[Dict[str, Any]] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    run_id: Optional[str] = None
    resume_from_node: Optional[str] = None
    in_flight_resolution: Optional[str] = None


class GenerateDAGRequest(StrictModel):
    prompt: str = Field(min_length=3, max_length=2000)


# ── MCP & Settings ───────────────────────────────────────────────────────────

class RegisterMCPServerRequest(StrictModel):
    id: Optional[str] = None
    name: str = Field(min_length=1, max_length=100)
    transport: str = "streamable_http"
    url: str = ""
    command: str = ""
    args: List[str] = Field(default_factory=list)
    trusted: bool = False


class UpdateSettingsRequest(StrictModel):
    llm_base_url: str = Field(min_length=1)
    llm_model: str = Field(min_length=1)


# ── API Keys ─────────────────────────────────────────────────────────────────

class GenerateApiKeyRequest(StrictModel):
    name: str = Field(min_length=1, max_length=100)
