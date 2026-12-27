#!/usr/bin/env bash
# R77 corrected independent opacity profile; immutable old and adjacent anchors.
set -euo pipefail
test "$#" = 2
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
H="$ROOT/scripts/r77-gpu-opacity-corrected"; E=$(realpath -m "$1"); OLD=$(realpath "$2")
test ! -e "$E"; mkdir -p "$E"
mkdir "$E/raw" "$E/r69-raw" "$E/r69-supp-raw" "$E/r72-cpu-raw" "$E/r72-gpu-raw" "$E/r73-raw"
cp -a "$OLD" "$E/prior"
manifest(){ (cd "$E" && find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){ local name=$1 rc=0; shift; "$@" > "$E/$name.log" 2>&1 || rc=$?; printf '%s\n' "$rc" > "$E/$name.exit"; printf 'R77_GPU_OPACITY_CORRECTED_COMMAND %s exit=%s\n' "$name" "$rc"; tail -5 "$E/$name.log" || true; }
parent(){ git cat-file -p "$1" | sed -n '/^$/,$d;s/^parent //p'; }
{
    test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?exact helper}"
    test -z "$(git status --porcelain --untracked-files=no)"
    product=${TRIA_R77_PRODUCT_COMMIT:?repair child}
    normalized=564c46d8a54854101d5ba71871e5a97ff385d162
    preformat=${TRIA_R77_PREFORMAT_COMMIT:?preformat}
    canonical=2e391e6c66dba52570a9d27afa7ab7ee95acef8a
    accepted=e49421299acf045a49c0c4cb439e5ef04e20bbf7
    test "$(parent HEAD)" = "$product"
    test "$(git rev-parse "$product^{tree}")" = "${TRIA_R77_PRODUCT_TREE:?normalized tree}"
    test "$(parent "$product")" = "$normalized"
    test "$(git rev-parse "$normalized^{tree}")" = 7946872c87bc23b49f4fd1ddeb8403facb224c57
    test "$(git diff --name-only "$normalized" "$product")" = crates/tria-geometry/src/formats.rs
    test "$(parent "$normalized")" = "$preformat"
    test "$preformat" = c38553d4f697e18642d35cbaf18cdf0d7092df4f
    test "$(git rev-parse "$preformat^{tree}")" = "${TRIA_R77_PREFORMAT_TREE:?preformat tree}"
    test "$(parent "$preformat")" = "$canonical"
    test "$(git rev-parse "$canonical^{tree}")" = b22202b6c3970cd533a9db6e6d639b03d819b934
    test "$(parent "$canonical")" = "$accepted"
    test "$(git rev-parse "$accepted^{tree}")" = 6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6
    for oid in HEAD "$product" "$normalized" "$preformat" "$canonical" "$accepted"; do git rev-parse "$oid"; git cat-file -p "$oid" | sed -n '1,2p'; done
    sha256sum -c "$H/source-and-helper.sha256"
    test "${RUSTUP_TOOLCHAIN:?pinned compiler}" = 1.101.0
    rustc --version --verbose; cargo --version
    test "${WGPU_BACKEND:?actual backend}" = vulkan
    test -f "${VK_ICD_FILENAMES:?actual ICD}"
    case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) exit 1;; esac
    sha256sum "$VK_ICD_FILENAMES"; dpkg-query -W mesa-vulkan-drivers libvulkan1
} > "$E/source-and-tools.log" 2>&1
cp "$H/source-and-helper.sha256" "$E/source-and-helper.sha256"
capture pure python3 -B "$H/verify.py" --pure
capture old-replay python3 -B "$H/replay-old.py" --root "$E/prior" --out "$E/old-replayed.json"
test "$(cat "$E/pure.exit")" = 0
test "$(cat "$E/old-replay.exit")" = 0
export CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture actual env TRIA_R77_GPU_OPACITY_EVIDENCE="$E/raw" "${P[@]}" --test r77_gpu_opacity_map_desired r77_gpu_opacity_map_desired -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B "$H/verify.py" --phase desired --log "$E/actual.log" --raw "$E/raw" --exit "$(cat "$E/actual.exit")" --old-receipt "$E/old-replayed.json" --out "$E/receipt.json"
capture opacity-naga "${P[@]}" --lib opacity_map::tests::r77_opacity_shader_private_binding_scope -- --exact --nocapture --test-threads=1
capture baked-naga "${P[@]}" --lib baked_lightmap::tests:: -- --nocapture --test-threads=1
capture wave0 "${P[@]}" --test wave0_webgl2_spike -- --nocapture --test-threads=1
capture r70-residency "${P[@]}" --lib gpu::r70_baked_level_zero_residency_tests::r70_baked_level_zero_residency_and_promotion -- --ignored --exact --nocapture --test-threads=1
capture r69 env TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/r69-raw" "${P[@]}" --test r69_gpu_baked_lightmap_desired r69_gpu_baked_lightmap_desired -- --ignored --exact --nocapture --test-threads=1
capture r69-supp env TRIA_R69_GPU_BAKED_LIGHTMAP_SUPPLEMENT="$E/r69-supp-raw" "${P[@]}" --test r69_gpu_baked_lightmap_supplement r69_gpu_baked_lightmap_order_and_admission -- --ignored --exact --nocapture --test-threads=1
capture r72-cpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/r72-cpu-raw" "${P[@]}" --test r72_varying_mask_alpha_order r72_cpu_varying_mask_alpha_order -- --exact --nocapture --test-threads=1
capture r72-gpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/r72-gpu-raw" "${P[@]}" --test r72_varying_mask_alpha_order r72_gpu_varying_mask_alpha_order -- --ignored --exact --nocapture --test-threads=1
capture r73 env TRIA_R73_GPU_TANGENT_EVIDENCE="$E/r73-raw" "${P[@]}" --test r73_gpu_authored_tangent_backface r73_gpu_authored_tangent_backface_matches_baked_reference -- --ignored --exact --nocapture --test-threads=1
capture retained python3 -B "$H/verify-retained.py" --root "$E" --out "$E/retained-current.json" --history "$E/retained-historical.json"
for n in pure old-replay actual guard opacity-naga baked-naga wave0 r70-residency r69 r69-supp r72-cpu r72-gpu r73 retained; do printf '%s=%s\n' "$n" "$(cat "$E/$n.exit")"; done | tee "$E/terminal.txt"
for n in actual guard opacity-naga baked-naga wave0 r70-residency r69 r69-supp r72-cpu r72-gpu r73 retained; do test "$(cat "$E/$n.exit")" = 0; done
