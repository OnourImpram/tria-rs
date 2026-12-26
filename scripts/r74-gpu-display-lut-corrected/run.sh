#!/usr/bin/env bash
set -euo pipefail
test "$#" -eq 3
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
H="$ROOT/scripts/r74-gpu-display-lut-corrected"
E=$(realpath -m "$1"); LUT=$(realpath "$2"); R73=$(realpath "$3")
: "${GITHUB_SHA:?actual helper}" "${R74_PRODUCT_COMMIT:?normalized product commit}" "${R74_PRODUCT_TREE:?normalized product tree}"
test ! -e "$E"; mkdir -p "$E"; mkdir "$E/lut-raw" "$E/gpu-raw" "$E/r55-raw" "$E/r69-raw" "$E/r69-supp-raw" "$E/r72-cpu-raw" "$E/r72-gpu-raw"
manifest(){ (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS); }
trap manifest EXIT
capture(){ local n=$1 rc;shift;set +e; "$@" > "$E/$n.log" 2>&1;rc=$?;set -e;printf '%s\n' "$rc" > "$E/$n.exit";printf 'R74_GPU_COMMAND %s exit=%s\n' "$n" "$rc";tail -5 "$E/$n.log" || true; }
{
 test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
 test "$(git show -s --format=%P HEAD)" = "$R74_PRODUCT_COMMIT"
 test "$(git rev-parse "$R74_PRODUCT_COMMIT^{tree}")" = "$R74_PRODUCT_TREE"
 test "$(git show -s --format=%P "$R74_PRODUCT_COMMIT")" = 6f15e4dea7ad8d608b6935cd8d6244b173b7b95a
 test "$(git rev-parse 6f15e4dea7ad8d608b6935cd8d6244b173b7b95a^{tree})" = f6c869cf549e49465d91a753e2f86c92b12b9f1f
 test "$(git show -s --format=%P 6f15e4dea7ad8d608b6935cd8d6244b173b7b95a)" = e07e609f5d0769758332790dd75338ede0c32d44
 test "$(git rev-parse e07e609f5d0769758332790dd75338ede0c32d44^{tree})" = 32a0ee4ea8d6f250cf54d039f27f6b65032ab0e5
 test "$(git show -s --format=%P e07e609f5d0769758332790dd75338ede0c32d44)" = 5e122ade9efb7abe5ef9bd2a938e724250654223
 test "$(git rev-parse 5e122ade9efb7abe5ef9bd2a938e724250654223^{tree})" = 8d645586dd5270f3a0ac2424be136fc445060fb7
 git show -s --format='%H %T %P' HEAD "$R74_PRODUCT_COMMIT" 6f15e4dea7ad8d608b6935cd8d6244b173b7b95a e07e609f5d0769758332790dd75338ede0c32d44 5e122ade9efb7abe5ef9bd2a938e724250654223
 git diff --name-only "$R74_PRODUCT_COMMIT" HEAD | while IFS= read -r f; do case "$f" in .github/workflows/*|scripts/r74-*) ;; *) echo "unexpected helper source path $f" >&2;exit 1;; esac;done
 git diff --quiet && git diff --cached --quiet
 sha256sum -c "$H/source-and-helper.sha256"
 test "${RUSTUP_TOOLCHAIN:-}" = 1.101.0
 rustc --version --verbose; cargo --version
 test "${WGPU_BACKEND:-}" = vulkan
 test -f "${VK_ICD_FILENAMES:?actual lvp ICD required}"
 case "${VK_ICD_FILENAMES##*/}" in lvp_icd*.json) ;; *) exit 1;; esac
 printf 'ICD_SHA256=';sha256sum "$VK_ICD_FILENAMES"
 dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri
} > "$E/source-and-tools.log" 2>&1
capture prior-check python3 -B "$H/verify-priors.py" --lut "$LUT" --r73 "$R73" --out "$E/prior-verified.json"
test "$(cat "$E/prior-check.exit")" = 0
capture old-replay python3 -B "$H/verify-lut.py" --phase legacy --log "$LUT/legacy.log" --raw "$LUT/raw" --exit 101 --compile-log "$LUT/compile-desired.log" --compile-exit 101 --out "$E/lut-old-replayed.json"
test "$(cat "$E/old-replay.exit")" = 0 && cmp "$E/lut-old-replayed.json" "$LUT/receipt.json"
cp "$LUT/receipt.json" "$E/lut-old-original-receipt.json"; cp "$R73/scope-manifest.json" "$E/r73-prior-scope-manifest.json"
export CARGO_TERM_COLOR=never CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
capture lut env TRIA_R74_GPU_DISPLAY_LUT_EVIDENCE="$E/lut-raw" "${P[@]}" --test r74_gpu_display_lut_desired r74_gpu_display_lut_desired -- --ignored --exact --nocapture --test-threads=1
capture lut-guard python3 -B "$H/verify-lut.py" --phase desired --log "$E/lut.log" --raw "$E/lut-raw" --exit "$(cat "$E/lut.exit")" --old-receipt "$LUT/receipt.json" --out "$E/lut-verified.json"
capture gpu env TRIA_R73_GPU_TANGENT_EVIDENCE="$E/gpu-raw" "${P[@]}" --test r73_gpu_authored_tangent_backface r73_gpu_authored_tangent_backface_matches_baked_reference -- --ignored --exact --nocapture --test-threads=1
capture gpu-guard python3 -B "$H/verify-r73.py" --phase corrected --log "$E/gpu.log" --exit-code "$(cat "$E/gpu.exit")" --raw "$E/gpu-raw" --prior-raw "$R73/prior/gpu-raw" --prior-receipt "$R73/prior/gpu-verified.json" --out "$E/gpu-verified.json"
capture lib "${P[@]}" --lib -- --nocapture --test-threads=1
capture wave0 "${P[@]}" --test wave0_webgl2_spike -- --nocapture --test-threads=1
capture r55 env TRIA_R55_GLASS_EVIDENCE="$E/r55-raw" "${P[@]}" --test r55_screen_refraction_gpu -- --ignored --nocapture --test-threads=1
capture r55-private "${P[@]}" --lib r55_screen_refraction -- --ignored --nocapture --test-threads=1
capture r69 env TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE="$E/r69-raw" "${P[@]}" --test r69_gpu_baked_lightmap_desired r69_gpu_baked_lightmap_desired -- --ignored --exact --nocapture --test-threads=1
capture r69-supp env TRIA_R69_GPU_BAKED_LIGHTMAP_SUPPLEMENT="$E/r69-supp-raw" "${P[@]}" --test r69_gpu_baked_lightmap_supplement r69_gpu_baked_lightmap_order_and_admission -- --ignored --exact --nocapture --test-threads=1
capture r72-cpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/r72-cpu-raw" "${P[@]}" --test r72_varying_mask_alpha_order r72_cpu_varying_mask_alpha_order -- --exact --nocapture --test-threads=1
capture r72-gpu env TRIA_R72_MASK_ORDER_EVIDENCE="$E/r72-gpu-raw" "${P[@]}" --test r72_varying_mask_alpha_order r72_gpu_varying_mask_alpha_order -- --ignored --exact --nocapture --test-threads=1
capture retained python3 -B "$H/verify-retained.py" --root "$E" --out "$E/retained-verified.json"
capture historical-map python3 -B "$H/verify-retained-map.py" --root "$E" --prior "$E/prior-verified.json" --out "$E/retained-historical.json"
commands=(prior-check old-replay lut lut-guard gpu gpu-guard lib wave0 r55 r55-private r69 r69-supp r72-cpu r72-gpu retained historical-map)
for n in "${commands[@]}"; do printf '%s=%s\n' "$n" "$(cat "$E/$n.exit")"; done | tee "$E/terminal.txt"
for n in "${commands[@]}"; do test "$(cat "$E/$n.exit")" = 0; done
