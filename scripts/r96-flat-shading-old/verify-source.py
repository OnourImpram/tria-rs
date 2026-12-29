"""Complete current and original accepted focused native source closure."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r96-flat-shading-old'
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(c):
 b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
 return {'commit':c,'tree':h[0][5:].decode(),'parents':[x[7:].decode()for x in h if x.startswith(b'parent ')]}
def focus(c):
 return sorted(n for n in git('ls-tree','-rz','--name-only',c).decode().rstrip('\0').split('\0')if n.startswith(tuple('crates/tria-'+v+'/'for v in ('render','math','geometry','camera','scene')))or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
def manifest(n):
 b=(P/n).read_bytes();d={}
 assert b.endswith(b'\n')
 for row in b.decode().splitlines():
  h,n=row.split('  ',1);assert len(h)==64 and all(x in'0123456789abcdef'for x in h) and n not in d and n==pathlib.PurePosixPath(n).as_posix() and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=h
 assert list(d)==sorted(d)
 return b,d
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
BASE='d7da43f150bd43a88bb3b0325ce34152840814c6';CAND='7e6af450d0ca9b3cb2981cd956347fc719072e8a';PREV='0731e1a952ef822f22d5fb06f9b22034133d00d1'
N='bfae96e64d42de842e57aca5f409b1b2f1ca1697';NH='a86d457707efead56cd057b21d0b69aea4713b07';PF='ec0b4e36683425f7389351e8a9380bb0fb081468'
chain=[ident(c)for c in (BASE,CAND,N,NH)]
assert chain[0]['parents']==[PREV,CAND] and chain[1]['parents']==[N] and chain[2]['parents']==[PF] and chain[3]['parents']==[N] and chain[0]['tree']==chain[1]['tree']
bb=(P/'bound-pins.json').read_bytes();bound=strict(bb);assert bound['schema']=='tria-r96-flat-shading-old-bound-pins-v1' and bound['acceptedMain']==chain[0] and bound['mainAdmission']['accepted'] is True and bound['mainAdmission']['commit']==BASE and bound['mainAdmission']['tree']==chain[0]['tree'] and isinstance(bound['mainAdmission']['evidence'],dict) and bound['mainAdmission']['evidence']
can=bound['canonical']['commit'];assert ident(can)==bound['canonical'] and bound['canonical']['parents']==[BASE]
head=git('rev-parse','HEAD').decode().strip();ht=ident(head)
assert head==os.environ['GITHUB_SHA'] and ht['parents']==[can] and not git('status','--porcelain','--untracked-files=all')
ab,a=manifest('base-source.sha256');cb,c=manifest('source.sha256')
fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes();pr=(P/'prior-r95.json').read_bytes()
assert pin(ab)==bound['baseSource'] and pin(cb)==bound['canonicalSource'] and pin(fb)==bound['fixturePins'] and pin(xb)==bound['crossOwnerPins'] and pin(pr)==bound['prior']
q,f,x=map(strict,(pr,fb,xb))
assert q['sourceChain']==chain and q['actualMainPendingAcceptance']==chain[0] and q['focusedSource']==pin(ab)=={'bytes':43257,'sha256':'40ca15b3c1d8e897d34657c347b296df7d4e3c3711f8ffcccdb616cff2bc1ee8'}
own={f'crates/tria-render/tests/r96_flat_shading_{k}'for k in ('api.rs','legacy.rs','desired.rs','support/mod.rs')}
cross={'crates/tria-geometry/tests/r96_vtk_import.rs','crates/tria-geometry/tests/r96_vtk_import_controls.rs','crates/tria-geometry/tests/r96_vtk_import_support/mod.rs'}
assert set(f)==own and set(x)==cross and len(a)==383 and len(c)==390
assert all(focus(k['commit'])==list(a)for k in chain)and focus(can)==focus(head)==list(c)and set(c)==set(a)|own|cross and all(c[n]==v for n,v in a.items())
changes=dict((n,s)for s,n in(v.split('\t')for v in git('diff','--name-status','--no-renames',BASE,can).decode().splitlines()))
assert all(changes.get(n)=='A'for n in own|cross) and set(changes)&set(c)==own|cross
for n,v in a.items():
 assert all(H(git('show',k['commit']+':'+n))==v for k in chain) and H(git('show',can+':'+n))==v,n
for n,v in c.items():
 p=R/n;b=p.read_bytes();assert p.is_file()and not p.is_symlink()and p.resolve()==p and H(b)==v and b==git('show',can+':'+n)==git('show',head+':'+n)
 assert blob(b)==git('rev-parse',can+':'+n).decode().strip()
for n,v in {**f,**x}.items():
 b=git('show',can+':'+n);assert {'bytes':len(b),'sha256':H(b),'gitBlob':blob(b)}==v and c[n]==v['sha256']
print(json.dumps({'schema':'tria-r96-flat-shading-old-source-v1','base':chain[0],'canonical':bound['canonical'],'helper':ht,'baseRows':383,'canonicalRows':390,'ownFixtureRows':4,'crossOwnerRows':3,'crossOwnerSource':x,'baseSource':pin(ab),'canonicalSource':pin(cb),'fixturePins':pin(fb),'crossOwnerPins':pin(xb),'boundPins':pin(bb),'priorR95FourTreesLiteral':True,'allCurrentGitAndDiskExact':True},sort_keys=True,indent=2))
