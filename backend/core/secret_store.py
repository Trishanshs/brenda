"""OS Keychain-backed secret store using `keyring` (zero secrets in process args).
Stores ONLY key names in SQLite; plaintext values never touch _system_settings or logs.
Fails loudly if the OS keychain is unavailable (no silent memory fallback).
"""
from __future__ import annotations

import hashlib
import logging
import os
import shutil
import time
from typing import Any, List, Optional

import keyring

logger = logging.getLogger(__name__)
_SERVICE = "brenda.dag.secret"
_NAMES_SETTING = "dag_secret_names"
_LEGACY_SETTING = "dag_secrets"


def _namespace(db: Any) -> str:
    path = str(getattr(db, "db_path", "") or "default")
    if not path or path == "default":
        return "default"
    return hashlib.sha256(os.path.abspath(path).encode("utf-8")).hexdigest()[:10]


def _acct(db: Any, name: str) -> str:
    return f"{_namespace(db)}:{name}"


def set_secret(db: Any, name: str, value: str) -> str:
    clean = (name or "").strip()
    if not clean or not value:
        raise ValueError("Both secret name and value are required.")
    try:
        keyring.set_password(_SERVICE, _acct(db, clean), value)
        readback = keyring.get_password(_SERVICE, _acct(db, clean))
    except Exception as e:
        raise RuntimeError(f"Keychain write failed for '{clean}': {e}") from e
    if readback != value:
        raise RuntimeError(f"Keychain verification failed for '{clean}': read-back mismatch.")
    names = sorted(set((db.get_setting(_NAMES_SETTING, []) or []) + [clean]))
    db.set_setting(_NAMES_SETTING, names)
    return "keyring"


def get_secret(db: Any, name: str) -> Optional[str]:
    clean = (name or "").strip()
    if not clean:
        return None
    try:
        val = keyring.get_password(_SERVICE, _acct(db, clean))
    except Exception as e:
        raise RuntimeError(f"Keychain read failed for '{clean}': {e}") from e
    if val is not None:
        return val
    return os.environ.get(clean)


def delete_secret(db: Any, name: str) -> bool:
    clean = (name or "").strip()
    ok = False
    try:
        keyring.delete_password(_SERVICE, _acct(db, clean))
        ok = True
    except Exception:
        ok = False
    names = [n for n in (db.get_setting(_NAMES_SETTING, []) or []) if n != clean]
    db.set_setting(_NAMES_SETTING, names)
    return ok


def list_secret_names(db: Any) -> List[str]:
    return sorted(set(db.get_setting(_NAMES_SETTING, []) or []))


def get_all_secret_values(db: Any) -> List[str]:
    vals: List[str] = []
    for name in list_secret_names(db):
        try:
            v = get_secret(db, name)
        except Exception:
            continue
        if v and len(v) >= 4:
            vals.append(v)
    return vals


def migrate_plaintext_secrets(db: Any) -> int:
    """Backup DB, migrate legacy plaintext _system_settings['dag_secrets'] to keyring,
    verify every secret by read-back, and ONLY THEN delete the plaintext copy.
    """
    legacy = db.get_setting(_LEGACY_SETTING, None)
    if not isinstance(legacy, dict) or not legacy:
        return 0
    # 1. Backup SQLite DB before deleting plaintext
    db_path = getattr(db, "db_path", None)
    if db_path and os.path.exists(db_path):
        bak = f"{db_path}.bak.{int(time.time())}"
        shutil.copy2(db_path, bak)
        logger.info("[secret_store] Created pre-migration DB backup at %s", bak)

    # 2. Write & read-back verify EVERY secret
    migrated = 0
    for k, v in legacy.items():
        if not k or not v:
            continue
        set_secret(db, str(k), str(v))
        check = get_secret(db, str(k))
        if check != str(v):
            raise RuntimeError(f"Refusing to delete plaintext secrets: read-back mismatch for '{k}'.")
        migrated += 1

    # 3. Only delete plaintext copy after 100% read-back success
    db.set_setting(_LEGACY_SETTING, {})
    logger.info("[secret_store] Migrated & verified %d secret(s) in OS keyring; cleared SQLite plaintext.", migrated)
    return migrated
