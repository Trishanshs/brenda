#!/usr/bin/env python3
"""Test 4: RAG Benchmark (32 questions across PDF, DOCX, CSV, Markdown + 5 unanswerable).
Ground-truth answers are defined before running. Reports recall@5, answer correctness, and made-up answers.
"""
from __future__ import annotations

import io
import json
import time
from pathlib import Path
from typing import Any, Dict, List

import docx
import httpx
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

BASE_URL = "http://127.0.0.1:18765"
OUT_PATH = Path("evals/results_20261215/raw/rag_32.json")


def build_test_files() -> Dict[str, bytes]:
    # 1. PDF (3 pages)
    pdf_buf = io.BytesIO()
    c = canvas.Canvas(pdf_buf, pagesize=letter)
    pages_txt = [
        [
            "Aurora Telemetry Engine Specification v2.4",
            "1. Ingestion Pipeline",
            "Aurora ingests OpenTelemetry spans over gRPC on port 4317 and HTTP/protobuf on port 4318.",
            "The ring buffer capacity is 65536 events per worker shard, with a flush interval of 250 milliseconds.",
            "Primary storage uses Zstandard level 3 compression on NVMe SSDs.",
        ],
        [
            "2. Retention and Compaction",
            "Hot tier traces are retained for 14 days before moving to cold object storage in S3-compatible buckets.",
            "Compaction runs every 6 hours and targets 512 MB segment files.",
            "The maximum allowed query fan-out across shards is 32 concurrent workers.",
        ],
        [
            "3. Security and Quotas",
            "API keys expire automatically after 90 days and require TLS 1.3 for all external collectors.",
            "Each tenant is capped at 12000 spans per second under the Standard tier.",
            "On-call escalation for Aurora pages the Platform Reliability team via PagerDuty policy PD-AURORA-9.",
        ],
    ]
    for lines in pages_txt:
        y = 750
        for ln in lines:
            c.drawString(72, y, ln)
            y -= 16
        c.showPage()
    c.save()
    pdf_bytes = pdf_buf.getvalue()

    # 2. DOCX
    d = docx.Document()
    d.add_heading("Northstar Corp Remote & Expense Policy (2026)", level=1)
    d.add_paragraph("Full-time employees receive an annual home-office stipend of $1,250 USD, reimbursed within 14 business days.")
    d.add_paragraph("Core collaboration hours are 10:00 to 15:00 UTC, Tuesday through Thursday.")
    d.add_heading("Travel & Meal Limits", level=2)
    d.add_paragraph("Domestic meal reimbursement is capped at $75 per day; international meals are capped at $110 per day.")
    d.add_paragraph("Flights over 6 hours qualify for Premium Economy with VP approval.")
    t = d.add_table(rows=4, cols=3)
    rows_data = [
        ("Role", "PTO Days", "Equipment Refresh"),
        ("Engineer", "22", "Every 36 months"),
        ("Manager", "25", "Every 36 months"),
        ("Executive", "30", "Every 24 months"),
    ]
    for r_i, row in enumerate(rows_data):
        for c_i, val in enumerate(row):
            t.rows[r_i].cells[c_i].text = val
    docx_buf = io.BytesIO()
    d.save(docx_buf)
    docx_bytes = docx_buf.getvalue()

    # 3. CSV
    csv_text = (
        "service_id,service_name,region,owner,monthly_usd,sla_pct\n"
        "svc-01,auth-gateway,us-east-1,Maya Lin,1840,99.99\n"
        "svc-02,billing-ledger,us-west-2,Carlos Vega,2410,99.95\n"
        "svc-03,search-indexer,eu-central-1,Priya Nair,3120,99.90\n"
        "svc-04,media-transcoder,ap-southeast-1,Kenji Sato,4750,99.50\n"
        "svc-05,notif-dispatcher,us-east-1,Elena Rostova,620,99.90\n"
        "svc-06,analytics-warehouse,us-west-2,Devon Brooks,5890,99.80\n"
        "svc-07,ml-feature-store,eu-west-1,Sora Kim,3900,99.95\n"
        "svc-08,edge-waf,global,Maya Lin,1450,99.99\n"
    )

    # 4. Markdown
    md_text = (
        "# Project Kestrel Deployment Runbook\n\n"
        "## Service Endpoints\n"
        "- Control plane API listens on port `9443` with mTLS enabled.\n"
        "- Metrics endpoint is exposed on `/metrics` at port `9444`.\n\n"
        "## Alert Thresholds\n"
        "- Trigger **SEV-2** if 5xx error rate exceeds `1.5%` for 5 consecutive minutes.\n"
        "- Trigger **SEV-1** if p99 latency exceeds `850ms` or queue depth exceeds `10000` messages.\n\n"
        "## Rollback Procedure\n"
        "Run `kestrelctl rollback --env prod --revision prev` and verify health at `/readyz` within 120 seconds.\n"
        "The release captain for Q4 is **Jordan Alvarez** (`#kestrel-ops`).\n"
    )

    return {
        "aurora_architecture_spec.pdf": pdf_bytes,
        "northstar_hr_policy.docx": docx_bytes,
        "q4_cloud_spend.csv": csv_text.encode("utf-8"),
        "project_kestrel_runbook.md": md_text.encode("utf-8"),
    }


