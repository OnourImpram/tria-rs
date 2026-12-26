#!/usr/bin/env bash
set -euo pipefail
mode=${1:?baseline or corrected}
E=$(realpath -m "${2:?evidence directory}")
guard=$(realpath "${3:?guard Python}")
fixture="$PWD/crates/tria-physics/tests/r65_ordered_raycast_desired.rs"
[[ "$mode" == baseline || "$mode" == corrected ]]
mkdir -p "$E"
capture() {
  local p=$1 rc; shift
  set +e
  "$@" >"$E/$p.log" 2>&1
  rc=$?
  set -e
  printf '%s\n' "$rc" >"$E/$p.exit"
}
for profile in debug release; do
  flags=()
  if [[ "$profile" == release ]]; then flags=(--release); fi
  capture legacy-$profile cargo test --locked -p tria-physics "${flags[@]}" --test r65_ordered_raycast_legacy -- --nocapture --test-threads=1
  if [[ "$mode" == baseline ]]; then
    stem=desired-check-$profile
    set +e
    cargo check --locked -p tria-physics "${flags[@]}" --test r65_ordered_raycast_desired --message-format=json >"$E/$stem.jsonl" 2>"$E/$stem.stderr"
    rc=$?
    set -e
    printf '%s\n' "$rc" >"$E/$stem.exit"
  else
    capture desired-$profile cargo test --locked -p tria-physics "${flags[@]}" --test r65_ordered_raycast_desired -- --nocapture --test-threads=1
  fi
done
capture guard python3 -B "$guard" --mode "$mode" --dir "$E" --fixture "$fixture" --out "$E/guard.json"
test "$(cat "$E/guard.exit")" = 0 && test -s "$E/guard.json"
