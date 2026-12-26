#!/usr/bin/env bash
# Exact native R66 host lane: immutable current full outputs, qualified R65 views, all new owner guards.
set -euo pipefail
ROOT=$(realpath -m "${1:?absolute evidence path}")
E="$ROOT/prior-r65"
T="$ROOT/r66-targets"
S="$ROOT/r66-ply-slices"
H="$PWD/scripts/r66-native-helper"
mkdir -p "$ROOT"
test ! -e "$E" && test ! -e "$T" && test ! -e "$S"
mkdir -p "$E" "$E/targets" "$E/r56-cpu-raw" "$E/r57-cpu-raw" "$E/r59-raw-point" "$E/r61-morph-bake/raw-debug" "$E/r61-morph-bake/raw-release" "$E/r61-hdr-debug-raw" "$E/r61-hdr-release-raw" "$E/r62-merge/raw-debug" "$E/r62-merge/raw-release"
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
# R66 actual outputs live outside the retained prior guard root so every old
# exit glob/inventory and raw path remains unchanged.
capture_root() {
  local label=$1; shift
  local rc
  if "$@" >"$ROOT/$label.log" 2>&1; then rc=0; else rc=$?; fi
  printf '%s\n' "$rc" >"$ROOT/$label.exit"
  if ((rc != 0)); then tail -60 "$ROOT/$label.log" >&2; return "$rc"; fi
}
receipt_root() {
  local label=$1; shift
  local rc
  if "$@" >"$ROOT/$label.json" 2>"$ROOT/$label.stderr"; then rc=0; else rc=$?; fi
  printf '%s\n' "$rc" >"$ROOT/$label.exit"
  if ((rc != 0)); then cat "$ROOT/$label.stderr" >&2; return "$rc"; fi
}
capture_root r66-actual env TRIA_R56_CPU_EVIDENCE="$E/r56-cpu-raw" TRIA_R57_CPU_EVIDENCE="$E/r57-cpu-raw" TRIA_R61_MORPH_BAKE_DIR="$E/r61-morph-bake/raw-debug" TRIA_R61_HDR_SUBVIEW_EVIDENCE="$E/r61-hdr-debug-raw" TRIA_R62_COMPATIBLE_MERGE_DIR="$E/r62-merge/raw-debug" cargo test --locked --workspace --all-features -- --nocapture --test-threads=1
capture_root r66-debug-inventory python3 -B scripts/verify-r66-native-full.py "$ROOT/r66-actual.log" "$ROOT/r66-actual.exit" --profile debug-full --extract "$T" --ply-slices "$S" --prior-view "$E/r65-actual.log" --prior-exit "$E/r65-actual.exit" --receipt "$ROOT/r66-debug-inventory.json" --r63-guard scripts/verify-r63-native-full.py --r65-guard scripts/verify-r65-native-full.py --ply-guard "$H/ply/verify-r66-ply-face-colors.py"
# r65-actual.log is explicitly a qualified R65 view of current R66 actual, not historical execution.
capture r65-debug-inventory python3 -B scripts/verify-r65-native-full.py "$E/r65-actual.log" "$E/r65-actual.exit" --profile debug-full --extract "$E/targets" --prior-view "$E/r64-actual.log" --receipt "$E/r65-debug-inventory-receipt.json" --r63-guard scripts/verify-r63-native-full.py --r64-guard scripts/verify-r64-native-full.py
cp "$E/r65-actual.exit" "$E/r64-actual.exit"
# r64-actual.log is an explicitly derived R64 view; original is r65-actual.log.
capture r64-debug-inventory python3 -B scripts/verify-r64-native-full.py "$E/r64-actual.log" "$E/r64-actual.exit" --profile debug-full --extract "$E/targets" --prior-view "$E/actual.log" --receipt "$E/r64-debug-inventory-receipt.json" --r63-guard scripts/verify-r63-native-full.py
cp "$E/r64-actual.exit" "$E/actual.exit"
# actual.log below is explicitly an R63 derived view; r64-actual.log stays immutable.
capture r63-debug-inventory python3 -B scripts/verify-r63-native-full.py "$E/actual.log" "$E/actual.exit" --profile debug-full --extract "$E/targets" --prior-view "$E/r62-debug-derived-view.log" --receipt "$E/r63-debug-inventory-receipt.json"
receipt guard python3 scripts/verify-r62-native-combined.py "$E/r62-debug-derived-view.log" "$E/actual.exit" --profile debug-full --target-map scripts/r62-native-target-map.json --extract "$E/targets" --cpu-raw-root "$E"
capture_root r66-release-six env TRIA_R61_MORPH_BAKE_DIR="$E/r61-morph-bake/raw-release" TRIA_R61_HDR_SUBVIEW_EVIDENCE="$E/r61-hdr-release-raw" TRIA_R62_COMPATIBLE_MERGE_DIR="$E/r62-merge/raw-release" cargo test --locked --release --all-features -p tria-animation -p tria-camera -p tria-geometry -p tria-physics -p tria-render -p tria-scene -- --nocapture --test-threads=1
capture_root r66-release-inventory python3 -B scripts/verify-r66-native-full.py "$ROOT/r66-release-six.log" "$ROOT/r66-release-six.exit" --profile release-six --extract "$T" --ply-slices "$S" --prior-view "$E/r65-release-six.log" --prior-exit "$E/r65-release-six.exit" --receipt "$ROOT/r66-release-inventory.json" --r63-guard scripts/verify-r63-native-full.py --r65-guard scripts/verify-r65-native-full.py --ply-guard "$H/ply/verify-r66-ply-face-colors.py"
# r65-release-six.log is likewise a qualified R65 view of current actual.
capture r65-release-inventory python3 -B scripts/verify-r65-native-full.py "$E/r65-release-six.log" "$E/r65-release-six.exit" --profile release-six --extract "$E/targets" --prior-view "$E/r64-release-six.log" --receipt "$E/r65-release-inventory-receipt.json" --r63-guard scripts/verify-r63-native-full.py --r64-guard scripts/verify-r64-native-full.py
cp "$E/r65-release-six.exit" "$E/r64-release-six.exit"
# r64-release-six.log is explicitly derived; original is r65-release-six.log.
capture r64-release-inventory python3 -B scripts/verify-r64-native-full.py "$E/r64-release-six.log" "$E/r64-release-six.exit" --profile release-six --extract "$E/targets" --prior-view "$E/release-six.log" --receipt "$E/r64-release-inventory-receipt.json" --r63-guard scripts/verify-r63-native-full.py
cp "$E/r64-release-six.exit" "$E/release-six.exit"
# release-six.log is the R63 derived view, not the original R64 runtime.
capture r63-release-inventory python3 -B scripts/verify-r63-native-full.py "$E/release-six.log" "$E/release-six.exit" --profile release-six --extract "$E/targets" --prior-view "$E/r62-release-derived-view.log" --receipt "$E/r63-release-inventory-receipt.json"
receipt release-six-guard python3 scripts/verify-r62-native-combined.py "$E/r62-release-derived-view.log" "$E/release-six.exit" --profile release-six --target-map scripts/r62-native-target-map.json --extract "$E/targets"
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
tar -xzf "$REF/three.tgz" -C "$REF" package/build/three.module.js package/build/three.core.js package/package.json package/examples/jsm/utils/BufferGeometryUtils.js package/examples/jsm/loaders/OBJLoader.js package/examples/jsm/loaders/STLLoader.js package/examples/jsm/loaders/MTLLoader.js package/examples/jsm/loaders/PLYLoader.js package/LICENSE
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

