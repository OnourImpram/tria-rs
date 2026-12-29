#!/usr/bin/env bash
# Genuine R94 corrected native sheen maps; archived old actual only and actual current R93 adjacent.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official tar}"
helper="${3:?exact workflow head}"
owner=scripts/r94-gpu-sheen-maps-corrected
manifest=crates/tria-wgpu/Cargo.toml
mkdir -p "$proof"
proof="$(realpath "$proof")"
official="$(realpath "$official")"
[[ -f "$official" && ! -L "$official" ]]
[[ -n "${CARGO_TARGET_DIR:-}" && "$CARGO_TARGET_DIR" == "$RUNNER_TEMP/"* ]]
[[ -n "${XDG_RUNTIME_DIR:-}" && "$XDG_RUNTIME_DIR" == "$RUNNER_TEMP/"* ]]
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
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
  [[ "$(cat "$proof/$name.exit")" == "$wanted" && "$(cat "$proof/$name-tee.exit")" == 0 ]]
}
capture owner-guard sha256sum --strict -c "$owner/owner.sha256"
require owner-guard 0
for name in owner.sha256 source-pins.json prior-origin.json r93-prior-independent.gzip64 r93-old-primary.gzip64 r94-old-origin.json r94-old-primary.json r94-old-r93-current.json r94-old-retained.json r94-old-source.json r94-old-independent.gzip64 r94-old-v1-v2-carryforward.json; do
  cp "$owner/$name" "$proof/$name"
done
capture source-before python3 -B "$owner/verify-source.py" "$helper"
require source-before 0
cp "$proof/source-before.log" "$proof/source-before.json"
capture archived-prior python3 -B "$owner/verify-retained.py" --owner "$owner" --proof "$proof" --prepare
require archived-prior 0
capture archived-old python3 -B "$owner/verify-old-and-current.py" --owner "$owner"
require archived-old 0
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
capture official-inner python3 -B - "$official" "$owner/r94-old-origin.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
tar=Path(sys.argv[1]).read_bytes();p=json.loads(Path(sys.argv[2]).read_bytes())["official"]
assert (p["priorRun"],p["priorProducerJob"],p["priorArtifact"],p["priorConclusion"])==(52535583091,162539901274,18150591956,"success")
assert p["currentSharedArtifact"]=="r94-official-three-188-corrected" and p["currentSharedProducer"]=="r188-shared-source"
assert p["priorInner"]=={"bytes":len(tar),"sha256":hashlib.sha256(tar).hexdigest()}=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
print("R94_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394 historical_v1_original_exact=true")
PY
require official-inner 0
grep -Fx 'R94_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394 historical_v1_original_exact=true' "$proof/official-inner.log"
printf 'r94-official-three-188-corrected/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r94-gpu-sheen-maps/verify.py --self-test
require pure-oracle 0
grep -Fx 'R94_SHEEN_PURE_PASS charts=24 denials=45+Tier1 raw_old=354 raw_desired=472 markers=159/161 negative=8 actual_runtime=false' "$proof/pure-oracle.log"
# One locked dependency fetch and seven exact offline selectors. No old runtime
# repeats. Corrected R94 desired and R93 retained desired run once each.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
mkdir -p "$proof/raw" "$proof/retained-r93"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r94_gpu_sheen_maps_api --message-format=json
capture runtime env TRIA_R94_SHEEN_MAPS_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r94_gpu_sheen_maps_desired r94_gpu_sheen_maps_desired -- --ignored --exact --show-output --test-threads=1
capture r93-compile cargo check --locked --offline --manifest-path "$manifest" --test r93_gpu_ibl_occlusion_api --message-format=json
capture r93-runtime env TRIA_R93_IBL_OCCLUSION_EVIDENCE="$proof/retained-r93" cargo test --locked --offline --manifest-path "$manifest" --test r93_gpu_ibl_occlusion_desired r93_gpu_ibl_occlusion_desired -- --ignored --exact --show-output --test-threads=1
capture r93-private cargo test --locked --offline --manifest-path "$manifest" --lib ibl_occlusion::tests::r93_ibl_occlusion_private_binding_endpoints_selection -- --exact --show-output --test-threads=1
capture private-shader cargo test --locked --offline --manifest-path "$manifest" --lib sheen_maps::tests::r94_sheen_shader_private_binding_scope -- --exact --show-output --test-threads=1
capture private-admission cargo test --locked --offline --manifest-path "$manifest" --lib sheen_maps::tests::r94_sheen_admission_limits_and_uv -- --exact --show-output --test-threads=1
capture primary-guard python3 -B scripts/r94-gpu-sheen-maps/verify.py --phase corrected \
  --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" \
  --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official" --prior "$owner/r94-old-primary.json"
