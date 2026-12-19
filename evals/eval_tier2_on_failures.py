"""Re-run failed questions from tier1 eval-100 using tier2 reasoner, and report recovery & speed cost."""
from __future__ import annotations

import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evals"))

os.environ.setdefault("BRENDA_EMBED_BACKEND", "nomic")
os.environ.setdefault("BRENDA_RERANK_BACKEND", "bge")

from eval_rag_suite import check_citation, is_refusal  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
from rag_corpus import build_eval_corpus  # noqa: E402
from runtime import build_runtime, reset_runtime  # noqa: E402


def main() -> None:
    t1_path = ROOT / "evals" / "results_20261216_rag" / "final_nomic_bge_tier1_eval100.json"
    t1_data = json.loads(t1_path.read_text())
    questions = {q["id"]: q for q in json.loads((ROOT / "evals" / "rag_eval_100.json").read_text())}
    failed_ids = [r["id"] for r in t1_data["records"] if not r["correct"]]
    print(f"Re-running {len(failed_ids)} tier1-failed questions with tier2 reasoner...", flush=True)

    corpus = build_eval_corpus()
    with tempfile.TemporaryDirectory() as td:
        rt = build_runtime(db_path=f"{td}/b.db", chroma_dir=f"{td}/ch", audit_db_path=f"{td}/a.db")
        reset_runtime(rt)
        client = TestClient(app)
        for fn, raw in corpus.items():
            r = client.post("/api/rag/upload", files={"file": (fn, raw, "application/octet-stream")})
            assert r.status_code == 200

        t2_records = {}
        t2_lats = []
        for qid in failed_ids:
            q = questions[qid]
            t0 = time.monotonic()
            cr = client.post(
                "/api/rag/answer",
                json={"query": q["question"], "limit": 5, "model_tier": "tier2"},
            )
            lat_ms = round((time.monotonic() - t0) * 1000.0, 2)
            t2_lats.append(lat_ms)
            reply = cr.json().get("answer", "") if cr.status_code == 200 else f"HTTP {cr.status_code}"
            if q["answerable"]:
                correct = any(kw.lower() in reply.lower() for kw in q["expected_keywords"]) and not is_refusal(reply)
                cited = check_citation(reply, q["expected_doc"]) if correct else False
                refused = False
            else:
                refused = is_refusal(reply)
                correct = refused
                cited = True
            t2_records[qid] = {
                "id": qid,
                "format": q["format"],
                "answerable": q["answerable"],
                "question": q["question"],
                "ground_truth": q["ground_truth"],
                "correct": correct,
                "citation_correct": cited if q["answerable"] else None,
                "refused": refused if not q["answerable"] else None,
                "latency_ms": lat_ms,
                "model_reply": reply,
            }
            print(f"[{qid}] tier2 correct={correct} lat={lat_ms}ms", flush=True)

    # Merge into combined eval-100 view
    merged = []
    for r in t1_data["records"]:
        if r["id"] in t2_records:
            nr = dict(r)
            t2r = t2_records[r["id"]]
            nr["tier1_reply"] = r["model_reply"]
            nr["tier1_latency_ms"] = r["latency_ms"]
            nr["model_reply"] = t2r["model_reply"]
            nr["correct"] = t2r["correct"]
            nr["citation_correct"] = t2r["citation_correct"]
            nr["refused"] = t2r["refused"]
            nr["latency_ms"] = t2r["latency_ms"]
            nr["escalated_to_tier2"] = True
            merged.append(nr)
        else:
            nr = dict(r)
            nr["escalated_to_tier2"] = False
            merged.append(nr)

    by_format = {}
    for fmt in ("pdf", "docx", "csv", "md", "none"):
        sub = [r for r in merged if r["format"] == fmt]
        lats = [r["latency_ms"] for r in sub]
        entry = {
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

    ans = [r for r in merged if r["answerable"]]
    unans = [r for r in merged if not r["answerable"]]
    recovered = sum(1 for r in t2_records.values() if r["correct"])
    summary = {
        "failed_retried": len(failed_ids),
        "tier2_recovered": recovered,
        "tier2_recovery_rate": round(recovered / max(1, len(failed_ids)), 4),
        "tier2_median_latency_ms": round(statistics.median(t2_lats), 2) if t2_lats else 0.0,
        "tier1_median_latency_ms": t1_data["summary"]["median_latency_ms"],
        "combined_recall_at_5": round(sum(1 for r in ans if r["recall_at_5"]) / len(ans), 4),
        "combined_answerable_correctness": round(sum(1 for r in ans if r["correct"]) / len(ans), 4),
        "combined_overall_correctness": round(sum(1 for r in merged if r["correct"]) / len(merged), 4),
        "combined_citation_correctness": round(sum(1 for r in ans if r["citation_correct"]) / len(ans), 4),
        "combined_refusal_accuracy": round(sum(1 for r in unans if r["refused"]) / len(unans), 4),
        "by_format": by_format,
        "remaining_failures": [
            {
                "id": r["id"],
                "format": r["format"],
                "question": r["question"],
                "ground_truth": r["ground_truth"],
                "recall_at_5": r["recall_at_5"],
                "used_sql": r["used_sql"],
                "model_reply": r["model_reply"],
            }
            for r in merged
            if not r["correct"]
        ],
    }
    out = ROOT / "evals" / "results_20261216_rag" / "final_tier2_recovery_eval100.json"
    out.write_text(json.dumps({"summary": summary, "records": merged}, indent=2))
    print("COMBINED SUMMARY:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
