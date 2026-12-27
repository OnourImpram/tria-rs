#!/usr/bin/env bash
# Exact current native GPU viewport + adjacent retained controls, no old runtime repeat.
set -euo pipefail
test "$#" = 2
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
H="$ROOT/scripts/r76-gpu-viewport-corrected"
E=$(realpath -m "$1"); OLD=$(realpath "$2")
test ! -e "$E"; mkdir -p "$E"/{raw,r74-capture-raw,r75-lut-raw}
manifest(){ (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){
    local name=$1 rc=0; shift
    "$@" > "$E/$name.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$E/$name.exit"
    printf 'R76_GPU_VIEWPORT_CORRECTED_COMMAND %s exit=%s\n' "$name" "$rc"
    tail -5 "$E/$name.log" || true
}
parent(){ git cat-file -p "$1" | sed -n '/^$/,$d;s/^parent //p'; }
{
    test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?exact helper}"
    test -z "$(git status --porcelain --untracked-files=no)"
    normalized=${TRIA_R76_NORMALIZED:?exact normalized}
    preformat=${TRIA_R76_PREFORMAT:?exact preformat}
    midpoint=${TRIA_R76_MIDPOINT_COMMIT:?exact midpoint supplemental test}
    supplement=${TRIA_R76_SUPPLEMENT_COMMIT:?exact supplemental test}
    test_commit=${TRIA_R76_TEST_COMMIT:?original canonical test}
    accepted=${TRIA_R76_ACCEPTED_MAIN:?accepted main}
    test "$(parent HEAD)" = "$normalized"
    test "$(git rev-parse "$normalized^{tree}")" = "${TRIA_R76_NORMALIZED_TREE:?exact normalized tree}"
    test "$(parent "$normalized")" = "$preformat"
    test "$(git rev-parse "$preformat^{tree}")" = "${TRIA_R76_PREFORMAT_TREE:?exact preformat tree}"
    test "$(parent "$preformat")" = "$midpoint"
    test "$midpoint" = ebee6bd35da863a3934c46448e7513d8cd860882
    test "$(git rev-parse "$midpoint^{tree}")" = 3a1a97f45e9cb8a38019ab1c23db727bf7a0e4e9
    test "$(parent "$midpoint")" = "$supplement"
    expected_midpoint=$(printf '%s\n' \
        $'A\tcrates/tria-geometry/tests/r76_all_ray_midpoint_desired.rs' \
        $'A\tcrates/tria-geometry/tests/r76_all_ray_midpoint_legacy.rs' \
        $'A\tcrates/tria-geometry/tests/r76_all_ray_midpoint_support/mod.rs')
    test "$(git diff --name-status "$supplement" "$midpoint")" = "$expected_midpoint"
    test "$supplement" = a27fc36b393c02395fa652003d565f4d43f61a22
    test "$(git rev-parse "$supplement^{tree}")" = 3abb613992eb50de430a0fd84c2bb97e220b6509
    test "$(parent "$supplement")" = "$test_commit"
    # The supplemental ray-distance fixture is three additions only. GPU old
    # evidence, fixtures and all other source have the original exact identity.
    expected_supplement=$(printf '%s\n' \
        $'A\tcrates/tria-geometry/tests/r76_all_ray_max_distance_desired.rs' \
        $'A\tcrates/tria-geometry/tests/r76_all_ray_max_distance_legacy.rs' \
        $'A\tcrates/tria-geometry/tests/r76_all_ray_max_support/mod.rs')
    test "$(git diff --name-status "$test_commit" "$supplement")" = "$expected_supplement"
    test "$(git rev-parse "$test_commit^{tree}")" = 14c53ff74ad55ea33d7cc46d821b01d5c5a4634a
    test "$test_commit" = a5a865a1052fef64a7c505fbda098dedaf4d0653
    test "$(parent "$test_commit")" = "$accepted"
    test "$(git rev-parse "$accepted^{tree}")" = da3490daade4c8552a3a8308cceedd94adedd483
    test "$accepted" = bc8082719da9b2deb2783336d0fc2f43494197af
    for oid in HEAD "$normalized" "$preformat" "$midpoint" "$supplement" "$test_commit" "$accepted"; do git rev-parse "$oid"; git cat-file -p "$oid" | sed -n '1,2p'; done
    sha256sum -c "$H/source-and-helper.sha256"
    test "${RUSTUP_TOOLCHAIN:?pinned compiler}" = 1.101.0
    rustc --version --verbose; cargo --version
    test "${WGPU_BACKEND:?actual backend}" = vulkan
    test -f "${VK_ICD_FILENAMES:?actual ICD}"
    case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) exit 1;; esac
    sha256sum "$VK_ICD_FILENAMES"; dpkg-query -W mesa-vulkan-drivers libvulkan1
} > "$E/source-and-tools.log" 2>&1
cp "$H/source-and-helper.sha256" "$E/source-and-helper.sha256"
cp "$H/retained-anchors.json" "$E/retained-anchors.json"
capture old-input python3 -B "$H/verify-input-retained.py" --old "$OLD" --out "$E/old-input.json"
test "$(cat "$E/old-input.exit")" = 0
capture old-replay python3 -B "$H/verify.py" --phase legacy --log "$OLD/actual.log" --raw "$OLD/raw" --exit 101 --compile-log "$OLD/compile.log" --compile-exit 101 --out "$E/old-replay.json"
test "$(cat "$E/old-replay.exit")" = 0; cmp "$OLD/receipt.json" "$E/old-replay.json"
capture pure python3 -B "$H/verify.py" --pure
capture retained-pure python3 -B "$H/verify-input-retained.py" --anchors "$H/retained-anchors.json" --pure
test "$(cat "$E/pure.exit")" = 0; test "$(cat "$E/retained-pure.exit")" = 0
export CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture cap "${P[@]}" --lib display_viewport::tests::viewport_rectangle_cap_and_overflow -- --exact --nocapture --test-threads=1
capture actual env TRIA_R76_GPU_VIEWPORT_EVIDENCE="$E/raw" "${P[@]}" --test r76_gpu_display_viewport_desired r76_gpu_display_viewport_desired -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify.py" --phase desired --log "$E/actual.log" --raw "$E/raw" --exit "$(cat "$E/actual.exit")" --old-receipt "$OLD/receipt.json" --out "$E/receipt.json"
capture capture env TRIA_R74_CAPTURE_RAW_DIR="$E/r74-capture-raw" "${P[@]}" --test r74_display_capture_desired r74_display_capture_direct_monitor_and_atomic_rejections -- --ignored --exact --nocapture --test-threads=1
capture lut env TRIA_R75_LUT_PIPELINE_EVIDENCE="$E/r75-lut-raw" "${P[@]}" --lib display_lut::r75_pipeline_tests::r75_gpu_display_lut_pipeline_reuse -- --ignored --exact --nocapture --test-threads=1
capture retained-guard python3 -B "$H/verify-input-retained.py" --anchors "$H/retained-anchors.json" --capture-log "$E/capture.log" --capture "$E/r74-capture-raw" --lut-log "$E/lut.log" --lut "$E/r75-lut-raw" --cap-log "$E/cap.log" --out "$E/retained-receipt.json"
for name in old-input old-replay pure retained-pure cap actual guard capture lut retained-guard; do printf '%s=%s\n' "$name" "$(cat "$E/$name.exit")"; done | tee "$E/terminal.txt"
for name in old-input old-replay pure retained-pure cap actual guard capture lut retained-guard; do test "$(cat "$E/$name.exit")" = 0; done
