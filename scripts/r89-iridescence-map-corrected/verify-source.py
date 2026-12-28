#!/usr/bin/env python3
"""Complete current R89 CPU source closure; only exact normalized product accepted."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd();P=R/'scripts/r89-iridescence-map-corrected'
BASE='6ed7ff8397fcfb49ac061867947e83d28545a8fa';BT='44542958b40ee8b7e568b28ce1d5b079bb2ef201'
CANON='d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8';CT='a138bd11f7e29c1367d6334f38cf85deaedae2f7'
PREFORMAT='6b340d4ee74f9d0097dcd62edd864ec7e601d2c7';PT='3300cbbf66c3a91f10fef434c15ce70a05235cc8'
NORMALIZED='9daa6348d09721a5ddeb38f68c4fcae11f565c62';NT='5c453b746fa07a1f0628af83652980dfc6c01550'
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
identity(BASE,BT);identity(CANON,CT,[BASE]);identity(PREFORMAT,PT,[CANON]);identity(NORMALIZED,NT,[PREFORMAT]);identity(head,ht,[NORMALIZED])
assert not git('status','--porcelain','--untracked-files=all')
ab,a=manifest('accepted-r88-source.sha256');cb,c=manifest('canonical-old-source.sha256');nb,n=manifest('source.sha256')
assert pair(ab)=={"bytes":37303,"sha256":"a3cd078a9e19b63e68514016e9d058b4a8124f425954b9bbbe19fcf1f7546f9e"}
assert pair(cb)=={"bytes":38144,"sha256":"0310cd5a353e82728ee88ee78149f6853833372ef8000dfeed34ad71b609446e"}
assert pair(nb)=={"bytes":38252,"sha256":"d901350e13825ea052941e4c43d78fe3ef8130f7ae1c29f248df5e14cea5bf42"}
assert len(a)==333 and len(c)==340 and len(n)==341 and closure(BASE)==list(a) and closure(CANON)==list(c) and closure(NORMALIZED)==closure(head)==list(n)
assert set(a)<set(c)<=set(n) and all(c[x]==v for x,v in a.items())
for x,v in c.items():
 b=git('show',CANON+':'+x);assert h(b)==v
 if x in a:assert b==git('show',BASE+':'+x)
for x,v in n.items():
 b=(R/x).read_bytes();assert (R/x).is_file() and not (R/x).is_symlink() and (R/x).resolve()==R/x
 assert h(b)==v and b==git('show',NORMALIZED+':'+x)==git('show',head+':'+x)
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==git('rev-parse',NORMALIZED+':'+x).decode().strip()
formatter_bytes=(P/'formatter-origin.json').read_bytes()
assert pair(formatter_bytes)=={"bytes":1731,"sha256":"a326abd4d0cccea53cbfb261e2e6e2f406883be70dfdc8e0b2115ac0019879b3"}
formatter=json.loads(formatter_bytes)
assert formatter['preformat']=={"commit":PREFORMAT,"tree":PT} and formatter['normalized']=={"commit":NORMALIZED,"tree":NT}
# The preceding mandatory root guard checks the complete integrated canonical,
# product, exact actual formatter before/after rows, and helper delta.
print(json.dumps({"schema":"tria-r89-iridescence-corrected-source-v1","base":{"commit":BASE,"tree":BT},"canonical":{"commit":CANON,"tree":CT},"preformat":{"commit":PREFORMAT,"tree":PT},"normalized":{"commit":NORMALIZED,"tree":NT},"helper":{"commit":head,"tree":ht},"baseSource":pair(ab),"canonicalSource":pair(cb),"normalizedSource":pair(nb),"baseRows":len(a),"canonicalRows":len(c),"normalizedRows":len(n),"allCurrentGitAndDiskExact":True,"priorCanonicalSourceAllLiteral":True,"formatter":formatter},sort_keys=True,indent=2))
