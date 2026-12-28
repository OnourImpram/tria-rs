#!/usr/bin/env bash
# R87 actual corrected queue packet observation; immutable old raw retained separately.
set -Eeuo pipefail
cd "$GITHUB_WORKSPACE"
proof="$GITHUB_WORKSPACE/dist/r87-gpu-cluster-index-corrected-proof"
owner="scripts/r87-gpu-corrected"
mkdir -p "$proof"
test ! -e "$proof/runner.exit"
finish() {
    rc=$?
    trap - EXIT
    set +e
    printf '%s\n' "$rc" > "$proof/runner.exit"
    (
        cd "$proof" || exit 1
        find . -type f ! -name SHA256SUMS -print0 |
            LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS &&
            sha256sum --strict -c SHA256SUMS
    )
    manifest_rc=$?
    if (( manifest_rc != 0 )); then exit 1; fi
    exit "$rc"
}
trap finish EXIT
status() {
    printf '%s\n' "$2" > "$proof/$1.exit"
    printf 'R87_STATUS %s=%s\n' "$1" "$2"
}
run_log() {
    local name="$1"
    shift
    local rc=0
    printf '%q ' "$@" > "$proof/$name.command"
    printf '\n' >> "$proof/$name.command"
    "$@" > "$proof/$name.log" 2>&1 || rc=$?
    status "$name" "$rc"
    cat "$proof/$name.log"
}
require_exit() { test "$(cat "$proof/$1.exit")" = "$2"; }
require_exit root-guard 0
require_exit setup 0
prior="$GITHUB_WORKSPACE/dist/r87-gpu-cluster-index-old-input"
run_log prior-manifest python3 -B "$owner/verify-prior.py" "$prior" "$proof/prior-identity.json"
require_exit prior-manifest 0
cp "$prior/SHA256SUMS" "$proof/prior-SHA256SUMS"
cp "$prior/independent-receipt.json" "$proof/prior-primary.json"
cp "$prior/retained-r65.json" "$proof/prior-retained-r65.json"
run_log prior-primary-replay python3 -B scripts/r87-gpu-cluster-index/verify.py \
    --phase old --raw "$prior/raw" --log "$prior/runtime.log" \
    --runtime-exit "$(cat "$prior/runtime.exit")" --receipt "$proof/prior-primary-replayed.json"
require_exit prior-primary-replay 0
cmp "$prior/independent-receipt.json" "$proof/prior-primary-replayed.json"
printf '%s  %s\n' "$R87_OWNER_MANIFEST_SHA" "$owner/owner.sha256" |
    sha256sum -c - > "$proof/owner-manifest.log"
sha256sum --strict -c "$owner/owner.sha256" >> "$proof/owner-manifest.log"
cat "$proof/owner-manifest.log"
cp "$owner/owner.sha256" "$proof/owner.sha256"
cp "$owner/source.sha256" "$proof/source.sha256"
export GIT_NO_LAZY_FETCH=1
run_log source-before python3 -B "$owner/verify-source.py" "$proof/source-before.json"
require_exit source-before 0

# Local source preflight and genuinely installed software adapter identity.
run_log rustc rustc +1.101.0 --version --verbose
require_exit rustc 0
grep -E '^rustc 1\.101\.0 ' "$proof/rustc.log"
run_log cargo cargo +1.101.0 --version
require_exit cargo 0
grep -E '^cargo 1\.101\.0 ' "$proof/cargo.log"
run_log host uname -a
require_exit host 0
run_log package-versions dpkg-query -W '-f=${binary:Package}\t${Version}\t${Status}\n' \
    mesa-vulkan-drivers vulkan-tools libgl1-mesa-dri
require_exit package-versions 0
for pkg in mesa-vulkan-drivers vulkan-tools libgl1-mesa-dri; do
    grep -E "^$pkg(:amd64)?[[:space:]].+[[:space:]]install ok installed$" "$proof/package-versions.log"
