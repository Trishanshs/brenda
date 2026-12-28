"""Ensure all pytest tests run against isolated temporary storage instead of live backend/data."""
from __future__ import annotations

import keyring
from keyring.backend import KeyringBackend
from keyring.errors import NoKeyringError
import pytest

from runtime import build_runtime, reset_runtime


class _MemoryTestKeyring(KeyringBackend):
    priority = 1

    def __init__(self) -> None:
        self._store: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self._store.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self._store[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        if (service, username) not in self._store:
            raise keyring.errors.PasswordDeleteError("not found")
        del self._store[(service, username)]


@pytest.fixture(autouse=True)
def _fallback_test_keyring(monkeypatch):
    """Use an in-memory keyring on headless CI runners without an OS keychain."""
    try:
        keyring.get_password("brenda.test.probe", "probe")
    except (NoKeyringError, Exception):
        monkeypatch.setattr(keyring, "get_keyring", lambda _kr=_MemoryTestKeyring(): _kr)
        kr = _MemoryTestKeyring()
        monkeypatch.setattr(keyring, "set_password", kr.set_password)
        monkeypatch.setattr(keyring, "get_password", kr.get_password)
        monkeypatch.setattr(keyring, "delete_password", kr.delete_password)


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
