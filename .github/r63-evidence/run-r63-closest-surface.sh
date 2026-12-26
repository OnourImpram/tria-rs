#!/usr/bin/env bash
set -euo pipefail
mode=${1:?baseline or corrected}
E=$(realpath -m "${2:?evidence directory}")
official=$(realpath "${3:?official three.module.js}")
guard=$(realpath "${4:?guard Python}")
comparator=$(realpath "${5:?comparator JS}")
fixture="$PWD/crates/tria-geometry/tests/r63_closest_surface.rs"
[[ "$mode" = baseline || "$mode" = corrected ]]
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
  if [[ "$profile" = release ]]; then flags=(--release); fi
  capture legacy-$profile cargo test --locked -p tria-geometry "${flags[@]}" --test r63_closest_surface_legacy -- --nocapture --test-threads=1
  if [[ "$mode" = baseline ]]; then
    stem=desired-check-$profile
    set +e
    cargo check --locked -p tria-geometry "${flags[@]}" --test r63_closest_surface --message-format=json >"$E/$stem.jsonl" 2>"$E/$stem.stderr"
    rc=$?
    set -e
    printf '%s\n' "$rc" >"$E/$stem.exit"
  else
    capture desired-$profile cargo test --locked -p tria-geometry "${flags[@]}" --test r63_closest_surface -- --nocapture --test-threads=1
    capture official-desired-$profile node "$comparator" "$official" desired "$E/desired-$profile.log" "$E/official-desired-$profile.json"
  fi
  capture official-legacy-$profile node "$comparator" "$official" legacy "$E/legacy-$profile.log" "$E/official-legacy-$profile.json"
done
capture guard python3 -B "$guard" --mode "$mode" --dir "$E" --fixture "$fixture" --out "$E/guard.json"
test "$(cat "$E/guard.exit")" = 0 && test -s "$E/guard.json"
