"""Tests for first-launch legacy data migration into Application Support."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from core.app_paths import migrate_legacy_data


def _make_wal_db(db_path: Path, value: str) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT);")
    conn.execute("INSERT INTO notes (body) VALUES (?);", (value,))
    conn.commit()
    # Keep an active connection open or leave WAL uncheckpointed to test WAL handling
    conn.execute("INSERT INTO notes (body) VALUES (?);", (f"{value}_wal",))
    conn.commit()
    conn.close()


def test_migrates_legacy_wal_db_without_touching_original(tmp_path: Path) -> None:
    old_home = tmp_path / "fake_old_brenda"
    new_home = tmp_path / "fake_app_support" / "Brenda"

    _make_wal_db(old_home / "data" / "sovereign.db", "secret_draft")
    (old_home / "data" / "uploads").mkdir(parents=True, exist_ok=True)
    (old_home / "data" / "uploads" / "doc1.txt").write_text("hello", encoding="utf-8")

    # Simulate an interrupted previous copy left in .migration_staging
    stale_staging = new_home / ".migration_staging" / "data"
    stale_staging.mkdir(parents=True, exist_ok=True)
    (stale_staging / "sovereign.db").write_bytes(b"corrupt_partial")

    migrated_from = migrate_legacy_data(target_home=new_home, legacy_candidates=[old_home])
    assert migrated_from == old_home
    assert not (new_home / ".migration_staging").exists()
    assert (new_home / ".migration_done").exists()

    # Original untouched
    assert (old_home / "data" / "sovereign.db").exists()
    assert (old_home / "data" / "uploads" / "doc1.txt").read_text(encoding="utf-8") == "hello"

    # Migrated DB has all rows including WAL writes
    conn = sqlite3.connect(str(new_home / "data" / "sovereign.db"))
    rows = [r[0] for r in conn.execute("SELECT body FROM notes ORDER BY id;").fetchall()]
    conn.close()
    assert rows == ["secret_draft", "secret_draft_wal"]
    assert (new_home / "data" / "uploads" / "doc1.txt").read_text(encoding="utf-8") == "hello"


def test_skips_migration_when_target_already_has_user_data(tmp_path: Path) -> None:
    old_home = tmp_path / "fake_old_brenda"
    new_home = tmp_path / "fake_app_support" / "Brenda"

    _make_wal_db(old_home / "data" / "sovereign.db", "old_data")
    _make_wal_db(new_home / "data" / "sovereign.db", "existing_new_data")

    assert migrate_legacy_data(target_home=new_home, legacy_candidates=[old_home]) is None
    conn = sqlite3.connect(str(new_home / "data" / "sovereign.db"))
    rows = [r[0] for r in conn.execute("SELECT body FROM notes ORDER BY id;").fetchall()]
    conn.close()
    assert rows == ["existing_new_data", "existing_new_data_wal"]
