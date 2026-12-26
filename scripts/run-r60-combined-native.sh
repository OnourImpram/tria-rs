#!/usr/bin/env bash
# Exact native R60 host lane. Run only after fail-closed product/source pin.
set -euo pipefail
E=$(realpath -m "${1:?absolute evidence path}")
mkdir -p "$E" "$E/targets" "$E/r56-cpu-raw" "$E/r57-cpu-raw" "$E/r59-raw-point"
capture() {
  local label=$1; shift
  local rc
  if "$@" >"$E/$label.log" 2>&1; then rc=0; else rc=$?; fi
  printf '%s\n' "$rc" >"$E/$label.exit"
  if ((rc != 0)); then tail -60 "$E/$label.log" >&2; return "$rc"; fi
}
receipt() {
  local label=$1; shift
  local rc
  if "$@" >"$E/$label.json" 2>"$E/$label.stderr"; then rc=0; else rc=$?; fi
  printf '%s\n' "$rc" >"$E/$label.exit"
  if ((rc != 0)); then cat "$E/$label.stderr" >&2; return "$rc"; fi
}
capture actual env TRIA_R56_CPU_EVIDENCE="$E/r56-cpu-raw" TRIA_R57_CPU_EVIDENCE="$E/r57-cpu-raw" cargo test --locked --workspace --all-features -- --nocapture --test-threads=1
receipt guard python3 scripts/verify-r60-native-combined.py "$E/actual.log" "$E/actual.exit" --profile debug-full --target-map scripts/r60-native-target-map.json --extract "$E/targets" --cpu-raw-root "$E"
capture release-six cargo test --locked --release --all-features -p tria-animation -p tria-camera -p tria-geometry -p tria-physics -p tria-render -p tria-scene -- --nocapture --test-threads=1
receipt release-six-guard python3 scripts/verify-r60-native-combined.py "$E/release-six.log" "$E/release-six.exit" --profile release-six --target-map scripts/r60-native-target-map.json --extract "$E/targets"
capture r59-raw-point env TRIA_R59_RAW_DIR="$E/r59-raw-point" cargo test --locked -p tria-render --test r59_raw_point_picking_legacy -- --nocapture --test-threads=1
capture r59-raw-point-guard python3 scripts/verify-r59-raw-point-corrected.py "$E/r59-raw-point.log" "$E/r59-raw-point.exit" "$E/r59-raw-point" "$E/r59-raw-point-receipt.json"
for mode in debug release; do
  flags=()
  if [[ $mode == release ]]; then flags=(--release); full_exit="$E/release-six.exit"; else full_exit="$E/actual.exit"; fi
  normal_raw="$E/$mode-r60-normal-raw"; mkdir "$normal_raw"
  capture "$mode-r60-normal-focus" env TRIA_R60_NORMAL_DIR="$normal_raw" cargo test --locked "${flags[@]}" -p tria-render --test r60_base_normals -- --nocapture --test-threads=1
  receipt "$mode-r60-normal-raw-guard" python3 scripts/verify-r60-base-normal-raw.py "$E/$mode-r60-normal-focus.log" "$E/$mode-r60-normal-focus.exit" "$normal_raw"
  receipt "$mode-r60-normal-focus-bind" python3 scripts/verify-r60-native-focused.py --full "$E/targets/$mode-normal-render-desired.log" --focus "$E/$mode-r60-normal-focus.log" --counts 1 --filtered 0
  ray_raw="$E/$mode-r60-ray-raw"; mkdir "$ray_raw"
  capture "$mode-r60-ray-legacy-focus" env TRIA_R60_RAW_RAY_EVIDENCE="$ray_raw" cargo test --locked "${flags[@]}" -p tria-render --test r60_raw_world_radius_legacy -- --nocapture --test-threads=1
  capture "$mode-r60-ray-legacy-guard" python3 scripts/verify-r60-raw-world-radius-legacy.py "$E/$mode-r60-ray-legacy-focus.log" "$E/$mode-r60-ray-legacy-focus.exit" "$ray_raw" "$E/$mode-r60-ray-legacy-receipt.json"
  printf "%s  %s\n" c84443b314c000c465aa55df965f8e343442740c0dccc29781d5472807ba2ce6 "$ray_raw/raw-radius-gap.rgba" 2b4d7f624e201da2cf47fee3f793d2b072d90514c47a15023d8608a39051013a "$ray_raw/raw-radius-gap.depth-f32le" | sha256sum -c -
  receipt "$mode-r60-ray-legacy-bind" python3 scripts/verify-r60-native-focused.py --full "$E/targets/$mode-raw-ray-legacy.log" --focus "$E/$mode-r60-ray-legacy-focus.log" --counts 2 --filtered 0
  # Whole command RC0 plus the exact extracted complete target summary.
  capture "$mode-r60-ray-desired-guard" python3 scripts/verify-r60-raw-world-radius-corrected.py --log "$E/targets/$mode-raw-ray-desired.log" --exit "$full_exit" --receipt "$E/$mode-r60-ray-desired-receipt.json"
