#!/usr/bin/env bash
# Corrected R78 actual native GPU depth-only scope and exact historical adjacent maps.
set -euo pipefail
test "$#" = 2
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
H="$ROOT/scripts/r78-gpu-depth-corrected"; E=$(realpath -m "$1"); P=$(realpath "$2")
test ! -e "$E"; mkdir -p "$E/raw"
manifest(){ (cd "$E" && find . -type f ! -path ./SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){ local name=$1 rc=0; shift; "$@" > "$E/$name.log" 2>&1 || rc=$?; printf '%s\n' "$rc" > "$E/$name.exit"; printf 'R78_GPU_DEPTH_CORRECTED_COMMAND %s exit=%s\n' "$name" "$rc"; tail -5 "$E/$name.log" || true; }
parent(){ git cat-file -p "$1" | sed -n '/^$/,$d;s/^parent //p'; }
{
    test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?exact corrected helper}"
    test -z "$(git status --porcelain --untracked-files=no)"
    base=860977d59977eb43b973dde5b2b6e5995aa0b95c
    test "$(git rev-parse "$base^{tree}")" = fd949c44a2362553485cae86de718d832626a163
    normalized=${TRIA_R78_NORMALIZED:?}
    preformat=${TRIA_R78_PREFORMAT:?}
    canonical=${TRIA_R78_CORRECTED_TEST:?}
    test "$(parent HEAD)" = "$normalized"
    test "$(git rev-parse "$normalized^{tree}")" = "${TRIA_R78_NORMALIZED_TREE:?}"
    test "$(parent "$normalized")" = "$preformat"
    test "$(git rev-parse "$preformat^{tree}")" = "${TRIA_R78_PREFORMAT_TREE:?}"
    test "$(parent "$preformat")" = "$canonical"
    test "$(git rev-parse "$canonical^{tree}")" = "${TRIA_R78_CORRECTED_TEST_TREE:?}"
    test "$(parent "$canonical")" = "$base"
    old=a7a4923eb165f427b27b9c55055a26b60f91ec64
    test "$(git rev-parse "$old^{tree}")" = 2afcc2ff2b523959bb059eafebf3351a3fc7ac91
    test "$(parent "$old")" = "$base"
    test "$(git diff --name-only "$old" "$canonical")" = "$(printf '%s\n' apps/studio/src/r78_gizmo_controls_tests.rs scripts/r78-studio-gizmo/gizmo-browser.cjs scripts/r78-studio-gizmo/verify-gizmo.py)"
    for p in crates/tria-wgpu/tests/r78_gpu_depth_only_desired.rs crates/tria-wgpu/tests/r78_gpu_depth_only_legacy.rs crates/tria-wgpu/tests/r78_gpu_depth_only_support/mod.rs; do
        git diff --quiet "$canonical" "$old" -- "$p"
    done
    for oid in HEAD "$normalized" "$preformat" "$canonical" "$old" "$base"; do git rev-parse "$oid"; git cat-file -p "$oid" | sed -n '1,2p'; done
    sha256sum -c "$H/source-and-helper.sha256"
    test "${RUSTUP_TOOLCHAIN:?}" = 1.101.0
    rustc --version --verbose; cargo --version
    test "${WGPU_BACKEND:?}" = vulkan
    test -f "${VK_ICD_FILENAMES:?}"
    case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) exit 1;; esac
    sha256sum "$VK_ICD_FILENAMES"; dpkg-query -W mesa-vulkan-drivers libvulkan1
} > "$E/source-and-tools.log" 2>&1
cp "$H/source-and-helper.sha256" "$E/source-and-helper.sha256"
cp "$H/retained-anchors.json" "$E/retained-anchors.json"
test -d "$P" && cp -a "$P" "$E/prior"
capture pure python3 -B "$H/verify.py" --pure
capture old-replay python3 -B "$H/verify-old.py" "$ROOT" "$E/prior" "$E/old-replayed-receipt.json"
test "$(cat "$E/pure.exit")" = 0
test "$(cat "$E/old-replay.exit")" = 0
export CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture actual env TRIA_R78_GPU_DEPTH_EVIDENCE="$E/raw" "${P[@]}" --test r78_gpu_depth_only_desired r78_gpu_depth_only_desired -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify.py" --phase desired --log "$E/actual.log" --raw "$E/raw" --exit "$(cat "$E/actual.exit")" --prior "$E/old-replayed-receipt.json" --out "$E/receipt.json"
capture r77 env TRIA_R77_GPU_OPACITY_EVIDENCE="$E/r77" "${P[@]}" --test r77_gpu_opacity_map_desired r77_gpu_opacity_map_desired -- --ignored --exact --nocapture --test-threads=1
capture r76 env TRIA_R76_GPU_VIEWPORT_EVIDENCE="$E/r76" "${P[@]}" --test r76_gpu_display_viewport_desired r76_gpu_display_viewport_desired -- --ignored --exact --nocapture --test-threads=1
capture r68-pair env TRIA_R68_REQUIRE_SOFTWARE_VULKAN=1 "${P[@]}" --test r68_reflected_same_mesh_batches r68_gpu_same_mesh_parity_batches -- --ignored --exact --nocapture --test-threads=1
capture r68-order env TRIA_R68_REQUIRE_SOFTWARE_VULKAN=1 "${P[@]}" --test r68_reflected_intra_group_order r68_gpu_reflected_intra_group_order_and_shadow_runs -- --ignored --exact --nocapture --test-threads=1
capture r54-bundle "${P[@]}" --lib gpu::r54_static_bundle_tests::r54_static_opaque_bundle_actual_reuse_and_fallback -- --ignored --exact --nocapture --test-threads=1
capture retained python3 -B "$H/verify-retained.py" "$E" "$H/retained-anchors.json" "$E/retained-receipt.json"
for n in pure old-replay actual guard r77 r76 r68-pair r68-order r54-bundle retained; do printf '%s=%s\n' "$n" "$(cat "$E/$n.exit")"; done | tee "$E/terminal.txt"
for n in pure old-replay actual guard r77 r76 r68-pair r68-order r54-bundle retained; do test "$(cat "$E/$n.exit")" = 0; done
