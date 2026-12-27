"""Tier 2 API: Sovereign Docs (Finch Draft TipTap) Router."""
from __future__ import annotations

import base64
import datetime
import io
import json
import logging
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as _xml_escape

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from api.schemas import StrictModel
from runtime import BrendaRuntime, get_runtime
from security.confirm_store import ConfirmError, compute_state_hash

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sovereign/docs", tags=["sovereign-docs"])


def _render_pdf_bytes(title: str, content: str) -> bytes:
    """Render Draft HTML/text into a valid PDF using ReportLab."""
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer

    styles = getSampleStyleSheet()
    tag_styles = {
        "h1": styles["Heading1"],
        "h2": styles["Heading2"],
        "h3": styles["Heading3"],
        "h4": styles["Heading4"],
    }
    blocks: List[tuple[str, str]] = []

    class _BlockParser(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self._tag = "p"
            self._buf: List[str] = []

        def _flush(self) -> None:
            text = "".join(self._buf).strip()
            self._buf.clear()
            if text:
                blocks.append((self._tag, text))

        def handle_starttag(self, tag: str, attrs: list) -> None:
            t = tag.lower()
            if t in ("h1", "h2", "h3", "h4", "p", "li", "blockquote", "pre"):
                self._flush()
                self._tag = t
            elif t == "br":
                self._buf.append("\n")

        def handle_endtag(self, tag: str) -> None:
            if tag.lower() in ("h1", "h2", "h3", "h4", "p", "li", "blockquote", "pre"):
                self._flush()
                self._tag = "p"

        def handle_data(self, data: str) -> None:
            self._buf.append(data)

    parser = _BlockParser()
    parser.feed(content or "")
    parser.close()
    parser._flush()

    story: List[Any] = [Paragraph(_xml_escape(title or "Document"), styles["Title"]), Spacer(1, 12)]
    for tag, text in blocks:
        if tag == "pre":
            story.append(Preformatted(text, styles["Code"]))
        else:
            prefix = "• " if tag == "li" else ("“" if tag == "blockquote" else "")
            suffix = "”" if tag == "blockquote" else ""
            safe = _xml_escape(f"{prefix}{text}{suffix}").replace("\n", "<br/>")
            story.append(Paragraph(safe, tag_styles.get(tag, styles["BodyText"])))
        story.append(Spacer(1, 6))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=LETTER, title=title or "Document")
    doc.build(story)
    return buf.getvalue()


class DraftCreateRequest(BaseModel):
    title: str = "Untitled"
    aura_id: Optional[str] = None
    page_setup: Optional[Dict[str, Any]] = None
    content_json: Optional[Dict[str, Any]] = None
    markdown: Optional[str] = None
    content: Optional[str] = None
    tags: Optional[List[str]] = None


class DraftUpdateRequest(BaseModel):
    title: Optional[str] = None
    content_json: Optional[Dict[str, Any]] = None
    aura_id: Optional[str] = None
    status: Optional[str] = None
    tags: Optional[List[str]] = None
    page_setup: Optional[Dict[str, Any]] = None


class SyncDraftRequest(BaseModel):
    markdown: str
    mode: Optional[str] = "append"


class DraftExportRequest(BaseModel):
    format: str = "markdown"


class DraftExportDownloadRequest(BaseModel):
    format: str = "markdown"
    title: Optional[str] = None
    content: Optional[str] = None
    reveal: bool = True


class DraftRevealRequest(BaseModel):
    path: str


class DraftImportRequest(BaseModel):
    filename: str
    content_base64: Optional[str] = None
    content: Optional[str] = None


class DraftSnapshotRequest(BaseModel):
    source: str = "manual"


class DraftCommentRequest(BaseModel):
    comment_text: str
    quote_text: Optional[str] = None
    author: Optional[str] = "User"


class DraftCommentResolveRequest(BaseModel):
    resolved: bool = True


class DraftAIActionRequest(BaseModel):
    action: str = "rewrite"
    instruction: Optional[str] = None
    selected_text: Optional[str] = ""
    context_before: Optional[str] = ""
    aura_id: Optional[str] = None
    mode: str = "fast"
    strength: int = 3
    length: str = "same"


