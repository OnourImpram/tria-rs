#!/usr/bin/env bash
# Exact accepted source and frozen test-only child, not a product run.
# Root supplies the pinned official tar. Keep the original actual RC101.
set -euo pipefail
export LC_ALL=C
test "$#" = 9
E="$1"; H="$2"; TAR="$3"; REF="$4"; ACCEPTED="$5"; ACCEPTED_TREE="$6"; TEST_ONLY="$7"; TEST_TREE="$8"; HELPER="$9"
for id in "$ACCEPTED" "$ACCEPTED_TREE" "$TEST_ONLY" "$TEST_TREE" "$HELPER"; do [[ "$id" =~ ^[0-9a-f]{40}$ ]]; done
case "$E" in /*) ;; *) echo 'absolute evidence path required' >&2; exit 2;; esac
test ! -e "$E"
mkdir -p "$E"
trap '(cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS)' EXIT
test "$(git rev-parse HEAD)" = "$HELPER"
test "${GITHUB_SHA:-}" = "$HELPER"
test "$(git rev-list --parents -n1 "$HELPER")" = "$HELPER $TEST_ONLY"
test "$(git rev-list --parents -n1 "$TEST_ONLY")" = "$TEST_ONLY $ACCEPTED"
test "$(git rev-parse "$ACCEPTED^{tree}")" = "$ACCEPTED_TREE"
test "$(git rev-parse "$TEST_ONLY^{tree}")" = "$TEST_TREE"
test -z "$(git status --porcelain)"
git diff --exit-code "$TEST_ONLY" "$HELPER" -- Cargo.toml Cargo.lock crates
git diff --name-status "$ACCEPTED" "$TEST_ONLY" -- crates/tria-geometry crates/tria crates/tria-assets Cargo.toml Cargo.lock > "$E/asset-test-only.paths"
printf 'A\tcrates/tria-geometry/tests/r73_ply_vertex_aliases.rs\nA\tcrates/tria/tests/r73_ply_vertex_aliases_facade.rs\n' > "$E/asset-test-only.expected"
cmp "$E/asset-test-only.expected" "$E/asset-test-only.paths"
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
test "$(cat "$E/node.txt")" = v24.22.3
python3 -B "$H/wire_oracle.py" > "$E/recomputed-oracle.json"
cmp "$H/wire-oracle.json" "$E/recomputed-oracle.json"
test -f "$TAR"
test ! -e "$REF"
python3 -B "$H/extract-r73-r188-ply.py" --tar "$TAR" --out "$REF" --receipt "$E/reference-source.json"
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
    capture "geometry-$profile" cargo test --locked -p tria-geometry "${args[@]}" --test r73_ply_vertex_aliases -- --nocapture --test-threads=1
    capture "facade-$profile" cargo test --locked -p tria "${args[@]}" --test r73_ply_vertex_aliases_facade -- --nocapture --test-threads=1
    capture "retained-geometry-$profile" cargo test --locked -p tria-geometry "${args[@]}" --test r57_ply_face_uv --test r66_ply_face_colors --test r70_ply_edges -- --test-threads=1
    capture "retained-facade-$profile" cargo test --locked -p tria "${args[@]}" --test r57_ply_face_uv --test r66_ply_face_colors --test r70_ply_edges -- --test-threads=1
done
capture native-guard python3 -B "$H/verify-r73-ply-aliases.py" --mode old --oracle "$H/wire-oracle.json" --log-dir "$E" --out "$E/native.json"
capture retained-guard python3 -B "$H/verify-r73-ply-retained.py" --log-dir "$E" --out "$E/retained.json"
if cmp -s "$E/native-guard.exit" <(printf '0\n') && cmp -s "$E/retained-guard.exit" <(printf '0\n'); then
    capture official-reference node "$H/verify-r73-official-r188-ply.mjs" "$REF" "$H/wire-oracle.json" "$E/native.json" "$E/reference.json"
fi
for profile in debug release; do
    cmp "$E/geometry-$profile.exit" <(printf '101\n')
    cmp "$E/facade-$profile.exit" <(printf '101\n')
    cmp "$E/retained-geometry-$profile.exit" <(printf '0\n')
    cmp "$E/retained-facade-$profile.exit" <(printf '0\n')
done
for label in native-guard retained-guard official-reference; do cmp "$E/$label.exit" <(printf '0\n'); done
test -z "$(git status --porcelain)"
printf 'R73_PLY_ALIAS_EXPECTED_OLD_RED_HEALTHY_RETAINED_OFFICIAL_R188\n' > "$E/terminal.txt"
