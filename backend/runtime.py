"""
Tier 2 Application Container — wires Tier 3 repositories and Tier 2 services.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict

from core.dag_executor import DAGExecutor
from core.first_run_seed import seed_first_run_workspace
from core.hardware_profiler import HardwareProfiler
from core.llm_client import LocalLLMClient
from core.model_manager import ModelManager, ReasonerProcessManager
from core.rag_service import BrainRAGService
from security.confirm_store import ConfirmStore
from storage.audit_db import AuditLogRepository
from storage.sovereign_db import SovereignDB
from storage.vector_store import VectorStore


@dataclass
class BrendaRuntime:
    db: SovereignDB
    vector_store: VectorStore
    audit_repo: AuditLogRepository
    rag: BrainRAGService
    confirm_store: ConfirmStore
    llm: LocalLLMClient
    reasoner_llm: LocalLLMClient
    coder_llm: LocalLLMClient
    dag: DAGExecutor
    hardware_profile: Dict[str, Any]
    model_manager: ModelManager
    reasoner_manager: ReasonerProcessManager | None = None


def build_runtime(
    db_path: str | None = None,
    chroma_dir: str | None = None,
    audit_db_path: str | None = None,
) -> BrendaRuntime:
    if db_path is None and chroma_dir is None and audit_db_path is None and not os.environ.get("BRENDA_DATA_DIR"):
        from core.app_paths import migrate_legacy_data

        migrate_legacy_data()
    db = SovereignDB(db_path=db_path)
    vs = VectorStore(persist_dir=chroma_dir)
    audit_repo = AuditLogRepository(db_path=audit_db_path)
    saved_llm = db.get_setting("llm", {}) or {}
    llm = LocalLLMClient(base_url=saved_llm.get("base_url"), model=saved_llm.get("model"))

    def _rag_llm(prompt: str) -> str:
        res = llm.chat([{"role": "user", "content": prompt}], temperature=0.0, max_tokens=200)
        return res.get("content") or ""

    rag = BrainRAGService(db=db, vector_store=vs, llm_fn=_rag_llm)
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        import hashlib

        _h = hashlib.sha256()
        for _rel in ("core/rag_service.py", "core/brain_rag_engine.py", "storage/vector_store.py"):
            _p = os.path.join(os.path.dirname(__file__), _rel)
            if os.path.exists(_p):
                _h.update(open(_p, "rb").read())
        code_hash = _h.hexdigest()[:12]
        emb_info = vs.describe_embedder()
        emb_test = vs.self_test()
        rerank_info = rag.reranker.verify_loaded()
        print(
            f"[RAG Startup] code_hash={code_hash} | Embedder: configured={emb_info['configured']}, actual={emb_info['actual']}, "
            f"self_test_dim={emb_test['dim']}, degraded={emb_test['degraded']} | "
            f"Reranker: configured={rerank_info['configured']}, actual={rerank_info['actual']}",
            flush=True,
        )
        if emb_test.get("degraded"):
            print(f"VISIBLE WARNING: {emb_test.get('reason')} ({emb_info.get('endpoint')})", flush=True)
    cstore = ConfirmStore()

    hardware_profile = HardwareProfiler.scan(db=db)
    model_manager = ModelManager(profile=hardware_profile, db=db)
    reasoner_manager = ReasonerProcessManager(
        model_manager,
        idle_timeout_s=float(os.environ.get("BRENDA_REASONER_IDLE_S", "60")),
        cache_ram=0,
    )
    reasoner_llm = LocalLLMClient(
        base_url=os.environ.get("BRENDA_REASONER_URL") or "http://127.0.0.1:8181/v1",
        model=os.environ.get("BRENDA_REASONER_MODEL") or "reasoner.gguf",
        timeout_s=120.0,
        lifecycle_manager=reasoner_manager,
    )
    coder_llm = LocalLLMClient(
        base_url=os.environ.get("BRENDA_CODER_URL") or saved_llm.get("base_url"),
        model=os.environ.get("BRENDA_CODER_MODEL") or "coder.gguf",
        timeout_s=300.0,
    )

    def _dag_llm(prompt: str) -> str:
        res = reasoner_llm.chat([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=1024)
        return res.get("content") or ""

    def _dag_llm_tiered(
        prompt: str,
        *,
        model_tier: str = "reasoner",
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> str:
        tier = (model_tier or "reasoner").strip().lower()
        if tier in ("router", "fast", "tier1"):
            client = llm
        elif tier in ("coder", "tier3"):
            client = coder_llm
        else:
            client = reasoner_llm
        kwargs: Dict[str, Any] = {"temperature": 0.1 if json_mode else 0.2, "max_tokens": max_tokens}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            res = client.chat([{"role": "user", "content": prompt}], **kwargs)
        except Exception:
            if json_mode:
                # Some llama-server builds reject {"type": "json_object"} without schema
                kwargs.pop("response_format", None)
                res = client.chat([{"role": "user", "content": prompt}], **kwargs)
            else:
                raise
        return res.get("content") or ""

    dag = DAGExecutor(db=db, rag_search_fn=rag.hybrid_search, llm_fn=_dag_llm, llm_tiered_fn=_dag_llm_tiered)

    rt = BrendaRuntime(
        db=db,
        vector_store=vs,
        audit_repo=audit_repo,
        rag=rag,
        confirm_store=cstore,
        llm=llm,
        reasoner_llm=reasoner_llm,
        coder_llm=coder_llm,
        dag=dag,
        hardware_profile=hardware_profile,
        model_manager=model_manager,
        reasoner_manager=reasoner_manager,
    )
    seed_first_run_workspace(rt)
    return rt


_RUNTIME: BrendaRuntime | None = None


def get_runtime() -> BrendaRuntime:
    global _RUNTIME
    if _RUNTIME is None:
        _RUNTIME = build_runtime()
    return _RUNTIME


def reset_runtime(rt: BrendaRuntime) -> None:
    global _RUNTIME
    _RUNTIME = rt
