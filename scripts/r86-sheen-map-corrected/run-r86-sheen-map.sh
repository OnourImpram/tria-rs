#!/usr/bin/env bash
# Actual native proof recipe only; root binds the exact source and launcher later.
set -eu
phase="$1"; out="$2"; helper="$3"
case "$phase" in old|corrected) ;; *) exit 2 ;; esac
[[ ! -e "$out" ]]
mkdir -p "$out"
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never RUST_BACKTRACE=0
rustc -Vv > "$out/rustc.txt"
cargo -Vv > "$out/cargo.txt"
git rev-parse HEAD HEAD^{tree} > "$out/checkout.txt"
git status --short --untracked-files=no > "$out/status-before.txt"
[[ ! -s "$out/status-before.txt" ]]
capture() {
    local base="$1"; shift
    local rc=0
    "$@" >"$base.stdout" 2>"$base.stderr" || rc=$?
    printf '%s\n' "$rc" > "$base.exit"
    cat "$base.stdout"; cat "$base.stderr" >&2
}
for profile in debug release; do
    p="$out/$profile"; mkdir -p "$p/sheen" "$p/r85" "$p/r84" "$p/r83"
    profile_args=()
    if [[ "$profile" == release ]]; then profile_args=(--release); fi
    export TRIA_R86_SHEEN_MAP_RAW="$p/sheen"
    capture "$p/legacy" cargo test --locked --offline -p tria-render --test r86_sheen_map_legacy "${profile_args[@]}" -- --nocapture
    capture "$p/api" cargo check --locked --offline -p tria-render --test r86_sheen_map_api "${profile_args[@]}"
    if [[ "$phase" == corrected ]]; then
        capture "$p/desired" cargo test --locked --offline -p tria-render --test r86_sheen_map_desired "${profile_args[@]}" -- --nocapture
    fi
    capture "$p/direct" cargo test --locked --offline -p tria-render --lib "${profile_args[@]}" surface::tests::directional_lights_add_up_on_every_lit_model -- --nocapture
    capture "$p/specular" cargo test --locked --offline -p tria-render --lib "${profile_args[@]}" surface::tests::specular_scales_and_tints_only_the_dielectric_reflection -- --nocapture
    export TRIA_R85_SPECULAR_MAP_RAW="$p/r85"
    capture "$p/r85-legacy" cargo test --locked --offline -p tria-render --test r85_specular_map_legacy "${profile_args[@]}" -- --nocapture
    capture "$p/r85-desired" cargo test --locked --offline -p tria-render --test r85_specular_map_desired "${profile_args[@]}" -- --nocapture
    export TRIA_R84_CLEARCOAT_MAP_RAW="$p/r84"
    capture "$p/r84-legacy" cargo test --locked --offline -p tria-render --test r84_clearcoat_map_legacy "${profile_args[@]}" -- --nocapture
    capture "$p/r84-desired" cargo test --locked --offline -p tria-render --test r84_clearcoat_map_desired "${profile_args[@]}" -- --nocapture
    export TRIA_R83_TOON_GRADIENT_RAW="$p/r83"
    capture "$p/r83-legacy" cargo test --locked --offline -p tria-render --test r83_toon_gradient_legacy "${profile_args[@]}" -- --nocapture
    capture "$p/r83-desired" cargo test --locked --offline -p tria-render --test r83_toon_gradient_desired "${profile_args[@]}" -- --nocapture
done
git status --short --untracked-files=no > "$out/status-after.txt"
[[ ! -s "$out/status-after.txt" ]]
rc=0
extra=()
if [[ "$phase" == corrected ]]; then extra=(--old-pins "$helper/admitted-old-raw.json"); fi
python3 -B "$helper/verify-r86-sheen-map.py" --phase "$phase" --root "$out" --retained-pins "$helper/retained-r85-r84-r83-pins.json" "${extra[@]}" > "$out/verified.json" 2> "$out/verify.stderr" || rc=$?
printf '%s\n' "$rc" > "$out/verify.exit"
cat "$out/verify.stderr" >&2;cat "$out/verified.json"
(cd "$out" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
exit "$rc"
