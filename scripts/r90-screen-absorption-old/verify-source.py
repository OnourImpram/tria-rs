#!/usr/bin/env python3
"""R90 old proof source: exact accepted base + four additions, one helper parent."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd();P=R/'scripts/r90-screen-absorption-old'
BASE='3701e887bccf1c54a2c3b54ec864ef1f61241652';BT='9ee55b6c62f4e7297ba75f91ece551bf264d0e8d'
CANON='5337bb2ba821b8ea66cd0ee1fd8272f80459ac28';CT='73d5fac380054c2809fd7327fca0712e61f3ec82'
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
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
ab,a=manifest('accepted-r89-source.sha256');cb,c=manifest('source.sha256')
assert pair(ab)=={"bytes":38252,"sha256":"d901350e13825ea052941e4c43d78fe3ef8130f7ae1c29f248df5e14cea5bf42"}
assert pair(cb)=={"bytes":38747,"sha256":"724e28b465689f23cb7a9b2f280c5ccad4742eb8118d763ffc97c510e5f72e0c"}
prefix='crates/tria-render/tests/'
new={prefix+n:d for n,d in {
 'r90_screen_absorption_api.rs':'b856fb22b952c41b63be5d3a02bdca52190f5fd051f36cbf42798216b0dea66a',
 'r90_screen_absorption_legacy.rs':'e0cd36a47fd14366ff1b8dfc73c2944a38e8267941a52d87c32482ac8e464afb',
 'r90_screen_absorption_desired.rs':'3ad95624064a32adab474e4e9869cd9d2c6b68f434c7cf27d0f61e1d677d0a52',
 'r90_screen_absorption_support/mod.rs':'7c0a9dadaeccfa259c6ef9559fc6fb0240805bc6ad276c6797d43fb9a4a907f5'}.items()}
assert len(a)==341 and len(c)==345 and closure(BASE)==list(a) and closure(CANON)==closure(head)==list(c)
assert set(c)-set(a)==set(new) and all(c[n]==v for n,v in new.items()) and all(c[n]==v for n,v in a.items())
assert a[prefix+'r54_screen_refraction.rs']=='61bae662279d2669e3b159c97d7a883a761f1cb0e48df37730e9cc5c5112f8e3'
for n,d in c.items():
 p=R/n;b=p.read_bytes()
 assert p.is_file() and not p.is_symlink() and p.resolve()==p and H(b)==d and b==git('show',CANON+':'+n)==git('show',head+':'+n)
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==git('rev-parse',CANON+':'+n).decode().strip()
 if n in a:assert b==git('show',BASE+':'+n)
print(json.dumps({'schema':'tria-r90-screen-absorption-old-source-v1','base':{'commit':BASE,'tree':BT},'canonical':{'commit':CANON,'tree':CT},'helper':{'commit':head,'tree':ht},'baseSource':pair(ab),'canonicalSource':pair(cb),'baseRows':len(a),'canonicalRows':len(c),'fixtureRows':4,'allCurrentGitAndDiskExact':True,'priorSourceAllLiteral':True},sort_keys=True,indent=2))
