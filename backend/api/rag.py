"""Tier 2 API: Brain (RAG) Router."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response

from api.schemas import AnswerRagRequest, IngestDocRequest, SearchRagRequest
from runtime import BrendaRuntime, get_runtime
from security.taint import provenance_tracker, scan_text_for_injection

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.get("/docs")
def list_documents(rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    docs = rt.db.list_brain_documents()
    for d in docs:
        raw_path = _find_raw_file(d["id"])
        d["has_raw_pdf"] = bool(raw_path and raw_path.lower().endswith(".pdf"))
    return {
        "documents": docs,
        "embedder_degraded": rt.vector_store.degraded,
        "embedder_warning": rt.vector_store.degraded_reason,
    }


def _find_raw_file(doc_id: str) -> str | None:
    from core.app_paths import get_data_dir

    uploads_dir = str(get_data_dir() / "uploads")
    if not os.path.isdir(uploads_dir):
        return None
    for fname in os.listdir(uploads_dir):
        if fname.startswith(f"{doc_id}."):
            return os.path.join(uploads_dir, fname)
    return None


@router.get("/docs/{doc_id}")
def get_document(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.db.get_brain_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    raw_path = _find_raw_file(doc_id)
    doc["has_raw_pdf"] = bool(raw_path and raw_path.lower().endswith(".pdf"))
    return {"document": doc}


@router.get("/docs/{doc_id}/raw")
def get_document_raw(doc_id: str) -> FileResponse:
    raw_path = _find_raw_file(doc_id)
    if not raw_path or not os.path.exists(raw_path):
        raise HTTPException(status_code=404, detail="Raw file not found")
    media = "application/pdf" if raw_path.lower().endswith(".pdf") else "application/octet-stream"
    return FileResponse(raw_path, media_type=media, headers={"Content-Disposition": "inline"})


@router.get("/docs/{doc_id}/thumbnail")
def get_document_thumbnail(doc_id: str) -> Response:
    """Render first PDF page as a lightweight PNG thumbnail for Brain cards."""
    import io
    import pypdfium2 as pdfium

    raw_path = _find_raw_file(doc_id)
    if not raw_path or not raw_path.lower().endswith(".pdf") or not os.path.exists(raw_path):
        raise HTTPException(status_code=404, detail="PDF file not found")
    pdf = pdfium.PdfDocument(raw_path)
    try:
        if len(pdf) == 0:
            raise HTTPException(status_code=404, detail="PDF has no pages")
        pil_img = pdf[0].render(scale=72 / 72).to_pil()
        buf = io.BytesIO()
        pil_img.save(buf, format="PNG")
        return Response(
            content=buf.getvalue(),
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=3600"},
        )
    finally:
        pdf.close()


@router.get("/docs/{doc_id}/pages")
def get_document_pages(doc_id: str) -> dict:
    """Render PDF pages as crisp PNGs via pypdfium2 for Acrobat-style viewing."""
    import base64
    import io
    import pypdfium2 as pdfium

    raw_path = _find_raw_file(doc_id)
    if not raw_path or not raw_path.lower().endswith(".pdf") or not os.path.exists(raw_path):
        raise HTTPException(status_code=404, detail="PDF file not found")
    pages = []
    pdf = pdfium.PdfDocument(raw_path)
    try:
        for idx in range(len(pdf)):
            pil_img = pdf[idx].render(scale=150 / 72).to_pil()
            buf = io.BytesIO()
            pil_img.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            pages.append({"page": idx + 1, "data_url": f"data:image/png;base64,{b64}"})
        return {"page_count": len(pages), "pages": pages}
    finally:
        pdf.close()


@router.post("/ingest")
def ingest_document(req: IngestDocRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    doc = rt.rag.ingest_text(title=req.title, content=req.content, source=req.source)
    return {"document": doc}


@router.post("/upload")
async def upload_document(file: UploadFile = File(...), rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    raw = await file.read()
    try:
        doc = rt.rag.ingest_file_bytes(filename=file.filename or "untitled.txt", raw_bytes=raw)
        return {"document": doc}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/docs/{doc_id}")
def delete_document(doc_id: str, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    deleted = rt.db.delete_brain_document(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    rt.vector_store.delete_document(doc_id)
    return {"deleted": True, "doc_id": doc_id}


@router.post("/search")
def search_rag(req: SearchRagRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    res = rt.rag.search_with_sql(req.query, limit=req.limit)
    hits = res["hits"]
    for h in hits:
        h["tainted"] = True
        h["injection_flagged"] = scan_text_for_injection(h.get("content", ""))
    sql_result = res.get("sql_result")
    if sql_result is not None:
        sql_result["tainted"] = True
    return {"query": req.query, "hits": hits, "sql_result": sql_result}


@router.post("/answer")
def answer_rag(req: AnswerRagRequest, rt: BrendaRuntime = Depends(get_runtime)) -> dict:
    llm_client, _eff_tier, _suffix = rt.model_manager.resolve_tier(
        req.model_tier,
        tier1_llm=rt.llm,
        tier2_llm=rt.reasoner_llm,
        tier3_llm=rt.coder_llm,
    )

    def _answer_fn(prompt: str) -> str:
        import re

        msgs = [{"role": "user", "content": prompt}]
        res = llm_client.chat(
            msgs,
            temperature=0.0,
            max_tokens=1024 if _eff_tier != "tier_1" else 512,
            seed=42,
        )
        txt = res.get("content") or ""
        return re.sub(r"<think>.*?</think>", "", txt, flags=re.DOTALL).strip()

    out = rt.rag.answer_query(req.query, limit=req.limit, answer_fn=_answer_fn)
    provenance_tracker.record_untrusted(req.session_id, "rag_retrieved")
    for h in out.get("hits", []):
        h["tainted"] = True
        h["injection_flagged"] = scan_text_for_injection(h.get("content", ""))
    out["origin"] = "rag_retrieved"
    return out
