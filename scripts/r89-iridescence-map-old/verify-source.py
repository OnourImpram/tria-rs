#!/usr/bin/env python3
"""Exact source-only CPU R89 old proof admission guard."""
import hashlib,json,os,pathlib,subprocess,sys
R=pathlib.Path.cwd();P=R/'scripts/r89-iridescence-map-old'
BASE='6ed7ff8397fcfb49ac061867947e83d28545a8fa'
BT='44542958b40ee8b7e568b28ce1d5b079bb2ef201'
CANON='d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8'
CT='a138bd11f7e29c1367d6334f38cf85deaedae2f7'
FIXTURE=json.loads('{"crates/tria-geometry/tests/r89_pcd_export.rs":{"bytes":5725,"sha256":"a76cdb9521345b2c878733305a97fb8c8deed9e5813f2fe498f088b4a9d68d06","blob":"f2adde801af3869f1a25e9056b592d575d39f69e"},"crates/tria-geometry/tests/r89_pcd_export_controls.rs":{"bytes":2497,"sha256":"74a8101cc5e681b18a8bed2a723b83e0afb86e6b30530f7419f3e3709252f7df","blob":"5f05119aba37ebf72d09d200ae1aa3fb952e7e98"},"crates/tria-geometry/tests/r89_pcd_export_support/mod.rs":{"bytes":3307,"sha256":"13550c49bc97c0409404cdb46384696a2e35fe6952dc1e3b21c150d2ba5ad188","blob":"b34cc40de775ebe4bdd502d4de5e688de46f3771"},"crates/tria-render/tests/r89_iridescence_map_api.rs":{"bytes":275,"sha256":"310d1351d98aac21dd15c74bb306a39609852bd510f55e8f5c23b495a1c2e60f","blob":"826cefd7c6ee330d1df6415294d57ba60c763dd8"},"crates/tria-render/tests/r89_iridescence_map_desired.rs":{"bytes":21157,"sha256":"581487b6a2bde798d29b42609a70caa221fba84e85759e2ac5411fbda62123af","blob":"31297c00b4f70796e27a697de934d71c1bb1bdd2"},"crates/tria-render/tests/r89_iridescence_map_legacy.rs":{"bytes":3309,"sha256":"a6975b42207b59d2ef1202f7fb3bcd8952790f0ae3da9aa5715f1b85c9520e43","blob":"25709578417416577e3ab96448d6d74e6fd62d4b"},"crates/tria-render/tests/r89_iridescence_map_support/mod.rs":{"bytes":19645,"sha256":"bfbe9baf16849dff9f76027ceb8ac17af439d5490d4220df6527a23b4fdcd305","blob":"07e7b2ba4a4a1ff2b9d9492c8e5de0bf813f9bd5"}}')
OWN=set(["crates/tria-render/tests/r89_iridescence_map_api.rs","crates/tria-render/tests/r89_iridescence_map_desired.rs","crates/tria-render/tests/r89_iridescence_map_legacy.rs","crates/tria-render/tests/r89_iridescence_map_support/mod.rs"])
ADJACENT=set(["crates/tria-geometry/tests/r89_pcd_export.rs","crates/tria-geometry/tests/r89_pcd_export_controls.rs","crates/tria-geometry/tests/r89_pcd_export_support/mod.rs"])
assert OWN.isdisjoint(ADJACENT) and set(FIXTURE)==OWN|ADJACENT
def h(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":h(b)}
def git(*a):return subprocess.check_output(['git',*a])
def identity(c,t,parents=None):
 b=git('cat-file','commit',c);head=b.split(b'\n\n',1)[0].decode().splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and head[0]=='tree '+t
 if parents is not None:assert [x[7:] for x in head if x.startswith('parent ')]==parents
def closure(ref):
 names=git('ls-tree','-r','-z','--name-only',ref).decode().strip('\0').split('\0')
 prefixes=tuple('crates/tria-'+n+'/'for n in ('render','math','geometry','camera','scene'))
 return sorted(n for n in names if n.startswith(prefixes) or n.endswith('/Cargo.toml') or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'} or n.startswith('.cargo/'))
def manifest(name):
 b=(P/name).read_bytes();d={}
 for row in b.decode().splitlines():
  digest,n=row.split('  ',1);assert len(digest)==64 and all(x in '0123456789abcdef'for x in digest) and n not in d and n==pathlib.PurePosixPath(n).as_posix() and not n.startswith('/') and '..' not in pathlib.PurePosixPath(n).parts
  d[n]=digest
 assert list(d)==sorted(d) and b.endswith(b'\n');return b,d
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA']
identity(BASE,BT);identity(CANON,CT,[BASE]);identity(head,ht,[CANON])
assert not git('status','--porcelain','--untracked-files=all')
ab,a=manifest('accepted-r88-source.sha256');cb,c=manifest('source.sha256')
assert pair(ab)=={"bytes":37303,"sha256":"a3cd078a9e19b63e68514016e9d058b4a8124f425954b9bbbe19fcf1f7546f9e"} and pair(cb)=={"bytes":38144,"sha256":"0310cd5a353e82728ee88ee78149f6853833372ef8000dfeed34ad71b609446e"}
assert len(a)==333 and len(c)==340 and closure(BASE)==list(a) and closure(CANON)==closure(head)==list(c)
assert set(c)-set(a)==set(FIXTURE) and all(c[n]==d for n,d in a.items())
changed=git('diff','--name-status','--no-renames',BASE,CANON).decode().splitlines()
assert [row for row in changed if row.split('\t')[1] in c]==['A\t'+n for n in sorted(FIXTURE)]
for n,d in c.items():
 b=(R/n).read_bytes();assert (R/n).is_file() and not (R/n).is_symlink() and (R/n).resolve()==R/n
 assert h(b)==d and b==git('show',CANON+':'+n)==git('show',head+':'+n)
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==git('rev-parse',CANON+':'+n).decode().strip()
 if n in a:assert b==git('show',BASE+':'+n)
 else:
  f=FIXTURE[n];assert pair(b)=={k:f[k]for k in ('bytes','sha256')} and f['blob']==git('rev-parse',CANON+':'+n).decode().strip()
print(json.dumps({"schema":"tria-r89-iridescence-old-source-v1","base":{"commit":BASE,"tree":BT},"canonical":{"commit":CANON,"tree":CT},"helper":{"commit":head,"tree":ht},"baseSource":pair(ab),"canonicalSource":pair(cb),"baseRows":333,"canonicalRows":340,"fixtureRows":4,"adjacentGeometryTestRows":3,"allCurrentGitAndDiskExact":True,"priorSourceAllLiteral":True},sort_keys=True,indent=2))
