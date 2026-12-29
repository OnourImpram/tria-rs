#!/usr/bin/env bash
# Genuine R93 corrected native indirect IBL AO; archived old actual only.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official tar}"
helper="${3:?exact workflow head}"
owner=scripts/r93-gpu-ibl-occlusion-corrected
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
for name in owner.sha256 source-pins.json prior-origin.json r92-current-primary.json r92-old-v2-primary.json r92-historical-retained.json r92-original-prior-origin.json r93-old-origin.json r93-old-primary.json r93-old-retained.json r93-old-r92-current.json r93-old-source.json; do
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
capture official-inner python3 -B - "$official" "$owner/r93-old-origin.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
tar=Path(sys.argv[1]).read_bytes();p=json.loads(Path(sys.argv[2]).read_bytes())["official"]
assert (p["priorRun"],p["priorProducerJob"],p["priorArtifact"],p["priorConclusion"])==(52502667841,162428265484,18137595124,"success")
assert p["currentSharedArtifact"]=="r93-official-three-188-corrected" and p["currentSharedProducer"]=="r188-shared-source"
assert p["priorInner"]=={"bytes":len(tar),"sha256":hashlib.sha256(tar).hexdigest()}=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
print("R93_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394")
PY
require official-inner 0
grep -Fx 'R93_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394' "$proof/official-inner.log"
printf 'r93-official-three-188-corrected/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r93-gpu-ibl-occlusion/verify.py --self-test
require pure-oracle 0
python3 -B - "$proof/pure-oracle.log" <<'PY'
import json,sys
from pathlib import Path
p=json.loads(Path(sys.argv[1]).read_bytes())
assert p["classification"]=="PURE_MATH_AND_GEOMETRY_ONLY_NOT_RUNTIME"
assert (p["charts"],p["changed"],p["healthy"],p["typedOrNoCall"],p["oldRaw"],p["desiredRaw"],p["oldBytes"],p["desiredBytes"])==(21,15,6,67,348,461,72828432,74664216)
assert p["negatives"]==["legacy-as-desired","truncated","wrong-direction","wrong-map-cell"]
PY
capture archived-old python3 -B "$owner/verify-old-and-current.py" --owner "$owner"
require archived-old 0
# One locked dependency fetch + actual desired/nearest-adjacent selectors only.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
mkdir -p "$proof/raw" "$proof/retained-r92"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r93_gpu_ibl_occlusion_api --message-format=json
capture runtime env TRIA_R93_IBL_OCCLUSION_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r93_gpu_ibl_occlusion_desired r93_gpu_ibl_occlusion_desired -- --ignored --exact --show-output --test-threads=1
capture r92-compile cargo check --locked --offline --manifest-path "$manifest" --test r92_gpu_diffuse_roughness_api --message-format=json
capture r92-runtime env TRIA_R92_DIFFUSE_ROUGHNESS_EVIDENCE="$proof/retained-r92" cargo test --locked --offline --manifest-path "$manifest" --test r92_gpu_diffuse_roughness_desired r92_gpu_diffuse_roughness_desired -- --ignored --exact --show-output --test-threads=1
capture r92-private cargo test --locked --offline --manifest-path "$manifest" --lib diffuse_roughness::tests::r92_diffuse_roughness_private_binding_scalar_limits -- --exact --show-output --test-threads=1
capture private-ibl cargo test --locked --offline --manifest-path "$manifest" --lib ibl_occlusion::tests::r93_ibl_occlusion_private_binding_endpoints_selection -- --exact --show-output --test-threads=1
capture primary-guard python3 -B scripts/r93-gpu-ibl-occlusion/verify.py --phase corrected \
  --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" \
  --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official" --prior "$owner/r93-old-primary.json" --output "$proof/primary-receipt.json"
capture r92-guard python3 -B scripts/r92-gpu-diffuse-roughness/verify.py --phase corrected \
  --raw "$proof/retained-r92" --compile-log "$proof/r92-compile.log" --compile-exit "$proof/r92-compile.exit" \
  --runtime-log "$proof/r92-runtime.log" --runtime-exit "$proof/r92-runtime.exit" --official-tar "$official" --prior "$owner/r92-old-v2-primary.json"
cp "$proof/r92-guard.log" "$proof/r92-current-receipt.json"
capture retained-guard python3 -B "$owner/verify-retained.py" --owner "$owner" --proof "$proof"
cp "$proof/retained-guard.log" "$proof/retained-receipt.json"
capture current-join python3 -B "$owner/verify-old-and-current.py" --owner "$owner" --proof "$proof"
capture source-after python3 -B "$owner/verify-source.py" "$helper"
require compile 0
for name in runtime r92-compile r92-runtime r92-private private-ibl primary-guard r92-guard retained-guard current-join source-after; do require "$name" 0; done
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
cp "$proof/current-join.log" "$proof/current-join-receipt.json"
python3 -B - "$proof" <<'PY'
import hashlib,json,sys
from pathlib import Path
p=Path(sys.argv[1]);b=(p/"primary-receipt.json").read_bytes();a=json.loads(b);g=json.loads((p/"primary-guard.log").read_bytes());r=json.loads((p/"retained-receipt.json").read_bytes())

assert a["schema"]=="tria-r93-native-gpu-ibl-occlusion-actual-v1" and a["phase"]=="corrected"
assert a["compile"]["exit"]==a["runtime"]["exit"]==0 and a["rawCount"]==len(a["raw"])==461 and a["rawBytes"]==74664216
assert (a["oldGapCharts"],a["healthyCharts"],a["groupedCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],a["markerCount"])==(30,12,4,0,67,130)
assert a["prior"]["literalOldRaw"]==348 and a["prior"]["newActualRaw"]==113
assert g=={"phase":"corrected","raw":461,"bytes":74664216,"typed":67,"noCall":0,"markers":130,"receipt":{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}}
assert r["schema"]=="tria-r93-gpu-selective-retained-actual-v1" and r["actualSoftwareVulkanOnly"] is True
assert (r["r92"]["currentRawLiteral"],r["r92"]["actualTyped"],r["r92"]["markerCount"])==(409,59,114)
assert (r["historical"]["r90Raw"],r["historical"]["r91Raw"],r["historical"]["r55Raw"],r["historical"]["r55Private"])==(350,272,72,3)
assert a["adapter"]==json.loads((p/"r92-current-receipt.json").read_bytes())["adapter"]
j=json.loads((p/"current-join-receipt.json").read_bytes())
assert j["schema"]=="tria-r93-gpu-corrected-old-adjacent-join-v1" and (j["allOldLiteral"],j["newActualRaw"],j["actualTyped"],j["actualAdjacentR92Raw"],j["actualAdjacentTyped"])==(348,113,67,409,59) and j["softwareVulkanOnly"] is True and not j["oldRerun"]
assert j["actualPrivate"]==["ibl_occlusion::tests::r93_ibl_occlusion_private_binding_endpoints_selection","diffuse_roughness::tests::r92_diffuse_roughness_private_binding_scalar_limits"]
print("R93_GPU_CORRECTED_PROOF_PASS compile=0 runtime=0 primary_raw=461 primary_bytes=74664216 old_raw_literal=348 new_raw=113 old_gap_charts=30 healthy_charts=12 grouped=4 actual_typed=67 primary_markers=130 retained_r92_actual=409 retained_r92_typed=59 retained_r92_private=1 new_private=1 historical_r90_raw=350 historical_r91_raw=272 historical_r55_raw=72 software_vulkan_only=true")
PY
