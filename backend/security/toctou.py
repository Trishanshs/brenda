"""
Tier 2 Security Kernel: TOCTOU Verification Guards & Write Proposal Resolution.
All state-mutating proposals resolve targets against Tier 3, snapshot SHA-256
before_state_hash, and re-verify state before executing on confirmation.
"""
from __future__ import annotations

from typing import Any, Dict

from security.confirm_store import ConfirmRecord, ConfirmStore, compute_state_hash
from security.taint import TaintContext, enforce_write_origin


def _find_ledger_table(db: Any, table_name: str) -> Dict[str, Any]:
    tbl = db.get_ledger_table(table_name)
    if not tbl:
        avail = ", ".join(t["name"] for t in db.list_ledger_tables()) or "none"
        raise ValueError(f"Ledger table '{table_name}' not found. Available: {avail}.")
    return tbl


def resolve_and_propose_write(
    *,
    tool_name: str,
    args: Dict[str, Any],
    session_id: str,
    db: Any,
    store: ConfirmStore,
    taint: TaintContext | None = None,
) -> ConfirmRecord:
    ctx = taint or TaintContext()
    enforce_write_origin(ctx, human_confirmed=False, allow_propose_only=True)

    if tool_name == "ledger_add_row":
        tbl = _find_ledger_table(db, args["table_name"])
        cols = db.get_ledger_columns(tbl["id"])
        col_by_low = {c["name"].lower(): c for c in cols}
        values_in = args.get("values") or {}
        if not values_in:
            raise ValueError("No column values provided.")
        resolved_vals: Dict[str, Any] = {}
        for k, v in values_in.items():
            col = col_by_low.get(str(k).lower())
            if not col:
                avail_c = ", ".join(c["name"] for c in cols)
                raise ValueError(f"Column '{k}' not found in '{tbl['name']}'. Columns: {avail_c}.")
            resolved_vals[col["name"]] = v
        return store.create_pending(
            session_id=session_id,
            tool_name=tool_name,
            resolved_args={"table_id": tbl["id"], "table_name": tbl["name"], "values": resolved_vals},
            summary=f"Add row to Ledger table '{tbl['name']}'",
            diff_before={},
            diff_after=resolved_vals,
            before_state_hash="NEW",
            origin=ctx.origin.value,
            destination=f"ledger:{tbl['name']}",
        )

    if tool_name == "ledger_update_row":
        tbl = _find_ledger_table(db, args["table_name"])
        data = db.get_ledger_data(tbl["id"])
        cols = data["columns"]
        rows_records = data["rows"]
        row_id = int(args["row_id"])
        target = next((r for r in rows_records if r["id"] == row_id), None)
        if not target:
            raise ValueError(f"Row #{row_id} not found in '{tbl['name']}'.")

        col_by_low = {c["name"].lower(): c for c in cols}
        updates_in = args.get("updates") or {}
        if not updates_in:
            raise ValueError("No updates provided.")

        resolved_updates: Dict[str, Any] = {}
        diff_before: Dict[str, Any] = {}
        diff_after: Dict[str, Any] = {}
        for k, v in updates_in.items():
            col = col_by_low.get(str(k).lower())
            if not col:
                avail_c = ", ".join(c["name"] for c in cols)
                raise ValueError(f"Column '{k}' not found in '{tbl['name']}'. Columns: {avail_c}.")
            resolved_updates[col["name"]] = v
            diff_before[col["name"]] = target["values"].get(col["name"], "")
            diff_after[col["name"]] = v

        state_hash = compute_state_hash({"row_id": row_id, "values": target["values"]})
        return store.create_pending(
            session_id=session_id,
            tool_name=tool_name,
            resolved_args={"table_id": tbl["id"], "table_name": tbl["name"], "row_id": row_id, "updates": resolved_updates},
            summary=f"Update row #{row_id} in Ledger table '{tbl['name']}'",
            diff_before=diff_before,
            diff_after=diff_after,
            before_state_hash=state_hash,
            origin=ctx.origin.value,
            destination=f"ledger:{tbl['name']}:row:{row_id}",
        )

    if tool_name == "draft_create":
        title = str(args["title"]).strip()
        content = str(args.get("content", ""))
        if not title:
            raise ValueError("Draft title cannot be empty.")
        return store.create_pending(
            session_id=session_id,
            tool_name=tool_name,
            resolved_args={"title": title, "content": content, "tags": args.get("tags", [])},
            summary=f"Create Draft document '{title}'",
            diff_before={},
            diff_after={"title": title, "content_preview": content[:200]},
            before_state_hash="NEW",
            origin=ctx.origin.value,
            destination=f"draft:{title}",
        )

    if tool_name == "draft_append":
        doc_ref = str(args["doc_ref"]).strip()
        addition = str(args["content"])
        doc = db.get_draft(doc_ref)
        if not doc:
            raise ValueError(f"Draft '{doc_ref}' not found.")
        state_hash = compute_state_hash({"id": doc["id"], "content": doc["content"]})
        return store.create_pending(
            session_id=session_id,
            tool_name=tool_name,
            resolved_args={"doc_id": doc["id"], "title": doc["title"], "addition": addition},
            summary=f"Append to Draft '{doc['title']}'",
            diff_before={"tail": doc["content"][-120:]},
            diff_after={"addition": addition[:200]},
            before_state_hash=state_hash,
            origin=ctx.origin.value,
            destination=f"draft:{doc['id']}:{doc['title']}",
        )

    if tool_name == "draft_rephrase":
        doc_ref = str(args["doc_ref"]).strip()
        new_content = str(args["rephrased_content"])
        doc = db.get_draft(doc_ref)
        if not doc:
            raise ValueError(f"Draft '{doc_ref}' not found.")
        state_hash = compute_state_hash({"id": doc["id"], "content": doc["content"]})
        return store.create_pending(
            session_id=session_id,
            tool_name=tool_name,
            resolved_args={"doc_id": doc["id"], "title": doc["title"], "content": new_content},
            summary=f"Rephrase Draft '{doc['title']}'",
            diff_before={"content_preview": doc["content"][:300]},
            diff_after={"content_preview": new_content[:300]},
            before_state_hash=state_hash,
            origin=ctx.origin.value,
            destination=f"draft:{doc['id']}:{doc['title']}",
        )

    if tool_name == "dag_run":
        wf_ref = str(args["workflow_id"]).strip()
        if not wf_ref:
            raise ValueError("Workflow ID or name cannot be empty.")
        wf = db.get_workflow(wf_ref)
        if not wf:
            raise ValueError(f"Workflow '{wf_ref}' not found.")
        state_hash = compute_state_hash({"id": wf["id"], "graph": wf["graph"]})
        return store.create_pending(
            session_id=session_id,
            tool_name=tool_name,
            resolved_args={"workflow_id": wf["id"], "name": wf["name"], "graph": wf["graph"]},
            summary=f"Run DAG workflow '{wf['name']}'",
            diff_before={},
            diff_after={"workflow_id": wf["id"], "name": wf["name"]},
            before_state_hash=state_hash,
            origin=ctx.origin.value,
            destination=f"dag:{wf['id']}:{wf['name']}",
        )

    raise ValueError(f"Unsupported write tool '{tool_name}'.")


