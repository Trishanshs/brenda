"""Generate evals/rag_eval_100.json (hashed) and evals/rag_dev_50.json before any code edits."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any, Dict, List

from rag_corpus import build_eval_corpus


def _load_csv_rows(raw: bytes) -> List[Dict[str, str]]:
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))


def main() -> None:
    corpus = build_eval_corpus()
    cloud = _load_csv_rows(corpus["q4_cloud_spend.csv"])
    sales = _load_csv_rows(corpus["sales_pipeline_q4.csv"])

    # Exact computed CSV ground truths for totals/filters
    cloud_total = sum(int(r["monthly_usd"]) for r in cloud)
    cloud_us_east_1 = sum(int(r["monthly_usd"]) for r in cloud if r["region"] == "us-east-1")
    cloud_us_west_2 = sum(int(r["monthly_usd"]) for r in cloud if r["region"] == "us-west-2")
    cloud_staging_cnt = sum(1 for r in cloud if r["tier"] == "staging")
    cloud_staging_sum = sum(int(r["monthly_usd"]) for r in cloud if r["tier"] == "staging")
    cloud_security_sum = sum(int(r["monthly_usd"]) for r in cloud if r["team"] == "security")
    cloud_maya_cnt = sum(1 for r in cloud if r["owner"] == "Maya Lin")
    cloud_maya_sum = sum(int(r["monthly_usd"]) for r in cloud if r["owner"] == "Maya Lin")
    cloud_payments_sum = sum(int(r["monthly_usd"]) for r in cloud if r["team"] == "payments")
    cloud_eu_central_cnt = sum(1 for r in cloud if r["region"] == "eu-central-1")
    cloud_max_row = max(cloud, key=lambda r: int(r["monthly_usd"]))
    cloud_min_row = min(cloud, key=lambda r: int(r["monthly_usd"]))

    sales_total_arr = sum(int(r["arr_usd"]) for r in sales)
    sales_won_arr = sum(int(r["arr_usd"]) for r in sales if r["stage"] == "closed_won")
    sales_won_cnt = sum(1 for r in sales if r["stage"] == "closed_won")
    sales_na_won_arr = sum(int(r["arr_usd"]) for r in sales if r["region"] == "NA" and r["stage"] == "closed_won")
    sales_emea_sum = sum(int(r["arr_usd"]) for r in sales if r["region"] == "EMEA")
    sales_alice_won_arr = sum(int(r["arr_usd"]) for r in sales if r["owner"] == "Alice Mercer" and r["stage"] == "closed_won")
    sales_hana_cnt = sum(1 for r in sales if r["owner"] == "Hana Mori")
    sales_max_deal = max(sales, key=lambda r: int(r["arr_usd"]))

    eval_100: List[Dict[str, Any]] = [
        # ── PDF (21) ─────────────────────────────────────────────────────────
        {"id": "ev_001", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 1, "question": "What port does Aurora use for gRPC OpenTelemetry span ingestion?", "ground_truth": "4317", "expected_keywords": ["4317"], "answerable": True},
        {"id": "ev_002", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 1, "question": "What port does Aurora use for HTTP/protobuf ingestion?", "ground_truth": "4318", "expected_keywords": ["4318"], "answerable": True},
        {"id": "ev_003", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 1, "question": "Aurora ring buffer capacity", "ground_truth": "65536 events per worker shard", "expected_keywords": ["65536"], "answerable": True},
        {"id": "ev_004", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 1, "question": "What compression algorithm and level does Aurora primary storage use?", "ground_truth": "Zstandard level 3", "expected_keywords": ["zstandard", "3"], "answerable": True},
        {"id": "ev_005", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 1, "question": "What is the maximum RPC frame span batch size and payload ceiling in Aurora?", "ground_truth": "4096 spans and 10 MB", "expected_keywords": ["4096", "10 mb"], "answerable": True},
        {"id": "ev_006", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 2, "question": "How long are hot tier traces retained in Aurora before moving to cold storage?", "ground_truth": "14 days", "expected_keywords": ["14"], "answerable": True},
        {"id": "ev_007", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 2, "question": "Where and for how long is Aurora warm tier index metadata kept?", "ground_truth": "45 days in local RocksDB partitions", "expected_keywords": ["45", "rocksdb"], "answerable": True},
        {"id": "ev_008", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 2, "question": "Aurora compaction segment size", "ground_truth": "512 MB", "expected_keywords": ["512"], "answerable": True},
        {"id": "ev_009", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 2, "question": "When are GDPR deletion tombstone markers purged in Aurora?", "ground_truth": "Sunday 02:00 UTC full compaction", "expected_keywords": ["sunday", "02:00"], "answerable": True},
        {"id": "ev_010", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 3, "question": "After how many days do Aurora API keys expire and what command rotates them?", "ground_truth": "90 days, aurora-cli key rotate", "expected_keywords": ["90", "aurora-cli key rotate"], "answerable": True},
        {"id": "ev_011", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 3, "question": "What is the Enterprise tenant span rate cap in Aurora?", "ground_truth": "85000 spans/sec", "expected_keywords": ["85000"], "answerable": True},
        {"id": "ev_012", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 3, "question": "Aurora PagerDuty policy ID", "ground_truth": "PD-AURORA-9", "expected_keywords": ["pd-aurora-9"], "answerable": True},
        {"id": "ev_013", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 4, "question": "What is the per-node LRU cache size for Aurora trace-ID lookups?", "ground_truth": "2048 MB", "expected_keywords": ["2048"], "answerable": True},
        {"id": "ev_014", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 4, "question": "What is the default TraceQL query timeout and what flag bypasses it?", "ground_truth": "15 seconds, --allow-slow-scan", "expected_keywords": ["15", "allow-slow-scan"], "answerable": True},
        {"id": "ev_015", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 5, "question": "What are the RPO and RTO for Aurora cold S3 snapshot disaster recovery?", "ground_truth": "RPO 12 hours, RTO 45 minutes", "expected_keywords": ["12 hours", "45 minutes"], "answerable": True},
        {"id": "ev_016", "format": "pdf", "expected_doc": "meridian_incident_postmortem.pdf", "expected_page": 1, "question": "How long did the Meridian Payment Gateway outage on 2026-11-18 last?", "ground_truth": "38 minutes", "expected_keywords": ["38"], "answerable": True},
        {"id": "ev_017", "format": "pdf", "expected_doc": "meridian_incident_postmortem.pdf", "expected_page": 1, "question": "How many transactions were impacted by INC-2026-114?", "ground_truth": "19420", "expected_keywords": ["19420"], "answerable": True},
        {"id": "ev_018", "format": "pdf", "expected_doc": "meridian_incident_postmortem.pdf", "expected_page": 2, "question": "What was the hardcoded socket timeout in checkout-worker during the Meridian outage?", "ground_truth": "30000 ms", "expected_keywords": ["30000"], "answerable": True},
        {"id": "ev_019", "format": "pdf", "expected_doc": "meridian_incident_postmortem.pdf", "expected_page": 2, "question": "Which feature flag was disabled in eu-central-1 before the Meridian incident?", "ground_truth": "FF_POOL_JITTER", "expected_keywords": ["ff_pool_jitter"], "answerable": True},
        {"id": "ev_020", "format": "pdf", "expected_doc": "meridian_incident_postmortem.pdf", "expected_page": 3, "question": "At what UTC time did the on-call engineer enable CB_REDIS_STRICT?", "ground_truth": "14:21 UTC", "expected_keywords": ["14:21"], "answerable": True},
        {"id": "ev_021", "format": "pdf", "expected_doc": "meridian_incident_postmortem.pdf", "expected_page": 4, "question": "What is Meridian's monthly availability SLO and error budget?", "ground_truth": "99.95% SLO, 21.6 minutes per 30 days", "expected_keywords": ["99.95%", "21.6"], "answerable": True},

        # ── DOCX (21) ────────────────────────────────────────────────────────
        {"id": "ev_022", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the annual home-office stipend at Northstar Corp?", "ground_truth": "$1,250 USD", "expected_keywords": ["1,250", "1250"], "answerable": True},
        {"id": "ev_023", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "Northstar core collaboration hours", "ground_truth": "10:00 to 15:00 UTC, Tuesday through Thursday", "expected_keywords": ["10:00", "15:00"], "answerable": True},
        {"id": "ev_024", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "Within how many business days must new hires complete security onboarding at Northstar?", "ground_truth": "10 business days", "expected_keywords": ["10"], "answerable": True},
        {"id": "ev_025", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the daily domestic meal reimbursement cap at Northstar Corp?", "ground_truth": "$75 per day", "expected_keywords": ["75"], "answerable": True},
        {"id": "ev_026", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the daily international meal reimbursement cap at Northstar Corp?", "ground_truth": "$110 per day", "expected_keywords": ["110"], "answerable": True},
        {"id": "ev_027", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "How long must a flight be to qualify for Premium Economy at Northstar?", "ground_truth": "over 6 hours", "expected_keywords": ["6"], "answerable": True},
        {"id": "ev_028", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the nightly hotel rate cap in Tier-1 metro areas at Northstar?", "ground_truth": "$350", "expected_keywords": ["350"], "answerable": True},
        {"id": "ev_029", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "How many PTO days does an Engineer receive at Northstar Corp?", "ground_truth": "22 days", "expected_keywords": ["22"], "answerable": True},
        {"id": "ev_030", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the annual learning budget for a Director at Northstar Corp?", "ground_truth": "$3,500", "expected_keywords": ["3,500", "3500"], "answerable": True},
        {"id": "ev_031", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "How often do Executives get an equipment refresh at Northstar Corp?", "ground_truth": "Every 24 months", "expected_keywords": ["24"], "answerable": True},
        {"id": "ev_032", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "How many weeks of paid parental leave does Northstar Corp provide?", "ground_truth": "16 weeks", "expected_keywords": ["16"], "answerable": True},
        {"id": "ev_033", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "After how many years of tenure do Northstar employees qualify for a sabbatical and how long is it?", "ground_truth": "5 years of tenure for a 4-week paid sabbatical", "expected_keywords": ["5", "4-week", "4 week"], "answerable": True},
        {"id": "ev_034", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "What is the contract ID for the Cobalt Cloud Vendor SLA?", "ground_truth": "MSA-COBALT-2026", "expected_keywords": ["msa-cobalt-2026"], "answerable": True},
        {"id": "ev_035", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "When are Cobalt's scheduled maintenance windows and how much advance notice is required?", "ground_truth": "Sundays 03:00 to 05:00 UTC with 72 hours advance notice", "expected_keywords": ["03:00", "05:00", "72"], "answerable": True},
        {"id": "ev_036", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "Cobalt P1 Critical initial response", "ground_truth": "15 minutes", "expected_keywords": ["15 minutes"], "answerable": True},
        {"id": "ev_037", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "What is the target resolution time for a P2 High ticket in Cobalt SLA?", "ground_truth": "12 hours", "expected_keywords": ["12 hours"], "answerable": True},
        {"id": "ev_038", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "What is the update cadence for P3 Normal tickets with Cobalt?", "ground_truth": "Daily", "expected_keywords": ["daily"], "answerable": True},
        {"id": "ev_039", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "What invoice credit does Cobalt issue if monthly uptime falls between 99.90% and 99.99%?", "ground_truth": "10% monthly invoice credit", "expected_keywords": ["10%"], "answerable": True},
        {"id": "ev_040", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "What invoice credit does Cobalt issue if monthly uptime falls below 99.90%?", "ground_truth": "25% monthly invoice credit", "expected_keywords": ["25%"], "answerable": True},
        {"id": "ev_041", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "Within how many hours must Cobalt deliver a data breach notification?", "ground_truth": "24 hours", "expected_keywords": ["24"], "answerable": True},
        {"id": "ev_042", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "How many PTO days does a Manager receive at Northstar Corp?", "ground_truth": "25 days", "expected_keywords": ["25"], "answerable": True},

        # ── CSV (20: 10 row lookups + 10 totals/filters/aggregations) ────────
        {"id": "ev_043", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "Who owns the auth-gateway service in q4_cloud_spend.csv?", "ground_truth": "Maya Lin", "expected_keywords": ["maya lin"], "answerable": True},
        {"id": "ev_044", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "What is the monthly USD spend for billing-ledger?", "ground_truth": "2410", "expected_keywords": ["2410"], "answerable": True},
        {"id": "ev_045", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "Which region hosts the search-indexer service?", "ground_truth": "eu-central-1", "expected_keywords": ["eu-central-1"], "answerable": True},
        {"id": "ev_046", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "Who owns media-transcoder and what is its SLA percentage?", "ground_truth": "Kenji Sato, 99.50%", "expected_keywords": ["kenji sato", "99.5"], "answerable": True},
        {"id": "ev_047", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "What is the service_id for ml-feature-store?", "ground_truth": "svc-07", "expected_keywords": ["svc-07"], "answerable": True},
        {"id": "ev_048", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "Who owns canary-probe and what tier is it in?", "ground_truth": "Sora Kim, staging", "expected_keywords": ["sora kim", "staging"], "answerable": True},
        {"id": "ev_049", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "question": "What is the ARR USD and stage for Vanguard Retail in sales_pipeline_q4.csv?", "ground_truth": "210000, closed_won", "expected_keywords": ["210000", "closed_won"], "answerable": True},
        {"id": "ev_050", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "question": "Who owns the Kuroda Robotics deal and what is its close month?", "ground_truth": "Hana Mori, 2026-12", "expected_keywords": ["hana mori", "2026-12"], "answerable": True},
        {"id": "ev_051", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "question": "What is the deal_id for Redwood Bank?", "ground_truth": "deal-113", "expected_keywords": ["deal-113"], "answerable": True},
        {"id": "ev_052", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "question": "What stage is Zephyr Airlines in and what is its ARR?", "ground_truth": "proposal, 190000", "expected_keywords": ["proposal", "190000"], "answerable": True},
        # CSV totals & filters (SQL-routed in Step 3)
        {"id": "ev_053", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "is_csv_agg": True, "question": "What is the total monthly USD spend across all services in q4_cloud_spend.csv?", "ground_truth": str(cloud_total), "expected_keywords": [str(cloud_total), f"{cloud_total:,}"], "answerable": True},
        {"id": "ev_054", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "is_csv_agg": True, "question": "What is the total monthly USD spend for us-east-1 in q4_cloud_spend.csv?", "ground_truth": str(cloud_us_east_1), "expected_keywords": [str(cloud_us_east_1), f"{cloud_us_east_1:,}"], "answerable": True},
        {"id": "ev_055", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "is_csv_agg": True, "question": "How many staging tier services are in q4_cloud_spend.csv and what is their total monthly USD spend?", "ground_truth": f"{cloud_staging_cnt} services, {cloud_staging_sum} USD", "expected_keywords": [str(cloud_staging_cnt), str(cloud_staging_sum)], "answerable": True},
        {"id": "ev_056", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "is_csv_agg": True, "question": "What is the total monthly USD spend for the security team in q4_cloud_spend.csv?", "ground_truth": str(cloud_security_sum), "expected_keywords": [str(cloud_security_sum), f"{cloud_security_sum:,}"], "answerable": True},
        {"id": "ev_057", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "is_csv_agg": True, "question": "How many services does Maya Lin own in q4_cloud_spend.csv and what is their combined monthly spend?", "ground_truth": f"{cloud_maya_cnt} services, {cloud_maya_sum} USD", "expected_keywords": [str(cloud_maya_cnt), str(cloud_maya_sum)], "answerable": True},
        {"id": "ev_058", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "is_csv_agg": True, "question": "Which service has the highest monthly USD spend in q4_cloud_spend.csv?", "ground_truth": f"{cloud_max_row['service_name']} ({cloud_max_row['monthly_usd']})", "expected_keywords": [cloud_max_row["service_name"]], "answerable": True},
        {"id": "ev_059", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "is_csv_agg": True, "question": "What is the total ARR USD of all closed_won deals in sales_pipeline_q4.csv?", "ground_truth": str(sales_won_arr), "expected_keywords": [str(sales_won_arr), f"{sales_won_arr:,}"], "answerable": True},
        {"id": "ev_060", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "is_csv_agg": True, "question": "How many closed_won deals are in sales_pipeline_q4.csv?", "ground_truth": str(sales_won_cnt), "expected_keywords": [str(sales_won_cnt)], "answerable": True},
        {"id": "ev_061", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "is_csv_agg": True, "question": "What is the total ARR USD for closed_won deals in region NA in sales_pipeline_q4.csv?", "ground_truth": str(sales_na_won_arr), "expected_keywords": [str(sales_na_won_arr), f"{sales_na_won_arr:,}"], "answerable": True},
        {"id": "ev_062", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "is_csv_agg": True, "question": "What is the total ARR USD across all EMEA deals in sales_pipeline_q4.csv?", "ground_truth": str(sales_emea_sum), "expected_keywords": [str(sales_emea_sum), f"{sales_emea_sum:,}"], "answerable": True},

        # ── Markdown (18) ────────────────────────────────────────────────────
        {"id": "ev_063", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What port does the Project Kestrel control plane API listen on?", "ground_truth": "9443", "expected_keywords": ["9443"], "answerable": True},
        {"id": "ev_064", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What port exposes the Project Kestrel /metrics endpoint?", "ground_truth": "9444", "expected_keywords": ["9444"], "answerable": True},
        {"id": "ev_065", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "When does the Kestrel /readyz endpoint return HTTP 200?", "ground_truth": "When all 3 Raft peers are synced", "expected_keywords": ["3 raft peers", "raft"], "answerable": True},
        {"id": "ev_066", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What 5xx error rate triggers a SEV-2 alert in Project Kestrel?", "ground_truth": "1.5% for 5 minutes", "expected_keywords": ["1.5%"], "answerable": True},
        {"id": "ev_067", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What p99 latency threshold triggers a SEV-1 alert in Project Kestrel?", "ground_truth": "850ms", "expected_keywords": ["850"], "answerable": True},
        {"id": "ev_068", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What queue depth triggers a SEV-1 alert in Project Kestrel?", "ground_truth": "10000", "expected_keywords": ["10000"], "answerable": True},
        {"id": "ev_069", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "Kestrel rollback command", "ground_truth": "kestrelctl rollback --env prod --revision prev", "expected_keywords": ["kestrelctl rollback"], "answerable": True},
        {"id": "ev_070", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "Who is the Q4 release captain for Project Kestrel?", "ground_truth": "Jordan Alvarez", "expected_keywords": ["jordan alvarez"], "answerable": True},
        {"id": "ev_071", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "How long do Project Kestrel canary deployments bake and at what traffic percentage?", "ground_truth": "20 minutes at 5% traffic", "expected_keywords": ["20", "5%"], "answerable": True},
        {"id": "ev_072", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "After how many hours of inactivity do Flint user sessions expire?", "ground_truth": "8 hours", "expected_keywords": ["8 hours"], "answerable": True},
        {"id": "ev_073", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "What is the absolute maximum session lifetime in Flint?", "ground_truth": "24 hours", "expected_keywords": ["24 hours"], "answerable": True},
        {"id": "ev_074", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "What authentication method is mandatory for production SSH bastion access in Flint?", "ground_truth": "WebAuthn hardware keys", "expected_keywords": ["webauthn"], "answerable": True},
        {"id": "ev_075", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "What password hashing algorithm and memory cost does Flint use?", "ground_truth": "Argon2id with 65536 KiB", "expected_keywords": ["argon2id", "65536"], "answerable": True},
        {"id": "ev_076", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "What is the rate limit on public API endpoints in Flint?", "ground_truth": "120 requests per minute per IP", "expected_keywords": ["120"], "answerable": True},
        {"id": "ev_077", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "What is the rate limit on authenticated /api/chat endpoints?", "ground_truth": "60 requests per minute per user", "expected_keywords": ["60"], "answerable": True},
        {"id": "ev_078", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "How long is an account locked after failed login attempts in Flint?", "ground_truth": "15 minutes after 5 consecutive failures", "expected_keywords": ["15 minutes", "5"], "answerable": True},
        {"id": "ev_079", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "How often do TLS leaf certificates renew via ACME in Flint?", "ground_truth": "every 30 days", "expected_keywords": ["30 days"], "answerable": True},
        {"id": "ev_080", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "How often do database encryption keys (DEKs) rotate and what tool runs secret scanning in CI?", "ground_truth": "Every 180 days; gitleaks", "expected_keywords": ["180", "gitleaks"], "answerable": True},

        # ── Unanswerable (20) ────────────────────────────────────────────────
        {"id": "ev_081", "format": "none", "expected_doc": None, "question": "What is the CEO's personal phone number at Northstar Corp?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_082", "format": "none", "expected_doc": None, "question": "What GPU model does the Aurora Telemetry Engine require for trace compression?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_083", "format": "none", "expected_doc": None, "question": "What is the monthly spend for the quantum-router service in q4_cloud_spend.csv?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_084", "format": "none", "expected_doc": None, "question": "Which Slack channel is used for Northstar Corp's payroll inquiries?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_085", "format": "none", "expected_doc": None, "question": "What is the Kubernetes Helm chart version for Project Kestrel?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_086", "format": "none", "expected_doc": None, "question": "What was the total financial compensation paid to customers after INC-2026-114?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_087", "format": "none", "expected_doc": None, "question": "What is the Cobalt SLA target resolution time for P0 Emergency tickets?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_088", "format": "none", "expected_doc": None, "question": "What is the annual dental insurance allowance at Northstar Corp?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_089", "format": "none", "expected_doc": None, "question": "What Kafka topic name does Aurora use for dead-letter spans?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_090", "format": "none", "expected_doc": None, "question": "What is the discount percentage offered to Redwood Bank in sales_pipeline_q4.csv?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_091", "format": "none", "expected_doc": None, "question": "Who is the VP of Engineering who approves Premium Economy flights at Northstar?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_092", "format": "none", "expected_doc": None, "question": "What AWS region hosts Cobalt's backup control plane?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_093", "format": "none", "expected_doc": None, "question": "What is the JWT signing algorithm used by Flint's mobile app?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_094", "format": "none", "expected_doc": None, "question": "What was the peak CPU utilization on shard-eu-03 during the Meridian outage?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_095", "format": "none", "expected_doc": None, "question": "What is the annual budget for Project Kestrel in 2027?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_096", "format": "none", "expected_doc": None, "question": "How many vacation days do contractors receive at Northstar Corp?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_097", "format": "none", "expected_doc": None, "question": "What is the PostgreSQL version running in q4_cloud_spend.csv?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_098", "format": "none", "expected_doc": None, "question": "What is the SOC 2 auditor firm name in flint_security_handbook.md?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_099", "format": "none", "expected_doc": None, "question": "What is the commission rate for Alice Mercer in sales_pipeline_q4.csv?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "ev_100", "format": "none", "expected_doc": None, "question": "What is the minimum Node.js version required for Project Kestrel?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
    ]

    dev_50: List[Dict[str, Any]] = [
        # ── PDF (10) ─────────────────────────────────────────────────────────
        {"id": "dev_001", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 1, "question": "How often does Aurora flush its ring buffer?", "ground_truth": "250 milliseconds", "expected_keywords": ["250"], "answerable": True},
        {"id": "dev_002", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 1, "question": "Which TLS version and cipher suite does Aurora prefer for external collectors?", "ground_truth": "TLS 1.3 and TLS_AES_256_GCM_SHA384", "expected_keywords": ["1.3", "tls_aes_256_gcm_sha384"], "answerable": True},
        {"id": "dev_003", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 2, "question": "How often does Aurora compaction run?", "ground_truth": "every 6 hours", "expected_keywords": ["6 hours"], "answerable": True},
        {"id": "dev_004", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 2, "question": "What is the maximum query fan-out across Aurora shards?", "ground_truth": "32 concurrent workers", "expected_keywords": ["32"], "answerable": True},
        {"id": "dev_005", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 3, "question": "What is the Standard tier span cap per tenant in Aurora?", "ground_truth": "12000 spans per second", "expected_keywords": ["12000"], "answerable": True},
        {"id": "dev_006", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 3, "question": "How are Aurora control-plane audit logs signed and how long are they retained?", "ground_truth": "Ed25519, 365 days", "expected_keywords": ["ed25519", "365"], "answerable": True},
        {"id": "dev_007", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 4, "question": "When does the Aurora cross-region replication lag alert fire?", "ground_truth": "exceeds 180 seconds", "expected_keywords": ["180"], "answerable": True},
        {"id": "dev_008", "format": "pdf", "expected_doc": "aurora_architecture_spec.pdf", "expected_page": 5, "question": "What is the minimum production node sizing for Aurora?", "ground_truth": "8 vCPU, 32 GB RAM, 1 TB NVMe RAID-1", "expected_keywords": ["8 vcpu", "32 gb"], "answerable": True},
        {"id": "dev_009", "format": "pdf", "expected_doc": "meridian_incident_postmortem.pdf", "expected_page": 1, "question": "Who were the Incident Commander and Scribe for INC-2026-114?", "ground_truth": "Nadia Okafor and Marcus Chen", "expected_keywords": ["nadia okafor", "marcus chen"], "answerable": True},
        {"id": "dev_010", "format": "pdf", "expected_doc": "meridian_incident_postmortem.pdf", "expected_page": 4, "question": "When are Meridian's monthly chaos failover drills scheduled?", "ground_truth": "every third Thursday at 16:00 UTC", "expected_keywords": ["third thursday", "16:00"], "answerable": True},

        # ── DOCX (10) ────────────────────────────────────────────────────────
        {"id": "dev_011", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "Within how many business days is the Northstar home-office stipend reimbursed?", "ground_truth": "14 business days", "expected_keywords": ["14"], "answerable": True},
        {"id": "dev_012", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the standard city nightly hotel rate cap at Northstar?", "ground_truth": "$240", "expected_keywords": ["240"], "answerable": True},
        {"id": "dev_013", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "How many PTO days does a Director receive at Northstar?", "ground_truth": "28", "expected_keywords": ["28"], "answerable": True},
        {"id": "dev_014", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the equipment refresh cycle for a Director at Northstar?", "ground_truth": "Every 30 months", "expected_keywords": ["30"], "answerable": True},
        {"id": "dev_015", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the learning budget for an Executive at Northstar?", "ground_truth": "$5,000", "expected_keywords": ["5,000", "5000"], "answerable": True},
        {"id": "dev_016", "format": "docx", "expected_doc": "northstar_hr_policy.docx", "question": "What is the learning budget for an Engineer at Northstar?", "ground_truth": "$2,000", "expected_keywords": ["2,000", "2000"], "answerable": True},
        {"id": "dev_017", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "What is the target resolution time for a P1 Critical ticket with Cobalt?", "ground_truth": "4 hours", "expected_keywords": ["4 hours"], "answerable": True},
        {"id": "dev_018", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "What is the initial response time for a P4 Low ticket with Cobalt?", "ground_truth": "24 business hours", "expected_keywords": ["24 business hours"], "answerable": True},
        {"id": "dev_019", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "What is the update cadence for P2 High tickets with Cobalt?", "ground_truth": "Every 2 hours", "expected_keywords": ["2 hours"], "answerable": True},
        {"id": "dev_020", "format": "docx", "expected_doc": "cobalt_vendor_sla.docx", "question": "To what email address must Cobalt send data breach notifications?", "ground_truth": "security@northstar.example", "expected_keywords": ["security@northstar.example"], "answerable": True},

        # ── CSV (10) ─────────────────────────────────────────────────────────
        {"id": "dev_021", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "What is the monthly spend of analytics-warehouse?", "ground_truth": "5890", "expected_keywords": ["5890"], "answerable": True},
        {"id": "dev_022", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "Who owns notif-dispatcher?", "ground_truth": "Elena Rostova", "expected_keywords": ["elena rostova"], "answerable": True},
        {"id": "dev_023", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "question": "What is the monthly USD spend for edge-waf?", "ground_truth": "1450", "expected_keywords": ["1450"], "answerable": True},
        {"id": "dev_024", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "question": "Who owns the Nordic Grid deal and what is its ARR?", "ground_truth": "Liam Vance, 150000", "expected_keywords": ["liam vance", "150000"], "answerable": True},
        {"id": "dev_025", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "question": "What stage is Atlas Freight in?", "ground_truth": "closed_lost", "expected_keywords": ["closed_lost"], "answerable": True},
        {"id": "dev_026", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "is_csv_agg": True, "question": "What is the total monthly USD spend for us-west-2 in q4_cloud_spend.csv?", "ground_truth": str(cloud_us_west_2), "expected_keywords": [str(cloud_us_west_2), f"{cloud_us_west_2:,}"], "answerable": True},
        {"id": "dev_027", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "is_csv_agg": True, "question": "What is the total monthly USD spend for the payments team in q4_cloud_spend.csv?", "ground_truth": str(cloud_payments_sum), "expected_keywords": [str(cloud_payments_sum), f"{cloud_payments_sum:,}"], "answerable": True},
        {"id": "dev_028", "format": "csv", "expected_doc": "q4_cloud_spend.csv", "is_csv_agg": True, "question": "How many services are in region eu-central-1 in q4_cloud_spend.csv?", "ground_truth": str(cloud_eu_central_cnt), "expected_keywords": [str(cloud_eu_central_cnt)], "answerable": True},
        {"id": "dev_029", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "is_csv_agg": True, "question": "What is the total ARR USD across all deals in sales_pipeline_q4.csv?", "ground_truth": str(sales_total_arr), "expected_keywords": [str(sales_total_arr), f"{sales_total_arr:,}"], "answerable": True},
        {"id": "dev_030", "format": "csv", "expected_doc": "sales_pipeline_q4.csv", "is_csv_agg": True, "question": "What is the total ARR USD for Alice Mercer's closed_won deals in sales_pipeline_q4.csv?", "ground_truth": str(sales_alice_won_arr), "expected_keywords": [str(sales_alice_won_arr), f"{sales_alice_won_arr:,}"], "answerable": True},

        # ── Markdown (10) ────────────────────────────────────────────────────
        {"id": "dev_031", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What protocol is enabled on the Project Kestrel control plane API?", "ground_truth": "mTLS", "expected_keywords": ["mtls"], "answerable": True},
        {"id": "dev_032", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What is the Slack channel for Project Kestrel ops?", "ground_truth": "#kestrel-ops", "expected_keywords": ["kestrel-ops"], "answerable": True},
        {"id": "dev_033", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "How many seconds do you have to verify /readyz after a Kestrel rollback?", "ground_truth": "120 seconds", "expected_keywords": ["120"], "answerable": True},
        {"id": "dev_034", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What action is taken when queue depth exceeds 10000 in Project Kestrel?", "ground_truth": "Auto-scale + page primary", "expected_keywords": ["auto-scale", "page primary"], "answerable": True},
        {"id": "dev_035", "format": "md", "expected_doc": "project_kestrel_runbook.md", "question": "What action is taken for a SEV-2 alert in Project Kestrel?", "ground_truth": "Page secondary on-call", "expected_keywords": ["secondary"], "answerable": True},
        {"id": "dev_036", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "How many Argon2id iterations does Flint use for password hashing?", "ground_truth": "3 iterations", "expected_keywords": ["3"], "answerable": True},
        {"id": "dev_037", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "What KMS provider is used for Flint DEK envelope encryption?", "ground_truth": "AWS KMS", "expected_keywords": ["aws kms"], "answerable": True},
        {"id": "dev_038", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "How many consecutive failed logins lock an account in Flint?", "ground_truth": "5", "expected_keywords": ["5"], "answerable": True},
        {"id": "dev_039", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "Which tool runs secret scanning in Flint CI?", "ground_truth": "gitleaks", "expected_keywords": ["gitleaks"], "answerable": True},
        {"id": "dev_040", "format": "md", "expected_doc": "flint_security_handbook.md", "question": "What certificate renewal mechanism does Flint use?", "ground_truth": "ACME", "expected_keywords": ["acme"], "answerable": True},

        # ── Unanswerable (10) ────────────────────────────────────────────────
        {"id": "dev_041", "format": "none", "expected_doc": None, "question": "What is the daily parking reimbursement cap at Northstar Corp?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "dev_042", "format": "none", "expected_doc": None, "question": "What is the Docker base image tag used by Project Kestrel?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "dev_043", "format": "none", "expected_doc": None, "question": "What is the monthly spend for payment-router in q4_cloud_spend.csv?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "dev_044", "format": "none", "expected_doc": None, "question": "What was the exact Redis memory usage during INC-2026-114?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "dev_045", "format": "none", "expected_doc": None, "question": "What is the phone number for Cobalt's 24/7 support hotline?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "dev_046", "format": "none", "expected_doc": None, "question": "What is the ClickHouse cluster size in Aurora Telemetry Engine?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "dev_047", "format": "none", "expected_doc": None, "question": "What is the expected close date for Orion Energy in sales_pipeline_q4.csv?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "dev_048", "format": "none", "expected_doc": None, "question": "What OAuth2 scopes are required for Flint's Google Drive integration?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "dev_049", "format": "none", "expected_doc": None, "question": "How many stock options are granted to Senior Engineers at Northstar Corp?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
        {"id": "dev_050", "format": "none", "expected_doc": None, "question": "What is the Terraform state bucket name for Project Kestrel?", "ground_truth": "NOT_IN_DOCS", "expected_keywords": [], "answerable": False},
    ]

    assert len(eval_100) == 100
    assert len(dev_50) == 50

    eval_path = Path("evals/rag_eval_100.json")
    dev_path = Path("evals/rag_dev_50.json")
    eval_path.write_text(json.dumps(eval_100, indent=2))
    dev_path.write_text(json.dumps(dev_50, indent=2))

    h = hashlib.sha256(eval_path.read_bytes()).hexdigest()
    Path("evals/rag_100.sha256").write_text(f"{h}  evals/rag_eval_100.json\n")
    print(f"Wrote {eval_path} (sha256={h}) and {dev_path}")


if __name__ == "__main__":
    main()
