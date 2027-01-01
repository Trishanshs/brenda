"""Isolated single-worker PDF subprocess for crash-safe, serialized PDFium/pypdf execution."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

DEFAULT_PDF_TIMEOUT_S = float(os.environ.get("BRENDA_PDF_TIMEOUT_S", "30"))

_WORKER_LOCK = threading.Lock()
_FAILED_LOCK = threading.Lock()
_WORKER_PROC: Optional[subprocess.Popen[str]] = None


class PdfFailedError(ValueError):
    """Raised when a PDF is corrupt, times out, or crashes the worker process."""


def _failed_registry_path() -> Path:
    from core.app_paths import get_data_dir

    return get_data_dir() / "pdf_failed.json"


def _load_failed_registry() -> Dict[str, Dict[str, Any]]:
    p = _failed_registry_path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_failed_registry(data: Dict[str, Dict[str, Any]]) -> None:
    p = _failed_registry_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(p)


def file_fail_key(path: str) -> str:
    """Stable key for a PDF file on disk based on its SHA-256."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return f"sha256:{h.hexdigest()}"


def bytes_fail_key(raw_bytes: bytes) -> str:
    return f"sha256:{hashlib.sha256(raw_bytes).hexdigest()}"


def is_pdf_failed(fail_key: str, path: Optional[str] = None) -> bool:
    if path and os.path.exists(f"{path}.failed"):
        return True
    with _FAILED_LOCK:
        return fail_key in _load_failed_registry()


def is_pdf_path_failed(path: Optional[str]) -> bool:
    if not path or not os.path.exists(path):
        return False
    if os.path.exists(f"{path}.failed"):
        return True
    try:
        return is_pdf_failed(file_fail_key(path), path=path)
    except Exception:
        return False


def mark_pdf_failed(fail_key: str, reason: str, path: Optional[str] = None) -> None:
    logger.warning("Marking PDF failed (%s): %s", fail_key, reason)
    with _FAILED_LOCK:
        reg = _load_failed_registry()
        reg[fail_key] = {"reason": reason, "failed_at": time.time()}
        try:
            _save_failed_registry(reg)
        except Exception as e:
            logger.debug("Failed to persist pdf_failed.json: %s", e)
    if path:
        try:
            Path(f"{path}.failed").write_text(reason, encoding="utf-8")
        except Exception:
            pass


def _worker_command() -> List[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--pdf-worker"]
    main_py = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py"))
    return [sys.executable, main_py, "--pdf-worker"]


def _ensure_worker() -> subprocess.Popen[str]:
    global _WORKER_PROC
    if _WORKER_PROC is not None and _WORKER_PROC.poll() is None:
        return _WORKER_PROC
    cmd = _worker_command()
    env = os.environ.copy()
    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if not getattr(sys, "frozen", False):
        pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{backend_dir}{os.pathsep}{pp}" if pp else backend_dir
    _WORKER_PROC = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        env=env,
    )
    return _WORKER_PROC


def _kill_worker() -> None:
    global _WORKER_PROC
    proc = _WORKER_PROC
    _WORKER_PROC = None
    if proc is None:
        return
    try:
        proc.kill()
        proc.wait(timeout=2)
    except Exception:
        pass


def shutdown_pdf_worker() -> None:
    with _WORKER_LOCK:
        _kill_worker()


def _run_worker_op(
    payload: Dict[str, Any],
    *,
    fail_key: str,
    fail_path: Optional[str] = None,
    timeout_s: Optional[float] = None,
) -> Dict[str, Any]:
    if is_pdf_failed(fail_key, path=fail_path):
        raise PdfFailedError("PDF previously failed and will not be retried.")

    effective_timeout = timeout_s if timeout_s is not None else float(
        os.environ.get("BRENDA_PDF_TIMEOUT_S", str(DEFAULT_PDF_TIMEOUT_S))
    )

    with _WORKER_LOCK:
        proc = _ensure_worker()
        assert proc.stdin is not None and proc.stdout is not None
        try:
            proc.stdin.write(json.dumps(payload) + "\n")
            proc.stdin.flush()
        except Exception as e:
            _kill_worker()
            reason = f"PDF worker write failed: {e}"
            mark_pdf_failed(fail_key, reason, path=fail_path)
            raise PdfFailedError(reason) from e

        line_holder: List[str] = []

        def _read_line() -> None:
            try:
                assert proc.stdout is not None
                line_holder.append(proc.stdout.readline())
            except Exception:
                pass

        reader = threading.Thread(target=_read_line, daemon=True)
        reader.start()
        reader.join(timeout=effective_timeout)

        if reader.is_alive():
            _kill_worker()
            reason = f"PDF worker timed out after {effective_timeout:.1f}s"
            raise PdfFailedError(reason)

        raw_line = line_holder[0] if line_holder else ""
        if not raw_line:
            rc = proc.poll()
            if rc is None:
                try:
                    rc = proc.wait(timeout=1)
                except Exception:
                    rc = -1
            _kill_worker()
            reason = f"PDF worker crashed (exit code {rc})"
            mark_pdf_failed(fail_key, reason, path=fail_path)
            raise PdfFailedError(reason)

        try:
            resp = json.loads(raw_line)
        except json.JSONDecodeError as e:
            _kill_worker()
            reason = f"PDF worker returned invalid JSON: {e}"
            mark_pdf_failed(fail_key, reason, path=fail_path)
            raise PdfFailedError(reason) from e

        if not resp.get("ok"):
            err_msg = resp.get("error") or "PDF processing failed"
            err_type = resp.get("error_type") or "PdfError"
            if err_type != "FileNotFoundError":
                mark_pdf_failed(fail_key, f"{err_type}: {err_msg}", path=fail_path)
            raise PdfFailedError(err_msg)

        return resp


