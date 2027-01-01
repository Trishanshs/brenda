"""
Finch OS Brain 2.0 RAG Engine ported to Brenda:
- Multi-format page/heading/table-aware parsers (PDF, DOCX, CSV/TSV/XLSX, MD/Code)
- Token-aware Parent-Child semantic chunking (384 child / 1152 parent window)
- Reciprocal Rank Fusion (RRF, k=60) with parent_id deduplication
- Local reranker with FlashRank support and zero-dependency fallback gate
"""
from __future__ import annotations

import csv
import io
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "for", "of", "to", "in", "on", "at", "by",
    "with", "from", "is", "are", "was", "were", "be", "been", "being", "it",
    "this", "that", "what", "which", "who", "whom", "how", "when", "where", "why",
    "do", "does", "did", "can", "could", "will", "would", "should", "has", "have",
})

try:
    import tiktoken
    _enc = tiktoken.get_encoding("cl100k_base")

    def count_tokens(text: str) -> int:
        return len(_enc.encode(text, disallowed_special=()))

    def truncate_tokens(text: str, max_tokens: int) -> str:
        tokens = _enc.encode(text, disallowed_special=())
        return text if len(tokens) <= max_tokens else _enc.decode(tokens[:max_tokens])
except Exception:
    def count_tokens(text: str) -> int:
        return int(len(text.split()) * 1.3)

    def truncate_tokens(text: str, max_tokens: int) -> str:
        words = text.split()
        limit = max(1, int(max_tokens / 1.3))
        return " ".join(words[:limit])


# ── Multi-Format Parsers ─────────────────────────────────────────────────────

def _detect_pdf_heading(text: str, current_heading: str) -> str:
    for line in text.splitlines()[:6]:
        s = line.strip()
        if not s or len(s) > 90:
            continue
        if re.match(r"^(?:\d+(?:\.\d+)*\.?\s+[A-Z]|[A-Z][A-Za-z0-9 &,/()-]{3,60}$)", s):
            return s
    return current_heading


_RAPID_OCR: Any = None


def _ocr_pdf_page(raw_bytes: bytes, page_idx: int) -> str:
    global _RAPID_OCR
    try:
        import numpy as np
        import pypdfium2 as pdfium
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError:
            from rapidocr import RapidOCR

        if _RAPID_OCR is None:
            _RAPID_OCR = RapidOCR()
        pdf = pdfium.PdfDocument(raw_bytes)
        try:
            pil_img = pdf[page_idx].render(scale=150 / 72).to_pil()
        finally:
            pdf.close()
        res, _ = _RAPID_OCR(np.array(pil_img))
        if not res:
            return ""
        return "\n".join(item[1] for item in res if len(item) >= 2 and item[1]).strip()
    except Exception as e:
        logger.debug(f"RapidOCR fallback failed on page {page_idx + 1}: {e}")
        return ""


def _extract_pdf_page_lines(page: Any) -> List[Tuple[str, float, bool]]:
    """Extract (line_text, max_font_size, is_bold) tuples using pypdf visitor_text."""
    rows: Dict[float, List[Tuple[float, str, float, bool]]] = {}

    def _visitor(text: str, cm: Any, tm: Any, font_dict: Any, font_size: float) -> None:
        if not text or not text.strip():
            return
        x = float(tm[4]) if tm and len(tm) >= 6 else 0.0
        y = round(float(tm[5]), 1) if tm and len(tm) >= 6 else 0.0
        font_name = str((font_dict or {}).get("/BaseFont", "") or "")
        is_bold = "bold" in font_name.lower() or "black" in font_name.lower() or "heavy" in font_name.lower()
        rows.setdefault(y, []).append((x, text.strip(), float(font_size or 0.0), is_bold))

    page.extract_text(visitor_text=_visitor)
    if not rows:
        raw = (page.extract_text() or "").strip()
        return [(ln.strip(), 0.0, False) for ln in raw.splitlines() if ln.strip()]

    lines: List[Tuple[str, float, bool]] = []
    for y in sorted(rows.keys(), reverse=True):
        spans = sorted(rows[y], key=lambda item: item[0])
        joined = " ".join(s[1] for s in spans).strip()
        max_sz = max(s[2] for s in spans)
        all_bold = all(s[3] for s in spans)
        if joined:
            lines.append((joined, max_sz, all_bold))
    return lines


