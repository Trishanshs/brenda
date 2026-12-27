"""
Tier 3: Local Persistent Vector Store Adapter (ChromaDB Cosine + Nomic Embed / Local Fallback).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
import urllib.request
from typing import Any, Dict, List, Optional


def _l2_normalize(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 0:
        return vec
    return [round(v / norm, 6) for v in vec]


def _local_hash_embedding(text: str, dim: int = 768) -> List[float]:
    """Deterministic zero-dependency 768-dim unit vector for offline/test environments."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dim
        sign = 1.0 if (digest[2] & 1) == 0 else -1.0
        vec[idx] += sign
    return _l2_normalize(vec)


class _Qwen3EmbeddingsAdapter:
    """Lazy-loaded Qwen/Qwen3-Embedding-0.6B on MPS/CPU (Apache-2.0)."""

    _model = None
    _tok = None
    _device = None

    @classmethod
    def _ensure_model(cls) -> None:
        if cls._model is not None:
            return
        import torch
        from transformers import AutoModel, AutoTokenizer

        cls._device = "mps" if torch.backends.mps.is_available() else "cpu"
        cls._tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-Embedding-0.6B", padding_side="left")
        dtype = torch.float16 if cls._device == "mps" else torch.float32
        cls._model = AutoModel.from_pretrained("Qwen/Qwen3-Embedding-0.6B", torch_dtype=dtype).to(cls._device).eval()

    def is_reachable(self) -> bool:
        from urllib.parse import urlparse
        import socket

        parsed = urlparse(self.endpoint)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            return False

    def embed(self, texts: List[str], *, is_query: bool = False) -> List[List[float]]:
        if not texts:
            return []
        import torch

        self._ensure_model()
        if is_query:
            formatted = [
                f"Instruct: Given a search query, retrieve relevant passages that answer the query\nQuery: {t.strip()}"
                for t in texts
            ]
        else:
            formatted = [t.strip() for t in texts]

        all_vecs: List[List[float]] = []
        with torch.no_grad():
            for i in range(0, len(formatted), 16):
                batch = formatted[i : i + 16]
                inp = self._tok(batch, padding=True, truncation=True, max_length=512, return_tensors="pt").to(self._device)
                out = self._model(**inp)
                # Left-padded last token is always index -1 per Qwen3-Embedding spec
                vecs = out.last_hidden_state[:, -1, :]
                vecs = torch.nn.functional.normalize(vecs.float(), p=2, dim=1)
                all_vecs.extend(vecs.cpu().tolist())
        return all_vecs


