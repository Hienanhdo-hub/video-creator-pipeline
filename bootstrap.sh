#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON=python3
RUNTIME_ROOT="$PWD/.runtime"
LUM_COMMIT=49ac3bd2c727b4bb687155f7fb7aa62d2a8656a3
CHROME_BUILD=159.0.8154.112
mkdir -p "$RUNTIME_ROOT"
for bin in git node npm ffmpeg ffprobe blender;do command -v "$bin" >/dev/null || { echo "Install $bin first.";exit 1;};done
node -e 'if (+process.versions.node.split(".")[0]<22) process.exit(1)'
ffmpeg -hide_banner -filters 2>/dev/null | grep rubberband >/dev/null || { echo "FFmpeg must include rubberband";exit 1;}
if [ ! -d "$RUNTIME_ROOT/lumreels/.git" ]; then git clone --no-checkout https://github.com/lumtekvn/lumreels.git "$RUNTIME_ROOT/lumreels";fi
git -C "$RUNTIME_ROOT/lumreels" fetch --depth 1 origin "$LUM_COMMIT"
git -C "$RUNTIME_ROOT/lumreels" checkout --detach "$LUM_COMMIT"
(cd "$RUNTIME_ROOT/lumreels" && npm ci --ignore-scripts --no-audit --no-fund && node engine/setup.mjs)
"$PYTHON" -m venv "$RUNTIME_ROOT/voice"
"$RUNTIME_ROOT/voice/bin/python" -m pip install --disable-pip-version-check -r requirements.txt -r requirements-web.txt
(cd "$RUNTIME_ROOT/lumreels" && node_modules/.bin/browsers install "chrome-headless-shell@$CHROME_BUILD" --path "$RUNTIME_ROOT/chrome")
HF_HOME="$RUNTIME_ROOT/models" HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_XET=1 "$RUNTIME_ROOT/voice/bin/python" prefetch_models.py
echo "Ready. Use ./run-video.sh <script.md> <output.mp4>"
