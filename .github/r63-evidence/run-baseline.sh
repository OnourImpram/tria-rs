#!/usr/bin/env bash
set -euo pipefail
lane=${1:?lane}
H="$RUNNER_TEMP/r63-helper"
E="$RUNNER_TEMP/r63-$lane"
mkdir -p "$E"
cp -a .github/r63-evidence "$H"
source_commit=36eebf264ba67904b12113efe74f791cca8d6d77
source_tree=34d9507e38c164490ead9d058636d822997a3c43
base=3eba41b06b3085bb5ca7ee531adf694d3da95d39
[[ $(git rev-parse HEAD^) = "$source_commit" ]]
[[ $(git rev-parse "$source_commit^{tree}") = "$source_tree" ]]
[[ $(git rev-parse "$source_commit^^") = "$base" ]]
[[ $(git rev-parse "$base^{tree}") = 973bad6f2aa816621a33da7c05fb22bb40746f49 ]]
git diff --name-only "$source_commit" HEAD | awk '!/^\.github\// {exit 1}'
git checkout --detach "$source_commit"
git diff --exit-code; git diff --cached --exit-code
printf '%s\n%s\n%s\n' "$source_commit" "$source_tree" "$base" > "$E/source.txt"
git diff --name-status "$base" "$source_commit" > "$E/source-paths.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="$RUNNER_TEMP/r63-target"
capture(){ local p=$1 rc; shift; set +e; "$@" > "$E/$p.log" 2>&1; rc=$?; set -e; printf '%s\n' "$rc" > "$E/$p.exit"; tail -5 "$E/$p.log"; }
official(){
 mkdir -p "$RUNNER_TEMP/r188"
 curl --fail --silent --show-error --location https://registry.npmjs.org/three/-/three-0.188.0.tgz -o "$RUNNER_TEMP/r188/three.tgz"
 echo "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9  $RUNNER_TEMP/r188/three.tgz" | sha256sum -c -
 sha256sum "$RUNNER_TEMP/r188/three.tgz" > "$E/official-input.sha256"
 tar -xzf "$RUNNER_TEMP/r188/three.tgz" -C "$RUNNER_TEMP/r188" package/package.json package/build/three.module.js package/build/three.core.js package/examples/jsm/loaders/OBJLoader.js
}
case "$lane" in
render)
 mkdir -p "$E/raw"
 capture legacy env TRIA_R63_LIGHTMAP_EVIDENCE="$E/raw" cargo test --locked -p tria-render --test r63_cpu_baked_lightmap_legacy r63_legacy_baked_lightmap_gap -- --exact --nocapture --test-threads=1
 python3 -B "$H/verify-r63-cpu-baked-lightmap.py" --phase legacy --log "$E/legacy.log" --exit "$E/legacy.exit" --raw "$E/raw" --receipt "$E/legacy-receipt.json"
 capture compile cargo test --locked -p tria-render --test r63_cpu_baked_lightmap_desired --no-run
 python3 -B "$H/verify-r63-cpu-baked-lightmap.py" --phase compile --log "$E/compile.log" --exit "$E/compile.exit" --fixture crates/tria-render/tests/r63_cpu_baked_lightmap_desired.rs --receipt "$E/compile-receipt.json"
 ;;
assets)
 official
 capture official node "$H/r63-official-r188-obj-continuation.mjs" "$RUNNER_TEMP/r188/package"
 test "$(cat "$E/official.exit")" = 0
 for profile in debug release; do
  flags=(); [[ "$profile" = release ]] && flags=(--release)
  for item in asset facade; do
   pkg=tria-assets; [[ "$item" = facade ]] && pkg=tria
   p="$item-$profile"
   capture "$p" cargo test --locked -p "$pkg" "${flags[@]}" --all-features --test r63_obj_line_continuation -- --nocapture --test-threads=1
   test "$(cat "$E/$p.exit")" = 101
   python3 -B "$H/verify-r63-obj-continuation.py" "$item" "$E/$p.log" 101 > "$E/$p-receipt.json"
   python3 -c 'import json,sys;assert json.load(open(sys.argv[1]))["classification"]=="confirmed_guarded_red"' "$E/$p-receipt.json"
  done
 done
 ;;
physics)
 official
 bash "$H/run-r63-closest-surface.sh" baseline "$E" "$RUNNER_TEMP/r188/package/build/three.module.js" "$H/verify-r63-closest-surface.py" "$H/r63-official-r188.mjs"
 ;;
gpu)
 mkdir -p "$E/raw"
 mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
 test "${#icds[@]}" = 1
 export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
 export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
 export XDG_RUNTIME_DIR="$RUNNER_TEMP/r63-xdg"; mkdir -m 700 "$XDG_RUNTIME_DIR"
 cargo +1.101.0 fetch --locked --manifest-path crates/tria-wgpu/Cargo.toml
 P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r63_taa_previous_clip)
 capture pure "${P[@]}" taa_previous_clip_depth_and_projected_stripe_oracle -- --exact --nocapture --test-threads=1
 capture actual env TRIA_R63_TAA_RAW="$E/raw" "${P[@]}" actual_taa_rejects_static_points_outside_previous_depth_clip -- --ignored --exact --nocapture --test-threads=1
 python3 -B scripts/verify-r63-taa-previous-clip.py --raw "$E/raw" --log "$E/actual.log" --exit-file "$E/actual.exit" --pure-log "$E/pure.log" --pure-exit "$E/pure.exit" --expect red --out "$E/verified.json"
 test "$(cat "$E/pure.exit")" = 0; test "$(cat "$E/actual.exit")" = 101
 python3 -c 'import json,sys;r=json.load(open(sys.argv[1]));assert r["verified"] and r["classification"]=="red" and r["rawFiles"]==144 and r["redTargets"]==8' "$E/verified.json"
 ;;
sdk)
 for profile in debug release; do
  flags=(); [[ "$profile" = release ]] && flags=(--release)
  for feat in base assets; do
   args=(); [[ "$feat" = assets ]] && args=(--features assets)
   p="$profile-$feat"; set +e
   cargo test --locked --manifest-path crates/tria-wasm/Cargo.toml --lib --no-run --message-format=json "${flags[@]}" "${args[@]}" r63_material_clone > "$E/$p.jsonl" 2> "$E/$p.stderr"
   rc=$?; set -e; printf '%s\n' "$rc" > "$E/$p.exit"
   python3 -B scripts/verify-r63-material-clone.py native red "$E/$p.jsonl" "$E/$p.exit" "$E/$p-receipt.json"
  done
 done
 ;;
*) exit 2;;
esac
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
