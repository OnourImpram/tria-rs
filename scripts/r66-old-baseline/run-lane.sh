#!/usr/bin/env bash
# Test-only R66 baseline; all actual red/green classifications belong to pinned guards.
set -euo pipefail
lane=${1:?}; E=${2:?}; H="$PWD/scripts/r66-old-baseline"
mkdir -p "$E"
capture(){ local stem=$1 rc; shift; set +e; "$@" >"$E/$stem.log" 2>&1; rc=$?; set -e; printf '%s\n' "$rc" >"$E/$stem.exit"; }
gate(){ local name=$1; shift; capture "$name" "$@"; if [[ $(cat "$E/$name.exit") != 0 ]]; then cat "$E/$name.log"; return 1; fi; }
case "$lane" in
  native)
    REF="$RUNNER_TEMP/r66-r188-reference"
    mkdir -p "$REF"
    curl --fail --silent --show-error --location --max-time 120 --output "$REF/three.tgz" 'https://registry.npmjs.org/three/-/three-0.188.0.tgz'
    printf '%s  %s\n' '6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9' "$REF/three.tgz" | sha256sum -c -
    tar -xzf "$REF/three.tgz" -C "$REF" package/package.json package/LICENSE package/build/three.module.js package/build/three.core.js package/examples/jsm/loaders/PLYLoader.js
    status=0
    # CPU LUT: native old positive and exact missing-API compile, both profiles.
    for profile in debug release; do
      flags=()
      if [[ $profile == release ]]; then flags=(--release); fi
      raw="$E/lut-$profile-raw"; mkdir "$raw"
      capture "lut-$profile-legacy" env TRIA_R66_LUT_EVIDENCE="$raw" cargo test --locked "${flags[@]}" -p tria-render --test r66_cpu_display_lut_legacy -- --nocapture --test-threads=1
      gate "lut-$profile-legacy-guard" python3 -B "$H/verify-r66-display-lut.py" --phase legacy --log "$E/lut-$profile-legacy.log" --exit "$E/lut-$profile-legacy.exit" --raw "$raw" --receipt "$E/lut-$profile-legacy.receipt.json" || status=1
      set +e
      cargo test --locked "${flags[@]}" -p tria-render --test r66_cpu_display_lut_desired --no-run --message-format=json >"$E/lut-$profile-missing.jsonl" 2>"$E/lut-$profile-missing.stderr"
      rc=$?; set -e; printf '%s\n' "$rc" >"$E/lut-$profile-missing.exit"
      gate "lut-$profile-missing-guard" python3 -B "$H/verify-r66-display-lut.py" --phase missing --log "$E/lut-$profile-missing.jsonl" --stderr "$E/lut-$profile-missing.stderr" --exit "$E/lut-$profile-missing.exit" --fixture crates/tria-render/tests/r66_cpu_display_lut_desired.rs --receipt "$E/lut-$profile-missing.receipt.json" || status=1
    done
    gate clip-runner bash "$H/run-r66-clip-retime.sh" baseline "$E/clip" "$H/verify-r66-clip-retime.py" || status=1
    gate ply-runner bash "$H/run-r66-ply-face-colors-baseline.sh" "$E/ply" "$H" "$REF" || status=1
    exit "$status"
    ;;
  gpu)
    export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
    dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa-packages.txt"
    mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
    test "${#icds[@]}" -eq 1
    export TRIA_VULKAN_ICD="${icds[0]}" VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
    export XDG_RUNTIME_DIR="$RUNNER_TEMP/r66-gpu-xdg"
    mkdir -m700 "$XDG_RUNTIME_DIR"
    cp "${icds[0]}" "$E/lavapipe-icd.json"
    printf '%s\n' "${icds[0]}" > "$E/adapter.txt"
    cargo fetch --locked --manifest-path crates/tria-wgpu/Cargo.toml
    mkdir "$E/cpu-raw" "$E/gpu-raw"
    P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r66_punctual_authored_range)
    capture analytic "${P[@]}" r66_finite_punctual_range_analytic -- --exact --nocapture --test-threads=1
    capture cpu env TRIA_R66_RANGE_RAW="$E/cpu-raw" "${P[@]}" r66_cpu_finite_punctual_range -- --exact --nocapture --test-threads=1
    capture gpu env TRIA_R66_RANGE_RAW="$E/gpu-raw" "${P[@]}" r66_gpu_finite_punctual_range -- --ignored --exact --nocapture --test-threads=1
    gate joined python3 -B "$H/verify-r66-punctual-authored-range-v2.py" --phase old --analytic-log "$E/analytic.log" --analytic-exit "$(cat "$E/analytic.exit")" --cpu-log "$E/cpu.log" --cpu-exit "$(cat "$E/cpu.exit")" --cpu-raw "$E/cpu-raw" --gpu-log "$E/gpu.log" --gpu-exit "$(cat "$E/gpu.exit")" --gpu-raw "$E/gpu-raw" --receipt "$E/verified.json"
    ;;
  sdk-native)
    gate sdk-driver python3 -B "$H/r66-sdk-old-baseline.py" --root "$PWD" --out "$E/sdk-native" --head "$GITHUB_SHA" --tree "$(git rev-parse HEAD^{tree})" --lane native
    ;;
  sdk-node)
    A="$RUNNER_TEMP/r65-old-original/dist/r65-combined-fresh-web/npm"
    test -f "$A/tria-rs-web-1.0.0.tgz" && test -f "$A/web-package-report.json"
    gate sdk-driver python3 -B "$H/r66-sdk-old-baseline.py" --root "$PWD" --out "$E/sdk-node" --head "$GITHUB_SHA" --tree "$(git rev-parse HEAD^{tree})" --lane node --archive "$A/tria-rs-web-1.0.0.tgz" --report "$A/web-package-report.json" --tsc "$PWD/packages/tria-web/node_modules/typescript/bin/tsc"
    ;;
  *) exit 2 ;;
esac
