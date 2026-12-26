#!/usr/bin/env bash
set -euo pipefail
lane=${1:?lane}
H="$RUNNER_TEMP/r62-helper"
E="$RUNNER_TEMP/r62-$lane"
mkdir -p "$E"
cp -a .github/r62-evidence "$H"
source_commit=5869081a3e00c7a9fe4f89b819024161801bd127
source_tree=ae1bf4342da23f8cc9af70f2772cb6d97d9d07ed
base=a9d5d115766238352c516e2445a7ded3f76538f9
[[ $(git rev-parse HEAD^) = "$source_commit" ]]
[[ $(git rev-parse "$source_commit^{tree}") = "$source_tree" ]]
[[ $(git rev-parse "$source_commit^") = "$base" ]]
[[ $(git rev-parse "$base^{tree}") = 7558f5e1d9af43ff286902401b1463f11e6a8db2 ]]
git diff --name-only "$source_commit" HEAD | awk '!/^\.github\// { exit 1 }'
git checkout --detach "$source_commit"
git diff --exit-code; git diff --cached --exit-code
printf '%s\n%s\n%s\n' "$source_commit" "$source_tree" "$base" > "$E/source.txt"
git diff --name-status "$base" "$source_commit" > "$E/source-paths.txt"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="$RUNNER_TEMP/r62-target"
capture() { local p=$1; shift; local rc; set +e; "$@" > "$E/$p.log" 2>&1; rc=$?; set -e; printf '%s\n' "$rc" > "$E/$p.exit"; tail -5 "$E/$p.log"; }
case "$lane" in
render)
 mkdir -p "$E/raw"
 capture legacy env TRIA_R62_NEAREST_EVIDENCE="$E/raw" cargo test --locked -p tria-render --test r62_cpu_nearest_mip_legacy r62_legacy_nearest_level_zero_and_independent_mip_reference -- --exact --nocapture --test-threads=1
 python3 -B "$H/verify-r62-cpu-nearest-mip.py" --phase legacy --log "$E/legacy.log" --exit "$E/legacy.exit" --raw "$E/raw" --receipt "$E/legacy-receipt.json"
 capture compile cargo test --locked -p tria-render --test r62_cpu_nearest_mip_desired --no-run
 python3 -B "$H/verify-r62-cpu-nearest-mip.py" --phase compile --log "$E/compile.log" --exit "$E/compile.exit" --fixture crates/tria-render/tests/r62_cpu_nearest_mip_desired.rs --receipt "$E/compile-receipt.json"
 ;;
assets)
 capture preflight python3 -B scripts/crate_bundle.py --preflight; test "$(cat "$E/preflight.exit")" = 0
 capture packaging env PYTHONPATH=scripts python3 -B -m unittest discover -s scripts -p test_release_quality.py -v; test "$(cat "$E/packaging.exit")" = 0
 for profile in debug release; do
  flags=(); [[ "$profile" = release ]] && flags=(--release)
  for item in geometry facade; do
   if [[ "$item" = geometry ]]; then pkg=tria-geometry; else pkg=tria; fi
   p="$item-$profile"
   capture "$p" cargo test --locked -p "$pkg" "${flags[@]}" --all-features --test r62_obj_raw_export -- --nocapture --test-threads=1
   test "$(cat "$E/$p.exit")" = 101
   python3 -B "$H/verify-r62-obj-writer.py" "$item" "$E/$p.log" 101 > "$E/$p-receipt.json"
   python3 - "$E/$p-receipt.json" <<'PY'
import json,sys
assert json.load(open(sys.argv[1]))['classification']=='confirmed_guarded_red'
PY
  done
 done
 ;;
physics)
 mkdir -p "$RUNNER_TEMP/r188"
 curl --fail --silent --show-error --location https://registry.npmjs.org/three/-/three-0.188.0.tgz -o "$E/three-0.188.0.tgz"
 echo "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9  $E/three-0.188.0.tgz" | sha256sum -c -
 tar -xzf "$E/three-0.188.0.tgz" -C "$RUNNER_TEMP/r188" package/package.json package/build/three.module.js package/build/three.core.js package/examples/jsm/utils/BufferGeometryUtils.js
 # Archive hash and provenance retained; large npm input is reproducible, not evidence payload.
 sha256sum "$E/three-0.188.0.tgz" > "$E/official-input.sha256"; rm "$E/three-0.188.0.tgz"
 bash "$H/run-compatible-merge.sh" baseline "$E" "$RUNNER_TEMP/r188/package/build/three.module.js" "$RUNNER_TEMP/r188/package/examples/jsm/utils/BufferGeometryUtils.js" "$H/verify-r62-compatible-merge.py" "$H/r62-official-r188.mjs"
 ;;
gpu)
 cargo +1.101.0 fetch --locked --manifest-path crates/tria-wgpu/Cargo.toml
 bash "$H/run-r62-froxel-baseline.sh" "$E/froxel"
 ;;
sdk)
 for profile in debug release; do
  flags=(); [[ "$profile" = release ]] && flags=(--release)
  p="positive-$profile"; capture "$p" cargo test --locked -p tria-geometry --test r60_base_normals "${flags[@]}" -- --nocapture; test "$(cat "$E/$p.exit")" = 0
  grep -Eq 'test result: ok\. 5 passed; 0 failed;' "$E/$p.log"
  for feat in base assets; do
   args=(); [[ "$feat" = assets ]] && args=(--features assets)
   p="$profile-$feat"; set +e
   cargo test --locked --manifest-path crates/tria-wasm/Cargo.toml --lib --no-run --message-format=json "${flags[@]}" "${args[@]}" r62_normal_bridge > "$E/$p.jsonl" 2> "$E/$p.stderr"
   rc=$?; set -e; printf '%s\n' "$rc" > "$E/$p.exit"
   python3 -B scripts/verify-r62-normal-bridge.py native red "$E/$p.jsonl" "$E/$p.exit" "$E/$p-receipt.json"
  done
 done
 ;;
*) exit 2;;
esac
(cd "$E"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
