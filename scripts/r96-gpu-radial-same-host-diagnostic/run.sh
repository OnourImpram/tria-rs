#!/usr/bin/env bash
# One same-host diagnostic only: ordinary frozen radial subset on exact two
# sources; does not rerun any full old, desired, R95 native or Web selector.
set -Eeuo pipefail
proof="${1:?proof directory}"
helper="${2:?exact helper HEAD}"
root="$(git rev-parse --show-toplevel)"
cd "$root"
owner="$root/scripts/r96-gpu-radial-same-host-diagnostic"
test "$(git rev-parse HEAD)" = "$helper"
test -n "${RUNNER_TEMP:-}"
export LC_ALL=C GIT_NO_LAZY_FETCH=1 GIT_OPTIONAL_LOCKS=0
mkdir -p "$proof"; proof="$(realpath "$proof")"
tmp="$RUNNER_TEMP/r96-radial-same-host"
test ! -e "$tmp"
mkdir -p "$tmp"
old="$tmp/old"; current="$tmp/current"
manifest=crates/tria-wgpu/Cargo.toml
suffix="$owner/diagnostic-suffix.rs"
support=crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs
testname=r96_view_depth_fog_radial_same_host_diagnostic
generated="crates/tria-wgpu/tests/$testname.rs"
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
  [[ "$(cat "$proof/$1.exit")" = "$2" && "$(cat "$proof/$1-tee.exit")" = 0 ]]
}
capture archived python3 -B "$owner/verify.py" --history
require archived 0
capture rustc rustc -vV
capture cargo cargo --version
capture package-versions dpkg-query -W -f='${binary:Package}\t${Version}\n' libvulkan1 mesa-vulkan-drivers vulkan-tools
capture icd python3 -B "$owner/select-icd.py" "$proof/icd.json"
for n in rustc cargo package-versions icd; do require "$n" 0; done
grep -Fx 'release: 1.101.0' "$proof/rustc.log"
grep -Fx 'commit-hash: 4fe83d837d4fb63f0c49e9bf5c74ea07cb8ced25' "$proof/rustc.log"
grep -Fx $'mesa-vulkan-drivers:amd64\t25.2.8-0ubuntu0.24.04.5' "$proof/package-versions.log"
export VK_ICD_FILENAMES="$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["path"])' "$proof/icd.json")"
export VK_DRIVER_FILES="$VK_ICD_FILENAMES" WGPU_BACKEND=vulkan
export XDG_RUNTIME_DIR="$tmp/xdg";mkdir -m 700 "$XDG_RUNTIME_DIR"
printf 'VK_ICD_FILENAMES=%s\nVK_DRIVER_FILES=%s\nWGPU_BACKEND=%s\n' "$VK_ICD_FILENAMES" "$VK_DRIVER_FILES" "$WGPU_BACKEND" >"$proof/vulkan-env.txt"
capture vulkaninfo vulkaninfo --summary;require vulkaninfo 0
capture cpu lscpu -J;require cpu 0
host_witness() {
  uname -a
  sha256sum /proc/sys/kernel/random/boot_id
}
capture host-before host_witness; require host-before 0
capture old-attach git worktree add --detach "$old" bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79
capture current-attach git worktree add --detach "$current" b05e8f90a4636aa6d782eca81d97be64c9bf6cf1
require old-attach 0;require current-attach 0
capture old-source-before python3 -B "$owner/verify.py" --source old --worktree "$old"
capture current-source-before python3 -B "$owner/verify.py" --source current --worktree "$current"
require old-source-before 0;require current-source-before 0
# Exactly one locked registry fetch; both true integration-test selectors offline.
capture fetch cargo fetch --locked --manifest-path "$current/$manifest";require fetch 0
run_pair() {
  local role="$1" tree="$2" expected="$3"
  test ! -e "$tree/$generated"
  mkdir -p "$proof/$role/raw"
  # Preserve every exact tracked support byte as prefix. Only this temporary
  # untracked test target is created, and only after the clean source guard.
  cat "$tree/$support" "$suffix" >"$tree/$generated"
  printf '%s  %s\n' "$expected" "$tree/$generated" | sha256sum --strict -c -
  cp "$tree/$generated" "$proof/$role-generated.rs"
  capture "$role-runtime" env CARGO_TARGET_DIR="$tmp/$role-target" TRIA_R96_VIEW_DEPTH_FOG_EVIDENCE="$proof/$role/raw" CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 cargo test --locked --offline --manifest-path "$tree/$manifest" --test "$testname" "$testname" -- --ignored --exact --show-output --test-threads=1
  rm "$tree/$generated"
  capture "$role-source-after" python3 -B "$owner/verify.py" --source "$role" --worktree "$tree"
}
# Collect both independent sources even when a selected runtime fails.
run_pair old "$old" d77dad62e69f44d1fbac58cbb494c361d4640eb7511fd0c970632fc2069e32d5
run_pair current "$current" c4adde2acb1f1a7dde5e367247bb3c9d35de6009e629829521069e34b189b3d4
require old-source-after 0;require current-source-after 0
cmp "$proof/old-source-before.log" "$proof/old-source-after.log"
cmp "$proof/current-source-before.log" "$proof/current-source-after.log"
capture old-remove git worktree remove "$old"
capture current-remove git worktree remove "$current"
capture host-after host_witness
require old-remove 0;require current-remove 0;require host-after 0
cmp "$proof/host-before.log" "$proof/host-after.log"
test -z "$(git status --porcelain --untracked-files=all)"
capture diagnostic-guard python3 -B "$owner/verify.py" --proof "$proof"
require old-runtime 0;require current-runtime 0;require diagnostic-guard 0
cp "$proof/diagnostic-guard.log" "$proof/diagnostic-receipt.json"
python3 -B - "$proof/diagnostic-receipt.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]))
assert p["schema"]=="tria-r96-gpu-radial-same-host-diagnostic-v1" and p["sameHostExact"] and len(p["oldRaw"])==len(p["currentRaw"])==28 and not p["sameHostChanged"] and not p["knownStableChanged"] and len(p["knownArchived14"])==14
assert p["diagnosticOnly"] and not p["fullCorrectedPassClaim"] and not p["causalClaim"] and p["softwareVulkanOnly"]
print("R96_GPU_RADIAL_SAME_HOST_DIAGNOSTIC_PASS same_host_raw_exact=28 stable_archived_exact=14 previously_divergent=14 ordinary_only=true prior_failure_preserved=true")
PY
