#!/usr/bin/env python3
"""Exact V1 scoped old origin, V2 fixture sibling and current corrected source closure."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r92-ibl-occlusion-corrected'
BASE='c7e8fea3f25f7da723e5d6bace0705e51477e938';BT='c183a6b1cc7fc305577f00715cd0dd7b9eea922c'
V1='6fa18a528349902be0112bae40bcda8cfa517d0a';V1T='5efb9162115d33554ab0dbb077ab8cc842a6c008'
V1H='b464b6826b63b1f19c767d162246a8854de896ed';V1HT='5b6674a83b6d40a07000afb5c79204f9d4d8a54d'
CAN='d6c2759fecc70320cc7bdc379a10a1a08e05f797';CT='0b739c16001e50cd5afcc187ed6bfce886ecacb8'
PRE='036feecfc4a1b3cf7fd43d2291bbb44d9c8d7389';PT='b0391d3e93968875385edafc25b37316f1fcfc0b';NORM='89e33ade523c23ad17bd229116fc4e3b187abe44';NT='d1301d8f498b53ce85dc319356cc100c7bd6440e'
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(c,t,parents):
 b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==b'tree '+t.encode()and [x[7:].decode()for x in h if x.startswith(b'parent ')]==parents
def focus(ref):
 return sorted(n for n in git('ls-tree','-rz','--name-only',ref).decode().rstrip('\0').split('\0')if n.startswith(tuple('crates/tria-'+x+'/'for x in ('render','math','geometry','camera','scene')))or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
def manifest(name):
 b=(P/name).read_bytes();d={}
 assert b.endswith(b'\n')
 for row in b.decode().splitlines():
  h,n=row.split('  ',1)
  assert len(h)==64 and all(x in '0123456789abcdef'for x in h)and n not in d and n==pathlib.PurePosixPath(n).as_posix()and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=h
 assert list(d)==sorted(d)
 return b,d
def snap(ref,rows):
 assert focus(ref)==list(rows)
 for n,h in rows.items():assert H(git('show',ref+':'+n))==h
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=all')
ident(BASE,BT,['eee52470ff5aa435c6b93271e918ae0a86987125','7dfe9a0bd74b144a79edbb3879b4bf93457d2342']);ident(V1,V1T,[BASE]);ident(V1H,V1HT,[V1]);ident(CAN,CT,[BASE]);ident(PRE,PT,[CAN]);ident(NORM,NT,[PRE]);ident(head,ht,[NORM])
ab,a=manifest('base-source.sha256');cb,c=manifest('canonical-source.sha256');pb,p=manifest('preformat-source.sha256');nb,n=manifest('normalized-source.sha256')
assert pair(ab)=={'bytes':39469,'sha256':'90bab6293f82330a75f75b49c3f44fde8fbf0c5637a658be7ecb30757f738254'} and pair(cb)=={'bytes':40323,'sha256':'0b2d26a9e91e6a9d72af7411161ff0b90350e9a37786195c481981c3090711e7'}
assert pair(pb)=={'bytes':40429,'sha256':'692e0cfab6c75d8428e52b8c4fbe6c11fa1c6dbcd89ba9e8e1ec018c1014fedc'} and pair(nb)=={'bytes':40429,'sha256':'73446cd5688b266db9c8b0f8eb3f6c640908ddc46deb9c530765d444e068350d'}
assert len(a)==351 and len(c)==358 and len(p)==len(n) and set(p)==set(n)
for ref,rows in [(BASE,a),(CAN,c),(PRE,p),(NORM,n),(head,n)]:snap(ref,rows)
assert all(c[k]==v for k,v in a.items())
changed_scope={'crates/tria-geometry/tests/r92_stl_magics_export_controls.rs'}
assert focus(V1)==focus(V1H)==list(c)
assert {k for k in c if H(git('show',V1+':'+k))!=c[k]}==changed_scope
assert all(git('show',V1+':'+k)==git('show',V1H+':'+k)for k in c)
assert H(git('show',V1+':'+next(iter(changed_scope))))=='347af685c2ebea931ff4e8e0a92ab206451ce8764f8e3549f14f85f2c4c9ce89'and c[next(iter(changed_scope))]=='3c3e0c45aedc62f8a6cc52a05faac6fb36345b06424811acd45b02bf2b7d1f51'
delta=(P/'preformat-changes.json').read_bytes();assert pair(delta)=={'bytes':744,'sha256':'4441894f6a184b0ce558e2f3fed4b3651cb3cd4f51e28855f33e9c0dfff160f3'}
changes=json.loads(delta);assert set(c)<=set(p)and {k:h for k,h in p.items()if c.get(k)!=h}==changes
# Own exact unformatted product source from the reviewed isolated patch.
own={'crates/tria-render/src/ibl.rs':'6e703a67190edc84ad46b4ee586d9925607984ce03649eba3e1adda6b14c2624','crates/tria-render/src/ibl_occlusion.rs':'eca677255a6657c813eb350c8076a0780b42a3ed357f4c50d5c6446a190e15c4','crates/tria-render/src/lib.rs':'1be983447d08fc918433de0390a6e1690bd394125d9500c128ce4f5fba69c557','crates/tria-render/src/raster.rs':'06a58f1e36664d5e13ab05f07d11ac4b91c0b31f55120f46c174e9a6212595ba'}
assert all(changes[k]==h for k,h in own.items())
fixtures={k for k in c if k.startswith('crates/tria-render/tests/r92_ibl_occlusion') or k.startswith('crates/tria-render/tests/r91_diffuse_roughness')}
assert len(fixtures)==8 and all(p[k]==c[k] for k in fixtures)
fo=(P/'formatter-origin.json').read_bytes();assert pair(fo)=={'bytes':19212,'sha256':'eb78b434ef434a7d60499eae37433f3a0c681345137429554b5895cb9f5936ad'}
f=json.loads(fo);assert f['schema']=='tria-r92-cpu-ibl-occlusion-corrected-formatter-origin-v1'and f['preformat']=={'commit':PRE,'tree':PT}and f['normalized']=={'commit':NORM,'tree':NT}and f['actualFormatterConclusion']=='success'and f['allActualFormatterRowsExact']is True
assert {k for k in p if p[k]!=n[k]}==set(f['focusedChangedRows'])
for k,v in f['focusedChangedRows'].items():
 assert v['before']==pair(git('show',PRE+':'+k)) and v['after']==pair(git('show',NORM+':'+k))
for k,h in n.items():
 fp=R/k;b=fp.read_bytes();assert fp.is_file()and not fp.is_symlink()and fp.resolve()==fp and H(b)==h and b==git('show',NORM+':'+k)==git('show',head+':'+k)
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==git('rev-parse',NORM+':'+k).decode().strip()
prior=(P/'prior-r91.json').read_bytes();assert pair(prior)=={'bytes':339658,'sha256':'2f52d08ba6429e09414f0cefea5141174d6ceab28865b9c3b60199417effe058'}
q=json.loads(prior);assert all(a[k]==h for k,h in q['source'].items())
old=(P/'prior-r92-old.json').read_bytes();assert pair(old)=={'bytes':118927,'sha256':'e07ad7132f76d79182431d83e4a9774eaf6f9ac686ba0c1c69014fc9066a8daa'}
print(json.dumps({'schema':'tria-r92-cpu-ibl-occlusion-corrected-source-v1','base':{'commit':BASE,'tree':BT},'canonical':{'commit':CAN,'tree':CT},'preformat':{'commit':PRE,'tree':PT},'normalized':{'commit':NORM,'tree':NT},'helper':{'commit':head,'tree':ht},'baseRows':351,'canonicalRows':358,'preformatRows':len(p),'normalizedRows':len(n),'baseSource':pair(ab),'canonicalSource':pair(cb),'preformatSource':pair(pb),'normalizedSource':pair(nb),'preformatChanges':pair(delta),'formatterOrigin':pair(fo),'priorV1OldHelper':{'commit':V1H,'tree':V1HT},'priorV1CpuSelectedSourceLiteral':True,'priorV2IndependentApplicability':{'bytes':44749,'sha256':'f282e32a6a42e9d04a88361325302eaf69b2e0246244e12e63758bb6d3d46daa'},'allCurrentGitAndDiskExact':True},sort_keys=True,indent=2))
