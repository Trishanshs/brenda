"""Site Architect prompter package."""
from __future__ import annotations

import sys
from pathlib import Path

_PKG_DIR = str(Path(__file__).resolve().parent)
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)

from prompter_layer import PrompterLayer  # noqa: E402

__all__ = ["PrompterLayer"]
