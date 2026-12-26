#!/usr/bin/env bash
# Actual old ordinary render and isolated missing API; corrected adds desired runtime.
set -euo pipefail
test "$#" -ge 3 && test "$#" -le 4
mode=$1
E=$(realpath -m "$2")
H=$(realpath "$3")
[[ "$mode" == old || "$mode" == corrected ]]
if [[ "$mode" == old ]]; then test "$#" == 3; else test "$#" == 4; OLD=$(realpath "$4"); fi
test ! -e "$E"
mkdir -p "$E"
finish() {
    local rc=$?
    trap - EXIT
    if ! (cd "$E" && find . -type f ! -path ./SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
: "${RUSTUP_TOOLCHAIN:?pinned source toolchain}"
{ rustc -Vv; cargo -Vv; uname -a; } > "$E/toolchain.log"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
(cd "$H" && sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
python3 -B "$H/verify-r75-render-viewport.py" --self-test > "$E/pure.log"
export CARGO_NET_OFFLINE=true
for profile in debug release; do
    R="$E/$profile"
    mkdir -p "$R"
    flags=()
    if [[ "$profile" == release ]]; then flags=(--release); fi
    L="$R/legacy"
    mkdir -p "$L/raw"
    rc=0
    TRIA_R75_VIEWPORT_RAW_DIR="$L/raw" cargo test --locked --offline -p tria-render "${flags[@]}" \
        --test r75_render_viewport_legacy r75_legacy_full_viewport_charts_and_replace \
        -- --exact --nocapture --test-threads=1 > "$L/run.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$L/run.exit"
    rc=0
    cargo check --locked --offline -p tria-render "${flags[@]}" --test r75_render_viewport_desired \
        --message-format=json > "$R/api.jsonl" 2> "$R/api.stderr" || rc=$?
    printf '%s\n' "$rc" > "$R/api.exit"
    if [[ "$mode" == corrected ]]; then
        D="$R/desired"
        mkdir -p "$D/raw"
        rc=0
        TRIA_R75_VIEWPORT_RAW_DIR="$D/raw" cargo test --locked --offline -p tria-render "${flags[@]}" \
            --test r75_render_viewport_desired r75_desired_render_viewport_and_atomic_rejections \
            -- --exact --nocapture --test-threads=1 > "$D/run.log" 2>&1 || rc=$?
        printf '%s\n' "$rc" > "$D/run.exit"
    fi
done
args=()
if [[ "$mode" == corrected ]]; then args=(--old-receipt "$OLD"); fi
rc=0
python3 -B "$H/verify-r75-render-viewport.py" --mode "$mode" --root "$E" "${args[@]}" --out "$E/joined.json" > "$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/guard.exit"
cat "$E/guard.log"
test "$rc" = 0
