#!/usr/bin/env bash
set -euo pipefail
test "$#" = 4
P=$(realpath "$1"); kind=$2; group=$3; O=$(realpath -m "$4")
test ! -e "$O"; mkdir "$O"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source.txt"
case "$kind:$group" in
 cpu:native|geometry:native|assets:native|gpu:gpu) ;;
 *) exit 2;;
esac
profiles=(debug release)
if [[ "$kind" = gpu ]]; then
 profiles=(debug)
 mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
 test "${#icds[@]}" = 1
 export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}" WGPU_BACKEND=vulkan
 export XDG_RUNTIME_DIR="$O/xdg"
 mkdir -m 700 "$XDG_RUNTIME_DIR"
 { printf '%s\n' "$VK_ICD_FILENAMES"; sha256sum "$VK_ICD_FILENAMES"; } > "$O/adapter.txt"
fi
result=0
for profile in "${profiles[@]}"; do
 p="$O/$profile"; mkdir "$p"
 args=(cargo test --locked --offline)
 [[ "$profile" != release ]] || args+=(--release)
 case "$kind" in
 cpu) args+=(-p tria-render --all-features --lib r114_raw_point_picker_tests::);;
 geometry) args+=(-p tria-scene --test r114_scene_query_visibility);;
 assets) args+=(-p tria --all-features --test r114_mtl_mapd);;
 gpu) args+=(--manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu --all-features --test r114_custom_caster_residency r114_offcamera_custom_casters_do_not_upload_unused_resources); export TRIA_R114_RAW="$p/raw";;
 esac
 args+=(--)
 [[ "$kind" != gpu ]] || args+=(--ignored --exact)
 args+=(--nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
 rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
 printf '%s\n' "$rc" > "$p/exit"
 unset TRIA_R114_RAW
 guard=0
 case "$kind" in
 cpu) python3 -B "$P/cpu/verify.py" --phase new --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 geometry) python3 -B "$P/geometry/verify.py" new "$p/stdout" "$p/stderr" "$p/exit" "$P/geometry/reference.json" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 assets) python3 -B scripts/verify-r114-mtl-mapd.py --root "$PWD" --mode new --route native --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 gpu) python3 -B "$P/gpu/verify.py" new "$p" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 esac
 printf '%s\n' "$guard" > "$p/guard.exit"
 if [[ "$rc" != 0 || "$guard" != 0 || -s "$p/guard.stderr" ]]; then result=1; fi
 if [[ "$kind" = assets ]]; then
  q="$O/compat-$profile"; mkdir "$q"
  extra=(cargo test --locked --offline)
  [[ "$profile" != release ]] || extra+=(--release)
  extra+=(-p tria --all-features --test r114_mtl_mapd_compat -- --nocapture --test-threads=1)
  printf '%q ' "${extra[@]}" > "$q/command"; printf '\n' >> "$q/command"
  rc=0; "${extra[@]}" > "$q/stdout" 2> "$q/stderr" || rc=$?
  printf '%s\n' "$rc" > "$q/exit"
  [[ "$rc" = 0 ]] || result=1
 fi
done
if [[ "$result" = 0 ]]; then
 rc=0
 case "$kind" in
 cpu) python3 -B "$P/cpu/verify-pair.py" "$P/cpu/actual-old-receipt.json" "$O/debug/receipt.json" "$O/release/receipt.json" > "$O/pair.stdout" 2> "$O/pair.stderr" || rc=$?;;
 geometry) python3 -B "$P/geometry/verify-pair.py" "$O" > "$O/pair.stdout" 2> "$O/pair.stderr" || rc=$?;;
 assets) python3 -B "$P/assets/verify-native-new-pair.py" --root "$PWD" --old-controls "$P/assets/actual-native-old-controls.json" --proof "$O" > "$O/pair.stdout" 2> "$O/pair.stderr" || rc=$?;;
 gpu) python3 -B "$P/gpu/verify-pair.py" "$P/gpu/actual-old-receipt.json" "$O/debug/receipt.json" > "$O/pair.stdout" 2> "$O/pair.stderr" || rc=$?;;
 esac
 printf '%s\n' "$rc" > "$O/pair.exit"
 if [[ "$rc" != 0 || -s "$O/pair.stderr" ]]; then result=1; fi
else
 printf 'not-run\n' > "$O/pair.exit"
fi
test -z "$(git status --porcelain)"
exit "$result"
