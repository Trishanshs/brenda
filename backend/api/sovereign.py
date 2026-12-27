"""Tier 2 API: Sovereign Ledger (/api/sovereign/*) and Interactive Builder (/api/builder/*)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel

from core.interactive_builder import (
    clarify_request,
    create_plan,
    execute_plan_stream,
    list_available_sources,
    undo_execution,
)
from runtime import BrendaRuntime, get_runtime

router = APIRouter(tags=["sovereign-ledger"])


# ── Pydantic Models ───────────────────────────────────────────────────────────


class SDCreateTableRequest(BaseModel):
    name: str
    columns: Optional[list] = None
    project_id: Optional[int] = None


class SDRenameTableRequest(BaseModel):
    name: str


class SDAddColumnRequest(BaseModel):
    name: str
    col_type: str = "text"


class SDAddRowRequest(BaseModel):
    values: Optional[Any] = None


class SDCellUpdate(BaseModel):
    row_id: int
    col_id: int
    value: Optional[str] = None
    style: Optional[dict] = None


class SDBatchUpdate(BaseModel):
    table_id: int
    updates: list


class SDQueryRequest(BaseModel):
    table_id: int
    question: str


class SDNL2SQLRequest(BaseModel):
    question: str
    table_id: Optional[int] = None


class SDImportCSVRequest(BaseModel):
    csv_text: str
    has_header: bool = True


class SDImportCSVNewRequest(BaseModel):
    name: str
    csv_text: str


class SDFormulaRequest(BaseModel):
    table_id: int
    formula: str


class SDChartRequest(BaseModel):
    table_id: int
    request: str


class SDFindReplaceRequest(BaseModel):
    table_id: int
    find: str
    replace: str
    column: Optional[str] = None
    case_sensitive: bool = False


class SDFilterRequest(BaseModel):
    table_id: int
    filters: list


class SDRenameColumnRequest(BaseModel):
    name: Optional[str] = None
    col_type: Optional[str] = None
    format: Optional[dict] = None


class SDReorderColumnRequest(BaseModel):
    new_order: int


class SDCreateTriggerRequest(BaseModel):
    table_id: int
    event_type: str
    action_type: str
    condition: Optional[dict] = None
    action_config: Optional[dict] = None


class SDToggleTriggerRequest(BaseModel):
    enabled: bool


class BuilderClarifyRequest(BaseModel):
    target: str = "ledger"
    prompt: str
    active_id: Optional[Any] = None


class BuilderPlanRequest(BaseModel):
    target: str = "ledger"
    prompt: str
    answers: Optional[Dict[str, str]] = None
    source_ids: Optional[Dict[str, List[Any]]] = None
    active_id: Optional[Any] = None


class BuilderExecuteRequest(BaseModel):
    plan_id: str


class BuilderUndoRequest(BaseModel):
    undo_token: str


# ── Projects ──────────────────────────────────────────────────────────────────


@router.get("/api/sovereign/projects")
def sd_list_projects(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"projects": rt.db.list_projects()}


@router.delete("/api/sovereign/projects/{project_id}")
def sd_delete_project(project_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    deleted = rt.db.delete_project(project_id)
    return {"status": "ok", "deleted_table_ids": deleted}


# ── Tables, Columns, Rows, Cells ──────────────────────────────────────────────


@router.get("/api/sovereign/tables")
def sd_list_tables(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "tables": rt.db.list_tables()}


@router.post("/api/sovereign/tables")
def sd_create_table(request: SDCreateTableRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    tbl = rt.db.create_table(request.name, request.columns, project_id=request.project_id)
    return {"status": "success", "table": tbl}


@router.patch("/api/sovereign/tables/{table_id}")
def sd_rename_table(table_id: int, request: SDRenameTableRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "table": rt.db.rename_table(table_id, request.name)}


@router.delete("/api/sovereign/tables/{table_id}")
def sd_delete_table(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    rt.db.delete_table(table_id)
    return {"status": "success"}


class SDTableAppLayoutRequest(BaseModel):
    app_layout: dict = {}


@router.get("/api/sovereign/tables/{table_id}/app-layout")
def sd_get_table_app_layout(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "app_layout": rt.db.get_table_app_layout(table_id)}


@router.put("/api/sovereign/tables/{table_id}/app-layout")
def sd_put_table_app_layout(table_id: int, request: SDTableAppLayoutRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    saved = rt.db.update_table_app_layout(table_id, request.app_layout)
    return {"status": "success", "app_layout": saved}


@router.get("/api/sovereign/tables/{table_id}/data")
def sd_get_data(table_id: int, search: Optional[str] = None, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", **rt.db.get_data(table_id, search=search)}


@router.get("/api/sovereign/tables/{table_id}/columns")
def sd_get_columns(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "columns": rt.db.get_columns(table_id)}


@router.post("/api/sovereign/tables/{table_id}/columns")
def sd_add_column(table_id: int, request: SDAddColumnRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "column": rt.db.add_column(table_id, request.name, request.col_type)}


@router.patch("/api/sovereign/columns/{col_id}")
def sd_rename_column(col_id: int, request: SDRenameColumnRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    rt.db.rename_column(col_id, name=request.name, col_type=request.col_type, format_dict=request.format)
    return {"status": "success"}


@router.delete("/api/sovereign/columns/{col_id}")
def sd_delete_column(col_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    rt.db.delete_column(col_id)
    return {"status": "success"}


@router.patch("/api/sovereign/columns/{col_id}/reorder")
def sd_reorder_column(col_id: int, request: SDReorderColumnRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    rt.db.reorder_column(col_id, request.new_order)
    return {"status": "success"}


@router.get("/api/sovereign/tables/{table_id}/column-stats")
def sd_column_stats(table_id: int, column: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", **rt.db.column_stats(table_id, column)}


@router.post("/api/sovereign/tables/{table_id}/rows")
def sd_add_row(
    table_id: int,
    request: Optional[SDAddRowRequest] = None,
    rt: BrendaRuntime = Depends(get_runtime),
) -> dict:
    values = request.values if request else None
    row_id = rt.db.add_row(table_id, values)
    return {"status": "success", "row_id": row_id}


@router.delete("/api/sovereign/rows/{row_id}")
def sd_delete_row(row_id: int, force: bool = False, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    res = rt.db.delete_row(row_id, force=force)
    if isinstance(res, dict) and not res.get("allowed", True):
        return {"status": "confirm_required", **res}
    return {"status": "success"}


@router.patch("/api/sovereign/cell")
def sd_update_cell(request: SDCellUpdate, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    rt.db.update_cell(request.row_id, request.col_id, value=request.value, style=request.style)
    return {"status": "success"}


@router.post("/api/sovereign/batch")
def sd_batch_update(request: SDBatchUpdate, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    rt.db.batch_update(request.table_id, request.updates)
    return {"status": "success"}


# ── Query, NL2SQL, Formulas, Charts, Filter, Find/Replace ─────────────────────


@router.post("/api/sovereign/query")
def sd_nl_query(request: SDQueryRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", **rt.db.nl_query(request.table_id, request.question)}


@router.post("/api/sovereign/nl2sql")
def sd_nl2sql(request: SDNL2SQLRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    res = rt.db.nl2sql_query(request.question, table_id=request.table_id)
    if res.get("status") == "error":
        return {"status": "error", "error": res.get("error"), "sql": res.get("sql"), "question": request.question}
    return {"status": "success", **res}


@router.post("/api/sovereign/formula")
def sd_compute_formula(request: SDFormulaRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return rt.db.compute_formula(request.table_id, request.formula)


@router.post("/api/sovereign/chart")
def sd_generate_chart(request: SDChartRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return rt.db.generate_chart_config(request.table_id, request.request)


@router.post("/api/sovereign/find-replace")
def sd_find_replace(request: SDFindReplaceRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    result = rt.db.find_replace(request.table_id, request.find, request.replace, request.column, request.case_sensitive)
    return {"status": "success", **result}


@router.post("/api/sovereign/filter")
def sd_filter_data(request: SDFilterRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", **rt.db.filter_data(request.table_id, request.filters)}


# ── Sync to Brain & Export/Import ─────────────────────────────────────────────


@router.post("/api/sovereign/tables/{table_id}/sync-to-brain")
def sd_sync_table_to_brain(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    csv_text = rt.db.export_csv(table_id)
    if not csv_text or csv_text.count("\n") <= 1:
        raise HTTPException(status_code=404, detail="Table not found or empty")
    tables = rt.db.list_tables()
    table = next((t for t in tables if t["id"] == table_id), None)
    table_name = table["name"] if table else f"Table_{table_id}"
    doc = rt.rag.ingest_text(title=f"Ledger: {table_name}", content=csv_text, source="ledger")
    return {"status": "success", "table": table_name, "indexed": True, "document": doc}


@router.post("/api/sovereign/sync-all-to-brain")
def sd_sync_all_to_brain(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    tables = rt.db.list_tables()
    synced = 0
    errors = []
    for t in tables:
        try:
            csv_text = rt.db.export_csv(t["id"])
            if not csv_text or csv_text.count("\n") <= 1:
                continue
            rt.rag.ingest_text(title=f"Ledger: {t['name']}", content=csv_text, source="ledger")
            synced += 1
        except Exception as e:
            errors.append({"table": t["name"], "error": str(e)})
    return {"status": "success", "synced": synced, "total": len(tables), "errors": errors}


@router.get("/api/sovereign/tables/{table_id}/export-csv")
def sd_export_csv(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> PlainTextResponse:
    csv_text = rt.db.export_csv(table_id)
    return PlainTextResponse(
        content=csv_text,
        headers={"Content-Disposition": f'attachment; filename="table_{table_id}.csv"'},
    )


@router.get("/api/sovereign/tables/{table_id}/export-xlsx")
def sd_export_xlsx(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> Response:
    try:
        xlsx_bytes = rt.db.export_xlsx(table_id)
    except ImportError as e:
        raise HTTPException(status_code=501, detail=f"XLSX export unavailable: {e}")
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="table_{table_id}.xlsx"'},
    )


class SDExportPDFRequest(BaseModel):
    title: str = "Ledger Export"
    subtitle: str = ""
    headers: Optional[list] = None
    data: Optional[list] = None


@router.post("/api/sovereign/export-pdf")
def sd_export_pdf(request: SDExportPDFRequest, rt: BrendaRuntime = Depends(get_runtime)) -> Response:
    try:
        pdf_bytes = rt.db.export_pdf(
            title=request.title,
            subtitle=request.subtitle,
            table_headers=request.headers,
            table_data=request.data,
        )
    except ImportError as e:
        raise HTTPException(status_code=501, detail=f"PDF export unavailable: {e}")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="ledger_export.pdf"'},
    )


@router.post("/api/sovereign/tables/{table_id}/import-csv")
def sd_import_csv(table_id: int, request: SDImportCSVRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    result = rt.db.import_csv(table_id, request.csv_text, request.has_header)
    return {"status": "success", **result}


@router.post("/api/sovereign/import-csv-new")
def sd_import_csv_new_table(request: SDImportCSVNewRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    result = rt.db.import_csv_new_table(request.name, request.csv_text)
    return {"status": "success", **result}


# ── Triggers ──────────────────────────────────────────────────────────────────


@router.get("/api/sovereign/tables/{table_id}/triggers")
def sd_list_triggers(table_id: int, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "triggers": rt.db.list_triggers(table_id)}


@router.post("/api/sovereign/triggers")
def sd_create_trigger(request: SDCreateTriggerRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    trig = rt.db.create_trigger(
        request.table_id,
        request.event_type,
        request.action_type,
        condition=request.condition,
        action_config=request.action_config,
    )
    return {"status": "success", "trigger": trig}


@router.delete("/api/sovereign/triggers/{trigger_id}")
def sd_delete_trigger(trigger_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "deleted": rt.db.delete_trigger(trigger_id)}


@router.patch("/api/sovereign/triggers/{trigger_id}/toggle")
def sd_toggle_trigger(trigger_id: str, request: SDToggleTriggerRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "updated": rt.db.toggle_trigger(trigger_id, request.enabled)}


# ── Interactive Builder ───────────────────────────────────────────────────────


@router.get("/api/builder/sources")
def builder_list_sources(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return list_available_sources(rt.db, rt.rag)


@router.post("/api/builder/clarify")
def builder_clarify(req: BuilderClarifyRequest) -> dict:
    return clarify_request(req.target, req.prompt, req.active_id)


@router.post("/api/builder/plan")
def builder_plan(req: BuilderPlanRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return create_plan(
        sovereign_db=rt.db,
        memory_manager=rt.rag,
        target=req.target,
        prompt=req.prompt,
        answers=req.answers,
        source_ids=req.source_ids,
        active_id=req.active_id,
    )


@router.post("/api/builder/execute")
def builder_execute(req: BuilderExecuteRequest, rt: BrendaRuntime = Depends(get_runtime)) -> StreamingResponse:
    return StreamingResponse(
        execute_plan_stream(rt.db, req.plan_id),
        media_type="text/event-stream",
    )


@router.post("/api/builder/undo")
def builder_undo(req: BuilderUndoRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return undo_execution(rt.db, req.undo_token)



