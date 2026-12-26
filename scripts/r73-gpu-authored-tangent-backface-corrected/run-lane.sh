#!/usr/bin/env bash
set -euo pipefail
test "$#" -eq 2
ROOT=$(pwd -P); H=$(realpath scripts/r73-gpu-authored-tangent-backface-corrected)
E=$(realpath -m "$1"); OLD=$(realpath "$2")
test ! -e "$E"; mkdir -p "$E"
mkdir "$E/gpu-raw" "$E/r55-raw" "$E/r69-raw" "$E/r69-supp-raw" "$E/r72-cpu-raw" "$E/r72-gpu-raw"
cp -a "$OLD" "$E/prior"
OLD_SOURCE="$RUNNER_TEMP/r73-exact-old-source"
finish() {
    local rc=$?
    trap - EXIT; set +e
    python3 -B "$H/verify-corrected-manifest.py" --root "$E" --source "$ROOT" --old-source "$OLD_SOURCE" --out "$E/scope-manifest.json"
    local verdict=$?
    if [[ "$rc" != 0 ]]; then exit "$rc"; fi
    exit "$verdict"
}
trap finish EXIT
capture() {
    local n=$1 rc; shift
    set +e; "$@" > "$E/$n.log" 2>&1; rc=$?; set -e
    printf '%s\n' "$rc" > "$E/$n.exit"
    printf 'R73_GPU_TANGENT_CORRECTED_COMMAND %s exit=%s\n' "$n" "$rc"
    tail -5 "$E/$n.log" || true
}
: "${GITHUB_SHA:?helper}" "${TRIA_R73_PRODUCT_COMMIT:?product}" "${TRIA_R73_PRODUCT_TREE:?product tree}" "${TRIA_R73_TEST_SOURCE_COMMIT:?test}" "${TRIA_R73_TEST_SOURCE_TREE:?test tree}" "${TRIA_R73_BASE_COMMIT:?base}" "${TRIA_R73_BASE_TREE:?base tree}"
printf 'helper=%s\nproduct=%s\nproductTree=%s\ntest=%s\ntestTree=%s\nbase=%s\nbaseTree=%s\n' "$GITHUB_SHA" "$TRIA_R73_PRODUCT_COMMIT" "$TRIA_R73_PRODUCT_TREE" "$TRIA_R73_TEST_SOURCE_COMMIT" "$TRIA_R73_TEST_SOURCE_TREE" "$TRIA_R73_BASE_COMMIT" "$TRIA_R73_BASE_TREE" > "$E/expected-source.txt"
printf 'helper=%s\nproduct=%s\nproductTree=%s\ntest=%s\ntestTree=%s\nbase=%s\nbaseTree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^)" "$(git rev-parse 'HEAD~1^{tree}')" "$(git rev-parse HEAD^^)" "$(git rev-parse 'HEAD~2^{tree}')" "$(git rev-parse HEAD^^^)" "$(git rev-parse 'HEAD~3^{tree}')" > "$E/source-identity.txt"
git rev-parse 'HEAD^{tree}' > "$E/helper-tree.txt"
capture identity-check cmp "$E/expected-source.txt" "$E/source-identity.txt"
test "$(cat "$E/identity-check.exit")" = 0 && test -z "$(git status --porcelain --untracked-files=no)"
cp "$H/source-and-helper.sha256" "$E/source-pins.sha256"
capture source-check sha256sum -c "$H/source-and-helper.sha256"
test "$(cat "$E/source-check.exit")" = 0
capture synthetic python3 -B "$H/self-test-verifier.py"
test "$(cat "$E/synthetic.exit")" = 0
git worktree add --detach "$OLD_SOURCE" 11ffb3cf010526aed8d8756fc5d8e0be417267c8
capture old-replay python3 -B "$H/replay-old.py" --root "$E/prior" --source "$OLD_SOURCE" --out "$E/old-replayed.json"
test "$(cat "$E/old-replay.exit")" = 0
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1 && test -f "${icds[0]}"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r73-gpu-tangent-corrected-xdg"; mkdir -m 700 "$XDG_RUNTIME_DIR"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/icd-path.txt"; sha256sum "$VK_ICD_FILENAMES" > "$E/icd.sha256"; cp "$VK_ICD_FILENAMES" "$E/icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"; cargo +1.101.0 -V > "$E/cargo.txt"; dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture gpu env TRIA_R73_GPU_TANGENT_EVIDENCE="$E/gpu-raw" "${P[@]}" --test r73_gpu_authored_tangent_backface r73_gpu_authored_tangent_backface_matches_baked_reference -- --ignored --exact --nocapture --test-threads=1
capture gpu-guard python3 -B "$H/verify-r73-gpu-authored-tangent-backface.py" --phase corrected --log "$E/gpu.log" --exit-code "$(cat "$E/gpu.exit")" --raw "$E/gpu-raw" --prior-raw "$E/prior/gpu-raw" --prior-receipt "$E/prior/gpu-verified.json" --out "$E/gpu-verified.json"
capture lib "${P[@]}" --lib -- --nocapture --test-threads=1
capture wave0 "${P[@]}" --test wave0_webgl2_spike -- --nocapture --test-threads=1
capture r55 env TRIA_R55_GLASS_EVIDENCE="$E/r55-raw" "${P[@]}" --test r55_screen_refraction_gpu -- --ignored --nocapture --test-threads=1
capture r55-private "${P[@]}" --lib r55_screen_refraction -- --ignored --nocapture --test-threads=1
capture r69 env TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/r69-raw" "${P[@]}" --test r69_gpu_baked_lightmap_desired r69_gpu_baked_lightmap_desired -- --ignored --exact --nocapture --test-threads=1
capture r69-supp env TRIA_R69_GPU_BAKED_LIGHTMAP_SUPPLEMENT="$E/r69-supp-raw" "${P[@]}" --test r69_gpu_baked_lightmap_supplement r69_gpu_baked_lightmap_order_and_admission -- --ignored --exact --nocapture --test-threads=1
capture r72-cpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/r72-cpu-raw" "${P[@]}" --test r72_varying_mask_alpha_order r72_cpu_varying_mask_alpha_order -- --exact --nocapture --test-threads=1
capture r72-gpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/r72-gpu-raw" "${P[@]}" --test r72_varying_mask_alpha_order r72_gpu_varying_mask_alpha_order -- --ignored --exact --nocapture --test-threads=1
capture retained python3 -B "$H/verify-retained.py" --root "$E" --out "$E/retained-verified.json"
printf 'R73_GPU_TANGENT_CORRECTED gpu=%s guard=%s retained=%s\n' "$(cat "$E/gpu.exit")" "$(cat "$E/gpu-guard.exit")" "$(cat "$E/retained.exit")" | tee "$E/terminal.txt"
for n in gpu gpu-guard lib wave0 r55 r55-private r69 r69-supp r72-cpu r72-gpu retained; do test "$(cat "$E/$n.exit")" = 0; done
