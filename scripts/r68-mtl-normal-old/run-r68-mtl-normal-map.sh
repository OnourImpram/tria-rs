#!/usr/bin/env bash
# Root sole hosted execution after exact accepted source re-pin. One shared pinned r188 tar.
set -euo pipefail
[[ $# == 4 ]]
phase=$1; [[ "$phase" == old || "$phase" == corrected ]]
E=$(realpath -m "$2"); H=$(realpath "$3"); REF=$(realpath "$4")
[[ ! -e "$E" ]]; mkdir -p "$E"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
capture(){
  local stem=$1 rc; shift
  if "$@" > "$stem.log" 2>&1; then rc=0; else rc=$?; fi
  printf '%s\n' "$rc" > "$stem.exit"
}
for profile in debug release; do
  D="$E/$profile"; mkdir -p "$D/raw"
  flags=(); if [[ "$profile" == release ]]; then flags=(--release); fi
  A=(cargo test --locked "${flags[@]}" -p tria-assets --all-features)
  F=(cargo test --locked "${flags[@]}" -p tria --all-features)
  capture "$D/asset" "${A[@]}" --test r68_mtl_normal_map -- --nocapture --test-threads=1
  capture "$D/facade" env TRIA_R68_NORM_RAW="$D/raw" "${F[@]}" --test r68_mtl_normal_map -- --nocapture --test-threads=1
  capture "$D/r56-asset" "${A[@]}" --test r56_mtl_map_transform -- --nocapture --test-threads=1
  capture "$D/r56-facade" "${F[@]}" --test r56_mtl_map_transform -- --nocapture --test-threads=1
  capture "$D/r65-asset" "${A[@]}" --test r65_mtl_emissive_map -- --nocapture --test-threads=1
  capture "$D/r65-facade" "${F[@]}" --test r65_mtl_emissive_map -- --nocapture --test-threads=1
  capture "$D/r46-facade" "${F[@]}" --test r46_gltf_normal_dual_uv -- --nocapture --test-threads=1
done
capture "$E/official" node "$H/official-r188-mtl-normal.mjs" "$REF/package" "$REF/three.tgz"
python3 -B "$H/verify-r68-mtl-normal-map.py" --phase "$phase" --dir "$E" > "$E/joined.json"