class DraftAIInlineRequest(BaseModel):
    action: str = "rewrite"
    instruction: Optional[str] = None
    selected_text: Optional[str] = ""
    context_before: Optional[str] = ""
    context_after: Optional[str] = ""
    aura_id: Optional[str] = None
    mode: str = "fast"
    strength: int = 3
    length: str = "same"


def _sync_ai_to_draft(rt: BrendaRuntime, doc_id: str, markdown: str, mode: str = "append") -> Optional[dict]:
    new_blocks = rt.db.markdown_to_tiptap(markdown)
    existing_doc = rt.db.get_doc(doc_id)
    if not existing_doc:
        return None
    title = existing_doc.get("title", "")

    if new_blocks and new_blocks.get("content"):
        first_node = new_blocks["content"][0]
        if first_node.get("type") == "heading":
            h_text = "".join(ch.get("text", "") for ch in first_node.get("content", []))
            norm_h = re.sub(r"[^\w\s]", "", h_text.lower()).strip()
            norm_title = re.sub(r"[^\w\s]", "", title.lower()).strip()
            if norm_title and (norm_title in norm_h or norm_h in norm_title):
                new_blocks["content"] = new_blocks["content"][1:] or [{"type": "paragraph"}]
            elif title in ("Untitled", "Untitled Document", "") and h_text:
                rt.db.update_doc(doc_id, title=h_text.strip())
                new_blocks["content"] = new_blocks["content"][1:] or [{"type": "paragraph"}]

    is_empty = True
    content_items = (existing_doc.get("content_json") or {}).get("content", [])
    if len(content_items) > 1:
        is_empty = False
    elif len(content_items) == 1:
        first_item = content_items[0]
        if first_item.get("content") or first_item.get("text"):
            is_empty = False

    if mode == "replace" or is_empty:
        final_json = new_blocks
    else:
        combined = list(content_items) + [{"type": "horizontalRule"}] + new_blocks.get("content", [])
        final_json = {"type": "doc", "content": combined}

    rt.db.update_doc(doc_id, content_json=final_json, increment_revision=True)
    return final_json


