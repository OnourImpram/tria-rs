#!/usr/bin/env bash
# R69 explicit native baked-lightmap old scope. Exact test-only source, no product.
set -euo pipefail
test "$#" -eq 1
E=$(realpath -m "$1")
H=$(realpath scripts/r69-baked-lightmap-old)
ROOT=$(pwd -P)
test ! -e "$E"
mkdir -p "$E/cpu-raw" "$E/gpu-raw"
finish() {
    local status=$?
    trap - EXIT
    set +e
    python3 -B "$H/verify-old-manifest.py" --root "$E" --source "$ROOT" \
        --pins "$H/source-and-helper.sha256" --out "$E/scope-manifest.json"
    local proof=$?
    if [[ "$status" != 0 ]]; then exit "$status"; fi
    exit "$proof"
}
trap finish EXIT
capture() {
    local stem=$1 rc
    shift
    set +e
    "$@" > "$E/$stem.log" 2>&1
    rc=$?
    set -e
    printf '%s\n' "$rc" > "$E/$stem.exit"
    printf 'R69_BAKED_OLD_COMMAND %s exit=%s\n' "$stem" "$rc"
    # Cargo JSON output can be long; retain literal complete log.
    if [[ "$stem" != desired ]]; then tail -5 "$E/$stem.log" || true; fi
}
: "${GITHUB_SHA:?missing exact hosted helper SHA}"
: "${TRIA_R69_TEST_SOURCE_COMMIT:?missing exact test-only commit}"
: "${TRIA_R69_TEST_SOURCE_TREE:?missing exact test-only tree}"
: "${TRIA_R69_BASE_COMMIT:?missing exact accepted parent}"
: "${TRIA_R69_BASE_TREE:?missing exact accepted tree}"
printf 'helper=%s\ntest=%s\ntestTree=%s\nbase=%s\nbaseTree=%s\n' "$GITHUB_SHA" \
    "$TRIA_R69_TEST_SOURCE_COMMIT" "$TRIA_R69_TEST_SOURCE_TREE" \
    "$TRIA_R69_BASE_COMMIT" "$TRIA_R69_BASE_TREE" > "$E/expected-source.txt"
printf 'helper=%s\ntest=%s\ntestTree=%s\nbase=%s\nbaseTree=%s\n' "$(git rev-parse HEAD)" \
    "$(git rev-parse HEAD^)" "$(git rev-parse 'HEAD~1^{tree}')" \
    "$(git rev-parse HEAD^^)" "$(git rev-parse 'HEAD~2^{tree}')" > "$E/source-identity.txt"
git rev-parse 'HEAD^{tree}' > "$E/helper-tree.txt"
capture identity-check cmp "$E/expected-source.txt" "$E/source-identity.txt"
test "$(cat "$E/identity-check.exit")" = 0
test -z "$(git status --porcelain --untracked-files=no)"
cp "$H/source-and-helper.sha256" "$E/source-pins.sha256"
capture source-check sha256sum -c "$H/source-and-helper.sha256"
test "$(cat "$E/source-check.exit")" = 0
capture synthetic python3 -B "$H/self-test-verifier.py"
test "$(cat "$E/synthetic.exit")" = 0
: "${RUNNER_TEMP:?missing hosted runner temp}"
: "${CARGO_TARGET_DIR:?missing isolated target directory}"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r69-baked-lightmap-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"
cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r69_gpu_baked_lightmap_legacy)
# Complete independent native actual lanes even if an earlier selected case
# fails unexpectedly, preserving the exact partial raw for diagnosis.
capture cpu env -u TRIA_R69_EXPECT_OLD_RED TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/cpu-raw" \
    "${P[@]}" r69_baked_lightmap_cpu_reference -- --exact --nocapture --test-threads=1
capture gpu env TRIA_R69_EXPECT_OLD_RED=1 TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/gpu-raw" \
    "${P[@]}" r69_gpu_baked_lightmap_legacy -- --ignored --exact --nocapture --test-threads=1
# Compile only the future API contract separately; never let missing API
# make the executable old CPU/GPU baseline itself non-runnable.
capture desired cargo +1.101.0 check --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml \
    --test r69_gpu_baked_lightmap_desired --message-format=json
capture guard python3 -B "$H/verify-r69-gpu-baked-lightmap.py" --phase old \
    --cpu-exit "$(cat "$E/cpu.exit")" --gpu-exit "$(cat "$E/gpu.exit")" \
    --cpu-log "$E/cpu.log" --gpu-log "$E/gpu.log" --cpu-raw "$E/cpu-raw" --gpu-raw "$E/gpu-raw" \
    --out "$E/verified.json"
printf 'R69_BAKED_OLD cpu=%s gpu=%s desired=%s guard=%s\n' \
    "$(cat "$E/cpu.exit")" "$(cat "$E/gpu.exit")" "$(cat "$E/desired.exit")" "$(cat "$E/guard.exit")" | tee "$E/terminal.txt"
test "$(cat "$E/cpu.exit")" = 0 && test "$(cat "$E/gpu.exit")" = 101 && \
    test "$(cat "$E/desired.exit")" = 101 && test "$(cat "$E/guard.exit")" = 0
