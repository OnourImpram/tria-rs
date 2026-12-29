#!/usr/bin/env python3
"""Exact accepted R90 source and immutable own four-addition plus one explicit cross-owner PLY R91 old projection."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r91-diffuse-roughness-old'
BASE='eee52470ff5aa435c6b93271e918ae0a86987125';BT='81e16a1d91f1b251d0292625295209d85ab0b5db'
CAN='dee476c85ab76c98053fdf0529093257949a8a63';CT='e01d3a1850afb16f3da15b0e9f7fc6e1f38e4361'
R90='76c710779c18ab2c6422e6368e3d9e380597da2f';R90T='01f1acd021a6e6d751300c27456b980d553e7eff';PREV='3701e887bccf1c54a2c3b54ec864ef1f61241652';CAND='8b219d538de098965c47531c257fe683dde733d5';PREFMT='3771b95bcc51efad4c6a88eab2d06ba42fd2c7b2';V2='b921fd80078fe1f8eb82c0196ef716a29b90aa92';V2T='443f71d2e42a141b226c91870d873a9508d6c25c'
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def identity(c,t,parents=None):
 b=git('cat-file','commit',c);head=b.split(b'\n\n',1)[0].decode().splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and head[0]=='tree '+t
 if parents is not None:assert [x[7:]for x in head if x.startswith('parent ')]==parents
def closure(ref):
 ns=git('ls-tree','-r','-z','--name-only',ref).decode().strip('\0').split('\0')
 prefixes=tuple('crates/tria-'+n+'/'for n in ('render','math','geometry','camera','scene'))
 return sorted(n for n in ns if n.startswith(prefixes)or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
def manifest(name):
 b=(P/name).read_bytes();d={}
 assert b.endswith(b'\n')
 for row in b.decode().splitlines():
  h,n=row.split('  ',1)
  assert len(h)==64 and all(x in '0123456789abcdef'for x in h) and n not in d and n==pathlib.PurePosixPath(n).as_posix() and not n.startswith('/') and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=h
 assert list(d)==sorted(d)
 return b,d
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA']
identity(BASE,BT,[PREV,CAND]);identity(CAND,BT,[PREV]);identity(CAN,CT,[BASE]);identity(head,ht,[CAN]);identity(R90,R90T,[PREFMT]);identity(V2,V2T,[R90])
assert not git('status','--porcelain','--untracked-files=all')
ab,a=manifest('base-source.sha256');cb,c=manifest('source.sha256')
assert pair(ab)=={"bytes":38747,"sha256":"2cfe8c4ce2b04e81666132973c80362c4c8841d2b9b967d58aedacd6326013fa"} and pair(cb)=={"bytes":39359,"sha256":"df8eab1bc872a7a4fb836a947fccda36d9eb73265ca35d13f580d3b97df8f9b0"}
new={"crates/tria-render/tests/r91_diffuse_roughness_api.rs":"2336f2c2fa2cf57ad1ad2e2c4aedf51adacb71acf2183b7882a80f4321e4bac9","crates/tria-render/tests/r91_diffuse_roughness_desired.rs":"0cc091776f1b41acfef4a75c1d00f8d064d9b9ab5ffd31e3e75b555582468c7f","crates/tria-render/tests/r91_diffuse_roughness_legacy.rs":"10a2a78c3bc987d40836c0dd1f4318d0bc06fae7ad94150a37ffb8781e7c08c7","crates/tria-render/tests/r91_diffuse_roughness_support/mod.rs":"17342085806a532f3a13474458d29e6a19024016965cba6c864d8e6db76468ac"}
cross={'crates/tria-geometry/tests/r91_ply_connectivity.rs':'07493fc655edec0e5be2d9b445c573148307d3b92a359ec44a8a23e1320fde8d'}
assert len(a)==345 and len(c)==350 and closure(BASE)==closure(CAND)==closure(R90)==closure(V2)==list(a) and closure(CAN)==closure(head)==list(c)
assert set(new).isdisjoint(cross) and set(c)-set(a)==set(new)|set(cross) and all(c[n]==d for n,d in (new|cross).items()) and all(c[n]==d for n,d in a.items())
for n,d in c.items():
 p=R/n;b=p.read_bytes()
 assert p.is_file()and not p.is_symlink()and p.resolve()==p and H(b)==d and b==git('show',CAN+':'+n)==git('show',head+':'+n)
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==git('rev-parse',CAN+':'+n).decode().strip()
 if n in a:assert b==git('show',BASE+':'+n)==git('show',CAND+':'+n)==git('show',R90+':'+n)==git('show',V2+':'+n)
 if n in cross:assert git('rev-parse',CAN+':'+n).decode().strip()=='8f06e7d2b641ce878a4f5cd7dcf6aa3296d4d9be'
prior=(P/'prior-r90.json').read_bytes()
assert pair(prior)=={"bytes":310197,"sha256":"cbb4e01021661f6d474af8abddb8511c539fe1ac9f81bea74dde1140eb670806"}
q=json.loads(prior)
assert q['normalized']==R90 and q['normalizedTree']==R90T and len(q['source'])==4 and all(a[n]==h for n,h in q['source'].items())
print(json.dumps({'schema':'tria-r91-diffuse-roughness-old-source-v1','base':{'commit':BASE,'tree':BT},'canonical':{'commit':CAN,'tree':CT},'helper':{'commit':head,'tree':ht},'baseRows':345,'canonicalRows':350,'fixtureRows':4,'crossOwnerRows':1,'crossOwnerSource':cross,'baseSource':pair(ab),'canonicalSource':pair(cb),'retainedR90Normalized':{'commit':R90,'tree':R90T},'allCurrentGitAndDiskExact':True,'priorSourceAllLiteral':True},sort_keys=True,indent=2))
