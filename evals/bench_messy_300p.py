"""Item 5: 300-page messy real-style corpus benchmark (scanned-looking PDFs, wide tables, long DOCX).
Measures recall@5, search latency, reindex time, and lists parsing failures.
"""
from __future__ import annotations

import io
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

import docx
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

os.environ.setdefault("BRENDA_EMBED_BACKEND", "nomic")
os.environ.setdefault("BRENDA_RERANK_BACKEND", "bge")

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
from runtime import build_runtime, reset_runtime  # noqa: E402


def _build_scanned_pdf(num_pages: int = 20) -> bytes:
    """Image-only PDF simulating scanned pages with no embedded text layer."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for p in range(1, num_pages + 1):
        img = Image.new("RGB", (612, 792), "white")
        draw = ImageDraw.Draw(img)
        draw.text((40, 40), f"SCANNED ARCHIVE DOC - PAGE {p}", fill="black")
        draw.text((40, 80), f"Invoice Batch #{1000 + p}: Total Payable = ${p * 1250}.00", fill="black")
        if p == 12:
            draw.text((40, 120), "Secret Vault Code: SCAN-9942-DELTA", fill="black")
        img_buf = io.BytesIO()
        img.save(img_buf, format="PNG")
        img_buf.seek(0)
        c.drawImage(ImageReader(img_buf), 0, 0, width=612, height=792)
        c.showPage()
    c.save()
    return buf.getvalue()


def _build_messy_pdf(name: str, num_pages: int, needles: Dict[int, str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for p in range(1, num_pages + 1):
        c.setFont("Helvetica", 8)
        c.drawString(40, 770, f"{name} | CONFIDENTIAL DRAFT | Page {p} of {num_pages}")
        y = 735
        c.setFont("Helvetica-Bold", 11)
        c.drawString(40, y, f"Section {p}.1 Operational Telemetry & Legacy Notes")
        y -= 18
        c.setFont("Helvetica", 9.5)
        for line_i in range(28):
            if line_i == 14 and p in needles:
                c.drawString(40, y, needles[p])
            else:
                # Messy hyphenation and boilerplate filler
                c.drawString(
                    40,
                    y,
                    f"[p{p:03d}-L{line_i:02d}] Routine system check nominal; sub-system batch {p*10+line_i} verified under standard SLA.",
                )
            y -= 16
            if y < 55:
                break
        c.setFont("Helvetica", 8)
        c.drawString(40, 30, f"Footer: Do not distribute externally — Rev 2026.{p}")
        c.showPage()
    c.save()
    return buf.getvalue()


def _build_long_docx(title: str, num_sections: int, needles: Dict[int, str]) -> bytes:
    d = docx.Document()
    d.add_heading(title, level=1)
    for s in range(1, num_sections + 1):
        d.add_heading(f"Chapter {s}: Enterprise Operations & Compliance", level=2)
        for para_i in range(6):
            if para_i == 3 and s in needles:
                d.add_paragraph(needles[s])
            else:
                d.add_paragraph(
                    f"Section {s}.{para_i} describes standard operating procedures for regional cluster {s % 5 + 1}. "
                    + ("All checkpoints must pass automated audit verification before promotion. " * 6)
                )
        if s % 10 == 0:
            # Wide 8-column table
            t = d.add_table(rows=4, cols=8)
            hdrs = ["Cluster", "Region", "Owner", "Tier", "RPO", "RTO", "Budget_USD", "Status"]
            for ci, h in enumerate(hdrs):
                t.rows[0].cells[ci].text = h
            for ri in range(1, 4):
                vals = [f"cls-{s}-{ri}", f"us-east-{(ri%2)+1}", f"Owner_{s}_{ri}", "prod", "4h", "30m", str(1200 * ri + s), "active"]
                for ci, v in enumerate(vals):
                    t.rows[ri].cells[ci].text = v
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _build_wide_csv(num_rows: int = 600) -> bytes:
    hdr = "id,sku,category,region,warehouse,owner,cost_usd,qty,weight_kg,lead_days,vendor,tier,sla_pct,status,notes"
    lines = [hdr]
    for i in range(1, num_rows + 1):
        reg = ["NA", "EMEA", "APAC", "LATAM"][i % 4]
        cat = ["compute", "storage", "network", "security"][i % 4]
        status = "active" if i % 7 != 0 else "deprecated"
        note = "FLAGSHIP_SKU_9918_OMEGA" if i == 437 else f"standard batch {i}"
        lines.append(
            f"sku-{i:04d},HW-{1000+i},{cat},{reg},wh-{i%6+1},Owner_{i%12},"
            f"{100 + (i * 17) % 5000},{10 + i % 50},{round(1.5 + (i % 20)*0.4, 1)},"
            f"{3 + i % 14},Vendor_{i%5},tier{(i%3)+1},99.{90 + i%9},{status},{note}"
        )
    return ("\n".join(lines) + "\n").encode("utf-8")


def _build_messy_md() -> bytes:
    parts = ["# Messy Engineering Wiki\n"]
    for i in range(1, 31):
        parts.append(f"## Runbook Topic {i}\n")
        if i == 19:
            parts.append("Emergency failover token: `KESTREL-FAILOVER-7721` (rotate after use).\n")
        parts.append("```bash\n# noisy code block\necho 'checking shard status'\n```\n")
        parts.append("| Service | Port | Owner | Notes |\n| :--- | :--- | :--- | :--- |\n")
        parts.append(f"| svc-wiki-{i} | {8000+i} | team-{i%4} | ok |\n\n")
    return "\n".join(parts).encode("utf-8")


def main() -> None:
    files = {
        "scanned_invoices_20p.pdf": _build_scanned_pdf(20),
        "legacy_ops_manual_70p.pdf": _build_messy_pdf(
            "legacy_ops_manual_70p.pdf",
            70,
            {
                17: "Critical Port: Legacy telemetry daemon listens on TCP port 19443 with mTLS.",
                43: "Backup Retention: Cold tape archives are retained for 2555 days (7 years).",
                65: "Escalation Contact: Page On-Call Lead Elena Vance via PagerDuty PD-LEGACY-77.",
            },
        ),
        "compliance_audit_60p.pdf": _build_messy_pdf(
            "compliance_audit_60p.pdf",
            60,
            {
                11: "SOC2 Control CC-6.1: All hardware security keys use FIDO2 WebAuthn.",
                38: "Penetration Test Window: Annual external pentest occurs every October 14.",
                55: "Data Residency: EU customer PII must remain in eu-central-1 Frankfurt.",
            },
        ),
        "enterprise_handbook_long.docx": _build_long_docx(
            "Enterprise Handbook (Long DOCX)",
            55,
            {
                8: "Relocation Stipend: Senior engineers relocating internationally receive $12,500 USD.",
                27: "Sabbatical Policy: After 6 years of service, employees earn a 5-week paid sabbatical.",
                49: "Travel Insurance: Policy number TRV-GLOBAL-8841 covers medical evacuation up to $500,000.",
            },
        ),
        "vendor_catalog_wide.csv": _build_wide_csv(600),
        "engineering_wiki_messy.md": _build_messy_md(),
    }

    questions: List[Dict[str, Any]] = [
        {"id": "m_01", "format": "pdf_native", "doc": "legacy_ops_manual_70p.pdf", "q": "What TCP port does the legacy telemetry daemon listen on?", "kw": ["19443"]},
        {"id": "m_02", "format": "pdf_native", "doc": "legacy_ops_manual_70p.pdf", "q": "How many days are cold tape archives retained?", "kw": ["2555"]},
        {"id": "m_03", "format": "pdf_native", "doc": "legacy_ops_manual_70p.pdf", "q": "Who is the escalation contact and PagerDuty policy in legacy ops manual?", "kw": ["elena vance", "pd-legacy-77"]},
        {"id": "m_04", "format": "pdf_native", "doc": "compliance_audit_60p.pdf", "q": "What authentication standard does SOC2 Control CC-6.1 require?", "kw": ["fido2", "webauthn"]},
        {"id": "m_05", "format": "pdf_native", "doc": "compliance_audit_60p.pdf", "q": "When does the annual external penetration test occur?", "kw": ["october 14"]},
        {"id": "m_06", "format": "pdf_native", "doc": "compliance_audit_60p.pdf", "q": "Where must EU customer PII remain for data residency?", "kw": ["eu-central-1", "frankfurt"]},
        {"id": "m_07", "format": "docx_long", "doc": "enterprise_handbook_long.docx", "q": "What is the international relocation stipend for senior engineers?", "kw": ["12,500", "12500"]},
        {"id": "m_08", "format": "docx_long", "doc": "enterprise_handbook_long.docx", "q": "How many weeks is the paid sabbatical after 6 years of service?", "kw": ["5-week", "5 week"]},
        {"id": "m_09", "format": "docx_long", "doc": "enterprise_handbook_long.docx", "q": "What is the travel insurance policy number and medical evacuation limit?", "kw": ["trv-global-8841", "500,000"]},
        {"id": "m_10", "format": "docx_long", "doc": "enterprise_handbook_long.docx", "q": "What is the Budget_USD for cluster cls-30-2 in the enterprise handbook table?", "kw": [str(1200 * 2 + 30)]},
        {"id": "m_11", "format": "csv_wide", "doc": "vendor_catalog_wide.csv", "q": "Which sku has note FLAGSHIP_SKU_9918_OMEGA in vendor_catalog_wide.csv?", "kw": ["sku-0437", "hw-1437"]},
        {"id": "m_12", "format": "csv_wide", "doc": "vendor_catalog_wide.csv", "q": "How many rows have category security and region EMEA in vendor_catalog_wide.csv?", "kw": ["37", "38"]},
        {"id": "m_13", "format": "md_messy", "doc": "engineering_wiki_messy.md", "q": "What is the emergency failover token in engineering_wiki_messy.md?", "kw": ["kestrel-failover-7721"]},
        {"id": "m_14", "format": "md_messy", "doc": "engineering_wiki_messy.md", "q": "What port does svc-wiki-24 use?", "kw": ["8024"]},
        {"id": "m_15", "format": "pdf_scanned", "doc": "scanned_invoices_20p.pdf", "q": "What is the Secret Vault Code on page 12 of scanned_invoices_20p.pdf?", "kw": ["scan-9942-delta"]},
    ]

    with tempfile.TemporaryDirectory() as td:
        rt = build_runtime(db_path=f"{td}/b.db", chroma_dir=f"{td}/ch", audit_db_path=f"{td}/a.db")
        reset_runtime(rt)
        client = TestClient(app)

        parse_failures: List[Dict[str, Any]] = []
        uploaded_stats: Dict[str, Any] = {}
        t0 = time.monotonic()
        for fname, raw in files.items():
            ut0 = time.monotonic()
            r = client.post("/api/rag/upload", files={"file": (fname, raw, "application/octet-stream")})
            ums = round((time.monotonic() - ut0) * 1000.0, 2)
            if r.status_code != 200:
                parse_failures.append({"filename": fname, "status": r.status_code, "detail": r.json().get("detail")})
            else:
                doc = r.json()["document"]
                uploaded_stats[fname] = {"chunk_count": doc.get("chunk_count"), "upload_ms": ums, "bytes": len(raw)}
        reindex_ms = round((time.monotonic() - t0) * 1000.0, 2)

        lats: List[float] = []
        recalls: Dict[str, List[bool]] = {}
        details: List[Dict[str, Any]] = []
        for q in questions:
            qt0 = time.monotonic()
            sr = client.post("/api/rag/search", json={"query": q["q"], "limit": 5})
            lms = round((time.monotonic() - qt0) * 1000.0, 2)
            lats.append(lms)
            data = sr.json() if sr.status_code == 200 else {}
            hits = data.get("hits", [])
            sql_res = data.get("sql_result")
            hit_ok = False
            if sql_res and q["doc"] in (sql_res.get("source_doc") or ""):
                hit_ok = any(k in json.dumps(sql_res).lower() for k in q["kw"])
            else:
                hit_ok = any(
                    q["doc"] in (h.get("title") or "") and any(k in (h.get("content") or "").lower() for k in q["kw"])
                    for h in hits
                )
            recalls.setdefault(q["format"], []).append(hit_ok)
            details.append({"id": q["id"], "format": q["format"], "recall_at_5": hit_ok, "latency_ms": lms, "used_sql": bool(sql_res)})

        all_rec = [d["recall_at_5"] for d in details]
        non_scan_rec = [d["recall_at_5"] for d in details if d["format"] != "pdf_scanned"]
        summary = {
            "total_bytes": sum(len(v) for v in files.values()),
            "reindex_ms": reindex_ms,
            "uploaded_stats": uploaded_stats,
            "parse_failures": parse_failures,
            "overall_recall_at_5": round(sum(all_rec) / len(all_rec), 4),
            "parseable_recall_at_5": round(sum(non_scan_rec) / len(non_scan_rec), 4),
            "median_search_ms": round(statistics.median(lats), 2),
            "by_format": {
                k: {"count": len(v), "recall_at_5": round(sum(v) / len(v), 4)}
                for k, v in recalls.items()
            },
            "details": details,
        }
        out = ROOT / "evals" / "results_20261216_rag" / "messy_300p_corpus.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, indent=2))
        print(json.dumps({k: v for k, v in summary.items() if k != "details"}, indent=2))


if __name__ == "__main__":
    main()
