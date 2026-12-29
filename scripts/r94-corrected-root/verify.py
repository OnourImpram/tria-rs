"""Exact R94 source/formatter/helper chain; no runtime proof by itself."""
import hashlib,json,os,re,subprocess
from pathlib import Path
P=Path('scripts/r94-corrected-root')
BASE='3b525c95b7b272b73f0997abf4ec4d05ad6b2012'
BT='cf855da086c16c0bd4e1155e61cb7d9a460918e1'
CANON='47822bead80a53b0fcc87c689fd6da8e2aef0507'
CT='007f6346ba5d4c6b2ab2ddf7257ea3159bd61ff2'
PRE='0552894606e4dd8cc866a47a5c5e21cd0e2738ab'
PT='59cc6a500eb202373ddf4483c1d78708afc41c65'
FORMAT_HELPER='4a593eca25ba76f0b7854354fc6f84d1fe4fd535'
FHT='d4dc5b80b4ba4ff662e9631a88403de974464906'
NORMALIZED='e00163c1a66841b53da345f77080dd4bcaa7f4b2'
NT='11523de2f607d22a468859e495087d206b6a9c2e'
FORMAT_RECEIPT_SHA='c7620548dea79e13803dea8fe23801a809aabbd5de4f925f63eb4bf456c7323f'
ROWS_SHA='224c968685e53c75a553af0dce0675d7ea45858cc65bcdbbb9aa92f801cb656d'
SOURCE_PINS_SHA='02b08430c646ddd5282dbedde815dd97af5b17881483a8c268b5457fc70023a9'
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
identity(BASE,BT,['5bfa7b5177bfd65b0f041a8860b88cca199b2974','aa903e4343b900a142ff1ce402ca76859b259e49']);identity('d3a90af81661d5ac10ca9b97020cd17813b21905','2d1863b594547b0ccc7e087f597107ce52704a9c',[BASE]);identity(CANON,CT,['d3a90af81661d5ac10ca9b97020cd17813b21905']);identity(PRE,PT,[CANON]);identity(NORMALIZED,NT,[PRE]);identity(HEAD,HT,[NORMALIZED]);identity(FORMAT_HELPER,FHT,[PRE])
assert HEAD==os.environ['GITHUB_SHA']
assert not g('status','--porcelain','--untracked-files=all')
assert status(PRE,FORMAT_HELPER)=={'.github/workflows/ci.yml':'M','scripts/r94-format-proof.py':'A'}
C=status(BASE,CANON);D=status(CANON,PRE);N=status(PRE,NORMALIZED);S=status(BASE,NORMALIZED);H=status(NORMALIZED,HEAD)
reg={'apps/studio/src/lib.rs','crates/tria-wasm/src/geometry.rs','crates/tria-wasm/src/textures.rs'}
assert len(C)==33 and len(D)==27 and len(S)==57 and len(N)==22 and set(k for k,v in C.items()if v=='M')==reg and list(C.values()).count('A')==30
v1='d3a90af81661d5ac10ca9b97020cd17813b21905'
assert status(v1,CANON)=={'crates/tria-wasm/src/textures/r94_texture_material_uses_tests.rs':'M','scripts/r94-studio-selected-branch-glb/verify-selected-branch.py':'M'}
for n,orig,fix in [
 ('crates/tria-wasm/src/textures/r94_texture_material_uses_tests.rs','12c9a7dda9dfb27eea920b23d746c0ad08db76647d54cac9b970b9bdd6cdcf0b','68c1b6c7fd3eecd71e5397cbbf64c0708f0d40198b23ab4ed5ff70f63e71e510'),
 ('scripts/r94-studio-selected-branch-glb/verify-selected-branch.py','32fe6985f53d42e5914f132aaed7137bfa5e4debc47aabf99d089f38d5a7720b','cf6d2333cbc29f6b3ddaa3d50e6f5d159e74207b23df9b8b624365bdb1d6ae7c')]:
 assert sha(g('show',v1+':'+n))==orig and sha(g('show',CANON+':'+n))==fix
assert set(S)==set(C)|set(D) and set(N)<=set(S) and not set(S)&set(H)
assert all(k.endswith('.rs')and v=='M' for k,v in N.items())
assert H.get('.github/workflows/ci.yml')=='M' and all(v=='A' for k,v in H.items()if k!='.github/workflows/ci.yml')
for n in C:
    c=g('show',CANON+':'+n);b=g('show',PRE+':'+n)
    if n in reg:
        base=g('show',BASE+':'+n);assert c.startswith(base) and b.endswith(c[len(base):]),n
    else:assert c==b,n
assert sha(read(P/'source-pins.sha256'))==SOURCE_PINS_SHA
pins(P/'source-pins.sha256',S,NORMALIZED)
exclude={'.github/workflows/ci.yml',str(P/'helper-pins.sha256')}
assert exclude<=set(H)
pins(P/'helper-pins.sha256',set(H)-exclude,HEAD)
receipt=load(P/'formatter-receipt.json',FORMAT_RECEIPT_SHA);rows=load(P/'formatter-rows.json',ROWS_SHA)
scope=g('diff','--name-only','--no-renames',BASE,PRE,'--','*.rs').decode().splitlines()
assert len(scope)==33 and scope==sorted(set(scope)) and [x['path']for x in rows]==scope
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
print('R94_CORRECTED_ROOT_EXACT',HEAD,NORMALIZED,len(S),len(N),len(H),flush=True)
