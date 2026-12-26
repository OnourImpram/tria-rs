#!/usr/bin/env bash
# Exact R70 old native capability-gap + compile-only API absence.
# Root binds one combined test-only source and helper; no automatic tool install.
set -euo pipefail
test "$#" -eq 3
E=$(realpath -m "$1")
H=$(realpath "$2")
profile=$3
test "$profile" = debug || test "$profile" = release
test ! -e "$E"
mkdir -p "$E/raw"
finish() {
    local rc=$?
    trap - EXIT
    if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
: "${GITHUB_SHA:?exact published helper}"
: "${TRIA_R70_TEST_ONLY_COMMIT:?exact combined test-only parent}"
: "${TRIA_R70_TEST_ONLY_TREE:?exact combined test-only tree}"
: "${TRIA_R70_ACCEPTED_MAIN:?exact accepted main}"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$TRIA_R70_TEST_ONLY_COMMIT"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$TRIA_R70_TEST_ONLY_TREE"
test "$(git rev-parse HEAD~2)" = "$TRIA_R70_ACCEPTED_MAIN"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"
git log -3 --format='%H %T %P' > "$E/checkout.txt"
{ rustc -Vv; cargo -V; uname -a; } > "$E/toolchain.log"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
(cd "$H" && sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
flags=()
[[ "$profile" == release ]] && flags=(--release)
manifest=crates/tria-wgpu/Cargo.toml
capture() {
    local stem=$1 rc=0; shift
    "$@" > "$stem.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$stem.exit"
}
export TRIA_R70_TRANSPARENCY_RAW_DIR="$E/raw" TRIA_R70_EXPECT_OLD_RED=1
capture "$E/cpu" cargo +1.101.0 test --locked --offline --manifest-path "$manifest" --all-features "${flags[@]}" --test r70_perspective_transparency_legacy r70_legacy_perspective_transparency_cpu -- --exact --nocapture --test-threads=1
capture "$E/gpu" cargo +1.101.0 test --locked --offline --manifest-path "$manifest" --all-features "${flags[@]}" --test r70_perspective_transparency_legacy r70_legacy_perspective_transparency_gpu -- --ignored --exact --nocapture --test-threads=1
rc=0
cargo +1.101.0 check --locked --offline --manifest-path "$manifest" --all-features "${flags[@]}" --test r70_perspective_transparency_desired --message-format=json > "$E/desired-compile.jsonl" 2> "$E/desired-compile.stderr" || rc=$?
printf '%s\n' "$rc" > "$E/desired-compile.exit"
capture "$E/guard" python3 -B "$H/verify-r70-perspective-transparency.py" --root "$E" --phase old --out "$E/receipt.json"
test "$(cat "$E/guard.exit")" = 0
