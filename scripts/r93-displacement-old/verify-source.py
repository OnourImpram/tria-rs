#!/usr/bin/env python3
"""Exact accepted R92 focused source and current R93 test-only projection."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r93-displacement-old'
BASE='5bfa7b5177bfd65b0f041a8860b88cca199b2974';BT='ba5f3385d6c52e75049a7021a6c65dd2a2d8e965'
CAN='da298ef4f01571925a1e71f38a782f47030ff03f';CT='545014c84392f1eb0de5906ec31ccf88ab3a7e4e'
PREV='c7e8fea3f25f7da723e5d6bace0705e51477e938';CAND='b1bc95a59b5ed1236f87f0302bf8b9237f093f79'
V1='9c0ae3687e85d5e6bce3190360d865f2cb44898a';V1T='e42f39d484e021c33ee57fec6c1f0abef97ff491'
N='89e33ade523c23ad17bd229116fc4e3b187abe44';NT='d1301d8f498b53ce85dc319356cc100c7bd6440e';NP='036feecfc4a1b3cf7fd43d2291bbb44d9c8d7389'
NH='fa593d41cded38fff385533891a76c9be7ed4b10';NHT='43bb2a0d6be466f412116589d0914b0ef9d951d7'
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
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
  assert len(h)==64 and all(x in '0123456789abcdef'for x in h)and n not in d and n==pathlib.PurePosixPath(n).as_posix()and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=h
 assert list(d)==sorted(d)
 return b,d
def pairs(rows):
 d={}
 for k,v in rows:assert k not in d;d[k]=v
 return d
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=all')
ident(BASE,BT,[PREV,CAND]);ident(CAND,BT,[V1]);ident(V1,V1T,[PREV]);ident(CAN,CT,[BASE]);ident(head,ht,[CAN]);ident(N,NT,[NP]);ident(NH,NHT,[N])
ab,a=manifest('base-source.sha256');cb,c=manifest('source.sha256');hb,h=manifest('historical-source.sha256')
assert pair(ab)=={'bytes':40429,'sha256':'9988d072390873bf9ea70a66b652ccbf02951968cdda4c1c780f81ac99cdee11'}
assert pair(cb)=={'bytes':41144,'sha256':'198846247e36cae7a0c5432e54317d28e13b706c584fb021e2b066ffed3f1c78'}
fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes();pr=(P/'prior-r92.json').read_bytes()
assert pair(fb)=={'bytes':899,'sha256':'9bbf7f584f15338a37e57ad5dc75b5ded01982a35e8f5dde435cf1e68258792b'} and pair(xb)=={'bytes':454,'sha256':'67fa5835492f47c3bb5c6a897e92d6db7b6212b288e7c0ae59c0402de8d57ef7'}
assert pair(pr)=={'bytes':279844,'sha256':'88d99230d32d035101b2834cd8008e2ea962a71f5761f6b54f1ae7d93c8e0529'}
q=json.loads(pr,object_pairs_hook=pairs);f=json.loads(fb,object_pairs_hook=pairs);x=json.loads(xb,object_pairs_hook=pairs)
assert pair(hb)==q['oldSourceFocus'] and pair(ab)==q['acceptedSourceFocus'] and q['acceptedMain']=={'commit':BASE,'tree':BT,'parents':[PREV,CAND]} and q['normalized']==N and q['normalizedTree']==NT and q['helper']==NH and q['helperTree']==NHT
own={f'crates/tria-render/tests/r93_displacement_{k}'for k in ('api.rs','legacy.rs','desired.rs','support/mod.rs')}
cross={'crates/tria-geometry/tests/r93_pcd_organized.rs','crates/tria-geometry/tests/r93_pcd_organized_support/mod.rs'}
assert set(f)==own and set(x)==cross and len(a)==len(h)==359 and len(c)==365
assert all(closure(k)==list(a)for k in (BASE,CAND,N,NH))and closure(CAN)==closure(head)==list(c)and set(c)==set(a)|own|cross and all(c[n]==v for n,v in a.items())
repair='crates/tria-render/tests/r92_ibl_occlusion_support/mod.rs';assert {n for n in a if a[n]!=h[n]}=={repair}
pre=git('show',N+':'+repair);post=git('show',BASE+':'+repair)
old=b'        for i in 0..3 {\n            env.sh9.sh_coefficients[0][i] = (l00(c)[i] * multi(a, albedo(c)[i])) as f32;\n        }\n'
new=b'        for (i, coefficient) in env.sh9.sh_coefficients[0].iter_mut().enumerate() {\n            *coefficient = (l00(c)[i] * multi(a, albedo(c)[i])) as f32;\n        }\n'
assert q['soleSourceRepair']=={'path':repair,'before':pair(pre),'after':pair(post),'literalInverse':True} and pre.count(old)==post.count(new)==1 and pre.replace(old,new)==post and post.replace(new,old)==pre
changes=dict((n,s)for s,n in (v.split('\t')for v in git('diff','--name-status','--no-renames',BASE,CAN).decode().splitlines()))
assert all(changes.get(n)=='A'for n in own|cross)
for n,v in a.items():
 assert all(H(git('show',k+':'+n))==v for k in (BASE,CAND,CAN)) and all(H(git('show',k+':'+n))==h[n]for k in (N,NH)),n
for n,v in c.items():
 p=R/n;b=p.read_bytes();assert p.is_file()and not p.is_symlink()and p.resolve()==p and H(b)==v and b==git('show',CAN+':'+n)==git('show',head+':'+n)
 assert blob(b)==git('rev-parse',CAN+':'+n).decode().strip()
for n,v in {**f,**x}.items():
 b=git('show',CAN+':'+n);assert {'bytes':len(b),'sha256':H(b),'gitBlob':blob(b)}==v and c[n]==v['sha256']
print(json.dumps({'schema':'tria-r93-displacement-old-source-v1','base':{'commit':BASE,'tree':BT},'canonical':{'commit':CAN,'tree':CT},'helper':{'commit':head,'tree':ht},'baseRows':359,'canonicalRows':365,'ownFixtureRows':4,'crossOwnerRows':2,'crossOwnerSource':x,'baseSource':pair(ab),'historicalSource':pair(hb),'canonicalSource':pair(cb),'fixturePins':pair(fb),'crossOwnerPins':pair(xb),'retainedR92Normalized':{'commit':N,'tree':NT},'retainedR92CorrectedHelper':{'commit':NH,'tree':NHT},'allCurrentGitAndDiskExact':True,'priorSourceOnlyIteratorRepair':True},sort_keys=True,indent=2))