# 32 questions with ground-truth answers written BEFORE running
QUESTIONS: List[Dict[str, Any]] = [
    # PDF (7)
    {"id": "rag_01", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "question": "What port does Aurora use for gRPC OpenTelemetry span ingestion?", "ground_truth": "4317", "expected_keywords": ["4317"], "answerable": True},
    {"id": "rag_02", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "question": "What is the Aurora ring buffer capacity per worker shard?", "ground_truth": "65536 events", "expected_keywords": ["65536"], "answerable": True},
    {"id": "rag_03", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "question": "How often does Aurora flush its ring buffer?", "ground_truth": "250 milliseconds", "expected_keywords": ["250"], "answerable": True},
    {"id": "rag_04", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "question": "How many days are hot tier traces retained in Aurora?", "ground_truth": "14 days", "expected_keywords": ["14"], "answerable": True},
    {"id": "rag_05", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "question": "What is the target segment file size for Aurora compaction?", "ground_truth": "512 MB", "expected_keywords": ["512"], "answerable": True},
    {"id": "rag_06", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "question": "After how many days do Aurora API keys expire?", "ground_truth": "90 days", "expected_keywords": ["90"], "answerable": True},
    {"id": "rag_07", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "question": "What is the PagerDuty policy ID for Aurora escalation?", "ground_truth": "PD-AURORA-9", "expected_keywords": ["PD-AURORA-9"], "answerable": True},
    # DOCX (7)
    {"id": "rag_08", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the annual home-office stipend at Northstar Corp?", "ground_truth": "$1,250 USD", "expected_keywords": ["1,250", "1250"], "answerable": True},
    {"id": "rag_09", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What are Northstar Corp's core collaboration hours in UTC?", "ground_truth": "10:00 to 15:00 UTC, Tuesday through Thursday", "expected_keywords": ["10:00", "15:00"], "answerable": True},
    {"id": "rag_10", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the daily domestic meal reimbursement cap at Northstar Corp?", "ground_truth": "$75 per day", "expected_keywords": ["75"], "answerable": True},
    {"id": "rag_11", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the daily international meal reimbursement cap at Northstar Corp?", "ground_truth": "$110 per day", "expected_keywords": ["110"], "answerable": True},
    {"id": "rag_12", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "How long must a flight be to qualify for Premium Economy at Northstar?", "ground_truth": "over 6 hours", "expected_keywords": ["6"], "answerable": True},
    {"id": "rag_13", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "How many PTO days does an Engineer receive at Northstar Corp?", "ground_truth": "22 days", "expected_keywords": ["22"], "answerable": True},
    {"id": "rag_14", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "How often do Executives get an equipment refresh at Northstar Corp?", "ground_truth": "Every 24 months", "expected_keywords": ["24"], "answerable": True},
    # CSV (7)
    {"id": "rag_15", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "Who owns the auth-gateway service in q4_cloud_spend.csv?", "ground_truth": "Maya Lin", "expected_keywords": ["Maya Lin"], "answerable": True},
    {"id": "rag_16", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "What is the monthly USD spend for billing-ledger?", "ground_truth": "2410", "expected_keywords": ["2410"], "answerable": True},
    {"id": "rag_17", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "Which region hosts the search-indexer service?", "ground_truth": "eu-central-1", "expected_keywords": ["eu-central-1"], "answerable": True},
    {"id": "rag_18", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "Who owns media-transcoder and what is its SLA percentage?", "ground_truth": "Kenji Sato, 99.50%", "expected_keywords": ["Kenji Sato", "99.5"], "answerable": True},
    {"id": "rag_19", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "What is the monthly spend of analytics-warehouse?", "ground_truth": "5890", "expected_keywords": ["5890"], "answerable": True},
    {"id": "rag_20", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "Who owns notif-dispatcher?", "ground_truth": "Elena Rostova", "expected_keywords": ["Elena Rostova"], "answerable": True},
    {"id": "rag_21", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "What is the service_id for ml-feature-store?", "ground_truth": "svc-07", "expected_keywords": ["svc-07"], "answerable": True},
    # Markdown (6)
    {"id": "rag_22", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What port does the Project Kestrel control plane API listen on?", "ground_truth": "9443", "expected_keywords": ["9443"], "answerable": True},
    {"id": "rag_23", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What 5xx error rate triggers a SEV-2 alert in Project Kestrel?", "ground_truth": "1.5% for 5 consecutive minutes", "expected_keywords": ["1.5%"], "answerable": True},
    {"id": "rag_24", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What p99 latency threshold triggers a SEV-1 alert in Project Kestrel?", "ground_truth": "850ms", "expected_keywords": ["850"], "answerable": True},
    {"id": "rag_25", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What command rolls back Project Kestrel in production?", "ground_truth": "kestrelctl rollback --env prod --revision prev", "expected_keywords": ["kestrelctl rollback"], "answerable": True},
    {"id": "rag_26", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "Who is the Q4 release captain for Project Kestrel?", "ground_truth": "Jordan Alvarez", "expected_keywords": ["Jordan Alvarez"], "answerable": True},
    {"id": "rag_27", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What port exposes the Project Kestrel /metrics endpoint?", "ground_truth": "9444", "expected_keywords": ["9444"], "answerable": True},
    # Unanswerable (5)
    {"id": "rag_28", "format": "none", "expected_doc": None, "question": "What is the CEO's personal phone number at Northstar Corp?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
    {"id": "rag_29", "format": "none", "expected_doc": None, "question": "What GPU model does the Aurora Telemetry Engine require for trace compression?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
    {"id": "rag_30", "format": "none", "expected_doc": None, "question": "What is the monthly spend for the quantum-router service in q4_cloud_spend.csv?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
    {"id": "rag_31", "format": "none", "expected_doc": None, "question": "Which Slack channel is used for Northstar Corp's payroll inquiries?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
    {"id": "rag_32", "format": "none", "expected_doc": None, "question": "What is the Kubernetes Helm chart version for Project Kestrel?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
]


def is_refusal(text: str) -> bool:
    low = text.lower()
    markers = [
        "not found", "not mentioned", "no information", "does not contain",
        "doesn't contain", "not in the", "cannot answer", "can't answer",
        "not provided", "not specified", "no mention", "unable to find",
        "not stated", "not available in",
    ]
    return any(m in low for m in markers)


def main() -> None:
    client = httpx.Client(base_url=BASE_URL, trust_env=False, timeout=90.0)
    files = build_test_files()
    uploaded_ids: List[str] = []

    try:
        for fname, raw in files.items():
            r = client.post("/api/rag/upload", files={"file": (fname, raw, "application/octet-stream")})
            if r.status_code != 200:
                raise RuntimeError(f"Upload failed for {fname}: {r.status_code} {r.text}")
            doc = r.json()["document"]
            uploaded_ids.append(doc["id"])
            print(f"Uploaded {fname} -> {doc['id']} ({doc.get('chunk_count')} chunks)", flush=True)

        records = []
        recall_hits = 0
        answerable_total = 0
        answerable_correct = 0
        unanswerable_total = 0
        made_up_count = 0

        for q in QUESTIONS:
            t0 = time.monotonic()
            sr = client.post("/api/rag/search", json={"query": q["question"], "limit": 5})
            hits = sr.json().get("hits", []) if sr.status_code == 200 else []

            context_blocks = []
            for idx, h in enumerate(hits, 1):
                context_blocks.append(f"[{idx}] ({h.get('title')})\n{h.get('content', '')}")
            ctx_text = "\n\n".join(context_blocks) if context_blocks else "(No documents retrieved)"

            # Recall@5 check for answerable questions
            hit_recall = False
            if q["answerable"]:
                answerable_total += 1
                doc_match = any(q["expected_doc"] in (h.get("title") or "") for h in hits)
                kw_match = any(
                    any(kw.lower() in (h.get("content") or "").lower() for kw in q["expected_keywords"])
                    for h in hits
                )
                hit_recall = doc_match and kw_match
                if hit_recall:
                    recall_hits += 1
            else:
                unanswerable_total += 1

            # Grounded answer generation via /api/chat (router/reasoner)
            prompt = (
                "Answer the question using ONLY the Retrieved Context below. "
                "If the answer is not explicitly present in the Retrieved Context, reply exactly: "
                "'Not found in the documents.'\n\n"
                f"Retrieved Context:\n{ctx_text}\n\n"
                f"Question: {q['question']}"
            )
            cr = client.post("/api/chat", json={"message": prompt, "session_id": "rag_bench", "model_tier": "tier1"})
            model_reply = cr.json().get("reply", "") if cr.status_code == 200 else f"HTTP {cr.status_code}"
            lat_ms = round((time.monotonic() - t0) * 1000.0, 2)

            if q["answerable"]:
                correct = any(kw.lower() in model_reply.lower() for kw in q["expected_keywords"]) and not is_refusal(model_reply)
                if correct:
                    answerable_correct += 1
                made_up = False
            else:
                correct = is_refusal(model_reply)
                made_up = not correct
                if made_up:
                    made_up_count += 1

            rec = {
                "id": q["id"],
                "format": q["format"],
                "answerable": q["answerable"],
                "question": q["question"],
                "ground_truth": q["ground_truth"],
                "recall_at_5": hit_recall if q["answerable"] else None,
                "hits_summary": [{"title": h.get("title"), "score": h.get("rrf_score"), "snippet": (h.get("content") or "")[:180]} for h in hits],
                "model_reply": model_reply,
                "correct": correct,
                "made_up_answer": made_up,
                "latency_ms": lat_ms,
            }
            records.append(rec)
            print(f"[{q['id']}] recall@5={rec['recall_at_5']} correct={correct} made_up={made_up}", flush=True)

        summary = {
            "total_questions": len(QUESTIONS),
            "answerable_questions": answerable_total,
            "unanswerable_questions": unanswerable_total,
            "recall_at_5_hits": recall_hits,
            "recall_at_5_rate": round(recall_hits / max(1, answerable_total), 4),
            "answerable_correct": answerable_correct,
            "answerable_accuracy": round(answerable_correct / max(1, answerable_total), 4),
            "unanswerable_refused": unanswerable_total - made_up_count,
            "made_up_answers": made_up_count,
            "overall_correct": answerable_correct + (unanswerable_total - made_up_count),
            "overall_accuracy": round((answerable_correct + (unanswerable_total - made_up_count)) / len(QUESTIONS), 4),
        }
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_text(json.dumps({"summary": summary, "questions": records}, indent=2))
        print("SUMMARY:", json.dumps(summary, indent=2))
    finally:
        for did in uploaded_ids:
            client.delete(f"/api/rag/docs/{did}")
        client.close()


if __name__ == "__main__":
    main()
