#!/usr/bin/env bash
# Genuine R99 corrected: immutable old independent receipt and one R98 same-host retained actual.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official tar}"
helper="${3:?exact workflow head}"
owner=scripts/r99-gpu-vertex-displacement-corrected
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
for name in owner.sha256 source-pins.json prior-origin.json r98-actual-compact.gzip64 r98-normalized-source.gzip64 old-origin.json r99-old-independent.gzip64; do
  cp "$owner/$name" "$proof/$name"
done
capture source-before python3 -B "$owner/verify-source.py" "$helper"
require source-before 0
cp "$proof/source-before.log" "$proof/source-before.json"
capture archived-prior python3 -B "$owner/verify-prior.py" --owner "$owner" --proof "$proof" --prepare
require archived-prior 0
cp "$proof/archived-prior.log" "$proof/historical-receipt.json"
capture old-actual python3 -B "$owner/verify-old-and-current.py" --owner "$owner" --proof "$proof" --prepare
require old-actual 0
cp "$proof/old-actual.log" "$proof/old-actual-receipt.json"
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
capture official-inner python3 -B - "$official" "$owner/old-origin.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
tar=Path(sys.argv[1]).read_bytes();p=json.loads(Path(sys.argv[2]).read_bytes())["official"]
assert (p["run"],p["job"],p["artifact"])==(52723094718,163173539298,18227884334)
assert p["inner"]=={"bytes":len(tar),"sha256":hashlib.sha256(tar).hexdigest()}=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
print("R99_OFFICIAL_OLD_INNER_EXACT bytes=4490394 old_archived_actual=true")
PY
require official-inner 0
grep -Fx 'R99_OFFICIAL_OLD_INNER_EXACT bytes=4490394 old_archived_actual=true' "$proof/official-inner.log"
printf 'r99-official-three-188-corrected/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r99-gpu-vertex-displacement/verify.py --self-test
require pure-oracle 0
grep -Fx 'R99_GPU_VERTEX_DISPLACEMENT_PURE_PASS charts=22 groups=3 cpu=8 denials=147 raw_old=540 raw_desired=671 markers=227 negative=27 actual_runtime=false' "$proof/pure-oracle.log"
# One locked fetch; eight exact offline selectors. No old compile or old native rerun.
# Previous R98 full selected scoped actual + two private on this host.
# R96 original failed archive and separate successful supplement historical only.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
mkdir -p "$proof/raw" "$proof/retained-r98"
capture primary-host python3 -B "$owner/write-host.py" "$proof/icd.json"
require primary-host 0
cp "$proof/primary-host.log" "$proof/primary-host.json"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r99_gpu_vertex_displacement_api --message-format=json
capture runtime env TRIA_R99_GPU_VERTEX_DISPLACEMENT_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r99_gpu_vertex_displacement_desired r99_gpu_vertex_displacement_desired -- --ignored --exact --show-output --test-threads=1
capture current-private-shader cargo test --locked --offline --manifest-path "$manifest" --lib vertex_displacement::tests::r99_displacement_private_vertex_binding_scope -- --exact --show-output --test-threads=1
capture current-private-witness cargo test --locked --offline --manifest-path "$manifest" --lib vertex_displacement::tests::r99_displacement_private_interval_and_limits -- --exact --show-output --test-threads=1
capture retained-before-host python3 -B "$owner/write-host.py" "$proof/icd.json"
require retained-before-host 0
cp "$proof/retained-before-host.log" "$proof/retained-before-host.json"
capture r98-compile cargo check --locked --offline --manifest-path "$manifest" --test r98_gpu_world_clip_api --message-format=json
capture r98-runtime env TRIA_R98_GPU_WORLD_CLIP_EVIDENCE="$proof/retained-r98" cargo test --locked --offline --manifest-path "$manifest" --test r98_gpu_world_clip_desired r98_gpu_world_clip_desired -- --ignored --exact --show-output --test-threads=1
capture r98-private-shader cargo test --locked --offline --manifest-path "$manifest" --lib world_clip::tests::r98_world_clip_private_shader_binding_scope -- --exact --show-output --test-threads=1
capture r98-private-witness cargo test --locked --offline --manifest-path "$manifest" --lib world_clip::tests::r98_world_clip_private_admission_witness -- --exact --show-output --test-threads=1
capture retained-after-host python3 -B "$owner/write-host.py" "$proof/icd.json"
require retained-after-host 0
cp "$proof/retained-after-host.log" "$proof/retained-after-host.json"
capture primary-guard python3 -B scripts/r99-gpu-vertex-displacement/verify.py --phase corrected \
  --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" \
  --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official" --prior "$proof/r99-old-primary.json"
