#!/usr/bin/env python3
"""100 held-out natural-language tool-calling prompts (locked by SHA-256 before any edits)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core.chat_parser import route_nl_intent, should_fast_exit_nl  # noqa: E402
from core.llm_client import LocalLLMClient  # noqa: E402
from core.tool_registry import tool_registry  # noqa: E402

CASES: List[Dict[str, Any]] = [
    # brain_search (16): typos, short/vague, normal, multi-step
    {"id": "ho_001", "prompt": "serch my brain docs for q3 roadmap", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "roadmap"}},
    {"id": "ho_002", "prompt": "what do my notes say about redis eviction?", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "redis"}},
    {"id": "ho_003", "prompt": "brain: onboarding", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "onboarding"}},
    {"id": "ho_004", "prompt": "check my files for the stripe webhook secret rotation steps", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "stripe"}},
    {"id": "ho_005", "prompt": "did i save anything about postgres vacuum tuning?", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "postgres"}},
    {"id": "ho_006", "prompt": "find local docs on incident sev1 escalation", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "escalation"}},
    {"id": "ho_007", "prompt": "look up travel reimbursement policy in my knowledge base", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "reimbursement"}},
    {"id": "ho_008", "prompt": "search uploaded pdfs for battery thermal throttling numbers", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "thermal"}},
    {"id": "ho_009", "prompt": "any doc mentioning vendor SOC2 report?", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "SOC2"}},
    {"id": "ho_010", "prompt": "pull up my saved notes on OAuth PKCE flow", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "PKCE"}},
    {"id": "ho_011", "prompt": "lokup dns migration checklist in brain", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "dns"}},
    {"id": "ho_012", "prompt": "where in my documents did we decide the API rate limit?", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "rate limit"}},
    {"id": "ho_013", "prompt": "find my notes about customer churn from last quarter", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "churn"}},
    {"id": "ho_014", "prompt": "search brain for grpc deadline config and summarize", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "grpc"}},
    {"id": "ho_015", "prompt": "check my local docs for kafka partition count", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "kafka"}},
    {"id": "ho_016", "prompt": "retrieve anything in brain about TLS cert renewal", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "TLS"}},

    # ledger_tables (8)
    {"id": "ho_017", "prompt": "list ledger tables", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_018", "prompt": "wat tables are in my ledger?", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_019", "prompt": "show all structured tables and views in ledger", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_020", "prompt": "which ledger tables do i have right now?", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_021", "prompt": "can you print the list of ledger views?", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_022", "prompt": "ledger tables please", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_023", "prompt": "what's inside the ledger schema? list the tables", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_024", "prompt": "show me all available v_ views in ledger", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},

    # ledger_sql (10)
    {"id": "ho_025", "prompt": "run sql: SELECT * FROM v_orders LIMIT 20", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_orders"}},
    {"id": "ho_026", "prompt": "query v_subscriptions for active plans using SELECT", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_subscriptions"}},
    {"id": "ho_027", "prompt": "SELECT vendor, total FROM v_bills WHERE total > 1000", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_bills"}},
    {"id": "ho_028", "prompt": "count all rows in v_leads with a read-only sql query", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_leads"}},
    {"id": "ho_029", "prompt": "run ledger sql to get top 5 items from v_inventory", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_inventory"}},
    {"id": "ho_030", "prompt": "execute SELECT id, status FROM v_shipments WHERE status = 'delayed'", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_shipments"}},
    {"id": "ho_031", "prompt": "use sql on v_payroll to sum salaries by team", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_payroll"}},
    {"id": "ho_032", "prompt": "fetch the newest 10 rows from v_tickets via sql", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_tickets"}},
    {"id": "ho_033", "prompt": "run a select query on v_contracts where renewal_year = 2026", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_contracts"}},
    {"id": "ho_034", "prompt": "sql query: SELECT category, SUM(cost) FROM v_spend GROUP BY category", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_spend"}},

    # ledger_add_row (12)
    {"id": "ho_035", "prompt": "add a row to Expenses: Item='Domain renewal', Amount=18", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Expenses"}},
    {"id": "ho_036", "prompt": "insert into Ledger table Contacts: Name='Maya Lin', Role='CTO'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Contacts"}},
    {"id": "ho_037", "prompt": "log a new row in Bugs table with Title='Safari crash' and Severity='high'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Bugs"}},
    {"id": "ho_038", "prompt": "add row to Deals: Account='Northstar', Value=12000, Stage='Proposal'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Deals"}},
    {"id": "ho_039", "prompt": "record a new entry in Ledger table Purchases: Vendor='Fastly', Cost=250", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Purchases"}},
    {"id": "ho_040", "prompt": "insert row into Hardware table with Asset='MacBook Pro' and Owner='Sam'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Hardware"}},
    {"id": "ho_041", "prompt": "add a record to the Renewals ledger table: Service='Figma', Month='May'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Renewals"}},
    {"id": "ho_042", "prompt": "put a new row into Shipments: Tracking='TRK991', Carrier='DHL'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Shipments"}},
    {"id": "ho_043", "prompt": "add row in Candidates table: Name='Leo', Status='Onsite'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Candidates"}},
    {"id": "ho_044", "prompt": "insert a row to Invoices: Client='Initech', Total=3200", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Invoices"}},
    {"id": "ho_045", "prompt": "add to ledger table Incidents: Service='Auth', Impact='P2'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Incidents"}},
    {"id": "ho_046", "prompt": "new row in Vendors table with Name='Linear' and Plan='Standard'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Vendors"}},

    # draft_create (10)
    {"id": "ho_047", "prompt": "create a draft titled 'Board Update Q2' with content 'ARR grew 18%'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Board Update"}},
    {"id": "ho_048", "prompt": "make a new draft doc called 'Migration Plan' containing 'Phase 1: Dual write'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Migration Plan"}},
    {"id": "ho_049", "prompt": "start a draft named 'Retrospective Dec' with body 'What went well'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Retrospective"}},
    {"id": "ho_050", "prompt": "save a new draft document titled 'API Deprecation Notice'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Deprecation"}},
    {"id": "ho_051", "prompt": "create draft 'On-Call Handoff' with text 'No active alerts'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Handoff"}},
    {"id": "ho_052", "prompt": "new draft document called 'Security FAQ' with content 'All data stays local'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Security FAQ"}},
    {"id": "ho_053", "prompt": "create a draft titled 'Partner Outreach' about co-marketing", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Partner Outreach"}},
    {"id": "ho_054", "prompt": "open a new draft named 'Hiring Rubric' with content 'Systems + debugging'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Hiring Rubric"}},
    {"id": "ho_055", "prompt": "draft_create title 'Release Checklist v2'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Release Checklist"}},
    {"id": "ho_056", "prompt": "write a draft document titled 'Customer Case Study' with notes on latency", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Case Study"}},

    # draft_append (10)
    {"id": "ho_057", "prompt": "append 'Phase 2: Cutover' to draft 'Migration Plan'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Migration Plan", "content": "Cutover"}},
    {"id": "ho_058", "prompt": "add 'Reviewed by legal' to the end of draft 'API Deprecation Notice'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Deprecation", "content": "legal"}},
    {"id": "ho_059", "prompt": "append 'Action item: rotate keys' to my draft 'Retrospective Dec'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Retrospective", "content": "rotate keys"}},
    {"id": "ho_060", "prompt": "update draft 'Board Update Q2' by appending 'Cash runway is 24 months'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Board Update", "content": "runway"}},
    {"id": "ho_061", "prompt": "tack 'Pager quiet overnight' onto draft 'On-Call Handoff'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Handoff", "content": "quiet"}},
    {"id": "ho_062", "prompt": "append 'Supports Apple Silicon' to existing draft 'Security FAQ'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Security FAQ", "content": "Apple Silicon"}},
    {"id": "ho_063", "prompt": "add 'Verify backups first' to draft document 'Release Checklist v2'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Release Checklist", "content": "backups"}},
    {"id": "ho_064", "prompt": "append 'Include coding round' to draft 'Hiring Rubric'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Hiring Rubric", "content": "coding"}},
    {"id": "ho_065", "prompt": "add text 'Quote approved by VP' to draft 'Customer Case Study'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Case Study", "content": "approved"}},
    {"id": "ho_066", "prompt": "append 'Send deck by Friday' to the 'Partner Outreach' draft", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Partner Outreach", "content": "Friday"}},

    # dag_run (8)
    {"id": "ho_067", "prompt": "run dag workflow 'wf_nightly_backup'", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "wf_nightly_backup"}},
    {"id": "ho_068", "prompt": "execute workflow 'lead_enrichment' in the dag engine", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "lead_enrichment"}},
    {"id": "ho_069", "prompt": "trigger saved dag 'wf_churn_alert'", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "wf_churn_alert"}},
    {"id": "ho_070", "prompt": "start the dag workflow named 'monthly_close'", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "monthly_close"}},
    {"id": "ho_071", "prompt": "run saved workflow 'wf_doc_reindex' now", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "wf_doc_reindex"}},
    {"id": "ho_072", "prompt": "kick off dag 'support_digest'", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "support_digest"}},
    {"id": "ho_073", "prompt": "execute the saved dag workflow ID 'wf_kpi_rollup'", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "wf_kpi_rollup"}},
    {"id": "ho_074", "prompt": "run workflow 'security_scan_dag' via dag", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "security_scan_dag"}},

    # image_generate (8)
    {"id": "ho_075", "prompt": "generate an image of a minimalist geometric mountain logo", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "mountain"}},
    {"id": "ho_076", "prompt": "draw a cozy coffee shop interior in watercolor style", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "coffee"}},
    {"id": "ho_077", "prompt": "create a logo for a local-first AI app called Flint", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "Flint"}},
    {"id": "ho_078", "prompt": "generate a cyberpunk server room illustration", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "server"}},
    {"id": "ho_079", "prompt": "make an image of an astronaut reading a book on Mars", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "astronaut"}},
    {"id": "ho_080", "prompt": "draw a clean flat icon of a compass in blue and white", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "compass"}},
    {"id": "ho_081", "prompt": "generate artwork of a misty pine forest at dawn", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "forest"}},
    {"id": "ho_082", "prompt": "create an image of a retro mechanical keyboard on a wooden desk", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "keyboard"}},

    # NONE / near-miss / general chat / coding / math (18)
    {"id": "ho_083", "prompt": "Write a SQL query example to find duplicate emails in Postgres.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_084", "prompt": "Explain how B-tree indexes work in SQLite.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_085", "prompt": "Write a Python function that merges two sorted lists.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_086", "prompt": "What is the difference between a process and a thread?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_087", "prompt": "Draft a polite email declining a meeting invitation in your reply.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_088", "prompt": "How do I fix a CORS error in FastAPI?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_089", "prompt": "What is 17 * 24 + 19?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_090", "prompt": "Summarize the pros and cons of RAG vs fine-tuning.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_091", "prompt": "Why does git rebase rewrite commit hashes?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_092", "prompt": "Give me a regex to validate an ISO-8601 date.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_093", "prompt": "How do you draw a circle using SVG path commands?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_094", "prompt": "Explain the CAP theorem with a short example.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_095", "prompt": "What does HTTP 502 Bad Gateway usually mean?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_096", "prompt": "Write a bash one-liner to find the 5 largest files in a directory.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_097", "prompt": "How does cosine similarity differ from dot product?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_098", "prompt": "Can you proofread this sentence: 'Their going to the office tomorrow'?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_099", "prompt": "What is a DAG in Apache Airflow conceptually?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "ho_100", "prompt": "Suggest 5 good names for a personal finance spreadsheet.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
]


def evaluate(cases: List[Dict[str, Any]], client: LocalLLMClient) -> Dict[str, Any]:
    records = []
    tool_ok = 0
    args_ok = 0
    latencies = []

    for c in cases:
        t0 = time.monotonic()
        fast_exit = should_fast_exit_nl(c["prompt"])
        mention = None if fast_exit else route_nl_intent(c["prompt"], client, tool_registry)
        lat_ms = round((time.monotonic() - t0) * 1000.0, 2)
        latencies.append(lat_ms)

        got_tool = mention.tool_name if mention else "NONE"
        got_args = mention.args if mention else {}

        def _check_args(args: Dict[str, Any]) -> bool:
            if c["expected_tool"] == "NONE":
                return True
            for k in c["expected_arg_keys"]:
                if k not in args or not args[k]:
                    return False
            for k, sub in c["arg_substrings"].items():
                if sub.lower() not in str(args.get(k, "")).lower():
                    return False
            return True

        t_match = got_tool == c["expected_tool"]
        a_match = t_match and _check_args(got_args)
        if t_match:
            tool_ok += 1
        if a_match:
            args_ok += 1

        records.append({
            "id": c["id"],
            "prompt": c["prompt"],
            "expected_tool": c["expected_tool"],
            "got_tool": got_tool,
            "got_args": got_args,
            "tool_ok": t_match,
            "args_ok": a_match,
            "latency_ms": lat_ms,
        })

    n = len(cases)
    return {
        "total": n,
        "tool_ok": tool_ok,
        "tool_pct": round(100.0 * tool_ok / n, 1),
        "args_ok": args_ok,
        "args_pct": round(100.0 * args_ok / n, 1),
        "median_latency_ms": round(sorted(latencies)[n // 2], 2),
        "records": records,
    }


def main() -> None:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("evals/results_20261216_tool_routing/heldout_100.json")
    client = LocalLLMClient(base_url="http://127.0.0.1:8180/v1", model="router.gguf", timeout_s=60.0)
    res = evaluate(CASES, client)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2))
    print(f"heldout_100 -> tool: {res['tool_ok']}/{res['total']} ({res['tool_pct']}%), args: {res['args_ok']}/{res['total']} ({res['args_pct']}%), median_lat={res['median_latency_ms']}ms")


if __name__ == "__main__":
    main()
