#!/usr/bin/env python3
"""Fail closed: actual legacy camera runtime red plus complete current retained raw."""
import ast,hashlib,json,math,os,re,struct,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
EXPECTED=json.loads((HERE/'expected.json').read_bytes())
SOURCE=json.loads((HERE/'source-pins.json').read_bytes())
PRIOR=json.loads((HERE/'prior-r90-retained.json').read_bytes())
OFFICIAL=json.loads((HERE/'official-source-pins.json').read_bytes())
PROFILES=('debug','release')
GROUPS=('r90_bounding_sphere','r89-quaternion','r88-homogeneous','numerics','quat','camera-lib','camera-picking','camera-multiview')
CAPTURES=['versions','source','oracle','fetch']+[p+'-'+g for p in PROFILES for g in ('compile','look-at',*GROUPS)]+['verify']
ARTIFACT_NAMES={n+s for n in CAPTURES for s in ('.log','.exit','.tee.exit')}|{'official-source.json','official.stdout','official.stderr','official.exit','runner.exit','SHA256SUMS'}
assert len(CAPTURES)==25 and len(ARTIFACT_NAMES)==81
BY={r['name']:r for r in EXPECTED['cases']}
RED={'r91_'+r['name']:r for r in BY.values()if r['classification']=='recover'}
NAMES=EXPECTED['tests']
assert len(BY)==26 and len(RED)==8 and len(NAMES)==11 and len(set(NAMES))==11 and set(RED)<=set(NAMES)
SUMMARY=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [^\r\n]+$',re.M)
TEST_LINE=re.compile(r'^test ([^\s]+) \.\.\. (ok|FAILED|ignored(?:, [^\r\n]+)?)$',re.M)
BOOTSTRAP_ERROR=re.compile(r'^error\[E\d+\]:|^error: could not compile|^error: failed to (?:download|resolve|select)|^error: no matching package',re.M)
ARR=r'\[[0-9, ]+\]';OPT=rf'(?:None|Some\({ARR}\))'
BV='[1065353216, 0, 2147483648, 0, 2147483648, 1065353216, 2147483648, 0, 0, 0, 1065353216, 0, 2147483648, 2147483648, 3229614080, 1065353216]'
BASEPOSE=[[0,0,1082130432],[0,0,0],[0,1065353216,0]]
BASEVIEW=ast.literal_eval(BV)
PROJ={
 'perspective':[1067201437,0,0,0,0,1072319852,0,0,0,0,3212902916,3212836864,0,0,3204514308,0],
 'ortho':[1056964608,0,0,0,0,1065353216,0,0,0,0,3162571268,0,2147483648,2147483648,3154182660,1065353216]}
SNAP=re.compile(rf'CameraSnapshot \{{ pose: (\[{ARR}, {ARR}, {ARR}\]), view: Ok\(({ARR})\), projection: Ok\(({ARR})\), ray: (None|Some\(Ok\(\[{ARR}, {ARR}\]\)\)) \}}')
MKEYS=('eye','target','up','delta','forward','normalized_up','cross','side','corrected_up','translation','raw','old','actual')
CKEYS=('perspective_new','ortho_new','perspective_before','ortho_before','perspective_set','ortho_set','perspective_after','ortho_after')

def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def strict(raw):
    def pairs(xs):
        d={}
        for k,v in xs:
            assert k not in d,k
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def exact_exit(p,rc):assert p.read_bytes()==f'{rc}\n'.encode(),p.name
def log(root,n,rc):
    exact_exit(root/(n+'.exit'),rc);exact_exit(root/(n+'.tee.exit'),0)
    raw=(root/(n+'.log')).read_bytes();t=raw.decode('utf-8').replace('\r\n','\n')
    assert not BOOTSTRAP_ERROR.search(t),(n,'compile/bootstrap')
    return t,info(raw)
def words(v,n):
    assert isinstance(v,list)and len(v)==n and all(type(x)is int and 0<=x<=0xffffffff for x in v)
    return v
def arr(t,n):return words(ast.literal_eval(t),n)
def opt(t,n):
    if t=='None':return None
    assert re.fullmatch(r'Some\('+ARR+r'\)',t),t
    return arr(t[5:-1],n)
def canon_nan_word(x):return 0x7fc00000 if x&0x7f800000==0x7f800000 and x&0x7fffff else x
def diagnostic(v):return None if v is None else [canon_nan_word(x)for x in v]
def fields(line,keys):
    parts=re.split(r' ('+'|'.join(map(re.escape,keys))+r')=',line)
    assert parts[1::2]==list(keys)and len(parts)==1+2*len(keys),line
    return parts[0],dict(zip(keys,parts[2::2],strict=True))
