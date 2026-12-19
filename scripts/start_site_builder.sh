#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STUDIO_DIR="$ROOT_DIR/apps/sovereign-studio"
GEN_DIR="$ROOT_DIR/apps/site-generator"

is_port_in_use() {
  lsof -iTCP:"$1" -sTCP:LISTEN -n -P >/dev/null 2>&1
}

wait_for_port() {
  local port=$1
  local retries=20
  while [ $retries -gt 0 ]; do
    if is_port_in_use "$port"; then
      return 0
    fi
    sleep 0.5
    retries=$((retries - 1))
  done
  return 1
}

if is_port_in_use 18108; then
  echo "✔ AST Compiler Server already running on port 18108"
else
  echo "Starting AST Compiler Server (18108)..."
  STUDIO_PORT=18108 nohup node "$STUDIO_DIR/server/index.js" > "$ROOT_DIR/site_compiler.log" 2>&1 &
fi

if is_port_in_use 3005; then
  echo "✔ Workspace Preview already running on port 3005"
else
  echo "Starting Workspace Preview (3005)..."
  nohup bash -c "cd '$STUDIO_DIR/workspace' && npx vite --port 3005 --strictPort" > "$ROOT_DIR/site_workspace.log" 2>&1 &
fi

if is_port_in_use 5176; then
  echo "✔ Site Generator UI already running on port 5176"
else
  echo "Starting Site Generator UI (5176)..."
  nohup bash -c "cd '$GEN_DIR' && npx vite --port 5176 --strictPort" > "$ROOT_DIR/site_generator.log" 2>&1 &
fi

wait_for_port 18108 || echo "⚠ Port 18108 did not bind in time (check site_compiler.log)"
wait_for_port 3005 || echo "⚠ Port 3005 did not bind in time (check site_workspace.log)"
wait_for_port 5176 || echo "⚠ Port 5176 did not bind in time (check site_generator.log)"

echo "Site Architect services:"
echo "  UI:       http://localhost:5176/"
echo "  API:      http://127.0.0.1:18108/health"
echo "  Preview:  http://localhost:3005/"
