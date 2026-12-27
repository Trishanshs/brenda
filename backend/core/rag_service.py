"""
Tier 2 Core: Finch OS Brain 2.0 Hybrid RAG Service for Brenda
(Multi-format Parent-Child Chunking + FTS5 Lexical + Cosine Vector + RRF + Reranker).
"""
from __future__ import annotations

import hashlib
import os
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from core.brain_rag_engine import (
    LocalReranker,
    build_parent_child_chunks,
    count_tokens,
    parse_bytes,
    parse_plaintext_or_code,
    reciprocal_rank_fusion,
    split_text_into_child_chunks,
    truncate_tokens,
)
from storage.sovereign_db import SovereignDB
from storage.vector_store import VectorStore


def chunk_text(text: str, *, chunk_size: int = 800, overlap: int = 120) -> List[Dict[str, Any]]:
    """Legacy helper retained for callers like DAGExecutor."""
    clean = text.strip()
    if not clean:
        return []
    target_tok = max(64, chunk_size // 4)
    overlap_tok = max(16, overlap // 4)
    parts = split_text_into_child_chunks(clean, target_tokens=target_tok, overlap_tokens=overlap_tok)
    return [
        {"id": f"chk_{uuid.uuid4().hex[:10]}", "section_header": f"Section {idx + 1}", "content": p}
        for idx, p in enumerate(parts)
    ]


def _has_multi_numeric_conditions(query: str) -> bool:
    import re

    nums = re.findall(r"(?:£|\$)?\d+(?:\.\d+)?", query)
    return len(nums) >= 2


def _checklist_contradicts(raw_reply: str) -> bool:
    import re

    m_chk = re.search(r"<checklist>(.*?)</checklist>", raw_reply, flags=re.DOTALL)
    m_conc = re.search(r"Conclusion:\s*(.+)", raw_reply, flags=re.DOTALL)
    if not m_chk:
        return True
    chk = m_chk.group(1).lower()
    conc = (m_conc.group(1) if m_conc else raw_reply).lower()
    has_fail = ("not met" in chk) or ("fail" in chk) or ("exceeds" in chk) or ("below" in chk)
    conc_pos = (conc.startswith("yes") or " is free" in conc or " is eligible" in conc) and ("not free" not in conc and "not eligible" not in conc and "cannot" not in conc and "not " not in conc)
    return has_fail and conc_pos


def _numeric_threshold_violation(query: str, ctx: str) -> Optional[str]:
    """Compare numeric (value, unit) in query against upper/lower thresholds in context."""
    import re

    q_vals: List[Tuple[float, str]] = []
    for m in re.finditer(r"£\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(miles?|km|kg|hours?|days?|months?)", query, flags=re.IGNORECASE):
        if m.group(1):
            q_vals.append((float(m.group(1)), "£"))
        else:
            unit = m.group(3).lower().rstrip("s")
            q_vals.append((float(m.group(2)), unit))
    if not q_vals:
        return None

    # Upper-bound thresholds: within/under/up to/max/<= N unit
    for m in re.finditer(r"(?:within|under|up to|max(?:imum)?|no more than)\s+(?:£\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(miles?|km|kg|hours?|days?|months?))", ctx, flags=re.IGNORECASE):
        t_val = float(m.group(1) or m.group(2))
        t_unit = "£" if m.group(1) else m.group(3).lower().rstrip("s")
        for qv, qu in q_vals:
            if qu == t_unit and qv > t_val:
                u_disp = f"£{qv:g}" if qu == "£" else f"{qv:g} {qu}{'s' if qv != 1 and qu not in ('kg','km') else ''}"
                t_disp = f"£{t_val:g}" if t_unit == "£" else f"{t_val:g} {t_unit}{'s' if t_val != 1 and t_unit not in ('kg','km') else ''}"
                return f"{u_disp} exceeds the {t_disp} limit"

    # Lower-bound thresholds: over/above/at least/minimum N unit
    for m in re.finditer(r"(?:over|above|at least|minimum(?:\s+of)?)\s+(?:£\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(miles?|km|kg|hours?|days?|months?))", ctx, flags=re.IGNORECASE):
        t_val = float(m.group(1) or m.group(2))
        t_unit = "£" if m.group(1) else m.group(3).lower().rstrip("s")
        for qv, qu in q_vals:
            if qu == t_unit and qv < t_val:
                u_disp = f"£{qv:g}" if qu == "£" else f"{qv:g} {qu}{'s' if qv != 1 and qu not in ('kg','km') else ''}"
                t_disp = f"£{t_val:g}" if t_unit == "£" else f"{t_val:g} {t_unit}{'s' if t_val != 1 and t_unit not in ('kg','km') else ''}"
                return f"{u_disp} is below the {t_disp} minimum"
    return None


class BrainRAGService:
    def __init__(
        self,
        db: SovereignDB,
        vector_store: VectorStore,
        llm_fn: Optional[Callable[[str], str]] = None,
    ) -> None:
        self.db = db
        self.vs = vector_store
        self.reranker = LocalReranker()
        self.llm_fn = llm_fn

    def _ingest_sections(
        self,
        *,
        title: str,
        sections: List[Dict[str, Any]],
        sha256: str,
        source: str,
    ) -> Dict[str, Any]:
        doc_id = f"doc_{uuid.uuid4().hex[:12]}"
        chunks = build_parent_child_chunks(sections, doc_id=doc_id, filename=title)
        doc = self.db.add_brain_document(
            doc_id=doc_id,
            title=title,
            source=source,
            sha256=sha256,
            chunks=chunks,
        )
        self.vs.upsert_chunks(doc["id"], chunks)
        return doc

    def ingest_text(self, *, title: str, content: str, source: str = "manual") -> Dict[str, Any]:
        sha = hashlib.sha256(content.encode("utf-8")).hexdigest()
        sections, _ = parse_plaintext_or_code(content)
        return self._ingest_sections(title=title, sections=sections, sha256=sha, source=source)

    def ingest_file_bytes(self, *, filename: str, raw_bytes: bytes) -> Dict[str, Any]:
        """Extract page/heading/table-aware sections from PDF, DOCX, CSV/XLSX, or text."""
        sections, _ = parse_bytes(filename, raw_bytes)
        joined = "\n\n".join(s.get("text", "") for s in sections).strip()
        if not joined:
            raise ValueError(f"No readable text extracted from '{filename}'.")

        sha = hashlib.sha256(raw_bytes).hexdigest()
        doc = self._ingest_sections(
            title=filename,
            sections=sections,
            sha256=sha,
            source=f"upload:{filename}",
        )
        ext = os.path.splitext(filename)[1].lower() or ".bin"
        if ext in (".csv", ".tsv"):
            self.db.register_csv_table(
                doc_id=doc["id"],
                title=filename,
                raw_bytes=raw_bytes,
                delimiter="\t" if ext == ".tsv" else ",",
            )
        from core.app_paths import get_data_dir

        uploads_dir = str(get_data_dir() / "uploads")
        os.makedirs(uploads_dir, exist_ok=True)
        with open(os.path.join(uploads_dir, f"{doc['id']}{ext}"), "wb") as f:
            f.write(raw_bytes)
        return doc

    def _rewrite_short_query(self, query: str) -> str:
        words = query.strip().split()
        if len(words) > 6 or self.llm_fn is None:
            return query
        try:
            prompt = (
                "Expand this short search query with 3-5 relevant synonyms or related technical terms "
                "for document search. Preserve all exact names, IDs, and numbers. Output ONLY the expanded query.\n"
                f"Query: {query}"
            )
            expanded = (self.llm_fn(prompt) or "").strip().splitlines()[0].strip()
            if expanded and len(expanded) < 200:
                return f"{query} {expanded}"
        except Exception:
            pass
        return query

    def search_with_sql(self, query: str, limit: int = 6, *, min_score: float | None = None) -> Dict[str, Any]:
        sql_result = None
        if self.llm_fn is not None:
            from core.csv_sql_router import try_execute_csv_sql

            metas = self.db.list_csv_tables()
            if metas:
                sql_result = try_execute_csv_sql(self.db.db_path, query, metas, self.llm_fn)
        hits = self.hybrid_search(query, limit=limit, min_score=min_score)
        return {"hits": hits, "sql_result": sql_result}

    def hybrid_search(self, query: str, limit: int = 6, *, min_score: float | None = None) -> List[Dict[str, Any]]:
        retrieval_query = self._rewrite_short_query(query)
        cand_mult = int(os.environ.get("BRENDA_CANDIDATE_MULT", "3"))
        cand_min = int(os.environ.get("BRENDA_CANDIDATE_K", "15"))
        candidate_k = max(cand_min, limit * cand_mult)
        fts_hits = self.db.search_brain_fts(retrieval_query, limit=candidate_k)
        vec_hits = self.vs.query(retrieval_query, limit=candidate_k)

        fused = reciprocal_rank_fusion(vec_hits, fts_hits, k=60, top_n=candidate_k)
        reranked = self.reranker.rerank(query, fused, min_score=min_score)

        results: List[Dict[str, Any]] = []
        for entry in reranked[:limit]:
            out = dict(entry)
            parent_text = out.get("parent_text") or out.get("content") or ""
            out["content"] = parent_text
            results.append(out)
        return results

    def build_context_xml(self, query: str, *, limit: int = 5, max_tokens: int = 2500) -> str:
        """Build token-budgeted <brain_context> XML block with citation metadata."""
        hits = self.hybrid_search(query, limit=limit)
        if not hits:
            return "<brain_context empty=\"true\" />"

        parts = ["<brain_context>"]
        used = 0
        for idx, hit in enumerate(hits, start=1):
            body = hit.get("parent_text") or hit.get("content") or ""
            tok = count_tokens(body)
            if used + tok > max_tokens:
                remaining = max_tokens - used
                if remaining < 80:
                    break
                body = truncate_tokens(body, remaining)
                tok = count_tokens(body)
            used += tok
            src = escape(str(hit.get("title") or "unknown"), {'"': "&quot;"})
            page = escape(str(hit.get("page_num") or 1), {'"': "&quot;"})
            sec = escape(str(hit.get("section_header") or ""), {'"': "&quot;"})
            score = hit.get("rerank_score", 0.0)
            parts.append(
                f'  <evidence id="{idx}" source="{src}" page="{page}" section="{sec}" score="{score}">\n'
                f"    {escape(body)}\n"
                f"  </evidence>"
            )
        parts.append("</brain_context>")
        return "\n".join(parts)

    def answer_query(
        self,
        query: str,
        *,
        limit: int = 5,
        answer_fn: Optional[Callable[[str], str]] = None,
    ) -> Dict[str, Any]:
        """Grounded cited answer with weak-evidence refusal gate."""
        res = self.search_with_sql(query, limit=limit)
        hits = res["hits"]
        sql_result = res.get("sql_result")

        top_score = float(hits[0].get("rerank_score", 0.0)) if hits else 0.0
        second_score = float(hits[1].get("rerank_score", 0.0)) if len(hits) > 1 else 0.0
        top_dense = float(hits[0].get("dense_score", 0.0)) if hits else 0.0
        margin_ratio = top_score / max(second_score, 1e-6) if top_score > 0 else 0.0

        if self.reranker.fallback_active or self.reranker.backend == "heuristic":
            gate_refuse = (not hits) or (top_score < 0.20)
            gate_desc = "0.20"
        else:
            # Relative-margin gate: pass to answerer if top chunk has a clear relative margin (>=2x #2),
            # strong semantic similarity (>=0.60), or non-trivial cross-encoder score (>=0.02).
            has_signal = (top_score >= 0.02) or (margin_ratio >= 2.0 and top_score > 0.0) or (top_dense >= 0.60)
            gate_refuse = (not hits) or (not has_signal)
            gate_desc = "rel_margin(2.0x)|dense>=0.60|score>=0.02"

        if sql_result is None and gate_refuse:
            import logging

            logging.getLogger(__name__).warning(
                f"[RAG Gate Refusal] query={query!r} top_score={top_score:.4f} second_score={second_score:.4f} "
                f"margin_ratio={margin_ratio:.2f} top_dense={top_dense:.4f} gate={gate_desc} "
                f"reranker={self.reranker.backend} fallback={self.reranker.fallback_active} "
                f"hits={[(h.get('title'), h.get('page_num'), h.get('rerank_score')) for h in hits[:3]]}"
            )
            return {
                "query": query,
                "answer": "Not found in the documents.",
                "citations": [],
                "hits": hits,
                "sql_result": None,
                "refused": True,
                "reranker_warning": self.reranker.last_error if self.reranker.fallback_active else None,
                "tainted": True,
            }

        if sql_result is not None and sql_result.get("rows"):
            cols = sql_result.get("columns") or []
            rows = sql_result.get("rows") or []
            valid_rows = [r for r in rows if any(v is not None for v in r)]
            if valid_rows:
                src_doc = sql_result.get("source_doc") or "csv"
                parts_out = [
                    ", ".join(f"{c}: {v}" for c, v in zip(cols, r) if v is not None)
                    for r in valid_rows[:10]
                ]
                ans = "; ".join(parts_out) + f" [Source: {src_doc}]"
                return {
                    "query": query,
                    "answer": ans,
                    "citations": [{"title": src_doc, "page_num": 1, "section_header": "SQL Query"}],
                    "hits": hits,
                    "sql_result": sql_result,
                    "refused": False,
                    "citation_appended_by_code": True,
                    "tainted": True,
                }

        blocks: List[str] = []
        candidate_citations: List[Dict[str, Any]] = []
        hit_bodies: List[str] = []
        for idx, h in enumerate(hits[:limit], 1):
            src = h.get("title") or "unknown"
            pg = h.get("page_num") or 1
            sec = h.get("section_header") or ""
            body = h.get("parent_text") or h.get("content") or ""
            if len(body) > 3000:
                import re as _re_s

                sents = _re_s.split(r"(?<=[.!?])\s+", body)
                kept: List[str] = []
                acc = 0
                for s in sents:
                    if acc + len(s) > 3000 and kept:
                        break
                    kept.append(s)
                    acc += len(s) + 1
                body = " ".join(kept)
            blocks.append(f"[{idx}] (Source: {src}, page {pg}, section: {sec})\n{body}")
            candidate_citations.append({"idx": idx, "title": src, "page_num": pg, "section_header": sec})
            hit_bodies.append(body.lower())

        ctx = "\n\n".join(blocks)[:8000]
        prompt = (
            "Answer the question using ONLY the Retrieved Context below.\n"
            "Rules:\n"
            "1. Reply with a complete sentence including units and the key condition (e.g. 'The Southbank assembly point is the Riverside Car Park north gate.').\n"
            "2. For questions with two or more conditions: first write '<checklist>' with one line per condition (met or not met), '</checklist>', then 'Conclusion: ' followed by ONE sentence stating the final conclusion and which condition decided it.\n"
            "3. Give ONLY the direct answer with no reasoning narration and no quoted context.\n"
            "4. Use ONE citation format only at the end: [Source: filename, section]. Do NOT use [1] or [2] markers.\n"
            "5. If the answer is not explicitly present in the Retrieved Context, reply exactly: 'Not found in the documents.'\n\n"
            f"Retrieved Context:\n{ctx}\n\n"
            f"Question: {query}"
        )
        fn = answer_fn or self.llm_fn
        reply = (fn(prompt) or "").strip() if fn else "Not found in the documents."
        import re as _re

        if fn and _has_multi_numeric_conditions(query) and _checklist_contradicts(reply):
            retry_prompt = (
                f"{prompt}\n\n"
                "IMPORTANT: You MUST first write <checklist> comparing each number in the question against its threshold in the context (met or not met), "
                "</checklist>, then 'Conclusion: ' with one final sentence."
            )
            retry_reply = (fn(retry_prompt) or "").strip()
            if retry_reply:
                reply = retry_reply

        violation = _numeric_threshold_violation(query, ctx) if _has_multi_numeric_conditions(query) else None
        if violation and _checklist_contradicts(reply):
            c0 = candidate_citations[0]
            sec_label = c0["section_header"] or f"p.{c0['page_num']}"
            reply = f"No, the conditions are not met because {violation}. [Source: {c0['title']}, {sec_label}]"

        if "<checklist>" in reply or "Conclusion:" in reply:
            stripped = _re.sub(r"<checklist>.*?</checklist>", "", reply, flags=_re.DOTALL).strip()
            m_conc = _re.search(r"Conclusion:\s*(.+)", stripped or reply, flags=_re.DOTALL)
            if m_conc:
                reply = m_conc.group(1).strip()
            elif stripped:
                reply = stripped
        low = reply.lower()
        refusal_markers = (
            "not found", "not mentioned", "no information", "does not contain",
            "doesn't contain", "not in the", "cannot answer", "can't answer",
            "not provided", "not specified", "no mention", "unable to find",
            "not stated", "not available in",
        )
        refused = any(m in low for m in refusal_markers) or not reply
        if refused:
            return {
                "query": query,
                "answer": "Not found in the documents.",
                "citations": [],
                "hits": hits,
                "sql_result": sql_result,
                "refused": True,
                "reranker_warning": self.reranker.last_error if self.reranker.fallback_active else None,
                "tainted": True,
            }

        # Strip any stray inline [1], [2] markers and select only the chunk(s) relied on
        import re as _re

        cited_indices = {int(m) for m in _re.findall(r"\[(\d+)\]", reply)}
        reply = _re.sub(r"\s*\[\d+\]", "", reply).strip()
        low = reply.lower()

        relied: List[Dict[str, Any]] = []
        for c in candidate_citations:
            if c["idx"] in cited_indices:
                relied.append({"title": c["title"], "page_num": c["page_num"], "section_header": c["section_header"]})

        if not relied and candidate_citations:
            reply_tokens = set(_re.findall(r"[a-z0-9]{3,}", low))
            best_score = -1
            best_cit = candidate_citations[0]
            for c, body in zip(candidate_citations, hit_bodies):
                title_match = c["title"].lower() in low or c["title"].lower().rsplit(".", 1)[0] in low
                if any(cc["title"].lower() in low for cc in candidate_citations) and not title_match:
                    continue
                sec_bonus = 3 if c["section_header"] and c["section_header"].lower() in low else 0
                overlap = sum(1 for t in reply_tokens if t in body) + sec_bonus
                if overlap > best_score:
                    best_score = overlap
                    best_cit = c
            relied = [{"title": best_cit["title"], "page_num": best_cit["page_num"], "section_header": best_cit["section_header"]}]

        # Ensure single citation format [Source: file, section] is present
        appended_by_code = False
        if relied and not any(c["title"].lower() in low or c["title"].lower().rsplit(".", 1)[0] in low for c in relied):
            c0 = relied[0]
            sec_label = c0["section_header"] or f"p.{c0['page_num']}"
            reply = f"{reply} [Source: {c0['title']}, {sec_label}]"
            appended_by_code = True

        return {
            "query": query,
            "answer": reply,
            "citations": relied,
            "hits": hits,
            "sql_result": sql_result,
            "refused": False,
            "citation_appended_by_code": appended_by_code,
            "reranker_warning": self.reranker.last_error if self.reranker.fallback_active else None,
            "tainted": True,
        }
