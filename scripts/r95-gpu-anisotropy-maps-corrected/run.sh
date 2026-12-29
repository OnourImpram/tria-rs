#!/usr/bin/env bash
# Genuine corrected R95 desired; archived old never rerun; adjacent R94 desired only.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official tar}"
helper="${3:?exact workflow head}"
owner=scripts/r95-gpu-anisotropy-maps-corrected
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
for name in owner.sha256 source-pins.json prior-origin.json r94-current-independent.gzip64 r94-current-primary.gzip64 r94-old-primary.gzip64 r94-retained.gzip64 r94-current-source.gzip64 r94-current-join.gzip64 r94-v1-v2-carryforward.json r95-old-origin.json r95-old-independent.gzip64 r95-old-primary.gzip64 r95-old-source.gzip64 r95-old-retained.gzip64 r95-old-r94-current.gzip64 r95-old-v1-v2-v3-carryforward.json; do
  cp "$owner/$name" "$proof/$name"
done
capture source-before python3 -B "$owner/verify-source.py" "$helper"
require source-before 0
cp "$proof/source-before.log" "$proof/source-before.json"
capture archived-prior python3 -B "$owner/verify-retained.py" --owner "$owner" --proof "$proof" --prepare
require archived-prior 0
capture archived-r95 python3 -B "$owner/verify-old-and-current.py" --owner "$owner" --proof "$proof" --prepare
require archived-r95 0
grep -Fx 'R95_GPU_ARCHIVED_OLD_PASS primary=404 old_no_call=115 retained_r94=472 independent=true no_old_runtime=true' "$proof/archived-r95.log"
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
capture official-inner python3 -B - "$official" "$owner/r95-old-origin.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
tar=Path(sys.argv[1]).read_bytes();p=json.loads(Path(sys.argv[2]).read_bytes())["official"]
assert (p["priorRun"],p["priorProducerJob"],p["priorArtifact"],p["priorConclusion"])==(52577234163,162684529110,18168776113,"success")
assert p["currentSharedArtifact"]=="r95-official-three-188-corrected" and p["currentSharedProducer"]=="r188-shared-source"
assert p["priorInner"]=={"bytes":len(tar),"sha256":hashlib.sha256(tar).hexdigest()}=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
print("R95_CORRECTED_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394 prior_archived_actual=true")
PY
require official-inner 0
grep -Fx 'R95_CORRECTED_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394 prior_archived_actual=true' "$proof/official-inner.log"
printf 'r95-official-three-188-corrected/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r95-gpu-anisotropy-maps/verify.py --self-test
require pure-oracle 0
grep -Fx 'R95_ANISOTROPY_PURE_PASS charts=22 denials=57+Tier1 raw_old=404 raw_desired=519 markers=183 negative=8 actual_runtime=false' "$proof/pure-oracle.log"
# One locked fetch, eight exact offline selectors. No archived old runtime rerun.
# Prior R94 native desired+two private actual same host; older lanes historical only.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
mkdir -p "$proof/raw" "$proof/retained-r94"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r95_gpu_anisotropy_maps_api --message-format=json
capture runtime env TRIA_R95_ANISOTROPY_MAPS_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r95_gpu_anisotropy_maps_desired r95_gpu_anisotropy_maps_desired -- --ignored --exact --show-output --test-threads=1
capture r94-compile cargo check --locked --offline --manifest-path "$manifest" --test r94_gpu_sheen_maps_api --message-format=json
capture r94-runtime env TRIA_R94_SHEEN_MAPS_EVIDENCE="$proof/retained-r94" cargo test --locked --offline --manifest-path "$manifest" --test r94_gpu_sheen_maps_desired r94_gpu_sheen_maps_desired -- --ignored --exact --show-output --test-threads=1
capture r94-private-shader cargo test --locked --offline --manifest-path "$manifest" --lib sheen_maps::tests::r94_sheen_shader_private_binding_scope -- --exact --show-output --test-threads=1
capture r94-private-admission cargo test --locked --offline --manifest-path "$manifest" --lib sheen_maps::tests::r94_sheen_admission_limits_and_uv -- --exact --show-output --test-threads=1
capture r95-private-shader cargo test --locked --offline --manifest-path "$manifest" --lib anisotropy_maps::tests::r95_anisotropy_shader_private_binding_scope -- --exact --show-output --test-threads=1
capture r95-private-admission cargo test --locked --offline --manifest-path "$manifest" --lib anisotropy_maps::tests::r95_anisotropy_admission_basis_and_limits -- --exact --show-output --test-threads=1
capture primary-guard python3 -B scripts/r95-gpu-anisotropy-maps/verify.py --phase corrected \
  --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" \
  --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official" --prior "$proof/r95-old-primary.json"
