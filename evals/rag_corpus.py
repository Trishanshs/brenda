"""Deterministic multi-format RAG evaluation corpus (PDF, DOCX, CSV, Markdown).
Uses reportlab (BSD) + python-docx (MIT) — zero PyMuPDF/fitz dependency.
"""
from __future__ import annotations

import io
from typing import Dict

import docx
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def _build_pdf(pages: list[list[str]]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for page_lines in pages:
        y = 750
        for line in page_lines:
            if line.startswith("# "):
                c.setFont("Helvetica-Bold", 14)
                c.drawString(54, y, line[2:])
                y -= 22
            elif line.startswith("## "):
                c.setFont("Helvetica-Bold", 11)
                c.drawString(54, y, line[3:])
                y -= 18
            else:
                c.setFont("Helvetica", 10)
                c.drawString(54, y, line)
                y -= 14
            if y < 60:
                c.showPage()
                y = 750
        c.showPage()
    c.save()
    return buf.getvalue()


def build_eval_corpus() -> Dict[str, bytes]:
    # 1. PDF A: aurora_architecture_spec.pdf (5 pages)
    aurora_pdf = _build_pdf([
        [
            "# Aurora Telemetry Engine Specification v2.4",
            "## 1. Ingestion Pipeline",
            "Aurora ingests OpenTelemetry spans over gRPC on port 4317 and HTTP/protobuf on port 4318.",
            "The ring buffer capacity is 65536 events per worker shard, with a flush interval of 250 milliseconds.",
            "Primary storage uses Zstandard level 3 compression on NVMe SSDs.",
            "TLS 1.3 is mandatory for all external telemetry collectors; cipher suite TLS_AES_256_GCM_SHA384 is preferred.",
            "Batch ingestion supports up to 4096 spans per RPC frame with a 10 MB payload ceiling.",
        ],
        [
            "## 2. Retention and Compaction",
            "Hot tier traces are retained for 14 days before moving to cold object storage in S3-compatible buckets.",
            "Warm tier index metadata is kept for 45 days in local RocksDB partitions.",
            "Compaction runs every 6 hours and targets 512 MB segment files.",
            "The maximum allowed query fan-out across shards is 32 concurrent workers.",
            "Tombstone markers from GDPR deletion requests are purged during the Sunday 02:00 UTC full compaction.",
        ],
        [
            "## 3. Security, Quotas and Escalation",
            "API keys expire automatically after 90 days and must be rotated via aurora-cli key rotate.",
            "Each tenant is capped at 12000 spans per second under the Standard tier and 85000 spans/sec under Enterprise.",
            "On-call escalation for Aurora pages the Platform Reliability team via PagerDuty policy PD-AURORA-9.",
            "Audit logs for control-plane mutations are signed with Ed25519 and retained for 365 days.",
        ],
        [
            "## 4. Query Engine & Caching",
            "The query planner caches trace-ID lookups in an in-memory LRU cache of 2048 MB per node.",
            "TraceQL queries time out after 15 seconds unless the --allow-slow-scan flag is provided.",
            "Bloom filters are generated per 512 MB segment with a false-positive rate target of 0.01.",
            "Cross-region replication lag alert fires when replication delay exceeds 180 seconds.",
        ],
        [
            "## 5. Disaster Recovery & Sizing",
            "Cold snapshots are replicated to us-west-2 every 12 hours with a Recovery Point Objective (RPO) of 12 hours.",
            "Recovery Time Objective (RTO) for full cluster restore from cold S3 snapshots is 45 minutes.",
            "Minimum production node sizing is 8 vCPU, 32 GB RAM, and 1 TB NVMe RAID-1.",
        ],
    ])

    # 2. PDF B: meridian_incident_postmortem.pdf (4 pages)
    meridian_pdf = _build_pdf([
        [
            "# Meridian Gateway Incident Postmortem (INC-2026-114)",
            "## 1. Executive Summary",
            "On 2026-11-18, Meridian Payment Gateway experienced a 38-minute partial outage affecting EU checkout traffic.",
            "Peak error rate reached 14.2% HTTP 502 responses between 14:12 UTC and 14:50 UTC.",
            "Total impacted transactions were 19420, with zero duplicate charges or ledger corruption.",
            "Incident Commander was Nadia Okafor; Scribe was Marcus Chen.",
        ],
        [
            "## 2. Root Cause Analysis",
            "A connection pool exhaustion bug was triggered when Redis Sentinel failover took 11.4 seconds.",
            "The checkout-worker service used a hardcoded socket timeout of 30000 ms without exponential backoff.",
            "Feature flag FF_POOL_JITTER was disabled in eu-central-1 following a hotfix on 2026-11-15.",
        ],
        [
            "## 3. Detection and Mitigation Timeline",
            "14:12 UTC: Synthetic probe alert PagerDuty PD-MERIDIAN-1 fired for eu-central-1.",
            "14:21 UTC: On-call engineer enabled circuit breaker CB_REDIS_STRICT via consul kv.",
            "14:38 UTC: Traffic drained from shard-eu-03 and rerouted to shard-eu-01 and shard-eu-02.",
            "14:50 UTC: Error rate dropped below 0.1% and incident was declared mitigated.",
        ],
        [
            "## 4. Action Items & SLO Targets",
            "AI-01: Cap Redis socket timeout at 2500 ms with jittered retry (Owner: Priya Nair, Due: 2026-11-25).",
            "AI-02: Enforce canary validation on all feature flag diffs in Terraform (Owner: Marcus Chen, Due: 2026-12-01).",
            "AI-03: Monthly chaos failover drills in staging every third Thursday at 16:00 UTC.",
            "Meridian monthly availability SLO is 99.95%, with an error budget of 21.6 minutes per 30 days.",
        ],
    ])

    # 3. DOCX A: northstar_hr_policy.docx
    d1 = docx.Document()
    d1.add_heading("Northstar Corp Remote & Expense Policy (2026)", level=1)
    d1.add_paragraph("Full-time employees receive an annual home-office stipend of $1,250 USD, reimbursed within 14 business days.")
    d1.add_paragraph("Core collaboration hours are 10:00 to 15:00 UTC, Tuesday through Thursday.")
    d1.add_paragraph("New hires complete mandatory security onboarding within 10 business days of their start date.")
    d1.add_heading("Travel & Meal Limits", level=2)
    d1.add_paragraph("Domestic meal reimbursement is capped at $75 per day; international meals are capped at $110 per day.")
    d1.add_paragraph("Flights over 6 hours qualify for Premium Economy with VP approval.")
    d1.add_paragraph("Hotel nightly rate cap is $240 in standard cities and $350 in Tier-1 metro areas (NYC, London, Tokyo, SF).")
    d1.add_heading("Leave, PTO and Equipment Refresh", level=2)
    t1 = d1.add_table(rows=5, cols=4)
    rows1 = [
        ("Role", "PTO Days", "Equipment Refresh", "Learning Budget"),
        ("Engineer", "22", "Every 36 months", "$2,000"),
        ("Manager", "25", "Every 36 months", "$2,500"),
        ("Director", "28", "Every 30 months", "$3,500"),
        ("Executive", "30", "Every 24 months", "$5,000"),
    ]
    for r_i, row in enumerate(rows1):
        for c_i, val in enumerate(row):
            t1.rows[r_i].cells[c_i].text = val
    d1.add_heading("Parental & Sabbatical Leave", level=2)
    d1.add_paragraph("Paid parental leave is 16 weeks for primary and secondary caregivers within 12 months of birth or adoption.")
    d1.add_paragraph("Employees with 5 years of continuous tenure qualify for a 4-week paid sabbatical.")
    buf1 = io.BytesIO()
    d1.save(buf1)

    # 4. DOCX B: cobalt_vendor_sla.docx
    d2 = docx.Document()
    d2.add_heading("Cobalt Cloud Vendor SLA & Support Agreement", level=1)
    d2.add_paragraph("This Master Service Agreement governs Cobalt Managed Database clusters under contract ID MSA-COBALT-2026.")
    d2.add_paragraph("Scheduled maintenance windows occur Sundays between 03:00 and 05:00 UTC with 72 hours advance notice.")
    d2.add_heading("Support Tiers and Response Times", level=2)
    t2 = d2.add_table(rows=5, cols=4)
    rows2 = [
        ("Severity", "Initial Response", "Update Cadence", "Target Resolution"),
        ("P1 Critical", "15 minutes", "Every 30 minutes", "4 hours"),
        ("P2 High", "1 hour", "Every 2 hours", "12 hours"),
        ("P3 Normal", "8 business hours", "Daily", "3 business days"),
        ("P4 Low", "24 business hours", "Weekly", "10 business days"),
    ]
    for r_i, row in enumerate(rows2):
        for c_i, val in enumerate(row):
            t2.rows[r_i].cells[c_i].text = val
    d2.add_heading("SLA Service Credits", level=2)
    d2.add_paragraph("If monthly uptime falls between 99.90% and 99.99%, Cobalt issues a 10% monthly invoice credit.")
    d2.add_paragraph("If monthly uptime falls below 99.90%, Cobalt issues a 25% monthly invoice credit.")
    d2.add_paragraph("Data breach notification must be delivered to security@northstar.example within 24 hours of confirmation.")
    buf2 = io.BytesIO()
    d2.save(buf2)

    # 5. CSV A: q4_cloud_spend.csv (20 rows)
    csv_cloud = (
        "service_id,service_name,region,team,owner,monthly_usd,sla_pct,tier\n"
        "svc-01,auth-gateway,us-east-1,identity,Maya Lin,1840,99.99,prod\n"
        "svc-02,billing-ledger,us-west-2,payments,Carlos Vega,2410,99.95,prod\n"
        "svc-03,search-indexer,eu-central-1,search,Priya Nair,3120,99.90,prod\n"
        "svc-04,media-transcoder,ap-southeast-1,media,Kenji Sato,4750,99.50,prod\n"
        "svc-05,notif-dispatcher,us-east-1,comms,Elena Rostova,620,99.90,prod\n"
        "svc-06,analytics-warehouse,us-west-2,data,Devon Brooks,5890,99.80,prod\n"
        "svc-07,ml-feature-store,eu-west-1,ml,Sora Kim,3900,99.95,prod\n"
        "svc-08,edge-waf,global,security,Maya Lin,1450,99.99,prod\n"
        "svc-09,audit-archive,us-east-1,security,Tariq Mansour,980,99.99,prod\n"
        "svc-10,checkout-api,eu-central-1,payments,Carlos Vega,3340,99.95,prod\n"
        "svc-11,staging-sandbox,us-west-2,platform,Devon Brooks,410,99.00,staging\n"
        "svc-12,vector-index,us-east-1,search,Priya Nair,2760,99.90,prod\n"
        "svc-13,video-cdn-origin,ap-southeast-1,media,Kenji Sato,5120,99.90,prod\n"
        "svc-14,email-relay,eu-west-1,comms,Elena Rostova,540,99.95,prod\n"
        "svc-15,llm-eval-runner,us-west-2,ml,Sora Kim,2280,99.50,staging\n"
        "svc-16,secrets-vault,global,security,Tariq Mansour,1190,99.99,prod\n"
        "svc-17,session-cache,us-east-1,identity,Maya Lin,890,99.99,prod\n"
        "svc-18,invoice-pdf-gen,eu-central-1,payments,Carlos Vega,730,99.90,prod\n"
        "svc-19,etl-scheduler,us-west-2,data,Devon Brooks,1640,99.85,prod\n"
        "svc-20,canary-probe,eu-west-1,platform,Sora Kim,310,99.50,staging\n"
    )

    # 6. CSV B: sales_pipeline_q4.csv (15 rows)
    csv_sales = (
        "deal_id,account_name,region,stage,arr_usd,owner,close_month\n"
        "deal-101,Acme Logistics,NA,closed_won,120000,Alice Mercer,2026-10\n"
        "deal-102,Helios Bio,EMEA,negotiation,85000,Liam Vance,2026-12\n"
        "deal-103,Vanguard Retail,NA,closed_won,210000,Alice Mercer,2026-11\n"
        "deal-104,Kuroda Robotics,APAC,proposal,95000,Hana Mori,2026-12\n"
        "deal-105,Nordic Grid,EMEA,closed_won,150000,Liam Vance,2026-10\n"
        "deal-106,Solstice Health,NA,discovery,60000,Noah Patel,2026-12\n"
        "deal-107,Boreal Energy,NA,closed_won,175000,Alice Mercer,2026-11\n"
        "deal-108,Sakura FinTech,APAC,closed_won,130000,Hana Mori,2026-10\n"
        "deal-109,Atlas Freight,EMEA,closed_lost,70000,Liam Vance,2026-11\n"
        "deal-110,Vertex Media,NA,negotiation,110000,Noah Patel,2026-12\n"
        "deal-111,Zephyr Airlines,EMEA,proposal,190000,Liam Vance,2026-12\n"
        "deal-112,Pacific Ports,APAC,closed_won,140000,Hana Mori,2026-11\n"
        "deal-113,Redwood Bank,NA,closed_won,250000,Noah Patel,2026-10\n"
        "deal-114,Iberia Telecom,EMEA,discovery,80000,Liam Vance,2026-12\n"
        "deal-115,Summit Mining,APAC,closed_lost,55000,Hana Mori,2026-10\n"
    )

    # 7. Markdown A: project_kestrel_runbook.md
    md_kestrel = (
        "# Project Kestrel Deployment Runbook\n\n"
        "## Service Endpoints\n"
        "- Control plane API listens on port `9443` with mTLS enabled.\n"
        "- Metrics endpoint is exposed on `/metrics` at port `9444`.\n"
        "- Health check endpoint `/readyz` returns HTTP 200 when all 3 Raft peers are synced.\n\n"
        "## Alert Thresholds\n"
        "| Severity | Condition | Window | Action |\n"
        "| :--- | :--- | :--- | :--- |\n"
        "| SEV-2 | 5xx error rate > 1.5% | 5 minutes | Page secondary on-call |\n"
        "| SEV-1 | p99 latency > 850ms | 3 minutes | Page primary + release captain |\n"
        "| SEV-1 | queue depth > 10000 | 2 minutes | Auto-scale + page primary |\n\n"
        "## Rollback Procedure\n"
        "Run `kestrelctl rollback --env prod --revision prev` and verify health at `/readyz` within 120 seconds.\n"
        "The release captain for Q4 is **Jordan Alvarez** (`#kestrel-ops`).\n"
        "Canary deployments bake for 20 minutes at 5% traffic before promoting to 100%.\n"
    )

    # 8. Markdown B: flint_security_handbook.md
    md_security = (
        "# Flint Security & Compliance Handbook\n\n"
        "## Authentication & Sessions\n"
        "- User sessions expire after 8 hours of inactivity or 24 hours absolute.\n"
        "- WebAuthn hardware keys are mandatory for production SSH bastion access.\n"
        "- Password hashing uses Argon2id with memory cost 65536 KiB and 3 iterations.\n\n"
        "## Rate Limiting\n"
        "- Public API endpoints enforce 120 requests per minute per IP.\n"
        "- Authenticated `/api/chat` endpoints allow 60 requests per minute per user.\n"
        "- Failed login attempts lock the account for 15 minutes after 5 consecutive failures.\n\n"
        "## Key Rotation & Secrets\n"
        "- TLS leaf certificates renew automatically every 30 days via ACME.\n"
        "- Database encryption keys (DEKs) rotate every 180 days using envelope encryption with AWS KMS.\n"
        "- Secret scanning runs in CI via gitleaks on every pull request.\n"
    )

    return {
        "aurora_architecture_spec.pdf": aurora_pdf,
        "meridian_incident_postmortem.pdf": meridian_pdf,
        "northstar_hr_policy.docx": buf1.getvalue(),
        "cobalt_vendor_sla.docx": buf2.getvalue(),
        "q4_cloud_spend.csv": csv_cloud.encode("utf-8"),
        "sales_pipeline_q4.csv": csv_sales.encode("utf-8"),
        "project_kestrel_runbook.md": md_kestrel.encode("utf-8"),
        "flint_security_handbook.md": md_security.encode("utf-8"),
    }
