"""Complete current and original accepted focused native source closure."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r95-view-depth-fog-old'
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
BASE='0731e1a952ef822f22d5fb06f9b22034133d00d1';CAND='91f0577899ab085e36129fde8802df24066a8734';PREV='3b525c95b7b272b73f0997abf4ec4d05ad6b2012'
N='e00163c1a66841b53da345f77080dd4bcaa7f4b2';NH='8df185ea4204d18843762394486e2ca5784a3dd4';I='9fb36aa71b0a03410a38946e3b7bee393108e24b';V2='aa3764b2e4edfe97101aaeddc032ad12443b7c0e';H2='a36d56fc0d3b0528568466151aa1d4c3f919e119'
chain=[ident(c) for c in (BASE,CAND,N,NH,I,V2,H2)]
assert chain[0]['parents']==[PREV,CAND] and chain[1]['parents']==[V2] and chain[3]['parents']==[N] and chain[4]['parents']==[N] and chain[5]['parents']==[I] and chain[6]['parents']==[V2]
bb=(P/'bound-pins.json').read_bytes();bound=strict(bb);assert bound['schema']=='tria-r95-view-depth-fog-old-bound-pins-v1' and bound['acceptedMain']==chain[0] and bound['mainAdmission']['accepted'] is True
can=bound['canonical']['commit'];assert ident(can)==bound['canonical'] and bound['canonical']['parents']==[BASE]
head=git('rev-parse','HEAD').decode().strip();ht=ident(head)
assert head==os.environ['GITHUB_SHA'] and ht['parents']==[can] and not git('status','--porcelain','--untracked-files=all')
ab,a=manifest('base-source.sha256');cb,c=manifest('source.sha256')
fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes();pr=(P/'prior-r94.json').read_bytes()
assert pin(ab)==bound['baseSource'] and pin(cb)==bound['canonicalSource'] and pin(fb)==bound['fixturePins'] and pin(xb)==bound['crossOwnerPins'] and pin(pr)==bound['prior']
q,f,x=map(strict,(pr,fb,xb))
assert q['sourceChain']==chain and q['actualMainPendingAcceptance']==chain[0] and q['focusedSource']==pin(ab)=={'bytes':42215,'sha256':'6e5ca02807221d766332c2393b276c67356f3240dc9f93c32a2117f94c425d68'}
own={f'crates/tria-render/tests/r95_view_depth_fog_{k}'for k in ('api.rs','legacy.rs','desired.rs','support/mod.rs')}
cross={'crates/tria-geometry/tests/r95_xyz_import.rs','crates/tria-geometry/tests/r95_xyz_import_controls.rs','crates/tria-geometry/tests/r95_xyz_import_support/mod.rs'}
assert set(f)==own and set(x)==cross and len(a)==374 and len(c)==381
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
print(json.dumps({'schema':'tria-r95-view-depth-fog-old-source-v1','base':chain[0],'canonical':bound['canonical'],'helper':ht,'baseRows':374,'canonicalRows':381,'ownFixtureRows':4,'crossOwnerRows':3,'crossOwnerSource':x,'baseSource':pin(ab),'canonicalSource':pin(cb),'fixturePins':pin(fb),'crossOwnerPins':pin(xb),'boundPins':pin(bb),'priorR94SevenTreesLiteral':True,'allCurrentGitAndDiskExact':True},sort_keys=True,indent=2))
