#!/usr/bin/env bash
# Invoked once by the root's hosted old helper. No network beyond locked Cargo.
set -euo pipefail
export LC_ALL=C
test "$#" = 5
E="$1"; H="$2"; ACCEPTED="$3"; TEST_ONLY="$4"; HELPER="$5"
case "$E" in /*) ;; *) echo 'absolute evidence directory required' >&2; exit 2;; esac
test ! -e "$E"
mkdir -p "$E"
trap '(cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS)' EXIT
for id in "$ACCEPTED" "$TEST_ONLY" "$HELPER"; do [[ "$id" =~ ^[0-9a-f]{40}$ ]]; done
test "$(git rev-parse HEAD)" = "$HELPER"
test "${GITHUB_SHA:-}" = "$HELPER"
test "$(git rev-list --parents -n 1 HEAD)" = "$HELPER $TEST_ONLY"
test "$(git rev-list --parents -n 1 "$TEST_ONLY")" = "$TEST_ONLY $ACCEPTED"
test "$(git rev-parse "$ACCEPTED^{tree}")" = 4edae9efadc62cfbaf841abb26247d7116b969e6
test "$(git rev-parse "$TEST_ONLY^{tree}")" = 1256e6c5e671ada0ef17ad48a9004042ea4668a3
test -z "$(git status --porcelain)"
test "$(git diff --name-status "$ACCEPTED" "$TEST_ONLY" -- crates/tria-assets)" = "$(printf 'A\tcrates/tria-assets/tests/r71_ktx2_orientation.rs')"
git diff --exit-code "$TEST_ONLY" "$HELPER" -- Cargo.toml Cargo.lock crates/tria-assets crates/tria-math crates/tria-geometry crates/tria-scene crates/tria-animation
for rev in "$ACCEPTED" "$TEST_ONLY" "$HELPER"; do git show -s --format='%H %T %P' "$rev"; done > "$E/source.txt"
git diff --name-status "$ACCEPTED" "$TEST_ONLY" > "$E/test-only.paths"
git diff --name-status "$TEST_ONLY" "$HELPER" > "$E/helper.paths"
sha256sum -c "$H/source-pins.sha256" > "$E/source-pins.log"
cp "$H/source-pins.sha256" "$H/helper-pins.sha256" "$H/wire-oracle.json" "$E/"
sha256sum -c "$H/helper-pins.sha256" > "$E/helper-pins.log"
rustc -Vv > "$E/rustc.txt"
cargo -V > "$E/cargo.txt"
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
python3 -B "$H/verify-r71-ktx2-orientation.py" --mode old --oracle "$H/wire-oracle.json" --log-dir "$E" --out "$E/receipt.json" > "$E/orientation-guard.stdout" 2> "$E/orientation-guard.stderr" || rc_orientation=$?
printf '%s\n' "$rc_orientation" > "$E/orientation-guard.exit"
rc_retained=0
python3 -B "$H/verify-r71-ktx2-retained.py" --log-dir "$E" --out "$E/retained.json" > "$E/retained-guard.stdout" 2> "$E/retained-guard.stderr" || rc_retained=$?
printf '%s\n' "$rc_retained" > "$E/retained-guard.exit"
cat "$E/"*-guard.stderr
test -z "$(git status --porcelain)"
test "$rc_orientation" = 0
test "$rc_retained" = 0
printf 'R71_KTX2_OLD_BASELINE_ACCEPTED_BY_GUARDS\n' > "$E/terminal.txt"
