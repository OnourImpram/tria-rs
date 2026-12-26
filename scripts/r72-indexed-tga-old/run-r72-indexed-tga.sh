#!/usr/bin/env bash
# Exact R72 old helper, no reference/provider fetch. Root supplies the one official npm tar.
set -euo pipefail
export LC_ALL=C
test "$#" = 7
E="$1"; H="$2"; TAR="$3"; REF="$4"; ACCEPTED="$5"; TEST_ONLY="$6"; HELPER="$7"
MODE=old
for id in "$ACCEPTED" "$TEST_ONLY" "$HELPER"; do [[ "$id" =~ ^[0-9a-f]{40}$ ]]; done
case "$E" in /*) ;; *) echo "absolute evidence path required" >&2; exit 2;; esac
test ! -e "$E"
mkdir -p "$E"
trap '(cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS)' EXIT
test "$(git rev-parse HEAD)" = "$HELPER"
test "${GITHUB_SHA:-}" = "$HELPER"
test "$(git rev-list --parents -n1 "$HELPER")" = "$HELPER $TEST_ONLY"
test "$(git rev-list --parents -n1 "$TEST_ONLY")" = "$TEST_ONLY $ACCEPTED"
test "$(git rev-parse "$ACCEPTED^{tree}")" = 29e5caf04d22921650b47f0b8840fa7924159c11
test "$(git rev-parse "$TEST_ONLY^{tree}")" = c75ba58e6e47a09d49b376b093afcbae6341f95e
test -z "$(git status --porcelain)"
test "$(git diff --name-status "$ACCEPTED" "$TEST_ONLY" -- crates/tria-assets)" = "$(printf 'A\tcrates/tria-assets/tests/r72_indexed_tga.rs')"
git diff --exit-code "$ACCEPTED" "$TEST_ONLY" -- Cargo.toml Cargo.lock crates/tria-math/src crates/tria-geometry/src crates/tria-scene/src crates/tria-animation/src
git diff --exit-code "$TEST_ONLY" "$HELPER" -- Cargo.toml Cargo.lock crates/tria-assets crates/tria-math crates/tria-geometry crates/tria-scene crates/tria-animation
for rev in "$ACCEPTED" "$TEST_ONLY" "$HELPER"; do git show -s --format='%H %T %P' "$rev"; done > "$E/source.txt"
git diff --name-status "$ACCEPTED" "$TEST_ONLY" > "$E/test-only.paths"
git diff --name-status "$TEST_ONLY" "$HELPER" > "$E/helper.paths"
sha256sum -c "$H/source-pins.sha256" > "$E/source-pins.log"
sha256sum -c "$H/helper-pins.sha256" > "$E/helper-pins.log"
cp "$H/source-pins.sha256" "$H/helper-pins.sha256" "$H/wire-oracle.json" "$E/"
rustc -Vv > "$E/rustc.txt"
cargo -V > "$E/cargo.txt"
node -v > "$E/node.txt"
grep -q '^release: 1\.101\.0$' "$E/rustc.txt"
grep -q '^cargo 1\.101\.0 ' "$E/cargo.txt"
python3 -B "$H/wire_oracle.py" > "$E/recomputed-oracle.json"
cmp "$H/wire-oracle.json" "$E/recomputed-oracle.json"
test -f "$TAR"
ref_args=()
if [[ -d "$REF" ]]; then ref_args+=(--check-existing); fi
python3 -B "$H/extract-r72-r188-tga.py" --tar "$TAR" --out "$REF" --receipt "$E/reference-source.json" "${ref_args[@]}"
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
    if [[ "$profile" == release ]]; then args+=(--release); fi
    capture "$profile" cargo test --locked -p tria-assets "${args[@]}" --test r72_indexed_tga -- --nocapture --test-threads=1
    capture "retained-$profile" cargo test --locked -p tria-assets "${args[@]}" --test v1_extensions tga_decoder_handles_uncompressed_rle_and_reports_short_payload -- --exact --test-threads=1
done
capture native-guard python3 -B "$H/verify-r72-indexed-tga.py" --mode "$MODE" --oracle "$H/wire-oracle.json" --log-dir "$E" --out "$E/native.json"
capture retained-guard python3 -B "$H/verify-r72-retained-tga.py" --log-dir "$E" --out "$E/retained.json"
cmp "$E/native-guard.exit" <(printf '0\n')
cmp "$E/retained-guard.exit" <(printf '0\n')
capture official-reference node "$H/verify-r72-official-r188-tga.mjs" "$REF" "$H/wire-oracle.json" "$E/native.json" "$E/reference.json"
cmp "$E/official-reference.exit" <(printf '0\n')
test -z "$(git status --porcelain)"
printf 'R72_INDEXED_TGA_%s_GUARDED_NATIVE_AND_REFERENCE\n' "$MODE" > "$E/terminal.txt"
