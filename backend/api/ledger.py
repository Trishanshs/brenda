"""Tier 2 API: Ledger Router."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import Field

from api.schemas import (
    AddRowRequest,
    CreateTableRequest,
    ReadOnlySQLRequest,
    StrictModel,
    UpdateRowRequest,
)
from core.ledger_importer import (
    ConflictError,
    get_max_import_bytes,
    import_spreadsheet,
    preview_spreadsheet,
)
from core.llm_client import extract_json_object
from runtime import BrendaRuntime, get_runtime
from security.sql_guard import SQLGuardError, execute_guarded_readonly_sql

router = APIRouter(prefix="/api/ledger", tags=["ledger"])


@router.get("/tables")
def list_tables(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"tables": rt.db.list_ledger_tables()}


@router.post("/tables")
def create_table(req: CreateTableRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    tbl = rt.db.create_ledger_table(name=req.name, columns=req.columns)
    return {"table": tbl}


@router.get("/tables/{table_id}")
def get_table_data(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    tbl = rt.db.get_ledger_table(table_id)
    if not tbl:
        raise HTTPException(status_code=404, detail="Table not found")
    data = rt.db.get_ledger_data(table_id)
    return {"table": tbl, **data}


@router.post("/tables/{table_id}/rows")
def add_row(table_id: int, req: AddRowRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    tbl = rt.db.get_ledger_table(table_id)
    if not tbl:
        raise HTTPException(status_code=404, detail="Table not found")
    row = rt.db.add_ledger_row(table_id, req.values)
    return {"row": row}


@router.patch("/tables/{table_id}/rows/{row_id}")
def update_row(table_id: int, row_id: int, req: UpdateRowRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    row = rt.db.update_ledger_row(table_id, row_id, req.updates)
    if not row:
        raise HTTPException(status_code=404, detail="Row not found")
    return {"row": row}


@router.delete("/tables/{table_id}/rows/{row_id}")
def delete_row(table_id: int, row_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    if not rt.db.delete_ledger_row(table_id, row_id):
        raise HTTPException(status_code=404, detail="Row not found")
    return {"deleted": True, "row_id": row_id}


@router.post("/tables/{table_id}/sync-brain")
def sync_table_to_brain(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    tbl = rt.db.get_ledger_table(table_id)
    if not tbl:
        raise HTTPException(status_code=404, detail="Table not found")
    data = rt.db.get_ledger_data(table_id)
    cols = [c["name"] for c in data["columns"]]
    lines = [" | ".join(cols)]
    for row in data["data"]:
        lines.append(" | ".join(str(v) for v in row))
    doc = rt.rag.ingest_text(title=f"Ledger: {tbl['name']}", content="\n".join(lines), source="ledger")
    return {"synced": True, "document": doc}


class AddColumnRequest(StrictModel):
    name: str = Field(min_length=1, max_length=80)


class ArchitectRequest(StrictModel):
    prompt: str = Field(min_length=1, max_length=1000)


@router.post("/tables/{table_id}/columns")
def add_column(table_id: int, req: AddColumnRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    try:
        col = rt.db.add_ledger_column(table_id, req.name)
        return {"column": col}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/tables/{table_id}")
def delete_table(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    if not rt.db.delete_ledger_table(table_id):
        raise HTTPException(status_code=404, detail="Table not found")
    return {"deleted": True, "table_id": table_id}


@router.post("/tables/{table_id}/export-draft")
def export_table_to_draft(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    tbl = rt.db.get_ledger_table(table_id)
    if not tbl:
        raise HTTPException(status_code=404, detail="Table not found")
    data = rt.db.get_ledger_data(table_id)
    cols = [c["name"] for c in data["columns"]]
    md = [f"# {tbl['name']} Report", "", f"Rows: {len(data['data'])} | View: `{tbl['view_name']}`", ""]
    md.append("| " + " | ".join(cols) + " |")
    md.append("| " + " | ".join("---" for _ in cols) + " |")
    for r in data["data"]:
        md.append("| " + " | ".join(str(v) for v in r) + " |")
    draft = rt.db.create_draft(title=f"{tbl['name']} Report", content="\n".join(md), tags=["ledger-export"])
    return {"draft": draft}


@router.post("/architect")
def architect_table(req: ArchitectRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    """AI Ledger Architect: designs a table + sample rows from a prompt via local LLM."""
    sys_prompt = (
        "Design a single Ledger table for the user's request. Reply ONLY with JSON: "
        '{"name": "TableName", "columns": ["Col1", "Col2", "Col3"], "rows": [{"Col1": "...", "Col2": "100", "Col3": "Active"}]}.'
    )
    spec = {}
    try:
        res = rt.llm.chat(
            [{"role": "system", "content": sys_prompt}, {"role": "user", "content": req.prompt}],
            temperature=0.1,
            max_tokens=450,
        )
        spec = extract_json_object(res["content"])
    except Exception:
        spec = {}

    name = str(spec.get("name") or req.prompt.strip()[:32] or "AI_Table").strip()
    cols = spec.get("columns") if isinstance(spec.get("columns"), list) and spec["columns"] else ["Item", "Amount", "Status"]
    rows = spec.get("rows") if isinstance(spec.get("rows"), list) else [{"Item": req.prompt[:40], "Amount": "1000", "Status": "Active"}]

    tbl = rt.db.create_ledger_table(name=name, columns=[str(c) for c in cols])
    for r in rows[:10]:
        if isinstance(r, dict):
            rt.db.add_ledger_row(tbl["id"], r)
    return {"table": tbl}


@router.post("/query")
def query_readonly_sql(req: ReadOnlySQLRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    try:
        return execute_guarded_readonly_sql(rt.db.db_path, req.sql, row_cap=req.row_cap)
    except SQLGuardError as e:
        raise HTTPException(status_code=400, detail=str(e))


async def _read_checked_upload(file: UploadFile) -> bytes:
    max_bytes = get_max_import_bytes()
    raw = await file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {max_bytes // (1024 * 1024)} MB upload limit.",
        )
    return raw


@router.post("/import/preview")
async def preview_ledger_import(
    file: UploadFile = File(...),
    sheet_name: Optional[str] = Form(None),
    rt: BrendaRuntime = Depends(get_runtime),
) -> dict:
    raw = await _read_checked_upload(file)
    try:
        return preview_spreadsheet(
            rt.db,
            filename=file.filename or "upload",
            raw_bytes=raw,
            sheet_name=sheet_name,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/import")
async def import_ledger_sheet(
    file: UploadFile = File(...),
    sheet_name: Optional[str] = Form(None),
    table_name: Optional[str] = Form(None),
    conflict_mode: str = Form("error"),
    brain_doc_id: Optional[str] = Form(None),
    rt: BrendaRuntime = Depends(get_runtime),
) -> dict:
    raw = await _read_checked_upload(file)
    try:
        return import_spreadsheet(
            rt.db,
            filename=file.filename or "upload",
            raw_bytes=raw,
            sheet_name=sheet_name,
            table_name=table_name,
            conflict_mode=conflict_mode,
            brain_doc_id=brain_doc_id,
        )
    except ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
