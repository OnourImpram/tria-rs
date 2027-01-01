#!/usr/bin/env bash
set -euo pipefail
L=$(realpath "$1"); O=$(realpath -m "$2"); G=$(realpath "$3")
test ! -e "$O"; mkdir -p "$O"
cd "$L"
test "$(git rev-parse HEAD^{tree})" = 806374a1d911546b95d1136ee08fe9ed32f6c224
test "$(git rev-parse HEAD^)" = a1798a619b5c45fdc63608cd39a7bdc0e00757b9
test -z "$(git status --porcelain)"
printf '%s  %s\n' 2439c69e1ab61fd173cb260988d1b694f7ce0c4bf259c434a43e03f69172cb1a crates/tria-render/src/raster.rs 160f6cf8718216851b6bdf1a3de2393b40f1b76b4f1724ebc77a012b307e0237 crates/tria-render/src/r112_line_clip_tests.rs | sha256sum --strict -c
for profile in debug release; do
    d="$O/$profile"; mkdir -p "$d/raw"
    args=(cargo test --locked --offline -p tria-render --lib)
    if test "$profile" = release; then args+=(--release); fi
    args+=(r112_line_clip_tests -- --nocapture --test-threads=1)
    printf '%q ' "${args[@]}" > "$d/command"; printf '\n' >> "$d/command"
    rc=0
    TRIA_R112_LINE_CLIP_RAW="$d/raw" CARGO_TERM_COLOR=never "${args[@]}" > "$d/stdout" 2> "$d/stderr" || rc=$?
    printf '%s\n' "$rc" > "$d/exit"
    grc=0
    python3 -B "$G" old "$d" > "$d/receipt.json" 2> "$d/guard.stderr" || grc=$?
    printf '%s\n' "$grc" > "$d/guard.exit"
    test "$rc" = 101
    test "$grc" = 0
    test ! -s "$d/guard.stderr"
done
cmp "$O/debug/receipt.json" "$O/release/receipt.json"
