#!/bin/bash
# Run the Bart Ehrman videos (Misquoting Jesus set + related) through the live pipeline,
# ONE URL AT A TIME, each in its own prove process.
#
# Reuse: t/40-live-ehrman.t already does download+watermark for exactly one URL;
# this script only sequences it over t/data/bart_ehrman_urls.txt (sequential,
# never parallel) and keeps a log per video so a failure names its video.
#
#   ./t/run-ehrman.sh          # all URLs, in order (short -> long)
#   ./t/run-ehrman.sh 0 2      # only those indices
#
# Logs: data/harness/ehrman_logs/<date>/NN_<videoid>.log (gitignored)
set -uo pipefail

cd "$(dirname "$0")/.." || exit 2

LIST=t/data/bart_ehrman_urls.txt
[ -f "$LIST" ] || { echo "missing $LIST" >&2; exit 2; }

PY="${FROBNITZ_PYTHON:-}"
if [ -z "$PY" ]; then
    for c in "$PWD/venv/bin/python" "$PWD/.venv/bin/python" "$HOME/.venvs/frobnitz/bin/python"; do
        [ -x "$c" ] && { PY="$c"; break; }
    done
fi
[ -n "$PY" ] || { echo "no Python: run ./setup_venv.sh or set FROBNITZ_PYTHON" >&2; exit 2; }
export FROBNITZ_PYTHON="$PY"

mapfile -t URLS < <(grep -vE '^[[:space:]]*(#|$)' "$LIST")
[ "${#URLS[@]}" -gt 0 ] || { echo "no URLs in $LIST" >&2; exit 2; }

if [ "$#" -gt 0 ]; then
    IDX=("$@")
else
    IDX=("${!URLS[@]}")
fi

LOGDIR="data/harness/ehrman_logs/$(date +%F)"
mkdir -p "$LOGDIR"

echo "python: $PY"
echo "urls:   $LIST (${#URLS[@]})"
echo "logs:   $LOGDIR"

pass=0; fail=0; failed=()
for i in "${IDX[@]}"; do
    if [ "$i" -lt 0 ] || [ "$i" -ge "${#URLS[@]}" ]; then
        echo "skip index $i (out of range)" >&2; continue
    fi
    url="${URLS[$i]}"
    id="${url##*v=}"
    log="$LOGDIR/$(printf '%02d' "$i")_${id}.log"
    echo
    echo "=== [$i] $url"
    if BART_INDEX="$i" prove -l t/40-live-ehrman.t >"$log" 2>&1; then
        echo "PASS [$i] $id  ($log)"
        pass=$((pass + 1))
    else
        echo "FAIL [$i] $id  ($log)"
        tail -n 15 "$log" | sed 's/^/    /'
        fail=$((fail + 1)); failed+=("$i")
    fi
done

echo
echo "summary: $pass passed, $fail failed"
if [ "$fail" -gt 0 ]; then
    echo "failed indices: ${failed[*]}"
    exit 1
fi