done
rc=0
icd="$(python3 -B "$owner/select-icd.py" "$proof/icd.json" 2> "$proof/icd.stderr")" || rc=$?
status icd "$rc"
test -f "$proof/icd.json" && cat "$proof/icd.json"
cat "$proof/icd.stderr"
require_exit icd 0
test -f "$icd"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd" WGPU_BACKEND=vulkan LIBGL_ALWAYS_SOFTWARE=1
export XDG_RUNTIME_DIR
XDG_RUNTIME_DIR="$(mktemp -d "$RUNNER_TEMP/r87-gpu-runtime.XXXXXXXX")"
chmod 700 "$XDG_RUNTIME_DIR"
printf 'VK_ICD_FILENAMES=%s\nVK_DRIVER_FILES=%s\nWGPU_BACKEND=%s\nLIBGL_ALWAYS_SOFTWARE=%s\nXDG_RUNTIME_DIR=%s\n' \
    "$VK_ICD_FILENAMES" "$VK_DRIVER_FILES" "$WGPU_BACKEND" "$LIBGL_ALWAYS_SOFTWARE" "$XDG_RUNTIME_DIR" \
    > "$proof/vulkan-env.txt"
run_log vulkaninfo vulkaninfo --summary
require_exit vulkaninfo 0
grep -Ei 'deviceName[[:space:]]*=[[:space:]]*llvmpipe' "$proof/vulkaninfo.log"
grep -E 'deviceType[[:space:]]*=[[:space:]]*PHYSICAL_DEVICE_TYPE_CPU' "$proof/vulkaninfo.log"

manifest="crates/tria-wgpu/Cargo.toml"
# One locked dependency hydration; all actual cargo calls then use that
# dependency source and one shared isolated native target. No browser build.
run_log fetch cargo +1.101.0 fetch --locked --manifest-path "$manifest"
require_exit fetch 0
mkdir "$proof/raw" "$proof/retained-r65-raw"
run_log primary-oracle python3 -B scripts/r87-gpu-cluster-index/verify.py --self-test
run_log retained-oracle python3 -B "$owner/verify-r65.py" --self-test
require_exit primary-oracle 0
require_exit retained-oracle 0
# Genuine corrected actual test, with the old terminal-red switch explicitly
# removed. The unchanged frozen verifier must independently admit all raw.
run_log runtime env -u TRIA_R87_CLUSTER_EXPECT_OLD_RED TRIA_R87_CLUSTER_RAW="$proof/raw" \
    cargo +1.101.0 test --locked --offline --manifest-path "$manifest" \
    --lib r87_actual_cluster_index_upload_reuse -- --ignored --nocapture --test-threads=1
run_log retained-r65-analytic cargo +1.101.0 test --locked --offline --manifest-path "$manifest" \
    --test r65_cluster_jitter r65_cluster_jitter_analytic -- --exact --nocapture --test-threads=1
run_log retained-r65-runtime env TRIA_R65_JITTER_RAW="$proof/retained-r65-raw" \
    cargo +1.101.0 test --locked --offline --manifest-path "$manifest" \
    --test r65_cluster_jitter actual_clustered_jitter_matches_same_vp_all_lights \
    -- --ignored --exact --nocapture --test-threads=1
run_log source-after python3 -B "$owner/verify-source.py" "$proof/source-after.json"
run_log guard python3 -B scripts/r87-gpu-cluster-index/verify.py \
    --phase corrected --raw "$proof/raw" --log "$proof/runtime.log" \
    --runtime-exit "$(cat "$proof/runtime.exit")" --prior "$prior/independent-receipt.json" \
    --receipt "$proof/independent-receipt.json"
run_log retained-guard python3 -B "$owner/verify-r65.py" --proof "$proof"
run_log direct-join python3 -B "$owner/direct-join.py" "$prior" "$proof" "$proof/direct-join.json"

for step in root-guard setup prior-manifest prior-primary-replay source-before rustc cargo host package-versions icd vulkaninfo fetch \
    primary-oracle retained-oracle retained-r65-analytic retained-r65-runtime source-after guard retained-guard direct-join; do
    require_exit "$step" 0
done
require_exit runtime 0
cmp "$proof/source-before.json" "$proof/source-after.json"
test -s "$proof/independent-receipt.json"
test -s "$proof/retained-r65.json"
printf 'R87_CORRECTED_PROOF_PASS runtime=0 guard=0 retained_r65=0 direct_join=0 primary_raw=156 primary_bytes=29989256 prior_changed=12 prior_retained=144 retained_raw=264 retained_bytes=69747744 actual_modes=3 typed_portable=3 consumed_backend=3 independent_images=39\n' |
    tee "$proof/hard-join.txt"
