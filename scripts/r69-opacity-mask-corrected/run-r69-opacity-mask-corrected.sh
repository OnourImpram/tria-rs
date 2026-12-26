#!/usr/bin/env bash
# Root binds current source through exact normalized direct parent/helper.
# No old native rerender: compact immutable actual old raw map is independently
# bound by the guard. Current legacy+desired need separate raw directories.
set -euo pipefail
test "$#" -eq 2
E=$(realpath -m "$1")
H=$(realpath "$2")
test ! -e "$E"
mkdir -p "$E"
finish() {
    local rc=$?
    trap - EXIT
    if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
: "${GITHUB_SHA:?exact corrected helper commit}"
: "${TRIA_R69_CORRECTED_PRODUCT_COMMIT:?exact normalized product commit}"
: "${TRIA_R69_CORRECTED_PRODUCT_TREE:?exact normalized product tree}"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$TRIA_R69_CORRECTED_PRODUCT_COMMIT"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$TRIA_R69_CORRECTED_PRODUCT_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
git log -2 --format='%H %T %P' > "$E/checkout.txt"
{ rustc -Vv; cargo -V; uname -a; } > "$E/toolchain-host.txt"
test "$(rustc -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
(cd "$H";sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
capture() {
    local stem=$1 rc=0
    shift
    "$@" > "$stem.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$stem.exit"
}
for profile in debug release; do
    D="$E/$profile";mkdir -p "$D/legacy-raw" "$D/desired-raw"
    flags=();[[ "$profile" == release ]] && flags=(--release)
    capture "$D/legacy" env TRIA_R69_OPACITY_MASK_RAW_DIR="$D/legacy-raw" \
        cargo +1.101.0 test --locked "${flags[@]}" -p tria-render --test r69_opacity_mask_legacy -- --nocapture --test-threads=1
    capture "$D/desired" env TRIA_R69_OPACITY_MASK_RAW_DIR="$D/desired-raw" \
        cargo +1.101.0 test --locked "${flags[@]}" -p tria-render --test r69_opacity_mask_desired -- --nocapture --test-threads=1
    capture "$D/private" cargo +1.101.0 test --locked "${flags[@]}" -p tria-render --lib frame::tests::r69_opacity_green_constant_and_varying_level_zero -- --exact --nocapture --test-threads=1
done
capture "$E/guard" python3 -B "$H/verify-r69-opacity-mask-corrected.py" --root "$E" --old-map "$H/prior-old-map.json" --out "$E/receipt.json"
test "$(cat "$E/guard.exit")" = 0
