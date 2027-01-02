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
 cpu) args+=(-p tria-render --all-features --lib r115_sparse_raw_ray_tests);;
 geometry) args+=(-p tria-scene --test r115_scene_query_world_independent);;
 assets) args+=(-p tria --all-features --test r115_dds24_dword);;
 gpu) args+=(--manifest-path crates/tria-wgpu/Cargo.toml -p tria-wgpu --all-features --test r115_visible_custom_unused_maps r115_visible_custom_maps_do_not_upload_unused_decoded_slots); export TRIA_R115_RAW="$p/raw" ;;
 esac
 args+=(--)
 [[ "$kind" != gpu ]] || args+=(--ignored --exact)
 args+=(--nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
 rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
 printf '%s\n' "$rc" > "$p/exit"
 guard=0
 case "$kind" in
 cpu) python3 -B "$P/cpu/verify.py" old "$p" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 geometry) python3 -B "$P/geometry/verify.py" old "$p/stdout" "$p/stderr" "$rc" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 assets) python3 -B scripts/verify-r115-dds24-dword.py --root "$PWD" --mode old --route native --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 gpu) python3 -B "$P/gpu/verify.py" old "$p" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$? ;;
 esac
 printf '%s\n' "$guard" > "$p/guard.exit"
 if [[ "$rc" != 101 || "$guard" != 0 || -s "$p/guard.stderr" ]]; then result=1; fi
done
if [[ "$result" = 0 && "$kind" != gpu ]]; then
 rc=0
 python3 -B - "$O" <<'PY' > "$O/profile-pair.stdout" 2> "$O/profile-pair.stderr" || rc=$?
import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1])
def observe(p):
    raw=p.read_bytes();v=json.loads(raw)
    semantic={k:x for k,x in v.items() if k not in ("stdoutSha256","stderrSha256")}
    return hashlib.sha256(raw).hexdigest(),semantic
a,b=observe(root/"debug/receipt.json"),observe(root/"release/receipt.json")
assert a[1]==b[1]
print(json.dumps({"debugReceiptSha256":a[0],"releaseReceiptSha256":b[0],"semanticProfileParity":True,"semantic":a[1]},sort_keys=True))
PY
 printf '%s\n' "$rc" > "$O/profile-pair.exit"
 if [[ "$rc" != 0 || -s "$O/profile-pair.stderr" ]]; then result=1; fi
fi
if [[ "$kind" = geometry ]]; then
 rc=0
 bash "$P/geometry/run-reference.sh" "$P" "$O/official-r188" > "$O/reference.stdout" 2> "$O/reference.stderr" || rc=$?
 printf '%s\n' "$rc" > "$O/reference.exit"
 if [[ "$rc" != 0 || -s "$O/reference.stderr" ]]; then result=1; fi
fi
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source-after.txt"
cmp "$O/source.txt" "$O/source-after.txt"
test -z "$(git status --porcelain)"
exit "$result"