# Bind exact extracted full profile targets; no duplicate focused morph/HDR runtime.
for mode in debug release; do
  if [[ $mode == release ]]; then whole="$E/release-six"; else whole="$E/actual"; fi
  for lane in geometry render; do
    for phase in legacy desired; do
      cp "$E/targets/$mode-r61-morph-$lane-$phase.log" "$E/r61-morph-bake/$lane-$phase-$mode.log"
      cp "$whole.exit" "$E/r61-morph-bake/$lane-$phase-$mode.exit"
    done
  done
  capture "$mode-r61-hdr-guard" python3 scripts/verify-r61-hdr-offaxis-subview.py --backend cpu --phase corrected --log "$E/targets/$mode-r61-hdr-cpu.log" --exit "$whole.exit" --raw "$E/r61-hdr-$mode-raw" --receipt "$E/$mode-r61-hdr-primary.json"
  capture "$mode-r61-hdr-parity" python3 scripts/verify-r61-hdr-old-new-parity.py --baseline scripts/r61-hdr-offaxis-baseline-raw-map.json --corrected "$E/$mode-r61-hdr-primary.json" --backend cpu --receipt "$E/$mode-r61-hdr-parity-receipt.json"
  for phase in legacy desired; do
    capture "$mode-r61-three-$phase" node scripts/r61-official-r188.mjs "$REF/package/build/three.module.js" "$E/r61-morph-bake/geometry-$phase-$mode.log" "$E/r61-morph-bake/official-$phase-$mode.json"
  done