class _LlamaServerEmbeddingsAdapter:
    """
    Calls local llama-server /v1/embeddings when online (with task prefixes and
    L2 normalization) and caches offline state briefly to avoid latency spikes.
    """

    def __init__(self, endpoint: Optional[str] = None, backend: str = "nomic") -> None:
        default_url = "http://127.0.0.1:8184/v1/embeddings" if backend == "gemma2" else "http://127.0.0.1:8183/v1/embeddings"
        self.backend = backend
        self.endpoint = endpoint or os.environ.get("BRENDA_EMBED_URL") or default_url
        self._last_fail_ts = 0.0
        self._cooldown_s = 30.0

    def is_reachable(self) -> bool:
        from urllib.parse import urlparse
        import socket

        parsed = urlparse(self.endpoint)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            return False

    def embed(self, texts: List[str], *, is_query: bool = False) -> List[List[float]]:
        if not texts:
            return []
        if self.backend == "nomic":
            prefix = "search_query: " if is_query else "search_document: "
            prefixed = [f"{prefix}{t.strip()}" for t in texts]
        elif self.backend == "gemma2":
            prefix = "task: search result | query: " if is_query else "title: none | text: "
            prefixed = [f"{prefix}{t.strip()}" for t in texts]
        else:
            prefixed = [t.strip() for t in texts]

        if time.time() - self._last_fail_ts < self._cooldown_s:
            return [_local_hash_embedding(t) for t in texts]

        try:
            all_vecs: List[List[float]] = []
            for i in range(0, len(prefixed), 16):
                batch = [t[:2048] for t in prefixed[i:i + 16]]
                payload = json.dumps({"input": batch, "model": self.backend}).encode("utf-8")
                req = urllib.request.Request(
                    self.endpoint,
                    data=payload,
                    headers={"Content-Type": "application/json"},
                )
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open(req, timeout=5.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                rows = data.get("data")
                if not isinstance(rows, list):
                    raise RuntimeError("Invalid embeddings payload")
                all_vecs.extend(_l2_normalize(r["embedding"]) for r in rows)
            return all_vecs
        except Exception as e:
            self._last_fail_ts = time.time()
            import logging

            logging.getLogger(__name__).warning(
                f"Semantic search is degraded; using keyword fallback ({self.endpoint} failed: {e})"
            )
            return [_local_hash_embedding(t) for t in texts]


class _HashEmbeddingsAdapter:
    def is_reachable(self) -> bool:
        from urllib.parse import urlparse
        import socket

        parsed = urlparse(self.endpoint)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            return False

    def embed(self, texts: List[str], *, is_query: bool = False) -> List[List[float]]:
        return [_local_hash_embedding(t) for t in texts]


class _Gemma2OnnxEmbeddingsAdapter:
    """Lazy-loaded google/embeddinggemma-2 ONNX FP16 via onnxruntime (Apache-2.0)."""

    _sess = None
    _tok = None

    @classmethod
    def _ensure_model(cls) -> None:
        if cls._sess is not None:
            return
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        tok_path = hf_hub_download("onnx-community/embeddinggemma-2-ONNX", "tokenizer.json", local_files_only=True)
        model_path = hf_hub_download("onnx-community/embeddinggemma-2-ONNX", "onnx/model_fp16.onnx", local_files_only=True)
        hf_hub_download("onnx-community/embeddinggemma-2-ONNX", "onnx/model_fp16.onnx_data", local_files_only=True)
        cls._tok = Tokenizer.from_file(tok_path)
        cls._tok.enable_padding(pad_id=0, pad_token="<pad>")
        cls._tok.enable_truncation(max_length=512)
        cls._sess = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])

    def is_reachable(self) -> bool:
        from urllib.parse import urlparse
        import socket

        parsed = urlparse(self.endpoint)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            return False

    def embed(self, texts: List[str], *, is_query: bool = False) -> List[List[float]]:
        if not texts:
            return []
        import numpy as np

        self._ensure_model()
        prefix = "task: search result | query: " if is_query else "title: none | text: "
        formatted = [f"{prefix}{t.strip()}" for t in texts]
        empty_mod = np.zeros((0, 512), dtype=np.float32)

        all_vecs: List[List[float]] = []
        for i in range(0, len(formatted), 16):
            batch = formatted[i : i + 16]
            encs = self._tok.encode_batch(batch)
            input_ids = np.array([e.ids for e in encs], dtype=np.int64)
            attn_mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
            outputs = self._sess.run(
                ["sentence_embedding"],
                {
                    "input_ids": input_ids,
                    "attention_mask": attn_mask,
                    "image_features": empty_mod,
                    "video_features": empty_mod,
                    "audio_features": empty_mod,
                },
            )
            embs = outputs[0]
            norms = np.linalg.norm(embs, axis=1, keepdims=True)
            norms = np.where(norms > 0, norms, 1.0)
            embs = embs / norms
            all_vecs.extend(embs.tolist())
        return all_vecs


def _make_embedder(backend: str) -> Any:
    b = (backend or "nomic").lower().strip()
    if b == "qwen3":
        return _Qwen3EmbeddingsAdapter()
    if b == "gemma2":
        return _Gemma2OnnxEmbeddingsAdapter()
    if b == "hash":
        return _HashEmbeddingsAdapter()
    return _LlamaServerEmbeddingsAdapter(backend="nomic")


