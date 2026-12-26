#!/usr/bin/env bash
# Root sole hosted actual; no runtime until accepted test-only source.
set -euo pipefail
[[ $# == 4 ]]
phase=$1;[[ "$phase" == old || "$phase" == corrected ]]
E=$(realpath -m "$2");H=$(realpath "$3");REF=$(realpath "$4")
[[ ! -e "$E" ]];mkdir -p "$E"
capture(){ local stem=$1 rc;shift;if "$@" >"$stem.log" 2>&1;then rc=0;else rc=$?;fi;printf '%s\n' "$rc" >"$stem.exit"; }
sha256sum -c "$H/fixture-pins.sha256" >"$E/fixture-pins.log"
for mode in debug release;do
 D="$E/$mode";mkdir -p "$D/raw"
 flags=();if [[ "$mode" == release ]];then flags=(--release);fi
 P=(cargo test --locked "${flags[@]}" -p tria --all-features)
 capture "$D/legacy" env TRIA_R67_CAMERA_RAW="$D/raw" "${P[@]}" --test r67_gltf_authored_camera_export_legacy -- --nocapture --test-threads=1
 if [[ "$phase" == old ]];then
  if "${P[@]}" --test r67_gltf_authored_camera_export_desired --no-run --message-format=json >"$D/desired.jsonl" 2>"$D/desired.stderr";then rc=0;else rc=$?;fi
  printf '%s\n' "$rc" >"$D/desired.exit"
 else
  capture "$D/desired" env TRIA_R67_CAMERA_RAW="$D/raw" "${P[@]}" --test r67_gltf_authored_camera_export_desired -- --nocapture --test-threads=1
 fi
 capture "$D/r44-asset" cargo test --locked "${flags[@]}" -p tria-assets --test r44_gltf_cameras -- --nocapture --test-threads=1
 capture "$D/r44-native" "${P[@]}" --test r44_gltf_camera_pose -- --nocapture --test-threads=1
 capture "$D/r53-native" "${P[@]}" --test r53_gltf_orthographic_export -- --nocapture --test-threads=1
done
capture "$E/official" node "$H/r67-official-r188-camera-scene.mjs" "$REF/package" "$REF/three.tgz"
python3 -B "$H/verify-r67-authored-camera-exchange.py" --phase "$phase" --dir "$E" --fixture crates/tria/tests/r67_gltf_authored_camera_export_desired.rs >"$E/joined.json"
