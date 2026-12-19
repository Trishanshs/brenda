"""Item 1 (held-out): Fresh hashed 100-question eval on 32 real-style documents (8 PDF, 8 DOCX, 8 CSV, 8 MD).
Scores chunk-grounded citation correctness and reports how often a source was appended by code.
"""
from __future__ import annotations

import hashlib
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
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evals"))

os.environ.setdefault("BRENDA_EMBED_BACKEND", "nomic")
os.environ.setdefault("BRENDA_RERANK_BACKEND", "bge")

from eval_rag_suite import check_citation, is_refusal  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
from runtime import build_runtime, reset_runtime  # noqa: E402


def _make_pdf(title: str, pages: List[List[str]]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for idx, lines in enumerate(pages, 1):
        c.setFont("Helvetica", 8)
        c.drawString(45, 768, f"{title} | Internal Operations | Page {idx}")
        y = 740
        c.setFont("Helvetica", 10)
        for ln in lines:
            c.drawString(45, y, ln)
            y -= 15
        c.showPage()
    c.save()
    return buf.getvalue()


def _make_docx(title: str, sections: List[tuple[str, List[str]]]) -> bytes:
    d = docx.Document()
    d.add_heading(title, level=1)
    for hdr, paras in sections:
        d.add_heading(hdr, level=2)
        for p in paras:
            d.add_paragraph(p)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def build_32_docs_and_100_questions() -> tuple[Dict[str, bytes], List[Dict[str, Any]]]:
    docs: Dict[str, bytes] = {}
    qs: List[Dict[str, Any]] = []
    qid = 1

    # 8 PDFs (2-3 questions each -> 20 PDF questions)
    pdf_specs = [
        ("atlas_gateway_spec.pdf", "Atlas API Gateway", [
            ("gRPC Keepalive", "Atlas gRPC keepalive interval is 45 seconds with a 12-second timeout.", "What is the Atlas API Gateway gRPC keepalive interval?", "45 seconds", ["45"]),
            ("Rate Limits", "Default burst allowance per API key is 2400 requests per minute.", "What is the default burst allowance per API key in Atlas?", "2400 requests per minute", ["2400"]),
            ("TLS Policy", "Atlas requires TLS 1.3 and rejects TLS 1.1 and TLS 1.2 clients.", "Which TLS version does Atlas API Gateway require?", "TLS 1.3", ["1.3"]),
        ]),
        ("borealis_storage_design.pdf", "Borealis Object Store", [
            ("Erasure Coding", "Borealis uses Reed-Solomon 10+4 erasure coding across availability zones.", "What erasure coding scheme does Borealis Object Store use?", "Reed-Solomon 10+4", ["10+4"]),
            ("Multipart Threshold", "Objects larger than 128 MB are automatically split into 32 MB multipart chunks.", "Above what size does Borealis split objects into multipart chunks?", "128 MB", ["128"]),
            ("Scrubbing", "Background bitrot scrubbing runs every 72 hours using BLAKE3 checksums.", "Which checksum algorithm does Borealis bitrot scrubbing use?", "BLAKE3", ["blake3"]),
        ]),
        ("cygnus_ml_platform.pdf", "Cygnus ML Platform", [
            ("GPU Scheduling", "Cygnus packs up to 4 inference pods per L40S GPU using MIG slices.", "How many inference pods can Cygnus pack per L40S GPU?", "4", ["4"]),
            ("Model Registry", "Model artifacts expire from staging cache after 21 days without promotion.", "After how many days do staging model artifacts expire in Cygnus?", "21 days", ["21"]),
            ("Feature Store", "Online feature lookups target p99 latency under 18 milliseconds via Redis Cluster.", "What is the p99 latency target for Cygnus online feature lookups?", "18 milliseconds", ["18"]),
        ]),
        ("draco_ci_pipeline.pdf", "Draco CI/CD Pipeline", [
            ("Runner Specs", "Linux build runners use 16 vCPU and 64 GB RAM ephemeral NVMe VMs.", "How much RAM do Draco Linux build runners have?", "64 GB", ["64"]),
            ("Artifact Signing", "All release tarballs are signed with Sigstore Cosign keyless OIDC.", "What tool signs Draco release tarballs?", "Sigstore Cosign", ["cosign"]),
        ]),
        ("electra_billing_engine.pdf", "Electra Billing Engine", [
            ("Invoice Cycle", "Usage metering closes at 00:15 UTC on the first day of each month.", "At what UTC time does Electra usage metering close each month?", "00:15 UTC", ["00:15"]),
            ("Idempotency", "Billing events carry a 64-character UUIDv7 idempotency key retained for 90 days.", "How long are Electra billing idempotency keys retained?", "90 days", ["90"]),
        ]),
        ("falcon_cdn_edge.pdf", "Falcon Edge CDN", [
            ("Cache Purge", "Global cache invalidation propagates to all 42 edge POPs within 4 seconds.", "How many edge POPs does Falcon CDN operate?", "42", ["42"]),
            ("Compression", "Edge nodes serve Brotli quality 6 for text payloads over 1024 bytes.", "What Brotli compression quality does Falcon CDN use?", "quality 6", ["6"]),
        ]),
        ("gemini_db_ha.pdf", "GeminiDB High Availability", [
            ("Consensus", "Metadata consensus uses Raft with a 300 ms election timeout.", "What is the Raft election timeout in GeminiDB?", "300 ms", ["300"]),
            ("Point-in-Time Recovery", "WAL segments are shipped every 30 seconds enabling PITR up to 35 days.", "How many days of point-in-time recovery does GeminiDB support?", "35 days", ["35"]),
        ]),
        ("helios_observability.pdf", "Helios Observability", [
            ("Log Retention", "Structured JSON logs are indexed in OpenSearch for 30 days.", "For how many days are Helios logs indexed in OpenSearch?", "30 days", ["30"]),
            ("Sampling", "Tail-based trace sampling keeps 100% of error traces and 5% of healthy traces.", "What percentage of healthy traces does Helios tail sampling retain?", "5%", ["5%"]),
            ("Alerting", "PagerDuty integration uses routing key PD-HELIOS-44 for Sev-1 incidents.", "What is the PagerDuty routing key for Helios Sev-1 incidents?", "PD-HELIOS-44", ["pd-helios-44"]),
        ]),
    ]
    for fn, title, items in pdf_specs:
        pages = []
        for idx, (sec, fact, q_txt, gt, kws) in enumerate(items, 1):
            filler = [f"Boilerplate operational note {idx}.{j}: standard compliance and telemetry checks apply." for j in range(1, 14)]
            pages.append([f"{idx}. {sec}", *filler[:6], fact, *filler[6:]])
            qs.append({"id": f"q_{qid:03d}", "format": "pdf", "expected_doc": fn, "question": q_txt, "ground_truth": gt, "expected_keywords": kws, "answerable": True})
            qid += 1
        docs[fn] = _make_pdf(title, pages)

    # 8 DOCXs (2-3 questions each -> 20 DOCX questions)
    docx_specs = [
        ("hr_benefits_2026.docx", "HR Benefits Guide 2026", [
            ("Wellness", "Employees receive a $900 annual wellness reimbursement for gym or fitness equipment.", "What is the annual wellness reimbursement in hr_benefits_2026.docx?", "$900", ["900"]),
            ("Commuter", "Pre-tax transit commuter benefit is capped at $315 per month.", "What is the monthly transit commuter benefit cap?", "$315", ["315"]),
            ("Education", "Tuition assistance covers up to $5,250 per calendar year for accredited courses.", "What is the annual tuition assistance limit?", "$5,250", ["5,250", "5250"]),
        ]),
        ("it_device_policy.docx", "IT Device & Laptop Policy", [
            ("Hardware", "Standard developer laptops are 16-inch MacBook Pro M4 with 36 GB unified memory.", "How much unified memory do standard developer laptops have in it_device_policy.docx?", "36 GB", ["36"]),
            ("Encryption", "FileVault full-disk encryption and 6-digit alphanumeric screen lock after 5 minutes are mandatory.", "After how many minutes must the screen lock activate per IT policy?", "5 minutes", ["5"]),
            ("Lost Devices", "Lost or stolen laptops must be reported to it-sec@company.example within 2 hours.", "Within how many hours must a lost laptop be reported?", "2 hours", ["2"]),
        ]),
        ("legal_nda_playbook.docx", "Legal NDA Playbook", [
            ("Term", "Standard mutual NDAs carry a confidentiality survival term of 3 years.", "What is the confidentiality survival term for standard mutual NDAs?", "3 years", ["3"]),
            ("Jurisdiction", "Governing law defaults to the State of Delaware without conflict-of-law rules.", "Which state's law governs standard mutual NDAs?", "Delaware", ["delaware"]),
            ("Residuals", "Residual knowledge clauses are prohibited unless approved by General Counsel.", "Who must approve residual knowledge clauses in NDAs?", "General Counsel", ["general counsel"]),
        ]),
        ("procurement_sop.docx", "Procurement SOP", [
            ("Thresholds", "Purchases over $25,000 require three competitive vendor quotes.", "Above what dollar amount are three vendor quotes required in procurement_sop.docx?", "$25,000", ["25,000", "25000"]),
            ("PO Approval", "VP Finance sign-off is required for any annual SaaS contract exceeding $100,000.", "Who must sign off on annual SaaS contracts exceeding $100,000?", "VP Finance", ["vp finance"]),
        ]),
        ("incident_comms_plan.docx", "Incident Communications Plan", [
            ("Status Page", "External status page updates must be posted within 15 minutes of confirming a Sev-1.", "Within how many minutes must the external status page be updated for a Sev-1?", "15 minutes", ["15"]),
            ("Postmortem", "Blameless postmortems are published internally within 48 business hours of resolution.", "Within how many business hours must blameless postmortems be published?", "48 business hours", ["48"]),
        ]),
        ("office_safety_manual.docx", "Office Safety Manual", [
            ("Badge Access", "Visitor badges expire at 18:00 local time and require an employee escort.", "At what local time do visitor badges expire?", "18:00", ["18:00"]),
            ("Assembly Point", "Primary fire evacuation assembly point for HQ is Plaza North Sector B.", "What is the primary fire evacuation assembly point for HQ?", "Plaza North Sector B", ["plaza north sector b"]),
        ]),
        ("data_classification.docx", "Data Classification Standard", [
            ("Restricted", "Customer SSNs and payment PANs are classified as Level-4 Restricted data.", "What classification level applies to customer SSNs and payment PANs?", "Level-4 Restricted", ["level-4"]),
            ("Retention", "Level-2 Internal logs are purged automatically after 180 days.", "After how many days are Level-2 Internal logs purged?", "180 days", ["180"]),
        ]),
        ("partner_onboarding.docx", "Partner Onboarding Guide", [
            ("Sandbox", "Partner sandbox API credentials are provisioned via partner-portal.example with 1000 req/min quota.", "What is the partner sandbox API quota?", "1000 req/min", ["1000"]),
            ("Support", "Dedicated partner Slack channels are staffed Monday to Friday 09:00-17:00 EST.", "During what hours EST are dedicated partner Slack channels staffed?", "09:00-17:00 EST", ["09:00", "17:00"]),
            ("Certification", "Partners must pass the annual API v3 integration certification before production go-live.", "Which API version certification must partners pass before go-live?", "API v3", ["v3"]),
        ]),
    ]
    for fn, title, items in docx_specs:
        secs = []
        for idx, (hdr, fact, q_txt, gt, kws) in enumerate(items, 1):
            secs.append((hdr, [
                f"Section {idx} overview: standard corporate governance and documentation guidelines apply.",
                fact,
                "Please consult the compliance team for any exceptions to this policy.",
            ]))
            qs.append({"id": f"q_{qid:03d}", "format": "docx", "expected_doc": fn, "question": q_txt, "ground_truth": gt, "expected_keywords": kws, "answerable": True})
            qid += 1
        docs[fn] = _make_docx(title, secs)

    # 8 CSVs (wide + standard, 2-3 questions each -> 20 CSV questions: 10 row + 10 SQL agg)
    csv_1 = (
        "emp_id,name,dept,location,level,salary_usd,bonus_pct,manager,start_year,remote\n"
        "E101,Ava Chen,Engineering,SF,L5,195000,15,Marcus Hill,2022,no\n"
        "E102,Liam Patel,Engineering,NYC,L6,225000,20,Marcus Hill,2021,yes\n"
        "E103,Nora Diaz,Product,SF,L5,180000,15,Claire Wu,2023,no\n"
        "E104,Omar Khan,Security,Austin,L6,215000,18,Priya Rao,2020,yes\n"
        "E105,Zoe Park,Product,NYC,L4,155000,10,Claire Wu,2024,yes\n"
        "E106,Evan Brooks,Security,SF,L5,190000,15,Priya Rao,2022,no\n"
    )
    csv_2 = (
        "sku,product,category,region,warehouse,unit_cost,stock_qty,reorder_pt,supplier,status\n"
        "SK-01,Router-X1,network,NA,wh-west,140,85,20,CiscoNet,active\n"
        "SK-02,Switch-24P,network,EMEA,wh-eu,220,40,15,CiscoNet,active\n"
        "SK-03,NVMe-4TB,storage,NA,wh-east,310,120,30,Kioxia,active\n"
        "SK-04,PSU-850W,power,APAC,wh-sg,95,60,25,DeltaTech,active\n"
        "SK-05,Rack-42U,chassis,EMEA,wh-eu,780,12,5,Rittal,active\n"
    )
    csv_3 = (
        "cluster_id,env,region,vcpus,ram_gb,monthly_cost,owner\n"
        "cl-prod-1,prod,us-east-1,64,256,4200,platform\n"
        "cl-prod-2,prod,eu-central-1,32,128,2400,platform\n"
        "cl-stg-1,staging,us-west-2,16,64,950,qa\n"
        "cl-ml-1,prod,us-east-1,128,512,9800,ml\n"
    )
    csv_4 = (
        "ticket_id,customer,severity,component,hours_open,assignee\n"
        "TK-901,Acme,P1,auth,3,Maya\n"
        "TK-902,Globex,P2,billing,14,Carlos\n"
        "TK-903,Initech,P1,search,5,Priya\n"
        "TK-904,Umbrella,P3,ui,42,Elena\n"
    )
    csv_5 = (
        "campaign_id,channel,region,spend_usd,leads,conversions\n"
        "CMP-1,search,NA,12000,450,38\n"
        "CMP-2,social,EMEA,8500,320,19\n"
        "CMP-3,events,NA,24000,610,55\n"
        "CMP-4,email,APAC,3100,190,14\n"
    )
    csv_6 = (
        "grant_id,holder,shares,vested_shares,cliff_months\n"
        "GR-01,Alice,10000,7500,12\n"
        "GR-02,Bob,8000,4000,12\n"
        "GR-03,Carol,15000,15000,12\n"
    )
    csv_7 = (
        "asset_id,hostname,os,region,patch_cycle\n"
        "AS-11,web-01,Ubuntu 24.04,us-east-1,weekly\n"
        "AS-12,db-01,Debian 12,eu-central-1,monthly\n"
        "AS-13,cache-01,Alpine 3.20,us-west-2,weekly\n"
    )
    csv_8 = (
        "invoice_no,vendor,quarter,amount_usd,paid\n"
        "INV-701,Datadog,Q4,18500,yes\n"
        "INV-702,Snowflake,Q4,27400,yes\n"
        "INV-703,Cloudflare,Q4,6200,no\n"
    )
    for fn, raw in [
        ("hr_roster_wide.csv", csv_1), ("hw_inventory_wide.csv", csv_2),
        ("k8s_clusters.csv", csv_3), ("support_tickets.csv", csv_4),
        ("marketing_q4.csv", csv_5), ("equity_grants.csv", csv_6),
        ("server_assets.csv", csv_7), ("q4_invoices.csv", csv_8),
    ]:
        docs[fn] = raw.encode("utf-8")

    csv_qs = [
        ("hr_roster_wide.csv", "What is Omar Khan's salary_usd in hr_roster_wide.csv?", "215000", ["215000"]),
        ("hr_roster_wide.csv", "What is the total salary_usd for Engineering in hr_roster_wide.csv?", "420000", ["420000", "420,000"]),
        ("hr_roster_wide.csv", "How many employees are in SF in hr_roster_wide.csv?", "3", ["3"]),
        ("hw_inventory_wide.csv", "Who is the supplier for NVMe-4TB in hw_inventory_wide.csv?", "Kioxia", ["kioxia"]),
        ("hw_inventory_wide.csv", "What is the total stock_qty across EMEA in hw_inventory_wide.csv?", "52", ["52"]),
        ("hw_inventory_wide.csv", "Which product has the highest unit_cost in hw_inventory_wide.csv?", "Rack-42U", ["rack-42u"]),
        ("k8s_clusters.csv", "What is the total monthly_cost for region us-east-1 in k8s_clusters.csv?", "14000", ["14000", "14,000"]),
        ("k8s_clusters.csv", "How many vcpus does cl-prod-2 have in k8s_clusters.csv?", "32", ["32"]),
        ("support_tickets.csv", "Who is assigned to TK-903 in support_tickets.csv?", "Priya", ["priya"]),
        ("support_tickets.csv", "How many P1 tickets are in support_tickets.csv?", "2", ["2"]),
        ("support_tickets.csv", "What is the total hours_open for P1 tickets in support_tickets.csv?", "8", ["8"]),
        ("marketing_q4.csv", "What is the total spend_usd for region NA in marketing_q4.csv?", "36000", ["36000", "36,000"]),
        ("marketing_q4.csv", "Which channel is CMP-4 in marketing_q4.csv?", "email", ["email"]),
        ("equity_grants.csv", "How many vested_shares does Alice have in equity_grants.csv?", "7500", ["7500", "7,500"]),
        ("equity_grants.csv", "What is the total shares across all grants in equity_grants.csv?", "33000", ["33000", "33,000"]),
        ("server_assets.csv", "What OS is running on db-01 in server_assets.csv?", "Debian 12", ["debian 12"]),
        ("server_assets.csv", "How many assets have patch_cycle weekly in server_assets.csv?", "2", ["2"]),
        ("q4_invoices.csv", "What is the amount_usd for Snowflake in q4_invoices.csv?", "27400", ["27400", "27,400"]),
        ("q4_invoices.csv", "What is the total amount_usd for paid yes invoices in q4_invoices.csv?", "45900", ["45900", "45,900"]),
        ("q4_invoices.csv", "Which vendor has invoice_no INV-703 in q4_invoices.csv?", "Cloudflare", ["cloudflare"]),
    ]
    for fn, q_txt, gt, kws in csv_qs:
        qs.append({"id": f"q_{qid:03d}", "format": "csv", "expected_doc": fn, "question": q_txt, "ground_truth": gt, "expected_keywords": kws, "answerable": True})
        qid += 1

    # 8 Markdowns (2-3 questions each -> 20 MD questions)
    md_specs = [
        ("runbook_kafka.md", "# Kafka Ops Runbook\n## Partitions\nDefault topic partition count is 24 with replication factor 3.\n## Retention\nLog retention is 168 hours (7 days).\n## Consumer Lag\nPage on-call if consumer lag exceeds 50000 messages.\n", [
            ("What is the default Kafka topic partition count in runbook_kafka.md?", "24", ["24"]),
            ("What consumer lag threshold pages on-call in runbook_kafka.md?", "50000", ["50000"]),
            ("What is the Kafka log retention in hours?", "168 hours", ["168"]),
        ]),
        ("runbook_postgres.md", "# Postgres Runbook\n## Connections\nPgBouncer max_client_conn is set to 2000.\n## Vacuum\nAutovacuum scale factor is tuned to 0.05 on ledger tables.\n## Backups\npgBackRest full backups run Sunday 01:00 UTC.\n", [
            ("What is PgBouncer max_client_conn in runbook_postgres.md?", "2000", ["2000"]),
            ("What is the autovacuum scale factor on ledger tables?", "0.05", ["0.05"]),
            ("When do pgBackRest full backups run?", "Sunday 01:00 UTC", ["01:00"]),
        ]),
        ("runbook_redis.md", "# Redis Cache Runbook\n## Memory\nmaxmemory-policy is allkeys-lru with 16 GB ceiling.\n## Persistence\nAOF fsync runs everysec.\n", [
            ("What is the Redis maxmemory-policy in runbook_redis.md?", "allkeys-lru", ["allkeys-lru"]),
            ("What AOF fsync mode does Redis use?", "everysec", ["everysec"]),
        ]),
        ("api_versioning_guide.md", "# API Versioning Guide\n## Deprecation\nDeprecated API versions are supported for 12 months after sunset notice.\n## Header\nClients must pass `X-API-Version: 2026-09`.\n", [
            ("For how many months are deprecated API versions supported?", "12 months", ["12"]),
            ("Which header must API clients pass for versioning?", "X-API-Version: 2026-09", ["x-api-version", "2026-09"]),
        ]),
        ("terraform_standards.md", "# Terraform Standards\n## State\nRemote state is stored in S3 bucket `tf-state-prod-991` with DynamoDB locking.\n## Modules\nMinimum Terraform CLI version is 1.9.0.\n", [
            ("What S3 bucket stores Terraform remote state?", "tf-state-prod-991", ["tf-state-prod-991"]),
            ("What is the minimum Terraform CLI version?", "1.9.0", ["1.9.0"]),
        ]),
        ("observability_slo.md", "# Service SLOs\n## Checkout\nCheckout API latency p99 target is 320 ms over 28 days.\n## Search\nSearch API availability target is 99.95%.\n", [
            ("What is the Checkout API p99 latency target in observability_slo.md?", "320 ms", ["320"]),
            ("What is the Search API availability target?", "99.95%", ["99.95%"]),
        ]),
        ("release_checklist.md", "# Release Checklist\n## Freeze\nProduction deploy freeze begins December 22 at 17:00 UTC.\n## Rollback\nCanary rollback command is `deployctl abort --canary`.\n", [
            ("When does the production deploy freeze begin in release_checklist.md?", "December 22 at 17:00 UTC", ["december 22", "17:00"]),
            ("What command aborts a canary deployment?", "deployctl abort --canary", ["deployctl abort"]),
        ]),
        ("zero_trust_ssh.md", "# Zero-Trust SSH\n## Certificates\nShort-lived SSH certificates expire after 4 hours.\n## Bastion\nBastion hostname is `bastion.internal.example` on port 2222.\n## MFA\nYubiKey touch is required for every root escalation.\n", [
            ("After how many hours do short-lived SSH certificates expire?", "4 hours", ["4"]),
            ("What port does the SSH bastion listen on?", "2222", ["2222"]),
            ("What hardware device is required for root escalation?", "YubiKey", ["yubikey"]),
            ("What is the SSH bastion hostname?", "bastion.internal.example", ["bastion.internal.example"]),
        ]),
    ]
    for fn, content, items in md_specs:
        docs[fn] = content.encode("utf-8")
        for q_txt, gt, kws in items:
            qs.append({"id": f"q_{qid:03d}", "format": "md", "expected_doc": fn, "question": q_txt, "ground_truth": gt, "expected_keywords": kws, "answerable": True})
            qid += 1

    # 20 Unanswerable questions
    unans_qs = [
        "What is the Wi-Fi password for the HQ guest network in office_safety_manual.docx?",
        "Which Kubernetes CNI plugin does k8s_clusters.csv use?",
        "What is the CEO's salary in hr_roster_wide.csv?",
        "What port does Borealis Object Store use for FTP transfers?",
        "Which insurance carrier underwrites HR dental plans in hr_benefits_2026.docx?",
        "What is the Redis Sentinel quorum count in runbook_redis.md?",
        "How much did marketing_q4.csv spend on TV commercials?",
        "What is the Draco CI/CD Windows runner GPU model?",
        "Who is the vendor contact phone number for CiscoNet in hw_inventory_wide.csv?",
        "What is the Kafka Zookeeper heap size in runbook_kafka.md?",
        "What is the SLA penalty percentage in electra_billing_engine.pdf?",
        "Which S3 Glacier tier does pgBackRest use in runbook_postgres.md?",
        "What is the Falcon Edge CDN IPv6 BGP ASN?",
        "How many PTO days do interns receive in hr_benefits_2026.docx?",
        "What is the equity strike price for Alice in equity_grants.csv?",
        "Which browser version is required for partner-portal.example?",
        "What is the Cygnus ML Platform training budget for Q1 2027?",
        "Who approved invoice INV-702 in q4_invoices.csv?",
        "What is the Terraform state KMS key ARN in terraform_standards.md?",
        "What is the Atlas API Gateway WebSocket frame size limit?",
    ]
    for uq in unans_qs:
        qs.append({"id": f"q_{qid:03d}", "format": "none", "expected_doc": None, "question": uq, "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False})
        qid += 1

    assert len(docs) == 32
    assert len(qs) == 100
    return docs, qs


def main() -> None:
    docs, qs = build_32_docs_and_100_questions()
    ds_path = ROOT / "evals" / "rag_32docs_100q.json"
    ds_path.write_text(json.dumps(qs, indent=2))
    h = hashlib.sha256(ds_path.read_bytes()).hexdigest()
    (ROOT / "evals" / "rag_32docs_100q.sha256").write_text(f"{h}  evals/rag_32docs_100q.json\n")
    print(f"Hashed {len(qs)} questions across {len(docs)} docs -> sha256={h}", flush=True)

    with tempfile.TemporaryDirectory() as td:
        rt = build_runtime(db_path=f"{td}/b.db", chroma_dir=f"{td}/ch", audit_db_path=f"{td}/a.db")
        reset_runtime(rt)
        client = TestClient(app)

        t_idx0 = time.monotonic()
        for fn, raw in docs.items():
            r = client.post("/api/rag/upload", files={"file": (fn, raw, "application/octet-stream")})
            assert r.status_code == 200, f"Upload failed {fn}: {r.text}"
        reindex_ms = round((time.monotonic() - t_idx0) * 1000.0, 2)

        records = []
        for q in qs:
            t0 = time.monotonic()
            r = client.post("/api/rag/answer", json={"query": q["question"], "limit": 5, "model_tier": "tier2"})
            lat_ms = round((time.monotonic() - t0) * 1000.0, 2)
            data = r.json() if r.status_code == 200 else {}
            ans = data.get("answer", "")
            hits = data.get("hits", [])
            sql_res = data.get("sql_result")
            appended_by_code = bool(data.get("citation_appended_by_code", False))

            if q["answerable"]:
                # Recall@5
                if sql_res and q["expected_doc"] in (sql_res.get("source_doc") or ""):
                    hit_recall = any(kw.lower() in json.dumps(sql_res).lower() for kw in q["expected_keywords"])
                else:
                    hit_recall = any(
                        q["expected_doc"] in (h.get("title") or "")
                        and any(kw.lower() in (h.get("content") or "").lower() for kw in q["expected_keywords"])
                        for h in hits
                    )
                correct = any(kw.lower() in ans.lower() for kw in q["expected_keywords"]) and not is_refusal(ans)
                # Chunk-grounded citation: answer cites expected_doc AND cited doc's chunk/SQL supports the answer
                cited_name = check_citation(ans, q["expected_doc"])
                if sql_res and q["expected_doc"] in (sql_res.get("source_doc") or ""):
                    chunk_supports = any(kw.lower() in json.dumps(sql_res).lower() for kw in q["expected_keywords"])
                else:
                    cited_chunks = [h for h in hits if q["expected_doc"] in (h.get("title") or "")]
                    chunk_supports = any(
                        any(kw.lower() in (h.get("content") or "").lower() for kw in q["expected_keywords"])
                        for h in cited_chunks
                    )
                cited_ok = bool(correct and cited_name and chunk_supports)
                refused = False
            else:
                hit_recall = None
                refused = is_refusal(ans)
                correct = refused
                cited_ok = None

            records.append({
                "id": q["id"],
                "format": q["format"],
                "answerable": q["answerable"],
                "recall_at_5": hit_recall,
                "correct": correct,
                "citation_grounded_ok": cited_ok,
                "citation_appended_by_code": appended_by_code,
                "refused": refused if not q["answerable"] else None,
                "latency_ms": lat_ms,
                "answer": ans[:200],
            })

    ans_recs = [r for r in records if r["answerable"]]
    unans_recs = [r for r in records if not r["answerable"]]
    non_refused_ans = [r for r in ans_recs if r["correct"]]
    by_format = {}
    for fmt in ("pdf", "docx", "csv", "md", "none"):
        sub = [r for r in records if r["format"] == fmt]
        entry = {
            "count": len(sub),
            "correctness": round(sum(1 for r in sub if r["correct"]) / len(sub), 4),
            "median_latency_ms": round(statistics.median(r["latency_ms"] for r in sub), 2),
        }
        if fmt != "none":
            entry["recall_at_5"] = round(sum(1 for r in sub if r["recall_at_5"]) / len(sub), 4)
            entry["citation_grounded_ok"] = round(sum(1 for r in sub if r["citation_grounded_ok"]) / len(sub), 4)
        else:
            entry["refusal_accuracy"] = round(sum(1 for r in sub if r["refused"]) / len(sub), 4)
        by_format[fmt] = entry

    summary = {
        "docs_count": len(docs),
        "questions_count": len(qs),
        "sha256": h,
        "reindex_ms": reindex_ms,
        "recall_at_5": round(sum(1 for r in ans_recs if r["recall_at_5"]) / len(ans_recs), 4),
        "answerable_correctness": round(sum(1 for r in ans_recs if r["correct"]) / len(ans_recs), 4),
        "overall_correctness": round(sum(1 for r in records if r["correct"]) / len(records), 4),
        "citation_grounded_correctness": round(sum(1 for r in ans_recs if r["citation_grounded_ok"]) / len(ans_recs), 4),
        "appended_by_code_count": sum(1 for r in non_refused_ans if r["citation_appended_by_code"]),
        "appended_by_code_total": len(non_refused_ans),
        "refusal_accuracy": round(sum(1 for r in unans_recs if r["refused"]) / len(unans_recs), 4),
        "median_latency_ms": round(statistics.median(r["latency_ms"] for r in records), 2),
        "by_format": by_format,
    }
    out = ROOT / "evals" / "results_20261216_rag" / "heldout_32docs_100q.json"
    out.write_text(json.dumps({"summary": summary, "records": records}, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