def verify_and_execute_write(
    *,
    confirm_id: str,
    db: Any,
    store: ConfirmStore,
    dag: Any = None,
    approved_by: str = "user",
    expected_tool_name: str | None = None,
    expected_resolved_args: Dict[str, Any] | None = None,
    expected_destination: str | None = None,
    expected_action_hash: str | None = None,
) -> Dict[str, Any]:
    """Claim confirmation with TOCTOU hash check and execute the mutation via Tier 3."""

    def _verify_hash(rec: ConfirmRecord) -> str:
        if rec.tool_name == "ledger_update_row":
            table_id = rec.resolved_args["table_id"]
            row_id = rec.resolved_args["row_id"]
            data = db.get_ledger_data(table_id)
            target = next((r for r in data["rows"] if r["id"] == row_id), None)
            if not target:
                return "DELETED"
            return compute_state_hash({"row_id": row_id, "values": target["values"]})
        if rec.tool_name in ("draft_append", "draft_rephrase"):
            doc = db.get_draft(rec.resolved_args["doc_id"])
            if not doc:
                return "DELETED"
            return compute_state_hash({"id": doc["id"], "content": doc["content"]})
        if rec.tool_name == "dag_run":
            wf = db.get_workflow(rec.resolved_args["workflow_id"])
            if not wf:
                return "DELETED"
            return compute_state_hash({"id": wf["id"], "graph": wf["graph"]})
        return rec.before_state_hash

    rec = store.claim_for_confirm(
        confirm_id,
        verify_hash_fn=_verify_hash,
        approved_by=approved_by,
        expected_tool_name=expected_tool_name,
        expected_resolved_args=expected_resolved_args,
        expected_destination=expected_destination,
        expected_action_hash=expected_action_hash,
    )

    if rec.tool_name == "ledger_add_row":
        row = db.add_ledger_row(rec.resolved_args["table_id"], rec.resolved_args["values"])
        return {"confirm_id": rec.confirm_id, "tool_name": rec.tool_name, "status": "executed", "result": row}

    if rec.tool_name == "ledger_update_row":
        row = db.update_ledger_row(
            rec.resolved_args["table_id"],
            rec.resolved_args["row_id"],
            rec.resolved_args["updates"],
        )
        return {"confirm_id": rec.confirm_id, "tool_name": rec.tool_name, "status": "executed", "result": row}

    if rec.tool_name == "draft_create":
        doc = db.create_draft(
            title=rec.resolved_args["title"],
            content=rec.resolved_args["content"],
            tags=rec.resolved_args.get("tags", []),
        )
        return {"confirm_id": rec.confirm_id, "tool_name": rec.tool_name, "status": "executed", "result": doc}

    if rec.tool_name == "draft_append":
        doc = db.append_draft(rec.resolved_args["doc_id"], rec.resolved_args["addition"])
        return {"confirm_id": rec.confirm_id, "tool_name": rec.tool_name, "status": "executed", "result": doc}

    if rec.tool_name == "draft_rephrase":
        doc = db.update_draft(rec.resolved_args["doc_id"], content=rec.resolved_args["content"])
        return {"confirm_id": rec.confirm_id, "tool_name": rec.tool_name, "status": "executed", "result": doc}

    if rec.tool_name == "dag_run":
        if dag is None:
            raise ValueError("DAG executor is not available for confirmed dag_run.")
        res = dag.execute(rec.resolved_args["graph"], workflow_id=rec.resolved_args["workflow_id"])
        return {"confirm_id": rec.confirm_id, "tool_name": rec.tool_name, "status": "executed", "result": res}

    raise ValueError(f"Unsupported confirmed tool '{rec.tool_name}'.")
