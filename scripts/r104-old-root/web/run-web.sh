#!/usr/bin/env bash
# Read an already prepared exact direct-B lane and the single accepted-main
# diagnostic ZIP supplied by root's prepare.sh. No fetching/rebuild/pack.
set -euo pipefail
: "${RUNNER_TEMP:?provider temp root}"
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
HOST="$(git -C "$HERE" rev-parse --show-toplevel)"
LANE="$(realpath "${1:?prepared Web lane}")"
DIAG="$(realpath "${2:?exact accepted main diagnostics ZIP}")"
OUT="$(realpath -m "${3:?fresh Web evidence directory}")"
test ! -e "$OUT"
mkdir -p "$OUT"
TMP="$(mktemp -d "$RUNNER_TEMP/r104-web-old.XXXXXX")"
python3 -B "$HERE/run-web.py" --host "$HOST" --lane "$LANE" --out "$OUT" --diagnostic "$DIAG" --consumer "$TMP/consumer"
test -s "$OUT/receipt.json"
test -s "$OUT/SHA256SUMS.json"
