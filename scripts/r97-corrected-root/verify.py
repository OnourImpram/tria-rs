"""Exact R97 source/formatter/helper chain; no runtime proof by itself."""
import hashlib,json,os,re,subprocess
from pathlib import Path
P=Path('scripts/r97-corrected-root')
BASE='a6b6d623b1d6700176c7f730949b08021e738544'
BT='914acafaaec49b6c2f5b623f2e097f2ee1517e95'
CANON='88ace41b801359808e66e1edaa4e25cb85cf5848'
CT='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'
PRE='82e4c3c9fbce80db66112ffd624cdabd6d0e5c8a'
PT='0b2003d2af47ccfda1d714dbef289820063f4e00'
FORMAT_HELPER='2dc0443d66e31baf406a87f01c4dab700b1f0e44'
FHT='312daf0551eee997825250f7ed76a7db0e23d152'
NORMALIZED='f447f072e4205781967159376e2f8c1a2da1924d'
NT='1a5bed471fcd28d43770f49044103bb993b0f2b7'
FORMAT_RECEIPT_SHA='bb9822190fe000cf8c640b4794fe0b35ea2005a8654310d4e8fb7f404d049f85'
ROWS_SHA='a333db107e1b1236c41ff95e1bfbf53cdd6ef419516c052c43363063e4581f25'
SOURCE_PINS_SHA='2fce67d0083d7592a6e3e21e0601bb30ee62300d3e11b20cb35f97968535aabc'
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
identity(BASE,BT,['d7da43f150bd43a88bb3b0325ce34152840814c6','54fcfb432cab0b993f15107ece9d703027d2e2b2'])
identity(CANON,CT,[BASE]);identity(PRE,PT,[CANON]);identity(NORMALIZED,NT,[PRE]);identity(HEAD,HT,[NORMALIZED]);identity(FORMAT_HELPER,FHT,[PRE])
identity('fdb2253c1f7cd261e865985c56a2cdf737f4a3bc','f833a50fee93eec2bcf4474f76c8895723b43ff9',[CANON])
identity('cfecb17b3c4c1246246ded705afbc1ca6fe83a0e','0a482557bb92394090fd2ecf6a8dde4b8f73dab9',['fdb2253c1f7cd261e865985c56a2cdf737f4a3bc'])
assert HEAD==os.environ['GITHUB_SHA']
assert not g('status','--porcelain','--untracked-files=all')
assert status(PRE,FORMAT_HELPER)=={'.github/workflows/ci.yml':'M','scripts/r97-format-proof.py':'A'}
C=status(BASE,CANON);D=status(CANON,PRE);N=status(PRE,NORMALIZED);S=status(BASE,NORMALIZED);H=status(NORMALIZED,HEAD)
reg={'crates/tria-wasm/src/geometry.rs','crates/tria-wasm/src/graph.rs','apps/studio/src/lib.rs'}
fixture='scripts/r97-studio-history-preview/browser.cjs'
assert len(C)==34 and len(D)==22 and len(S)==52 and len(N)==21 and set(k for k,v in C.items()if v=='M')==reg and list(C.values()).count('A')==31
product=load(P/'product-preformat-map.json','60546a7d521bbd5352a7ea7ea65997d1f77bac91f2ee49640f24433d0cdb3012')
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
        base=g('show',BASE+':'+n);assert c.startswith(base) and b.endswith(c[len(base):]),n
    elif n==fixture:assert len(b)==40060 and sha(b)=='833b1e9cd6e8fbbc174bb5d4ce47608b6361be08044bc61c14cd0334dd3c9398',n
    else:assert c==b,n
old=load(P/'old-scoped-admission.json','0408e167a9a1bb979ecc8ebe87dba41235a958cfe224b844e1565714b1c40b8f');assert old['allSixScopedOldProofsAdmitted'] is True and old['canonical']['commit']==CANON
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
print('R97_CORRECTED_ROOT_EXACT',HEAD,NORMALIZED,len(S),len(N),len(H),flush=True)
