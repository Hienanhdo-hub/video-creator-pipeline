#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -lt 2 ];then echo "Usage: $0 SCRIPT OUTPUT [studio options]";exit 2;fi
SCRIPT="$(realpath "$1")";OUTPUT="$(realpath -m "$2")";shift 2
cd "$(dirname "$0")"
RUNTIME_ROOT="$PWD/.runtime"
CHROME="$(find "$RUNTIME_ROOT/chrome" -type f -name chrome-headless-shell -print -quit)"
[ -n "$CHROME" ] || { echo "Run ./bootstrap.sh first";exit 1; }
export HF_HOME="$RUNTIME_ROOT/models" HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4
mkdir -p "$PWD/jobs"
WORK="$(mktemp -d "$PWD/jobs/$(date +%Y%m%d-%H%M%S)-XXXXXX")"
exec "$RUNTIME_ROOT/voice/bin/python" -u studio.py --script "$SCRIPT" --out "$OUTPUT" --work "$WORK" --lumreels "$RUNTIME_ROOT/lumreels" --chrome "$CHROME" "$@"
