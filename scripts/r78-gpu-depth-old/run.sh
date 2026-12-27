#!/usr/bin/env bash
# R78 genuine ordinary static depth-only old gap + exact intended missing native API.
set -euo pipefail
test "$#" = 1
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
H="$ROOT/scripts/r78-gpu-depth-old"; E=$(realpath -m "$1")
test ! -e "$E"; mkdir -p "$E/raw"
manifest(){ (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){ local name=$1 rc=0; shift; "$@" > "$E/$name.log" 2>&1 || rc=$?; printf '%s\n' "$rc" > "$E/$name.exit"; printf 'R78_GPU_DEPTH_COMMAND %s exit=%s\n' "$name" "$rc"; tail -5 "$E/$name.log" || true; }
parent(){ git cat-file -p "$1" | sed -n '/^$/,$d;s/^parent //p'; }
{
    test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?exact actual helper}"
    test -z "$(git status --porcelain --untracked-files=no)"
    accepted=${TRIA_R78_ACCEPTED_MAIN:?exact accepted R77}
    test_commit=${TRIA_R78_TEST_COMMIT:?canonical frozen test commit}
    test "$accepted" = 860977d59977eb43b973dde5b2b6e5995aa0b95c
    test "$(git rev-parse "$accepted^{tree}")" = fd949c44a2362553485cae86de718d832626a163
    test "$(parent HEAD)" = "$test_commit"
    test "$(git rev-parse "$test_commit^{tree}")" = "${TRIA_R78_TEST_TREE:?canonical frozen test tree}"
    test "$(parent "$test_commit")" = "$accepted"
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
capture actual env TRIA_R78_EXPECT_OLD_RED=1 TRIA_R78_GPU_DEPTH_EVIDENCE="$E/raw" "${P[@]}" --test r78_gpu_depth_only_legacy r78_gpu_depth_only_legacy -- --ignored --exact --nocapture --test-threads=1
capture compile "${P[@]}" --test r78_gpu_depth_only_desired --no-run
capture guard python3 -B "$H/verify.py" --phase legacy --log "$E/actual.log" --raw "$E/raw" --exit "$(cat "$E/actual.exit")" --compile-log "$E/compile.log" --compile-exit "$(cat "$E/compile.exit")" --out "$E/receipt.json"
for n in pure actual compile guard; do printf '%s=%s\n' "$n" "$(cat "$E/$n.exit")"; done | tee "$E/terminal.txt"
test "$(cat "$E/actual.exit")" = 101
test "$(cat "$E/compile.exit")" = 101
test "$(cat "$E/guard.exit")" = 0
