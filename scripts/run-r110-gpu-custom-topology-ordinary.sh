#!/usr/bin/env bash
# Permanent strict Linux software-Vulkan native proof; broad strict adapter
# tests exclude this exact ignored fixture so it executes only once per job.
set -euo pipefail
test "$#" = 1
E="$(realpath -m "$1")"
H="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
ROOT="$(cd -- "$H/.." && pwd -P)"
cd "$ROOT"
test ! -e "$E"
mkdir -p "$E"
manifest() {
    (cd "$E" || exit 1; find . -type f ! -path ./SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null)
}
finish() {
    local rc=$?
    trap - EXIT
    printf '%s\n' "$rc" > "$E/gate.exit"
    if ! manifest; then
        rc=1
        printf '%s\n' "$rc" > "$E/gate.exit"
        manifest || true
    fi
    exit "$rc"
}
trap finish EXIT
fixture=crates/tria-wgpu/tests/r110_custom_raw_topology.rs
guard=scripts/verify-r110-gpu-custom-topology.py
runner=scripts/run-r110-gpu-custom-topology-ordinary.sh
scene=crates/tria-wgpu/src/scene.rs
# Historical isolated OLD/NEW frozen fixture SHA256: 3bf0bf7eeafdf685b3252ed323e1856fd39d7fa728e263e3916973817ca53c2f
# Current fixture differs only by independently audited actual rustfmt spacing.
# Preserve the frozen tested fixture and observer. Record the current checkout
# identity rather than pinning all future releases to the R110 scene blob.
printf '%s  %s\n%s  %s\n' 0c731e1ae11bc7165f618a994121db4a0e1e6a437b9f56ff92074a8e901dabe1 "$fixture" e9faf8d120c724f517be52a8d3e325c6c14ee15166cc2b5f20d90eccf9ed1eb0 "$guard" > "$E/frozen-pins.sha256"
sha256sum --strict -c "$E/frozen-pins.sha256" > "$E/frozen-pins.log"
source_snapshot() {
    git rev-parse HEAD 'HEAD^{tree}'
    for file in "$scene" "$fixture" "$guard" "$runner"; do
        local blob
        blob="$(git rev-parse "HEAD:$file")"
        test "$(git hash-object "$file")" = "$blob"
        printf '%s  %s  %s\n' "$blob" "$(sha256sum "$file" | cut -d ' ' -f 1)" "$file"
    done
}
source_snapshot > "$E/source-before.txt"
{ rustc -Vv; cargo -Vv; } > "$E/toolchain.log"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" = 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}" WGPU_BACKEND=vulkan CARGO_TERM_COLOR=never
export XDG_RUNTIME_DIR="$E/xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
{
    printf 'WGPU_BACKEND=%s\nVK_ICD_FILENAMES=%s\nVK_DRIVER_FILES=%s\n' "$WGPU_BACKEND" "$VK_ICD_FILENAMES" "$VK_DRIVER_FILES"
    sha256sum "$VK_ICD_FILENAMES"
} > "$E/adapter.log"
# The strict caller has already built the all-feature locked native suite.
cmd=(cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --all-features --test r110_custom_raw_topology r110_visible_raw_custom_shader_topology_requires_typed_denial -- --exact --ignored --nocapture --test-threads=1)
printf '%q ' "${cmd[@]}" > "$E/command.txt"
printf '\n' >> "$E/command.txt"
rc=0
"${cmd[@]}" > "$E/stdout.log" 2> "$E/stderr.log" || rc=$?
printf '%s\n' "$rc" > "$E/exit.txt"
cat "$E/stdout.log"; cat "$E/stderr.log" >&2
verified=0
python3 -B "$guard" "$E/stdout.log" "$E/stderr.log" "$E/exit.txt" > "$E/independent-receipt.json" 2> "$E/oracle.stderr" || verified=$?
printf '%s\n' "$verified" > "$E/oracle.exit"
cat "$E/independent-receipt.json"; cat "$E/oracle.stderr" >&2
source_snapshot > "$E/source-after.txt"
cmp -s "$E/source-before.txt" "$E/source-after.txt"
test "$rc" = 0
test "$verified" = 0
test ! -s "$E/oracle.stderr"
