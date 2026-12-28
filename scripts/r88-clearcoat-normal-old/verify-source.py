#!/usr/bin/env python3
"""Strict exact source closure for R88 CPU old scope. No build or provider."""
import argparse,hashlib,json,os,re,stat,subprocess
from pathlib import Path,PurePosixPath
if not __debug__:raise RuntimeError('strict assertions required')
p=argparse.ArgumentParser();p.add_argument('--canonical',required=True);p.add_argument('--tree',required=True);p.add_argument('--helper',required=True);a=p.parse_args()
BASE='e5ab42d05b891e39f356ba754d6b190f7b034cad';TREE='692c4c20b5714f2a889e74ec76c55338cfce6603'
root=Path.cwd().resolve();here=Path(__file__).resolve().parent
g=lambda *xs:subprocess.check_output(['git',*xs],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
H=lambda b:hashlib.sha256(b).hexdigest()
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
 rows=g('cat-file','commit',commit).decode().splitlines()
 assert rows[0].startswith('tree ');return rows[0][5:],[r[7:] for r in rows[1:] if r.startswith('parent ')]
def picked(n):
 return n in ('Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml') or n.endswith('/Cargo.toml') or n.startswith(tuple('crates/'+x+'/' for x in ('tria-render','tria-camera','tria-math','tria-geometry','tria-scene')))
assert g('rev-parse','HEAD').decode().strip()==a.helper
assert parent_header(BASE)[0]==TREE and parent_header(a.canonical)==(a.tree,[BASE])
assert parent_header(a.helper)[1]==[a.canonical] and not g('status','--porcelain','--untracked-files=no')
base,canon,head=map(git_tree,(BASE,a.canonical,a.helper))
old=manifest((here/'accepted-r87-source.sha256').read_bytes());pins=manifest((here/'source.sha256').read_bytes())
fixtures={n for n in pins if n not in old}
assert len(old)==328 and len(pins)==332 and len(fixtures)==4
assert fixtures=={'crates/tria-render/tests/r88_clearcoat_normal_api.rs','crates/tria-render/tests/r88_clearcoat_normal_desired.rs','crates/tria-render/tests/r88_clearcoat_normal_legacy.rs','crates/tria-render/tests/r88_clearcoat_normal_support/mod.rs'}
assert set(old)=={n for n in base if picked(n)} and set(pins)=={n for n in canon if picked(n)}=={n for n in head if picked(n)}
assert all(base[n]==canon[n]==head[n] and pins[n]==old[n] for n in old)
assert all(n not in base and canon[n]==head[n] and canon[n][0]=='100644' for n in fixtures)
for n,h in pins.items():
 f=root/n;assert f.is_file() and not f.is_symlink() and f.resolve()==f and H(f.read_bytes())==h,n
 assert H(g('show',a.canonical+':'+n))==h and H(g('show',a.helper+':'+n))==h,n
 if n in old:assert H(g('show',BASE+':'+n))==h,n
print(json.dumps({'schema':'tria-r88-clearcoat-normal-old-source-v1','acceptedMain':BASE,'acceptedTree':TREE,'canonical':a.canonical,'canonicalTree':a.tree,'helper':a.helper,'helperTree':parent_header(a.helper)[0],'oldClosureRows':len(old),'currentClosureRows':len(pins),'fixtureRows':len(fixtures),'oldAllLiteral':True,'currentAllGitAndDiskExact':True,'oldManifestSha256':H((here/'accepted-r87-source.sha256').read_bytes()),'sourceManifestSha256':H((here/'source.sha256').read_bytes())},sort_keys=True,indent=2))
