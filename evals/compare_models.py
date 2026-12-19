"""Compare 3 embedders (nomic, qwen3, gemma2) x 2 rerankers (bge, qwen3) on dev-50."""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

import psutil

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evals"))


def eval_one(embed: str, rerank: str) -> Dict[str, Any]:
    os.environ["BRENDA_EMBED_BACKEND"] = embed
    os.environ["BRENDA_RERANK_BACKEND"] = rerank

    from fastapi.testclient import TestClient
    from main import app
    from rag_corpus import build_eval_corpus
    from runtime import build_runtime, reset_runtime

    questions = json.loads((ROOT / "evals" / "rag_dev_50.json").read_text())
    corpus = build_eval_corpus()

    with tempfile.TemporaryDirectory() as td:
        rt = build_runtime(db_path=f"{td}/b.db", chroma_dir=f"{td}/ch", audit_db_path=f"{td}/a.db")
        reset_runtime(rt)
        client = TestClient(app)

        t0 = time.monotonic()
        for fn, raw in corpus.items():
            r = client.post("/api/rag/upload", files={"file": (fn, raw, "application/octet-stream")})
            assert r.status_code == 200
        reindex_ms = round((time.monotonic() - t0) * 1000.0, 2)

        ans_hits = 0
        ans_total = 0
        mrr_sum = 0.0
        lats: List[float] = []
        for q in questions:
            qt0 = time.monotonic()
            sr = client.post("/api/rag/search", json={"query": q["question"], "limit": 5})
            data = sr.json()
            lats.append((time.monotonic() - qt0) * 1000.0)
            hits = data.get("hits", [])
            sql_res = data.get("sql_result")

            if q["answerable"]:
                ans_total += 1
                if sql_res and q.get("expected_doc") in (sql_res.get("source_doc") or ""):
                    if any(kw.lower() in json.dumps(sql_res).lower() for kw in q["expected_keywords"]):
                        ans_hits += 1
                        mrr_sum += 1.0
                        continue
                found_rank = None
                for rank, h in enumerate(hits, 1):
                    if q["expected_doc"] in (h.get("title") or "") and any(
                        kw.lower() in (h.get("content") or "").lower() for kw in q["expected_keywords"]
                    ):
                        found_rank = rank
                        break
                if found_rank is not None:
                    ans_hits += 1
                    mrr_sum += 1.0 / found_rank

        rss_mb = round(psutil.Process().memory_info().rss / (1024 * 1024), 1)
        return {
            "embed": embed,
            "rerank": rerank,
            "recall_at_5": round(ans_hits / max(1, ans_total), 4),
            "mrr_at_5": round(mrr_sum / max(1, ans_total), 4),
            "reindex_ms": reindex_ms,
            "median_search_ms": round(statistics.median(lats), 2),
            "python_rss_mb": rss_mb,
        }


def main() -> None:
    if len(sys.argv) == 3:
        print(json.dumps(eval_one(sys.argv[1], sys.argv[2])))
        return

    combos = [
        ("nomic", "bge"),
        ("nomic", "qwen3"),
        ("qwen3", "bge"),
        ("qwen3", "qwen3"),
        ("gemma2", "bge"),
        ("gemma2", "qwen3"),
    ]
    results = []
    for emb, rer in combos:
        p = subprocess.run(
            [sys.executable, __file__, emb, rer],
            capture_output=True,
            text=True,
            check=True,
        )
        line = p.stdout.strip().splitlines()[-1]
        row = json.loads(line)
        results.append(row)
        print(row, flush=True)

    out = ROOT / "evals" / "results_20261216_rag" / "model_comparison.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