done
capture r61-morph-bake-guard python3 scripts/verify-r61-morph-bake.py --mode corrected --dir "$E/r61-morph-bake" --out "$E/r61-morph-bake/guard.json"
capture release-r61-obj-asset cargo test --locked --release -p tria-assets --all-features --test r61_obj_points -- --nocapture --test-threads=1
capture release-r61-obj-facade cargo test --locked --release -p tria --all-features --test r61_obj_points -- --nocapture --test-threads=1
capture release-r58-obj-asset cargo test --locked --release -p tria-assets --all-features --test r58_obj_lines -- --nocapture --test-threads=1
capture release-r58-obj-facade cargo test --locked --release -p tria --all-features --test r58_obj_lines -- --nocapture --test-threads=1
receipt r61-obj-guard python3 scripts/verify-r61-obj-points-corrected.py --guard scripts/verify-r61-obj-points.py --full-log "$E/actual.log" --full-exit "$E/actual.exit" --asset-release-log "$E/release-r61-obj-asset.log" --asset-release-exit "$E/release-r61-obj-asset.exit" --facade-release-log "$E/release-r61-obj-facade.log" --facade-release-exit "$E/release-r61-obj-facade.exit" --asset-legacy-release-log "$E/release-r58-obj-asset.log" --asset-legacy-release-exit "$E/release-r58-obj-asset.exit" --facade-legacy-release-log "$E/release-r58-obj-facade.log" --facade-legacy-release-exit "$E/release-r58-obj-facade.exit"
receipt r61-prior-raw-bind python3 scripts/verify-r61-native-prior-raw.py --root "$E" --r60-map scripts/r61-r60-native-retained-raw-map.json --morph-map scripts/r61-morph-bake-baseline-verified.json

# R62 compatible merge: bind exact full target blocks and full raw CPU data, no duplicate runtime.
for mode in debug release; do
  if [[ $mode == release ]]; then whole="$E/release-six"; else whole="$E/actual"; fi
  for lane in geometry render; do
    for phase in legacy desired; do
      cp "$E/targets/$mode-r62-merge-$lane-$phase.log" "$E/r62-merge/$lane-$phase-$mode.log"
      cp "$whole.exit" "$E/r62-merge/$lane-$phase-$mode.exit"
    done
  done
  for phase in legacy desired; do
    capture "$mode-r62-three-$phase" node scripts/r62-official-r188.mjs "$REF/package/build/three.module.js" "$REF/package/examples/jsm/utils/BufferGeometryUtils.js" "$E/r62-merge/geometry-$phase-$mode.log" "$E/r62-merge/official-$phase-$mode.json"
  done
  capture "$mode-r62-nearest" bash scripts/run-r62-nearest-mip-corrected.sh "$mode" "$E/render-r62/$mode"
