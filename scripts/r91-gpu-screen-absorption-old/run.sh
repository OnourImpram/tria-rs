#!/usr/bin/env bash
# Genuine R91 old native Full1 absorption proof; no desired API execution.
set -Eeuo pipefail
proof="${1:?proof directory}"
official="${2:?official tar}"
helper="${3:?exact workflow head}"
owner=scripts/r91-gpu-screen-absorption-old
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
for name in owner.sha256 source-pins.json prior-official-origin.json; do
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
# Verify actual inner bytes against the exact previously admitted R90 source
# receipt. Common producer has its own actual provider provenance.
capture official-inner python3 -B - "$official" "$owner/prior-official-origin.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
tar=Path(sys.argv[1]).read_bytes();p=json.loads(Path(sys.argv[2]).read_bytes())
assert p["schema"]=="tria-r91-official-r188-prior-origin-v1"
assert (p["priorRun"],p["priorProducerJob"],p["priorArtifact"],p["priorConclusion"])==(52436246849,162207927296,18109590994,"success")
assert p["currentSharedArtifact"]=="r91-official-three-188" and p["currentSharedProducer"]=="r188-shared-source"
assert p["priorInner"]=={"bytes":len(tar),"sha256":hashlib.sha256(tar).hexdigest()}=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
print("R91_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394")
PY
require official-inner 0
grep -Fx 'R91_OFFICIAL_PRIOR_INNER_EXACT bytes=4490394' "$proof/official-inner.log"
printf 'r91-official-three-188/three-0.188.0.tgz\n' >"$proof/official-artifact.txt"
capture pure-oracle python3 -B scripts/r91-gpu-screen-absorption/verify.py --self-test
require pure-oracle 0
grep -Fx 'R91_SCREEN_ABSORPTION_PURE_PASS panels=15 bent=6 denials=28 negative=6 actual_runtime=false' "$proof/pure-oracle.log"

# One locked dependency fetch, seven exact and isolated offline selectors.
# Compile old API absence separately; existing optics and independent baked
# references are actual genuine old, not invented new typed results.
capture fetch cargo fetch --locked --manifest-path "$manifest"
require fetch 0
mkdir -p "$proof/raw" "$proof/retained-r55"
capture compile cargo check --locked --offline --manifest-path "$manifest" --test r91_gpu_screen_absorption_api --message-format=json
capture runtime env TRIA_R91_SCREEN_ABSORPTION_EVIDENCE="$proof/raw" cargo test --locked --offline --manifest-path "$manifest" --test r91_gpu_screen_absorption_legacy r91_gpu_screen_absorption_legacy -- --ignored --exact --show-output --test-threads=1
capture r55-color env TRIA_R55_GLASS_EVIDENCE="$proof/retained-r55" cargo test --locked --offline --manifest-path "$manifest" --test r55_screen_refraction_gpu r55_native_screen_refraction_independent_color_and_energy -- --ignored --exact --show-output --test-threads=1
capture r55-fallback env TRIA_R55_GLASS_EVIDENCE="$proof/retained-r55" cargo test --locked --offline --manifest-path "$manifest" --test r55_screen_refraction_gpu r55_native_screen_refraction_exact_legacy_fallback -- --ignored --exact --show-output --test-threads=1
capture r55-lifecycle cargo test --locked --offline --manifest-path "$manifest" --lib gpu::r54_static_bundle_tests::r55_screen_refraction_bundle_depth_and_lifecycle -- --ignored --exact --show-output --test-threads=1
capture r55-shadow cargo test --locked --offline --manifest-path "$manifest" --lib gpu::r54_static_bundle_tests::r55_screen_refraction_retains_real_shadow_receiver -- --ignored --exact --show-output --test-threads=1
capture r55-modes cargo test --locked --offline --manifest-path "$manifest" --lib gpu::r54_static_bundle_tests::r55_screen_refraction_unsupported_modes_allocate_no_snapshot -- --ignored --exact --show-output --test-threads=1
capture primary-guard python3 -B scripts/r91-gpu-screen-absorption/verify.py --phase old \
  --raw "$proof/raw" --compile-log "$proof/compile.log" --compile-exit "$proof/compile.exit" \
  --runtime-log "$proof/runtime.log" --runtime-exit "$proof/runtime.exit" --official-tar "$official" \
  --r55-raw "$proof/retained-r55" \
  --r55-color-log "$proof/r55-color.log" --r55-color-exit "$proof/r55-color.exit" \
  --r55-fallback-log "$proof/r55-fallback.log" --r55-fallback-exit "$proof/r55-fallback.exit" \
  --r55-lifecycle-log "$proof/r55-lifecycle.log" --r55-lifecycle-exit "$proof/r55-lifecycle.exit" \
  --r55-shadow-log "$proof/r55-shadow.log" --r55-shadow-exit "$proof/r55-shadow.exit" \
  --r55-modes-log "$proof/r55-modes.log" --r55-modes-exit "$proof/r55-modes.exit"
capture source-after python3 -B "$owner/verify-source.py" "$helper"

# Preserve and hard require all genuine old and current retained statuses.
require compile 101
for name in runtime r55-color r55-fallback r55-lifecycle r55-shadow r55-modes primary-guard source-after; do require "$name" 0; done
cp "$proof/source-after.log" "$proof/source-after.json"
cmp "$proof/source-before.json" "$proof/source-after.json"
cp "$proof/primary-guard.log" "$proof/primary-receipt.json"
python3 -B - "$proof" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);a=json.loads((p/"primary-receipt.json").read_bytes());r=a["retainedR55"]
assert a["schema"]=="tria-r91-native-gpu-screen-absorption-actual-v1" and a["phase"]=="old"
assert a["compile"]["exit"]==101 and a["runtime"]["exit"]==0 and a["rawCount"]==201 and a["rawBytes"]==3271712
assert a["oldGapPanels"]==10 and a["healthyPanels"]==5 and a["bentChoices"]==6 and a["positiveReflection"]==2 and a["validFallback"]==10
assert a["oldNoCallPairs"]==28 and a["actualTypedDenials"]==0 and a["markerCount"]==69 and a["prior"] is None
assert r["rawCount"]==72 and r["rawBytes"]==3801888 and len(r["privateMarkers"])==3
assert len(r["colorMarkers"])==19 and len(r["fallbackMarkers"])==24
print("R91_GPU_OLD_PROOF_PASS compile=101 runtime=0 primary_raw=201 primary_bytes=3271712 old_gap_panels=10 healthy_panels=5 bent=6 reflection=2 fallback=10 old_no_call_pairs=28 primary_markers=69 retained_r55_actual=72 retained_r55_bytes=3801888 retained_r55_private=3 software_vulkan_only=true")
PY
