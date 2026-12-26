#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?evidence}")
H=$(realpath "${2:?helpers}")
mkdir -p "$E"
capture(){ local prefix=$1 rc; shift; set +e; "$@" >"$E/$prefix.log" 2>&1; rc=$?; set -e; printf '%s\n' "$rc" >"$E/$prefix.exit"; }
for profile in debug release; do
  flags=(); [[ "$profile" != release ]] || flags=(--release)
  for lane in main varying; do
    suffix=""; legacy=r64_legacy_world_cutaway_gap; desired=r64_desired_world_cutaway_profile
    script=verify-r64-cpu-world-clip.py; envname=TRIA_R64_WORLD_CLIP_EVIDENCE
    if [[ "$lane" == varying ]]; then
      suffix=_varying; legacy=r64_legacy_world_cutaway_varying_w_gap; desired=r64_desired_world_cutaway_varying_w_continuity
      script=verify-r64-cpu-world-clip-varying.py; envname=TRIA_R64_WORLD_CLIP_VARYING_EVIDENCE
    fi
    for phase in legacy desired; do
      name="$lane-$profile-$phase"; selector="$legacy"; [[ "$phase" != desired ]] || selector="$desired"
      raw="$E/raw-$name"; mkdir -p "$raw"; export "$envname=$raw"
      capture "$name" cargo test --locked -p tria-render "${flags[@]}" --test "r64_cpu_world_clip${suffix}_$phase" "$selector" -- --exact --nocapture --test-threads=1
      capture "$name-guard" python3 -B "$H/$script" --phase "$phase" --log "$E/$name.log" --exit "$E/$name.exit" --raw "$raw" --receipt "$E/$name.json"
      unset "$envname"
    done
  done
done
capture joined python3 -B "$H/verify-r64-world-clip-old-new.py" --evidence "$E" --old-map "$H/r64-world-clip-verified-old-raw.json" --receipt "$E/joined.json"
for f in "$E"/*.exit; do [[ $(cat "$f") = 0 ]] || { cat "$E/$(basename "$f" .exit).log"; exit 1; }; done