def parse_pdf_bytes_isolated(raw_bytes: bytes, *, timeout_s: Optional[float] = None) -> Tuple[List[Dict[str, Any]], int]:
    """Parse PDF bytes inside the isolated worker process, one file at a time."""
    fkey = bytes_fail_key(raw_bytes)
    if is_pdf_failed(fkey):
        raise PdfFailedError("PDF previously failed and will not be retried.")

    fd, tmp_path = tempfile.mkstemp(prefix="brenda_pdf_", suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw_bytes)
        resp = _run_worker_op(
            {"op": "parse", "path": tmp_path},
            fail_key=fkey,
            timeout_s=timeout_s,
        )
        return resp["sections"], int(resp["page_count"])
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def render_pdf_thumbnail(raw_path: str, *, timeout_s: Optional[float] = None) -> bytes:
    """Render page 0 of a PDF as PNG bytes inside the isolated worker process."""
    fkey = file_fail_key(raw_path)
    resp = _run_worker_op(
        {"op": "thumbnail", "path": raw_path, "scale": 1.0},
        fail_key=fkey,
        fail_path=raw_path,
        timeout_s=timeout_s,
    )
    return base64.b64decode(resp["png_b64"])


def render_pdf_pages(raw_path: str, *, timeout_s: Optional[float] = None) -> List[Dict[str, Any]]:
    """Render all pages of a PDF as PNG data URLs inside the isolated worker process."""
    fkey = file_fail_key(raw_path)
    resp = _run_worker_op(
        {"op": "pages", "path": raw_path, "scale": 150 / 72},
        fail_key=fkey,
        fail_path=raw_path,
        timeout_s=timeout_s,
    )
    return resp["pages"]


# ── Worker Process Entrypoint ────────────────────────────────────────────────

def _handle_op(req: Dict[str, Any]) -> Dict[str, Any]:
    op = req.get("op")
    path = req.get("path", "")
    if not path or not os.path.exists(path):
        raise FileNotFoundError(f"PDF file not found: {path}")

    if op == "parse":
        from core.brain_rag_engine import _parse_pdf_bytes_direct

        with open(path, "rb") as f:
            raw_bytes = f.read()
        sections, page_count = _parse_pdf_bytes_direct(raw_bytes)
        return {"ok": True, "sections": sections, "page_count": page_count}

    if op == "thumbnail":
        import pypdfium2 as pdfium

        scale = float(req.get("scale", 1.0))
        pdf = pdfium.PdfDocument(path)
        try:
            if len(pdf) == 0:
                raise ValueError("PDF has no pages")
            pil_img = pdf[0].render(scale=scale).to_pil()
            buf = io.BytesIO()
            pil_img.save(buf, format="PNG")
            return {"ok": True, "png_b64": base64.b64encode(buf.getvalue()).decode("ascii")}
        finally:
            pdf.close()

    if op == "pages":
        import pypdfium2 as pdfium

        scale = float(req.get("scale", 150 / 72))
        pdf = pdfium.PdfDocument(path)
        try:
            pages: List[Dict[str, Any]] = []
            for idx in range(len(pdf)):
                pil_img = pdf[idx].render(scale=scale).to_pil()
                buf = io.BytesIO()
                pil_img.save(buf, format="PNG")
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                pages.append({"page": idx + 1, "data_url": f"data:image/png;base64,{b64}"})
            return {"ok": True, "pages": pages}
        finally:
            pdf.close()

    raise ValueError(f"Unknown PDF worker op: {op}")


def worker_main() -> int:
    # Keep JSON protocol on the original stdout; redirect noisy library prints to stderr.
    proto_out = sys.stdout
    sys.stdout = sys.stderr

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = _handle_op(req)
        except Exception as e:
            resp = {"ok": False, "error": str(e), "error_type": type(e).__name__}
        proto_out.write(json.dumps(resp) + "\n")
        proto_out.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(worker_main())
