#!/usr/bin/env python3
"""Fail closed: genuine R92 old runtime reds, healthy controls and prior raw."""
import ast,hashlib,json,os,re,struct,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
EXPECTED=json.loads((HERE/'expected.json').read_bytes())
SOURCE=json.loads((HERE/'source-pins.json').read_bytes())
PRIOR=json.loads((HERE/'prior-r91-retained.json').read_bytes())
OFFICIAL=json.loads((HERE/'official-source-pins.json').read_bytes())
PROFILES=('debug','release')
GROUPS=('look-at','r90_bounding_sphere','r89-quaternion','r88-homogeneous','numerics','quat','camera-lib','camera-picking','camera-multiview','v04')
CAPTURES=['versions','source','oracle','fetch']+[p+'-'+g for p in PROFILES for g in ('compile','mat3',*GROUPS)]+['verify']
ARTIFACT_NAMES={n+s for n in CAPTURES for s in ('.log','.exit','.tee.exit')}|{'official-source.json','official.stdout','official.stderr','official.exit','runner.exit','SHA256SUMS'}
assert len(CAPTURES)==29 and len(ARTIFACT_NAMES)==93
BY={r['name']:r for r in EXPECTED['rows']}
RED={'r92_'+r['name']:r for r in BY.values()if r['classification']=='recover'}
NAMES=[*RED,'r92_retained_finite_results','r92_retained_typed_denials']
assert len(BY)==28 and len(RED)==11 and len(NAMES)==len(set(NAMES))==13
assert {k:sum(r['classification']==k for r in BY.values())for k in ('recover','healthy','deny')}=={'recover':11,'healthy':8,'deny':9}
SUMMARY=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [^\r\n]+$',re.M)
TEST_LINE=re.compile(r'^test ([^\s]+) \.\.\. (ok|FAILED|ignored(?:, [^\r\n]+)?)$',re.M)
BOOTSTRAP_ERROR=re.compile(r'^error\[E\d+\]:|^error: could not compile|^error: failed to (?:download|resolve|select)|^error: no matching package',re.M)
FIELDS=('input','det','old_det','old','actual','model','normal','decorated_model','decorated_normal')
PREFIX='R92_MAT3_INVERSE '
SINGULAR='Err(SingularMatrix)'
NONFINITE='Err(NonFiniteInput { context: "Mat3::inverse" })'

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
def word(v):
    assert type(v)is int and 0<=v<=0xffffffff,v
    return v
def words(v,n):
    assert type(v)is list and len(v)==n,v
    return [word(x)for x in v]
def arr(t,n):return words(ast.literal_eval(t),n)
def parse_outcome(t):
    if t==SINGULAR:return 'singular'
    if t==NONFINITE:return 'nonfinite'
    assert t.startswith('Ok(')and t.endswith(')'),t
    return arr(t[3:-1],9)
def display_outcome(out):
    if out=='singular':return SINGULAR
    if out=='nonfinite':return NONFINITE
    return f'Ok({out!r})'