cp "$proof/primary-guard.log" "$proof/primary-receipt.json"
capture r93-guard python3 -B scripts/r93-gpu-ibl-occlusion/verify.py --phase corrected \
  --raw "$proof/retained-r93" --compile-log "$proof/r93-compile.log" --compile-exit "$proof/r93-compile.exit" \
  --runtime-log "$proof/r93-runtime.log" --runtime-exit "$proof/r93-runtime.exit" --official-tar "$official" --prior "$proof/r93-old-primary.json" --output "$proof/r93-current-receipt.json"
capture retained-guard python3 -B "$owner/verify-retained.py" --owner "$owner" --proof "$proof"
cp "$proof/retained-guard.log" "$proof/retained-receipt.json"
capture current-join python3 -B "$owner/verify-old-and-current.py" --owner "$owner" --proof "$proof"
capture source-after python3 -B "$owner/verify-source.py" "$helper"
require compile 0
for name in runtime r93-compile r93-runtime r93-private private-shader private-admission primary-guard r93-guard retained-guard current-join source-after; do require "$name" 0; done
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
cp "$proof/current-join.log" "$proof/current-join-receipt.json"
python3 -B - "$proof" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/"primary-receipt.json").read_bytes());r=json.loads((p/"retained-receipt.json").read_bytes());c=json.loads((p/"r93-current-receipt.json").read_bytes())
assert a["schema"]=="tria-r94-native-gpu-sheen-maps-actual-v1" and a["phase"]=="corrected"
assert a["compile"]["exit"]==0 and a["runtime"]["exit"]==0 and a["completeRawMembers"]==len(a["raw"])==472 and a["completeRawBytes"]==74844440
assert (a["oldGapCharts"],a["healthyCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],len(a["orderedMarkers"]))==(38,10,0,91,161) and (a["prior"]["literalOldRaw"],a["prior"]["newActualRaw"])==(354,118)
assert r["schema"]=="tria-r94-gpu-selective-retained-actual-v1" and r["actualSoftwareVulkanOnly"] is True
assert (r["r93"]["currentRawDigestJoin"],r["r93"]["actualTyped"],r["r93"]["markerCount"])==(461,67,130)
assert (r["historical"]["r92Raw"],r["historical"]["r90Raw"],r["historical"]["r91Raw"],r["historical"]["r55Raw"],r["historical"]["r55Private"])==(409,350,272,72,3)
assert a["adapter"]==c["adapter"] and a["official"]["tar"]==c["official"]["tar"]
j=json.loads((p/"current-join-receipt.json").read_bytes())
assert j["schema"]=="tria-r94-gpu-corrected-old-adjacent-join-v1" and (j["allOldLiteral"],j["newActualRaw"],j["actualTyped"],j["actualAdjacentR93Raw"],j["actualAdjacentTyped"])==(354,118,91,461,67) and j["softwareVulkanOnly"] is True and j["oldRerun"] is False
assert j["actualPrivate"]==["sheen_maps::tests::r94_sheen_shader_private_binding_scope","sheen_maps::tests::r94_sheen_admission_limits_and_uv","ibl_occlusion::tests::r93_ibl_occlusion_private_binding_endpoints_selection"]
print("R94_GPU_CORRECTED_PROOF_PASS compile=0 runtime=0 primary_raw=472 primary_bytes=74844440 old_raw_literal=354 new_raw=118 old_gap_charts=38 healthy_charts=10 actual_typed=91 primary_markers=161 retained_r93_actual=461 retained_r93_typed=67 retained_r93_private=1 new_private=2 historical_r92_raw=409 historical_r90_raw=350 historical_r91_raw=272 historical_r55_raw=72 software_vulkan_only=true")
PY
