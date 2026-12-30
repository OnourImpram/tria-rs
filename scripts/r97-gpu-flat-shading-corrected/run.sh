#!/usr/bin/env bash
# R97 true selected geometric flat shading and exactly scoped adjacent R96 actual controls.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official r188 tar}"
helper="${3:?exact workflow head}"
owner=scripts/r97-gpu-flat-shading-corrected
manifest=crates/tria-wgpu/Cargo.toml
mkdir -p "$proof";proof="$(realpath "$proof")"
official="$(realpath "$official")"
[[ -f "$official" && ! -L "$official" ]]
[[ -n "${CARGO_TARGET_DIR:-}" && "$CARGO_TARGET_DIR" == "$RUNNER_TEMP/"* ]]
[[ -n "${XDG_RUNTIME_DIR:-}" && "$XDG_RUNTIME_DIR" == "$RUNNER_TEMP/"* ]]
mkdir -p "$XDG_RUNTIME_DIR";chmod 700 "$XDG_RUNTIME_DIR"
capture_at() {
  local dest="$1" name="$2";shift 2
  local -a status
  set +e
  "$@" 2>&1 | tee "$dest/$name.log"
  status=("${PIPESTATUS[@]}")
  set -e
  printf '%s\n' "${status[0]}" >"$dest/$name.exit"
  printf '%s\n' "${status[1]}" >"$dest/$name-tee.exit"
}
require_at() {
  local dest="$1" name="$2" wanted="$3"
  [[ "$(cat "$dest/$name.exit")" == "$wanted" && "$(cat "$dest/$name-tee.exit")" == 0 ]]
}
capture() { local name="$1";shift;capture_at "$proof" "$name" "$@"; }
require() { require_at "$proof" "$1" "$2"; }
capture owner-guard sha256sum --strict -c "$owner/owner.sha256"
require owner-guard 0
for name in owner.sha256 source-pins.json prior-origin.json retained-scope.json retained-guard.py verify-history.py r96-original-failure-independent.gzip64 r96-supplement-local-independent.gzip64 r96-final-ordinary-carry.gzip64 r96-old-v4-primary.gzip64 old-current-origin.json verify-old-and-current.py r97-old-independent.gzip64 r97-old-primary.gzip64 r97-old-retained.gzip64 r97-old-historical.gzip64 r97-old-source.gzip64; do
  cp "$owner/$name" "$proof/$name"
