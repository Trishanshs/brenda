#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
OUT_DIR="$ROOT_DIR/desktop/src-tauri/resources/brenda-backend"
WORK_DIR="$ROOT_DIR/build/pyinstaller-backend"

PYTHON_BIN=""
if [ -x "$BACKEND_DIR/.venv/bin/python3" ]; then
  PYTHON_BIN="$BACKEND_DIR/.venv/bin/python3"
elif command -v python3.11 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3.11)"
elif command -v python3.12 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3.12)"
else
  PYTHON_BIN="$(command -v python3)"
fi

echo "==> Building standalone brenda-backend sidecar with $PYTHON_BIN"
"$PYTHON_BIN" -m pip install --quiet pyinstaller

rm -rf "$OUT_DIR" "$WORK_DIR"
mkdir -p "$OUT_DIR" "$WORK_DIR"

DATA_SEP=":"
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    DATA_SEP=";"
    ROOT_DIR="$(cygpath -m "$ROOT_DIR")"
    BACKEND_DIR="$ROOT_DIR/backend"
    OUT_DIR="$ROOT_DIR/desktop/src-tauri/resources/brenda-backend"
    WORK_DIR="$ROOT_DIR/build/pyinstaller-backend"
    export MSYS_NO_PATHCONV=1
    ;;
esac

"$PYTHON_BIN" -m PyInstaller \
  --noconfirm \
  --clean \
  --onedir \
  --name brenda-backend \
  --distpath "$ROOT_DIR/desktop/src-tauri/resources" \
  --workpath "$WORK_DIR" \
  --specpath "$WORK_DIR" \
  --paths "$BACKEND_DIR" \
  --paths "$BACKEND_DIR/core/site_architect" \
  --add-data "$BACKEND_DIR/image_service/licenses.json${DATA_SEP}image_service" \
  --add-data "$BACKEND_DIR/skills/site${DATA_SEP}skills/site" \
  --collect-all chromadb \
  --collect-all tiktoken \
  --collect-all rapidocr_onnxruntime \
  --collect-all keyring \
  --collect-all pypdfium2 \
  --hidden-import prompter_layer \
  --hidden-import content_validator \
  --hidden-import icon_registry \
  --hidden-import image_sourcer \
  --hidden-import motion_presets \
  --hidden-import site_theme_packs \
  --hidden-import llm_client \
  --hidden-import uvicorn.logging \
  --hidden-import uvicorn.loops.auto \
  --hidden-import uvicorn.protocols.http.auto \
  --hidden-import uvicorn.lifespan.on \
  "$BACKEND_DIR/main.py"

echo "==> Built standalone backend at $OUT_DIR"
