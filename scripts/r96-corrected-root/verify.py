"""Exact R96 source/formatter/helper chain; no runtime proof by itself."""
import hashlib,json,os,re,subprocess
from pathlib import Path
P=Path('scripts/r96-corrected-root')
BASE='d7da43f150bd43a88bb3b0325ce34152840814c6'
BT='db55b58e6f302ae1adfcb36ed650deeb72778d31'
CANON='bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79'
CT='a2e96d9635c45e06477097aca02c879badaf15ec'
PRE='9b67b4566b882fa39c8d4ab965faa7c73aa503d6'
PT='a9957fe75eb76121aa26b753383ede95e4caadfa'
FORMAT_HELPER='bb3ed8d906cda006cc72884b18e7da0ebc0732f5'
FHT='c1e4dd781d57cbd08e119622b1e4fad644b46faa'
NORMALIZED='b05e8f90a4636aa6d782eca81d97be64c9bf6cf1'
NT='34b96b47441748cd727ce4971a61f3b81d351295'
FORMAT_RECEIPT_SHA='8c0ace839b9ae57f9b3fe9601152da98610ad492cc3d12966e9633c7832aaf7d'
ROWS_SHA='09e7fd3ceff8d01f69294d94f4aa4fbfce4a282297c0e53db9c221addb106a8b'
SOURCE_PINS_SHA='fd9f64ccb20c9784021ed2f876c2efbf9852f5a031fa84f743ea949648569a06'
def g(*args):return subprocess.check_output(['git',*args])
def sha(b):return hashlib.sha256(b).hexdigest()
def gid(kind,b):return hashlib.sha1(kind.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def identity(c,t,parents=None):
    assert re.fullmatch('[0-9a-f]{40}',c) and re.fullmatch('[0-9a-f]{40}',t)
    b=g('cat-file','commit',c); h=b.split(b'\n\n',1)[0].splitlines()
    assert gid('commit',b)==c and h[0]==b'tree '+t.encode(),c
    if parents is not None:assert [x.decode()[7:]for x in h if x.startswith(b'parent ')]==parents,c
def status(a,b):
    result={}
    for line in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
        k,p=line.split('\t');assert p not in result and k in ('A','M'),line;result[p]=k
    return result
def unique(entries):
    d={}
    for k,v in entries:
        assert k not in d,k;d[k]=v
    return d
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==Path.cwd()/p
    return p.read_bytes()
def load(p,digest):
    b=read(p);assert sha(b)==digest,p
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def pins(file,expected,ref):
    b=read(file);d={}
    for line in b.decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',line);assert m and m[2] not in d
        d[m[2]]=m[1]
    assert list(d)==sorted(expected) and set(d)==set(expected)
    assert b==''.join(f'{d[n]}  {n}\n' for n in d).encode()
    for n,h in d.items():
        p=Path(n);assert not p.is_absolute() and not set(p.parts)&{'.','..'}
        raw=read(p);assert sha(raw)==h and raw==g('show',ref+':'+n)==g('show',HEAD+':'+n),n
        assert gid('blob',raw)==g('rev-parse',ref+':'+n).decode().strip(),n
HEAD,HT=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
identity(BASE,BT,['0731e1a952ef822f22d5fb06f9b22034133d00d1','7e6af450d0ca9b3cb2981cd956347fc719072e8a'])
identity(CANON,CT,[BASE]);identity(PRE,PT,[CANON]);identity(NORMALIZED,NT,[PRE]);identity(HEAD,HT,[NORMALIZED]);identity(FORMAT_HELPER,FHT,[PRE])
identity('7b95a74b82483605d5a48d68efc9426ca6cbc601','2d93a058a61005eedf65e9984d922b32a26387ca',[BASE])
identity('16052fdee92c183db97ee680232a52a4716eabbf','7cce0fec5f1d722b681f9193cdd1e35ce343dfdc',[BASE])
gpu_fixtures={'crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs':'M','scripts/r96-gpu-view-depth-fog/verify.py':'M'}
assert status('7b95a74b82483605d5a48d68efc9426ca6cbc601',CANON)==status('16052fdee92c183db97ee680232a52a4716eabbf',CANON)==gpu_fixtures
assert HEAD==os.environ['GITHUB_SHA']
assert not g('status','--porcelain','--untracked-files=all')
assert status(PRE,FORMAT_HELPER)=={'.github/workflows/ci.yml':'M','scripts/r96-format-proof.py':'A'}
C=status(BASE,CANON);D=status(CANON,PRE);N=status(PRE,NORMALIZED);S=status(BASE,NORMALIZED);H=status(NORMALIZED,HEAD)
reg={'crates/tria-wasm/src/geometry.rs','crates/tria-wasm/src/graph.rs'}
assert len(C)==32 and len(D)==22 and len(S)==52 and len(N)==22 and set(k for k,v in C.items()if v=='M')==reg and list(C.values()).count('A')==30
product=load(P/'product-preformat-map.json','15212f2c44f47297209a0b6efd39ae94ebb936ccb6cf12bed15d5041d5cb8fb6')
assert set(product)==set(D)
for n,r in product.items():
    b=g('show',PRE+':'+n)
    assert r=={'status':D[n],'bytes':len(b),'sha256':sha(b),'blob':gid('blob',b)}
assert set(S)==set(C)|set(D) and set(N)<=set(S) and not set(S)&set(H)
assert all(k.endswith('.rs')and v=='M' for k,v in N.items())
assert H.get('.github/workflows/ci.yml')=='M' and all(v=='A' for k,v in H.items()if k!='.github/workflows/ci.yml')
for n in C:
    c=g('show',CANON+':'+n);b=g('show',PRE+':'+n)
    if n in reg:
        base=g('show',BASE+':'+n);assert c.startswith(base) and b.endswith(c[len(base):]),n
    else:assert c==b,n
old=load(P/'old-scoped-admission.json','7df2ace7ec31580836a67dceefe32f118aede6496bb9b5b7c0642e12bed85ab9');assert old['allSixScopedOldProofsAdmitted'] is True and old['canonical']['commit']==CANON
assert sha(read(P/'source-pins.sha256'))==SOURCE_PINS_SHA
pins(P/'source-pins.sha256',S,NORMALIZED)
exclude={'.github/workflows/ci.yml',str(P/'helper-pins.sha256')}
assert exclude<=set(H)
pins(P/'helper-pins.sha256',set(H)-exclude,HEAD)
receipt=load(P/'formatter-receipt.json',FORMAT_RECEIPT_SHA);rows=load(P/'formatter-rows.json',ROWS_SHA)
scope=g('diff','--name-only','--no-renames',BASE,PRE,'--','*.rs').decode().splitlines()
assert len(scope)==30 and scope==sorted(set(scope)) and [x['path']for x in rows]==scope
assert set(receipt)=={'preformat','tree','base','helper','commands','rows','changed'}
assert (receipt['preformat'],receipt['tree'],receipt['base'],receipt['helper'])==(PRE,PT,BASE,FORMAT_HELPER)
manifests=['Cargo.toml','crates/tria-wgpu/Cargo.toml','crates/tria-wasm/Cargo.toml','apps/studio/Cargo.toml','apps/showcase-game/Cargo.toml']
commands=[dict(phase=phase,command=['cargo','fmt','--manifest-path',m,'--all']+(['--','--check']if phase=='check'else[]),status=0)for phase in ('format','format-again','check')for m in manifests]
assert receipt['commands']==commands
project=[]
for row in rows:
    n=row['path'];b=g('show',PRE+':'+n);a=g('show',NORMALIZED+':'+n)
    d=dict(path=n,before=sha(b),after=sha(a),before_bytes=len(b),after_bytes=len(a),changed=a!=b)
    assert row=={**d,'before_blob':gid('blob',b),'after_blob':gid('blob',a)},n
    project.append(d)
assert receipt['rows']==project and receipt['changed']==len(N)==sum(x['changed']for x in rows)
assert set(N)=={x['path']for x in rows if x['changed']}
print('R96_CORRECTED_ROOT_EXACT',HEAD,NORMALIZED,len(S),len(N),len(H),flush=True)
