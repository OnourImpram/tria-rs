#!/usr/bin/env bash
# Dedicated R114 strict software Vulkan execution; run once after broad native
# coverage skips this ignored fixture. No GPU hardware/performance claim.
set -euo pipefail
test "$#" = 1
O=$(realpath -m "$1")
test ! -e "$O"; mkdir -p "$O"
R=$(git rev-parse --show-toplevel); cd "$R"
S=scripts/r114-custom-caster-residency
F=crates/tria-wgpu/tests/r114_custom_caster_residency.rs
# Immutable targeted OLD/NEW external witness retained separately. Current pin
# is identical until an independently reviewed rustfmt-only migration.
HISTORICAL_FIXTURE_SHA256=f12a09248a68c616607ba6809aa55e1f137fde6f40debb186e80cf7bff872b1c
CURRENT_FIXTURE_SHA256=726cac111f792fe5e16dc65b01a38df66191c584c8692d4181cd4c04c278fb9e
HISTORICAL_CACHE_SHA256=df6ac1cd15d4f1daeebc6385f9ef794a72637182710fb9d7ec5d3b4db80e2561
CURRENT_CACHE_SHA256=df6ac1cd15d4f1daeebc6385f9ef794a72637182710fb9d7ec5d3b4db80e2561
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
printf '%s\n' "$HISTORICAL_CACHE_SHA256" > "$O/historical-cache.sha256"
printf '%s  %s\n' "$CURRENT_CACHE_SHA256" crates/tria-wgpu/src/cache.rs "$CURRENT_FIXTURE_SHA256" "$F" 4b009b958b80a6d9d8abf63c86f666e252a9d24da3090180e9fa617c52c98685 "$S/verify.py" 991dd4de15ada007ef768377164358bf10321c202abdc754b5a2db0f4386b9dc "$S/verify-pair.py" 7fb409545c4d52c9fb1cc0b54d9dbfb014f1df6cc306c1dd9091afbc603b981b "$S/actual-old-receipt.json" | sha256sum --strict -c > "$O/pins.txt"
paths=(crates/tria-wgpu/src/pipeline.rs crates/tria-wgpu/src/scene.rs crates/tria-wgpu/src/gpu.rs crates/tria-wgpu/src/cache.rs crates/tria-render/src/frame.rs "$F" "$S/run.sh" "$S/verify.py" "$S/verify-pair.py" "$S/actual-old-receipt.json")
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
args=(cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu --all-features --test r114_custom_caster_residency r114_offcamera_custom_casters_do_not_upload_unused_resources -- --ignored --exact --nocapture --test-threads=1)
printf '%q ' "${args[@]}" > "$O/command"; printf '\n' >> "$O/command"
export TRIA_R114_RAW="$O/raw"
rc=0; "${args[@]}" > "$O/stdout" 2> "$O/stderr" || rc=$?
printf '%s\n' "$rc" > "$O/exit"
cat "$O/stdout"; cat "$O/stderr" >&2
guard=0; python3 -B "$S/verify.py" new "$O" > "$O/receipt.json" 2> "$O/guard.stderr" || guard=$?
printf '%s\n' "$guard" > "$O/guard.exit"
cat "$O/receipt.json"; cat "$O/guard.stderr" >&2
test "$rc" = 0; test "$guard" = 0; test ! -s "$O/guard.stderr"
pair=0; python3 -B "$S/verify-pair.py" "$S/actual-old-receipt.json" "$O/receipt.json" > "$O/pair-receipt.json" 2> "$O/pair.stderr" || pair=$?
printf '%s\n' "$pair" > "$O/pair.exit"
cat "$O/pair-receipt.json"; cat "$O/pair.stderr" >&2
test "$pair" = 0; test ! -s "$O/pair.stderr"
snapshot > "$O/source-after.tsv"
cmp "$O/source-before.tsv" "$O/source-after.tsv"
