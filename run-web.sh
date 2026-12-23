#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ -z "$(printenv STUDIO_RUNTIME_ROOT || true)" ]; then
  export STUDIO_RUNTIME_ROOT="$PWD/.runtime"
fi
PY="$STUDIO_RUNTIME_ROOT/voice/bin/python"
if [ ! -x "$PY" ]; then
  echo "Run ./bootstrap.sh first (Linux/Node/Python/Blender/FFmpeg required)."
  exit 1
fi
exec "$PY" -u -m webapp.server
