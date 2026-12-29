"""Exact R95 source/formatter/helper chain; no runtime proof by itself."""
import hashlib,json,os,re,subprocess
from pathlib import Path
P=Path('scripts/r95-corrected-root')
BASE='0731e1a952ef822f22d5fb06f9b22034133d00d1'
BT='fba0c244d55cec7f75e333a726ad1a1f27dfd27b'
CANON='d1d0e15deef285e73ecb1634e075e166db0b77f2'
CT='b51b12e7bb92079ed8352d8c01a7ec896a3c7f57'
PRE='ec0b4e36683425f7389351e8a9380bb0fb081468'
PT='3c5d10305b62da9ebfcb57a9b0a1df0ef2df635b'
FORMAT_HELPER='2cfb586d7e5eaee58eeb29cd1d356413563dfeb9'
FHT='818fd4281016541b4a121b1485a8477ee9198662'
NORMALIZED='bfae96e64d42de842e57aca5f409b1b2f1ca1697'
NT='395df1fc5e709a960ad18cbec401bad2360fab70'
FORMAT_RECEIPT_SHA='cd59ba84f4ee6feeab21d1060563a0f7c879baaeb76ff799125ffb0d0c87c475'
ROWS_SHA='4729d03019b5c985c1455da969b9abc026db069b714d051de9d030ba7b4c1fdc'
SOURCE_PINS_SHA='8d1a7f75a89899947b3b2a63cb92614a0c3f58ce8e79d588beb613e2bcdd105b'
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
identity(BASE,BT,['3b525c95b7b272b73f0997abf4ec4d05ad6b2012','91f0577899ab085e36129fde8802df24066a8734']);identity('e0ac98b310f71cc1a9965a564c9c57d208a52043','fbc1d1b15370dd1ee43030f994654a14009f5b40',[BASE]);identity('7d15aded588f780d98c9562ab13826fd7a444203','c26c92f4cf0bc4837676e65caf8d18ca364766fb',['e0ac98b310f71cc1a9965a564c9c57d208a52043']);identity(CANON,CT,['7d15aded588f780d98c9562ab13826fd7a444203']);identity(PRE,PT,[CANON]);identity(NORMALIZED,NT,[PRE]);identity(HEAD,HT,[NORMALIZED]);identity(FORMAT_HELPER,FHT,[PRE])
assert HEAD==os.environ['GITHUB_SHA']
assert not g('status','--porcelain','--untracked-files=all')
assert status(PRE,FORMAT_HELPER)=={'.github/workflows/ci.yml':'M','scripts/r95-format-proof.py':'A'}
C=status(BASE,CANON);D=status(CANON,PRE);N=status(PRE,NORMALIZED);S=status(BASE,NORMALIZED);H=status(NORMALIZED,HEAD)
reg={'apps/studio/src/lib.rs','crates/tria-wasm/src/geometry.rs'}
assert len(C)==32 and len(D)==27 and len(S)==57 and len(N)==26 and set(k for k,v in C.items()if v=='M')==reg and list(C.values()).count('A')==30
assert status('e0ac98b310f71cc1a9965a564c9c57d208a52043','7d15aded588f780d98c9562ab13826fd7a444203')=={'scripts/r95-studio-imported-transform/browser.cjs': 'M', 'scripts/r95-studio-imported-transform/verify-imported-transform.py': 'M'}
assert sha(g('show','e0ac98b310f71cc1a9965a564c9c57d208a52043:scripts/r95-studio-imported-transform/browser.cjs'))=='d5127cf305b12ee49166e4e08476b616ef4d6f56914d32ccc2435c30937bffb3' and sha(g('show','7d15aded588f780d98c9562ab13826fd7a444203:scripts/r95-studio-imported-transform/browser.cjs'))=='e2fc437d6183c79638fa9209d53cb2230d718734deb6e31db1aec65790720a61'
assert sha(g('show','e0ac98b310f71cc1a9965a564c9c57d208a52043:scripts/r95-studio-imported-transform/verify-imported-transform.py'))=='807fa859cda6e060ecfdf28fee0983103db1aeef93c48fa043dab27426ee8b5e' and sha(g('show','7d15aded588f780d98c9562ab13826fd7a444203:scripts/r95-studio-imported-transform/verify-imported-transform.py'))=='85130f3b65ece19df5ae26bac68a3ef03fc770a443c86c334b8da6b340485e10'
assert status('7d15aded588f780d98c9562ab13826fd7a444203','d1d0e15deef285e73ecb1634e075e166db0b77f2')=={'apps/studio/src/r95_restore_imported_transform_tests.rs': 'M', 'scripts/r95-studio-imported-transform/verify-imported-transform.py': 'M'}
assert sha(g('show','7d15aded588f780d98c9562ab13826fd7a444203:apps/studio/src/r95_restore_imported_transform_tests.rs'))=='a5624dc7cba4cb1e92360f28a3d43ba56ceb2449f983a4ffab1312e5b27aefda' and sha(g('show','d1d0e15deef285e73ecb1634e075e166db0b77f2:apps/studio/src/r95_restore_imported_transform_tests.rs'))=='dc8df2dc4c5c87c68a99e25b8486f6cfd3f793ed40620acc172ad7de8b703c72'
assert sha(g('show','7d15aded588f780d98c9562ab13826fd7a444203:scripts/r95-studio-imported-transform/verify-imported-transform.py'))=='85130f3b65ece19df5ae26bac68a3ef03fc770a443c86c334b8da6b340485e10' and sha(g('show','d1d0e15deef285e73ecb1634e075e166db0b77f2:scripts/r95-studio-imported-transform/verify-imported-transform.py'))=='eac38fbb8894e97001a5a535e4ed6556cc4120fe9b427bf118677a9df79fd3d0'
assert set(S)==set(C)|set(D) and set(N)<=set(S) and not set(S)&set(H)
assert all(k.endswith('.rs')and v=='M' for k,v in N.items())
assert H.get('.github/workflows/ci.yml')=='M' and all(v=='A' for k,v in H.items()if k!='.github/workflows/ci.yml')
for n in C:
    c=g('show',CANON+':'+n);b=g('show',PRE+':'+n)
    if n in reg:
        base=g('show',BASE+':'+n);assert c.startswith(base) and b.endswith(c[len(base):]),n
    else:assert c==b,n
assert sha(read(P/'old-scoped-admission.json'))=='64d6240eb5ab03db7e49d6980664123afe55fbab357c3e467d334e77300e98e0'
assert sha(read(P/'source-pins.sha256'))==SOURCE_PINS_SHA
pins(P/'source-pins.sha256',S,NORMALIZED)
exclude={'.github/workflows/ci.yml',str(P/'helper-pins.sha256')}
assert exclude<=set(H)
pins(P/'helper-pins.sha256',set(H)-exclude,HEAD)
receipt=load(P/'formatter-receipt.json',FORMAT_RECEIPT_SHA);rows=load(P/'formatter-rows.json',ROWS_SHA)
scope=g('diff','--name-only','--no-renames',BASE,PRE,'--','*.rs').decode().splitlines()
assert len(scope)==31 and scope==sorted(set(scope)) and [x['path']for x in rows]==scope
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
print('R95_CORRECTED_ROOT_EXACT',HEAD,NORMALIZED,len(S),len(N),len(H),flush=True)
