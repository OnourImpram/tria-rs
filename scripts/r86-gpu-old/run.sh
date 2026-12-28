#!/usr/bin/env bash
# Source-bound dedicated R86 old lane. No source write/overlay/provider fetch.
set -Eeuo pipefail
cd "$GITHUB_WORKSPACE"
proof="$GITHUB_WORKSPACE/dist/r86-gpu-depth-capture-old-proof"
owner="scripts/r86-gpu-old"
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
            sha256sum -c SHA256SUMS
    )
    manifest_rc=$?
    if (( manifest_rc != 0 )); then exit 1; fi
    exit "$rc"
}
trap finish EXIT
write_status() {
    printf '%s\n' "$2" > "$proof/$1.exit"
    printf 'R86_STATUS %s=%s\n' "$1" "$2"
}
run_log() {
    local name="$1"
    shift
    local rc=0
    "$@" > "$proof/$name.log" 2>&1 || rc=$?
    write_status "$name" "$rc"
    cat "$proof/$name.log"
}
require_exit() {
    test "$(cat "$proof/$1.exit")" = "$2"
}
test "$(cat "$proof/root-guard.exit")" = 0
test "$(cat "$proof/setup.exit")" = 0
printf '%s  %s\n' "$R86_OWNER_MANIFEST_SHA" "$owner/owner.sha256" |
    sha256sum -c - > "$proof/owner-manifest.log"
sha256sum -c "$owner/owner.sha256" >> "$proof/owner-manifest.log"
cat "$proof/owner-manifest.log"
cp "$owner/owner.sha256" "$proof/owner.sha256"
cp "$owner/source.sha256" "$proof/source.sha256"
cp "$owner/r74-prior.json" "$proof/r74-prior.json"
export GIT_NO_LAZY_FETCH=1
run_log source-before python3 -B "$owner/verify-source.py" "$proof/source-before.json"
require_exit source-before 0
run_log official python3 -B "$owner/verify-official.py" \
    "$GITHUB_WORKSPACE/dist/r86-official-three-188/three-0.188.0.tgz" "$proof/official-source.json"
require_exit official 0

# Actual runner identity and package/ICD facts are saved before native compile.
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
write_status icd "$rc"
cat "$proof/icd.json" "$proof/icd.stderr"
require_exit icd 0
test -f "$icd"
export VK_ICD_FILENAMES="$icd"
export VK_DRIVER_FILES="$icd"
export WGPU_BACKEND=vulkan
export LIBGL_ALWAYS_SOFTWARE=1
export XDG_RUNTIME_DIR
XDG_RUNTIME_DIR="$(mktemp -d "$RUNNER_TEMP/r86-gpu-runtime.XXXXXXXX")"
chmod 700 "$XDG_RUNTIME_DIR"
printf 'VK_ICD_FILENAMES=%s\nVK_DRIVER_FILES=%s\nWGPU_BACKEND=%s\nLIBGL_ALWAYS_SOFTWARE=%s\nXDG_RUNTIME_DIR=%s\n' \
    "$VK_ICD_FILENAMES" "$VK_DRIVER_FILES" "$WGPU_BACKEND" "$LIBGL_ALWAYS_SOFTWARE" "$XDG_RUNTIME_DIR" \
    > "$proof/vulkan-env.txt"
run_log vulkaninfo vulkaninfo --summary
require_exit vulkaninfo 0
grep -Ei 'deviceName[[:space:]]*=[[:space:]]*llvmpipe' "$proof/vulkaninfo.log"
grep -E 'deviceType[[:space:]]*=[[:space:]]*PHYSICAL_DEVICE_TYPE_CPU' "$proof/vulkaninfo.log"

manifest="crates/tria-wgpu/Cargo.toml"
mkdir "$proof/raw" "$proof/retained-r74"
# Compile the genuinely absent explicit API only. Keep JSON diagnostics and
# stderr separate, never patch/remove an immutable fixture registration.
rc=0
cargo +1.101.0 test --locked --manifest-path "$manifest" \
    --test r86_gpu_depth_capture_desired --no-run --message-format=json \
    > "$proof/compile.jsonl" 2> "$proof/compile.stderr" || rc=$?
write_status compile "$rc"
cat "$proof/compile.stderr"
python3 -B - "$proof/compile.jsonl" <<'PY'
import json,sys
for line in open(sys.argv[1],encoding="utf-8"):
    msg=json.loads(line)
    if msg.get("reason")=="compiler-message" and msg["message"]["level"]=="error":
        print(msg["message"].get("rendered") or msg["message"]["message"])
PY
require_exit compile 101
run_log runtime env TRIA_R86_GPU_DEPTH_EVIDENCE="$proof/raw" TRIA_R86_GPU_DEPTH_EXPECT_OLD_RED=1 \
    cargo +1.101.0 test --locked --manifest-path "$manifest" \
    --test r86_gpu_depth_capture_legacy -- --ignored --nocapture --test-threads=1
run_log graph env TRIA_R86_GPU_DEPTH_EVIDENCE="$proof/raw" \
    cargo +1.101.0 test --locked --manifest-path "$manifest" \
    --lib r86_ordinary_depth_graph_has_no_export -- --ignored --nocapture --test-threads=1
# Exact existing adjacent routes; neither is an unavailable R86 depth API.
run_log retained-r55 cargo +1.101.0 test --locked --manifest-path "$manifest" \
    --lib r55_screen_refraction_ -- --ignored --nocapture --test-threads=1
run_log retained-r74 env TRIA_R74_CAPTURE_RAW_DIR="$proof/retained-r74" \
    cargo +1.101.0 test --locked --manifest-path "$manifest" \
    --test r74_display_capture_desired -- --ignored --nocapture --test-threads=1
run_log source-after python3 -B "$owner/verify-source.py" "$proof/source-after.json"
run_log guard python3 -B scripts/r86-gpu-depth-capture/verify-depth.py \
    --lane old --raw "$proof/raw" \
    --runtime-log "$proof/runtime.log" --runtime-exit "$(cat "$proof/runtime.exit")" \
    --graph-log "$proof/graph.log" --graph-exit "$(cat "$proof/graph.exit")" \
    --compile-log "$proof/compile.jsonl" --compile-exit "$(cat "$proof/compile.exit")" \
    --receipt "$proof/independent-receipt.json"
run_log retained-guard python3 -B "$owner/verify-retained.py" "$proof" \
    "$proof/retained-r55.log" "$proof/retained-r74.log" "$proof/r74-prior.json" "$proof/retained.json"

# One fail-closed hard join. No continue-on-error, no synthetic captured depth.
for step in root-guard setup source-before official rustc cargo host package-versions icd vulkaninfo graph retained-r55 retained-r74 source-after guard retained-guard; do
    require_exit "$step" 0
done
require_exit compile 101
require_exit runtime 101
cmp "$proof/source-before.json" "$proof/source-after.json"
test -s "$proof/independent-receipt.json"
test -s "$proof/retained.json"
printf 'R86_OLD_PROOF_PASS compile=101 runtime=101 graph=0 guard=0 retained_r55=3 retained_r74_raw=19 primary_raw=87 actual_old_captures=0\n' |
    tee "$proof/hard-join.txt"
