#!/usr/bin/env bash
# Root-owned corrected verification. Debug uses actual complete full target
# blocks, release is focused because the release-six set excludes both crates.
set -euo pipefail
[[ $# == 8 ]]
E=$(realpath -m "$1"); H=$(realpath "$2")
new_asset=$(realpath "$3"); new_facade=$(realpath "$4")
prior_asset=$(realpath "$5"); prior_facade=$(realpath "$6")
full_exit=$(realpath "$7"); official=$(realpath "$8")
[[ ! -e "$E" ]]; mkdir -p "$E"
C=(cargo +1.101.0 test --locked --all-features --release)
capture(){ local name=$1 rc; shift; if "$@" >"$E/$name.log" 2>&1; then rc=0; else rc=$?; fi; printf '%s\n' "$rc" >"$E/$name.exit"; }
receipt(){ local name=$1 rc; shift; if "$@" >"$E/$name.json" 2>"$E/$name.stderr"; then rc=0; else rc=$?; fi; printf '%s\n' "$rc" >"$E/$name.exit"; }
capture old-inputs bash -c 'cd "$1"; sha256sum -c OLD_SHA256SUMS' _ "$H"
[[ $(cat "$E/old-inputs.exit") == 0 && $(cat "$full_exit") == 0 ]]
# Actual current official reference on the exact single pinned r188 package,
# executed by the containing native workflow, must match its old receipt.
printf '50aa3ac92af7de179bf92589fa8d2758f5c869586f90bd86c0e97bea2aaaf651  %s\n' "$official" | sha256sum -c -
cp "$official" "$E/official-reference.json"
for lane in asset facade; do
    if [[ "$lane" == asset ]]; then pkg=tria-assets; new="$new_asset"; prior="$prior_asset"; else pkg=tria; new="$new_facade"; prior="$prior_facade"; fi
    cp "$new" "$E/$lane-debug.log"; cp "$prior" "$E/prior-$lane-debug.log"
    cp "$full_exit" "$E/$lane-debug.exit"; cp "$full_exit" "$E/prior-$lane-debug.exit"
    capture "$lane-release" "${C[@]}" -p "$pkg" --test r65_mtl_emissive_map -- --nocapture --test-threads=1
    capture "prior-$lane-release" "${C[@]}" -p "$pkg" --test r56_mtl_map_transform -- --nocapture --test-threads=1
    for mode in debug release; do
        label="$lane-$mode"
        receipt "$label-receipt" python3 -B "$H/verify-r65-mtl-emissive-map.py" "$lane" "$E/$label.log" "$(cat "$E/$label.exit")" --baseline "$H/$label-receipt.json"
    done
done
receipt joined python3 -B - "$E" "$H" <<'PY'
from pathlib import Path
import hashlib,json,re,sys
E,H=map(Path,sys.argv[1:]);sha=lambda b:hashlib.sha256(b).hexdigest();D=lambda rows:sha('\n'.join(sorted(rows)).encode())
pins={'asset-debug':'2d7fdefaf14cefb02d16d611143d177aa92b95c96c30461cd27b451bce08be1c','asset-release':'b21add22434e7ba13233c94bc8b7bb171979ae510e2f6dc766b503bd98f09b59','facade-debug':'9f4f04f772fd27f553b3f1ad5ed3013de796a7ccb94e743f1fd1713e6c2e9fe1','facade-release':'fa0b5d1b74e5ad8bb055d96795b67eaca2a1a4bd7de595f01bbbd6c8972a6770'}
assert sha((H/'verify-r65-mtl-emissive-map.py').read_bytes())=='edef01547978aa0d68ff2800921d3ae508386bec4c75c0daebfc70df462ed50e'
assert sha((E/'official-reference.json').read_bytes())=='50aa3ac92af7de179bf92589fa8d2758f5c869586f90bd86c0e97bea2aaaf651'
ref=json.loads((E/'official-reference.json').read_bytes());assert ref['classification']=='official_r188_scoped_mtl_emissive_reference' and len(ref['cases'])==9
assert (E/'old-inputs.exit').read_bytes()==b'0\n'
results={}
for lane,tests,markers,prior_tests,prior_markers,prior_sha in [('asset',7,35,7,38,'618c6c2992370fb4425bc669ff13ffc3d1eaad7c712dbbbb73e0f7d64e603421'),('facade',3,4,2,6,'6bb60f186d1e4eb4b2a0852c40872cca43c46edf5d9790dcb7ec9cf7c568a834')]:
 profiles={}
 for mode in ('debug','release'):
  label=f'{lane}-{mode}';prior=f'prior-{label}'
  for name in (label,label+'-receipt',prior):assert (E/(name+'.exit')).read_bytes()==b'0\n',name
  assert sha((H/(label+'-receipt.json')).read_bytes())==pins[label]
  raw=(E/(label+'.log')).read_bytes();r=json.loads((E/(label+'-receipt.json')).read_bytes())
  assert r['classification']=='confirmed_no_gap' and r['baseline_prior_rows_exact'] is True and r['baseline_receipt_sha256']==pins[label] and r['lane']==lane and r['exit']==0
  assert (r['tests'],r['passed'],r['failed'],r['markers'])==(tests,tests,0,markers) and r['raw_bytes']==len(raw) and r['raw_sha256']==sha(raw)
  if lane=='asset':assert r['marker_sha_no_lf']=='8a534ffef8656f072b7bf26b63e1168bdf00b609245de707e0c2574d914a5a8d'
  else:
   cpu=r['cpu_reference'];assert cpu['coverage']==2400 and cpu['baked_diff']==0 and cpu['plain_diff']==2400 and isinstance(cpu['glb_bytes'],int) and cpu['glb_bytes']>0
  old=(E/(prior+'.log')).read_bytes();s=old.decode();rows=re.findall(r'R56 [^\r\n]+',s)
  assert len(rows)==prior_markers and D(rows)==prior_sha
  assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',s)==[('ok',str(prior_tests),'0','0','0','0')]
  profiles[mode]={'guard_receipt_sha256':sha((E/(label+'-receipt.json')).read_bytes()),'new_raw_sha256':sha(raw),'new_rows':r['rows'],'new_marker_sha':r['marker_sha_no_lf'],'old_guard_receipt_sha256':pins[label],'prior_r56_raw_sha256':sha(old),'prior_r56_marker_sha':prior_sha,'prior_r56_markers':prior_markers}
 assert profiles['debug']['new_rows']==profiles['release']['new_rows']
 assert profiles['debug']['new_marker_sha']==profiles['release']['new_marker_sha']
 results[lane]=profiles
print(json.dumps({'classification':'all_r65_mtl_corrected_and_exact_retained_r56_controls','official_r188_sha256':sha((E/'official-reference.json').read_bytes()),'debug_uses_actual_full_target_blocks':True,'old_actual_artifact':17897895989,'old_archive_sha256':'154e562af1b9d99fa77464492540ecb581701aaa7f639213c4f6cace26f986ff','results':results},sort_keys=True,indent=2))
PY
[[ $(cat "$E/joined.exit") == 0 ]] || { cat "$E/joined.stderr" >&2; exit 1; }
