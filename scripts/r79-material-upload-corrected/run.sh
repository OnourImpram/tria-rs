#!/usr/bin/env bash
# Actual native R79 corrected logical material writes; original old raw carried forward.
set -euo pipefail
test "$#" = 2
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
H="$ROOT/scripts/r79-material-upload-corrected"; E=$(realpath -m "$1"); OLD=$(realpath "$2")
test ! -e "$E"; test -d "$OLD"
mkdir -p "$E/raw"
manifest(){ (cd "$E" && find . -type f ! -path ./SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){ local name=$1 rc=0; shift; "$@" > "$E/$name.log" 2>&1 || rc=$?; printf '%s\n' "$rc" > "$E/$name.exit"; printf 'R79_MATERIAL_UPLOAD_COMMAND %s exit=%s\n' "$name" "$rc"; tail -5 "$E/$name.log" || true; }
parent(){ git cat-file -p "$1" | sed -n '/^$/,$d;s/^parent //p'; }
record(){ git rev-parse "$1"; git cat-file -p "$1" | sed -n '/^$/,$d;/^\(tree\|parent\) /p'; }
{
    test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?exact actual helper}"
    test -z "$(git status --porcelain --untracked-files=no)"
    normalized=${TRIA_R79_NORMALIZED:?}
    preformat=${TRIA_R79_PREFORMAT:?}
    canonical=6bbf90e7daf049aaf6722d65b7e3dce1604c5016
    old_canonical=bad67c049cb410f9e84fe28713bdc5720d327a2b
    accepted=8fd6b8092151333c07eede2b0e9185e54edaaa2d
    test "$(parent HEAD)" = "$normalized"
    test "$(git rev-parse "$normalized^{tree}")" = "${TRIA_R79_NORMALIZED_TREE:?}"
    test "$(parent "$normalized")" = "$preformat"
    test "$(git rev-parse "$preformat^{tree}")" = "${TRIA_R79_PREFORMAT_TREE:?}"
    test "$(parent "$preformat")" = "$canonical"
    test "$(git rev-parse "$canonical^{tree}")" = 358bb8515c16cc569a09e4571076655c2748f73f
    test "$(git rev-parse "$old_canonical^{tree}")" = 95a4e49365125a8198078a88fdc2fed7487d740e
    test "$(parent "$canonical")" = "$accepted"
    test "$(parent "$old_canonical")" = "$accepted"
    test "$(git rev-parse "$accepted^{tree}")" = af237bc0b3216c99d833d899db7d77f8b7fc6920
    test "$(git diff --name-only "$old_canonical" "$canonical")" = scripts/r79-studio-post-capability/post-browser.cjs
    for oid in HEAD "$normalized" "$preformat" "$canonical" "$old_canonical" "$accepted"; do record "$oid"; done
    sha256sum -c "$H/source-and-helper.sha256"
    test "${RUSTUP_TOOLCHAIN:?}" = 1.101.0
    rustc --version --verbose; cargo --version
    test "${WGPU_BACKEND:?}" = vulkan
    test -f "${VK_ICD_FILENAMES:?}"
    case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) exit 1;; esac
    sha256sum "$VK_ICD_FILENAMES"; dpkg-query -W mesa-vulkan-drivers libvulkan1
} > "$E/source-and-tools.log" 2>&1
cp "$H/source-and-helper.sha256" "$E/source-and-helper.sha256"
cp -a "$OLD" "$E/old"
capture old-replay python3 -B "$H/verify-retained.py" old "$E/old"
test "$(cat "$E/old-replay.exit")" = 0
capture pure python3 -B "$H/verify.py" --pure
test "$(cat "$E/pure.exit")" = 0
export CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture actual env -u TRIA_R79_EXPECT_OLD_RED TRIA_R79_MATERIAL_UPLOAD_EVIDENCE="$E/raw" "${P[@]}" --lib gpu::r79_material_upload_tests::r79_actual_material_upload_dirty_rows -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify.py" --phase desired --log "$E/actual.log" --raw "$E/raw" --exit "$(cat "$E/actual.exit")" --prior "$E/old/receipt.json" --out "$E/receipt.json"
capture mirror "${P[@]}" --lib draw_upload::tests -- --nocapture --test-threads=1
capture draw-uploads "${P[@]}" --test draw_uploads incremental_draw_uploads_match_fully_invalidated_reference -- --ignored --exact --nocapture --test-threads=1
capture material-interning "${P[@]}" --test material_interning shared_and_unique_texture_bindings_draw_identical_full_and_downlevel_pixels -- --ignored --exact --nocapture --test-threads=1
capture rejected-backend "${P[@]}" --lib gpu::post_residency_tests::rejected_backend_frame_does_not_advance_temporal_history -- --ignored --exact --nocapture --test-threads=1
capture consumed-backend "${P[@]}" --lib gpu::post_residency_tests::consumed_backend_diagnostic_still_invalidates_temporal_history -- --ignored --exact --nocapture --test-threads=1
capture adjacent python3 -B "$H/verify-retained.py" adjacent "$E"
names=(old-replay pure actual guard mirror draw-uploads material-interning rejected-backend consumed-backend adjacent)
for n in "${names[@]}"; do printf '%s=%s\n' "$n" "$(cat "$E/$n.exit")"; done | tee "$E/terminal.txt"
for n in "${names[@]}"; do test "$(cat "$E/$n.exit")" = 0; done
