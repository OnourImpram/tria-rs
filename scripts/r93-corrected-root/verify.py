"""Exact R93 source/formatter/helper chain; no runtime proof by itself."""
import hashlib,json,os,re,subprocess
from pathlib import Path
P=Path('scripts/r93-corrected-root')
BASE='5bfa7b5177bfd65b0f041a8860b88cca199b2974'
BT='ba5f3385d6c52e75049a7021a6c65dd2a2d8e965'
CANON='da298ef4f01571925a1e71f38a782f47030ff03f'
CT='545014c84392f1eb0de5906ec31ccf88ab3a7e4e'
PRE='3072031c3a5fe9d6f51536fbb5ae01f523f7ac5b'
PT='9a88416d696a8870c6d2370b924a192014511809'
FORMAT_HELPER='035296529da6d8d8e119ed1240e09d1405f46f6e'
FHT='2f292ac44f36cdd6c77205fc541792f941c56cf4'
NORMALIZED='08f95888fa998e71b53ec1f8126ebb83161a8c0d'
NT='c11579e969636ab19bb39c03b2a3ba5d9b100351'
FORMAT_RECEIPT_SHA='157e749fbecdc428a3a472cd450baac9c02de71b15b18433fe819184ab72385c'
ROWS_SHA='99aa1242a8cb9f3c9dbc6fdd64a867e4581f8336aa1c0552e0556a2c84840352'
SOURCE_PINS_SHA='dc328dca166a05debd9edc171ae7c54dc6e558ab5e0530ad76be78c23fe5a729'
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
identity(BASE,BT,['c7e8fea3f25f7da723e5d6bace0705e51477e938','b1bc95a59b5ed1236f87f0302bf8b9237f093f79']);identity(CANON,CT,[BASE]);identity(PRE,PT,[CANON]);identity(NORMALIZED,NT,[PRE]);identity(HEAD,HT,[NORMALIZED]);identity(FORMAT_HELPER,FHT,[PRE])
assert HEAD==os.environ['GITHUB_SHA']
assert not g('status','--porcelain','--untracked-files=all')
assert status(PRE,FORMAT_HELPER)=={'.github/workflows/ci.yml':'M','scripts/r93-format-proof.py':'A'}
C=status(BASE,CANON);D=status(CANON,PRE);N=status(PRE,NORMALIZED);S=status(BASE,NORMALIZED);H=status(NORMALIZED,HEAD)
reg={'apps/studio/src/lib.rs','crates/tria-wasm/src/geometry.rs'}
assert len(C)==28 and len(D)==23 and len(S)==49 and len(N)==19 and set(k for k,v in C.items()if v=='M')==reg and list(C.values()).count('A')==26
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
assert len(scope)==26 and scope==sorted(set(scope)) and [x['path']for x in rows]==scope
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
print('R93_CORRECTED_ROOT_EXACT',HEAD,NORMALIZED,len(S),len(N),len(H),flush=True)
