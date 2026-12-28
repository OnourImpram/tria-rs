#!/usr/bin/env python3
"""Exact normalized R88 corrected CPU source/projected closure. Bound after actual formatter."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path,PurePosixPath
if not __debug__:raise RuntimeError('strict assertions required')
p=argparse.ArgumentParser();p.add_argument('--normalized',required=True);p.add_argument('--tree',required=True);p.add_argument('--helper',required=True);a=p.parse_args()
BASE='e5ab42d05b891e39f356ba754d6b190f7b034cad';TREE='692c4c20b5714f2a889e74ec76c55338cfce6603'
OLD_CANON='aa6745582393a57601a5a215efc0b27f58df373a';OLD_TREE='81a3644cbd13ceb0e0b00961fcdef7059f8646f3'
root=Path.cwd().resolve();here=Path(__file__).resolve().parent
g=lambda *xs:subprocess.check_output(['git',*xs],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
H=lambda b:hashlib.sha256(b).hexdigest()
def rec(b):return dict(bytes=len(b),sha256=H(b))
def uniq(rows):
 d={}
 for k,v in rows:assert k not in d,k;d[k]=v
 return d
def safe(x):
 s=PurePosixPath(x);assert s.parts and not s.is_absolute() and '..' not in s.parts and str(s)==x and '\\' not in x;return x
def manifest(b):
 d={}
 for row in b.decode().splitlines():
  h,n=row.split('  ',1);assert re.fullmatch('[0-9a-f]{64}',h) and safe(n) not in d;d[n]=h
 assert list(d)==sorted(d);return d
def git_tree(commit):
 d={}
 for row in g('ls-tree','-rz',commit).split(b'\0'):
  if not row:continue
  m,n=row.split(b'\t',1);mode,typ,oid=m.decode().split();n=safe(n.decode());assert typ=='blob' and mode in ('100644','100755') and n not in d;d[n]=(mode,oid)
 return d
def parent_header(commit):
 raw=g('cat-file','commit',commit);assert hashlib.sha1(b'commit '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==commit
 rows=raw.split(b'\n\n',1)[0].decode().splitlines()
 assert rows[0].startswith('tree ');return rows[0][5:],[r[7:] for r in rows[1:] if r.startswith('parent ')]
def picked(n):
 return n in ('Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml') or n.endswith('/Cargo.toml') or n.startswith(tuple('crates/'+x+'/' for x in ('tria-render','tria-camera','tria-math','tria-geometry','tria-scene')))
lineage_raw=(here/'lineage.json').read_bytes();lineage=json.loads(lineage_raw,object_pairs_hook=uniq)
canon=lineage['canonical'];preformat=lineage['preformat'];normal=lineage['normalized'];fmt=lineage['formatterActual']
assert lineage['schema']=='tria-r88-cpu-corrected-source-lineage-v1' and lineage['base']==dict(commit=BASE,tree=TREE) and lineage['oldCanonical']==dict(commit=OLD_CANON,tree=OLD_TREE)
assert normal==dict(commit=a.normalized,tree=a.tree)
assert g('rev-parse','HEAD').decode().strip()==a.helper
assert parent_header(BASE)[0]==TREE and parent_header(OLD_CANON)==(OLD_TREE,[BASE])
assert canon==dict(commit='8973931060e66f2ab0b95d0a00552d02863a542f',tree='8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396')
assert parent_header(canon['commit'])==(canon['tree'],[OLD_CANON])
assert parent_header(preformat['commit'])==(preformat['tree'],[canon['commit']])
assert parent_header(a.normalized)==(a.tree,[preformat['commit']])
assert parent_header(a.helper)[1]==[a.normalized] and not g('status','--porcelain','--untracked-files=no')
base,oldcanon,c,p,n,head=map(git_tree,(BASE,OLD_CANON,canon['commit'],preformat['commit'],a.normalized,a.helper))
calibration_only={
 'crates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs':(dict(bytes=24798,sha256='f74c341da31eeeb34ede6402025fcd8bcac832f2c85e9965c2dc62df17690e81'),dict(bytes=26073,sha256='c26f94542b949beb01059898f77c58ef34172ded1b13447f764a05d97617f132')),
 'scripts/r88-gpu-depth-resolve/verify.py':(dict(bytes=15859,sha256='e02a6c9b0c45b344c4574298f373a3c17ee5d3d2096ddc86751a05fccde2d2ea'),dict(bytes=25193,sha256='6ae171a5d8ae83e79ad0e0ec11a940ae32eb3e552fb126c6b483d91bd29a7739')),
}
assert set(oldcanon)==set(c) and {k for k in oldcanon if oldcanon[k]!=c[k]}==set(calibration_only)
assert all(oldcanon[k][0]==c[k][0]=='100644' and not picked(k) for k in calibration_only)
for k,(old_pin,new_pin) in calibration_only.items():
 assert rec(g('show',OLD_CANON+':'+k))==old_pin and rec(g('show',canon['commit']+':'+k))==new_pin
accepted_raw=(here/'accepted-r87-source.sha256').read_bytes();old_raw=(here/'old-canonical-source.sha256').read_bytes();pre_raw=(here/'preformat-source.sha256').read_bytes();current_raw=(here/'source.sha256').read_bytes()
assert rec(accepted_raw)==dict(bytes=36699,sha256='dbcead7878e8ce33061b6cc2e33e085cb3ea1f75f7bbed5a126a3a1d9147fca7')
assert rec(old_raw)==dict(bytes=37190,sha256='252b19aa847727b9377c5f3b465869838d7790893bf7ed9abe059c8bef447c99')
accepted,old,pre,pins=map(manifest,(accepted_raw,old_raw,pre_raw,current_raw))
fixtures=set(old)-set(accepted)
assert len(accepted)==328 and len(old)==332 and len(pre)==len(pins)==333 and fixtures=={'crates/tria-render/tests/r88_clearcoat_normal_api.rs','crates/tria-render/tests/r88_clearcoat_normal_desired.rs','crates/tria-render/tests/r88_clearcoat_normal_legacy.rs','crates/tria-render/tests/r88_clearcoat_normal_support/mod.rs'}
assert set(accepted)=={k for k in base if picked(k)} and set(old)=={k for k in oldcanon if picked(k)}=={k for k in c if picked(k)}
assert set(pre)=={k for k in p if picked(k)}==set(pins)=={k for k in n if picked(k)}=={k for k in head if picked(k)}
assert all(base[k]==oldcanon[k]==c[k] and accepted[k]==old[k] for k in accepted)
assert all(oldcanon[k]==c[k] for k in old) # unrelated V2 sibling unchanged in this exact closure
product_changes={k for k in set(old)|set(pre) if old.get(k)!=pre.get(k)}
assert product_changes=={'crates/tria-math/src/mat4.rs','crates/tria-render/src/anisotropy_map.rs','crates/tria-render/src/clearcoat_normal_map.rs','crates/tria-render/src/lib.rs','crates/tria-render/src/raster.rs'}
assert all(c[k]==p[k] for k in fixtures)
assert product_changes==set(lineage['projectedProductChanged'])
formatted={k for k in pins if pins[k]!=pre[k]}
assert formatted==set(lineage['projectedFormatterChanges'])
assert all(k.endswith('.rs') for k in formatted)
assert isinstance(fmt['run'],int) and fmt['run']>0 and isinstance(fmt['artifact'],int) and fmt['artifact']>0 and re.fullmatch('[0-9a-f]{64}',fmt['archiveSha256']) and re.fullmatch('[0-9a-f]{64}',fmt['scopeRowsSha256']) and fmt['allExactFormatChecks'] is True
for k in formatted:
 row=lineage['projectedFormatterChanges'][k]
 oldb=g('show',preformat['commit']+':'+k);newb=g('show',a.normalized+':'+k)
 assert row==dict(before=rec(oldb),after=rec(newb))
for k,h in old.items():
 assert H(g('show',OLD_CANON+':'+k))==H(g('show',canon['commit']+':'+k))==h,k
for k,h in pre.items():assert H(g('show',preformat['commit']+':'+k))==h,k
for k,h in pins.items():
 f=root/k;assert f.is_file() and not f.is_symlink() and f.resolve()==f and H(f.read_bytes())==h,k
 assert n[k]==head[k] and H(g('show',a.normalized+':'+k))==H(g('show',a.helper+':'+k))==h,k
print(json.dumps(dict(schema='tria-r88-cpu-corrected-source-v1',base=BASE,baseTree=TREE,oldCanonical=OLD_CANON,oldTree=OLD_TREE,canonical=canon,preformat=preformat,normalized=normal,helper=a.helper,helperTree=parent_header(a.helper)[0],oldClosureRows=328,canonicalClosureRows=332,normalizedClosureRows=333,fixtureRows=4,oldCanonicalProjectionExact=True,preformatFixtureLiteral=True,currentAllGitAndDiskExact=True,projectedProductChanged=sorted(product_changes),projectedFormatterChanges=sorted(formatted),formatterActual=fmt,lineage=rec(lineage_raw),currentSource=rec(current_raw),preformatSource=rec(pre_raw)),sort_keys=True,indent=2))
