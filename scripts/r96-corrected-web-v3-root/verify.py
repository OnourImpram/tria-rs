"""R96 V3 corrected Web source guard. Prior V1 and V2 failures remain distinct."""
import hashlib,json,os,re,subprocess
from pathlib import Path
P=Path('scripts/r96-corrected-web-v3-root')
Q=Path('scripts/r96-corrected-web-v2-root')
H=Path('scripts/r96-corrected-root')
BASE='d7da43f150bd43a88bb3b0325ce34152840814c6'
CANON='bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79'
PRE='9b67b4566b882fa39c8d4ab965faa7c73aa503d6'
FMT='bb3ed8d906cda006cc72884b18e7da0ebc0732f5'
NORM='b05e8f90a4636aa6d782eca81d97be64c9bf6cf1'
V1='67e0e4b6fa0b278fb00df33acc692b84e36b669f'
V2='dff4ae3c450fe720b00cd44704f75eb77713b121'
V2H='1e9d83dd5aa2e695cdc85c8c68ec41972b879994'
V3='24c41af59d9b4b22de6a605a435158e8c929c3e5'
def g(*a):return subprocess.check_output(['git',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def identity(c,t,parents=None):
    raw=g('cat-file','commit',c);h=raw.split(b'\n\n',1)[0].splitlines()
    assert hashlib.sha1(b'commit '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==c and h[0]==b'tree '+t.encode()
    if parents is not None:assert [x.decode()[7:] for x in h if x.startswith(b'parent ')]==parents
def status(a,b):
    d={}
    for row in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
        k,n=row.split('\t');assert n not in d and k in ('A','M');d[n]=k
    return d
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==Path.cwd()/p
    return p.read_bytes()
def pinned(p,h,n=None):
    b=read(p);assert sha(b)==h and (n is None or len(b)==n),p;return b
def show(c,p):return g('show',c+':'+str(p))
def pins(p,expected,ref):
    b=read(p);rows=[]
    for line in b.decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',line);assert m
        n=m[2];assert not set(Path(n).parts)&{'.','..'};rows.append((n,m[1]))
    assert len(rows)==len(expected) and [n for n,_ in rows]==sorted(expected)
    assert b==''.join(f'{h}  {n}\n' for n,h in rows).encode()
    for n,h in rows:
        raw=read(Path(n));assert sha(raw)==h and raw==show(ref,n)==show(HEAD,n) and blob(raw)==g('rev-parse',ref+':'+n).decode().strip(),n
HEAD,HT=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert HEAD==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=all')
identity(BASE,'db55b58e6f302ae1adfcb36ed650deeb72778d31')
identity(CANON,'a2e96d9635c45e06477097aca02c879badaf15ec',[BASE])
identity(PRE,'a9957fe75eb76121aa26b753383ede95e4caadfa',[CANON])
identity(FMT,'c1e4dd781d57cbd08e119622b1e4fad644b46faa',[PRE])
identity(NORM,'34b96b47441748cd727ce4971a61f3b81d351295',[PRE])
identity(V1,'2c345ea2a3f81cf00e3609936fe30a008aed2d7a',[NORM])
identity(V2,'8620ec05226c11c6ca722bcf8af1b8a7c0b1b76a',[NORM]);identity(V2H,'d99fb7e4aa72c903114de9866c98bc6679f1d0d6',[V2]);identity(V3,'f75b3a4b3588877c72a9e920d35f3433ff5ae83f',[V2]);identity(HEAD,HT,[V3])
assert len(status(BASE,CANON))==32 and len(status(CANON,PRE))==22 and len(status(PRE,NORM))==22 and len(status(BASE,NORM))==52
assert len(status(NORM,V1))==89 and status(NORM,V1)['.github/workflows/ci.yml']=='M'
for n,h in [('old-scoped-admission.json','7df2ace7ec31580836a67dceefe32f118aede6496bb9b5b7c0642e12bed85ab9'),('formatter-rows.json','09e7fd3ceff8d01f69294d94f4aa4fbfce4a282297c0e53db9c221addb106a8b'),('formatter-receipt.json','8c0ace839b9ae57f9b3fe9601152da98610ad492cc3d12966e9633c7832aaf7d')]:
    b=pinned(H/n,h);assert b==show(V1,H/n)
rows=json.loads(read(H/'formatter-rows.json'));receipt=json.loads(read(H/'formatter-receipt.json'))
assert len(rows)==30 and receipt['changed']==22 and receipt['preformat']==PRE and receipt['helper']==FMT
proj=[]
for r in rows:
    n=r['path'];a=show(PRE,n);b=show(NORM,n)
    p=dict(path=n,before=sha(a),after=sha(b),before_bytes=len(a),after_bytes=len(b),changed=a!=b)
    assert r=={**p,'before_blob':blob(a),'after_blob':blob(b)};proj.append(p)
assert proj==receipt['rows'] and set(status(PRE,NORM))=={r['path'] for r in rows if r['changed']}
m=json.loads(pinned(Q/'fixture-only-map.json','96dffd87221c9a24fea0819ac11edd299b1b42264c72cb33779e43ad1fd75d4c',4283))
pinned(Q/'fixture-only.patch','bffe5b2c21f30bef8f172aba16d4113322724a71fdf7b5ea6ace05e7175a6ae3',2617)
assert m['base']==NORM and m['baseTree']=='34b96b47441748cd727ce4971a61f3b81d351295' and m['observedActualStandaloneClippyErrors']==2 and m['prospectiveEquivalentLintControls']==2
expected={'crates/tria-geometry/tests/r96_vtk_import_support/mod.rs','crates/tria-render/tests/r96_flat_shading_support/mod.rs','crates/tria-wasm/src/geometry/r96_vtk_import_controls.rs','crates/tria-wasm/src/graph/r96_resource_uses_controls.rs'}
assert set(m['files'])==expected and status(NORM,V2)=={n:'M' for n in expected}
for n,x in m['files'].items():
    a=show(NORM,n);b=show(V2,n);old=x['old'].encode();new=x['new'].encode()
    assert (len(a),sha(a),blob(a))==(x['before']['bytes'],x['before']['sha256'],x['beforeBlob'])
    assert (len(b),sha(b),blob(b))==(x['after']['bytes'],x['after']['sha256'],x['afterBlob'])
    assert a.splitlines()[x['line']-1]==old and b.splitlines()[x['line']-1]==new
    assert a.count(old)==b.count(new)==1 and a.replace(old,new,1)==b and b.replace(new,old,1)==a
fail=json.loads(pinned(Q/'shared-v1.partial.actual.json','9c0f965fad9593ed3211c7cac59d03f4439c99a11a2967de5e39a747b2e0f602',6932))
assert fail['actualGpuStrictExit']==0 and fail['actualCanonicalPackSkipped'] is True and fail['actualOwnerInstalledSkipped'] is True and fail['actualOwnerSourceSkipped'] is True
for n in ('fixture-only.patch','fixture-only-map.json','shared-v1.partial.actual.json'):
    assert read(Q/n)==show(V2H,Q/n)
assert len(status(V2,V2H))==31 and status(V2,V2H)['.github/workflows/ci.yml']=='M'
m3=json.loads(pinned(P/'fixture-only-map.json','b4fcd2b5da1052e466d314d083663ac9e1943636a75b49684b9341ea66a42d77',2484))
pinned(P/'fixture-only.patch','12a13d2e941c33b27fd83b381e17dbfbea5acab73197eb53055716ae0b175c55',1310)
assert m3['base']==V2 and m3['baseTree']=='8620ec05226c11c6ca722bcf8af1b8a7c0b1b76a' and m3['effective']==V3 and m3['effectiveTree']=='f75b3a4b3588877c72a9e920d35f3433ff5ae83f'
assert m3['observedActualStandaloneFormatterDiffs']==1 and m3['prospectiveEquivalentLintControls']==1
expected3={'crates/tria-render/tests/r96_flat_shading_support/mod.rs','crates/tria-wasm/src/graph/r96_resource_uses_controls.rs'}
assert set(m3['files'])==expected3 and status(V2,V3)=={n:'M' for n in expected3}
for n,x in m3['files'].items():
    a=show(V2,n);b=show(V3,n);old=x['old'].encode();new=x['new'].encode()
    assert (len(a),sha(a),blob(a))==(x['before']['bytes'],x['before']['sha256'],x['beforeBlob'])
    assert (len(b),sha(b),blob(b))==(x['after']['bytes'],x['after']['sha256'],x['afterBlob'])
    i=x['line']-1;assert a.splitlines()[i]==old and b.splitlines()[i:i+len(new.splitlines())]==new.splitlines()
    assert a.count(old)==b.count(new)==1 and a.replace(old,new,1)==b and b.replace(new,old,1)==a
f2=json.loads(pinned(P/'shared-v2.partial.actual.json','25a7467dd7e6910f381b87db72b7063785e199ad59c8a5e602592fc41418b7d5',12323))
assert f2['wholeConclusion']=='failure' and f2['run']==52630169972 and f2['job']==162866196251 and f2['artifact']==18191745087 and f2['helper']==V2H and f2['effective']==V2 and f2['archiveMembers']==17
assert f2['actualStandaloneFmtExit']==1 and f2['standaloneClippyNotRun'] and not f2['newGpuStrictRunExecuted'] and f2['priorV1Original19Exact'] and f2['noFreshGeneratedBytes']
assert f2['actualCanonicalPackSkipped'] and f2['actualOwnerInstalledSkipped'] and f2['actualOwnerSourceSkipped']
S=status(BASE,V3);D=status(V3,HEAD)
assert len(S)==52 and set(S)==set(status(BASE,NORM)) and not set(S)&set(D)
assert D.get('.github/workflows/ci.yml')=='M' and all(k=='A' for n,k in D.items() if n!='.github/workflows/ci.yml')
pins(P/'source-pins.sha256',set(S),V3)
pins(P/'helper-pins.sha256',set(D)-{'.github/workflows/ci.yml',str(P/'helper-pins.sha256')},HEAD)
print('R96_CORRECTED_WEB_V3_ROOT_EXACT',HEAD,V3,len(S),len(expected),len(expected3),len(D),flush=True)