done
capture source-before python3 -B "$owner/verify-source.py" "$helper"
require source-before 0
cp "$proof/source-before.log" "$proof/source-before.json"
capture archived-history python3 -B "$owner/verify-history.py"
require archived-history 0
cp "$proof/archived-history.log" "$proof/historical-receipt.json"
capture old-actual python3 -B "$owner/verify-old-and-current.py" --proof "$proof" --stage prior
require old-actual 0
cp "$proof/old-actual.log" "$proof/prior-join.json"
capture rustc rustc -vV
capture cargo cargo --version
capture host uname -a
capture package-versions dpkg-query -W -f='${binary:Package}\t${Version}\n' libvulkan1 mesa-vulkan-drivers vulkan-tools
capture icd python3 -B "$owner/select-icd.py" "$proof/icd.json"
for name in rustc cargo host package-versions icd; do require "$name" 0; done
grep -Fx 'release: 1.101.0' "$proof/rustc.log"
grep -Fx 'commit-hash: 4fe83d837d4fb63f0c49e9bf5c74ea07cb8ced25' "$proof/rustc.log"
grep -Fx $'mesa-vulkan-drivers:amd64\t25.2.8-0ubuntu0.24.04.5' "$proof/package-versions.log"
export VK_ICD_FILENAMES="$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["path"])' "$proof/icd.json")"
export VK_DRIVER_FILES="$VK_ICD_FILENAMES" WGPU_BACKEND=vulkan
printf 'VK_ICD_FILENAMES=%s\nVK_DRIVER_FILES=%s\nWGPU_BACKEND=%s\n' "$VK_ICD_FILENAMES" "$VK_DRIVER_FILES" "$WGPU_BACKEND" >"$proof/vulkan-env.txt"
capture vulkaninfo vulkaninfo --summary
require vulkaninfo 0
grep -F 'llvmpipe (LLVM 20.1.2, 256 bits)' "$proof/vulkaninfo.log"
grep -F 'PHYSICAL_DEVICE_TYPE_CPU' "$proof/vulkaninfo.log"
printf '%s  %s\n' 6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9 "$official" | sha256sum --strict -c -
[[ "$(wc -c < "$official")" -eq 4490394 ]]
capture official-inner python3 -B - "$official" "$owner/prior-origin.json" "$owner/old-current-origin.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
b=Path(sys.argv[1]).read_bytes();p=json.loads(Path(sys.argv[2]).read_bytes())["official"];q=json.loads(Path(sys.argv[3]).read_bytes())["official"]
assert (p["priorRun"],p["priorArtifact"],p["priorProducerConclusion"])==(52626547572,18187354375,"success")
assert (q["priorRun"],q["priorJob"],q["priorArtifact"],q["priorConclusion"])==(52651776346,162938523449,18199931091,"success")
assert q["currentArtifact"]=="r97-official-three-188-corrected"and q["currentProducer"]=="r188-shared-source"
assert q["inner"]==p["priorInner"]=={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
print("R97_CORRECTED_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394 prior_archived_actual=true")
PY
require official-inner 0
grep -Fx 'R97_CORRECTED_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394 prior_archived_actual=true' "$proof/official-inner.log"
printf 'r97-official-three-188-corrected/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r97-gpu-flat-shading/verify.py --self-test
require pure-oracle 0
grep -Fx 'R97_GPU_FLAT_SHADING_PURE_PASS charts=12 denials=54+Tier1 raw_old=332 raw_desired=407 markers=157 negative=16 actual_runtime=false' "$proof/pure-oracle.log"
capture retained-static python3 -B "$owner/retained-guard.py" --scope "$owner/retained-scope.json" --self-test-direct .
require retained-static 0
grep -Fx 'R97_R96_RETAINED_STATIC_PASS raw_scope=73 old_common=52 current_only=21 projected_markers=33 typed_scope=7 private_scope=2 negative=9 actual_runtime=false' "$proof/retained-static.log"
# Single locked fetch; eight scoped offline selectors, no prior full radial runtime.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
retained="$proof/retained-r96";mkdir -p "$proof/raw" "$retained/raw"
capture primary-host python3 -B "$owner/write-host.py" "$proof/icd.json"
require primary-host 0
cp "$proof/primary-host.log" "$retained/host.primary.json"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r97_gpu_flat_shading_api --message-format=json
capture runtime env TRIA_R97_GPU_FLAT_SHADING_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r97_gpu_flat_shading_desired r97_gpu_flat_shading_desired -- --ignored --exact --show-output --test-threads=1
capture primary-guard python3 -B scripts/r97-gpu-flat-shading/verify.py --phase corrected --prior "$proof/prior-primary.json" --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official"
require compile 0
for name in runtime primary-guard;do require "$name" 0;done
cp "$proof/primary-guard.log" "$proof/primary-receipt.json"
capture retained-before-host python3 -B "$owner/write-host.py" "$proof/icd.json"
require retained-before-host 0
cp "$proof/retained-before-host.log" "$retained/host.retained-before.json"
cmp "$retained/host.primary.json" "$retained/host.retained-before.json"
restore_needed=0
cleanup_exact() {
  local rc=$?
  trap - EXIT
  if [[ "$restore_needed" == 1 ]]; then
    capture temporary-emergency-restore python3 -B "$owner/temporary-source.py" restore "$retained"
    if ! require temporary-emergency-restore 0; then rc=1;fi
  fi
  exit "$rc"
}
trap cleanup_exact EXIT
restore_needed=1
capture temporary-prepare python3 -B "$owner/temporary-source.py" prepare "$retained"
require temporary-prepare 0
capture_at "$retained" compile cargo check --locked --offline --manifest-path "$manifest" --test r96_gpu_view_depth_fog_desired --message-format=json
capture_at "$retained" runtime env TRIA_R96_VIEW_DEPTH_FOG_EVIDENCE="$retained/raw" cargo test --locked --offline --manifest-path "$manifest" --test r96_gpu_view_depth_fog_desired r97_retain_r96_stable_view_depth_fog -- --ignored --exact --test-threads=1 --show-output
capture temporary-restore python3 -B "$owner/temporary-source.py" restore "$retained"
require temporary-restore 0
restore_needed=0
trap - EXIT
require_at "$retained" compile 0
require_at "$retained" runtime 0
capture_at "$retained" private-binding cargo test --locked --offline --manifest-path "$manifest" --lib view_depth_fog::tests::r96_view_depth_fog_shader_private_binding_scope -- --exact --test-threads=1 --show-output
capture_at "$retained" private-admission cargo test --locked --offline --manifest-path "$manifest" --lib view_depth_fog::tests::r96_view_depth_fog_admission_limits_and_profiles -- --exact --test-threads=1 --show-output
for name in private-binding private-admission;do require_at "$retained" "$name" 0;done
capture current-private-shader cargo test --locked --offline --manifest-path "$manifest" --lib flat_shading::tests::r97_flat_shading_private_shader_binding_selection -- --exact --test-threads=1 --show-output
capture current-private-witness cargo test --locked --offline --manifest-path "$manifest" --lib flat_shading::tests::r97_flat_shading_private_admission_witness -- --exact --test-threads=1 --show-output
for name in current-private-shader current-private-witness;do require "$name" 0;done
capture retained-after-host python3 -B "$owner/write-host.py" "$proof/icd.json"
require retained-after-host 0
cp "$proof/retained-after-host.log" "$retained/host.retained-after.json"
cmp "$retained/host.primary.json" "$retained/host.retained-after.json"
capture retained-guard python3 -B "$owner/retained-guard.py" --scope "$owner/retained-scope.json" --evidence "$retained"
require retained-guard 0
cp "$proof/retained-guard.log" "$proof/retained-receipt.json"
capture source-after python3 -B "$owner/verify-source.py" "$helper"
require source-after 0
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
capture current-join python3 -B "$owner/verify-old-and-current.py" --proof "$proof" --stage current
require current-join 0
cp "$proof/current-join.log" "$proof/current-join.json"
python3 -B - "$proof" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/"primary-receipt.json").read_bytes());r=json.loads((p/"retained-receipt.json").read_bytes());h=json.loads((p/"historical-receipt.json").read_bytes());j=json.loads((p/"current-join.json").read_bytes())
assert a["schema"]=="tria-r97-native-gpu-flat-shading-actual-v1"and a["phase"]=="corrected"and a["compile"]["exit"]==a["runtime"]["exit"]==0 and a["completeRawMembers"]==len(a["raw"])==407 and a["completeRawBytes"]==73779480
assert (a["oldGapCharts"],a["healthyCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],len(a["orderedMarkers"]))==(20,4,0,109,157)and (a["prior"]["literalOldRaw"],a["prior"]["newActualRaw"])==(332,75)
assert r["schema"]=="tria-r97-gpu-r96-retained-selective-actual-v1"and r["rawCount"]==len(r["raw"])==73 and r["rawBytes"]==1196032 and r["actualTyped"]==7 and len(r["markers"])==33 and len(r["actualPrivate"])==2 and r["softwareOnly"]and r["noTolerance"]and r["noFullHistoricalRuntime"]and r["priorOriginalFailedPreserved"]
assert h["schema"]=="tria-r97-gpu-historical-exact-scope-v1"and h["priorFailurePreserved"]and h["priorArchiveOnlySupplementPreserved"]and h["priorR95AndEarlierHistoricalOnly"]
assert j["schema"]=="tria-r97-gpu-flat-shading-corrected-old-current-join-v1"and j["literalOld"]==332 and j["newActual"]==75 and j["allCurrentRawDirect"]and len(j["newPrivate"])==2 and j["sourceBeforeAfterExact"]
assert all("llvmpipe" in line for line in r["markers"] if line.startswith("R96_ADAPTER ")) and "llvmpipe"in a["adapter"] and a["official"]["tar"]=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
scope=json.loads((p/"retained-scope.json").read_bytes())
assert a["adapter"]==scope["expectedAdapter"]and a["deviceLimits"]==scope["expectedDeviceLimits"] and r["raw"]==scope["raw"]
print("R97_GPU_CORRECTED_PROOF_PASS compile=0 runtime=0 primary_raw=407 primary_bytes=73779480 literal_old=332 new_actual=75 typed=109 primary_markers=157 retained_r96_actual=73 retained_r96_typed=7 retained_r96_markers=33 retained_r96_private=2 current_private=2 historical_r96_failure_preserved=true historical_r96_archive_supplement=true software_vulkan_only=true")
PY
