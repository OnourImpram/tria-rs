#!/usr/bin/env python3
"""Full exact R93 accepted native closure and current R94 test-only projection."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r94-classic-direct-old'
BASE='3b525c95b7b272b73f0997abf4ec4d05ad6b2012';BT='cf855da086c16c0bd4e1155e61cb7d9a460918e1'
PREV='5bfa7b5177bfd65b0f041a8860b88cca199b2974';CAND='aa903e4343b900a142ff1ce402ca76859b259e49'
N='08f95888fa998e71b53ec1f8126ebb83161a8c0d';NT='c11579e969636ab19bb39c03b2a3ba5d9b100351';NP='3072031c3a5fe9d6f51536fbb5ae01f523f7ac5b'
NH='0aa3a94d5da6ee08b0080fe04f8872b22152246b';NHT='aacf8c2cea5d39516aaab2123ce5f357cf4bda41'
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(c,t,parents):
 b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].decode().splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]=='tree '+t and [x[7:]for x in h if x.startswith('parent ')]==parents
def closure(ref):
 ns=git('ls-tree','-rz','--name-only',ref).decode().rstrip('\0').split('\0')
 return sorted(n for n in ns if n.startswith(tuple('crates/tria-'+v+'/'for v in ('render','math','geometry','camera','scene')))or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
def manifest(name):
 b=(P/name).read_bytes();d={}
 assert b.endswith(b'\n')
 for row in b.decode().splitlines():
  h,n=row.split('  ',1)
  assert len(h)==64 and all(x in'0123456789abcdef'for x in h)and n not in d and n==pathlib.PurePosixPath(n).as_posix()and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=h
 assert list(d)==sorted(d)
 return b,d
def pairs(rows):
 d={}
 for k,v in rows:assert k not in d;d[k]=v
 return d
def strict(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda _ : (_ for _ in ()).throw(ValueError('nonfinite JSON')))
bb=(P/'bound-pins.json').read_bytes();bound=strict(bb)
assert bound['schema']=='tria-r94-classic-direct-old-bound-pins-v1'
can,ct=bound['canonical']['commit'],bound['canonical']['tree']
assert len(can)==len(ct)==40 and all(x in'0123456789abcdef'for x in can+ct)and bound['canonical']['parents']==[BASE]
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=all')
ident(BASE,BT,[PREV,CAND]);ident(CAND,BT,[PREV]);ident(N,NT,[NP]);ident(NH,NHT,[N]);ident(can,ct,[BASE]);ident(head,ht,[can])
ab,a=manifest('base-source.sha256');cb,c=manifest('source.sha256')
fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes();pr=(P/'prior-r93.json').read_bytes()
assert pin(ab)==bound['baseSource'] and pin(cb)==bound['canonicalSource'] and pin(fb)==bound['fixturePins'] and pin(xb)==bound['crossOwnerPins'] and pin(pr)==bound['prior']
q=strict(pr);f=strict(fb);x=strict(xb)
assert q['acceptedMain']=={'commit':BASE,'tree':BT,'parents':[PREV,CAND]}and q['normalized']=={'commit':N,'tree':NT}and q['originalHelper']=={'commit':NH,'tree':NHT}and q['focusedSource']==pin(ab)
own={f'crates/tria-render/tests/r94_classic_direct_{k}'for k in('api.rs','legacy.rs','desired.rs','support/mod.rs')}
cross={'crates/tria-geometry/tests/r94_ply_edge_export.rs','crates/tria-geometry/tests/r94_ply_edge_export_controls.rs','crates/tria-geometry/tests/r94_ply_edge_export_support/mod.rs'}
assert set(f)==own and set(x)==cross and len(a)==366 and len(c)==373
assert all(closure(k)==list(a)for k in(BASE,CAND,N,NH))and closure(can)==closure(head)==list(c)and set(c)==set(a)|own|cross and all(c[n]==v for n,v in a.items())
changes=dict((n,s)for s,n in(v.split('\t')for v in git('diff','--name-status','--no-renames',BASE,can).decode().splitlines()))
assert all(changes.get(n)=='A'for n in own|cross)and set(changes)&set(c)==own|cross
for n,v in a.items():
 assert all(H(git('show',k+':'+n))==v for k in(BASE,CAND,N,NH,can)),n
for n,v in c.items():
 p=R/n;b=p.read_bytes();assert p.is_file()and not p.is_symlink()and p.resolve()==p and H(b)==v and b==git('show',can+':'+n)==git('show',head+':'+n)
 assert blob(b)==git('rev-parse',can+':'+n).decode().strip()
for n,v in {**f,**x}.items():
 b=git('show',can+':'+n);assert {'bytes':len(b),'sha256':H(b),'gitBlob':blob(b)}==v and c[n]==v['sha256']
print(json.dumps({'schema':'tria-r94-classic-direct-old-source-v1','base':{'commit':BASE,'tree':BT},'canonical':{'commit':can,'tree':ct},'helper':{'commit':head,'tree':ht},'baseRows':366,'canonicalRows':373,'ownFixtureRows':4,'crossOwnerRows':3,'crossOwnerSource':x,'baseSource':pin(ab),'canonicalSource':pin(cb),'fixturePins':pin(fb),'crossOwnerPins':pin(xb),'boundPins':pin(bb),'retainedR93Normalized':{'commit':N,'tree':NT},'retainedR93OriginalCorrectedHelper':{'commit':NH,'tree':NHT},'allCurrentGitAndDiskExact':True,'priorR93NormalizedHelperMainSameFocusedSource':True},sort_keys=True,indent=2))
