#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
S=scripts/r74-gpu-display-lut-old
E="${1:-dist/r74-gpu-display-lut-old}"
: "${R74_TEST_COMMIT:?bind exact combined test-only commit}" "${R74_TEST_TREE:?bind exact combined test-only tree}" "${GITHUB_SHA:?actual helper checkout}"
test ! -e "$E"
mkdir -p "$E/raw"
E="$(realpath "$E")"
manifest() { (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
# Record all checked pins and actual ancestry before running either selector.
{
    test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
    test "$(git show -s --format=%P HEAD)" = "$R74_TEST_COMMIT"
    test "$(git rev-parse "$R74_TEST_COMMIT^{tree}")" = "$R74_TEST_TREE"
    test "$(git show -s --format=%P "$R74_TEST_COMMIT")" = 5e122ade9efb7abe5ef9bd2a938e724250654223
    test "$(git rev-parse 5e122ade9efb7abe5ef9bd2a938e724250654223^{tree})" = 8d645586dd5270f3a0ac2424be136fc445060fb7
    git show -s --format='%H %T %P' HEAD "$R74_TEST_COMMIT" 5e122ade9efb7abe5ef9bd2a938e724250654223
    git diff --name-only "$R74_TEST_COMMIT" HEAD | while IFS= read -r file; do
        case "$file" in .github/workflows/*|scripts/r74-*) ;; *) echo "unexpected helper source change: $file" >&2; exit 1;; esac
    done
    git diff --quiet && git diff --cached --quiet
    sha256sum -c "$S/pins.sha256"
    rustc --version --verbose
    cargo --version
    test "${RUSTUP_TOOLCHAIN:-}" = 1.101.0
    test "${WGPU_BACKEND:-}" = vulkan
    test -f "${VK_ICD_FILENAMES:?actual lvp ICD required}"
    case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) echo "not a lavapipe ICD" >&2; exit 1;; esac
    printf 'ICD_SHA256='; sha256sum "$VK_ICD_FILENAMES"
} > "$E/source-and-tools.log" 2>&1
export CARGO_TERM_COLOR=never TRIA_R74_GPU_DISPLAY_LUT_EVIDENCE="$E/raw"
set +e
cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r74_gpu_display_lut_legacy r74_gpu_display_lut_legacy -- --ignored --exact --nocapture --test-threads=1 > "$E/legacy.log" 2>&1
old_exit=$?
cargo check --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r74_gpu_display_lut_desired > "$E/compile-desired.log" 2>&1
compile_exit=$?
printf 'legacy=%s\ncompile=%s\n' "$old_exit" "$compile_exit" > "$E/exits.txt"
python3 "$S/verify.py" --phase legacy --log "$E/legacy.log" --raw "$E/raw" --exit "$old_exit" --compile-log "$E/compile-desired.log" --compile-exit "$compile_exit" --out "$E/receipt.json" > "$E/guard.log" 2>&1
guard_exit=$?
printf 'guard=%s\n' "$guard_exit" >> "$E/exits.txt"
set -e
manifest
trap - EXIT
cat "$E/exits.txt" "$E/guard.log"
test "$old_exit" -eq 101 && test "$compile_exit" -eq 101 && test "$guard_exit" -eq 0
