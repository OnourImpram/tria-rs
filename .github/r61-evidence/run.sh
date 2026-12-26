#!/usr/bin/env bash
set -euo pipefail
lane=${1:?}
E="$GITHUB_WORKSPACE/dist/r61-$lane"
mkdir -p "$E"
H="$GITHUB_WORKSPACE/.github/r61-evidence"
export RUST_BACKTRACE=0
capture() { local name="$1"; shift; set +e; "$@" >"$E/$name.log" 2>&1; rc=$?; set -e; printf '%s\n' "$rc" >"$E/$name.exit"; }
case "$lane" in
 physics)
  archive="$RUNNER_TEMP/three-0.188.0.tgz"
  curl --fail --silent --show-error --location --max-time 120 --output "$archive" 'https://registry.npmjs.org/three/-/three-0.188.0.tgz'
  printf '%s  %s\n' '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9' "$archive" | sha256sum -c -
  python3 -B scripts/three_release_renderer_input.py --archive "$archive" >"$E/official-input.json"
  mkdir "$RUNNER_TEMP/official-r188"; tar -xzf "$archive" -C "$RUNNER_TEMP/official-r188"
  bash "$H/run-morph-bake.sh" baseline "$E" "$RUNNER_TEMP/official-r188/package/build/three.module.js" "$H/verify-r61-morph-bake.py" "$H/r61-official-r188.mjs"
  ;;
 assets)
  capture asset cargo test --locked -p tria-assets --all-features --test r61_obj_points -- --nocapture --test-threads=1
  capture facade cargo test --locked -p tria --all-features --test r61_obj_points -- --nocapture --test-threads=1
  python3 -B "$H/verify-assets.py" asset "$E/asset.log" "$(cat "$E/asset.exit")" >"$E/asset-guard.json"
  python3 -B "$H/verify-assets.py" facade "$E/facade.log" "$(cat "$E/facade.exit")" >"$E/facade-guard.json"
  ;;
 hdr-cpu)
  mkdir "$E/raw"
  export TRIA_R61_HDR_SUBVIEW_EVIDENCE="$E/raw"
  capture hdr cargo test --locked -p tria-render --test r61_hdr_offaxis_cpu r61_cpu_hdr_offaxis_subviews -- --exact --nocapture --test-threads=1
  python3 -B "$H/verify-hdr.py" --backend cpu --phase baseline --log "$E/hdr.log" --exit "$E/hdr.exit" --raw "$E/raw" --receipt "$E/hdr-guard.json"
  ;;
 gpu)
  mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
  test "${#icds[@]}" -eq 1
  export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}" TRIA_VULKAN_ICD="${icds[0]}" WGPU_BACKEND=vulkan
  export XDG_RUNTIME_DIR="$RUNNER_TEMP/r61-xdg"; mkdir -m700 "$XDG_RUNTIME_DIR"
  export TRIA_R61_SKIN_RAW="$E/skin-cpu-raw"
  capture skin-cpu cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r61_reflected_skin_normals cpu_reflected_nonuniform_skin_normals_match_baked_inverse_transpose -- --exact --nocapture --test-threads=1
  export TRIA_R61_SKIN_RAW="$E/skin-gpu-raw"
  capture skin-gpu cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r61_reflected_skin_normals gpu_reflected_nonuniform_skin_normals_match_baked_inverse_transpose -- --ignored --exact --nocapture --test-threads=1
  unset TRIA_R61_SKIN_RAW
  mkdir "$E/hdr-raw"; export TRIA_R61_HDR_SUBVIEW_EVIDENCE="$E/hdr-raw"
  capture hdr cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml --test r61_hdr_offaxis_gpu r61_gpu_hdr_offaxis_subviews -- --ignored --exact --nocapture --test-threads=1
  status=0
  for scope in cpu gpu; do
    expectation=red; [[ $(cat "$E/skin-$scope.exit") = 0 ]] && expectation=green
    python3 -B scripts/verify-r61-reflected-skin-normals.py --scope "$scope" --raw "$E/skin-$scope-raw" --log "$E/skin-$scope.log" --exit-file "$E/skin-$scope.exit" --expect "$expectation" --out "$E/skin-$scope-guard.json" || status=1
  done
  python3 -B "$H/verify-hdr.py" --backend gpu --phase baseline --log "$E/hdr.log" --exit "$E/hdr.exit" --raw "$E/hdr-raw" --receipt "$E/hdr-guard.json" || status=1
  exit "$status"
  ;;
 *) exit 2;;
esac