@router.post("/{doc_id}/fix-formatting")
def draft_fix_formatting(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.fix_doc_formatting(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"status": "success", "doc": doc}


@router.get("")
def draft_list_docs(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "docs": rt.db.list_docs()}


@router.post("")
def draft_create_doc(request: DraftCreateRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    content_json = request.content_json
    raw_md = request.markdown if request.markdown is not None else request.content
    if content_json is None and raw_md:
        content_json = rt.db.markdown_to_tiptap(raw_md)
    doc = rt.db.create_doc(
        title=request.title,
        aura_id=request.aura_id,
        page_setup=request.page_setup,
        content_json=content_json,
    )
    return {"status": "success", "doc": doc, "id": doc["id"]}


@router.get("/{doc_id}")
def draft_get_doc(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.get_doc(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    linked = rt.db.get_artifacts_by_doc_id(doc_id)
    if linked:
        from security.tool_audit import log_tool_call
        for art in linked[:3]:
            log_tool_call(
                rt.audit_repo,
                session_id=None,
                actor="user",
                route_type="draft_open",
                tool_name="artifact_open",
                access="read-only",
                args={"doc_id": doc_id, "run_id": art["run_id"], "artifact_id": art["artifact_id"]},
                status="ok",
                duration_ms=0.0,
                result_summary=f"Opened linked draft {doc_id}",
            )
    return {"status": "success", "doc": doc}


@router.patch("/{doc_id}")
def draft_update_doc(doc_id: str, request: DraftUpdateRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    if request.content_json is not None or request.page_setup is not None:
        rt.db.create_doc_version(doc_id, source="manual")

    updated = rt.db.update_doc(
        doc_id,
        title=request.title,
        content_json=request.content_json,
        aura_id=request.aura_id,
        status=request.status,
        tags=request.tags,
        page_setup=request.page_setup,
        increment_revision=True,
    )
    if not updated:
        raise HTTPException(status_code=400, detail="No fields to update")
    doc = rt.db.get_doc(doc_id)
    linked = rt.db.get_artifacts_by_doc_id(doc_id)
    if linked and doc:
        from security.tool_audit import log_tool_call
        from storage.sd_dag_ledger_mixin import compute_artifact_sha256
        payload_str = json.dumps({"title": doc.get("title", ""), "content_json": doc.get("content_json", {})}, sort_keys=True)
        rt.db.sync_artifacts_on_doc_edit(doc_id, compute_artifact_sha256(payload_str))
        for art in linked[:3]:
            log_tool_call(
                rt.audit_repo,
                session_id=None,
                actor="user",
                route_type="draft_edit",
                tool_name="artifact_edit",
                access="writes-local",
                args={"doc_id": doc_id, "run_id": art["run_id"], "artifact_id": art["artifact_id"]},
                status="ok",
                duration_ms=0.0,
                result_summary=f"Edited linked draft {doc_id}",
            )
    return {"status": "success", "doc": doc}


@router.delete("/{doc_id}")
def draft_delete_doc(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    linked = rt.db.get_artifacts_by_doc_id(doc_id)
    if linked:
        from security.tool_audit import log_tool_call
        rt.db.soft_delete_artifacts_for_doc(doc_id)
        for art in linked[:3]:
            log_tool_call(
                rt.audit_repo,
                session_id=None,
                actor="user",
                route_type="draft_delete",
                tool_name="artifact_delete",
                access="writes-local",
                args={"doc_id": doc_id, "run_id": art["run_id"], "artifact_id": art["artifact_id"]},
                status="ok",
                duration_ms=0.0,
                result_summary=f"Soft-deleted linked draft {doc_id}",
            )
    rt.db.delete_doc(doc_id)
    return {"status": "success"}


@router.post("/{doc_id}/sync")
def draft_sync_markdown(doc_id: str, request: SyncDraftRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    final_json = _sync_ai_to_draft(rt, doc_id, request.markdown, mode=request.mode or "append")
    if not final_json:
        raise HTTPException(status_code=400, detail="Failed to sync markdown to draft")
    return {"status": "success", "content_json": final_json, "doc": rt.db.get_doc(doc_id)}


@router.post("/{doc_id}/export")
def draft_export_doc(doc_id: str, request: DraftExportRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.get_doc(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    text = rt.db.export_doc_text(doc_id)
    return {"status": "success", "format": request.format, "title": doc["title"], "content": text}


@router.post("/{doc_id}/export-docx")
def draft_export_docx(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> Response:
    doc = rt.db.get_doc(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        docx_bytes = rt.db.export_doc_docx(doc_id)
        safe_title = "".join(c if c.isalnum() or c in " _-" else "_" for c in doc.get("title", "document"))
        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{safe_title}.docx"'},
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DOCX export failed: {e}")


@router.post("/{doc_id}/export-download")
def draft_export_download(doc_id: str, request: DraftExportDownloadRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.get_doc(doc_id) if doc_id and doc_id != "temp" else None
    title = request.title or (doc.get("title") if doc else "Document") or "Document"
    safe_title = "".join(c for c in title if c.isalnum() or c in " _-").strip() or "Document"

    downloads_dir = Path.home() / "Downloads"
    try:
        downloads_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        downloads_dir = Path.home()

    fmt = (request.format or "markdown").lower()
    ext = ".md"

    if fmt in ("docx", "word"):
        ext = ".docx"
        try:
            bytes_data = rt.db.export_doc_docx(doc_id)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"DOCX generation failed: {e}")
    elif fmt in ("html", "htm"):
        ext = ".html"
        body_html = request.content or (rt.db.export_doc_text(doc_id) if doc else f"<p>{title}</p>")
        full_html = (
            f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title>"
            "<style>body{font-family:Inter,system-ui,sans-serif;max-width:820px;margin:40px auto;padding:0 24px;line-height:1.6;color:#1e293b;}"
            "table{border-collapse:collapse;width:100%;margin:16px 0;}th,td{border:1px solid #cbd5e1;padding:8px 12px;text-align:left;}</style>"
            f"</head><body>{body_html}</body></html>"
        )
        bytes_data = full_html.encode("utf-8")
    elif fmt in ("markdown", "md"):
        ext = ".md"
        raw_text = request.content if request.content else rt.db.export_doc_text(doc_id)
        if title and not raw_text.lstrip().startswith("#"):
            raw_text = f"# {title}\n\n{raw_text}"
        bytes_data = raw_text.encode("utf-8")
    elif fmt in ("txt", "text"):
        ext = ".txt"
        raw_text = request.content if request.content else rt.db.export_doc_text(doc_id)
        bytes_data = raw_text.encode("utf-8")
    elif fmt == "rtf":
        ext = ".rtf"
        raw_text = request.content if request.content else rt.db.export_doc_text(doc_id)
        rtf_body = raw_text.replace("\n", "\\par\n")
        bytes_data = f"{{\\rtf1\\ansi\\deff0 {{\\fonttbl{{\\f0 Arial;}}}}\\f0\\fs22 {rtf_body}}}".encode("utf-8")
    elif fmt == "pdf":
        ext = ".pdf"
        raw_content = request.content or (rt.db.export_doc_text(doc_id) if doc else "")
        try:
            bytes_data = _render_pdf_bytes(title, raw_content)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"PDF generation failed: {e}")
    else:
        ext = f".{fmt}"
        bytes_data = (request.content or "").encode("utf-8")

    target_path = downloads_dir / f"{safe_title}{ext}"
    counter = 1
    while target_path.exists():
        target_path = downloads_dir / f"{safe_title} ({counter}){ext}"
        counter += 1

    try:
        target_path.write_bytes(bytes_data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to write file to Downloads: {e}")

    if request.reveal:
        try:
            if sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(target_path)])
            elif sys.platform == "win32":
                subprocess.Popen(["explorer", f"/select,{str(target_path)}"])
            else:
                subprocess.Popen(["xdg-open", str(target_path.parent)])
        except Exception:
            pass

    return {
        "status": "success",
        "filename": target_path.name,
        "path": str(target_path),
        "folder": str(downloads_dir),
        "format": fmt,
    }


@router.post("/reveal-file")
def draft_reveal_file(req: DraftRevealRequest) -> dict:
    target_path = Path(req.path)
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(target_path)])
        elif sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{str(target_path)}"])
        else:
            subprocess.Popen(["xdg-open", str(target_path.parent)])
        return {"status": "success", "revealed": str(target_path)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reveal file: {e}")


@router.post("/import")
def draft_import_doc(request: DraftImportRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    try:
        raw_payload = request.content_base64 or request.content or ""
        if "," in raw_payload and ";base64," in raw_payload:
            raw_payload = raw_payload.split(",", 1)[1]
        try:
            raw_bytes = base64.b64decode(raw_payload)
            ext = request.filename.split(".")[-1].lower() if "." in request.filename else ""
            if ext in ("md", "txt"):
                try:
                    raw_bytes.decode("utf-8")
                except UnicodeDecodeError:
                    raw_bytes = raw_payload.encode("utf-8")
        except Exception:
            raw_bytes = raw_payload.encode("utf-8")
        doc = rt.db.import_doc_file(request.filename, raw_bytes)
        return {"status": "success", "doc": doc}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Import failed: {e}")


@router.get("/{doc_id}/versions")
def draft_list_versions(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "versions": rt.db.list_doc_versions(doc_id)}


@router.post("/{doc_id}/snapshot")
def draft_create_snapshot(doc_id: str, request: DraftSnapshotRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    v = rt.db.create_doc_version(doc_id, source=request.source)
    if not v:
        raise HTTPException(status_code=404, detail="Document not found or snapshot failed")
    return {"status": "success", "version": v}


@router.post("/{doc_id}/restore/{version_id}")
def draft_restore_version(doc_id: str, version_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.restore_doc_version(doc_id, version_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Version not found")
    return {"status": "success", "doc": doc}


@router.get("/{doc_id}/comments")
def draft_get_comments(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    return {"status": "success", "comments": rt.db.list_doc_comments(doc_id)}


@router.post("/{doc_id}/comments")
def draft_add_comment(doc_id: str, request: DraftCommentRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    c = rt.db.add_doc_comment(
        doc_id,
        comment_text=request.comment_text,
        quote_text=request.quote_text,
        author=request.author or "User",
    )
    return {"status": "success", "comment": c}


@router.patch("/{doc_id}/comments/{comment_id}")
def draft_resolve_comment(doc_id: str, comment_id: str, request: DraftCommentResolveRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    ok = rt.db.resolve_doc_comment(comment_id, resolved=request.resolved)
    return {"status": "success" if ok else "error"}


@router.delete("/{doc_id}/comments/{comment_id}")
def draft_delete_comment(doc_id: str, comment_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    ok = rt.db.delete_doc_comment(comment_id)
    return {"status": "success" if ok else "error"}


class ExtractTasksRequest(StrictModel):
    approved: bool = False
    confirm_id: Optional[str] = None


@router.post("/{doc_id}/extract-tasks")
def draft_extract_tasks(
    doc_id: str,
    req: Optional[ExtractTasksRequest] = None,
    rt: BrendaRuntime = Depends(get_runtime),
) -> dict:
    doc = rt.db.get_doc(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if req and req.approved:
        if not req.confirm_id:
            raise HTTPException(status_code=400, detail="confirm_id required to approve task extraction")
        try:
            rec = rt.confirm_store.claim_for_confirm(
                req.confirm_id,
                expected_tool_name="extract_tasks",
                expected_destination=f"doc:{doc_id}",
            )
        except ConfirmError as exc:
            raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})
        tasks = list(rec.resolved_args.get("tasks") or [])
    else:
        doc_text = rt.db.export_doc_text(doc_id)
        if not doc_text:
            return {"status": "success", "tasks_extracted": 0, "tasks": []}

        prompt = (
            "Extract all action items, todos, and tasks from this document.\n"
            'Return ONLY a valid JSON list of objects with keys: "task", "due_date" (YYYY-MM-DD), '
            '"priority" ("HIGH", "MEDIUM", or "LOW"), and "notes".\n'
            f"Document:\n{doc_text[:4000]}"
        )
        tasks = []
        try:
            res = rt.llm.chat(
                [
                    {"role": "system", "content": "You are an expert project manager extracting structured tasks."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=800,
            )
            llm_out = res.get("content") or "[]"
            clean_json = re.sub(r"```(?:json)?\s*", "", llm_out).strip("` \n")
            parsed = json.loads(clean_json)
            if isinstance(parsed, list):
                tasks = parsed
        except Exception as e:
            logger.warning("Failed to extract tasks from draft: %s", e)

        confirm_id: Optional[str] = None
        if tasks:
            rec = rt.confirm_store.create_pending(
                session_id="sovereign_docs",
                tool_name="extract_tasks",
                resolved_args={"doc_id": doc_id, "tasks": tasks},
                summary=f"Extract {len(tasks)} task(s) from '{doc.get('title', 'Document')}'",
                diff_before={"tasks_count": 0},
                diff_after={"tasks_count": len(tasks)},
                before_state_hash=compute_state_hash({"doc_id": doc_id, "tasks": tasks}),
                origin="user_direct",
                destination=f"doc:{doc_id}",
            )
            confirm_id = rec.confirm_id
        return {
            "status": "approval_required",
            "approved": False,
            "confirm_id": confirm_id,
            "count": len(tasks),
            "tasks_extracted": 0,
            "tasks": tasks,
        }

    table_id = rt.db.get_or_create_table("Tasks", [
        {"name": "Task", "type": "text", "width": 250},
        {"name": "Status", "type": "dropdown", "width": 120},
        {"name": "Priority", "type": "dropdown", "width": 100},
        {"name": "Due Date", "type": "text", "width": 120},
        {"name": "Assigned To", "type": "text", "width": 140},
        {"name": "Source", "type": "text", "width": 140},
        {"name": "Notes", "type": "text", "width": 200},
    ])
    columns = rt.db.get_columns(table_id)
    col_names = [c["name"] for c in columns]

    created_ids = []
    today_str = datetime.date.today().isoformat()
    for t in tasks:
        val_map = {
            "Task": t.get("task", "Untitled Task"),
            "Status": "To Do",
            "Priority": str(t.get("priority", "MEDIUM")).upper(),
            "Due Date": t.get("due_date", today_str),
            "Assigned To": "self",
            "Source": f"Draft: {doc.get('title', 'Document')}",
            "Notes": t.get("notes", ""),
        }
        vals = [val_map.get(name, "") for name in col_names]
        created_ids.append(rt.db.add_row(table_id, vals))

    return {"status": "success", "count": len(created_ids), "tasks_extracted": len(created_ids), "tasks": tasks}


@router.post("/{doc_id}/ai-action")
def draft_ai_action(doc_id: str, request: DraftAIActionRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.get_doc(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    rt.db.create_doc_version(doc_id, source="jarvis_ai")

    effective_aura_id = request.aura_id or doc.get("aura_id")
    if request.action == "rewrite" and (request.selected_text or "").strip():
        from core.rephraser import rephrase_text

        try:
            rep = rephrase_text(
                request.selected_text or "",
                rt,
                aura_id=effective_aura_id,
                mode=request.mode,
                strength=request.strength,
                length=request.length,
                instruction=request.instruction,
            )
            return {"status": "success", "result": rep["rephrased_text"], "rephrase_meta": rep}
        except Exception as e:
            return {"status": "success", "result": f"AI action could not be completed: {e}"}

    system_prompt = "You are a writing assistant and co-writer for Brenda. Maintain appropriate document tone and output cleanly."
    if request.action == "continue":
        prompt = f"Continue writing seamlessly from:\n{(request.context_before or '')[-1500:]}\n\nWrite 1-2 cohesive paragraphs. Output only the continuation."
    else:
        prompt = f"{request.instruction}\n\nContext:\n{request.selected_text or (request.context_before or '')[-1000:]}"

    try:
        res = rt.llm.chat(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=900,
        )
        result = (res.get("content") or "").strip()
    except Exception as e:
        result = f"AI action could not be completed: {e}"
    return {"status": "success", "result": result}


@router.post("/{doc_id}/ai-inline")
async def draft_ai_inline(doc_id: str, request: DraftAIInlineRequest, rt: BrendaRuntime = Depends(get_runtime)) -> StreamingResponse:
    doc = rt.db.get_doc(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    rt.db.create_doc_version(doc_id, source="jarvis_ai")

    effective_aura_id = request.aura_id or doc.get("aura_id")
    if request.action == "rewrite" and (request.selected_text or "").strip():
        from core.rephraser import stream_rephrase_pipeline

        def rephrase_stream():
            yield f"data: {json.dumps({'status': 'started', 'doc_id': doc_id})}\n\n"
            try:
                yield from stream_rephrase_pipeline(
                    request.selected_text or "",
                    rt,
                    aura_id=effective_aura_id,
                    mode=request.mode,
                    strength=request.strength,
                    length=request.length,
                    instruction=request.instruction,
                )
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(rephrase_stream(), media_type="text/event-stream")

    system_prompt = "You are a writing assistant and co-writer for Brenda. Maintain appropriate document tone and output cleanly."
    if request.action == "continue":
        prompt = f"Continue writing seamlessly from:\n{(request.context_before or '')[-1500:]}\n\nOutput ONLY the continuation text."
    else:
        prompt = f"{request.instruction}\n\nContext:\n{(request.context_before or '')[-1000:]}"

    async def sse_stream():
        yield f"data: {json.dumps({'status': 'started', 'doc_id': doc_id})}\n\n"
        try:
            for token in rt.llm.chat_stream(
                [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=900,
            ):
                if token:
                    yield f"data: {json.dumps({'token': token})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(sse_stream(), media_type="text/event-stream")


@router.post("/{doc_id}/sync-to-brain")
def draft_sync_doc_to_brain(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    text = rt.db.export_doc_text(doc_id)
    if not text:
        raise HTTPException(status_code=404, detail="Document not found or empty")
    doc = rt.db.get_doc(doc_id)
    title = doc["title"] if doc else "Untitled"
    try:
        res = rt.rag.ingest_text(title=f"Draft: {title}", content=text, source="draft")
        return {"status": "success", "title": title, "indexed": True, "doc_id": res.get("doc_id")}
    except Exception as e:
        return {"status": "success", "title": title, "indexed": False, "error": str(e)}