class VectorStore:
    """ChromaDB persistent cosine vector store adapter with graceful in-memory fallback."""

    def __init__(self, persist_dir: Optional[str] = None, collection_name: Optional[str] = None) -> None:
        from core.app_paths import get_data_dir

        default_dir = str(get_data_dir() / "chroma")
        self.persist_dir = persist_dir or os.environ.get("BRENDA_CHROMA_DIR") or default_dir
        self.embed_backend = os.environ.get("BRENDA_EMBED_BACKEND", "nomic").lower().strip()
        self.collection_name = collection_name or f"brenda_brain_v2_{self.embed_backend}"
        self._memory_docs: Dict[str, Dict[str, Any]] = {}
        self._collection = None
        self._embedder = _make_embedder(self.embed_backend)
        self.degraded = False
        self.degraded_reason: Optional[str] = None

        try:
            import chromadb

            os.makedirs(self.persist_dir, exist_ok=True)
            client = chromadb.PersistentClient(path=self.persist_dir)
            self._collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception:
            self._collection = None

    def describe_embedder(self) -> Dict[str, Any]:
        """Return configured vs actually reachable embedding model/backend."""
        configured = "nomic-embed-text-v1.5" if self.embed_backend == "nomic" else self.embed_backend
        if isinstance(self._embedder, _LlamaServerEmbeddingsAdapter):
            reachable = self._embedder.is_reachable()
            actual = configured if reachable else "local_hash_embedding (fallback: endpoint unreachable)"
            return {
                "configured": configured,
                "actual": actual,
                "endpoint": self._embedder.endpoint,
                "reachable": reachable,
                "fallback": not reachable,
            }
        return {
            "configured": configured,
            "actual": configured,
            "endpoint": None,
            "reachable": True,
            "fallback": False,
        }

    def self_test(self) -> Dict[str, Any]:
        """Embed a test sentence at startup and verify vector dimension."""
        info = self.describe_embedder()
        if info.get("fallback"):
            self.degraded = True
            self.degraded_reason = "Semantic search is degraded; using keyword fallback"
            return {"ok": False, "dim": 0, "degraded": True, "reason": self.degraded_reason}
        vecs = self._embedder.embed(["Brenda semantic search self-test."], is_query=False)
        dim = len(vecs[0]) if vecs else 0
        ok = bool(vecs and dim == 768 and sum(abs(v) for v in vecs[0]) > 0)
        if not ok or (isinstance(self._embedder, _LlamaServerEmbeddingsAdapter) and self._embedder._last_fail_ts > 0):
            self.degraded = True
            self.degraded_reason = "Semantic search is degraded; using keyword fallback"
            return {"ok": False, "dim": dim, "degraded": True, "reason": self.degraded_reason}
        self.degraded = False
        self.degraded_reason = None
        return {"ok": True, "dim": dim, "degraded": False, "reason": None}

    def upsert_chunks(self, doc_id: str, chunks: List[Dict[str, Any]]) -> int:
        if not chunks:
            return 0
        ids = [c["id"] for c in chunks]
        docs = [c.get("child_text") or c["content"] for c in chunks]
        metas = [
            {
                "doc_id": doc_id,
                "title": c.get("title", ""),
                "parent_id": c.get("parent_id", ""),
                "section_header": c.get("section_header", ""),
                "page_num": int(c.get("page_num") or 1),
                "row_range": c.get("row_range") or "",
            }
            for c in chunks
        ]
        embs = self._embedder.embed(docs, is_query=False)

        if self._collection is not None:
            self._collection.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=embs)
        else:
            for cid, doc, meta, emb in zip(ids, docs, metas, embs):
                self._memory_docs[cid] = {"id": cid, "content": doc, "metadata": meta, "embedding": emb}
        return len(chunks)

    def delete_document(self, doc_id: str) -> None:
        if self._collection is not None:
            try:
                self._collection.delete(where={"doc_id": doc_id})
            except Exception:
                pass
        else:
            to_del = [k for k, v in self._memory_docs.items() if v["metadata"].get("doc_id") == doc_id]
            for k in to_del:
                del self._memory_docs[k]

    def query(self, query_text: str, limit: int = 8) -> List[Dict[str, Any]]:
        q_emb = self._embedder.embed([query_text], is_query=True)[0]
        if self._collection is not None:
            count = self._collection.count()
            if count == 0:
                return []
            n_res = min(max(1, limit), count)
            res = self._collection.query(query_embeddings=[q_emb], n_results=n_res)
            ids = (res.get("ids") or [[]])[0]
            docs = (res.get("documents") or [[]])[0]
            metas = (res.get("metadatas") or [[]])[0]
            dists = (res.get("distances") or [[]])[0]
            out = []
            for cid, content, meta, dist in zip(ids, docs, metas, dists):
                m = meta or {}
                sim = max(0.0, 1.0 - float(dist or 0.0))
                out.append({
                    "chunk_id": cid,
                    "doc_id": m.get("doc_id", ""),
                    "title": m.get("title", ""),
                    "parent_id": m.get("parent_id", ""),
                    "section_header": m.get("section_header", ""),
                    "page_num": m.get("page_num", 1),
                    "row_range": m.get("row_range", ""),
                    "content": content,
                    "child_text": content,
                    "dense_score": round(sim, 4),
                    "score": round(sim, 4),
                })
            return out

        scored = []
        for item in self._memory_docs.values():
            dot = sum(a * b for a, b in zip(q_emb, item["embedding"]))
            scored.append((dot, item))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {
                "chunk_id": it["id"],
                "doc_id": it["metadata"].get("doc_id", ""),
                "title": it["metadata"].get("title", ""),
                "parent_id": it["metadata"].get("parent_id", ""),
                "section_header": it["metadata"].get("section_header", ""),
                "page_num": it["metadata"].get("page_num", 1),
                "row_range": it["metadata"].get("row_range", ""),
                "content": it["content"],
                "child_text": it["content"],
                "dense_score": round(float(score), 4),
                "score": round(float(score), 4),
            }
            for score, it in scored[:limit]
        ]
