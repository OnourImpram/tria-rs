#!/usr/bin/env bash
# Capture exact actual output and return status without accepting arbitrary errors.
set -euo pipefail
E=${R60_EVIDENCE:?}
mkdir -p "$E"
capture() {
  local n=$1; shift
  set +e
  "$@" > "$E/$n.log" 2>&1
  local rc=$?
  set -e
  printf '%s\n' "$rc" > "$E/$n.exit"
  printf 'R60_CAPTURE %s RC=%s\n' "$n" "$rc"
}
expect() {
  local n=$1 want=$2
  test "$(cat "$E/$n.exit")" = "$want" || { tail -60 "$E/$n.log"; return 1; }
}
