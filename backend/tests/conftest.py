"""Ensure all pytest tests run against isolated temporary storage instead of live backend/data."""
from __future__ import annotations

import pytest

from runtime import build_runtime, reset_runtime


@pytest.fixture(autouse=True)
def _isolate_test_runtime(tmp_path, monkeypatch):
    monkeypatch.setenv("BRENDA_CHROMA_DIR", str(tmp_path / "chroma"))
    rt = build_runtime(
        db_path=str(tmp_path / "sovereign_test.db"),
        chroma_dir=str(tmp_path / "chroma"),
        audit_db_path=str(tmp_path / "audit_test.db"),
    )
    reset_runtime(rt)
    yield
    reset_runtime(None)
