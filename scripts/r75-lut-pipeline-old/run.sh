#!/usr/bin/env bash
# Test-only actual old native software Vulkan pipeline creation witness.
set -euo pipefail
test "$#" = 1
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
H="$ROOT/scripts/r75-lut-pipeline-old"
E=$(realpath -m "$1")
test ! -e "$E"
mkdir -p "$E/raw"
manifest(){ (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
{
    test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?exact hosted helper head}"
    test -z "$(git status --porcelain --untracked-files=no)"
    canonical=828ec12e9111a02294f862fdd2b588690f340864
    accepted=a36f07a7518b4dc631627225895ff6f54f23f13c
    test "$(git cat-file -p HEAD | sed -n '2p')" = "parent $canonical"
    test "$(git rev-parse "$canonical^{tree}")" = 720f9fafdea06aac35d14022f833a8549c42addb
    test "$(git cat-file -p "$canonical" | sed -n '2p')" = "parent $accepted"
    test "$(git rev-parse "$accepted^{tree}")" = 7b8f113a5c4f366cd998b1acbb37eab0e4617496
    for oid in HEAD "$canonical" "$accepted"; do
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
python3 -B "$H/verify.py" --self-test > "$E/pure.log"
rc=0
TRIA_R75_LUT_PIPELINE_EVIDENCE="$E/raw" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --lib display_lut::r75_pipeline_tests::r75_gpu_display_lut_pipeline_reuse -- --ignored --exact --nocapture --test-threads=1 > "$E/actual.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/actual.exit"
grc=0
python3 -B "$H/verify.py" --phase old --log "$E/actual.log" --raw "$E/raw" --exit "$rc" --out "$E/receipt.json" > "$E/guard.log" 2>&1 || grc=$?
printf '%s\n' "$grc" > "$E/guard.exit"
printf 'actual=%s\nguard=%s\n' "$rc" "$grc" | tee "$E/terminal.txt"
cat "$E/guard.log"
test "$rc" = 101 && test "$grc" = 0
