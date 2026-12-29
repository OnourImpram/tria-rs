#!/usr/bin/env python3
"""Exact accepted R90 source and exact R91 corrected lineage and complete focused source projection."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r91-diffuse-roughness-corrected'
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
PRODUCT='a5901c41ca44644df596aa4f90c440eb9e766b1a';PT='7123f3254fcf1cea20ce711161fbf3f1a0985809'
NORM='0fcb0f198f3a6fd2eff02341a44e7ed19f1e5ebb';NT='7d0d16e693e654b9d43104a35dd1425d287dbabe'
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA']
identity(BASE,BT,[PREV,CAND]);identity(CAND,BT,[PREV]);identity(CAN,CT,[BASE]);identity(PRODUCT,PT,[CAN]);identity(NORM,NT,[PRODUCT]);identity(head,ht,[NORM]);identity(R90,R90T,[PREFMT]);identity(V2,V2T,[R90])
assert not git('status','--porcelain','--untracked-files=all')
ab,a=manifest('base-source.sha256');cb,c=manifest('source.sha256');pb,p=manifest('preformat-source.sha256');nb,n=manifest('normalized-source.sha256')
assert pair(ab)=={"bytes":38747,"sha256":"2cfe8c4ce2b04e81666132973c80362c4c8841d2b9b967d58aedacd6326013fa"} and pair(cb)=={"bytes":39359,"sha256":"df8eab1bc872a7a4fb836a947fccda36d9eb73265ca35d13f580d3b97df8f9b0"}
assert pair(pb)=={"bytes":39469,"sha256":"fe821cfc45735ae9061f7385584d0d9e4cf8af4bcc6fc2fe3a57f2a657b3af5b"}and pair(nb)=={"bytes":39469,"sha256":"90bab6293f82330a75f75b49c3f44fde8fbf0c5637a658be7ecb30757f738254"}
own={f'crates/tria-render/tests/r91_diffuse_roughness_{k}'for k in ('api.rs','legacy.rs','desired.rs','support/mod.rs')}
cross={'crates/tria-geometry/tests/r91_ply_connectivity.rs':'07493fc655edec0e5be2d9b445c573148307d3b92a359ec44a8a23e1320fde8d'}
changes={"crates/tria-geometry/src/formats.rs":"1a20264916cb51734870a1dd3a6a6fcc351aa39a1279dd19b0700ccb7dbb6037","crates/tria-math/src/mat4.rs":"a4d05d4cb1ceb93b3d23eccae46d8b2037806150ddf62d34e621828a7299bec6","crates/tria-render/src/diffuse_roughness.rs":"b83d5478c1d8e83f911d3a9aa1bb647eabac5ea3153c788deacc87ba9456bdf9","crates/tria-render/src/lib.rs":"5afecdc7924c5e916c1d2307b69bebfff155b65a6e8a9e9abf742d665595b2bb","crates/tria-render/src/raster.rs":"268e30da5f31f7128fb076fa37eeabfda2f468bcf05655f68522a2f5ae475503"}
assert len(a)==345 and len(c)==350 and len(p)==len(n)==351 and closure(BASE)==closure(CAND)==closure(R90)==closure(V2)==list(a) and closure(CAN)==list(c) and closure(PRODUCT)==list(p) and closure(NORM)==closure(head)==list(n)
assert set(c)-set(a)==own|set(cross) and all(c[k]==h for k,h in a.items())and all(c[k]==h for k,h in cross.items())
assert set(c)<=set(p) and {k:h for k,h in p.items()if c.get(k)!=h}==changes and set(p)==set(n)
fo=(P/'formatter-origin.json').read_bytes();assert pair(fo)=={"bytes":14940,"sha256":"0c4d06c62c93938ca19687546a487cb5c483b0a47099fd576da4c268c3e2e41d"}
f=json.loads(fo)
assert f['schema']=='tria-r91-cpu-diffuse-roughness-corrected-formatter-origin-v1' and f['preformat']=={'commit':PRODUCT,'tree':PT} and f['normalized']=={'commit':NORM,'tree':NT}and f['actualFormatterConclusion']=='success' and f['allActualFormatterRowsExact'] is True
changed={k for k in p if p[k]!=n[k]};assert changed==set(f['focusedChangedRows'])
for k,v in f['focusedChangedRows'].items():assert v['before']['sha256']==p[k] and v['after']['sha256']==n[k] and v['before']['bytes']==len(git('show',PRODUCT+':'+k))and v['after']['bytes']==len(git('show',NORM+':'+k))
for k,h in a.items():
 assert all(H(git('show',v+':'+k))==h for v in (BASE,CAND,R90,V2))
for k,h in c.items():assert H(git('show',CAN+':'+k))==h
for k,h in p.items():assert H(git('show',PRODUCT+':'+k))==h
for k,h in n.items():
 fp=R/k;b=fp.read_bytes()
 assert fp.is_file()and not fp.is_symlink()and fp.resolve()==fp and H(b)==h and b==git('show',NORM+':'+k)==git('show',head+':'+k)
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==git('rev-parse',NORM+':'+k).decode().strip()
prior=(P/'prior-r90.json').read_bytes();assert pair(prior)=={"bytes":310197,"sha256":"cbb4e01021661f6d474af8abddb8511c539fe1ac9f81bea74dde1140eb670806"}
old=(P/'prior-r91-old.json').read_bytes();assert pair(old)=={"bytes":79038,"sha256":"794033c5c22ebcbe119ace256e80f2a79dcd6cbe94d2c1b25320dc81946ab732"}
q=json.loads(prior);assert q['normalized']==R90 and q['normalizedTree']==R90T and len(q['source'])==4 and all(a[k]==h for k,h in q['source'].items())
print(json.dumps({'schema':'tria-r91-diffuse-roughness-corrected-source-v1','base':{'commit':BASE,'tree':BT},'canonical':{'commit':CAN,'tree':CT},'preformat':{'commit':PRODUCT,'tree':PT},'normalized':{'commit':NORM,'tree':NT},'helper':{'commit':head,'tree':ht},'baseRows':345,'canonicalRows':350,'ownFixtureRows':4,'crossOwnerRows':1,'crossOwnerSource':cross,'preformatRows':351,'normalizedRows':351,'baseSource':pair(ab),'canonicalSource':pair(cb),'preformatSource':pair(pb),'normalizedSource':pair(nb),'formatterOrigin':pair(fo),'retainedR90Normalized':{'commit':R90,'tree':R90T},'allCurrentGitAndDiskExact':True,'priorSourceAllLiteral':True},sort_keys=True,indent=2))