done
capture r62-merge-guard python3 -B scripts/verify-r62-compatible-merge.py --mode corrected --dir "$E/r62-merge" --out "$E/r62-merge/guard.json"
capture r62-obj-corrected bash scripts/run-r62-obj-writer-corrected.sh "$E/assets-r62" scripts/verify-r62-obj-writer.py scripts/r62-obj-baseline-receipts
receipt r62-old-new-bind python3 -B scripts/verify-r62-native-old-new.py --root "$E" --prior-map scripts/r62-r61-native-retained-raw-map.json --merge-map scripts/r62-merge-baseline-verified.json

# R63 owner gates, with actual full target blocks retained unmodified.
mkdir -p "$E/geometry-r63" "$E/assets-r63"
for mode in debug release; do
  if [[ $mode == release ]]; then flags=(--release); whole="$E/release-six"; else flags=(); whole="$E/actual"; fi
  # Closest-surface has no raw buffers, so use the complete actual full blocks.
  for phase in legacy desired; do
    cp "$E/targets/$mode-r63-closest-$phase.log" "$E/geometry-r63/$phase-$mode.log"
    cp "$whole.exit" "$E/geometry-r63/$phase-$mode.exit"
    capture "$mode-r63-three-$phase" node scripts/r63-official-r188.mjs "$REF/package/build/three.module.js" "$phase" "$E/geometry-r63/$phase-$mode.log" "$E/geometry-r63/official-$phase-$mode.json"
    cp "$E/$mode-r63-three-$phase.exit" "$E/geometry-r63/official-$phase-$mode.exit"
    printf '%s  %s\n' 50176ab5a0ee9cfb5f82b512552c3fe9cf27fa09fba916d0562740cb9d936708 "$E/geometry-r63/official-$phase-$mode.json" | sha256sum -c -
  done
  capture "$mode-r63-rational-guard" python3 -B scripts/verify-r63-closest-surface-rational.py --log "$E/targets/$mode-r63-closest-rational.log" --exit "$whole.exit" --out "$E/geometry-r63/rational-$mode-receipt.json"

  # Both frozen lightmap fixtures use the same raw environment/name inventory.
  # Separate focused raw captures avoid overwriting the desired arm with legacy.
  # Their runtime markers are matched exactly to the full target blocks; the
  # private transform unit is already proven in the full library group.
  out="$E/render-r63/$mode"; mkdir -p "$out/legacy-raw" "$out/desired-raw"
  for phase in legacy desired; do
    if [[ $phase == legacy ]]; then selector=r63_legacy_baked_lightmap_gap; else selector=r63_desired_baked_lightmap_profile; fi
    capture "render-r63/$mode/$phase" env TRIA_R63_LIGHTMAP_EVIDENCE="$out/$phase-raw" cargo test --locked "${flags[@]}" -p tria-render --test "r63_cpu_baked_lightmap_$phase" "$selector" -- --exact --nocapture --test-threads=1
    capture "render-r63/$mode/$phase-guard" python3 -B scripts/verify-r63-cpu-baked-lightmap.py --phase "$phase" --log "$out/$phase.log" --exit "$out/$phase.exit" --raw "$out/$phase-raw" --receipt "$out/$phase-receipt.json"
  done
  capture "render-r63/$mode/parity" python3 -B scripts/verify-r63-lightmap-old-new-parity.py --baseline scripts/r63-lightmap-baseline-raw-map.json --legacy "$out/legacy-raw" --desired "$out/desired-raw" --legacy-receipt "$out/legacy-receipt.json" --desired-receipt "$out/desired-receipt.json" --receipt "$out/parity-receipt.json"
