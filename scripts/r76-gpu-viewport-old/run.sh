#!/usr/bin/env bash
# Exact old R76 GPU viewport capability gap; real renderer, no synthesized evidence.
set -euo pipefail
test "$#" = 1
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
H="$ROOT/scripts/r76-gpu-viewport-old"; E=$(realpath -m "$1")
test ! -e "$E"; mkdir -p "$E/raw"
manifest(){ (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){
    local name=$1 rc=0; shift
    "$@" > "$E/$name.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$E/$name.exit"
    printf 'R76_GPU_VIEWPORT_COMMAND %s exit=%s\n' "$name" "$rc"
    tail -5 "$E/$name.log" || true
}
parent(){ git cat-file -p "$1" | sed -n '/^$/,$d;s/^parent //p'; }
{
    test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?actual helper identity}"
    test -z "$(git status --porcelain --untracked-files=no)"
    accepted=${TRIA_R76_ACCEPTED_MAIN:?accepted R75 exact main}; test_tree=${TRIA_R76_TEST_TREE:?frozen canonical test tree}; test_commit=${TRIA_R76_TEST_COMMIT:?frozen canonical test commit}
    test "$(parent HEAD)" = "$test_commit"
    test "$(git rev-parse "$test_commit^{tree}")" = "$test_tree"
    test "$(parent "$test_commit")" = "$accepted"
    test "$(git rev-parse "$accepted^{tree}")" = "${TRIA_R76_ACCEPTED_TREE:?accepted R75 exact tree}"
    for oid in HEAD "$test_commit" "$accepted"; do git rev-parse "$oid"; git cat-file -p "$oid" | sed -n '1,2p'; done
    sha256sum -c "$H/source-and-helper.sha256"
    test "${RUSTUP_TOOLCHAIN:?pinned compiler}" = 1.101.0
    rustc --version --verbose; cargo --version
    test "${WGPU_BACKEND:?actual backend}" = vulkan
    test -f "${VK_ICD_FILENAMES:?actual ICD}"
    case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) exit 1;; esac
    sha256sum "$VK_ICD_FILENAMES"; dpkg-query -W mesa-vulkan-drivers libvulkan1
} > "$E/source-and-tools.log" 2>&1
cp "$H/source-and-helper.sha256" "$E/source-and-helper.sha256"
capture pure python3 -B "$H/verify.py" --pure
test "$(cat "$E/pure.exit")" = 0
export CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture actual env TRIA_R76_EXPECT_OLD_RED=1 TRIA_R76_GPU_VIEWPORT_EVIDENCE="$E/raw" "${P[@]}" --test r76_gpu_display_viewport_legacy r76_gpu_display_viewport_legacy -- --ignored --exact --nocapture --test-threads=1
capture compile "${P[@]}" --test r76_gpu_display_viewport_desired --no-run
capture guard python3 -B "$H/verify.py" --phase legacy --log "$E/actual.log" --raw "$E/raw" --exit "$(cat "$E/actual.exit")" --compile-log "$E/compile.log" --compile-exit "$(cat "$E/compile.exit")" --out "$E/receipt.json"
for name in pure actual compile guard; do printf '%s=%s\n' "$name" "$(cat "$E/$name.exit")"; done | tee "$E/terminal.txt"
test "$(cat "$E/actual.exit")" = 101
test "$(cat "$E/compile.exit")" = 101
test "$(cat "$E/guard.exit")" = 0
