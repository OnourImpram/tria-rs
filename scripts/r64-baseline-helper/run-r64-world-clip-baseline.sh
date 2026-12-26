#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?evidence}")
H=$(realpath "${2:?helpers}")
mkdir -p "$E"
capture(){ local prefix=$1 rc; shift; set +e; "$@" >"$E/$prefix.log" 2>&1; rc=$?; set -e; printf '%s\n' "$rc" >"$E/$prefix.exit"; }
for profile in debug release; do
  flags=(); [[ "$profile" != release ]] || flags=(--release)
  for lane in main varying; do
    suffix=""; legacy=r64_legacy_world_cutaway_gap; script=verify-r64-cpu-world-clip.py; envname=TRIA_R64_WORLD_CLIP_EVIDENCE
    if [[ "$lane" == varying ]]; then suffix=_varying; legacy=r64_legacy_world_cutaway_varying_w_gap; script=verify-r64-cpu-world-clip-varying.py; envname=TRIA_R64_WORLD_CLIP_VARYING_EVIDENCE; fi
    raw="$E/raw-$lane-$profile"; mkdir -p "$raw"; export "$envname=$raw"
    a="$lane-$profile-legacy"; b="$lane-$profile-compile"
    capture "$a" cargo test --locked -p tria-render "${flags[@]}" --test "r64_cpu_world_clip${suffix}_legacy" "$legacy" -- --exact --nocapture --test-threads=1
    capture "$b" cargo test --locked -p tria-render "${flags[@]}" --test "r64_cpu_world_clip${suffix}_desired" --no-run
    capture "$a-guard" python3 -B "$H/$script" --phase legacy --log "$E/$a.log" --exit "$E/$a.exit" --raw "$raw" --receipt "$E/$a.json"
    capture "$b-guard" python3 -B "$H/$script" --phase compile --log "$E/$b.log" --exit "$E/$b.exit" --fixture "crates/tria-render/tests/r64_cpu_world_clip${suffix}_desired.rs" --receipt "$E/$b.json"
    unset "$envname"
  done
done
for f in "$E"/*-guard.exit; do [[ $(cat "$f") = 0 ]] || { cat "$E/$(basename "$f" .exit).log"; exit 1; }; done
