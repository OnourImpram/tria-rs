#!/usr/bin/env python3
"""R90 exact corrected scope: accepted old, immutable test-only canonical, product, actual normalized and one helper parent."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd();P=R/'scripts/r90-screen-absorption-corrected'
BASE='3701e887bccf1c54a2c3b54ec864ef1f61241652';BT='9ee55b6c62f4e7297ba75f91ece551bf264d0e8d'
CANON='5337bb2ba821b8ea66cd0ee1fd8272f80459ac28';CT='73d5fac380054c2809fd7327fca0712e61f3ec82'
PRE='3771b95bcc51efad4c6a88eab2d06ba42fd2c7b2';PT='a7d761950d21e3b604ad7e98f4910a6a811cb217'
NORM='76c710779c18ab2c6422e6368e3d9e380597da2f';NT='01f1acd021a6e6d751300c27456b980d553e7eff'
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def ident(c,t,parents=None):
 b=git('cat-file','commit',c);ls=b.split(b'\n\n',1)[0].decode().splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and ls[0]=='tree '+t
 if parents is not None:assert [x[7:]for x in ls if x.startswith('parent ')]==parents
def closure(ref):
 names=git('ls-tree','-r','-z','--name-only',ref).decode().strip('\0').split('\0')
 prefixes=tuple('crates/tria-'+n+'/'for n in ('render','math','geometry','camera','scene'))
 return sorted(n for n in names if n.startswith(prefixes) or n.endswith('/Cargo.toml') or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'} or n.startswith('.cargo/'))
def manifest(name):
 b=(P/name).read_bytes();d={}
 for row in b.decode().splitlines():
  digest,n=row.split('  ',1);assert len(digest)==64 and all(x in '0123456789abcdef'for x in digest) and n not in d and n==pathlib.PurePosixPath(n).as_posix() and not n.startswith('/') and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=digest
 assert list(d)==sorted(d) and b.endswith(b'\n');return b,d
def raw(ref,n):return git('show',ref+':'+n)
def strict(b):
 def rows(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=rows,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def diff(a,b):
 result={}
 for line in git('diff','--name-status','--no-renames',a,b).decode().splitlines():
  s,n=line.split('\t');assert s in ('A','M') and n not in result;result[n]=s
 return result
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines();assert head==os.environ['GITHUB_SHA']
ident(BASE,BT);ident(CANON,CT,[BASE]);ident(PRE,PT,[CANON]);ident(NORM,NT,[PRE]);ident(head,ht,[NORM])
assert not git('status','--porcelain','--untracked-files=all')
ab,a=manifest('accepted-r89-source.sha256');cb,c=manifest('canonical-old-source.sha256');nb,norm=manifest('source.sha256')
assert pair(ab)=={"bytes":38252,"sha256":"d901350e13825ea052941e4c43d78fe3ef8130f7ae1c29f248df5e14cea5bf42"}
assert pair(cb)=={"bytes":38747,"sha256":"724e28b465689f23cb7a9b2f280c5ccad4742eb8118d763ffc97c510e5f72e0c"}
assert H(nb)=='2cfe8c4ce2b04e81666132973c80362c4c8841d2b9b967d58aedacd6326013fa'
pre_paths={'crates/tria-render/src/lib.rs','crates/tria-render/src/raster.rs','crates/tria-render/src/refraction.rs','crates/tria-math/src/curve.rs'}
expected_new={f'crates/tria-render/tests/r90_screen_absorption_{n}'for n in ('api.rs','legacy.rs','desired.rs','support/mod.rs')}
assert len(a)==341 and len(c)==len(norm)==345 and closure(BASE)==list(a) and closure(CANON)==closure(PRE)==closure(NORM)==closure(head)==list(c)==list(norm)
assert set(c)-set(a)==expected_new and all(c[k]==v for k,v in a.items())
for n,d in c.items():
 old=raw(CANON,n);assert H(old)==d
 if n in a:assert old==raw(BASE,n)
 if n not in pre_paths:assert old==raw(PRE,n),n
 else:assert old!=raw(PRE,n),n
 p=R/n;b=p.read_bytes()
 assert p.is_file()and not p.is_symlink()and p.resolve()==p and H(b)==norm[n] and b==raw(NORM,n)==raw(head,n)
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==git('rev-parse',NORM+':'+n).decode().strip()
assert H(raw(PRE,'crates/tria-render/src/raster.rs'))=='ddc3e00e5813b6086b19ce9204e9b11d17def6b9fb93ff132016a06e6d17d585'
assert H(raw(PRE,'crates/tria-render/src/refraction.rs'))=='997362dbe6370346a2cefd4f4f3379b8af80ba7f2c6fb7459ec93ac22e433e97'
assert H(raw(PRE,'crates/tria-render/src/lib.rs'))=='7df0c7b0e7e1bad0cab0fd2d33ca400e3b1502042990646ab2292b86d8d43bf8'
docs='docs/CPU_SCREEN_REFRACTION.md';assert H(raw(PRE,docs))=='78ef42b2da3dbe8d12d1c277e0b5bae36d7a4791b17f13d0ce5327d11334941a' and raw(PRE,docs)==raw(NORM,docs)==raw(head,docs)==(R/docs).read_bytes()
assert a['crates/tria-render/tests/r54_screen_refraction.rs']==c['crates/tria-render/tests/r54_screen_refraction.rs']==norm['crates/tria-render/tests/r54_screen_refraction.rs']=='61bae662279d2669e3b159c97d7a883a761f1cb0e48df37730e9cc5c5112f8e3'
fraw=(P/'formatter-origin.json').read_bytes();assert H(fraw)=='0fc71ab0cd9037e5ecd752139775d3e5a3e723fe38784595bc564f79d5aa7b96'
f=strict(fraw);assert f['schema']=='tria-r90-cpu-actual-format-origin-v1' and f['preformat']=={'commit':PRE,'tree':PT} and f['normalized']=={'commit':NORM,'tree':NT}
assert f['actualConclusion']=='success' and f['run']>0 and f['job']>0 and f['artifact']>0 and f['formatAndCheckAllExitZero'] is True
rows=f['rows'];assert len(rows)==f['scopeRows'] and len([n for n,r in rows.items()if r['changed']])==f['changedRows']
assert diff(PRE,NORM)=={n:'M'for n,r in rows.items()if r['changed']}
for n,r in rows.items():
 assert n.endswith('.rs') and pair(raw(PRE,n))==r['before'] and pair(raw(NORM,n))==r['after'] and r['changed']==(r['before']!=r['after'])
 if n in expected_new:assert raw(PRE,n)==raw(CANON,n)
assert pre_paths <= set(rows) and expected_new <=set(rows)
print(json.dumps({'schema':'tria-r90-screen-absorption-corrected-source-v1','base':{'commit':BASE,'tree':BT},'canonical':{'commit':CANON,'tree':CT},'preformat':{'commit':PRE,'tree':PT},'normalized':{'commit':NORM,'tree':NT},'helper':{'commit':head,'tree':ht},'baseSource':pair(ab),'canonicalSource':pair(cb),'normalizedSource':pair(nb),'formatterOrigin':pair(fraw),'baseRows':len(a),'canonicalRows':len(c),'normalizedRows':len(norm),'fixtureRows':len(expected_new),'allCurrentGitAndDiskExact':True,'priorSourceAllLiteral':True},sort_keys=True,indent=2))
