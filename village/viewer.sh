#!/usr/bin/env bash
# Build the viewer frontend if needed, then serve it at http://127.0.0.1:8765
#   bash viewer.sh [--port 8765] [--runs-dir runs]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VIEWER="$HERE/viewer"

if [ ! -d "$VIEWER/node_modules" ]; then
  echo "[viewer] installing npm dependencies…"
  (cd "$VIEWER" && npm install --no-fund --no-audit)
fi

stale=0
if [ ! -f "$VIEWER/dist/index.html" ]; then
  stale=1
elif [ -n "$(find "$VIEWER/src" "$VIEWER/index.html" "$VIEWER/package.json" "$VIEWER/vite.config.ts" "$VIEWER/tsconfig.json" \
          -newer "$VIEWER/dist/index.html" -print -quit 2>/dev/null)" ]; then
  stale=1
fi
if [ "$stale" = 1 ]; then
  echo "[viewer] building frontend…"
  (cd "$VIEWER" && npm run build)
fi

PY="${CV_PYTHON:-}"
if [ -z "$PY" ]; then
  for cand in "$HOME/miniconda3/envs/cvillage/bin/python" "$HOME/anaconda3/envs/cvillage/bin/python"; do
    if [ -x "$cand" ]; then PY="$cand"; break; fi
  done
fi
if [ -z "$PY" ]; then
  if command -v conda >/dev/null 2>&1; then
    exec conda run --no-capture-output -n cvillage python "$HERE/server/app.py" "$@"
  fi
  PY=python3
fi
exec "$PY" "$HERE/server/app.py" "$@"
