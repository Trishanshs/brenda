"""Tests for isolated single-worker PDF parsing and rendering."""
from __future__ import annotations

import concurrent.futures
import io
import os
from pathlib import Path

import pytest


def _make_sample_pdf_bytes(text: str = "Hello Brenda PDF") -> bytes:
    from pypdf import PdfWriter
    from pypdf.generic import ContentStream, NameObject, NumberObject, TextStringObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=200)
    stream = ContentStream(None, writer)
    stream.operations = [
        ([NameObject("/F1"), NumberObject(12)], b"Tf"),
        ([], b"BT"),
        ([NumberObject(20), NumberObject(150)], b"Td"),
        ([TextStringObject(text)], b"Tj"),
        ([], b"ET"),
    ]
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_20_pdfs_concurrent_thumbnails_and_parse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRENDA_DATA_DIR", str(tmp_path))
    from core import pdf_worker

    pdf_bytes = _make_sample_pdf_bytes("Concurrent Test")
    paths = []
    for i in range(20):
        p = tmp_path / f"doc_{i}.pdf"
        p.write_bytes(pdf_bytes)
        paths.append(str(p))

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        thumbs = list(ex.map(pdf_worker.render_pdf_thumbnail, paths))

    assert len(thumbs) == 20
    assert all(t.startswith(b"\x89PNG") for t in thumbs)

    sections, pages = pdf_worker.parse_pdf_bytes_isolated(pdf_bytes)
    assert pages == 1
    assert isinstance(sections, list)
    pdf_worker.shutdown_pdf_worker()


def test_corrupt_pdf_marked_failed_and_not_retried(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRENDA_DATA_DIR", str(tmp_path))
    from core import pdf_worker

    bad_path = tmp_path / "corrupt.pdf"
    bad_path.write_bytes(b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n")

    with pytest.raises(pdf_worker.PdfFailedError):
        pdf_worker.render_pdf_thumbnail(str(bad_path))

    assert pdf_worker.is_pdf_path_failed(str(bad_path))
    assert os.path.exists(f"{bad_path}.failed")

    # Second call must short-circuit without invoking the worker
    called = False

    def _boom(*_a, **_kw):
        nonlocal called
        called = True
        raise AssertionError("Should not invoke worker for already-failed PDF")

    monkeypatch.setattr(pdf_worker, "_ensure_worker", _boom)
    with pytest.raises(pdf_worker.PdfFailedError, match="previously failed"):
        pdf_worker.render_pdf_thumbnail(str(bad_path))
    assert not called
    pdf_worker.shutdown_pdf_worker()


def test_worker_crash_marks_failed_and_recovers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRENDA_DATA_DIR", str(tmp_path))
    from core import pdf_worker

    bad_path = tmp_path / "crash.pdf"
    bad_path.write_bytes(b"%PDF-1.4 crash")
    good_path = tmp_path / "good.pdf"
    good_path.write_bytes(_make_sample_pdf_bytes("Recovered"))

    # Simulate a segfaulting worker on the first request
    pdf_worker.shutdown_pdf_worker()

    class _CrashingProc:
        def __init__(self) -> None:
            self.stdin = io.StringIO()
            self.stdout = io.StringIO("")  # immediate EOF = crash
            self._polls = 0

        def poll(self):
            self._polls += 1
            return None if self._polls == 1 else -11

        def wait(self, timeout=None):
            return -11

        def kill(self):
            pass

    monkeypatch.setattr(pdf_worker, "_WORKER_PROC", _CrashingProc())
    with pytest.raises(pdf_worker.PdfFailedError, match="crashed"):
        pdf_worker.render_pdf_thumbnail(str(bad_path))

    assert pdf_worker.is_pdf_path_failed(str(bad_path))

    # Next valid PDF spawns a real worker and succeeds
    png = pdf_worker.render_pdf_thumbnail(str(good_path))
    assert png.startswith(b"\x89PNG")
    pdf_worker.shutdown_pdf_worker()


def test_worker_timeout_does_not_mark_failed_and_allows_retry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRENDA_DATA_DIR", str(tmp_path))
    from core import pdf_worker

    pdf_path = tmp_path / "slow.pdf"
    pdf_path.write_bytes(_make_sample_pdf_bytes("Slow but valid"))

    pdf_worker.shutdown_pdf_worker()

    class _HangingProc:
        def __init__(self) -> None:
            self.stdin = io.StringIO()
            self.stdout = self

        def readline(self) -> str:
            import time
            time.sleep(0.5)
            return ""

        def poll(self):
            return None

        def wait(self, timeout=None):
            return -9

        def kill(self):
            pass

    monkeypatch.setattr(pdf_worker, "_WORKER_PROC", _HangingProc())
    with pytest.raises(pdf_worker.PdfFailedError, match="timed out"):
        pdf_worker.render_pdf_thumbnail(str(pdf_path), timeout_s=0.05)

    assert not pdf_worker.is_pdf_path_failed(str(pdf_path))
    assert not os.path.exists(f"{pdf_path}.failed")

    # Retry succeeds once worker is healthy
    png = pdf_worker.render_pdf_thumbnail(str(pdf_path))
    assert png.startswith(b"\x89PNG")
    pdf_worker.shutdown_pdf_worker()
