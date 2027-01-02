#!/usr/bin/env bash
# Dedicated R113 strict software Vulkan execution; run once after broad native
# coverage skips this ignored fixture. No GPU hardware/performance claim.
set -euo pipefail
test "$#" = 1
O=$(realpath -m "$1")
test ! -e "$O"; mkdir -p "$O"
R=$(git rev-parse --show-toplevel); cd "$R"
S=scripts/r113-particle-additive-alpha
F=crates/tria-wgpu/tests/r113_particle_additive_alpha.rs
# Immutable targeted OLD/NEW external witness retained separately. Current pin
# is identical until an independently reviewed rustfmt-only migration.
HISTORICAL_FIXTURE_SHA256=ad834efc1c18b86ce03bb623b983f2c8faa4081984a1730b2d59fe7edef9621e
CURRENT_FIXTURE_SHA256=cf4641a9837bee91cb1ad45812866dbd74e054eea7646181e1c58248ba4d97c0
HISTORICAL_PIPELINE_SHA256=9d22547aeabc09367ec48753487d158afe2a5f03c9191037ad656884674c5528
CURRENT_PIPELINE_SHA256=9d22547aeabc09367ec48753487d158afe2a5f03c9191037ad656884674c5528
manifest() {
    (cd "$O" || exit 1; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null)
}
finish() {
    local rc=$?
    trap - EXIT
    printf '%s\n' "$rc" > "$O/gate.exit"
    if ! manifest; then
        rc=1; printf '%s\n' "$rc" > "$O/gate.exit"
        manifest || true
    fi
    exit "$rc"
}
trap finish EXIT
printf '%s\n' "$HISTORICAL_FIXTURE_SHA256" > "$O/historical-fixture.sha256"
printf '%s\n' "$HISTORICAL_PIPELINE_SHA256" > "$O/historical-pipeline.sha256"
printf '%s  %s\n' "$CURRENT_PIPELINE_SHA256" crates/tria-wgpu/src/pipeline.rs "$CURRENT_FIXTURE_SHA256" "$F" f89fa38c6a356e8a5467966657165f7b9c6f0c25bb68c8c14ba770ac84189ee2 "$S/verify.py" b8a7c251579a98c1dde54ebb2f5fe5202522b1168e8d0f898386754f939a1ec5 "$S/verify-pair.py" 27305315e2c7b6106628288768fdeebc5ce3c37da0cf53de42cf91e64c9b4982 "$S/actual-old-receipt.json" 9b0dc96ca8c937744e756eb5776721a7c0d2f954c31dc061231b25bbd757221b "$S/actual-old-channels.json" | sha256sum --strict -c > "$O/pins.txt"
paths=(crates/tria-wgpu/src/pipeline.rs crates/tria-wgpu/src/scene.rs crates/tria-wgpu/src/gpu.rs crates/tria-wgpu/src/cache.rs crates/tria-wgpu/shaders/particles_v4.wgsl crates/tria-render/src/frame.rs crates/tria-render/src/raster.rs "$F" "$S/run.sh" "$S/verify.py" "$S/verify-pair.py" "$S/actual-old-receipt.json" "$S/actual-old-channels.json")
snapshot() {
    git rev-parse HEAD HEAD^{tree}
    local path ref current
    for path in "${paths[@]}"; do
        ref=$(git rev-parse "HEAD:$path")
        current=$(git hash-object "$path")
        test "$ref" = "$current"
        printf '%s\t%s\t' "$ref" "$path"
        sha256sum "$path" | cut -d' ' -f1
    done
}
snapshot > "$O/source-before.tsv"
{ rustc -Vv; cargo -Vv; } > "$O/toolchain.log"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" = 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}" WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
export XDG_RUNTIME_DIR="$O/xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
{ printf '%s\n' "$VK_ICD_FILENAMES"; sha256sum "$VK_ICD_FILENAMES"; } > "$O/adapter.txt"
args=(cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu --all-features --test r113_particle_additive_alpha r113_additive_particle_alpha_preserves_destination -- --ignored --exact --nocapture --test-threads=1)
printf '%q ' "${args[@]}" > "$O/command"; printf '\n' >> "$O/command"
export TRIA_R113_RAW="$O/raw"
rc=0; "${args[@]}" > "$O/stdout" 2> "$O/stderr" || rc=$?
printf '%s\n' "$rc" > "$O/exit"
cat "$O/stdout"; cat "$O/stderr" >&2
guard=0; python3 -B "$S/verify.py" new "$O" > "$O/receipt.json" 2> "$O/guard.stderr" || guard=$?
printf '%s\n' "$guard" > "$O/guard.exit"
cat "$O/receipt.json"; cat "$O/guard.stderr" >&2
test "$rc" = 0; test "$guard" = 0; test ! -s "$O/guard.stderr"
pair=0; python3 -B "$S/verify-pair.py" "$S/actual-old-receipt.json" "$S/actual-old-channels.json" "$O/receipt.json" "$O/raw" > "$O/pair-receipt.json" 2> "$O/pair.stderr" || pair=$?
printf '%s\n' "$pair" > "$O/pair.exit"
cat "$O/pair-receipt.json"; cat "$O/pair.stderr" >&2
test "$pair" = 0; test ! -s "$O/pair.stderr"
snapshot > "$O/source-after.tsv"
cmp "$O/source-before.tsv" "$O/source-after.tsv"
