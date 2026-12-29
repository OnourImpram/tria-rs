"""Exact R90 source/formatter/helper chain; no runtime proof by itself."""
import hashlib,json,os,re,subprocess
from pathlib import Path
P=Path('scripts/r90-corrected-root')
BASE='3701e887bccf1c54a2c3b54ec864ef1f61241652'
BT='9ee55b6c62f4e7297ba75f91ece551bf264d0e8d'
CANON='5337bb2ba821b8ea66cd0ee1fd8272f80459ac28'
CT='73d5fac380054c2809fd7327fca0712e61f3ec82'
PRE='3771b95bcc51efad4c6a88eab2d06ba42fd2c7b2'
PT='a7d761950d21e3b604ad7e98f4910a6a811cb217'
FORMAT_HELPER='7003956cda9fb507b3150d694e1d701d8763ef8a'
FHT='932938cb8ea7f2199c79a7679b2072ce293ecaf4'
NORMALIZED='76c710779c18ab2c6422e6368e3d9e380597da2f'
NT='01f1acd021a6e6d751300c27456b980d553e7eff'
FORMAT_RECEIPT_SHA='835cd4979d004a3e0c5436ff6bce63f4888f92e58ff04305d16dca1f3c3b44e5'
ROWS_SHA='0167ad25bbec2db428e5385ad236e9be038954f5c4f5e7a785fda9ddc1f113d4'
SOURCE_PINS_SHA='8c7d7b25a807b1b904b1e287427813d1c2dc369887293476046947a5c5d45160'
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
identity(BASE,BT);identity(CANON,CT,[BASE]);identity(PRE,PT,[CANON]);identity(NORMALIZED,NT,[PRE]);identity(HEAD,HT,[NORMALIZED]);identity(FORMAT_HELPER,FHT,[PRE])
assert HEAD==os.environ['GITHUB_SHA']
assert not g('status','--porcelain','--untracked-files=all')
assert status(PRE,FORMAT_HELPER)=={'.github/workflows/ci.yml':'M','scripts/r90-format-proof.py':'A'}
C=status(BASE,CANON);D=status(CANON,PRE);N=status(PRE,NORMALIZED);S=status(BASE,NORMALIZED);H=status(NORMALIZED,HEAD)
reg={'apps/studio/src/lib.rs','crates/tria-wasm/src/textures.rs'}
overlay='scripts/r90-studio-local-rotation/verify-rotation.py'
assert len(C)==24 and len(D)==28 and set(k for k,v in C.items()if v=='M')==reg and list(C.values()).count('A')==22
assert set(S)==set(C)|set(D) and set(N)<=set(S) and not set(S)&set(H)
assert all(k.endswith('.rs')and v=='M' for k,v in N.items())
assert H.get('.github/workflows/ci.yml')=='M' and all(v=='A' for k,v in H.items()if k!='.github/workflows/ci.yml')
assert sha(g('show',PRE+':'+overlay))=='1bdf12d971156aafbfb85c62a19fe024eb138bab3bc864d28c0f1837d70a0802'
for n in C:
    c=g('show',CANON+':'+n);b=g('show',PRE+':'+n)
    if n in reg:
        base=g('show',BASE+':'+n);assert c.startswith(base) and b.endswith(c[len(base):]),n
    elif n!=overlay:assert c==b,n
assert sha(read(P/'source-pins.sha256'))==SOURCE_PINS_SHA
pins(P/'source-pins.sha256',S,NORMALIZED)
exclude={'.github/workflows/ci.yml',str(P/'helper-pins.sha256')}
assert exclude<=set(H)
pins(P/'helper-pins.sha256',set(H)-exclude,HEAD)
receipt=load(P/'formatter-receipt.json',FORMAT_RECEIPT_SHA);rows=load(P/'formatter-rows.json',ROWS_SHA)
scope=g('diff','--name-only','--no-renames',BASE,PRE,'--','*.rs').decode().splitlines()
assert len(scope)==29 and scope==sorted(set(scope)) and [x['path']for x in rows]==scope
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
print('R90_CORRECTED_ROOT_EXACT',HEAD,NORMALIZED,len(S),len(N),len(H),flush=True)
