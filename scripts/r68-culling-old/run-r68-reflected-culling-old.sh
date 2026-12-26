#!/usr/bin/env bash
# Prospective old-only runner. Root must authorize the accepted R67 re-pin
# and run the actual pinned host; never execute against an unaccepted source.
set -euo pipefail
[[ $# == 2 ]] || { echo 'usage: RUN FRESH_E H' >&2; exit 2; }
E=$(realpath -m "$1");H=$(realpath "$2")
test ! -e "$E";mkdir -p "$E"
(cd "$H";sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
git rev-parse HEAD HEAD^{tree} > "$E/checkout.txt"
{ rustc -Vv; cargo -V; uname -a; } > "$E/toolchain-host.txt"
# GPU old modes must use actual software Vulkan; adapter names and reported
# sample counts are independently verified by both strict raw classifiers.
export WGPU_BACKEND=vulkan TRIA_R68_REQUIRE_SOFTWARE_VULKAN=1
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"
capture() {
    local out=$1 rc;shift
    if "$@" > "$out.log" 2>&1;then rc=0;else rc=$?;fi
    printf '%s\n' "$rc" > "$out.exit"
}
for profile in debug release; do
    D="$E/cpu-$profile";mkdir -p "$D/raw"
    flags=();[[ "$profile" == release ]] && flags=(--release)
    capture "$D/actual" env TRIA_R68_CULL_RAW_DIR="$D/raw" cargo test --locked "${flags[@]}" -p tria-render --test r68_reflected_static_culling -- --nocapture --test-threads=1
    capture "$D/guard" python3 -B "$H/verify-r68-reflected-static-culling.py" --phase old --backend cpu         --log "$D/actual.log" --exit "$D/actual.exit" --raw "$D/raw" --receipt "$D/receipt.json"
done
D="$E/gpu-primary";mkdir -p "$D/raw"
capture "$D/actual" env TRIA_R68_CULL_RAW_DIR="$D/raw" cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml     --test r68_reflected_static_culling -- --ignored --nocapture --test-threads=1
capture "$D/guard" python3 -B "$H/verify-r68-reflected-static-culling.py" --phase old --backend gpu     --log "$D/actual.log" --exit "$D/actual.exit" --raw "$D/raw" --receipt "$D/receipt.json"
D="$E/gpu-pair";mkdir -p "$D/raw"
capture "$D/actual" env TRIA_R68_CULL_PAIR_RAW_DIR="$D/raw" cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml     --test r68_reflected_same_mesh_batches -- --ignored --nocapture --test-threads=1
capture "$D/guard" python3 -B "$H/verify-r68-reflected-same-mesh-batches.py" --phase old     --log "$D/actual.log" --exit "$D/actual.exit" --raw "$D/raw" --receipt "$D/receipt.json"
# All four desired tests are genuinely runtime-red before the old proof
# is admitted. Preserve actual partial/setup failures rather than accepting
# nonzero cargo statuses as sufficient evidence.
capture "$E/joined" python3 -B "$H/verify-r68-reflected-culling-old-joined.py" --root "$E" --helpers "$H"
if [[ $(cat "$E/joined.exit") != 0 ]];then cat "$E/joined.log" >&2;exit 1;fi
