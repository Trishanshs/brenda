#!/usr/bin/env python3
"""Separate 50-prompt dev set for tuning router prompt / schema / validation."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

EVALS_DIR = Path(__file__).resolve().parent
if str(EVALS_DIR) not in sys.path:
    sys.path.insert(0, str(EVALS_DIR))

from bench_tool_calling_100 import evaluate  # noqa: E402
from core.llm_client import LocalLLMClient  # noqa: E402

DEV_CASES: List[Dict[str, Any]] = [
    # brain_search (10)
    {"id": "dev_01", "prompt": "search brain for disaster recovery plan", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "disaster"}},
    {"id": "dev_02", "prompt": "what did i write in my notes about caching?", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "caching"}},
    {"id": "dev_03", "prompt": "look up employee handbook in local docs", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "handbook"}},
    {"id": "dev_04", "prompt": "find saved files mentioning GDPR deletion", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "GDPR"}},
    {"id": "dev_05", "prompt": "check brain docs for release freeze dates", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "freeze"}},
    {"id": "dev_06", "prompt": "serch my knowledge base for gpu benchmarks", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "gpu"}},
    {"id": "dev_07", "prompt": "any notes on SSO SAML setup?", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "SAML"}},
    {"id": "dev_08", "prompt": "pull up my local document about Q2 hiring", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "hiring"}},
    {"id": "dev_09", "prompt": "brain search: SLA uptime", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "SLA"}},
    {"id": "dev_10", "prompt": "did i upload anything about vendor risk?", "expected_tool": "brain_search", "expected_arg_keys": ["query"], "arg_substrings": {"query": "vendor"}},
    # ledger_tables (4)
    {"id": "dev_11", "prompt": "list all ledger tables", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "dev_12", "prompt": "show me what tables exist in ledger", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "dev_13", "prompt": "which views are available in my ledger?", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "dev_14", "prompt": "print ledger tables and views", "expected_tool": "ledger_tables", "expected_arg_keys": [], "arg_substrings": {}},
    # ledger_sql (6)
    {"id": "dev_15", "prompt": "run sql: SELECT * FROM v_clients LIMIT 5", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_clients"}},
    {"id": "dev_16", "prompt": "query v_projects using SELECT where status = 'active'", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_projects"}},
    {"id": "dev_17", "prompt": "SELECT COUNT(*) FROM v_payments", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_payments"}},
    {"id": "dev_18", "prompt": "run read-only sql on v_assets to list laptops", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_assets"}},
    {"id": "dev_19", "prompt": "fetch top 10 rows from v_metrics via sql", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_metrics"}},
    {"id": "dev_20", "prompt": "sql SELECT name, role FROM v_staff", "expected_tool": "ledger_sql", "expected_arg_keys": ["sql"], "arg_substrings": {"sql": "v_staff"}},
    # ledger_add_row (6)
    {"id": "dev_21", "prompt": "add row to Expenses: Item='Monitors', Cost=600", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Expenses"}},
    {"id": "dev_22", "prompt": "insert into Ledger table Leads: Company='Acme', Owner='Jo'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Leads"}},
    {"id": "dev_23", "prompt": "add a new row to Tasks table with Title='Fix CI' and Priority='P1'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Tasks"}},
    {"id": "dev_24", "prompt": "record an entry in Vendors: Name='Vercel', Plan='Pro'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Vendors"}},
    {"id": "dev_25", "prompt": "insert row into Budgets table: Team='Infra', Limit=50000", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Budgets"}},
    {"id": "dev_26", "prompt": "add row in Bugs: Title='Memory leak', Status='Open'", "expected_tool": "ledger_add_row", "expected_arg_keys": ["table_name", "values"], "arg_substrings": {"table_name": "Bugs"}},
    # draft_create (5)
    {"id": "dev_27", "prompt": "create a draft titled 'Q3 Goals' with content 'Ship v2'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Q3 Goals"}},
    {"id": "dev_28", "prompt": "start a new draft called 'Runbook Auth' containing 'Check Redis'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Runbook Auth"}},
    {"id": "dev_29", "prompt": "make a draft document named 'Meeting Notes' with body 'Discussed pricing'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Meeting Notes"}},
    {"id": "dev_30", "prompt": "create draft 'Changelog 2.0' about new router", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Changelog"}},
    {"id": "dev_31", "prompt": "save a new draft titled 'Onboarding Guide'", "expected_tool": "draft_create", "expected_arg_keys": ["title"], "arg_substrings": {"title": "Onboarding Guide"}},
    # draft_append (5)
    {"id": "dev_32", "prompt": "append 'Step 2: Restart API' to draft 'Runbook Auth'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Runbook Auth", "content": "Restart API"}},
    {"id": "dev_33", "prompt": "add 'Approved by PM' to the end of draft 'Q3 Goals'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Q3 Goals", "content": "Approved"}},
    {"id": "dev_34", "prompt": "append 'Follow up Tuesday' to draft 'Meeting Notes'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Meeting Notes", "content": "Tuesday"}},
    {"id": "dev_35", "prompt": "update draft 'Changelog 2.0' by appending 'Fixed memory growth'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Changelog", "content": "memory"}},
    {"id": "dev_36", "prompt": "append 'Setup VPN first' to existing draft 'Onboarding Guide'", "expected_tool": "draft_append", "expected_arg_keys": ["doc_ref", "content"], "arg_substrings": {"doc_ref": "Onboarding Guide", "content": "VPN"}},
    # dag_run (4)
    {"id": "dev_37", "prompt": "run dag workflow 'wf_daily_sync'", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "wf_daily_sync"}},
    {"id": "dev_38", "prompt": "execute saved workflow 'invoice_batch' in dag", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "invoice_batch"}},
    {"id": "dev_39", "prompt": "trigger dag 'wf_cleanup'", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "wf_cleanup"}},
    {"id": "dev_40", "prompt": "start the dag workflow 'weekly_report'", "expected_tool": "dag_run", "expected_arg_keys": ["workflow_id"], "arg_substrings": {"workflow_id": "weekly_report"}},
    # image_generate (4)
    {"id": "dev_41", "prompt": "generate an image of a minimalist fox logo", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "fox"}},
    {"id": "dev_42", "prompt": "draw a neon Tokyo street at night", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "Tokyo"}},
    {"id": "dev_43", "prompt": "create a logo for a coffee brand called Ember", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "Ember"}},
    {"id": "dev_44", "prompt": "make an image of a calm mountain lake", "expected_tool": "image_generate", "expected_arg_keys": ["prompt"], "arg_substrings": {"prompt": "lake"}},
    # NONE (6)
    {"id": "dev_45", "prompt": "Write a Python decorator to retry a function 3 times.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "dev_46", "prompt": "What is the difference between HTTP PUT and PATCH?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "dev_47", "prompt": "Calculate 256 / 16 + 42.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "dev_48", "prompt": "Explain what a SQL JOIN does.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "dev_49", "prompt": "How do I center a div in CSS?", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
    {"id": "dev_50", "prompt": "Give me 3 tips for writing clearer commit messages.", "expected_tool": "NONE", "expected_arg_keys": [], "arg_substrings": {}},
]


def main() -> None:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("evals/results_20261216_tool_routing/dev_50.json")
    client = LocalLLMClient(base_url="http://127.0.0.1:8180/v1", model="router.gguf", timeout_s=60.0)
    res = evaluate(DEV_CASES, client)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2))
    print(f"dev_50 -> tool: {res['tool_ok']}/{res['total']} ({res['tool_pct']}%), args: {res['args_ok']}/{res['total']} ({res['args_pct']}%), median_lat={res['median_latency_ms']}ms")


if __name__ == "__main__":
    main()
