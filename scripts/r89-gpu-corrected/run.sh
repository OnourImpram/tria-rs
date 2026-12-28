#!/usr/bin/env bash
# Actual R89 corrected GPU lane only. No product overlay or generated source writes.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official tar}"
helper="${3:?exact workflow head}"
owner=scripts/r89-gpu-corrected
manifest=crates/tria-wgpu/Cargo.toml
mkdir -p "$proof"
proof="$(realpath "$proof")"
official="$(realpath "$official")"
[[ -f "$official" && ! -L "$official" ]]
[[ -n "${CARGO_TARGET_DIR:-}" && "$CARGO_TARGET_DIR" == "$RUNNER_TEMP/"* ]]
[[ -n "${XDG_RUNTIME_DIR:-}" && "$XDG_RUNTIME_DIR" == "$RUNNER_TEMP/"* ]]
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"

# Return every genuine exit to the archived proof rather than accidentally
# letting tee mask a failure. The actual corrected API must compile successfully.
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
for name in owner.sha256 source-pins.json prior-r88-origin.json prior-r88-receipt.json prior-r89-old-origin.json prior-r89-old-primary.json prior-r89-old-retained.json; do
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
printf 'r89-official-three-188-corrected/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r89-gpu-clearcoat-factors/verify.py --self-test
require pure-oracle 0
grep -Fx 'R89_PURE_ORACLE_PASS charts=14 negatives=14 actual_runtime=false' "$proof/pure-oracle.log"

# One locked download, then offline exact individual targets. No test source
# replacement and no broad renderer suite duplicated by this scoped lane.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
mkdir -p "$proof/raw" "$proof/retained-r88" "$proof/retained-r77"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r89_gpu_clearcoat_factors_api --message-format=json
capture runtime env TRIA_R89_CLEARCOAT_FACTORS_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r89_gpu_clearcoat_factors_desired r89_gpu_clearcoat_factors_desired -- --ignored --exact --show-output --test-threads=1
capture retained-r88 env TRIA_R88_DEPTH_RESOLVE_EVIDENCE="$proof/retained-r88" cargo test --locked --offline --manifest-path "$manifest" --test r88_gpu_depth_resolve_desired r88_actual_full4_depth_resolve_desired -- --ignored --exact --show-output --test-threads=1
capture retained-r77 env TRIA_R77_GPU_OPACITY_EVIDENCE="$proof/retained-r77" cargo test --locked --offline --manifest-path "$manifest" --test r77_gpu_opacity_map_desired r77_gpu_opacity_map_desired -- --ignored --exact --show-output --test-threads=1
capture retained-r69-shader cargo test --locked --offline --manifest-path "$manifest" --lib baked_lightmap::tests::r69_baked_shader_and_limits -- --exact --show-output --test-threads=1
capture retained-r69-runs cargo test --locked --offline --manifest-path "$manifest" --lib baked_lightmap::tests::r69_baked_contiguous_runs_preserve_record_order -- --exact --show-output --test-threads=1
capture retained-r77-shader cargo test --locked --offline --manifest-path "$manifest" --lib opacity_map::tests::r77_opacity_shader_private_binding_scope -- --exact --show-output --test-threads=1
capture retained-r89-shader cargo test --locked --offline --manifest-path "$manifest" --lib clearcoat_factors::tests::r89_clearcoat_shader_private_binding_scope -- --exact --show-output --test-threads=1
capture retained-r89-bounds cargo test --locked --offline --manifest-path "$manifest" --lib clearcoat_factors::tests::r89_clearcoat_admission_bounds -- --exact --show-output --test-threads=1
capture primary-guard python3 -B scripts/r89-gpu-clearcoat-factors/verify.py --phase corrected --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official" --prior "$owner/prior-r89-old-primary.json"
capture retained-guard python3 -B "$owner/verify-retained.py" "$proof"
capture corrected-cross-join python3 -B "$owner/verify-corrected-join.py" "$proof"
capture source-after python3 -B "$owner/verify-source.py" "$helper"

# Preserve all actual logs above even when a genuinely red fixture or any
# independent oracle/guard fails. The corrected API must compile normally.
require compile 0
for name in runtime retained-r88 retained-r77 retained-r69-shader retained-r69-runs retained-r77-shader retained-r89-shader retained-r89-bounds primary-guard retained-guard corrected-cross-join source-after; do
  require "$name" 0
done
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
cp "$proof/primary-guard.log" "$proof/primary-receipt.json"
cp "$proof/retained-guard.log" "$proof/retained-receipt.json"
cp "$proof/corrected-cross-join.log" "$proof/corrected-cross-receipt.json"
python3 -B - "$proof" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/"primary-receipt.json").read_bytes());r=json.loads((p/"retained-receipt.json").read_bytes());c=json.loads((p/"corrected-cross-receipt.json").read_bytes())
assert a["schema"]=="tria-r89-clearcoat-factors-actual-v1" and a["phase"]=="corrected"
assert a["compile"]["exit"]==a["runtime"]["exit"]==0 and a["completeRawMembers"]==270 and a["completeRawBytes"]==4423680
assert a["intendedOldChartGaps"]==22 and a["healthyWholeCharts"]==6 and a["typedActualDenials"]==57 and a["noCallDenialPairs"]==0
assert r["r88"]["literalHistorical"]==155 and r["r88"]["bytes"]==35903732 and r["r77"]["literalGeometryMembers"]==234 and r["r77"]["typedDenials"]==35 and len(r["privateNamedTests"])==3
assert a["adapter"]==r["r77"]["actualAdapter"] and c["oldPrimaryLiteral"]==204 and c["newActualPrimary"]==66 and c["r88LiteralHistorical"]==155 and c["r77LiteralR89Old"]==234 and len(c["newPrivateNamed"])==2
print("R89_GPU_CORRECTED_PROOF_PASS compile=0 runtime=0 primary_raw=270 prior_primary_raw_exact=204 newly_actual_raw=66 typed_mapped_denials=57 r88_actual_literal_historical=155 r77_actual_literal_r89_old=234 r77_typed=35 retained_private=3 new_private=2 software_vulkan_only=true")
PY
