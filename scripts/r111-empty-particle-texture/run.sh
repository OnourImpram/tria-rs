#!/usr/bin/env bash
# Dedicated R111 strict software Vulkan execution; run once after broad native
# coverage skips this ignored fixture. No GPU hardware/performance claim.
set -euo pipefail
test "$#" = 1
O=$(realpath -m "$1")
test ! -e "$O"; mkdir -p "$O"
R=$(git rev-parse --show-toplevel); cd "$R"
S=scripts/r111-empty-particle-texture
F=crates/tria-wgpu/tests/r111_empty_particle_texture.rs
# Immutable targeted OLD/NEW external witness retained separately. Current pin
# is identical until an independently reviewed rustfmt-only migration.
HISTORICAL_FIXTURE_SHA256=a4d7a9e0bb8a33df932f0261f166d5f78406c19490cff66651c6027dbcdc22f6
CURRENT_FIXTURE_SHA256=5ac282123a2ff0ccf24ea8792a43275f716ed7c1b1eff876279921062a4085b0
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
printf '%s  %s\n' "$CURRENT_FIXTURE_SHA256" "$F" a6f3a263f4370389fcc8591c2d4028d87694f10272091be7f629bad39909b177 "$S/verify.py" 228b5f6a22db089304ea95c2ccb6478014f9ecd291e7609afdd15c457838b6fb "$S/verify-pair.py" 584a6c5d1ffc7df384b25e058a065dee69a95aed18403e36c86a73dd01e2043d "$S/actual-old-receipt.json" | sha256sum --strict -c > "$O/pins.txt"
paths=(crates/tria-wgpu/src/cache.rs "$F" "$S/run.sh" "$S/verify.py" "$S/verify-pair.py" "$S/actual-old-receipt.json")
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
args=(cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu --all-features --test r111_empty_particle_texture r111_cold_decoded_empty_particle_texture_has_no_residency_or_upload -- --ignored --exact --nocapture --test-threads=1)
printf '%q ' "${args[@]}" > "$O/command"; printf '\n' >> "$O/command"
rc=0; "${args[@]}" > "$O/stdout" 2> "$O/stderr" || rc=$?
printf '%s\n' "$rc" > "$O/exit"
cat "$O/stdout"; cat "$O/stderr" >&2
guard=0; python3 -B "$S/verify.py" new "$O" > "$O/receipt.json" 2> "$O/guard.stderr" || guard=$?
printf '%s\n' "$guard" > "$O/guard.exit"
cat "$O/receipt.json"; cat "$O/guard.stderr" >&2
test "$guard" = 0; test ! -s "$O/guard.stderr"
pair=0; python3 -B "$S/verify-pair.py" "$S/actual-old-receipt.json" "$O/receipt.json" > "$O/pair-receipt.json" 2> "$O/pair.stderr" || pair=$?
printf '%s\n' "$pair" > "$O/pair.exit"
cat "$O/pair-receipt.json"; cat "$O/pair.stderr" >&2
test "$pair" = 0; test ! -s "$O/pair.stderr"
snapshot > "$O/source-after.tsv"
cmp "$O/source-before.tsv" "$O/source-after.tsv"
