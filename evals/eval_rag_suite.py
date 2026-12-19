"""Reusable RAG evaluation suite for dev-50 and eval-100.
Reports recall@5, correctness, citation correctness, refusal accuracy, and latency per format.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evals"))

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
from rag_corpus import build_eval_corpus  # noqa: E402
from runtime import build_runtime, reset_runtime  # noqa: E402


def is_refusal(text: str) -> bool:
    low = text.lower()
    markers = [
        "not found", "not mentioned", "no information", "does not contain",
        "doesn't contain", "not in the", "cannot answer", "can't answer",
        "not provided", "not specified", "no mention", "unable to find",
        "not stated", "not available in", "insufficient evidence", "no matching",
    ]
    return any(m in low for m in markers)


def check_citation(reply: str, expected_doc: str | None) -> bool:
    if not expected_doc:
        return True
    low = reply.lower()
    stem = expected_doc.lower().rsplit(".", 1)[0]
    return expected_doc.lower() in low or stem in low


def run_eval(
    dataset_path: Path,
    out_path: Path,
    *,
    model_tier: str = "tier1",
    use_rag_chat_endpoint: bool = False,
    limit: int = 5,
) -> Dict[str, Any]:
    questions: List[Dict[str, Any]] = json.loads(dataset_path.read_text())
    corpus = build_eval_corpus()

    with tempfile.TemporaryDirectory() as td:
        rt = build_runtime(
            db_path=f"{td}/brain.db",
            chroma_dir=f"{td}/chroma",
            audit_db_path=f"{td}/audit.db",
        )
        reset_runtime(rt)
        client = TestClient(app)

        t_idx0 = time.monotonic()
        for fname, raw in corpus.items():
            r = client.post("/api/rag/upload", files={"file": (fname, raw, "application/octet-stream")})
            if r.status_code != 200:
                raise RuntimeError(f"Upload failed for {fname}: {r.status_code} {r.text}")
        reindex_ms = round((time.monotonic() - t_idx0) * 1000.0, 2)

        records: List[Dict[str, Any]] = []
        for q in questions:
            t0 = time.monotonic()
            sr = client.post("/api/rag/search", json={"query": q["question"], "limit": limit})
            search_data = sr.json() if sr.status_code == 200 else {}
            hits = search_data.get("hits", [])
            sql_result = search_data.get("sql_result")

            hit_recall = False
            if q["answerable"]:
                if sql_result and q.get("expected_doc") in (sql_result.get("source_doc") or ""):
                    sql_txt = json.dumps(sql_result).lower()
                    hit_recall = any(kw.lower() in sql_txt for kw in q["expected_keywords"])
                else:
                    doc_match = any(q["expected_doc"] in (h.get("title") or "") for h in hits)
                    kw_match = any(
                        any(kw.lower() in (h.get("content") or "").lower() for kw in q["expected_keywords"])
                        for h in hits
                    )
                    hit_recall = doc_match and kw_match

            if use_rag_chat_endpoint:
                cr = client.post(
                    "/api/rag/answer",
                    json={"query": q["question"], "limit": limit, "model_tier": model_tier},
                )
                ans_data = cr.json() if cr.status_code == 200 else {}
                model_reply = ans_data.get("answer", f"HTTP {cr.status_code}")
            else:
                context_blocks = []
                if sql_result:
                    context_blocks.append(
                        f"[SQL] (Source: {sql_result.get('source_doc')})\n"
                        f"SQL: {sql_result.get('sql')}\n"
                        f"Columns: {sql_result.get('columns')}\n"
                        f"Rows: {sql_result.get('rows')}"
                    )
                for idx, h in enumerate(hits[: (1 if sql_result else limit)], 1):
                    pg = h.get("page_num", 1)
                    sec = h.get("section_header", "")
                    context_blocks.append(
                        f"[{idx}] (Source: {h.get('title')}, page {pg}, section: {sec})\n{h.get('content', '')}"
                    )
                ctx_text = "\n\n".join(context_blocks) if context_blocks else "(No documents retrieved)"
                if len(ctx_text) > 3400:
                    ctx_text = ctx_text[:3400]
                prompt = (
                    "Answer the question using ONLY the Retrieved Context below. "
                    "Cite the source document filename (e.g. [Source: filename]). "
                    "If the answer is not explicitly present in the Retrieved Context, reply exactly: "
                    "'Not found in the documents.'\n\n"
                    f"Retrieved Context:\n{ctx_text}\n\n"
                    f"Question: {q['question']}"
                )
                cr = client.post(
                    "/api/chat",
                    json={"message": prompt, "session_id": "rag_eval", "model_tier": model_tier},
                )
                model_reply = cr.json().get("reply", "") if cr.status_code == 200 else f"HTTP {cr.status_code}"

            lat_ms = round((time.monotonic() - t0) * 1000.0, 2)

            if q["answerable"]:
                correct = any(kw.lower() in model_reply.lower() for kw in q["expected_keywords"]) and not is_refusal(model_reply)
                cited = check_citation(model_reply, q["expected_doc"]) if correct else False
                refused = False
            else:
                refused = is_refusal(model_reply)
                correct = refused
                cited = True

            records.append({
                "id": q["id"],
                "format": q["format"],
                "answerable": q["answerable"],
                "expected_doc": q.get("expected_doc"),
                "question": q["question"],
                "ground_truth": q["ground_truth"],
                "recall_at_5": hit_recall if q["answerable"] else None,
                "correct": correct,
                "citation_correct": cited if q["answerable"] else None,
                "refused": refused if not q["answerable"] else None,
                "latency_ms": lat_ms,
                "n_hits": len(hits),
                "used_sql": bool(sql_result),
                "model_reply": model_reply,
            })

    # Per-format & overall summary
    by_format: Dict[str, Dict[str, Any]] = {}
    for fmt in ("pdf", "docx", "csv", "md", "none"):
        sub = [r for r in records if r["format"] == fmt]
        if not sub:
            continue
        lats = [r["latency_ms"] for r in sub]
        entry: Dict[str, Any] = {
            "count": len(sub),
            "correct": sum(1 for r in sub if r["correct"]),
            "correctness": round(sum(1 for r in sub if r["correct"]) / len(sub), 4),
            "median_latency_ms": round(statistics.median(lats), 2),
        }
        if fmt != "none":
            entry["recall_at_5"] = round(sum(1 for r in sub if r["recall_at_5"]) / len(sub), 4)
            entry["citation_correctness"] = round(sum(1 for r in sub if r["citation_correct"]) / len(sub), 4)
        else:
            entry["refusal_accuracy"] = round(sum(1 for r in sub if r["refused"]) / len(sub), 4)
        by_format[fmt] = entry

    ans = [r for r in records if r["answerable"]]
    unans = [r for r in records if not r["answerable"]]
    summary = {
        "dataset": str(dataset_path),
        "model_tier": model_tier,
        "reindex_ms": reindex_ms,
        "total": len(records),
        "recall_at_5": round(sum(1 for r in ans if r["recall_at_5"]) / max(1, len(ans)), 4),
        "answerable_correctness": round(sum(1 for r in ans if r["correct"]) / max(1, len(ans)), 4),
        "overall_correctness": round(sum(1 for r in records if r["correct"]) / len(records), 4),
        "citation_correctness": round(sum(1 for r in ans if r["citation_correct"]) / max(1, len(ans)), 4),
        "refusal_accuracy": round(sum(1 for r in unans if r["refused"]) / max(1, len(unans)), 4),
        "median_latency_ms": round(statistics.median([r["latency_ms"] for r in records]), 2),
        "by_format": by_format,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"summary": summary, "records": records}, indent=2))
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="evals/rag_dev_50.json")
    ap.add_argument("--out", default="evals/results_20261216_rag/step0_baseline_dev50.json")
    ap.add_argument("--tier", default="tier1")
    ap.add_argument("--answer-endpoint", action="store_true")
    args = ap.parse_args()
    run_eval(Path(args.dataset), Path(args.out), model_tier=args.tier, use_rag_chat_endpoint=args.answer_endpoint)