done
capture r63-geometry-guard python3 -B scripts/verify-r63-closest-surface.py --mode corrected --dir "$E/geometry-r63" --fixture crates/tria-geometry/tests/r63_closest_surface.rs --out "$E/geometry-r63/guard.json"

# The debug asset/facade tests are already in the actual workspace run.
# Release-six does not include these packages, so run only the two missing
# release targets, retaining the exact owner guard and original V2 receipts.
inputs="$PWD/scripts/r63-obj-baseline-receipts"
capture r63-obj-old-inputs bash -c 'cd "$1"; sha256sum -c OLD_SHA256SUMS' _ "$inputs"
capture r63-obj-official node scripts/r63-official-r188-obj-continuation.mjs "$REF/package"
for lane in asset facade; do
  if [[ $lane == asset ]]; then pkg=tria-assets; else pkg=tria; fi
  cp "$E/targets/debug-r63-obj-$lane.log" "$E/assets-r63/$lane-debug.log"
  cp "$E/actual.exit" "$E/assets-r63/$lane-debug.exit"
  capture "assets-r63/$lane-release" cargo test --locked --release -p "$pkg" --all-features --test r63_obj_line_continuation -- --nocapture --test-threads=1
  for mode in debug release; do
    label="$lane-$mode"
    receipt "assets-r63/$label-receipt" python3 -B "$inputs/verify-r63-obj-continuation.py" "$lane" "$E/assets-r63/$label.log" "$(cat "$E/assets-r63/$label.exit")" --baseline "$inputs/$label-receipt.json"
  done
done
receipt r63-joined-guard python3 -B scripts/verify-r63-native-joined.py --root "$E"

# R64 new exact owner guards. The original R63 guard set and all retained
# raw comparisons above have already succeeded on the labeled prior views.
# World clip raw file names overlap between desired and legacy, so owner
# focused captures are genuinely required in separate folders.
capture r64-world-clip-corrected bash scripts/r64-world-clip-helper/run-r64-world-clip-corrected.sh "$E/render-r64" scripts/r64-world-clip-helper

mkdir -p "$E/physics-r64"
for mode in debug release; do
  if [[ "$mode" == release ]]; then whole="$E/r64-release-six"; else whole="$E/r64-actual"; fi
  for phase in legacy desired; do
    cp "$E/targets/$mode-r64-primitive-overlap-$phase.log" "$E/physics-r64/$phase-$mode.log"
    cp "$whole.exit" "$E/physics-r64/$phase-$mode.exit"
  done
  capture "r64-physics-wide-$mode-guard" python3 -B scripts/r64-physics-helper/verify-r64-primitive-overlap-wide-exact.py --log "$E/targets/$mode-r64-primitive-overlap-wide.log" --exit "$whole.exit" --out "$E/physics-r64/wide-$mode-receipt.json"
done
capture r64-physics-guard python3 -B scripts/r64-physics-helper/verify-r64-primitive-overlap.py --mode corrected --dir "$E/physics-r64" --fixture crates/tria-physics/tests/r64_primitive_overlap.rs --out "$E/physics-r64/guard.json"

# Both full profiles already ran geometry; debug-full also ran tria.
# Only the missing facade release target needs a focused execution.
mkdir -p "$E/assets-r64"
inputs="$PWD/scripts/r64-stl-baseline-receipts"
capture r64-stl-old-inputs bash -c 'cd "$1"; sha256sum -c OLD_SHA256SUMS' _ "$inputs"
capture r64-stl-official node scripts/r64-official-r188-stl-facet-colors.mjs "$REF/package" "$REF/three.tgz"
printf '%s  %s\n' 0010b9fe64a1166883ec0b9b90d52f3daa21f283aff13254851ee364b46d5c94 "$E/r64-stl-official.log" | sha256sum -c -
for lane in geometry facade; do
  cp "$E/targets/debug-r64-stl-$lane.log" "$E/assets-r64/$lane-debug.log"
  cp "$E/r64-actual.exit" "$E/assets-r64/$lane-debug.exit"
  if [[ "$lane" == geometry ]]; then
    cp "$E/targets/release-r64-stl-geometry.log" "$E/assets-r64/geometry-release.log"
    cp "$E/r64-release-six.exit" "$E/assets-r64/geometry-release.exit"
  else
    capture "assets-r64/facade-release" cargo test --locked --release -p tria --all-features --test r64_stl_facet_colors -- --nocapture --test-threads=1
  fi
  for mode in debug release; do
    label="$lane-$mode"
    receipt "assets-r64/$label-receipt" python3 -B "$inputs/verify-r64-stl-facet-colors.py" "$lane" "$E/assets-r64/$label.log" "$(cat "$E/assets-r64/$label.exit")" --baseline "$inputs/$label-receipt.json"
  done
