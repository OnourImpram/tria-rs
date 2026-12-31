#!/usr/bin/env bash
# Read already-prepared exact direct-B native SDK lane, two actual profiles.
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
HOST="$(git -C "$HERE" rev-parse --show-toplevel)"
LANE="$(realpath "${1:?prepared native SDK lane}")"
OUT="$(realpath -m "${2:?fresh SDK native evidence directory}")"
test ! -e "$OUT"
mkdir -p "$OUT"
python3 -B "$HERE/run-sdk-native.py" --host "$HOST" --lane "$LANE" --out "$OUT"
test -s "$OUT/receipt.json"
test -s "$OUT/SHA256SUMS.json"
