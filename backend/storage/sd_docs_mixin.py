"""
Sovereign Docs Mixin — Ported from Bonsai Draft (TipTap JSON documents, version snapshots, comments, DOCX/Markdown I/O).
"""
from __future__ import annotations

import datetime
import io
import json
import logging
import os
import re
import sqlite3
import uuid
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class SovereignDocsMixin:
    """Mixin for SovereignDB providing full TipTap Draft (sd_docs, sd_doc_versions, sd_doc_comments) support."""

    def _init_sd_docs_schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sd_docs (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL DEFAULT 'Untitled',
                content_json TEXT DEFAULT '{}',
                aura_id TEXT DEFAULT NULL,
                status TEXT DEFAULT 'draft',
                tags TEXT DEFAULT '[]',
                page_setup TEXT DEFAULT '{"size":"Letter","orientation":"portrait","margins":"normal"}',
                revision INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS sd_doc_comments (
                id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL,
                quote_text TEXT,
                comment_text TEXT NOT NULL,
                author TEXT DEFAULT 'User',
                resolved INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (doc_id) REFERENCES sd_docs(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sd_doc_versions (
                id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                title TEXT,
                content_json TEXT NOT NULL,
                source TEXT DEFAULT 'manual',
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (doc_id) REFERENCES sd_docs(id) ON DELETE CASCADE
            );
            """
        )

    @staticmethod
    def _tiptap_preview(raw_json: Optional[str], limit: int = 240) -> str:
        if not raw_json:
            return ""
        try:
            node = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
        except (TypeError, ValueError):
            return ""
        parts: List[str] = []
        total = 0

        def _walk(cur: Any) -> None:
            nonlocal total
            if total >= limit or not isinstance(cur, dict):
                return
            txt = cur.get("text")
            if isinstance(txt, str) and txt:
                parts.append(txt)
                total += len(txt)
            for child in cur.get("content") or []:
                _walk(child)
                if total >= limit:
                    return
            if cur.get("type") in ("paragraph", "heading", "listItem", "blockquote") and parts and not parts[-1].endswith("\n"):
                parts.append("\n")
                total += 1

        _walk(node)
        return "".join(parts).strip()[:limit]

    def list_docs(self) -> List[Dict[str, Any]]:
        """List all documents (summary view with short text preview, no full content_json)."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, title, aura_id, status, tags, page_setup, revision, content_json, created_at, updated_at "
                "FROM sd_docs ORDER BY updated_at DESC"
            ).fetchall()
        result: List[Dict[str, Any]] = []
        for r in rows:
            keys = r.keys() if hasattr(r, "keys") else []
            result.append({
                "id": r["id"],
                "title": r["title"],
                "aura_id": r["aura_id"],
                "status": r["status"],
                "tags": json.loads(r["tags"]) if r["tags"] else [],
                "page_setup": json.loads(r["page_setup"]) if "page_setup" in keys and r["page_setup"] else {"size": "Letter", "orientation": "portrait", "margins": "normal"},
                "revision": r["revision"] if "revision" in keys and r["revision"] is not None else 1,
                "preview": self._tiptap_preview(r["content_json"]) if "content_json" in keys else "",
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            })
        return result

    def create_doc(
        self,
        title: str = "Untitled",
        aura_id: Optional[str] = None,
        page_setup: Optional[dict] = None,
        content_json: Optional[dict] = None,
    ) -> Dict[str, Any]:
        """Create a new document and return its metadata."""
        doc_id = str(uuid.uuid4())
        page_setup_str = json.dumps(page_setup) if page_setup else '{"size":"Letter","orientation":"portrait","margins":"normal"}'
        content_json_str = json.dumps(content_json) if content_json else "{}"
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO sd_docs (id, title, aura_id, page_setup, content_json, revision) VALUES (?, ?, ?, ?, ?, 1)",
                (doc_id, title, aura_id, page_setup_str, content_json_str),
            )
        logger.info("Created doc %s: %s", doc_id, title)
        return {
            "id": doc_id,
            "title": title,
            "aura_id": aura_id,
            "status": "draft",
            "page_setup": json.loads(page_setup_str),
            "revision": 1,
        }

    def get_doc(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get a full document including content_json."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id, title, content_json, aura_id, status, tags, page_setup, revision, created_at, updated_at "
                "FROM sd_docs WHERE id=?",
                (doc_id,),
            ).fetchone()
        if not row:
            return None
        keys = row.keys() if hasattr(row, "keys") else []
        return {
            "id": row["id"],
            "title": row["title"],
            "content_json": json.loads(row["content_json"]) if row["content_json"] else {},
            "aura_id": row["aura_id"],
            "status": row["status"],
            "tags": json.loads(row["tags"]) if row["tags"] else [],
            "page_setup": json.loads(row["page_setup"]) if "page_setup" in keys and row["page_setup"] else {"size": "Letter", "orientation": "portrait", "margins": "normal"},
            "revision": row["revision"] if "revision" in keys and row["revision"] is not None else 1,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def update_doc(
        self,
        doc_id: str,
        title: Optional[str] = None,
        content_json: Optional[dict] = None,
        aura_id: Optional[str] = None,
        status: Optional[str] = None,
        tags: Optional[list] = None,
        page_setup: Optional[dict] = None,
        increment_revision: bool = True,
    ) -> bool:
        """Partial update of a document. Only provided fields are changed."""
        sets: List[str] = []
        params: List[Any] = []
        if title is not None:
            sets.append("title=?")
            params.append(title)
        if content_json is not None:
            sets.append("content_json=?")
            params.append(json.dumps(content_json))
        if aura_id is not None:
            sets.append("aura_id=?")
            params.append(aura_id)
        if status is not None:
            sets.append("status=?")
            params.append(status)
        if tags is not None:
            sets.append("tags=?")
            params.append(json.dumps(tags))
        if page_setup is not None:
            sets.append("page_setup=?")
            params.append(json.dumps(page_setup) if isinstance(page_setup, (dict, list)) else str(page_setup))
        if increment_revision:
            sets.append("revision = COALESCE(revision, 1) + 1")
        if not sets:
            return False
        sets.append("updated_at=datetime('now')")
        params.append(doc_id)
        with self._conn() as conn:
            cur = conn.execute(f"UPDATE sd_docs SET {', '.join(sets)} WHERE id=?", params)
            count = cur.rowcount
        return count > 0

    def delete_doc(self, doc_id: str) -> None:
        """Delete a document."""
        with self._conn() as conn:
            conn.execute("DELETE FROM sd_docs WHERE id=?", (doc_id,))

    # ── Document Version Snapshots ─────────────────────────────────────

    def create_doc_version(self, doc_id: str, source: str = "manual") -> Optional[Dict[str, Any]]:
        """Save a snapshot of the current document into sd_doc_versions."""
        doc = self.get_doc(doc_id)
        if not doc:
            return None
        v_id = str(uuid.uuid4())
        rev = doc.get("revision", 1)
        title = doc.get("title", "Untitled")
        content_json_str = json.dumps(doc.get("content_json", {}))
        try:
            with self._conn() as conn:
                conn.execute(
                    "INSERT INTO sd_doc_versions (id, doc_id, revision, title, content_json, source) VALUES (?, ?, ?, ?, ?, ?)",
                    (v_id, doc_id, rev, title, content_json_str, source),
                )
            return {
                "id": v_id,
                "doc_id": doc_id,
                "revision": rev,
                "title": title,
                "source": source,
                "created_at": datetime.datetime.now().isoformat(),
            }
        except Exception as e:
            logger.error("Error creating doc version: %s", e)
            return None

    def list_doc_versions(self, doc_id: str) -> List[Dict[str, Any]]:
        """List all version snapshots for a document."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, doc_id, revision, title, source, created_at FROM sd_doc_versions WHERE doc_id=? ORDER BY created_at DESC",
                (doc_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def restore_doc_version(self, doc_id: str, version_id: str) -> Optional[Dict[str, Any]]:
        """Restore a prior document version (snapshots current first)."""
        self.create_doc_version(doc_id, source="pre_restore")
        with self._conn() as conn:
            row = conn.execute(
                "SELECT title, content_json, revision FROM sd_doc_versions WHERE id=? AND doc_id=?",
                (version_id, doc_id),
            ).fetchone()
        if not row:
            return None
        title = row["title"]
        content_json = json.loads(row["content_json"]) if row["content_json"] else {}
        self.update_doc(doc_id, title=title, content_json=content_json, increment_revision=True)
        return self.get_doc(doc_id)

    # ── Document Persistent Comments ───────────────────────────────────

    def list_doc_comments(self, doc_id: str) -> List[Dict[str, Any]]:
        """List all comments for a document."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, doc_id, quote_text, comment_text, author, resolved, created_at "
                "FROM sd_doc_comments WHERE doc_id=? ORDER BY created_at ASC",
                (doc_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_doc_comment(
        self,
        doc_id: str,
        comment_text: str,
        quote_text: Optional[str] = None,
        author: str = "User",
    ) -> Dict[str, Any]:
        """Add a persistent comment anchored to a document."""
        c_id = str(uuid.uuid4())
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO sd_doc_comments (id, doc_id, quote_text, comment_text, author, resolved) VALUES (?, ?, ?, ?, ?, 0)",
                (c_id, doc_id, quote_text, comment_text, author),
            )
        return {
            "id": c_id,
            "doc_id": doc_id,
            "quote_text": quote_text,
            "comment_text": comment_text,
            "author": author,
            "resolved": 0,
            "created_at": datetime.datetime.now().isoformat(),
        }

    def resolve_doc_comment(self, comment_id: str, resolved: bool = True) -> bool:
        """Mark a comment resolved or unresolved."""
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE sd_doc_comments SET resolved=? WHERE id=?",
                (1 if resolved else 0, comment_id),
            )
            return cur.rowcount > 0

    def delete_doc_comment(self, comment_id: str) -> bool:
        """Delete a comment."""
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM sd_doc_comments WHERE id=?", (comment_id,))
            return cur.rowcount > 0

    # ── Real DOCX Export & File Import ─────────────────────────────────

    def export_doc_docx(self, doc_id: str) -> bytes:
        """Generate authentic OpenXML (.docx) binary from TipTap JSON AST."""
        import docx

        doc_data = self.get_doc(doc_id)
        if not doc_data:
            raise ValueError(f"Document {doc_id} not found")

        document = docx.Document()
        title = doc_data.get("title") or "Document"
        document.add_heading(title, level=0)

        content_json = doc_data.get("content_json") or {}
        nodes = content_json.get("content", [])

        def process_inline(paragraph, inline_nodes):
            for node in inline_nodes:
                ntype = node.get("type")
                if ntype == "text":
                    text = node.get("text", "")
                    run = paragraph.add_run(text)
                    marks = {m.get("type") for m in node.get("marks", [])}
                    if "bold" in marks:
                        run.bold = True
                    if "italic" in marks:
                        run.italic = True
                    if "underline" in marks:
                        run.underline = True
                    if "strike" in marks:
                        run.font.strike = True
                elif ntype == "hardBreak":
                    paragraph.add_run("\n")

        for node in nodes:
            ntype = node.get("type")
            if ntype == "heading":
                level = node.get("attrs", {}).get("level", 1)
                p = document.add_heading(level=min(max(level, 1), 3))
                process_inline(p, node.get("content", []))
            elif ntype == "paragraph":
                p = document.add_paragraph()
                process_inline(p, node.get("content", []))
            elif ntype == "blockquote":
                p = document.add_paragraph(style="Quote")
                process_inline(p, node.get("content", []))
            elif ntype == "bulletList":
                for item in node.get("content", []):
                    for p_node in item.get("content", []):
                        p = document.add_paragraph(style="List Bullet")
                        process_inline(p, p_node.get("content", []))
            elif ntype == "orderedList":
                for item in node.get("content", []):
                    for p_node in item.get("content", []):
                        p = document.add_paragraph(style="List Number")
                        process_inline(p, p_node.get("content", []))
            elif ntype == "table":
                rows = node.get("content", [])
                if rows:
                    num_rows = len(rows)
                    num_cols = max(len(r.get("content", [])) for r in rows) if rows else 0
                    if num_rows > 0 and num_cols > 0:
                        t = document.add_table(rows=num_rows, cols=num_cols)
                        t.style = "Table Grid"
                        for r_idx, row in enumerate(rows):
                            for c_idx, cell in enumerate(row.get("content", [])):
                                if c_idx < num_cols:
                                    cell_p = t.cell(r_idx, c_idx).paragraphs[0]
                                    for p_child in cell.get("content", []):
                                        process_inline(cell_p, p_child.get("content", []))

        bio = io.BytesIO()
        document.save(bio)
        return bio.getvalue()

    def docx_to_tiptap(self, file_bytes: bytes) -> dict:
        """Parse binary .docx into TipTap JSON AST."""
        import docx

        bio = io.BytesIO(file_bytes)
        doc = docx.Document(bio)
        content = []
        for p in doc.paragraphs:
            txt = p.text
            if not txt.strip():
                continue
            style_name = (p.style.name or "").lower()
            if "heading 1" in style_name:
                content.append({"type": "heading", "attrs": {"level": 1}, "content": [{"type": "text", "text": txt}]})
            elif "heading 2" in style_name:
                content.append({"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": txt}]})
            elif "heading 3" in style_name:
                content.append({"type": "heading", "attrs": {"level": 3}, "content": [{"type": "text", "text": txt}]})
            elif "bullet" in style_name:
                content.append({
                    "type": "bulletList",
                    "content": [{"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": txt}]}]}],
                })
            elif "number" in style_name:
                content.append({
                    "type": "orderedList",
                    "content": [{"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": txt}]}]}],
                })
            else:
                inline_content = []
                for run in p.runs:
                    if not run.text:
                        continue
                    node: Dict[str, Any] = {"type": "text", "text": run.text}
                    marks = []
                    if run.bold:
                        marks.append({"type": "bold"})
                    if run.italic:
                        marks.append({"type": "italic"})
                    if run.underline:
                        marks.append({"type": "underline"})
                    if marks:
                        node["marks"] = marks
                    inline_content.append(node)
                if not inline_content:
                    inline_content = [{"type": "text", "text": txt}]
                content.append({"type": "paragraph", "content": inline_content})

        for table in doc.tables:
            table_node: Dict[str, Any] = {"type": "table", "content": []}
            for r_idx, row in enumerate(table.rows):
                row_node: Dict[str, Any] = {"type": "tableRow", "content": []}
                cell_type = "tableHeader" if r_idx == 0 else "tableCell"
                for cell in row.cells:
                    row_node["content"].append({
                        "type": cell_type,
                        "content": [{"type": "paragraph", "content": [{"type": "text", "text": cell.text}]}],
                    })
                table_node["content"].append(row_node)
            content.append(table_node)

        if not content:
            content = [{"type": "paragraph"}]
        return {"type": "doc", "content": content}

    def import_doc_file(self, filename: str, content_bytes: bytes) -> Dict[str, Any]:
        """Imports .md, .txt, or .docx file and creates a new row in sd_docs."""
        ext = os.path.splitext(filename)[1].lower()
        title = os.path.splitext(filename)[0] or "Imported Document"

        if ext == ".docx":
            tiptap_json = self.docx_to_tiptap(content_bytes)
        else:
            text_str = content_bytes.decode("utf-8", errors="replace")
            tiptap_json = self.markdown_to_tiptap(text_str)

        return self.create_doc(title=title, content_json=tiptap_json)

    def export_doc_text(self, doc_id: str) -> str:
        """Convert a doc's TipTap JSON to clean markdown/plain text."""
        doc = self.get_doc(doc_id)
        if not doc:
            return ""

        def _tiptap_to_markdown(node) -> str:
            if not node:
                return ""
            if isinstance(node, str):
                return node
            if isinstance(node, list):
                return "\n".join(_tiptap_to_markdown(child) for child in node if child)
            if isinstance(node, dict):
                node_type = node.get("type", "")
                if node_type == "text":
                    return node.get("text", "")
                if node_type == "horizontalRule":
                    return "\n---\n"

                inner = "".join(_tiptap_to_markdown(child) for child in node.get("content", []))
                if node_type == "heading":
                    level = node.get("attrs", {}).get("level", 1) if isinstance(node.get("attrs"), dict) else 1
                    return f"\n{'#' * level} {inner}\n"
                if node_type == "paragraph":
                    return f"{inner}\n"
                if node_type in ("bulletList", "orderedList"):
                    return f"\n{inner}\n"
                if node_type == "listItem":
                    return f"- {inner.strip()}\n"
                if node_type == "blockquote":
                    return f"\n> {inner.strip()}\n"
                if node_type == "codeBlock":
                    return f"\n```\n{inner}\n```\n"
                return inner
            return str(node)

        content = doc.get("content_json", {})
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except Exception:
                pass

        text = _tiptap_to_markdown(content).strip()
        title = doc.get("title", "Untitled")
        if not text:
            return f"# {title}\n(Draft is currently empty. Assist the user in writing content for this document.)"

        first_line = text.split("\n", 1)[0].strip()
        norm_title = re.sub(r"[^\w\s]", "", title.lower()).strip()
        norm_first = re.sub(r"^[#\s]+", "", first_line)
        norm_first = re.sub(r"[^\w\s]", "", norm_first.lower()).strip()

        if first_line.startswith("#") and norm_title and (norm_title in norm_first or norm_first in norm_title):
            return text
        return f"# {title}\n\n{text}"

    def markdown_to_tiptap(self, text: str) -> dict:
        """Standards-based AST compiler from Markdown to TipTap v2 document JSON."""
        if not text or not text.strip():
            return {"type": "doc", "content": [{"type": "paragraph"}]}

        try:
            import markdown_it

            text = re.sub(r"^(#{1,6})\s*[\*_]{1,3}(.*?)[\*_]{1,3}\s*$", r"\1 \2", text, flags=re.MULTILINE)
            text = re.sub(r"^\*\*(\d+[\.\)]\s+[^\n\*]+)\*\*\s*$", r"## \1", text, flags=re.MULTILINE)
            text = re.sub(r"^(#{1,6})\s+(.*?)\s+#*\s*$", r"\1 \2", text, flags=re.MULTILINE)

            md = markdown_it.MarkdownIt("commonmark").enable(["table", "strikethrough"])
            tokens = md.parse(text)

            content: List[Dict[str, Any]] = []
            stack: List[Dict[str, Any]] = [{"type": "doc", "content": content}]

            def parse_inline(inline_tok):
                res = []
                if not inline_tok or not inline_tok.children:
                    return res
                active_marks = []
                for ch in inline_tok.children:
                    t = ch.type
                    if t == "text":
                        if ch.content:
                            node: Dict[str, Any] = {"type": "text", "text": ch.content}
                            if active_marks:
                                node["marks"] = [dict(m) for m in active_marks]
                            res.append(node)
                    elif t == "code_inline":
                        m = [dict(m) for m in active_marks] + [{"type": "code"}]
                        res.append({"type": "text", "text": ch.content, "marks": m})
                    elif t == "strong_open":
                        active_marks.append({"type": "bold"})
                    elif t == "strong_close":
                        active_marks = [m for m in active_marks if m["type"] != "bold"]
                    elif t == "em_open":
                        active_marks.append({"type": "italic"})
                    elif t == "em_close":
                        active_marks = [m for m in active_marks if m["type"] != "italic"]
                    elif t == "s_open":
                        active_marks.append({"type": "strike"})
                    elif t == "s_close":
                        active_marks = [m for m in active_marks if m["type"] != "strike"]
                    elif t == "link_open":
                        href = ch.attrs.get("href", "#") if isinstance(ch.attrs, dict) else "#"
                        active_marks.append({"type": "link", "attrs": {"href": href, "target": "_blank"}})
                    elif t == "link_close":
                        active_marks = [m for m in active_marks if m["type"] != "link"]
                    elif t in ("softbreak", "hardbreak"):
                        res.append({"type": "text", "text": " "})
                return res

            i = 0
            while i < len(tokens):
                tok = tokens[i]
                tt = tok.type
                if tt == "heading_open":
                    lvl = int(tok.tag[1]) if len(tok.tag) > 1 and tok.tag[1].isdigit() else 1
                    lvl = min(3, max(1, lvl))
                    inline_tok = tokens[i + 1] if i + 1 < len(tokens) and tokens[i + 1].type == "inline" else None
                    h_content = parse_inline(inline_tok) if inline_tok else []
                    content.append({
                        "type": "heading",
                        "attrs": {"level": lvl},
                        "content": h_content or [{"type": "text", "text": ""}],
                    })
                    i += 2
                elif tt == "paragraph_open":
                    inline_tok = tokens[i + 1] if i + 1 < len(tokens) and tokens[i + 1].type == "inline" else None
                    p_content = parse_inline(inline_tok) if inline_tok else []
                    p_node: Dict[str, Any] = {"type": "paragraph"}
                    if p_content:
                        p_node["content"] = p_content
                    raw_p = inline_tok.content if inline_tok else ""
                    if raw_p.startswith("Source:") or raw_p.startswith("*Source:") or "Synthesized by Finch" in raw_p:
                        p_node["attrs"] = {"class": "byline"}

                    if stack[-1]["type"] in ("listItem", "taskItem", "tableCell", "tableHeader", "blockquote"):
                        stack[-1].setdefault("content", []).append(p_node)
                    else:
                        content.append(p_node)
                    i += 2
                elif tt == "hr":
                    content.append({"type": "horizontalRule"})
                elif tt in ("bullet_list_open", "ordered_list_open"):
                    node_type = "bulletList" if tt == "bullet_list_open" else "orderedList"
                    list_node: Dict[str, Any] = {"type": node_type, "content": []}
                    if stack[-1]["type"] in ("listItem", "taskItem", "blockquote"):
                        stack[-1].setdefault("content", []).append(list_node)
                    else:
                        content.append(list_node)
                    stack.append(list_node)
                elif tt in ("bullet_list_close", "ordered_list_close"):
                    if len(stack) > 1:
                        closed_list = stack.pop()
                        if any(child.get("type") == "taskItem" for child in closed_list.get("content", [])):
                            closed_list["type"] = "taskList"
                elif tt == "list_item_open":
                    is_task = False
                    checked = False
                    if i + 2 < len(tokens) and tokens[i + 2].type == "inline":
                        m_task = re.match(r"^\[([ xX])\]\s*(.*)$", tokens[i + 2].content)
                        if m_task:
                            is_task = True
                            checked = m_task.group(1).lower() == "x"
                            tokens[i + 2].content = m_task.group(2)
                            if tokens[i + 2].children and tokens[i + 2].children[0].type == "text":
                                tokens[i + 2].children[0].content = re.sub(r"^\[([ xX])\]\s*", "", tokens[i + 2].children[0].content)

                    item_type = "taskItem" if is_task else "listItem"
                    item_node: Dict[str, Any] = {"type": item_type, "content": []}
                    if is_task:
                        item_node["attrs"] = {"checked": checked}
                    stack[-1].setdefault("content", []).append(item_node)
                    stack.append(item_node)
                elif tt == "list_item_close":
                    if len(stack) > 1:
                        stack.pop()
                elif tt == "blockquote_open":
                    bq_node: Dict[str, Any] = {"type": "blockquote", "content": []}
                    content.append(bq_node)
                    stack.append(bq_node)
                elif tt == "blockquote_close":
                    if len(stack) > 1:
                        stack.pop()
                elif tt in ("fence", "code_block"):
                    code_text = tok.content or ""
                    info = tok.info.strip() if tok.info else ""
                    content.append({
                        "type": "codeBlock",
                        "attrs": {"language": info},
                        "content": [{"type": "text", "text": code_text}],
                    })
                elif tt == "table_open":
                    table_node = {"type": "table", "content": []}
                    content.append(table_node)
                    stack.append(table_node)
                elif tt == "table_close":
                    if len(stack) > 1:
                        stack.pop()
                elif tt == "tr_open":
                    row_node = {"type": "tableRow", "content": []}
                    stack[-1].setdefault("content", []).append(row_node)
                    stack.append(row_node)
                elif tt == "tr_close":
                    if len(stack) > 1:
                        stack.pop()
                elif tt in ("th_open", "td_open"):
                    cell_type = "tableHeader" if tt == "th_open" else "tableCell"
                    cell_node: Dict[str, Any] = {"type": cell_type, "content": []}
                    inline_tok = tokens[i + 1] if i + 1 < len(tokens) and tokens[i + 1].type == "inline" else None
                    cell_content = parse_inline(inline_tok) if inline_tok else []
                    cell_node["content"].append({
                        "type": "paragraph",
                        "content": cell_content or [{"type": "text", "text": ""}],
                    })
                    stack[-1].setdefault("content", []).append(cell_node)
                    i += 2
                    continue
                i += 1
            return {"type": "doc", "content": content if content else [{"type": "paragraph"}]}
        except Exception as e:
            logger.error("markdown_it parsing failed, falling back to line parser: %s", e)
            fallback_content = []
            for line in text.split("\n"):
                s = line.strip()
                if not s:
                    continue
                if s.startswith("#"):
                    m = re.match(r"^(#{1,6})\s*(.*)$", s)
                    lvl = min(3, max(1, len(m.group(1)))) if m else 1
                    txt = m.group(2) if m else s
                    fallback_content.append({"type": "heading", "attrs": {"level": lvl}, "content": [{"type": "text", "text": txt}]})
                else:
                    fallback_content.append({"type": "paragraph", "content": [{"type": "text", "text": s}]})
            return {"type": "doc", "content": fallback_content or [{"type": "paragraph"}]}

    def fix_doc_formatting(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Opt-in legacy doc cleanup pass: saves version snapshot then re-parses with markdown_to_tiptap."""
        doc = self.get_doc(doc_id)
        if not doc:
            return None
        self.create_doc_version(doc_id, source="format_fix")
        raw_text = self.export_doc_text(doc_id)
        title = doc.get("title", "")
        if title:
            lines = raw_text.split("\n")
            if lines and lines[0].strip().startswith("#"):
                norm_title = re.sub(r"[^\w\s]", "", title.lower()).strip()
                norm_h1 = re.sub(r"^[#\s]+", "", lines[0].strip())
                norm_h1 = re.sub(r"[^\w\s]", "", norm_h1.lower()).strip()
                if norm_title and (norm_title in norm_h1 or norm_h1 in norm_title):
                    raw_text = "\n".join(lines[1:]).strip()
        new_content = self.markdown_to_tiptap(raw_text)
        self.update_doc(doc_id, content_json=new_content, increment_revision=True)
        return self.get_doc(doc_id)
