#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
P=$(realpath "$1"); O=$(realpath -m "$2")
test ! -e "$O"; mkdir "$O"
test "$(git rev-parse HEAD^{tree})" = 6b5640a8bb9efded4c162d16bd469893ef2edd57
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source.txt"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" = 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}" WGPU_BACKEND=vulkan
export XDG_RUNTIME_DIR="$O/xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
{ printf '%s\n' "$VK_ICD_FILENAMES"; sha256sum "$VK_ICD_FILENAMES"; } > "$O/adapter.txt"
rc=0; cargo fetch --locked --manifest-path crates/tria-wgpu/Cargo.toml > "$O/fetch.stdout" 2> "$O/fetch.stderr" || rc=$?
printf '%s\n' "$rc" > "$O/fetch.exit"; test "$rc" = 0
# The standalone GPU workspace has its own manifest.
args=(cargo test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu --all-features --test r112_nonpositive_particle_size r112_nonpositive_particle_size_must_not_render -- --ignored --exact --nocapture --test-threads=1)
printf '%q ' "${args[@]}" > "$O/command"; printf '\n' >> "$O/command"
rc=0; "${args[@]}" > "$O/stdout" 2> "$O/stderr" || rc=$?
printf '%s\n' "$rc" > "$O/exit"
guard=0; python3 -B "$P/gpu/verify.py" new "$O" > "$O/receipt.json" 2> "$O/guard.stderr" || guard=$?
printf '%s\n' "$guard" > "$O/guard.exit"
test "$rc" = 0
test "$guard" = 0
test ! -s "$O/guard.stderr"
python3 -B "$P/gpu/verify-pair.py" "$P/gpu/actual-old-receipt.json" "$O/receipt.json" > "$O/pair.json"
test -z "$(git status --porcelain)"
