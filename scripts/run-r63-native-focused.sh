#!/usr/bin/env bash
set -euo pipefail
E=$(realpath -m "${1:?evidence directory}")
mkdir -p "$E/render/debug/legacy-raw" "$E/render/debug/desired-raw" "$E/render/release/legacy-raw" "$E/render/release/desired-raw" "$E/assets"
capture(){
 local label=$1 rc; shift
 if "$@" > "$E/$label.log" 2>&1; then rc=0; else rc=$?; fi
 printf '%s\n' "$rc" > "$E/$label.exit"
 if (( rc != 0 )); then tail -60 "$E/$label.log" >&2; return "$rc"; fi
}
for mode in debug release; do
 flags=(); [[ $mode != release ]] || flags=(--release)
 out="$E/render/$mode"
 for phase in legacy desired; do
  if [[ $phase == legacy ]]; then selector=r63_legacy_baked_lightmap_gap; else selector=r63_desired_baked_lightmap_profile; fi
  capture "render/$mode/$phase" env TRIA_R63_LIGHTMAP_EVIDENCE="$out/$phase-raw" cargo test --locked "${flags[@]}" -p tria-render --test "r63_cpu_baked_lightmap_$phase" "$selector" -- --exact --nocapture --test-threads=1
  capture "render/$mode/$phase-guard" python3 -B scripts/verify-r63-cpu-baked-lightmap.py --phase "$phase" --log "$out/$phase.log" --exit "$out/$phase.exit" --raw "$out/$phase-raw" --receipt "$out/$phase-receipt.json"
 done
 capture "render/$mode/parity" python3 -B scripts/verify-r63-lightmap-old-new-parity.py --baseline scripts/r63-lightmap-baseline-raw-map.json --legacy "$out/legacy-raw" --desired "$out/desired-raw" --legacy-receipt "$out/legacy-receipt.json" --desired-receipt "$out/desired-receipt.json" --receipt "$out/parity-receipt.json"
done
inputs="$PWD/scripts/r63-obj-baseline-receipts"
capture obj-old-inputs bash -c 'cd "$1"; sha256sum -c OLD_SHA256SUMS' _ "$inputs"
for lane in asset facade; do
 if [[ $lane == asset ]]; then pkg=tria-assets; else pkg=tria; fi
 label="$lane-release"
 capture "assets/$label" cargo test --locked --release -p "$pkg" --all-features --test r63_obj_line_continuation -- --nocapture --test-threads=1
 if python3 -B "$inputs/verify-r63-obj-continuation.py" "$lane" "$E/assets/$label.log" "$(cat "$E/assets/$label.exit")" --baseline "$inputs/$label-receipt.json" > "$E/assets/$label-receipt.json" 2> "$E/assets/$label-guard.stderr"; then rc=0; else rc=$?; fi
 printf '%s\n' "$rc" > "$E/assets/$label-guard.exit"; test "$rc" = 0
done
if python3 -B scripts/verify-r63-native-focused-binding.py --root "$E" --v1-map scripts/r63-v1-actual-full-binding-map.json > "$E/focused-binding.json" 2> "$E/focused-binding.stderr"; then rc=0; else rc=$?; fi
printf '%s\n' "$rc" > "$E/focused-binding.exit"
test "$rc" = 0