def fword(v):return struct.unpack('>I',struct.pack('>f',v))[0]
def transpose(x):return [x[3*(i%3)+i//3]for i in range(9)]if isinstance(x,list)else x
def zero_canonical(x):return [v if v&0x7fffffff else 0 for v in x]if isinstance(x,list)else x
def model(a,decorated=False):
    out=[0x7fc00000,fword(-2.),0x7f800000,fword(9.),fword(-7.),0xff800000,0]if decorated else [0,0,0,fword(2.),fword(-3.),fword(4.),fword(1.)]
    return [*a[:3],out[0],*a[3:6],out[1],*a[6:],out[2],*out[3:]]
def fields(line,keys):
    parts=re.split(r' ('+'|'.join(map(re.escape,keys))+r')=',line)
    assert parts[1::2]==list(keys)and len(parts)==1+2*len(keys),line
    return parts[0],dict(zip(keys,parts[2::2],strict=True))
def raw_row(line):
    prefix,x=fields(line,FIELDS);name=prefix.removeprefix(PREFIX);assert prefix==PREFIX+name and name in BY
    e=BY[name];r={'name':name,'input':arr(x['input'],9),'det':word(int(x['det'])),'old_det':word(int(x['old_det'])),'old':parse_outcome(x['old']),'actual':parse_outcome(x['actual']),'model':arr(x['model'],16),'normal':parse_outcome(x['normal']),'decorated_model':arr(x['decorated_model'],16),'decorated_normal':parse_outcome(x['decorated_normal'])}
    assert r['input']==e['input'] and r['det']==r['old_det']==e['old']['det'],(name,'input/det')
    assert r['model']==model(e['input'])and r['decorated_model']==model(e['input'],True),(name,'model tails')
    assert r['old']==r['actual']==e['old']['inverse'],(name,'old actual')
    assert r['normal']==r['decorated_normal']==transpose(r['actual']),(name,'normal route')
    return r

def summary(t,wanted,filtered):
    rows=SUMMARY.findall(t);assert len(rows)==1
    k,a,b,i,m,f=rows[0];passed=sum(v=='ok'for v in wanted.values());failed=sum(v=='FAILED'for v in wanted.values())
    assert (k,int(a),int(b),int(i),int(m),int(f))==('FAILED'if failed else 'ok',passed,failed,0,0,filtered)
    named=TEST_LINE.findall(t);assert len(named)==len(wanted)and len({n for n,_ in named})==len(named)and dict(named)==wanted
    assert re.findall(r'(?m)^running (\d+) tests?$',t)==[str(len(wanted))]
    return dict(status=k,passed=passed,failed=failed,ignored=0,measured=0,filtered=filtered,actualNamed=[list(x)for x in named])
def target(t):
    assert not BOOTSTRAP_ERROR.search(t)
    s=summary(t,{n:'FAILED'if n in RED else'ok'for n in NAMES},0)
    lines=[l for l in t.splitlines()if l.startswith('R92_')]
    assert len(lines)==28 and all(l.startswith(PREFIX)for l in lines)
    rows=[raw_row(l)for l in lines];assert len({r['name']for r in rows})==28 and {r['name']for r in rows}==set(BY)
    assert t.count('R92_MAT3_INVERSE_REQUIRED ')==t.count('panicked at ')==11
    for test,e in RED.items():
        assert len(re.findall(r"thread '"+re.escape(test)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r92_mat3_inverse\.rs:\d+:\d+:",t))==1,test
        wanted='assertion '+chr(96)+'left == right'+chr(96)+' failed: R92_MAT3_INVERSE_REQUIRED '+e['name']
        assert t.count(wanted)==1,test
        fail=re.search(re.escape(wanted)+r'\n\s*left: ([^\n]+)\n\s*right: ([^\n]+)',t)
        assert fail and parse_outcome(fail[1])==zero_canonical(e['old']['inverse'])and parse_outcome(fail[2])==e['required'],test
        assert re.search(r'(?m)^    '+re.escape(test)+r'$',t),test
    return dict(summary=s,rows=rows,oldNonfiniteSuccessfulInverse=sum(isinstance(r['actual'],list)and any(v&0x7f800000==0x7f800000 for v in r['actual'])for r in rows),normalRoutes=56)

def canon_nan_word(x):return 0x7fc00000 if x&0x7f800000==0x7f800000 and x&0x7fffff else x
def norm_marker(s):
    # Only designated old diagnostic, never actual/typed output or input,
    # may canonicalize IEEE NaN sign/payload as prior independent verifier.
    if s.startswith('R91_LOOK_AT '):keys=('delta','forward','normalized_up','cross','side','corrected_up','translation','raw')
    elif s.startswith('R90_BOUNDING_'):keys=('legacy_raw',)
    elif s.startswith('R89_QUATERNION '):keys=('twice_cross','legacy_raw')
    elif s.startswith('R88_HOMOGENEOUS '):keys=('raw',)
    else:keys=()
    for k in keys:
        m=re.search(r' '+k+r'=(.*?)(?= [a-zA-Z_]+=|$)',s)
        if m:
            v=re.sub(r'\b\d+\b',lambda x:str(canon_nan_word(int(x[0]))),m[1]);s=s[:m.start(1)]+v+s[m.end(1):]
    return s

def retained(t,group,p):
    assert 'panicked at 'not in t and not BOOTSTRAP_ERROR.search(t)
    if group=='v04':
        names=PRIOR['currentSourceV04Named'];assert len(names)==7
        s=summary(t,{n:'ok'for n in names},0)
        assert not any(l.startswith(('R88_','R89_','R90_','R91_','R92_'))for l in t.splitlines())
        return dict(summary=s,raw=[],priorRaw=False,currentSourceNamed=True)
    pr=PRIOR['profiles'][p][group]
    s=summary(t,dict(pr['actualNamed']),pr['filtered']);assert s['actualNamed']==pr['actualNamed']and s['passed']==pr['passed']
    raw=[l for l in t.splitlines()if l.startswith(('R88_','R89_','R90_','R91_','R92_'))]
    assert len(raw)==len(pr['raw'])==len(set(raw))and list(map(norm_marker,raw))==list(map(norm_marker,pr['raw'])),(p,group,'retained literal raw mismatch')
    return dict(summary=s,raw=raw,priorRaw=True)

def official(root):
    source=strict((root/'official-source.json').read_bytes());assert source=={k:OFFICIAL[k]for k in ('tar','modules','version','revision','scope')}
    exact_exit(root/'official.exit',0);assert(root/'official.stderr').read_bytes()==b''
    lines=(root/'official.stdout').read_bytes().splitlines();assert len(lines)==6 and lines[-1]==b'R92_OFFICIAL_MAT3_FINISHED 5'
    prefix=b'R92_OFFICIAL_MAT3 ';rows=[]
    for line,e in zip(lines[:-1],OFFICIAL['cases'],strict=True):
        assert line.startswith(prefix);r=strict(line[len(prefix):]);assert set(r)=={'name','input','model','inverse','normal','revision'}
        assert r['name']==e['name']and words(r['input'],9)==e['input']and words(r['model'],16)==model(e['input'])and r['revision']=='188'
        assert zero_canonical(words(r['inverse'],9))==e['required']and zero_canonical(words(r['normal'],9))==transpose(e['required'])
        rows.append(r)
    return dict(rows=rows,source=source,stdout=info((root/'official.stdout').read_bytes()),scope=OFFICIAL['scope'])

def verify(root):
    s,sh=log(root,'source',0);src=strict(s)
    assert SOURCE['status']=='bound_exact_accepted_main_and_canonical'
    assert src['classification']=='actual_old_exact_focused_source'and src['actualHostedSource']is True
    for k,v in (('base','acceptedBase'),('baseTree','acceptedBaseTree'),('canonical','canonical'),('canonicalTree','canonicalTree'),('preliminaryCommit','preliminaryCommit'),('preliminaryTree','preliminaryTree'),('acceptedQualityRun','acceptedQualityRun')):assert src[k]==SOURCE[v]
    f0=SOURCE['fixture'];files={**SOURCE['baseFiles'],f0['path']:{k:v for k,v in f0.items()if k!='path'}}
    assert src['focusedClosure']==SOURCE['projectedCanonicalClosure']and src['focusedFiles']==files and src['fixture']==f0 and src['historicalPrior']==PRIOR['source']
    assert re.fullmatch('[0-9a-f]{40}',src['helper'])and re.fullmatch('[0-9a-f]{40}',src['helperTree'])
    if 'GITHUB_SHA'in os.environ:assert src['helper']==os.environ['GITHUB_SHA']
    v,vh=log(root,'versions',0);assert 'rustc 1.101.0 'in v and 'cargo 1.101.0 'in v and 'rustfmt 'in v and 'clippy 'in v
    assert re.search(r'^v24\.22\.3$',v,re.M)and re.search(r'^Python 3\.\d+\.\d+',v,re.M)
    _,oh=log(root,'oracle',0);assert(root/'oracle.log').read_bytes()==(HERE/'expected.json').read_bytes()
    _,fh=log(root,'fetch',0);profiles={}
    for p in PROFILES:
        t,h=log(root,p+'-compile',0);assert 'Executable tests/r92_mat3_inverse.rs'in t and not SUMMARY.search(t)
        t0,h0=log(root,p+'-mat3',101);row=target(t0);assert row['oldNonfiniteSuccessfulInverse']==2
        groups={}
        for group in GROUPS:
            t,ginfo=log(root,p+'-'+group,0);groups[group]=dict(log=ginfo,exit=0,**retained(t,group,p))
        assert sum(g['summary']['passed']for g in groups.values())==94 and sum(len(g['raw'])for g in groups.values())==152
        profiles[p]=dict(compile=h,mat3=dict(log=h0,exit=101,**row),retained=groups)
    a,b=[profiles[p]['mat3']for p in PROFILES];assert {r['name']:r for r in a['rows']}=={r['name']:r for r in b['rows']}
    return dict(classification='actual_r92_mat3_old_runtime_red_and_healthy_complete',source=src,setup=dict(source=sh,versions=vh,oracle=oh,fetch=fh),profiles=profiles,actualRuntimeRed=22,actualHealthy=4,actualRawRows=56,actualRawNormalRoutes=112,oldNonfiniteSuccessfulInverseRows=4,actualRetainedFiniteRows=16,actualTypedDenialRows=18,actualRetainedNamed=188,actualPriorNamed=174,actualCurrentSourceV04Named=14,actualPriorNativeRawRows=304,official=official(root),prior=PRIOR['origin'],priorMap=info((HERE/'prior-r91-retained.json').read_bytes()),actualNativeRuntime=True,oracleRuntime=False,historicalNativeRerun=False)

def receipt_bytes(root):return(json.dumps(verify(root),sort_keys=True,indent=2)+'\n').encode()
def manifest(root):
    entries=list(root.iterdir());assert len(entries)==len(ARTIFACT_NAMES)==93 and {p.name for p in entries}==ARTIFACT_NAMES
    assert all(p.is_file()and not p.is_symlink()for p in entries)
    raw={p.name:p.read_bytes()for p in entries};listed={}
    for line in raw['SHA256SUMS'].decode('ascii').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)',line);assert m and m[2]not in listed;listed[m[2]]=m[1]
    assert len(listed)==92 and listed=={k:info(v)['sha256']for k,v in raw.items()if k!='SHA256SUMS'}
    assert raw['runner.exit']==raw['verify.exit']==raw['verify.tee.exit']==b'0\n'
    assert raw['verify.log']==receipt_bytes(root)
    return dict(manifestRows=92,artifactMembers=93,literalReceiptReplay=True,receipt=info(raw['verify.log']),allExpectationsVerified=True)
if __name__=='__main__':
    if len(sys.argv)==2:sys.stdout.buffer.write(receipt_bytes(Path(sys.argv[1])))
    else:
        assert len(sys.argv)==3 and sys.argv[1]=='--manifest'
        print(json.dumps(manifest(Path(sys.argv[2])),sort_keys=True))
