#!/usr/bin/env bash
# Invoked once by the root's corrected host helper. No network beyond locked Cargo.
set -euo pipefail
export LC_ALL=C
test "$#" = 5
E="$1"; H="$2"; NORMALIZED="$3"; NORMALIZED_TREE="$4"; HELPER="$5"
ACCEPTED=ae342d6f644eae3ef43e2767bb369f26e3e54556
OLD_TEST_ONLY=60a10f2b744f7b5b259ef07b70d119d06e500a26
TEST_ONLY=5e06d1cb5979f8d8a77f642a133db3b4bd663ca4
case "$E" in /*) ;; *) echo 'absolute evidence directory required' >&2; exit 2;; esac
test ! -e "$E"
mkdir -p "$E"
trap '(cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS)' EXIT
for id in "$NORMALIZED" "$NORMALIZED_TREE" "$HELPER"; do [[ "$id" =~ ^[0-9a-f]{40}$ ]]; done
test "$(git rev-parse HEAD)" = "$HELPER"
test "${GITHUB_SHA:-}" = "$HELPER"
test "$(git rev-list --parents -n 1 HEAD)" = "$HELPER $NORMALIZED"
test "$(git rev-list --parents -n 1 "$OLD_TEST_ONLY")" = "$OLD_TEST_ONLY $ACCEPTED"
test "$(git rev-list --parents -n 1 "$TEST_ONLY")" = "$TEST_ONLY $ACCEPTED"
test "$(git rev-list --parents -n 1 "$NORMALIZED")" = "$NORMALIZED $TEST_ONLY"
test "$(git rev-parse "$ACCEPTED^{tree}")" = 4edae9efadc62cfbaf841abb26247d7116b969e6
test "$(git rev-parse "$OLD_TEST_ONLY^{tree}")" = 1256e6c5e671ada0ef17ad48a9004042ea4668a3
test "$(git rev-parse "$TEST_ONLY^{tree}")" = cb95479883a3ec3360e9d04d59d655f642b135e6
test "$(git rev-parse "$NORMALIZED^{tree}")" = "$NORMALIZED_TREE"
test "$(git diff --name-only "$OLD_TEST_ONLY" "$TEST_ONLY")" = "$(printf '%s\n' scripts/r71-studio-edit-actions/edit-actions-browser.cjs scripts/r71-studio-edit-actions/verify-edit-actions.py)"
git diff --exit-code "$OLD_TEST_ONLY" "$TEST_ONLY" -- Cargo.toml Cargo.lock crates/tria-assets crates/tria-math crates/tria-geometry crates/tria-scene crates/tria-animation
test -z "$(git status --porcelain)"
git diff --exit-code "$NORMALIZED" "$HELPER" -- Cargo.toml Cargo.lock crates/tria-assets crates/tria-math crates/tria-geometry crates/tria-scene crates/tria-animation
for rev in "$ACCEPTED" "$OLD_TEST_ONLY" "$TEST_ONLY" "$NORMALIZED" "$HELPER"; do git show -s --format='%H %T %P' "$rev"; done > "$E/source.txt"
git diff --name-status "$ACCEPTED" "$TEST_ONLY" > "$E/test-only.paths"
git diff --name-status "$OLD_TEST_ONLY" "$TEST_ONLY" > "$E/old-to-v3-test-only.paths"
git diff --name-status "$TEST_ONLY" "$NORMALIZED" > "$E/product.paths"
git diff --name-status "$NORMALIZED" "$HELPER" > "$E/helper.paths"
sha256sum -c "$H/source-pins.sha256" > "$E/source-pins.log"
cp "$H/source-pins.sha256" "$H/helper-pins.sha256" "$H/wire-oracle.json" "$E/"
cp "$H/old-orientation-receipt.json" "$H/old-retained-receipt.json" "$E/"
sha256sum -c "$H/helper-pins.sha256" > "$E/helper-pins.log"
rustc -Vv > "$E/rustc.txt"
cargo -V > "$E/cargo.txt"
rustfmt -V > "$E/rustfmt.txt"
cargo clippy -V > "$E/clippy.txt"
grep -q '^release: 1\.101\.0$' "$E/rustc.txt"
grep -q '^cargo 1\.101\.0 ' "$E/cargo.txt"
python3 -B "$H/wire_oracle.py" > "$E/recomputed-oracle.json"
cmp "$H/wire-oracle.json" "$E/recomputed-oracle.json"
capture() {
    local label="$1" rc=0
    shift
    printf '%q ' "$@" > "$E/$label.cmd"
    printf '\n' >> "$E/$label.cmd"
    "$@" > "$E/$label.stdout" 2> "$E/$label.stderr" || rc=$?
    printf '%s\n' "$rc" > "$E/$label.exit"
    cat "$E/$label.stdout" "$E/$label.stderr"
}
for profile in debug release; do
    args=()
    if [ "$profile" = release ]; then args+=(--release); fi
    capture "$profile" cargo test --locked -p tria-assets --features ktx2 "${args[@]}" --test r71_ktx2_orientation -- --nocapture --test-threads=1
    capture "bounds-$profile" cargo test --locked -p tria-assets --features ktx2 "${args[@]}" --test ktx2_bounds -- --test-threads=1
    capture "feature_off-$profile" cargo test --locked -p tria-assets "${args[@]}" --test r71_ktx2_orientation -- --test-threads=1
done
rc_orientation=0
python3 -B "$H/verify-r71-ktx2-orientation.py" --mode corrected --oracle "$H/wire-oracle.json" --log-dir "$E" --out "$E/receipt.json" > "$E/orientation-guard.stdout" 2> "$E/orientation-guard.stderr" || rc_orientation=$?
printf '%s\n' "$rc_orientation" > "$E/orientation-guard.exit"
rc_retained=0
python3 -B "$H/verify-r71-ktx2-retained.py" --log-dir "$E" --out "$E/retained.json" > "$E/retained-guard.stdout" 2> "$E/retained-guard.stderr" || rc_retained=$?
printf '%s\n' "$rc_retained" > "$E/retained-guard.exit"
rc_transition=0
python3 -B "$H/verify-r71-ktx2-transition.py" --helper "$H" --log-dir "$E" --out "$E/transition.json" > "$E/transition-guard.stdout" 2> "$E/transition-guard.stderr" || rc_transition=$?
printf '%s\n' "$rc_transition" > "$E/transition-guard.exit"
capture clippy-ktx2 cargo clippy --locked -p tria-assets --features ktx2 --all-targets -- -D warnings
capture clippy-ktx2-no-default cargo clippy --locked -p tria-assets --no-default-features --features ktx2 --all-targets -- -D warnings
capture fmt cargo fmt --package tria-assets -- --check
cat "$E/"*-guard.stderr
test -z "$(git status --porcelain)"
test "$rc_orientation" = 0
test "$rc_retained" = 0
test "$rc_transition" = 0
for label in clippy-ktx2 clippy-ktx2-no-default fmt; do
    cmp "$E/$label.exit" <(printf '0\n')
done
printf 'R71_KTX2_CORRECTED_ALL_GUARDS_AND_STRICT\n' > "$E/terminal.txt"
