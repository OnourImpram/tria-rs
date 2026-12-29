#!/usr/bin/env bash
# Genuine R90 old native GPU proof: immutable test-only source, no overlay.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official tar}"
helper="${3:?exact workflow head}"
owner=scripts/r90-gpu-specular-old
manifest=crates/tria-wgpu/Cargo.toml
mkdir -p "$proof"
proof="$(realpath "$proof")"
official="$(realpath "$official")"
[[ -f "$official" && ! -L "$official" ]]
[[ -n "${CARGO_TARGET_DIR:-}" && "$CARGO_TARGET_DIR" == "$RUNNER_TEMP/"* ]]
[[ -n "${XDG_RUNTIME_DIR:-}" && "$XDG_RUNTIME_DIR" == "$RUNNER_TEMP/"* ]]
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"

# Explicit genuine process status and tee status, even at intended failures.
capture() {
  local name="$1"; shift
  local -a status
  set +e
  "$@" 2>&1 | tee "$proof/$name.log"
  status=("${PIPESTATUS[@]}")
  set -e
  printf '%s\n' "${status[0]}" >"$proof/$name.exit"
  printf '%s\n' "${status[1]}" >"$proof/$name-tee.exit"
}
require() {
  local name="$1" wanted="$2"
  [[ "$(cat "$proof/$name.exit")" == "$wanted" &&
     "$(cat "$proof/$name-tee.exit")" == 0 ]]
}
capture owner-guard sha256sum --strict -c "$owner/owner.sha256"
require owner-guard 0
for name in owner.sha256 source-pins.json prior-r89-origin.json prior-r89-current-primary.json prior-r89-old-primary.json prior-r89-runtime-markers.txt; do
  cp "$owner/$name" "$proof/$name"
done
capture source-before python3 -B "$owner/verify-source.py" "$helper"
require source-before 0
cp "$proof/source-before.log" "$proof/source-before.json"
capture rustc rustc -vV
capture cargo cargo --version
capture host uname -a
capture package-versions dpkg-query -W -f='${binary:Package}\t${Version}\n' libvulkan1 mesa-vulkan-drivers vulkan-tools
capture icd python3 -B "$owner/select-icd.py" "$proof/icd.json"
for name in rustc cargo host package-versions icd; do require "$name" 0; done
grep -Fx 'release: 1.101.0' "$proof/rustc.log"
grep -Fx 'commit-hash: 4fe83d837d4fb63f0c49e9bf5c74ea07cb8ced25' "$proof/rustc.log"
grep -Fx $'mesa-vulkan-drivers:amd64\t25.2.8-0ubuntu0.24.04.5' "$proof/package-versions.log"
export VK_ICD_FILENAMES="$(python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["path"])' "$proof/icd.json")"
export VK_DRIVER_FILES="$VK_ICD_FILENAMES" WGPU_BACKEND=vulkan
printf 'VK_ICD_FILENAMES=%s\nVK_DRIVER_FILES=%s\nWGPU_BACKEND=%s\n' "$VK_ICD_FILENAMES" "$VK_DRIVER_FILES" "$WGPU_BACKEND" >"$proof/vulkan-env.txt"
capture vulkaninfo vulkaninfo --summary
require vulkaninfo 0
grep -F 'llvmpipe (LLVM 20.1.2, 256 bits)' "$proof/vulkaninfo.log"
grep -F 'PHYSICAL_DEVICE_TYPE_CPU' "$proof/vulkaninfo.log"
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$official" | sha256sum --strict -c -
[[ "$(wc -c < "$official")" -eq 4490394 ]]
printf 'r90-official-three-188/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r90-gpu-specular-maps/verify.py --self-test
require pure-oracle 0
grep -Fx 'R90_SPECULAR_PURE_PASS charts=19 denials=35 negative=6 actual_runtime=false' "$proof/pure-oracle.log"

# One locked dependency fetch; four isolated exact selections offline. Old
# genuinely absent API compilation must fail with sole exact missing symbols,
# but healthy legacy and independent scalar-baked reference must really run.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
mkdir -p "$proof/raw" "$proof/retained-r89"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r90_gpu_specular_maps_api --message-format=json
capture runtime env TRIA_R90_SPECULAR_MAPS_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r90_gpu_specular_maps_legacy r90_gpu_specular_maps_legacy -- --ignored --exact --show-output --test-threads=1
capture retained-r89-compile cargo check --locked --offline --manifest-path "$manifest" --test r89_gpu_clearcoat_factors_api --message-format=json
capture retained-r89-runtime env TRIA_R89_CLEARCOAT_FACTORS_EVIDENCE="$proof/retained-r89" cargo test --locked --offline --manifest-path "$manifest" --test r89_gpu_clearcoat_factors_desired r89_gpu_clearcoat_factors_desired -- --ignored --exact --show-output --test-threads=1
capture primary-guard python3 -B scripts/r90-gpu-specular-maps/verify.py --phase old --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official"
capture retained-r89-guard python3 -B scripts/r89-gpu-clearcoat-factors/verify.py --phase corrected --raw "$proof/retained-r89" --compile-log "$proof/retained-r89-compile.log" --compile-exit "$proof/retained-r89-compile.exit" --runtime-log "$proof/retained-r89-runtime.log" --runtime-exit "$proof/retained-r89-runtime.exit" --official-tar "$official" --prior "$owner/prior-r89-old-primary.json"
capture retained-cross-guard python3 -B "$owner/verify-retained.py" "$proof"
capture source-after python3 -B "$owner/verify-source.py" "$helper"

# Preserve every actual status and log, then hard-fail if any required genuine
# process or independent comparison is absent. No new desired execution.
require compile 101
for name in runtime retained-r89-compile retained-r89-runtime primary-guard retained-r89-guard retained-cross-guard source-after; do require "$name" 0; done
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
cp "$proof/primary-guard.log" "$proof/primary-receipt.json"
cp "$proof/retained-r89-guard.log" "$proof/retained-r89-receipt.json"
cp "$proof/retained-cross-guard.log" "$proof/retained-cross-receipt.json"
python3 -B - "$proof" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/"primary-receipt.json").read_bytes());r=json.loads((p/"retained-cross-receipt.json").read_bytes())
assert a["schema"]=="tria-r90-native-gpu-specular-maps-actual-v1" and a["phase"]=="old"
assert a["compile"]["exit"]==101 and a["runtime"]["exit"]==0 and a["completeRawMembers"]==264 and a["completeRawBytes"]==4325376
assert a["oldGapCharts"]==28 and a["healthyCharts"]==10 and a["oldNoCallPairs"]==71 and a["actualTypedDenials"]==0 and a["prior"] is None
assert r["schema"]=="tria-r90-retained-r89-actual-v1" and r["actualLiteral"]==270 and r["actualBytes"]==4423680 and r["actualTyped"]==57 and r["actualRuntimeMarkers"]["count"]==98
assert r["actualAdapter"]==a["adapter"]
print("R90_GPU_OLD_PROOF_PASS compile=101 runtime=0 primary_raw=264 old_gap_charts=28 healthy_charts=10 old_no_call_pairs=71 retained_r89_actual_literal=270 retained_r89_typed=57 retained_r89_markers=98 shared_cap_old_no_call=2 software_vulkan_only=true")
PY
