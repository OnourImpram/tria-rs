"""Exact R98 source/formatter/helper chain; no runtime proof by itself."""
import hashlib,json,os,re,subprocess
from pathlib import Path
P=Path('scripts/r98-corrected-root')
BASE='461e4883af1b18bb211d16abf94818899ffabd11'
BT='c61b7de3ba830896114483296b9b1de8b1bd1b1b'
CANON='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d'
CT='fe6867b98237bd60ed9629ca2531130405c8c418'
PRE='09ec79a7e7a31827deeb7fd10734a077d6dc114d'
PT='889fb9d78fcaca9afcf0f37de17dff8bf5d75aff'
FORMAT_HELPER='8931a3bce8c2b55294ca5a3d0a42b9546ae0ae79'
FHT='c5e04ed94c1aef9ea5f42c9a3d5e6643ce3283fe'
NORMALIZED='5fee9f68b38a902ae0ed2933a1c351d7836522eb'
NT='bb8a84331cca8269332ab41798222d20caa60cdb'
FORMAT_RECEIPT_SHA='ea77e870f3eec82fef40fc484a0e1223d74f955e9dd3eb06643a754e8ce8c350'
ROWS_SHA='afbffdc6729b611842bf047f4321fe6769dc47ca691c256f4c4a261f0f371449'
SOURCE_PINS_SHA='93766e9bc23a86dde5a3295c800dc747807d50b2895559f4c9d7329e3d666705'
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
identity(BASE,BT,['a6b6d623b1d6700176c7f730949b08021e738544','625189850d364b0853a671a27b2bd8ef8a6f7da4'])
identity(CANON,CT,[BASE]);identity(PRE,PT,[CANON]);identity(NORMALIZED,NT,[PRE]);identity(HEAD,HT,[NORMALIZED]);identity(FORMAT_HELPER,FHT,[PRE])
identity('b1ad7322931e9406515616c0775e513cdc41e2f2','0baeed6780c149bbf3c62c69b78fe0dbd4545259',[CANON])
identity('a4a288b45451746aaafb639fa430a1732f58f0a2','c8ccb23542e4a17d3af6e36049de724075f04dea',['b1ad7322931e9406515616c0775e513cdc41e2f2'])
assert HEAD==os.environ['GITHUB_SHA']
assert not g('status','--porcelain','--untracked-files=all')
assert status(PRE,FORMAT_HELPER)=={'.github/workflows/ci.yml':'M','scripts/r98-format-proof.py':'A'}
C=status(BASE,CANON);D=status(CANON,PRE);N=status(PRE,NORMALIZED);S=status(BASE,NORMALIZED);H=status(NORMALIZED,HEAD)
reg={'crates/tria-render/src/raster.rs','crates/tria-scene/src/scene.rs','crates/tria-wasm/src/graph.rs','crates/tria-wasm/src/models.rs','apps/studio/src/lib.rs'}
assert len(C)==42 and len(D)==27 and len(S)==64 and len(N)==31 and set(k for k,v in C.items()if v=='M')==reg and list(C.values()).count('A')==37
product=load(P/'product-preformat-map.json','da2a7df0fd73905c01667d692cad0259c4e4bc422d342ee40a2f57df3f962b50')
assert set(product)==set(D)
for n,r in product.items():
    b=g('show',PRE+':'+n)
    assert r=={'status':D[n],'mode':'100644','bytes':len(b),'sha256':sha(b),'blob':gid('blob',b)}
assert set(S)==set(C)|set(D) and set(N)<=set(S) and not set(S)&set(H)
assert all(k.endswith('.rs')and v=='M' for k,v in N.items())
assert H.get('.github/workflows/ci.yml')=='M' and all(v=='A' for k,v in H.items()if k!='.github/workflows/ci.yml')
for n in C:
    c=g('show',CANON+':'+n);b=g('show',PRE+':'+n)
    if n in reg:
        base=g('show',BASE+':'+n);assert c.startswith(base),n
        suffix=c[len(base):];assert suffix and b.count(suffix)==1,n
        if n=='apps/studio/src/lib.rs':
            assert b.endswith(suffix+b'\n#[cfg(test)]\nmod r98_glb_readiness_desired_tests;\n'),n
            assert g('show',PRE+':apps/studio/src/r98_glb_readiness_desired_tests.rs')==g('show',CANON+':scripts/r98-studio-glb-readiness/desired-native.rs.txt')
        else: assert b.endswith(suffix),n
    else:assert c==b,n
old=load(P/'old-scoped-admission.json','a1037cf4999182540b6e9a7cf92073b5c2950d5f4872e5b278113e227415a294')
assert old['allIndependentScopedOldGatesAdmitted'] is True and old['canonical']==CANON and old['canonicalTree']==CT and old['noClaimWholeProviderSuccess'] is True
assert set(old['scopes'])=={'cpu','physics','gpu','sdk','studio','assets'} and all(v['admitted'] is True for v in old['scopes'].values())
assert [row['run'] for row in old['oldProviderWholeRunsRetained']]==[52680135748,52680421024,52682748133] and all(row['conclusion']=='failure' for row in old['oldProviderWholeRunsRetained'])
assert sha(read(P/'source-pins.sha256'))==SOURCE_PINS_SHA
pins(P/'source-pins.sha256',S,NORMALIZED)
exclude={'.github/workflows/ci.yml',str(P/'helper-pins.sha256')}
assert exclude<=set(H)
pins(P/'helper-pins.sha256',set(H)-exclude,HEAD)
receipt=load(P/'formatter-receipt.json',FORMAT_RECEIPT_SHA);rows=load(P/'formatter-rows.json',ROWS_SHA)
scope=g('diff','--name-only','--no-renames',BASE,PRE,'--','*.rs').decode().splitlines()
assert len(scope)==42 and scope==sorted(set(scope)) and [x['path']for x in rows]==scope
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
print('R98_CORRECTED_ROOT_EXACT',HEAD,NORMALIZED,len(S),len(N),len(H),flush=True)
