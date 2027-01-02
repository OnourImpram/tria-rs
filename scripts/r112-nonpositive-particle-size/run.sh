#!/usr/bin/env bash
# Dedicated R112 strict software Vulkan execution; run once after broad native
# coverage skips this ignored fixture. No GPU hardware/performance claim.
set -euo pipefail
test "$#" = 1
O=$(realpath -m "$1")
test ! -e "$O"; mkdir -p "$O"
R=$(git rev-parse --show-toplevel); cd "$R"
S=scripts/r112-nonpositive-particle-size
F=crates/tria-wgpu/tests/r112_nonpositive_particle_size.rs
# Immutable targeted OLD/NEW external witness retained separately. Current pin
# is identical until an independently reviewed rustfmt-only migration.
HISTORICAL_FIXTURE_SHA256=ee839efd065d9c6d1c53f89d54144b53af8c3bf2b037589f693f04cf0ed00db0
CURRENT_FIXTURE_SHA256=d572b1349e299f0c1abf324c079fb81fc33bed04efe3f25d28aed8ce71f81e92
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
printf '%s  %s\n' 35d85a917deec091daff91591469fe02c75bc5b77dc640432d70378ecdaadef7 crates/tria-wgpu/shaders/particles_v4.wgsl "$CURRENT_FIXTURE_SHA256" "$F" 1edd6a1cae61ff25a258e3632ec1e4ef6a3385320947b5423638ff3338d749bc "$S/verify.py" ffe3c474d3cb6f00d42cd6925665959a10607bef631ab48c64da64b19fe98b09 "$S/verify-pair.py" 52db9442176d1df8a7232ea763a69688c294e2208add8b626af5dae70921df19 "$S/actual-old-receipt.json" | sha256sum --strict -c > "$O/pins.txt"
paths=(crates/tria-wgpu/shaders/particles_v4.wgsl crates/tria-wgpu/src/pipeline.rs crates/tria-render/src/frame.rs crates/tria-render/src/raster.rs "$F" "$S/run.sh" "$S/verify.py" "$S/verify-pair.py" "$S/actual-old-receipt.json")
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
args=(cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu --all-features --test r112_nonpositive_particle_size r112_nonpositive_particle_size_must_not_render -- --ignored --exact --nocapture --test-threads=1)
printf '%q ' "${args[@]}" > "$O/command"; printf '\n' >> "$O/command"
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