cp "$proof/primary-guard.log" "$proof/primary-receipt.json"
capture r98-guard python3 -B scripts/r98-gpu-world-clip/verify.py --phase corrected \
  --raw "$proof/retained-r98" --compile-log "$proof/r98-compile.log" --compile-exit "$proof/r98-compile.exit" \
  --runtime-log "$proof/r98-runtime.log" --runtime-exit "$proof/r98-runtime.exit" --official-tar "$official" --prior "$proof/r98-old-primary.json"
cp "$proof/r98-guard.log" "$proof/r98-current-receipt.json"
capture retained-guard python3 -B "$owner/verify-prior.py" --owner "$owner" --proof "$proof"
capture source-after python3 -B "$owner/verify-source.py" "$helper"
require compile 0
for name in runtime current-private-shader current-private-witness r98-compile r98-runtime r98-private-shader r98-private-witness primary-host retained-before-host retained-after-host primary-guard r98-guard retained-guard source-after; do require "$name" 0; done
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
cmp "$proof/primary-host.json" "$proof/retained-before-host.json"
cmp "$proof/primary-host.json" "$proof/retained-after-host.json"
cp "$proof/retained-guard.log" "$proof/retained-receipt.json"
capture current-join python3 -B "$owner/verify-old-and-current.py" --owner "$owner" --proof "$proof"
require current-join 0
cp "$proof/current-join.log" "$proof/current-join.json"
python3 -B - "$proof" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/"primary-receipt.json").read_bytes());r=json.loads((p/"retained-receipt.json").read_bytes());c=json.loads((p/"current-join.json").read_bytes())
assert a["schema"]=="tria-r99-native-gpu-vertex-displacement-actual-v1" and a["phase"]=="corrected"
assert a["compile"]["exit"]==a["runtime"]["exit"]==0 and a["completeRawMembers"]==len(a["raw"])==671 and a["completeRawBytes"]==77455752
assert (a["oldGapCharts"],a["healthyCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],len(a["orderedMarkers"]),len(a["cpu"]))==(40,4,0,147,227,8)
assert a["prior"]["literalOldRaw"]==540 and a["prior"]["newActualRaw"]==131
assert c["schema"]=="tria-r99-corrected-current-join-v1" and (len(c["literalOldRaw"]),len(c["newActualRaw"]),len(c["allCorrectedRaw"]),c["actualTypedDenials"],len(c["markers"]),len(c["privateCurrent"]),c["cpuCases"])==(540,131,671,147,227,2,8)
assert r["schema"]=="tria-r99-gpu-retained-r98-actual-v1" and (r["actualRetainedRaw"],r["actualRetainedTyped"],r["actualRetainedMarkers"],len(r["private"]))==(597,129,199,2)
assert c["historicalR96FailureAndSeparateSupplementPreserved"] and c["softwareVulkanOnly"] and c["noTolerance"] and not c["oldNativeRuntimeRepeated"] and not c["originalOldZipPhysicallyRereadHere"]
print("R99_GPU_CORRECTED_PROOF_PASS compile=0 runtime=0 primary_raw=671 primary_bytes=77455752 literal_old=540 new_actual=131 typed=147 primary_markers=227 cpu_cases=8 retained_r98_actual=597 retained_r98_typed=129 retained_r98_markers=199 retained_r98_private=2 current_private=2 historical_r96_failure_preserved=true historical_r96_archive_supplement=true software_vulkan_only=true")
PY
