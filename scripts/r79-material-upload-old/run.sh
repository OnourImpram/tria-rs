#!/usr/bin/env bash
# Actual native logical material upload baseline; no render product change.
set -euo pipefail
test "$#" = 1
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
H="$ROOT/scripts/r79-material-upload-old"; E=$(realpath -m "$1")
test ! -e "$E"; mkdir -p "$E/raw"
manifest(){ (cd "$E" && find . -type f ! -path ./SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){ local name=$1 rc=0; shift; "$@" > "$E/$name.log" 2>&1 || rc=$?; printf '%s\n' "$rc" > "$E/$name.exit"; printf 'R79_MATERIAL_UPLOAD_COMMAND %s exit=%s\n' "$name" "$rc"; tail -5 "$E/$name.log" || true; }
parent(){ git cat-file -p "$1" | sed -n '/^$/,$d;s/^parent //p'; }
{
    test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?exact actual helper}"
    test -z "$(git status --porcelain --untracked-files=no)"
    accepted=${TRIA_R79_ACCEPTED_MAIN:?}
    canonical=${TRIA_R79_TEST_COMMIT:?}
    test "$(parent HEAD)" = "$canonical"
    test "$(git rev-parse "$canonical^{tree}")" = "${TRIA_R79_TEST_TREE:?}"
    test "$(parent "$canonical")" = "$accepted"
    test "$(git rev-parse "$accepted^{tree}")" = "${TRIA_R79_ACCEPTED_TREE:?}"
    for oid in HEAD "$canonical" "$accepted"; do git rev-parse "$oid"; git cat-file -p "$oid" | sed -n '1,2p'; done
    sha256sum -c "$H/source-and-helper.sha256"
    test "${RUSTUP_TOOLCHAIN:?}" = 1.101.0
    rustc --version --verbose; cargo --version
    test "${WGPU_BACKEND:?}" = vulkan
    test -f "${VK_ICD_FILENAMES:?}"
    case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) exit 1;; esac
    sha256sum "$VK_ICD_FILENAMES"; dpkg-query -W mesa-vulkan-drivers libvulkan1
} > "$E/source-and-tools.log" 2>&1
cp "$H/source-and-helper.sha256" "$E/source-and-helper.sha256"
capture pure python3 -B "$H/verify.py" --pure
test "$(cat "$E/pure.exit")" = 0
export CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture actual env TRIA_R79_EXPECT_OLD_RED=1 TRIA_R79_MATERIAL_UPLOAD_EVIDENCE="$E/raw" "${P[@]}" --lib gpu::r79_material_upload_tests::r79_actual_material_upload_dirty_rows -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify.py" --phase legacy --log "$E/actual.log" --raw "$E/raw" --exit "$(cat "$E/actual.exit")" --out "$E/receipt.json"
for n in pure actual guard; do printf '%s=%s\n' "$n" "$(cat "$E/$n.exit")"; done | tee "$E/terminal.txt"
test "$(cat "$E/actual.exit")" = 101
test "$(cat "$E/guard.exit")" = 0