cp "$proof/primary-guard.log" "$proof/primary-receipt.json"
capture r94-guard python3 -B scripts/r94-gpu-sheen-maps/verify.py --phase corrected \
  --raw "$proof/retained-r94" --compile-log "$proof/r94-compile.log" --compile-exit "$proof/r94-compile.exit" \
  --runtime-log "$proof/r94-runtime.log" --runtime-exit "$proof/r94-runtime.exit" --official-tar "$official" --prior "$proof/r94-old-primary.json"
cp "$proof/r94-guard.log" "$proof/r94-current-receipt.json"
capture retained-guard python3 -B "$owner/verify-retained.py" --owner "$owner" --proof "$proof"
capture source-after python3 -B "$owner/verify-source.py" "$helper"
require compile 0
for name in runtime r94-compile r94-runtime r94-private-shader r94-private-admission r95-private-shader r95-private-admission primary-guard r94-guard retained-guard source-after; do require "$name" 0; done
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
cp "$proof/retained-guard.log" "$proof/retained-receipt.json"
capture old-current-join python3 -B "$owner/verify-old-and-current.py" --owner "$owner" --proof "$proof"
require old-current-join 0
cp "$proof/old-current-join.log" "$proof/current-join-receipt.json"
python3 -B - "$proof" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/"primary-receipt.json").read_bytes());r=json.loads((p/"retained-receipt.json").read_bytes());c=json.loads((p/"r94-current-receipt.json").read_bytes());j=json.loads((p/"current-join-receipt.json").read_bytes())
assert a["schema"]=="tria-r95-native-gpu-anisotropy-maps-actual-v1" and a["phase"]=="corrected"
assert a["compile"]["exit"]==a["runtime"]["exit"]==0 and a["completeRawMembers"]==len(a["raw"])==519 and a["completeRawBytes"]==75614488
assert (a["oldGapCharts"],a["healthyCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],len(a["orderedMarkers"]))==(38,6,0,115,183) and a["prior"]["literalOldRaw"]==404 and a["prior"]["newActualRaw"]==115
assert r["schema"]=="tria-r95-gpu-selective-retained-actual-v1" and r["actualSoftwareVulkanOnly"] is True
assert (r["r94"]["currentRawDigestJoin"],r["r94"]["actualTyped"],r["r94"]["markerCount"],r["r94"]["oldLiteral"],len(r["r94"]["private"]))==(472,91,161,354,2)
assert (r["historical"]["r93Raw"],r["historical"]["r93Typed"],r["historical"]["r93Markers"],r["historical"]["r92Raw"],r["historical"]["r90Raw"],r["historical"]["r91Raw"],r["historical"]["r55Raw"],r["historical"]["r55Private"])==(461,67,130,409,350,272,72,3)
assert j["schema"]=="tria-r95-gpu-corrected-old-current-actual-join-v1" and (j["oldRawLiteral"],j["newActualRaw"],j["actualTyped"],j["currentNoCall"],j["markers"],len(j["actualPrivate"]))==(404,115,115,0,183,4) and j["oldRerun"] is False and j["actualSoftwareVulkanOnly"] is True
assert a["adapter"]==c["adapter"] and a["official"]["tar"]==c["official"]["tar"]
print("R95_GPU_CORRECTED_PROOF_PASS compile=0 runtime=0 primary_raw=519 primary_bytes=75614488 old_raw_literal=404 new_raw=115 actual_typed=115 old_no_call_pairs=0 primary_markers=183 retained_r94_actual=472 retained_r94_typed=91 retained_r94_private=2 current_private=2 historical_r93_raw=461 historical_r92_raw=409 historical_r90_raw=350 historical_r91_raw=272 historical_r55_raw=72 software_vulkan_only=true")
PY
