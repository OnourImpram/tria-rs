#!/usr/bin/env bash
# Genuine R92 corrected native Full1/Full4 independent direct diffuse roughness proof; immutable admitted old V2 receipts only.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official tar}"
helper="${3:?exact workflow head}"
owner=scripts/r92-gpu-diffuse-roughness-corrected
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
for name in owner.sha256 source-pins.json prior-origin.json r90-old-primary.json r90-current-primary.json r90-current-markers.json r91-current-primary.json r92-old-v2-primary.json r92-old-v2-retained.json; do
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
# Immutable previous exact official source origin. The shared producer holds
# current provider evidence; this owner never downloads a second archive.
capture official-inner python3 -B - "$official" "$owner/prior-origin.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
tar=Path(sys.argv[1]).read_bytes();p=json.loads(Path(sys.argv[2]).read_bytes())["official"]
assert (p["priorRun"],p["priorProducerJob"],p["priorArtifact"],p["priorConclusion"])==(52457578184,162278416796,18117729133,"success")
assert p["currentSharedArtifact"]=="r92-official-three-188-corrected" and p["currentSharedProducer"]=="r188-shared-source"
assert p["priorInner"]=={"bytes":len(tar),"sha256":hashlib.sha256(tar).hexdigest()}=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
print("R92_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394")
PY
require official-inner 0
capture old-v2-origin python3 -B "$owner/verify-old-v2.py" "$owner"
require old-v2-origin 0
grep -Fx 'R92_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394' "$proof/official-inner.log"
printf 'r92-official-three-188-corrected/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r92-gpu-diffuse-roughness/verify.py --self-test
require pure-oracle 0
python3 -B - "$proof/pure-oracle.log" <<'PY'
import json,sys
from pathlib import Path
p=json.loads(Path(sys.argv[1]).read_bytes())
assert p["status"]=="R92_DIFFUSE_ROUGHNESS_PURE_PASS" and p["actual_runtime"] is False
assert (p["charts"],p["groups"],p["typed_or_nocall"],p["old_raw"],p["desired_raw"])==(18,2,59,312,409)
assert len(p["negative"])==6 and len(p["analyticCenters"])==18 and p["analyticIdealBinMargin"]>.12
PY

# One locked dependency fetch; five isolated offline selectors. Actual corrected
# API and desired GPU must pass, plus one current nearest R90 sidecar and one
# supplemental private Naga/limits test. Never rerun old or R91/R55 historical lanes.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
mkdir -p "$proof/raw" "$proof/retained-r90"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r92_gpu_diffuse_roughness_api --message-format=json
capture runtime env TRIA_R92_DIFFUSE_ROUGHNESS_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r92_gpu_diffuse_roughness_desired r92_gpu_diffuse_roughness_desired -- --ignored --exact --show-output --test-threads=1
capture r90-compile cargo check --locked --offline --manifest-path "$manifest" --test r90_gpu_specular_maps_api --message-format=json
capture r90-runtime env TRIA_R90_SPECULAR_MAPS_EVIDENCE="$proof/retained-r90" cargo test --locked --offline --manifest-path "$manifest" --test r90_gpu_specular_maps_desired r90_gpu_specular_maps_desired -- --ignored --exact --show-output --test-threads=1
capture private-binding cargo test --locked --offline --manifest-path "$manifest" --lib diffuse_roughness::tests::r92_diffuse_roughness_private_binding_scalar_limits -- --exact --show-output --test-threads=1
capture primary-guard python3 -B scripts/r92-gpu-diffuse-roughness/verify.py --phase corrected \
  --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" \
  --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official" --prior "$owner/r92-old-v2-primary.json"
capture r90-guard python3 -B scripts/r90-gpu-specular-maps/verify.py --phase corrected \
  --raw "$proof/retained-r90" --compile-log "$proof/r90-compile.log" --compile-exit "$proof/r90-compile.exit" \
  --runtime-log "$proof/r90-runtime.log" --runtime-exit "$proof/r90-runtime.exit" --official-tar "$official" --prior "$owner/r90-old-primary.json"
cp "$proof/r90-guard.log" "$proof/retained-r90-receipt.json"
capture retained-guard python3 -B "$owner/verify-retained.py" --owner "$owner" --proof "$proof"
capture source-after python3 -B "$owner/verify-source.py" "$helper"

# All processes and diagnostic tees are genuine; every corrected actual gate is hard.
require compile 0
for name in runtime r90-compile r90-runtime private-binding primary-guard r90-guard retained-guard source-after; do require "$name" 0; done
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
cp "$proof/primary-guard.log" "$proof/primary-receipt.json"
cp "$proof/retained-guard.log" "$proof/retained-receipt.json"
python3 -B - "$proof" "$owner" <<'PY'
import hashlib,json,re,sys
from pathlib import Path
p=Path(sys.argv[1]);owner=Path(sys.argv[2])
a=json.loads((p/"primary-receipt.json").read_bytes());r=json.loads((p/"retained-receipt.json").read_bytes())
origin=json.loads((owner/"prior-origin.json").read_bytes())
assert a["schema"]=="tria-r92-native-gpu-diffuse-roughness-actual-v1" and a["phase"]=="corrected"
assert a["compile"]["exit"]==a["runtime"]["exit"]==0 and a["rawCount"]==len(a["raw"])==409 and a["rawBytes"]==7077888
assert (a["oldGapCharts"],a["healthyCharts"],a["groupedCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],a["markerCount"])==(30,6,4,0,59,114)
assert a["prior"]=={"receipt":origin["r92OldV2"]["primary"],"literalOldRaw":312,"newActualRaw":97}
old=json.loads((owner/"r92-old-v2-primary.json").read_bytes())
assert all(a["raw"].get(n)==v for n,v in old["raw"].items()) and len(set(a["raw"])-set(old["raw"]))==97
assert r["schema"]=="tria-r92-gpu-selective-retained-actual-v1" and r["actualSoftwareVulkanOnly"] is True
assert (r["r90"]["currentRawLiteral"],r["r90"]["actualTyped"],r["r90"]["markerCount"])==(350,71,129)
assert (r["r91"]["primaryRaw"],r["r91"]["retainedR55Raw"],r["r91"]["retainedR55Private"])==(272,72,3)
assert a["adapter"]==old["adapter"]==json.loads((p/"retained-r90-receipt.json").read_bytes())["adapter"]
private=(p/"private-binding.log").read_text()
assert re.findall(r"^test ([^\r\n]+) \.\.\. ok$",private,re.M)==["diffuse_roughness::tests::r92_diffuse_roughness_private_binding_scalar_limits"]
assert len(re.findall(r"^running 1 test$",private,re.M))==1
assert len(re.findall(r"^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in [0-9.]+s$",private,re.M))==1
assert not re.search(r"^test result: FAILED",private,re.M)
print("R92_GPU_CORRECTED_PROOF_PASS compile=0 runtime=0 primary_raw=409 primary_bytes=7077888 old_raw_literal=312 new_raw=97 old_gap_charts=30 healthy_charts=6 grouped=4 actual_typed=59 primary_markers=114 retained_r90_actual=350 retained_r90_typed=71 historical_r91_raw=272 historical_r55_raw=72 private=1 software_vulkan_only=true")
PY