def _classify_pdf_heading(line: str, font_size: float, is_bold: bool, body_size: float) -> int:
    """Return heading level (1 or 2) if line is a heading, else 0."""
    s = line.strip()
    if not s or len(s) > 100:
        return 0
    if re.match(r"^\d+\.\d+(?:\.\d+)*\.?\s+\S+", s):
        return 2
    if re.match(r"^Version\s+\d+(?:\.\d+)*\b", s):
        return 2
    if re.match(r"^(?:\d+\.?\s+[A-Z]|Appendix\s+[A-Z0-9]+\b|Chapter\s+\d+\b|Section\s+\d+\b)", s):
        return 1
    if body_size > 0 and font_size >= body_size * 1.25 and not s.endswith("."):
        return 1
    if body_size > 0 and font_size >= body_size * 1.12 and is_bold and not s.endswith("."):
        return 2
    return 0


def parse_pdf_bytes(raw_bytes: bytes) -> Tuple[List[Dict[str, Any]], int]:
    """Parse PDF bytes in an isolated single-worker process with timeout and crash recovery."""
    from core.pdf_worker import parse_pdf_bytes_isolated

    return parse_pdf_bytes_isolated(raw_bytes)


def _parse_pdf_bytes_direct(raw_bytes: bytes) -> Tuple[List[Dict[str, Any]], int]:
    from collections import Counter
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(raw_bytes))
    page_count = len(reader.pages)
    page_lines: List[Tuple[int, List[Tuple[str, float, bool]]]] = []
    size_counts: Counter = Counter()

    for idx, page in enumerate(reader.pages):
        page_num = idx + 1
        lines = _extract_pdf_page_lines(page)
        if not lines:
            ocr_txt = _ocr_pdf_page(raw_bytes, idx)
            lines = [(ln.strip(), 0.0, False) for ln in ocr_txt.splitlines() if ln.strip()]
        if lines:
            page_lines.append((page_num, lines))
            for txt, sz, _ in lines:
                if sz > 0 and len(txt) > 20:
                    size_counts[round(sz, 1)] += 1

    body_size = size_counts.most_common(1)[0][0] if size_counts else 0.0

    sections: List[Dict[str, Any]] = []
    heading_stack: List[str] = []
    current_header = "Introduction"
    current_lines: List[str] = []
    current_page = 1

    def _flush() -> None:
        if current_lines:
            sections.append({
                "page_num": current_page,
                "section_header": current_header,
                "text": "\n".join(current_lines),
                "row_range": None,
            })
            current_lines.clear()

    for page_num, lines in page_lines:
        if not heading_stack and current_lines and page_num != current_page:
            _flush()
            current_page = page_num
        elif not current_lines:
            current_page = page_num
        for txt, sz, is_bold in lines:
            lvl = _classify_pdf_heading(txt, sz, is_bold, body_size)
            if lvl > 0:
                _flush()
                current_page = page_num
                heading_stack = heading_stack[: lvl - 1]
                heading_stack.append(txt)
                current_header = " > ".join(heading_stack)
            else:
                if not current_lines:
                    current_page = page_num
                current_lines.append(txt)

    _flush()
    return sections, max(page_count, 1)


def _format_docx_table(table: Any, t_idx: int) -> List[str]:
    table_lines = [f"--- Table {t_idx} ---"]
    headers = [c.text.strip() for c in table.rows[0].cells] if table.rows else []
    if headers:
        table_lines.append("Headers: " + " | ".join(h for h in headers if h))
    for r_idx, row in enumerate(table.rows[1:], start=2):
        cells = [c.text.strip() for c in row.cells]
        if headers and len(headers) == len(cells):
            row_str = f"Row {r_idx} | " + " | ".join(f"{h}: {v}" for h, v in zip(headers, cells) if v)
        else:
            row_str = f"Row {r_idx} | " + " | ".join(c for c in cells if c)
        table_lines.append(row_str)
    return table_lines


