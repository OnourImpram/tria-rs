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
 cpu) python3 -B "$P/cpu/verify.py" --phase old --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 geometry) python3 -B "$P/geometry/verify.py" old "$p/stdout" "$p/stderr" "$p/exit" "$P/geometry/reference.json" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 assets) python3 -B scripts/verify-r114-mtl-mapd.py --root "$PWD" --mode old --route native --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 gpu) python3 -B "$P/gpu/verify.py" old "$p" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?;;
 esac
 printf '%s\n' "$guard" > "$p/guard.exit"
 if [[ "$rc" != 101 || "$guard" != 0 || -s "$p/guard.stderr" ]]; then result=1; fi
done
if [[ "$kind" != gpu && "$result" = 0 ]]; then
 rc=0; python3 -B - "$O" "$kind" > "$O/profile-pair.stdout" 2> "$O/profile-pair.stderr" <<'PYPAIR' || rc=$?
import json,pathlib,re,sys
p=pathlib.Path(sys.argv[1]);kind=sys.argv[2]
a,b=(json.loads((p/profile/'receipt.json').read_bytes()) for profile in ('debug','release'))
if kind=='geometry':
    assert a['counts']==b['counts'] and a['referenceSha256']==b['referenceSha256']
    rows=[]
    for profile in ('debug','release'):
        text=(p/profile/'stdout').read_text()
        rows.append(re.findall(r'R114_QUERY [^\r\n]+',text))
    assert rows[0]==rows[1] and len(rows[0])==7
else:
    assert a==b
print('R114',kind,'exact debug/release retained observer parity')
PYPAIR
 printf '%s\n' "$rc" > "$O/profile-pair.exit"
 [[ "$rc" = 0 ]] || result=1
fi
test -z "$(git status --porcelain)"
exit "$result"
