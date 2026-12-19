#!/usr/bin/env python3
"""Test 5: 50 live natural-language tool-calling prompts against Brenda's real router model."""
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
from core.llm_client import LocalLLMClient, extract_json_object  # noqa: E402
from core.tool_registry import tool_registry  # noqa: E402

OUT_PATH = Path("evals/results_20261215/raw/tool_calling_50.json")

CASES: List[Dict[str, Any]] = [
    # brain_search (10)
    {"id": "tc_01", "prompt": "Search my Brain documents for Q4 architecture notes.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "architecture"}},
    {"id": "tc_02", "prompt": "Look up the onboarding checklist in my local files.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "onboarding"}},
    {"id": "tc_03", "prompt": "Find any documents mentioning incident postmortem from November.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "postmortem"}},
    {"id": "tc_04", "prompt": "Search Brain for latency benchmarks and p95 targets.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "latency"}},
    {"id": "tc_05", "prompt": "Check my uploaded knowledge base for SOC2 compliance controls.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "SOC2"}},
    {"id": "tc_06", "prompt": "Search local documents for vendor pricing for Acme Cloud.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "Acme"}},
    {"id": "tc_07", "prompt": "Find notes in Brain about Kubernetes ingress timeouts.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "Kubernetes"}},
    {"id": "tc_08", "prompt": "Look through my Brain docs for the Q1 hiring plan.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "hiring"}},
    {"id": "tc_09", "prompt": "Search the Brain index for database backup retention policy.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "backup"}},
    {"id": "tc_10", "prompt": "Find my saved documents about Metal GPU memory limits.", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "Metal"}},
    # ledger_tables (5)
    {"id": "tc_11", "prompt": "List all my Ledger tables.", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "tc_12", "prompt": "What tables and views exist in my Ledger right now?", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "tc_13", "prompt": "Show me the available Ledger tables.", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "tc_14", "prompt": "Which structured tables are in the Ledger database?", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "tc_15", "prompt": "Can you list the user Ledger tables and their views?", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    # ledger_sql (8)
    {"id": "tc_16", "prompt": "Run a SQL query: SELECT name, amount FROM v_expenses WHERE amount > 500.", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "SELECT"}},
    {"id": "tc_17", "prompt": "Query the v_deals view using SQL to get the top 10 rows.", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_deals"}},
    {"id": "tc_18", "prompt": "Execute read-only SQL SELECT COUNT(*) FROM v_invoices.", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_invoices"}},
    {"id": "tc_19", "prompt": "Run SQL on Ledger: SELECT * FROM v_tasks WHERE status = 'open'.", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_tasks"}},
    {"id": "tc_20", "prompt": "Fetch all rows from v_vendors using a SELECT SQL query.", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_vendors"}},
    {"id": "tc_21", "prompt": "Run a read-only SQL query to sum revenue in v_sales.", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_sales"}},
    {"id": "tc_22", "prompt": "Query v_budgets with SQL: SELECT department, budget FROM v_budgets.", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_budgets"}},
    {"id": "tc_23", "prompt": "Select the latest 5 entries from v_audit_items using SQL.", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_audit_items"}},
    # ledger_add_row (5)
    {"id": "tc_24", "prompt": "Add a row to the Deals Ledger table with Account='Acme Corp' and Stage='Qualified'.", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Deals"}},
    {"id": "tc_25", "prompt": "Insert a new row into Ledger table Expenses: Item='Hosting', Cost=120.", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Expenses"}},
    {"id": "tc_26", "prompt": "Add a row to the Vendors table for supplier='Cloudflare' and tier='Pro'.", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Vendors"}},
    {"id": "tc_27", "prompt": "Insert a record into Ledger table Tasks with Title='Audit logs' and Owner='Alice'.", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Tasks"}},
    {"id": "tc_28", "prompt": "Add a new row to the Invoices table with Client='Globex' and Amount=4500.", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Invoices"}},
    # draft_create (7)
    {"id": "tc_29", "prompt": "Create a new Draft document titled 'Launch Checklist' with content 'Verify DNS and TLS'.", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Launch Checklist"}},
    {"id": "tc_30", "prompt": "Start a Draft called 'Q1 OKRs' containing 'Reduce p95 latency by 20%'.", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Q1 OKRs"}},
    {"id": "tc_31", "prompt": "Create a Draft titled 'Weekly Sync Notes' with body 'Action items from Monday'.", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Weekly Sync Notes"}},
    {"id": "tc_32", "prompt": "Make a new Draft document named 'Incident Runbook' with content 'Step 1: Check logs'.", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Incident Runbook"}},
    {"id": "tc_33", "prompt": "Create a Draft titled 'Release Notes v1.2' about bug fixes and memory tuning.", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Release Notes"}},
    {"id": "tc_34", "prompt": "Write a new Draft document called 'Design Review' with content 'Reviewed API schemas'.", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Design Review"}},
    {"id": "tc_35", "prompt": "Create a Draft named 'Vendor Evaluation' with notes on local inference.", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Vendor Evaluation"}},
    # draft_append (5)
    {"id": "tc_36", "prompt": "Append 'Step 2: Restart worker' to the Draft document 'Incident Runbook'.", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Incident Runbook", "content": "Restart worker"}},
    {"id": "tc_37", "prompt": "Add the text 'Approved by security team' to the end of Draft 'Launch Checklist'.", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Launch Checklist", "content": "Approved"}},
    {"id": "tc_38", "prompt": "Append 'Target: 99.9% uptime' to my existing Draft 'Q1 OKRs'.", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Q1 OKRs", "content": "99.9%"}},
    {"id": "tc_39", "prompt": "Update Draft 'Weekly Sync Notes' by appending 'Follow up with finance'.", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Weekly Sync Notes", "content": "finance"}},
    {"id": "tc_40", "prompt": "Append 'Updated benchmark numbers' to Draft doc 'Release Notes v1.2'.", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Release Notes", "content": "benchmark"}},
    # dag_run (5)
    {"id": "tc_41", "prompt": "Run the saved DAG workflow 'wf_weekly_digest'.", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "wf_weekly_digest"}},
    {"id": "tc_42", "prompt": "Execute the DAG workflow with ID 'wf_intake_triage'.", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "wf_intake_triage"}},
    {"id": "tc_43", "prompt": "Trigger my saved workflow named 'daily_briefing' in the DAG engine.", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "daily_briefing"}},
    {"id": "tc_44", "prompt": "Run the DAG workflow 'wf_invoice_sync' now.", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "wf_invoice_sync"}},
    {"id": "tc_45", "prompt": "Execute workflow 'compliance_check' via the DAG runner.", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "compliance_check"}},
    # none / general chat (5)
    {"id": "tc_46", "prompt": "Explain the difference between TCP and UDP in two sentences.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "tc_47", "prompt": "What is the time complexity of binary search on a sorted array?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "tc_48", "prompt": "Convert 42 degrees Celsius to Fahrenheit.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "tc_49", "prompt": "Write a Python function to reverse a linked list.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "tc_50", "prompt": "Why does HTTP 429 mean Too Many Requests?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
]


def main() -> None:
    client = LocalLLMClient(base_url="http://127.0.0.1:8180/v1", model="router.gguf", timeout_s=60.0)
    catalog = "\n".join(
        f"- {s.name} ({s.access}): {s.description} required={s.args_schema.get('required', [])}"
        for s in tool_registry.list_tools()
    )
    sys_prompt = (
        "You are a strict intent router. Output ONLY valid JSON.\n"
        'Choose {"route": "none"} for general chat/coding/math, or '
        '{"route": "tool", "tool_name": "<name>", "args": {...}}.\n\n'
        f"Registered Tools:\n{catalog}\n"
    )

    records = []
    raw_tool_ok = 0
    raw_args_ok = 0
    router_tool_ok = 0
    router_args_ok = 0

    for c in CASES:
        t0 = time.monotonic()
        fast_exit = should_fast_exit_nl(c["prompt"])
        # Call raw LLM with exact same prompt as route_nl_intent to capture raw output
        raw_out = client.chat(
            [{"role": "system", "content": sys_prompt}, {"role": "user", "content": c["prompt"]}],
            temperature=0.0,
            max_tokens=96,
        )
        raw_text = raw_out.get("content") or ""
        parsed = extract_json_object(raw_text)
        raw_tool = parsed.get("tool_name") if parsed.get("route") == "tool" else "NONE"
        raw_args = parsed.get("args") if isinstance(parsed.get("args"), dict) else {}

        # Also call actual route_nl_intent to test Brenda's production parser
        mention = None if fast_exit else route_nl_intent(c["prompt"], client, tool_registry)
        router_tool = mention.tool_name if mention else "NONE"
        router_args = mention.args if mention else {}
        lat_ms = round((time.monotonic() - t0) * 1000.0, 2)

        def check_args(args: Dict[str, Any]) -> bool:
            if c["expected_tool"] == "NONE":
                return True
            for k in c["expected_arg_keys"]:
                if k not in args or not args[k]:
                    return False
            for k, sub in c["arg_substrings"].items():
                if sub.lower() not in str(args.get(k, "")).lower():
                    return False
            return True

        r_tool_match = raw_tool == c["expected_tool"]
        r_args_match = r_tool_match and check_args(raw_args)
        p_tool_match = router_tool == c["expected_tool"]
        p_args_match = p_tool_match and check_args(router_args)

        if r_tool_match:
            raw_tool_ok += 1
        if r_args_match:
            raw_args_ok += 1
        if p_tool_match:
            router_tool_ok += 1
        if p_args_match:
            router_args_ok += 1

        rec = {
            "id": c["id"],
            "prompt": c["prompt"],
            "expected_tool": c["expected_tool"],
            "raw_llm_output": raw_text,
            "raw_parsed_tool": raw_tool,
            "raw_parsed_args": raw_args,
            "raw_tool_correct": r_tool_match,
            "raw_args_correct": r_args_match,
            "brenda_router_tool": router_tool,
            "brenda_router_args": router_args,
            "brenda_router_tool_correct": p_tool_match,
            "brenda_router_args_correct": p_args_match,
            "latency_ms": lat_ms,
        }
        records.append(rec)
        print(
            f"[{c['id']}] exp={c['expected_tool']} raw={raw_tool}({r_tool_match}/{r_args_match}) "
            f"router={router_tool}({p_tool_match}/{p_args_match})",
            flush=True,
        )

    out = {
        "n": len(CASES),
        "raw_llm_tool_correct": raw_tool_ok,
        "raw_llm_args_correct": raw_args_ok,
        "brenda_router_tool_correct": router_tool_ok,
        "brenda_router_args_correct": router_args_ok,
        "cases": records,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2))
    print("SUMMARY:", json.dumps({k: v for k, v in out.items() if k != "cases"}, indent=2))


if __name__ == "__main__":
    main()
