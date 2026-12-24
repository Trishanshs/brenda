#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
VENV_DIR="$BACKEND_DIR/.venv"
MODELS_DIR="$ROOT_DIR/models"

echo "==> [1/3] Setting up Python virtual environment in $VENV_DIR"
PYTHON_BIN=""
for candidate in python3.12 python3.11 /opt/homebrew/opt/python@3.12/bin/python3.12 /opt/homebrew/opt/python@3.11/bin/python3.11; do
  if command -v "$candidate" >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v "$candidate")"
    break
  fi
done
if [ -z "$PYTHON_BIN" ] && command -v uv >/dev/null 2>&1; then
  PYTHON_BIN="$(uv python find 3.12 2>/dev/null || uv python find 3.11 2>/dev/null || true)"
fi
if [ -z "$PYTHON_BIN" ]; then
  if command -v python3 >/dev/null 2>&1; then
    PY_VER="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
    if [ "${PY_VER%%.*}" -eq 3 ] && [ "${PY_VER#*.}" -ge 11 ] && [ "${PY_VER#*.}" -le 12 ]; then
      PYTHON_BIN="$(command -v python3)"
    else
      echo "Error: Python 3.11 or 3.12 is required (found python3 $PY_VER)." >&2
      echo "Install with: brew install python@3.12   (or: uv python install 3.12)" >&2
      exit 1
    fi
  else
    echo "Error: Python 3.11 or 3.12 not found. Install with: brew install python@3.12" >&2
    exit 1
  fi
fi

"$PYTHON_BIN" -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"
pip install --upgrade pip -q
pip install -r "$BACKEND_DIR/requirements.txt" -q

echo "==> [2/3] Seeding initial SovereignDB workspace data"
python3 - <<'PY'
import sys
sys.path.insert(0, "backend")
from runtime import build_runtime

rt = build_runtime()
if not rt.db.list_brain_documents():
    rt.rag.ingest_text(
        title="Brenda Quickstart",
        content="Brenda is a local-first 3-tier AI workspace with Brain RAG, Draft, Ledger, DAG Engine, and Site Generator.",
        source="seed",
    )
if not rt.db.list_drafts():
    rt.db.create_draft(title="Welcome to Brenda", content="# Brenda\nYour sovereign local workspace is ready.")
if not rt.db.list_ledger_tables():
    tbl = rt.db.create_ledger_table("Deals", ["Account", "Stage", "ARR"])
    rt.db.add_ledger_row(tbl["id"], {"Account": "Acme Corp", "Stage": "Active", "ARR": "12000"})
print("Seed complete.")
PY

echo "==> [3/3] GGUF Local Model Helper"
mkdir -p "$MODELS_DIR"
GGUF_PATH="$MODELS_DIR/qwen2.5-1.5b-instruct-q4_k_m.gguf"
if [ ! -f "$GGUF_PATH" ]; then
  echo "To download the ~868 MB Q4_K_M GGUF weights for llama-server, run:"
  echo "  curl -L -o \"$GGUF_PATH\" \"https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf\""
  echo "Then start llama-server:"
  echo "  llama-server -m \"$GGUF_PATH\" --host 127.0.0.1 --port 8080"
else
  echo "GGUF model already present at $GGUF_PATH"
fi

echo "==> Setup complete. Start backend with:"
echo "  cd \"$BACKEND_DIR\" && source .venv/bin/activate && uvicorn main:app --host 127.0.0.1 --port 18765"