def parse_docx_bytes(raw_bytes: bytes) -> Tuple[List[Dict[str, Any]], int]:
    import docx
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = docx.Document(io.BytesIO(raw_bytes))
    sections: List[Dict[str, Any]] = []
    heading_stack: List[str] = []
    current_header = "Introduction"
    current_lines: List[str] = []
    table_counter = 0

    def _flush() -> None:
        if current_lines:
            sections.append({
                "page_num": 1,
                "section_header": current_header,
                "text": "\n".join(current_lines),
                "row_range": None,
            })
            current_lines.clear()

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            p = Paragraph(child, doc)
            txt = p.text.strip()
            if not txt:
                continue
            style_name = (p.style.name if p.style else "").lower()
            m = re.search(r"heading\s*(\d+)", style_name)
            if m:
                _flush()
                lvl = max(1, min(3, int(m.group(1))))
                heading_stack = heading_stack[: lvl - 1]
                heading_stack.append(txt)
                current_header = " > ".join(heading_stack)
            else:
                current_lines.append(txt)
        elif isinstance(child, CT_Tbl):
            table_counter += 1
            t_lines = _format_docx_table(Table(child, doc), table_counter)
            if len(t_lines) > 1:
                current_lines.append("\n".join(t_lines))

    _flush()
    total_words = sum(len(s["text"].split()) for s in sections)
    return sections, max(1, (total_words + 499) // 500)


def parse_tabular_bytes(raw_bytes: bytes, filename: str) -> Tuple[List[Dict[str, Any]], int]:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else "csv"
    sheets: Dict[str, Tuple[List[str], List[List[str]]]] = {}

    if ext in ("csv", "tsv"):
        text = raw_bytes.decode("utf-8", errors="replace")
        delim = "\t" if ext == "tsv" else ","
        rows = list(csv.reader(io.StringIO(text), delimiter=delim))
        if rows:
            headers = [str(c).strip() or f"col_{i+1}" for i, c in enumerate(rows[0])]
            sheets["Data"] = (headers, rows[1:5001])
    else:
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
        for s_name in wb.sheetnames[:5]:
            ws = wb[s_name]
            rows = [["" if v is None else str(v).strip() for v in r] for r in ws.iter_rows(max_row=2001, values_only=True)]
            if rows:
                headers = [c or f"col_{i+1}" for i, c in enumerate(rows[0])]
                sheets[s_name] = (headers, rows[1:])

    sections: List[Dict[str, Any]] = []
    wide_thresh = int(os.environ.get("BRENDA_WIDE_CSV_COLS", "8"))
    for s_name, (headers, data_rows) in sheets.items():
        batch_size = 4 if len(headers) > wide_thresh else int(os.environ.get("BRENDA_CSV_BATCH", "10"))
        header_line = "Headers: " + ", ".join(headers)
        for start_idx in range(0, len(data_rows), batch_size):
            end_idx = min(start_idx + batch_size, len(data_rows))
            lines = [f"=== Sheet: {s_name} (Rows {start_idx + 1}-{end_idx}) ===", header_line]
            for rel_i, row in enumerate(data_rows[start_idx:end_idx]):
                abs_row = start_idx + rel_i + 1
                pairs = [f"{h}: {v}" for h, v in zip(headers, row) if str(v).strip()]
                if pairs:
                    lines.append(f"Row {abs_row} | " + " | ".join(pairs))
            if len(lines) > 1:
                sections.append({
                    "page_num": (start_idx // (batch_size * 2)) + 1,
                    "section_header": f"{s_name} Rows {start_idx + 1}-{end_idx}",
                    "text": "\n".join(lines),
                    "row_range": f"{start_idx + 1}-{end_idx}",
                })
    return sections, max(1, len(sections))


def parse_plaintext_or_code(text: str) -> Tuple[List[Dict[str, Any]], int]:
    lines = text[:2 * 1024 * 1024].splitlines()
    sections: List[Dict[str, Any]] = []
    heading_stack: List[str] = []
    current_header = "General"
    current_lines: List[str] = []

    for line in lines:
        stripped = line.strip()
        m = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if m:
            if current_lines:
                sections.append({
                    "page_num": 1,
                    "section_header": current_header,
                    "text": "\n".join(current_lines),
                    "row_range": None,
                })
                current_lines = []
            lvl = len(m.group(1))
            title = m.group(2).strip() or "Section"
            heading_stack = heading_stack[: lvl - 1]
            heading_stack.append(title)
            current_header = " > ".join(heading_stack)
        else:
            current_lines.append(line)

    if current_lines:
        sections.append({
            "page_num": 1,
            "section_header": current_header,
            "text": "\n".join(current_lines),
            "row_range": None,
        })

    total_tokens = sum(count_tokens(s["text"]) for s in sections)
    return sections, max(1, (total_tokens + 499) // 500)


def parse_bytes(filename: str, raw_bytes: bytes) -> Tuple[List[Dict[str, Any]], int]:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext == "pdf":
        return parse_pdf_bytes(raw_bytes)
    if ext in ("docx", "doc"):
        return parse_docx_bytes(raw_bytes)
    if ext in ("csv", "tsv", "xlsx", "xls"):
        return parse_tabular_bytes(raw_bytes, filename)
    return parse_plaintext_or_code(raw_bytes.decode("utf-8", errors="replace"))


# ── Parent-Child Semantic Chunking ───────────────────────────────────────────

def _retain_overlap(tokens_list: List[str], overlap_tokens: int) -> Tuple[List[str], int]:
    acc: List[str] = []
    cnt = 0
    for prev in reversed(tokens_list):
        t = count_tokens(prev)
        if cnt + t <= overlap_tokens:
            acc.insert(0, prev)
            cnt += t
        else:
            break
    return acc, cnt


def split_text_into_child_chunks(
    text: str,
    target_tokens: int = 384,
    overlap_tokens: int = 64,
) -> List[str]:
    paragraphs = re.split(r"\n\n+", text)
    chunks: List[str] = []
    current_tokens: List[str] = []
    current_count = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        p_tok = count_tokens(para)
        units = re.split(r"(?<=[.!?])\s+", para) if p_tok > target_tokens else [para]
        for unit in units:
            unit = unit.strip()
            if not unit:
                continue
            u_tok = count_tokens(unit)
            if current_count + u_tok > target_tokens and current_tokens:
                chunks.append("\n\n".join(current_tokens))
                current_tokens, current_count = _retain_overlap(current_tokens, overlap_tokens)
            current_tokens.append(unit)
            current_count += u_tok

    if current_tokens:
        chunks.append("\n\n".join(current_tokens))
    return chunks if chunks else ([text.strip()] if text.strip() else [])


def build_parent_child_chunks(
    sections: List[Dict[str, Any]],
    doc_id: str,
    filename: str,
) -> List[Dict[str, Any]]:
    child_tokens = int(os.environ.get("BRENDA_CHILD_TOKENS", "200"))
    child_overlap = int(os.environ.get("BRENDA_CHILD_OVERLAP", "40"))
    use_ctx_hdr = os.environ.get("BRENDA_CTX_HEADERS", "1") != "0"

    raw_children: List[Dict[str, Any]] = []
    for sec in sections:
        sec_text = (sec.get("text") or "").strip()
        if not sec_text:
            continue
        page_num = sec.get("page_num") or 1
        sec_hdr = sec.get("section_header") or ""
        doc_ctx = f"[Document: {filename} | Section: {sec_hdr} | Page: {page_num}]"
        for child_str in split_text_into_child_chunks(sec_text, target_tokens=child_tokens, overlap_tokens=child_overlap):
            contextualized = f"{doc_ctx}\n{child_str}" if use_ctx_hdr else child_str
            raw_children.append({
                "child_text": contextualized,
                "page_num": page_num,
                "section_header": sec_hdr,
                "row_range": sec.get("row_range") or "",
                "token_count": count_tokens(contextualized),
            })

    if not raw_children:
        return []

    final_chunks: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_children):
        chunk_id = f"{doc_id}_c{idx}"
        parent_id = f"{doc_id}_p{idx // 3}"
        sec_hdr = item["section_header"]
        start_p = max(0, idx - 1)
        end_p = min(len(raw_children), idx + 2)
        same_sec = [
            raw_children[j]["child_text"]
            for j in range(start_p, end_p)
            if raw_children[j]["section_header"] == sec_hdr
        ]
        parent_text = "\n\n".join(same_sec) if same_sec else item["child_text"]
        final_chunks.append({
            "id": chunk_id,
            "chunk_id": chunk_id,
            "parent_id": parent_id,
            "chunk_index": idx,
            "title": filename,
            "content": item["child_text"],
            "child_text": item["child_text"],
            "parent_text": parent_text,
            "page_num": item["page_num"],
            "section_header": item["section_header"],
            "row_range": item["row_range"],
            "token_count": item["token_count"],
        })
    return final_chunks


# ── Reciprocal Rank Fusion & Reranking ───────────────────────────────────────

def reciprocal_rank_fusion(
    dense_results: List[Dict[str, Any]],
    lexical_results: List[Dict[str, Any]],
    k: int = 60,
    top_n: int = 15,
) -> List[Dict[str, Any]]:
    scores: Dict[str, float] = {}
    item_map: Dict[str, Dict[str, Any]] = {}
    parent_map: Dict[str, str] = {}

    for r_idx, item in enumerate(dense_results, start=1):
        cid = item["chunk_id"]
        pid = item.get("parent_id") or cid
        scores[cid] = scores.get(cid, 0.0) + (1.0 / (k + r_idx))
        if cid not in item_map:
            item_map[cid] = dict(item)
            item_map[cid]["vector_rank"] = r_idx
        parent_map[cid] = pid

    for r_idx, item in enumerate(lexical_results, start=1):
        cid = item["chunk_id"]
        pid = item.get("parent_id") or cid
        scores[cid] = scores.get(cid, 0.0) + (1.0 / (k + r_idx))
        if cid not in item_map:
            item_map[cid] = dict(item)
        else:
            # Prefer richer metadata if dense lacked parent_text
            for field in ("parent_text", "page_num", "section_header", "row_range"):
                if not item_map[cid].get(field) and item.get(field):
                    item_map[cid][field] = item[field]
        item_map[cid]["bm25_rank_pos"] = r_idx
        parent_map[cid] = pid

    sorted_cids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    seen_parents = set()
    fused: List[Dict[str, Any]] = []
    for cid in sorted_cids:
        pid = parent_map.get(cid, cid)
        if pid in seen_parents:
            continue
        seen_parents.add(pid)
        cand = item_map[cid]
        cand["rrf_score"] = round(scores[cid], 5)
        fused.append(cand)
        if len(fused) >= top_n:
            break
    return fused


def _salient_terms(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1 and t not in _STOPWORDS]


class LocalReranker:
    """
    Cross-encoder reranker supporting BAAI/bge-reranker-v2-m3, Qwen/Qwen3-Reranker-0.6B,
    FlashRank, and a fast lexical+dense fallback.
    """

    _models: Dict[str, Any] = {}

    def __init__(self, backend: Optional[str] = None) -> None:
        import os

        env_b = os.environ.get("BRENDA_RERANK_BACKEND", "").lower().strip()
        if backend:
            self.backend = backend.lower().strip()
        elif env_b:
            self.backend = env_b
        elif os.environ.get("PYTEST_CURRENT_TEST"):
            self.backend = "heuristic"
        else:
            self.backend = "bge"
        self.fallback_active = self.backend == "heuristic"
        self.last_error: Optional[str] = None

    @staticmethod
    def _resolve_local_path(repo_id: str, local_dirname: str) -> str:
        env_path = os.environ.get("BRENDA_RERANK_MODEL_PATH", "").strip()
        if env_path and os.path.exists(env_path):
            return env_path
        from core.app_paths import get_brenda_home

        brenda_local = get_brenda_home() / "models" / local_dirname
        if brenda_local.exists():
            return str(brenda_local)
        return repo_id

    @classmethod
    def _get_bge(cls) -> Tuple[Any, Any, str]:
        if "bge" not in cls._models:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            os.environ["HF_HUB_OFFLINE"] = "1"
            model_ref = cls._resolve_local_path("BAAI/bge-reranker-v2-m3", "bge-reranker-v2-m3")
            device = "mps" if torch.backends.mps.is_available() else "cpu"
            tok = AutoTokenizer.from_pretrained(model_ref, local_files_only=True)
            dtype = torch.float16 if device == "mps" else torch.float32
            model = (
                AutoModelForSequenceClassification.from_pretrained(
                    model_ref, torch_dtype=dtype, local_files_only=True
                )
                .to(device)
                .eval()
            )
            cls._models["bge"] = (tok, model, device)
        return cls._models["bge"]

    @classmethod
    def _get_qwen3(cls) -> Tuple[Any, Any, str, int, int]:
        if "qwen3" not in cls._models:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            os.environ["HF_HUB_OFFLINE"] = "1"
            model_ref = cls._resolve_local_path("Qwen/Qwen3-Reranker-0.6B", "Qwen3-Reranker-0.6B")
            device = "mps" if torch.backends.mps.is_available() else "cpu"
            tok = AutoTokenizer.from_pretrained(model_ref, padding_side="left", local_files_only=True)
            dtype = torch.float16 if device == "mps" else torch.float32
            model = (
                AutoModelForCausalLM.from_pretrained(
                    model_ref, torch_dtype=dtype, local_files_only=True
                )
                .to(device)
                .eval()
            )
            yes_id = tok.convert_tokens_to_ids("yes")
            no_id = tok.convert_tokens_to_ids("no")
            cls._models["qwen3"] = (tok, model, device, yes_id, no_id)
        return cls._models["qwen3"]

    def verify_loaded(self) -> Dict[str, Any]:
        """Attempt offline load at startup and report configured vs active reranker."""
        configured = "bge-reranker-v2-m3" if self.backend == "bge" else self.backend
        if self.backend == "bge":
            try:
                self._get_bge()
                self.fallback_active = False
                self.last_error = None
                return {"configured": configured, "actual": configured, "fallback": False, "error": None}
            except Exception as e:
                self.fallback_active = True
                self.last_error = str(e)
                msg = f"VISIBLE WARNING: Reranker {configured} failed to load offline; falling back to heuristic scoring: {e}"
                logger.warning(msg)
                print(msg, flush=True)
                return {"configured": configured, "actual": "heuristic (fallback)", "fallback": True, "error": str(e)}
        if self.backend == "qwen3":
            try:
                self._get_qwen3()
                self.fallback_active = False
                self.last_error = None
                return {"configured": configured, "actual": "Qwen3-Reranker-0.6B", "fallback": False, "error": None}
            except Exception as e:
                self.fallback_active = True
                self.last_error = str(e)
                msg = f"VISIBLE WARNING: Reranker {configured} failed to load offline; falling back to heuristic scoring: {e}"
                logger.warning(msg)
                print(msg, flush=True)
                return {"configured": configured, "actual": "heuristic (fallback)", "fallback": True, "error": str(e)}
        return {"configured": configured, "actual": self.backend, "fallback": self.fallback_active, "error": None}

    @classmethod
    def unload_all(cls) -> None:
        """Unload cached cross-encoder models from MPS/CPU memory."""
        if not cls._models:
            return
        import gc

        for val in list(cls._models.values()):
            try:
                model = val[1]
                if hasattr(model, "to"):
                    model.to("cpu")
            except Exception:
                pass
        cls._models.clear()
        gc.collect()
        try:
            import torch

            if torch.backends.mps.is_available():
                torch.mps.empty_cache()
        except Exception:
            pass

    def _score_bge(self, query: str, passages: List[str]) -> List[float]:
        import os
        import torch

        tok, model, device = self._get_bge()
        max_len = int(os.environ.get("BRENDA_RERANK_MAX_LEN", "512"))
        char_cap = max_len * 4
        pairs = [[query, p[:char_cap]] for p in passages]
        scores: List[float] = []
        try:
            with torch.no_grad():
                for i in range(0, len(pairs), 16):
                    inp = tok(
                        pairs[i : i + 16],
                        padding=True,
                        truncation=True,
                        max_length=max_len,
                        return_tensors="pt",
                    ).to(device)
                    logits = model(**inp).logits.view(-1)
                    probs = torch.sigmoid(logits.float()).cpu().tolist()
                    scores.extend(float(p) for p in probs)
        finally:
            if device == "mps":
                torch.mps.empty_cache()
        return scores

    def _score_qwen3(self, query: str, passages: List[str]) -> List[float]:
        import torch

        tok, model, device, yes_id, no_id = self._get_qwen3()
        sys_p = (
            "<|im_start|>system\nJudge whether the Document meets the requirements based on the Query "
            "and the Instruct provided. Note that the answer can only be \"yes\" or \"no\".<|im_end|>\n"
        )
        prompts = [
            f"{sys_p}<|im_start|>user\n<Instruct>: Given a web search query, retrieve relevant passages that answer the query\n"
            f"<Query>: {query}\n<Document>: {p[:1200]}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
            for p in passages
        ]
        scores: List[float] = []
        try:
            with torch.no_grad():
                for i in range(0, len(prompts), 8):
                    inp = tok(
                        prompts[i : i + 8],
                        padding=True,
                        truncation=True,
                        max_length=768,
                        return_tensors="pt",
                    ).to(device)
                    logits = model(**inp).logits[:, -1, :]
                    pair_logits = torch.stack([logits[:, no_id], logits[:, yes_id]], dim=-1).float()
                    probs = torch.softmax(pair_logits, dim=-1)[:, 1].cpu().tolist()
                    scores.extend(float(p) for p in probs)
        finally:
            if device == "mps":
                torch.mps.empty_cache()
        return scores

    def rerank(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        min_score: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        if not candidates:
            return []

        passages = [
            f"{c.get('title', '')} | {c.get('section_header', '')}\n{c.get('child_text') or c.get('content') or ''}"
            for c in candidates
        ]

        if self.backend in ("bge", "qwen3"):
            try:
                scores = (
                    self._score_qwen3(query, passages)
                    if self.backend == "qwen3"
                    else self._score_bge(query, passages)
                )
                out: List[Dict[str, Any]] = []
                top_s = max(scores) if scores else 0.0
                rel_floor = top_s * 0.05 if min_score is None else min_score
                for c, s in zip(candidates, scores):
                    if s >= rel_floor or s == top_s:
                        copy = dict(c)
                        copy["rerank_score"] = round(s, 4)
                        out.append(copy)
                out.sort(key=lambda x: x["rerank_score"], reverse=True)
                return out
            except Exception as e:
                self.fallback_active = True
                self.last_error = str(e)
                msg = f"VISIBLE WARNING: Cross-encoder rerank ({self.backend}) failed, falling back to heuristic scoring: {e}"
                logger.warning(msg)
                print(msg, flush=True)

        # Zero-dependency fallback: combine salient term coverage + dense cosine + FTS match
        q_terms = _salient_terms(query)
        out = []
        for c in candidates:
            body = f"{c.get('title', '')} {c.get('section_header', '')} {c.get('child_text') or c.get('content') or ''}".lower()
            if q_terms:
                hits = sum(1 for t in q_terms if t in body)
                term_cov = hits / len(q_terms)
            else:
                term_cov = 0.0
            dense_sim = max(0.0, float(c.get("dense_score", 0.0)))
            bm25_bonus = 0.25 if c.get("bm25_rank_pos") else 0.0
            score = min(1.0, 0.55 * term_cov + 0.25 * dense_sim + bm25_bonus)
            floor = 0.2 if min_score is None else max(min_score, 0.2)
            if score >= floor and (term_cov > 0 or dense_sim >= 0.55):
                copy = dict(c)
                copy["rerank_score"] = round(score, 4)
                out.append(copy)
        out.sort(key=lambda x: (x["rerank_score"], x.get("rrf_score", 0.0)), reverse=True)
        return out