def raw_matrix(line):
    prefix,x=fields(line,MKEYS);name=prefix.removeprefix('R91_LOOK_AT ');assert prefix=='R91_LOOK_AT '+name
    e=BY[name];r=dict(name=name)
    for k in ('eye','target','up'):
        r[k]=arr(x[k],3);assert r[k]==e[k],(name,k)
    for k in MKEYS[3:]:
        r[k]=opt(x[k],16 if k in ('raw','old','actual')else 3)if k!='delta'else arr(x[k],3)
        # delta in Rust is always the represented array, not Some.
        if k in ('old','actual'):
            assert r[k]==e['old'],(name,k,r[k],e['old'])
        else:
            expected=e['legacyTrace']['up'if k=='normalized_up'else k]
            assert diagnostic(r[k])==expected,(name,k,r[k],expected)
    return r
def f(w):return struct.unpack('>f',struct.pack('>I',w))[0]
def finite_words(x):return all(math.isfinite(f(w))for w in x)
def snapshot(t):
    m=SNAP.fullmatch(t);assert m,('snapshot shape',t)
    pose=ast.literal_eval(m[1]);assert len(pose)==3
    pose=[words(v,3)for v in pose]
    view,projection=arr(m[2],16),arr(m[3],16)
    assert all(finite_words(v)for v in pose+[view,projection])
    ray=None
    if m[4]!='None':
        ray=ast.literal_eval(m[4][8:-2]);assert len(ray)==2
        ray=[words(v,3)for v in ray];assert all(finite_words(v)for v in ray)
    return dict(pose=pose,view=view,projection=projection,ray=ray)
def ray_check(ray,pose,view):
    assert ray is not None
    forward=[-f(view[i])for i in (2,6,10)]
    origin=[f(w)+d*.5 for w,d in zip(pose[0],forward,strict=True)]
    assert all(abs(f(w)-a)<=2e-5 for w,a in zip(ray[0],origin,strict=True))
    assert all(abs(f(w)-a)<=2e-6 for w,a in zip(ray[1],forward,strict=True))
def check_snapshot(s,kind,pose,view,ray):
    assert s['pose']==pose and s['view']==view
    # Only tanf host rounding can vary in the two positive focal coefficients;
    # all remaining depth/projection words must be exact. Actual full raw
    # projection stays literal across all snapshots and both profiles.
    p=s['projection'];want=PROJ[kind]
    for i,(x,y)in enumerate(zip(p,want,strict=True)):
        assert (abs(x-y)<=1 if kind=='perspective' and i in (0,5)else x==y),(kind,i,x,y)
    if ray:ray_check(s['ray'],pose,view)
    else:assert s['ray'] is None
def raw_camera(line):
    prefix,x=fields(line,CKEYS);name=prefix.removeprefix('R91_LOOK_AT_CAMERA ');assert prefix=='R91_LOOK_AT_CAMERA '+name
    e=BY[name];valid=e['old']is not None;r=dict(name=name)
    for kind in ('perspective','ortho'):
        b=snapshot(x[kind+'_before']);a=snapshot(x[kind+'_after'])
        check_snapshot(b,kind,BASEPOSE,BASEVIEW,e['ray'])
        n=x[kind+'_new'];s=x[kind+'_set']
        if valid:
            assert n.startswith('Ok(')and n.endswith(')')and s=='Ok(())'
            actual=snapshot(n[3:-1]);assert actual==a
            check_snapshot(a,kind,[e[k]for k in ('eye','target','up')],e['old'],e['ray'])
            assert a['projection']==b['projection']
            r[kind]=dict(before=b,after=a,new=actual,set='Ok')
        else:
            assert n==s=='Err(InvalidView)'and a==b
            r[kind]=dict(before=b,after=a,new='Err(InvalidView)',set='Err(InvalidView)')
    return r
def summary(t,wanted,filtered):
    s=SUMMARY.findall(t);assert len(s)==1
    k,a,b,i,m,f=s[0];passed=sum(v=='ok'for v in wanted.values());failed=sum(v=='FAILED'for v in wanted.values())
    assert (k,int(a),int(b),int(i),int(m),int(f))==('FAILED'if failed else 'ok',passed,failed,0,0,filtered)
    named=TEST_LINE.findall(t);assert len(named)==len(wanted)and len({n for n,_ in named})==len(named)and dict(named)==wanted
    assert re.findall(r'(?m)^running (\d+) tests?$',t)==[str(len(wanted))]
    return dict(status=k,passed=passed,failed=failed,ignored=0,measured=0,filtered=filtered,actualNamed=[list(x)for x in named])
