#!/usr/bin/env bash
# Corrected R75 exact current native Vulkan constructor and retained R74.
set -euo pipefail
test "$#" = 2
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
H="$ROOT/scripts/r75-lut-pipeline-corrected"
OLD=$(realpath "$1");E=$(realpath -m "$2")
test ! -e "$E"
mkdir -p "$E/raw" "$E/r74-raw"
manifest(){ (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){
    local n=$1 rc
    shift
    rc=0
    "$@" > "$E/$n.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$E/$n.exit"
    printf 'R75_GPU_COMMAND %s exit=%s\n' "$n" "$rc"
    tail -4 "$E/$n.log" || true
}
{
    test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?actual helper}"
    test -z "$(git status --porcelain --untracked-files=no)"
    product=${TRIA_R75_PRODUCT_COMMIT:?normalized exact source}
    tree=${TRIA_R75_PRODUCT_TREE:?normalized exact tree}
    test "$(git cat-file -p HEAD | sed -n '2p')" = "parent $product"
    test "$(git rev-parse "$product^{tree}")" = "$tree"
    # The immutable old GPU artifact ran canonical V1. Canonical V2 is its
    # sibling with one approved JS-only PLY fixture change, not its descendant.
    accepted=a36f07a7518b4dc631627225895ff6f54f23f13c
    old_test=828ec12e9111a02294f862fdd2b588690f340864
    test_v2=ba75d9d6c4817d943e17d0e7dd5578691ad0b018
    preformat=db618f5321ab32db3543f560f79ed882ce6cdedd
    parent(){ git cat-file -p "$1" | sed -n '/^$/,$d;s/^parent //p'; }
    test "$(git rev-parse "$accepted^{tree}")" = 7b8f113a5c4f366cd998b1acbb37eab0e4617496
    test "$(git rev-parse "$old_test^{tree}")" = 720f9fafdea06aac35d14022f833a8549c42addb
    test "$(git rev-parse "$test_v2^{tree}")" = c55d977e3bf45125f162f242ece00cec75e5e951
    test "$(parent "$old_test")" = "$accepted"
    test "$(parent "$test_v2")" = "$accepted"
    ply_fixture=packages/tria-web/test/r75-ply-geometry.test.mjs
    test "$(git diff --name-only "$old_test" "$test_v2")" = "$ply_fixture"
    test "$(git show "$old_test:$ply_fixture" | sha256sum | cut -d ' ' -f1)" = 8d267f8d2d7a9944d89ad9e28592b83193e86d2db849b2d8da611a6840add2c6
    test "$(git show "$test_v2:$ply_fixture" | sha256sum | cut -d ' ' -f1)" = 746285476b4cca744d74188b0bc2487aa4cdd73ce1c92792c53b7576380802c8
    test "$(git rev-parse "$preformat^{tree}")" = 382e46d2f1027c18528b8040b87d5606d9c46235
    test "$(parent "$preformat")" = "$test_v2"
    test "$(parent "$product")" = "$preformat"
    for oid in HEAD "$product" "$preformat" "$test_v2" "$old_test" "$accepted"; do
        git rev-parse "$oid"
        git cat-file -p "$oid" | sed -n '1,2p'
    done
    sha256sum -c "$H/source-and-helper.sha256"
    test "${RUSTUP_TOOLCHAIN:?pinned compiler}" = 1.101.0
    rustc --version --verbose
    cargo --version
    test "${WGPU_BACKEND:?actual backend}" = vulkan
    test -f "${VK_ICD_FILENAMES:?actual ICD}"
    case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) exit 1;; esac
    sha256sum "$VK_ICD_FILENAMES"
    dpkg-query -W mesa-vulkan-drivers libvulkan1
} > "$E/source-and-tools.log" 2>&1
cp "$H/source-and-helper.sha256" "$E/source-and-helper.sha256"
capture old-input python3 -B "$H/verify-old.py" --root "$OLD" --out "$E/old-input.json"
test "$(cat "$E/old-input.exit")" = 0
capture old-replay python3 -B "$H/verify-r75.py" --phase old --log "$OLD/actual.log" --raw "$OLD/raw" --exit 101 --out "$E/old-replayed.json"
test "$(cat "$E/old-replay.exit")" = 0
cmp "$OLD/receipt.json" "$E/old-replayed.json"
capture pure-r75 python3 -B "$H/verify-r75.py" --self-test
capture pure-r74 python3 -B "$H/verify-r74-lut.py" --pure
test "$(cat "$E/pure-r75.exit")" = 0
test "$(cat "$E/pure-r74.exit")" = 0
export CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture actual env TRIA_R75_LUT_PIPELINE_EVIDENCE="$E/raw" "${P[@]}" --lib display_lut::r75_pipeline_tests::r75_gpu_display_lut_pipeline_reuse -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify-r75.py" --phase corrected --log "$E/actual.log" --raw "$E/raw" --exit "$(cat "$E/actual.exit")" --old-receipt "$E/old-replayed.json" --out "$E/receipt.json"
capture r74 env TRIA_R74_GPU_DISPLAY_LUT_EVIDENCE="$E/r74-raw" "${P[@]}" --test r74_gpu_display_lut_desired r74_gpu_display_lut_desired -- --ignored --exact --nocapture --test-threads=1
# Current full independent complete source/reference/controls. Do not use a
# historical cross-host FXAA output map as a portable fixed-byte gate.
capture r74-guard python3 -B "$H/verify-r74-lut.py" --phase desired --log "$E/r74.log" --raw "$E/r74-raw" --exit "$(cat "$E/r74.exit")" --out "$E/r74-receipt.json"
capture native "${P[@]}" --lib --test wave0_webgl2_spike -- --nocapture --test-threads=1
capture native-guard python3 -B "$H/verify-native.py" --log "$E/native.log" --exit "$(cat "$E/native.exit")" --out "$E/native-verified.json"
for n in old-input old-replay pure-r75 pure-r74 actual guard r74 r74-guard native native-guard; do
    printf '%s=%s\n' "$n" "$(cat "$E/$n.exit")"
done | tee "$E/terminal.txt"
for n in old-input old-replay pure-r75 pure-r74 actual guard r74 r74-guard native native-guard; do test "$(cat "$E/$n.exit")" = 0; done
