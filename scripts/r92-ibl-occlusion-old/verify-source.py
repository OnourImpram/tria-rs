#!/usr/bin/env python3
"""Exact accepted R91 normalized history and current R92 test-only CPU source closure."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r92-ibl-occlusion-old'
BASE='c7e8fea3f25f7da723e5d6bace0705e51477e938';BT='c183a6b1cc7fc305577f00715cd0dd7b9eea922c'
CAN='6fa18a528349902be0112bae40bcda8cfa517d0a';CT='5efb9162115d33554ab0dbb077ab8cc842a6c008'
PREV='eee52470ff5aa435c6b93271e918ae0a86987125'
CAND='7dfe9a0bd74b144a79edbb3879b4bf93457d2342'
R91='0fcb0f198f3a6fd2eff02341a44e7ed19f1e5ebb';R91T='7d0d16e693e654b9d43104a35dd1425d287dbabe'
R91P='a5901c41ca44644df596aa4f90c440eb9e766b1a'
R91H='a08378e2006dfbb3b147e4ddc645007933033d90';R91HT='363d32f0a10709af367ae8f54f0d2458b703f845'
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def identity(c,t,parents):
 b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].decode().splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]=='tree '+t and [x[7:]for x in h if x.startswith('parent ')]==parents
def closure(ref):
 ns=git('ls-tree','-rz','--name-only',ref).decode().strip('\0').split('\0')
 return sorted(n for n in ns if n.startswith(tuple('crates/tria-'+v+'/'for v in ('render','math','geometry','camera','scene')))or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
def manifest(name):
 b=(P/name).read_bytes();d={}
 assert b.endswith(b'\n')
 for row in b.decode().splitlines():
  h,n=row.split('  ',1)
  assert len(h)==64 and all(x in '0123456789abcdef' for x in h) and n not in d and n==pathlib.PurePosixPath(n).as_posix()and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=h
 assert list(d)==sorted(d)
 return b,d
def pairs(rows):
 d={}
 for k,v in rows:assert k not in d;d[k]=v
 return d
def exact(n,expected,ref):
 b=git('show',ref+':'+n);p=R/n
 assert p.is_file()and not p.is_symlink()and p.resolve()==p and p.read_bytes()==b==git('show',head+':'+n)
 assert {'bytes':len(b),'sha256':H(b),'gitBlob':blob(b)}==expected and blob(b)==git('rev-parse',ref+':'+n).decode().strip()
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=all')
identity(BASE,BT,[PREV,CAND]);identity(CAND,BT,[PREV]);identity(CAN,CT,[BASE]);identity(head,ht,[CAN]);identity(R91,R91T,[R91P]);identity(R91H,R91HT,[R91])
ab,a=manifest('base-source.sha256');cb,c=manifest('source.sha256')
assert pair(ab)=={'bytes':39469,'sha256':'90bab6293f82330a75f75b49c3f44fde8fbf0c5637a658be7ecb30757f738254'}
assert pair(cb)=={'bytes':40323,'sha256':'8100ddc5140ae16eced7f7e064e29331e5d8abb461e3f944e6d75dbae48eaeea'}
fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes()
assert pair(fb)=={'bytes':1323,'sha256':'710cb52f78a317576a872e8bd17977058b9958d42e81600a811c32577fec368d'}
assert pair(xb)=={'bytes':693,'sha256':'8f2822fdc389133446558c8167e1302bbfc57a6511da2cf8faa7e7d02ea3b3c1'}
f=json.loads(fb,object_pairs_hook=pairs);x=json.loads(xb,object_pairs_hook=pairs)
own={f'crates/tria-render/tests/r92_ibl_occlusion_{k}'for k in ('api.rs','legacy.rs','desired.rs','support/mod.rs')}
assert set(f)==own|{'scripts/r92-ibl-occlusion/oracle.py','scripts/r92-ibl-occlusion/expected.json'}and not set(x)&set(f)
assert len(a)==351 and len(c)==355+len(x) and all(closure(k)==list(a)for k in (BASE,CAND,R91,R91H))and closure(CAN)==closure(head)==list(c)
assert set(c)-set(a)==own|set(x) and all(c[n]==h for n,h in a.items())
assert all(c[n]==f[n]['sha256']for n in own)and all(c[n]==v['sha256']for n,v in x.items())
changes=dict((n,s)for s,n in (v.split('\t')for v in git('diff','--name-status','--no-renames',BASE,CAN).decode().splitlines()))
assert all(changes.get(n)=='A'for n in set(f)|set(x))
for n,h in a.items():
 assert all(H(git('show',k+':'+n))==h for k in (BASE,CAND,R91,R91H,CAN))
for n,h in c.items():
 p=R/n;b=p.read_bytes()
 assert p.is_file()and not p.is_symlink()and p.resolve()==p and H(b)==h and b==git('show',CAN+':'+n)==git('show',head+':'+n)
 assert blob(b)==git('rev-parse',CAN+':'+n).decode().strip()
for n,v in {**f,**x}.items():exact(n,v,CAN)
pr=(P/'prior-r91.json').read_bytes();assert pair(pr)=={'bytes':339658,'sha256':'2f52d08ba6429e09414f0cefea5141174d6ceab28865b9c3b60199417effe058'}
q=json.loads(pr,object_pairs_hook=pairs);assert q['normalized']==R91 and q['normalizedTree']==R91T and q['helper']==R91H and q['helperTree']==R91HT and len(q['source'])==4 and all(a[n]==h for n,h in q['source'].items())
print(json.dumps({'schema':'tria-r92-ibl-occlusion-old-source-v1','base':{'commit':BASE,'tree':BT},'canonical':{'commit':CAN,'tree':CT},'helper':{'commit':head,'tree':ht},'baseRows':351,'canonicalRows':len(c),'ownFixtureRows':6,'ownFocusedRows':4,'crossOwnerRows':len(x),'crossOwnerSource':x,'baseSource':pair(ab),'canonicalSource':pair(cb),'fixturePins':pair(fb),'crossOwnerPins':pair(xb),'retainedR91Normalized':{'commit':R91,'tree':R91T},'retainedR91CorrectedHelper':{'commit':R91H,'tree':R91HT},'allCurrentGitAndDiskExact':True,'priorSourceAllLiteral':True},sort_keys=True,indent=2))