def target(t):
    s=summary(t,{n:'FAILED'if n in RED else'ok'for n in NAMES},0)
    matrix=[raw_matrix(l)for l in t.splitlines()if l.startswith('R91_LOOK_AT ')]
    camera=[raw_camera(l)for l in t.splitlines()if l.startswith('R91_LOOK_AT_CAMERA ')]
    assert len(matrix)==len(camera)==26 and {r['name']for r in matrix}=={r['name']for r in camera}==set(BY)
    projection=[l for l in t.splitlines()if l.startswith('R91_LOOK_AT_PROJECTION ')]
    assert projection==['R91_LOOK_AT_PROJECTION [Err(InvalidProjection), Err(InvalidProjection), Err(InvalidProjection), Err(InvalidProjection)]']
    for kind in ('perspective','ortho'):
        # Same actual baseline projection and baseline pose/view/optional ray
        # across all cases; no model-filled native matrices.
        b={json.dumps(r[kind]['before'],sort_keys=True)for r in camera if BY[r['name']]['ray']}
        c={json.dumps(r[kind]['before'],sort_keys=True)for r in camera if not BY[r['name']]['ray']}
        assert len(b)==len(c)==1
        before_ray=strict(b.pop());before_no_ray=strict(c.pop())
        assert before_no_ray=={**before_ray,'ray':None}
    assert t.count('R91_LOOK_AT_REQUIRED ')==t.count('panicked at ')==8
    for test,e in RED.items():
        assert len(re.findall(r"thread '"+re.escape(test)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r91_look_at\.rs:\d+:\d+:",t))==1,test
        prefix='assertion '+chr(96)+'left == right'+chr(96)+' failed: R91_LOOK_AT_REQUIRED '+e['name']
        assert t.count(prefix)==1
        fail=re.search(re.escape(prefix)+r'\n\s*left: ([^\n]+)\n\s*right: ([^\n]+)',t)
        assert fail and opt(fail[1],16)==e['old'] and opt(fail[2],16)==e['required'],test
        assert re.search(r'(?m)^    '+re.escape(test)+r'$',t),test
    return dict(summary=s,matrixRows=matrix,cameraRows=camera,projectionRow=projection[0])

def norm_marker(s):
    # Only the archived legacy/intermediate nonfinite diagnostics normalize
    # NaN sign/payload. Actual results and all other words/order remain literal.
    keys=('legacy_raw',)if s.startswith('R90_BOUNDING_')else ('twice_cross','legacy_raw')if s.startswith('R89_QUATERNION ')else ('raw',)if s.startswith('R88_HOMOGENEOUS ')else ()
    for k in keys:
        m=re.search(r' '+k+r'=(.*?)(?= [a-zA-Z_]+=|$)',s)
        if m:
            v=re.sub(r'\b\d+\b',lambda x:str(canon_nan_word(int(x[0]))),m[1])
            s=s[:m.start(1)]+v+s[m.end(1):]
    return s
def retained(t,group,p):
    assert 'panicked at 'not in t
    if group in PRIOR['cameraExpectedNamedFromExactSource']:
        return dict(summary=summary(t,{n:'ok'for n in PRIOR['cameraExpectedNamedFromExactSource'][group]},0),raw=[],priorRaw=False)
    pr=PRIOR['profiles'][p][group];summ=pr['summary']
    assert summary(t,{n:'ok'for n,status in summ['actualNamed']if status=='ok'},summ['filtered'])==summ
    raw=[l for l in t.splitlines()if pr['prefix']is not None and l.startswith(pr['prefix'])]
    assert len(raw)==len(pr['raw'])and len(raw)==len(set(raw))and sorted(map(norm_marker,raw))==sorted(map(norm_marker,pr['raw']))
    return dict(summary=summ,raw=raw,priorRaw=True)
def normalized_matrix(rows):
    return {r['name']:{**r,**{k:diagnostic(r[k])for k in MKEYS[3:-2]}}for r in rows}
def official(root):
    source=strict((root/'official-source.json').read_bytes())
    assert source=={k:OFFICIAL[k]for k in ('tar','modules','version','revision','scope')}
    exact_exit(root/'official.exit',0);assert(root/'official.stderr').read_bytes()==b''
    rows=[strict(l)for l in(root/'official.stdout').read_bytes().splitlines()]
    assert rows==[dict(revision='188',scope='ordinary cardinal look-at view only',name=r['name'],eye=r['eye'],target=r['target'],up=r['up'],view=r['required'])for r in OFFICIAL['cases']]
    return dict(rows=rows,source=source,stdout=info((root/'official.stdout').read_bytes()),scope=OFFICIAL['scope'])
def verify(root):
    s,sh=log(root,'source',0);src=strict(s)
    assert SOURCE['status']=='bound_exact_accepted_main_and_canonical'
    assert src['classification']=='actual_old_exact_focused_source'and src['actualHostedSource']is True
    for k,v in (('base','acceptedBase'),('baseTree','acceptedBaseTree'),('canonical','canonical'),('canonicalTree','canonicalTree'),('preliminaryCommit','preliminaryCommit'),('preliminaryTree','preliminaryTree'),('acceptedQualityRun','acceptedQualityRun')):
        assert src[k]==SOURCE[v]
    f0=SOURCE['fixture'];files={**SOURCE['baseFiles'],f0['path']:{k:v for k,v in f0.items()if k!='path'}}
    assert src['focusedClosure']==SOURCE['projectedCanonicalClosure']and src['focusedFiles']==files and src['fixture']==f0
    assert re.fullmatch('[0-9a-f]{40}',src['helper'])and re.fullmatch('[0-9a-f]{40}',src['helperTree'])
    if 'GITHUB_SHA'in os.environ:assert src['helper']==os.environ['GITHUB_SHA']
    v,vh=log(root,'versions',0)
    assert 'rustc 1.101.0 'in v and 'cargo 1.101.0 'in v and 'rustfmt 'in v and 'clippy 'in v
    assert re.search(r'^v24\.22\.3$',v,re.M)and re.search(r'^Python 3\.\d+\.\d+',v,re.M)
    _,oh=log(root,'oracle',0);assert(root/'oracle.log').read_bytes()==(HERE/'expected.json').read_bytes()
    _,fh=log(root,'fetch',0);profiles={}
    for p in PROFILES:
        t,h=log(root,p+'-compile',0);assert 'Executable tests/r91_look_at.rs'in t and not SUMMARY.search(t)
        t0,h0=log(root,p+'-look-at',101);row=target(t0)
        groups={}
        for group in GROUPS:
            t,ginfo=log(root,p+'-'+group,0);groups[group]=dict(log=ginfo,exit=0,**retained(t,group,p))
        assert sum(g['summary']['passed']for g in groups.values())==76
        assert sum(len(g['raw'])for g in groups.values())==99
        profiles[p]=dict(compile=h,lookAt=dict(log=h0,exit=101,**row),retained=groups)
    a,b=[profiles[p]['lookAt']for p in PROFILES]
    assert normalized_matrix(a['matrixRows'])==normalized_matrix(b['matrixRows'])
    assert {r['name']:r for r in a['cameraRows']}=={r['name']:r for r in b['cameraRows']}
    assert a['projectionRow']==b['projectionRow']
    return dict(classification='actual_r91_look_at_old_runtime_red_and_healthy_complete',source=src,setup=dict(source=sh,versions=vh,oracle=oh,fetch=fh),profiles=profiles,actualRuntimeRed=16,actualHealthy=6,actualRawMatrixRows=52,actualRawCameraRows=52,actualRawProjectionRows=2,actualRetained=152,actualPriorNativeNamed=98,actualPriorNativeRawRows=198,actualCameraSourceNamed=54,official=official(root),prior=PRIOR['origin'],priorMap=info((HERE/'prior-r90-retained.json').read_bytes()),actualNativeRuntime=True,oracleRuntime=False,historicalNativeRerun=False)
def receipt_bytes(root):return(json.dumps(verify(root),sort_keys=True,indent=2)+'\n').encode()
def manifest(root):
    entries=list(root.iterdir());assert len(entries)==len(ARTIFACT_NAMES)==81 and {p.name for p in entries}==ARTIFACT_NAMES
    assert all(p.is_file()and not p.is_symlink()for p in entries)
    raw={p.name:p.read_bytes()for p in entries};listed={}
    for line in raw['SHA256SUMS'].decode('ascii').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)',line);assert m and m[2]not in listed
        listed[m[2]]=m[1]
    assert len(listed)==80 and listed=={k:info(v)['sha256']for k,v in raw.items()if k!='SHA256SUMS'}
    assert raw['runner.exit']==raw['verify.exit']==raw['verify.tee.exit']==b'0\n'
    assert raw['verify.log']==receipt_bytes(root)
    return dict(manifestRows=80,artifactMembers=81,literalReceiptReplay=True,receipt=info(raw['verify.log']),allExpectationsVerified=True)
if __name__=='__main__':
    if len(sys.argv)==2:sys.stdout.buffer.write(receipt_bytes(Path(sys.argv[1])))
    else:
        assert len(sys.argv)==3 and sys.argv[1]=='--manifest'
        print(json.dumps(manifest(Path(sys.argv[2])),sort_keys=True))
