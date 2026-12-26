#!/usr/bin/env bash
# Exact corrected source only. The parent supplies one exact official archive.
set -euo pipefail
export LC_ALL=C
test "$#" = 7
E="$1"; H="$2"; TAR="$3"; REF="$4"; NORMALIZED="$5"; NORMALIZED_TREE="$6"; HELPER="$7"
ACCEPTED=041c4a354b95fb56969fc8fb5ebc4992c8689754
TEST_ONLY=0a507219d79b7b5b16eea2b588d21fd1165615c2
for id in "$NORMALIZED" "$NORMALIZED_TREE" "$HELPER"; do [[ "$id" =~ ^[0-9a-f]{40}$ ]]; done
case "$E" in /*) ;; *) echo 'absolute evidence path required' >&2; exit 2;; esac
test ! -e "$E"
mkdir -p "$E"
trap '(cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS)' EXIT
test "$(git rev-parse HEAD)" = "$HELPER"
test "${GITHUB_SHA:-}" = "$HELPER"
test "$(git rev-list --parents -n1 "$HELPER")" = "$HELPER $NORMALIZED"
test "$(git rev-list --parents -n1 "$NORMALIZED")" = "$NORMALIZED $TEST_ONLY"
test "$(git rev-list --parents -n1 "$TEST_ONLY")" = "$TEST_ONLY $ACCEPTED"
test "$(git rev-parse "$ACCEPTED^{tree}")" = 29e5caf04d22921650b47f0b8840fa7924159c11
test "$(git rev-parse "$TEST_ONLY^{tree}")" = c75ba58e6e47a09d49b376b093afcbae6341f95e
test "$(git rev-parse "$NORMALIZED^{tree}")" = "$NORMALIZED_TREE"
test -z "$(git status --porcelain)"
git diff --exit-code "$NORMALIZED" "$HELPER" -- Cargo.toml Cargo.lock crates/tria-assets crates/tria-math crates/tria-geometry crates/tria-scene crates/tria-animation
for rev in "$ACCEPTED" "$TEST_ONLY" "$NORMALIZED" "$HELPER"; do git show -s --format='%H %T %P' "$rev"; done > "$E/source.txt"
git diff --name-status "$ACCEPTED" "$TEST_ONLY" > "$E/test-only.paths"
git diff --name-status "$TEST_ONLY" "$NORMALIZED" > "$E/product.paths"
git diff --name-status "$NORMALIZED" "$HELPER" > "$E/helper.paths"
sha256sum -c "$H/source-pins.sha256" > "$E/source-pins.log"
sha256sum -c "$H/helper-pins.sha256" > "$E/helper-pins.log"
cp "$H/source-pins.sha256" "$H/helper-pins.sha256" "$H/wire-oracle.json" "$H/"old-*.json "$E/"
rustc -Vv > "$E/rustc.txt"
cargo -V > "$E/cargo.txt"
rustfmt -V > "$E/rustfmt.txt"
cargo clippy -V > "$E/clippy.txt"
node -v > "$E/node.txt"
grep -q '^release: 1\.101\.0$' "$E/rustc.txt"
grep -q '^cargo 1\.101\.0 ' "$E/cargo.txt"
test "$(cat "$E/node.txt")" = v24.22.3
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
capture native-guard python3 -B "$H/verify-r72-indexed-tga.py" --mode corrected --oracle "$H/wire-oracle.json" --log-dir "$E" --out "$E/native.json"
capture retained-guard python3 -B "$H/verify-r72-retained-tga.py" --log-dir "$E" --out "$E/retained.json"
if cmp -s "$E/native-guard.exit" <(printf '0\n') && cmp -s "$E/retained-guard.exit" <(printf '0\n'); then
    capture official-reference node "$H/verify-r72-official-r188-tga.mjs" "$REF" "$H/wire-oracle.json" "$E/native.json" "$E/reference.json"
    if cmp -s "$E/official-reference.exit" <(printf '0\n'); then
        capture transition-guard python3 -B "$H/verify-r72-indexed-tga-transition.py" --helper "$H" --log-dir "$E" --out "$E/transition.json"
    fi
fi
# Same decoder module: retain actual accepted R71 optional KTX2 scope as well.
K="$E/r71-ktx2-retained"
mkdir "$K"
(
    E="$K"
    P="$H/r71-ktx2-prior"
    cp "$P/wire-oracle.json" "$P/prior-orientation.json" "$P/prior-retained.json" "$E/"
    python3 -B "$P/wire_oracle.py" > "$E/recomputed-oracle.json"
    cmp "$P/wire-oracle.json" "$E/recomputed-oracle.json"
    for profile in debug release; do
        args=()
        if [[ "$profile" == release ]]; then args+=(--release); fi
        capture "$profile" cargo test --locked -p tria-assets --features ktx2 "${args[@]}" --test r71_ktx2_orientation -- --nocapture --test-threads=1
        capture "bounds-$profile" cargo test --locked -p tria-assets --features ktx2 "${args[@]}" --test ktx2_bounds -- --test-threads=1
        capture "feature_off-$profile" cargo test --locked -p tria-assets "${args[@]}" --test r71_ktx2_orientation -- --test-threads=1
    done
    capture orientation-guard python3 -B "$P/verify-r71-ktx2-orientation.py" --mode corrected --oracle "$P/wire-oracle.json" --log-dir "$E" --out "$E/receipt.json"
    capture retained-guard python3 -B "$P/verify-r71-ktx2-retained.py" --log-dir "$E" --out "$E/retained.json"
    if cmp -s "$E/orientation-guard.exit" <(printf '0\n') && cmp -s "$E/retained-guard.exit" <(printf '0\n'); then
        capture accepted-r71-guard python3 -B "$P/verify-retained-in-r72.py" --helper "$P" --log-dir "$E" --out "$E/accepted-r71.json"
    fi
)
capture clippy-default cargo clippy --locked -p tria-assets --all-targets -- -D warnings
capture clippy-ktx2 cargo clippy --locked -p tria-assets --features ktx2 --all-targets -- -D warnings
capture clippy-ktx2-no-default cargo clippy --locked -p tria-assets --no-default-features --features ktx2 --all-targets -- -D warnings
capture fmt cargo fmt --package tria-assets -- --check
for label in debug release retained-debug retained-release native-guard retained-guard official-reference transition-guard clippy-default clippy-ktx2 clippy-ktx2-no-default fmt; do
    cmp "$E/$label.exit" <(printf '0\n')
done
for label in debug release bounds-debug bounds-release feature_off-debug feature_off-release orientation-guard retained-guard accepted-r71-guard; do
    cmp "$K/$label.exit" <(printf '0\n')
done
test -z "$(git status --porcelain)"
printf 'R72_INDEXED_TGA_CORRECTED_AND_R71_KTX2_RETAINED_STRICT\n' > "$E/terminal.txt"