done
# Genuine official reference fetched once and SHA checked before comparisons.
REF="$RUNNER_TEMP/three-r188"; mkdir -p "$REF"
curl --fail --silent --show-error --location 'https://registry.npmjs.org/three/-/three-0.188.0.tgz' -o "$REF/three.tgz"
test "$(wc -c < "$REF/three.tgz")" -eq 4490394
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$REF/three.tgz" | sha256sum -c -
tar -xzf "$REF/three.tgz" -C "$REF" package/build/three.module.js package/build/three.core.js package/package.json
for mode in debug release; do
  receipt "$mode-r59-three-r188" node scripts/verify-r59-corner-r188.mjs "$REF/three.tgz" "$REF/package/build/three.module.js" "$E/targets/$mode-r59-geometry-desired.log"
  receipt "$mode-r60-three-r188" node scripts/verify-r60-base-normals-r188.mjs "$REF/three.tgz" "$REF/package/build/three.module.js" "$E/targets/$mode-normal-geometry-desired.log"
done
# Exact old R59/R34 asset release controls and R60 importer witnesses.
for test in r59_instanced_node_weights r34_instanced_shared_morph; do
  capture "release-$test" cargo test --locked --release -p tria --all-features --test "$test" -- --nocapture --test-threads=1
done
receipt release-r59-asset-guard python3 scripts/verify-r59-instanced-node-weights.py corrected "$E/release-r59_instanced_node_weights.log" "$E/release-r59_instanced_node_weights.exit"
grep -Eq '^test result: ok\. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in ' "$E/release-r34_instanced_shared_morph.log"
for mode in debug release; do
  flags=()
  if [[ $mode == release ]]; then flags=(--release); fi
  capture "$mode-khr-tiny" cargo test --locked "${flags[@]}" -p tria-assets --all-features --test r60_khr_meshopt_rc -- --nocapture --test-threads=1 --skip r60_official_
  capture "$mode-khr-official" cargo test --locked "${flags[@]}" -p tria-assets --all-features --test r60_khr_meshopt_rc r60_official_ -- --nocapture --test-threads=1
  receipt "$mode-khr-tiny-guard" python3 scripts/r60-khr-meshopt-guard.py tiny "$E/$mode-khr-tiny.log" "$(cat "$E/$mode-khr-tiny.exit")"
  receipt "$mode-khr-official-guard" python3 scripts/r60-khr-meshopt-guard.py official "$E/$mode-khr-official.log" "$(cat "$E/$mode-khr-official.exit")"
  python3 - "$E/$mode-khr-tiny-guard.json" "$E/$mode-khr-official-guard.json" <<'PY_KHR'
import json,sys
for path,n in zip(sys.argv[1:],(16,2)):
    receipt=json.load(open(path))
    assert receipt["classification"]=="confirmed_no_gap" and receipt["passed"]==n and receipt["failed"]==0 and receipt["exit"]==0
PY_KHR
  receipt "$mode-khr-full-bind" python3 scripts/verify-r60-native-focused.py --full "$E/targets/debug-khr-meshopt-rc.log" --focus "$E/$mode-khr-tiny.log" "$E/$mode-khr-official.log" --counts 16 2 --filtered 2 16
done
capture release-khr-admission cargo test --locked --release -p tria-assets --all-features --test r60_khr_meshopt_rc_admission -- --nocapture --test-threads=1
receipt release-khr-admission-bind python3 scripts/verify-r60-native-focused.py --full "$E/targets/debug-khr-meshopt-admission.log" --focus "$E/release-khr-admission.log" --counts 6 --filtered 0
capture release-khr-facade cargo test --locked --release -p tria --all-features --test r60_khr_meshopt_rc -- --nocapture --test-threads=1
receipt debug-khr-facade-guard python3 scripts/verify-r60-native-focused.py --full "$E/targets/debug-khr-meshopt-facade.log" --facade
receipt release-khr-facade-guard python3 scripts/verify-r60-native-focused.py --full "$E/release-khr-facade.log" --facade
receipt release-khr-facade-bind python3 scripts/verify-r60-native-focused.py --full "$E/targets/debug-khr-meshopt-facade.log" --focus "$E/release-khr-facade.log" --counts 1 --filtered 0
(cd "$E/r56-cpu-raw" && sha256sum *.rgba) > "$E/r56-cpu-raw.sha256"
(cd "$E/r57-cpu-raw" && sha256sum *.rgba) > "$E/r57-cpu-raw.sha256"
