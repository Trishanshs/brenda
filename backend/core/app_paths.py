"""OS-appropriate Application Support / data directory helpers (never write into the app bundle)."""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Optional, Sequence


def get_brenda_home() -> Path:
    """Return writable Brenda home dir (BRENDA_HOME env or OS Application Support / Brenda)."""
    env = os.environ.get("BRENDA_HOME", "").strip()
    if env:
        return Path(env)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Brenda"
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(appdata) / "Brenda"
    xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(xdg) / "Brenda"


def get_data_dir() -> Path:
    """Return writable Brenda data dir (BRENDA_DATA_DIR env or <brenda_home>/data)."""
    env = os.environ.get("BRENDA_DATA_DIR", "").strip()
    if env:
        return Path(env)
    return get_brenda_home() / "data"


def _has_user_data(data_dir: Path) -> bool:
    """Return True if target data_dir already contains user databases or uploads."""
    if not data_dir.exists():
        return False
    for db_name in ("sovereign.db", "tool_audit.db"):
        p = data_dir / db_name
        if p.exists() and p.stat().st_size > 0:
            return True
    for sub in ("chroma", "uploads"):
        d = data_dir / sub
        if d.exists() and any(d.iterdir()):
            return True
    return False


def _copy_sqlite_with_wal(src_db: Path, dst_db: Path) -> None:
    """Snapshot a SQLite database (including WAL frames) into dst_db without modifying src_db."""
    dst_db.parent.mkdir(parents=True, exist_ok=True)
    try:
        src_conn = sqlite3.connect(str(src_db), timeout=5.0)
        try:
            dst_conn = sqlite3.connect(str(dst_db))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
        finally:
            src_conn.close()
        return
    except Exception:
        if dst_db.exists():
            dst_db.unlink()

    shutil.copy2(src_db, dst_db)
    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{src_db}{suffix}")
        if sidecar.exists():
            shutil.copy2(sidecar, Path(f"{dst_db}{suffix}"))


def _copy_tree_safe(src_dir: Path, dst_dir: Path) -> None:
    """Copy a directory tree into dst_dir, snapshotting any SQLite files with WAL support."""
    dst_dir.mkdir(parents=True, exist_ok=True)
    for root, dirs, files in os.walk(src_dir):
        rel = Path(root).relative_to(src_dir)
        out_root = dst_dir / rel
        out_root.mkdir(parents=True, exist_ok=True)
        file_set = set(files)
        for fn in files:
            if (fn.endswith("-wal") or fn.endswith("-shm")) and fn[:-4] in file_set:
                continue
            src_file = Path(root) / fn
            dst_file = out_root / fn
            if fn.endswith((".db", ".sqlite", ".sqlite3")):
                _copy_sqlite_with_wal(src_file, dst_file)
            else:
                shutil.copy2(src_file, dst_file)


def migrate_legacy_data(
    target_home: Optional[Path] = None,
    legacy_candidates: Optional[Sequence[Path]] = None,
) -> Optional[Path]:
    """Copy legacy user data into target_home on first launch without deleting originals.

    Returns the legacy source path migrated from, or None if skipped/no legacy data found.
    """
    home = target_home or get_brenda_home()
    target_data = home / "data"
    marker = home / ".migration_done"
    if marker.exists() or _has_user_data(target_data):
        return None

    if legacy_candidates is None:
        backend_root = Path(__file__).resolve().parent.parent
        legacy_candidates = [
            Path.home() / ".brenda",
            backend_root,
            backend_root.parent,
        ]

    src_home: Optional[Path] = None
    for cand in legacy_candidates:
        if cand.resolve() == home.resolve():
            continue
        if _has_user_data(cand / "data"):
            src_home = cand
            break
    if src_home is None:
        return None

    home.mkdir(parents=True, exist_ok=True)
    staging = home / ".migration_staging"
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)

    try:
        _copy_tree_safe(src_home / "data", staging / "data")
        src_models = src_home / "models"
        target_models = home / "models"
        if src_models.exists() and (not target_models.exists() or not any(target_models.iterdir())):
            _copy_tree_safe(src_models, staging / "models")
        hw_prof = src_home / "hardware_profile.json"
        if hw_prof.exists() and not (home / "hardware_profile.json").exists():
            shutil.copy2(hw_prof, staging / "hardware_profile.json")

        for item in staging.iterdir():
            dest = home / item.name
            if item.is_dir():
                if dest.exists():
                    shutil.copytree(item, dest, dirs_exist_ok=True)
                else:
                    shutil.move(str(item), str(dest))
            elif not dest.exists():
                shutil.move(str(item), str(dest))

        marker.write_text(str(src_home), encoding="utf-8")
        return src_home
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
