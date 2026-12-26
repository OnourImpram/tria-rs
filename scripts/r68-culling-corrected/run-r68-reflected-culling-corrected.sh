#!/usr/bin/env bash
# Root-authorized corrected native proof. All original fixtures exact except
# root formatter normalization, with the separate post-admission order control.
set -euo pipefail
[[ $# == 2 ]] || { echo 'usage: RUN FRESH_E H' >&2; exit 2; }
E=$(realpath -m "$1");H=$(realpath "$2");test ! -e "$E";mkdir -p "$E"
(cd "$H";sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
git rev-parse HEAD HEAD^{tree} > "$E/checkout.txt"
{ rustc -Vv; cargo -V; uname -a; } > "$E/toolchain-host.txt"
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
    capture "$D/guard" python3 -B "$H/verify-r68-reflected-static-culling.py" --phase corrected --backend cpu --log "$D/actual.log" --exit "$D/actual.exit" --raw "$D/raw" --receipt "$D/receipt.json" --old-receipt "$H/old-actual-cpu.json"
done
D="$E/gpu-primary";mkdir -p "$D/raw"
capture "$D/actual" env TRIA_R68_CULL_RAW_DIR="$D/raw" cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r68_reflected_static_culling -- --ignored --nocapture --test-threads=1
capture "$D/guard" python3 -B "$H/verify-r68-reflected-static-culling.py" --phase corrected --backend gpu --log "$D/actual.log" --exit "$D/actual.exit" --raw "$D/raw" --receipt "$D/receipt.json" --old-receipt "$H/old-actual-gpu-primary.json"
D="$E/gpu-pair";mkdir -p "$D/raw"
capture "$D/actual" env TRIA_R68_CULL_PAIR_RAW_DIR="$D/raw" cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r68_reflected_same_mesh_batches -- --ignored --nocapture --test-threads=1
capture "$D/guard" python3 -B "$H/verify-r68-reflected-same-mesh-batches.py" --phase corrected --log "$D/actual.log" --exit "$D/actual.exit" --raw "$D/raw" --receipt "$D/receipt.json" --old-receipt "$H/old-actual-gpu-pair.json"
D="$E/gpu-order";mkdir -p "$D/raw"
capture "$D/actual" env TRIA_R68_CULL_ORDER_RAW_DIR="$D/raw" cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r68_reflected_intra_group_order -- --ignored --nocapture --test-threads=1
capture "$D/guard" python3 -B "$H/verify-r68-reflected-intra-group-order.py" --log "$D/actual.log" --exit "$D/actual.exit" --raw "$D/raw" --receipt "$D/receipt.json"
capture "$E/joined" python3 -B "$H/verify-r68-reflected-culling-corrected-joined.py" --root "$E" --helpers "$H"
if [[ $(cat "$E/joined.exit") != 0 ]];then cat "$E/joined.log" >&2;exit 1;fi
