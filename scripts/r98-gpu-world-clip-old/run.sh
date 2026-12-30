#!/usr/bin/env bash
# Genuine R98 old: absent API never executed; one R97 scoped same-host retained actual.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official tar}"
helper="${3:?exact workflow head}"
owner=scripts/r98-gpu-world-clip-old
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
for name in owner.sha256 source-pins.json prior-origin.json r97-old-independent.gzip64 r97-corrected-independent.gzip64 r97-normalized-source.gzip64 r97-final-ordinary-gpu-carry.json; do
  cp "$owner/$name" "$proof/$name"
done
capture source-before python3 -B "$owner/verify-source.py" "$helper"
require source-before 0
cp "$proof/source-before.log" "$proof/source-before.json"
capture archived-prior python3 -B "$owner/verify-prior.py" --owner "$owner" --proof "$proof" --prepare
require archived-prior 0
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
capture official-inner python3 -B - "$official" "$owner/prior-origin.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
tar=Path(sys.argv[1]).read_bytes();p=json.loads(Path(sys.argv[2]).read_bytes())["official"]
assert (p["priorRun"],p["priorProducerJob"],p["priorArtifact"],p["priorConclusion"])==(52657915662,162958748690,18203045582,"success")
assert p["currentSharedArtifact"]=="r98-official-three-188" and p["currentSharedProducer"]=="r188-shared-source"
assert p["priorInner"]=={"bytes":len(tar),"sha256":hashlib.sha256(tar).hexdigest()}=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
print("R98_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394 prior_archived_actual=true")
PY
require official-inner 0
grep -Fx 'R98_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394 prior_archived_actual=true' "$proof/official-inner.log"
printf 'r98-official-three-188/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r98-gpu-world-clip/verify.py --self-test
require pure-oracle 0
grep -Fx 'R98_GPU_WORLD_CLIP_PURE_PASS charts=22 denials=64+Tier1 raw_old=436 raw_desired=597 markers=199 negative=26 actual_runtime=false' "$proof/pure-oracle.log"
# One locked fetch; six exact offline selectors. No old missing desired call.
# Previous R97 full selected scoped actual + two private on this host.
# R96 original failed archive and separate successful supplement historical only.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
mkdir -p "$proof/raw" "$proof/retained-r97"
capture primary-host python3 -B "$owner/write-host.py" "$proof/icd.json"
require primary-host 0
cp "$proof/primary-host.log" "$proof/primary-host.json"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r98_gpu_world_clip_api --message-format=json
capture runtime env TRIA_R98_GPU_WORLD_CLIP_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r98_gpu_world_clip_legacy r98_gpu_world_clip_legacy -- --ignored --exact --show-output --test-threads=1
capture retained-before-host python3 -B "$owner/write-host.py" "$proof/icd.json"
require retained-before-host 0
cp "$proof/retained-before-host.log" "$proof/retained-before-host.json"
capture r97-compile cargo check --locked --offline --manifest-path "$manifest" --test r97_gpu_flat_shading_api --message-format=json
capture r97-runtime env TRIA_R97_GPU_FLAT_SHADING_EVIDENCE="$proof/retained-r97" cargo test --locked --offline --manifest-path "$manifest" --test r97_gpu_flat_shading_desired r97_gpu_flat_shading_desired -- --ignored --exact --show-output --test-threads=1
capture r97-private-shader cargo test --locked --offline --manifest-path "$manifest" --lib flat_shading::tests::r97_flat_shading_private_shader_binding_selection -- --exact --show-output --test-threads=1
capture r97-private-witness cargo test --locked --offline --manifest-path "$manifest" --lib flat_shading::tests::r97_flat_shading_private_admission_witness -- --exact --show-output --test-threads=1
capture retained-after-host python3 -B "$owner/write-host.py" "$proof/icd.json"
require retained-after-host 0
cp "$proof/retained-after-host.log" "$proof/retained-after-host.json"
capture primary-guard python3 -B scripts/r98-gpu-world-clip/verify.py --phase old \
  --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" \
  --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official"
cp "$proof/primary-guard.log" "$proof/primary-receipt.json"
capture r97-guard python3 -B scripts/r97-gpu-flat-shading/verify.py --phase corrected \
  --raw "$proof/retained-r97" --compile-log "$proof/r97-compile.log" --compile-exit "$proof/r97-compile.exit" \
  --runtime-log "$proof/r97-runtime.log" --runtime-exit "$proof/r97-runtime.exit" --official-tar "$official" --prior "$proof/r97-old-primary.json"
cp "$proof/r97-guard.log" "$proof/r97-current-receipt.json"
capture retained-guard python3 -B "$owner/verify-prior.py" --owner "$owner" --proof "$proof"
capture source-after python3 -B "$owner/verify-source.py" "$helper"
require compile 101
for name in runtime r97-compile r97-runtime r97-private-shader r97-private-witness primary-host retained-before-host retained-after-host primary-guard r97-guard retained-guard source-after; do require "$name" 0; done
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
cmp "$proof/primary-host.json" "$proof/retained-before-host.json"
cmp "$proof/primary-host.json" "$proof/retained-after-host.json"
cp "$proof/retained-guard.log" "$proof/retained-receipt.json"
python3 -B - "$proof" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/"primary-receipt.json").read_bytes());r=json.loads((p/"retained-receipt.json").read_bytes());c=json.loads((p/"r97-current-receipt.json").read_bytes())
assert a["schema"]=="tria-r98-native-gpu-world-clip-actual-v1" and a["phase"]=="old"
assert a["compile"]["exit"]==101 and a["runtime"]["exit"]==0 and a["completeRawMembers"]==len(a["raw"])==436 and a["completeRawBytes"]==74270224
assert (a["oldGapCharts"],a["healthyCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],len(a["orderedMarkers"]))==(38,6,129,0,199) and a["prior"] is None
assert r["schema"]=="tria-r98-gpu-retained-r97-actual-v1" and r["actualSoftwareVulkanOnly"] is True and r["noOlderRuntime"] is True
assert (r["actualRetainedRaw"],r["actualRetainedTyped"],r["actualRetainedMarkers"],len(r["private"]))==(407,109,157,2)
assert (r["prior"]["oldRaw"],r["prior"]["currentRaw"],r["prior"]["newRaw"])==(332,407,75)
assert r["prior"]["historicalR96FailurePreserved"] and r["prior"]["historicalR96SeparateArchiveSupplement"] and not r["prior"]["priorOriginalArchivesPhysicallyRereadHere"]
assert a["adapter"]==c["adapter"] and a["official"]["tar"]==c["official"]["tar"]
print("R98_GPU_OLD_PROOF_PASS compile=101 runtime=0 primary_raw=436 primary_bytes=74270224 old_gap_charts=38 healthy_charts=6 old_no_call_pairs=129 primary_markers=199 retained_r97_actual=407 retained_r97_typed=109 retained_r97_markers=157 retained_r97_private=2 historical_r96_failure_preserved=true historical_r96_archive_supplement=true software_vulkan_only=true")
PY
