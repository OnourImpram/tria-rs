#!/usr/bin/env bash
set -euo pipefail
test "$#" = 4
P=$(realpath "$1"); kind=$2; group=$3; O=$(realpath -m "$4")
test ! -e "$O"; mkdir "$O"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source.txt"
case "$kind:$group" in
 splat:native) routes=(cpu ewa);;
 splat:gpu) routes=(packing);;
 geometry:native) routes=(geometry);;
 assets:native) routes=(assets);;
 gpu:gpu) routes=(additive);;
 *) exit 2;;
esac
if [[ "$kind" = gpu ]]; then
 mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
 test "${#icds[@]}" = 1
 export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}" WGPU_BACKEND=vulkan
 export XDG_RUNTIME_DIR="$O/xdg"
 mkdir -m 700 "$XDG_RUNTIME_DIR"
 { printf '%s\n' "$VK_ICD_FILENAMES"; sha256sum "$VK_ICD_FILENAMES"; } > "$O/adapter.txt"
fi
result=0
for route in "${routes[@]}"; do
 mkdir "$O/$route"
 profiles=(debug release)
 # The additive proof is a single actual dual-tier software Vulkan run;
 # CPU/EWA/packed projection and native geometry/assets prove both profiles.
 [[ "$route" != additive ]] || profiles=(debug)
 for profile in "${profiles[@]}"; do
  p="$O/$route/$profile"; mkdir "$p"
  args=(cargo test --locked --offline)
  [[ "$profile" != release ]] || args+=(--release)
  case "$route" in
  cpu) args+=(-p tria-render --all-features --lib r113_cpu_); export TRIA_R113_SPLAT_RAW="$p/raw";;
  ewa) args+=(-p tria-splats --all-features --test r113_splat_footprint);;
  packing) args+=(--manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu --all-features --lib r113_gpu_); export TRIA_R113_GPU_SPLAT_RAW="$p/raw";;
  geometry) args+=(-p tria-animation --all-features --test r113_blend_tree_distinct_intervals);;
  assets) args+=(-p tria --all-features --test r113_tangent_handedness);;
  additive) args+=(--manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu --all-features --test r113_particle_additive_alpha r113_additive_particle_alpha_preserves_destination); export TRIA_R113_RAW="$p/raw";;
  *) exit 2;;
  esac
  args+=(--)
  [[ "$route" != additive ]] || args+=(--ignored --exact)
  args+=(--nocapture --test-threads=1)
  printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
  rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
  printf '%s\n' "$rc" > "$p/exit"
  unset TRIA_R113_SPLAT_RAW TRIA_R113_GPU_SPLAT_RAW TRIA_R113_RAW
  guard=0
  case "$route" in
   cpu|ewa|packing) key="$route"; [[ "$key" != packing ]] || key=gpu
    python3 -B "$P/splat/verify.py" old "$key" "$p" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
   geometry)
    python3 -B "$P/geometry/verify.py" --phase old --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
   assets)
    python3 -B scripts/verify-r113-tangent-handedness.py --root "$PWD" --route native --mode old --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
   additive)
    python3 -B "$P/gpu/verify.py" old "$p" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
  esac
  printf '%s\n' "$guard" > "$p/guard.exit"
  if [[ "$rc" != 101 || "$guard" != 0 || -s "$p/guard.stderr" ]]; then result=1; fi
 done
 if [[ "$route" != additive && "$result" = 0 ]]; then
  rc=0; python3 -B - "$O/$route" "$route" > "$O/$route/profile-pair.stdout" 2> "$O/$route/profile-pair.stderr" <<'PY' || rc=$?
import json,pathlib,sys
p=pathlib.Path(sys.argv[1]); route=sys.argv[2]
a,b=(json.loads((p/profile/'receipt.json').read_bytes()) for profile in ('debug','release'))
if route=='geometry': assert a['rows']==b['rows']
else: assert a==b
print('R113',route,'exact debug/release retained observer parity')
PY
  printf '%s\n' "$rc" > "$O/$route/profile-pair.exit"
  [[ "$rc" = 0 ]] || result=1
 fi
done
test -z "$(git status --porcelain)"
exit "$result"