done

# CPU focused debug raw old/new SSAO evidence is bound to both actual full
# group marker inventories. Release-six itself executed the two tests with
# their full in-process invariants; no external release raw-file equality claim.
capture r64-ssao-cpu-corrected bash scripts/r64-ssao-helper/run-r64-ssao-corrected.sh cpu "$E/r64-ssao-cpu" scripts/r64-ssao-helper

receipt r64-joined-guard python3 -B scripts/verify-r64-native-joined.py --root "$E"

# R65 assets: debug from actual full blocks, only release targets missing from
# release-six are executed separately. Genuine official reference uses the same
# one pinned r188 package already obtained and verified above.
capture r65-mtl-official node scripts/r65-official-r188-mtl-emissive-map.mjs "$REF/package" "$REF/three.tgz"
capture r65-mtl-corrected bash scripts/run-r65-mtl-emissive-corrected.sh "$E/assets-r65" scripts/r65-mtl-baseline-receipts "$E/targets/debug-r65-mtl-asset.log" "$E/targets/debug-r65-mtl-facade.log" "$E/targets/debug-r65-prior-r56-mtl-asset.log" "$E/targets/debug-r65-prior-r56-mtl-facade.log" "$E/r65-actual.exit" "$E/r65-mtl-official.log"

# R65 physics uses complete original actual debug and release-six target
# blocks; no duplicate runtime.
mkdir -p "$E/physics-r65"
for mode in debug release; do
  if [[ "$mode" == release ]]; then whole="$E/r65-release-six"; else whole="$E/r65-actual"; fi
  for phase in legacy desired; do
    cp "$E/targets/$mode-r65-ray-$phase.log" "$E/physics-r65/$phase-$mode.log"
    cp "$whole.exit" "$E/physics-r65/$phase-$mode.exit"
  done
done
capture r65-physics-guard python3 -B scripts/r65-physics-helper/verify-r65-ordered-raycast.py --mode corrected --dir "$E/physics-r65" --fixture crates/tria-physics/tests/r65_ordered_raycast_desired.rs --out "$E/physics-r65/guard.json"
receipt r65-joined-guard python3 -B scripts/verify-r65-native-joined.py --root "$E"

# R66 native owner scopes. Both full profiles are already executed;
# clip uses exact full blocks, PLY reuses six package-qualified blocks,
# only LUT needs separate legacy/desired raw runs because names collide.
capture_root r66-lut-corrected bash "$H/lut/run-r66-display-lut-corrected.sh" "$ROOT/lut" "$H/lut"
capture_root r66-clip-corrected bash "$H/clip/run-r66-clip-retime-corrected.sh" "$ROOT/clip" "$H/clip" "$T" "$ROOT/r66-actual.log" "$ROOT/r66-actual.exit" "$ROOT/r66-release-six.log" "$ROOT/r66-release-six.exit"
capture_root r66-ply-corrected bash "$H/ply/run-r66-ply-face-colors-corrected.sh" "$ROOT/ply" "$H/ply" "$REF" "$S"
receipt_root r66-joined-guard python3 -B scripts/verify-r66-native-joined.py --root "$ROOT"
