#!/usr/bin/env bash
# setup_audio_tools.sh — install/verify the Python environment for the reusable
# audio/interview tools (voice_range, interview_scene_split, srt_similarity,
# interview_characteristics, speaker_scenes, mimesis.speakers).
#
# Reuses the repo venv; does not create a second environment.
#   ./bin/setup_audio_tools.sh
#   MIMESIS_PYTHON=/path/to/python ./bin/setup_audio_tools.sh
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
PY="${MIMESIS_PYTHON:-$REPO/venv/bin/python}"

if [ ! -x "$PY" ]; then
  echo "missing Python at $PY" >&2
  echo "run ./setup_venv.sh first (or set MIMESIS_PYTHON)" >&2
  exit 1
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "ffmpeg is required (system package, not pip)" >&2
  exit 1
fi

echo "[1/3] pip install audio-tool pins (numpy/scipy/matplotlib) ..."
"$PY" -m pip install --quiet -r "$REPO/requirements-audio-tools.txt"

echo "[2/3] import check ..."
"$PY" - <<'PY'
import sys
import numpy, scipy, matplotlib
print("python", sys.version.split()[0])
print("numpy", numpy.__version__)
print("scipy", scipy.__version__)
print("matplotlib", matplotlib.__version__)
PY

echo "[3/3] Perl test deps / tools ..."
perl -MTest::More -MJSON::PP -MIPC::System::Simple -e 'print "perl test deps OK\n"'
ffmpeg -version 2>/dev/null | head -1

echo
echo "env ready: $PY"
echo "verify:   cd $REPO && prove -l t/50-voice-range.t t/55-interview-scenes.t"
