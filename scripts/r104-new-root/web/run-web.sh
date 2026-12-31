#!/usr/bin/env bash
# Actual one fresh Web producer on exact scoped current lane; no OLD replay.
set -euo pipefail
: "${RUNNER_TEMP:?provider temp root}"
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
HOST="$(git -C "$HERE" rev-parse --show-toplevel)"
LANE="$(realpath "${1:?prepared Web lane}")"
OUT="$(realpath -m "${2:?fresh Web evidence directory}")"
test ! -e "$OUT"
mkdir -p "$OUT"
TMP="$(mktemp -d "$RUNNER_TEMP/r104-web-current.XXXXXX")"
python3 -B "$HERE/run-web.py" --host "$HOST" --lane "$LANE" --out "$OUT" --consumer "$TMP/consumer"
test -s "$OUT/receipt.json"
test -s "$OUT/SHA256SUMS.json"
