"""Dry-run cleanup script for QA artifacts in the real Brenda workspace DB.
By default ONLY prints the confirmation list. Pass --apply only after user confirmation.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from storage.sovereign_db import SovereignDB

TEST_WF_PREFIXES = ("sec_bench_", "e2e_", "qa_", "test_")
TEST_WF_NAMES = {"chat-to-tasks", "brain-qa-to-draft", "multi-url-digest", "scheduled-digest", "http-checker", "branch-router", "batch-tagger", "Agent Vinod"}
TEST_TABLE_NAMES = {"AgentTasks", "CleanTasks", "TaintTasks", "IdemTbl"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Delete listed items (default: dry-run only)")
    args = parser.parse_args()

    db = SovereignDB()
    wfs = db.list_workflows(include_archived=True)
    qa_wfs = [w for w in wfs if w["name"].startswith(TEST_WF_PREFIXES) or w["name"] in TEST_WF_NAMES]
    drafts = db.list_drafts()
    qa_drafts = [d for d in drafts if "dag" in (d.get("tags") or []) or str(d.get("title", "")).startswith(("Vinod:", "Multi-URL Digest", "Scheduled Digest"))]
    tables = db.list_ledger_tables()
    qa_tables = [t for t in tables if t["name"] in TEST_TABLE_NAMES]

    print(f"DB: {db.db_path}")
    print(f"Workflows matching QA/legacy ({len(qa_wfs)}):")
    for w in qa_wfs:
        print(f"  - {w['id']}  {w['name']!r}  (archived={w.get('archived')}, v{w.get('version', 1)})")
    print(f"Drafts matching QA/DAG ({len(qa_drafts)}):")
    for d in qa_drafts:
        print(f"  - {d['id']}  {d['title']!r}")
    print(f"Ledger tables matching QA ({len(qa_tables)}):")
    for t in qa_tables:
        print(f"  - {t['id']}  {t['name']!r}")

    if not args.apply:
        print("\nDRY-RUN ONLY — nothing deleted. Re-run with --apply after user confirmation.")
        return

    with db._conn() as conn:
        for w in qa_wfs:
            conn.execute("DELETE FROM _system_dag_workflows WHERE id = ?", (w["id"],))
        for d in qa_drafts:
            conn.execute("DELETE FROM _system_drafts WHERE id = ?", (d["id"],))
        for t in qa_tables:
            conn.execute("DELETE FROM _system_ledger_tables WHERE id = ?", (t["id"],))
            conn.execute(f"DROP VIEW IF EXISTS {t['view_name']}")
    print(f"\nDeleted {len(qa_wfs)} workflow(s), {len(qa_drafts)} draft(s), {len(qa_tables)} ledger table(s).")


if __name__ == "__main__":
    main()
