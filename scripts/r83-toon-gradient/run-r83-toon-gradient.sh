#!/usr/bin/env bash
# Root enclosing job verifies exact canonical/helper source pins and prefetches locked dependencies.
set -eu
phase="$1"
out="$2"
helper="$3"
case "$phase" in old|corrected) ;; *) exit 2 ;; esac
[[ ! -e "$out" ]]
mkdir -p "$out"
export CARGO_TERM_COLOR=never RUST_BACKTRACE=0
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
    cat "$base.stdout"
    cat "$base.stderr" >&2
}
for profile in debug release; do
    p="$out/$profile"
    mkdir -p "$p/toon" "$p/r82"
    profile_args=()
    if [[ "$profile" == release ]]; then profile_args=(--release); fi
    export TRIA_R83_TOON_GRADIENT_RAW="$p/toon"
    capture "$p/legacy" cargo test --locked --offline -p tria-render --test r83_toon_gradient_legacy "${profile_args[@]}" -- --nocapture
    capture "$p/api" cargo check --locked --offline -p tria-render --test r83_toon_gradient_api "${profile_args[@]}"
    if [[ "$phase" == corrected ]]; then
        capture "$p/desired" cargo test --locked --offline -p tria-render --test r83_toon_gradient_desired "${profile_args[@]}" -- --nocapture
    fi
    capture "$p/toon-band" cargo test --locked --offline -p tria-render --lib "${profile_args[@]}" surface::tests::toon_light_takes_the_nearest_band -- --nocapture
    capture "$p/toon-surface" cargo test --locked --offline -p tria-render --lib "${profile_args[@]}" surface::tests::toon_surface_reflects_banded_diffuse_light_alone -- --nocapture
    capture "$p/toon-directionals" cargo test --locked --offline -p tria-render --lib "${profile_args[@]}" surface::tests::directional_lights_add_up_on_every_lit_model -- --nocapture
    export TRIA_R82_OBJECT_NORMAL_RAW="$p/r82"
    capture "$p/r82-legacy" cargo test --locked --offline -p tria-render --test r82_object_normal_legacy "${profile_args[@]}" -- --nocapture
    capture "$p/r82-desired" cargo test --locked --offline -p tria-render --test r82_object_normal_desired "${profile_args[@]}" -- --nocapture
done
git status --short --untracked-files=no > "$out/status-after.txt"
[[ ! -s "$out/status-after.txt" ]]
rc=0
extra=()
if [[ "$phase" == corrected ]]; then extra=(--old-pins "$helper/admitted-old-raw.json"); fi
python3 "$helper/verify-r83-toon-gradient.py" --phase "$phase" --root "$out" --retained-pins "$helper/retained-r82-pins.json" "${extra[@]}" >"$out/verified.json" 2>"$out/verify.stderr" || rc=$?
printf '%s\n' "$rc" > "$out/verify.exit"
cat "$out/verify.stderr" >&2
cat "$out/verified.json"
(
    cd "$out"
    find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
)
exit "$rc"
