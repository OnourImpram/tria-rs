#!/usr/bin/env bash
# One old actual native PLY face-color scope; original RC101 is expected only in desired lanes.
set -euo pipefail
[[ "$#" = 3 ]]
E=$(realpath -m "$1");H=$(realpath "$2");REF=$(realpath "$3")
[[ ! -e "$E" ]];mkdir -p "$E"
capture(){ local name=$1 rc;shift;if "$@" >"$E/$name.log" 2>&1;then rc=0;else rc=$?;fi;printf '%s\n' "$rc" >"$E/$name.exit"; }
receipt(){ local name=$1 rc;shift;if "$@" >"$E/$name.json" 2>"$E/$name.stderr";then rc=0;else rc=$?;fi;printf '%s\n' "$rc" >"$E/$name.exit"; }
capture fixture-pins bash -c 'sha256sum -c -' <<'CHECKSUMS'
0b206b5b66c4f9932c7a6a0f8de63a93529c1fe4d5b05d79b3ce354d2046f342  crates/tria-geometry/tests/r66_ply_face_colors.rs
d4b775941558287b4d40cdcd1b7789e0898dec4dd467be3a5532320e11ada1c0  crates/tria/tests/r66_ply_face_colors.rs
CHECKSUMS
[[ $(cat "$E/fixture-pins.exit") == 0 ]]
for mode in debug release;do
 flags=();if [[ $mode == release ]];then flags=(--release);fi
 for lane in geometry facade;do
  if [[ $lane == geometry ]];then pkg=tria-geometry;features=();else pkg=tria;features=(--all-features);fi
  capture "$lane-$mode" cargo test --locked "${flags[@]}" -p "$pkg" "${features[@]}" --test r66_ply_face_colors -- --nocapture --test-threads=1
  receipt "$lane-$mode-guard" python3 -B "$H/verify-r66-ply-face-colors.py" "$lane" "$E/$lane-$mode.log" "$(cat "$E/$lane-$mode.exit")"
  capture "prior-$lane-$mode" cargo test --locked "${flags[@]}" -p "$pkg" "${features[@]}" --test r57_ply_face_uv -- --nocapture --test-threads=1
 done
 capture "gaussian-$mode" cargo test --locked "${flags[@]}" -p tria-splats --lib parses_ -- --nocapture --test-threads=1
done
capture official-reference node "$H/r66-official-r188-ply-face-colors.mjs" "$REF/package" "$REF/three.tgz"
receipt joined python3 -B - "$E" "$H" <<'PY'
from pathlib import Path
import hashlib,json,re,sys
E,H=map(Path,sys.argv[1:]);sha=lambda b:hashlib.sha256(b).hexdigest();D=lambda rows:sha('\n'.join(sorted(rows)).encode())
read=lambda n:(E/n).read_bytes()
assert sha((H/'verify-r66-ply-face-colors.py').read_bytes())=='aaac747c9cee0c7d141aa95af1c5e14ce1282b4c19346ddff1bf19d43b6c8c3e'
assert sha((H/'r66-official-r188-ply-face-colors.mjs').read_bytes())=='c33bcaad6581991c809fa079b1f965bb44900853e8112cf8a19a6208bf5e11b1'
summary=r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;"
def zero(n):assert read(n+'.exit')==b'0\n',n
zero('fixture-pins');zero('official-reference')
off=json.loads(read('official-reference.log'))
assert off['classification']=='official_r188_scoped_ply_face_rgb_endpoints' and len(off['cases'])==6
assert off['archiveSha256']=='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'
assert off['loaderSha256']=='f6890c15fd623e7aa5130ddff91694771600499225a87f3c45541be6744fcf9f'
results={};retained={}
for mode in ('debug','release'):
 old_rows=[]
 for lane,passed,failed,markers,prior_count in [('geometry',3,6,32,7),('facade',1,1,3,2)]:
  label=f'{lane}-{mode}';assert read(label+'.exit')==b'101\n';zero(label+'-guard');zero('prior-'+label)
  raw=read(label+'.log');r=json.loads(read(label+'-guard.json'))
  assert (r['classification'],r['passed'],r['failed'],r['markers'],r['exit'])==('confirmed_guarded_red',passed,failed,markers,101)
  assert r['raw_sha256']==sha(raw) and r['raw_bytes']==len(raw)
  if lane=='geometry':assert r['marker_sha_no_lf']=='6ac78d30b17653567d60027dfcd55201e8221d22fea022af4fa3c1cbcba9e5bf'
  prior=read('prior-'+label+'.log').decode();assert re.findall(summary,prior)==[('ok',str(prior_count),'0','0','0','0')]
  rows=re.findall(r'R57[_ /][^\r\n]+',prior);assert len(rows)==(20 if lane=='geometry' else 7);old_rows.extend(rows)
  results[label]=r
  retained[label]={'passed':prior_count,'markers':len(rows),'marker_sha':D(rows)}
 assert len(old_rows)==27 and D(old_rows)=='d89067a365b02adff1d29e2a308e181f631b3afc45e8eef5728045a0ef26e26b'
 zero('gaussian-'+mode)
 g=read('gaussian-'+mode+'.log').decode()
 assert re.findall(summary,g)==[('ok','2','0','0','0','3')]
 assert set(re.findall(r'(?m)^test ([^\n]+?) \.\.\. ok$',g))=={'tests::parses_ascii_ply_cloud_with_bounds','tests::parses_binary_little_endian_3dgs_ply_with_sh_and_rejects_malformed'}
 retained['gaussian-'+mode]={'passed':2,'names':['tests::parses_ascii_ply_cloud_with_bounds','tests::parses_binary_little_endian_3dgs_ply_with_sh_and_rejects_malformed']}
for lane in ('geometry','facade'):
 left,right=(results[f'{lane}-{mode}'] for mode in ('debug','release'))
 assert left['rows']==right['rows'] and left['marker_sha_no_lf']==right['marker_sha_no_lf'] and left['cpu_reference']==right['cpu_reference']
print(json.dumps({'classification':'all_r66_ply_old_guarded_red_and_retained_controls','official_sha256':sha(read('official-reference.log')),'profiles':results,'retained':retained},sort_keys=True,indent=2))
PY
[[ $(cat "$E/joined.exit") == 0 ]] || { cat "$E/joined.stderr" >&2;exit 1; }
