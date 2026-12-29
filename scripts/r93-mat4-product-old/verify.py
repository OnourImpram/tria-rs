#!/usr/bin/env python3
"""R93 actual old complete direct matrix/scene raw, retained prior actual and source."""
import hashlib,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
EXPECTED=json.loads((HERE/'expected.json').read_bytes())
SOURCE=json.loads((HERE/'source-pins.json').read_bytes())
PRIOR=json.loads((HERE/'prior-r92-retained.json').read_bytes())
OFFICIAL=json.loads((HERE/'official-source-pins.json').read_bytes())
PROFILES=('debug','release')
PAST=('mat3','look-at','r90_bounding_sphere','r89-quaternion','r88-homogeneous','numerics','quat','camera-lib','camera-picking','camera-multiview','v04')
SCENE=('hierarchy','r54_duplicate_subtree','r56_batch_reparent','r56_batch_reparent_legacy')
GROUPS=PAST+SCENE
CAPTURES=['versions','source','oracle','fetch']+[p+'-'+g for p in PROFILES for g in ('compile','mat4',*GROUPS)]+['verify']
ARTIFACT_NAMES={n+s for n in CAPTURES for s in ('.log','.exit','.tee.exit')}|{'official-source.json','official.stdout','official.stderr','official.exit','runner.exit','SHA256SUMS'}
assert len(CAPTURES)==39 and len(ARTIFACT_NAMES)==123
SUMMARY=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [^\r\n]+$',re.M)
TEST_LINE=re.compile(r'^test ([^\s]+) \.\.\. (ok|FAILED|ignored(?:, [^\r\n]+)?)$',re.M)
BOOTSTRAP_ERROR=re.compile(r'^error\[E\d+\]:|^error: could not compile|^error: failed to (?:download|resolve|select)|^error: no matching package',re.M)
PREFIXES=('R88_','R89_','R90_','R91_','R92_','R93_')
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
def summary(t,wanted,filtered=0):
    rows=SUMMARY.findall(t);assert len(rows)==1
    k,a,b,i,m,f=rows[0];passed=sum(v=='ok'for v in wanted.values());failed=sum(v=='FAILED'for v in wanted.values())
    assert (k,int(a),int(b),int(i),int(m),int(f))==('FAILED'if failed else 'ok',passed,failed,0,0,filtered)
    named=TEST_LINE.findall(t);assert len(named)==len(wanted) and len({n for n,_ in named})==len(named) and dict(named)==wanted
    assert re.findall(r'(?m)^running (\d+) tests?$',t)==[str(len(wanted))]
    return dict(status=k,passed=passed,failed=failed,ignored=0,measured=0,filtered=filtered,actualNamed=[list(x)for x in named])
# The independent exact Fraction oracle supplies every word and typed outcome.
# Construct Rust Debug grammar literally; no permissive parser or skipped fields.
def boolean(v):assert type(v)is bool;return str(v).lower()
def integer(v):assert type(v)is int and v>=0;return str(v)
def arr(v):return '['+', '.join(map(integer,v))+']'
def words(v,n=16):assert len(v)==n and all(type(x)is int and 0<=x<=0xffffffff for x in v);return arr(v)
def opt(v):return 'None' if v is None else 'Some('+integer(v)+')'
def tup(*items):return '('+', '.join(items)+')'
def seq(items):return '['+', '.join(items)+']'
def result(v,fmt):
    assert set(v) in ({'ok'},{'err'}),v
    if 'err'in v:assert v['err']=='InvalidTransform';return 'Err(InvalidTransform)'
    return 'Ok('+fmt(v['ok'])+')'
def unit(v):assert v is None;return '()'
def auth(v):
    return seq(tup(integer(i),opt(p),arr(ch),json.dumps(n,ensure_ascii=True),boolean(vis),words(tr,10),words(w))for i,p,ch,n,vis,tr,w in v)
def world_rows(v):return seq(tup(integer(i),opt(p),words(w),boolean(vis))for i,p,w,vis in v)
def matrices(v):return seq(tup(integer(i),words(w))for i,w in v)
def world_fields(v):
    assert set(v)=={'single','snapshot','matrices','visitExit','visitRows'}
    return [('single',seq(result(x,words)for x in v['single'])),('snapshot',result(v['snapshot'],world_rows)),('matrices',result(v['matrices'],matrices)),('visit_exit',result(v['visitExit'],unit)),('visit_rows',world_rows(v['visitRows']))]
def struct(name,values):return name+' { '+', '.join(k+': '+v for k,v in values)+' }'
def world(v):return struct('WorldObservation',world_fields(v))
def pairs(v):return seq(tup(integer(a),integer(b))for a,b in v)
def dup(v):
    assert set(v)=={'mapping','authored','world','revisionChanged','roots','len'}
    return struct('DuplicateObservation',[('mapping',result(v['mapping'],pairs)),('authored',auth(v['authored'])),('world',world(v['world'])),('revision_changed',boolean(v['revisionChanged'])),('roots',arr(v['roots'])),('len',integer(v['len']))])
def marker(prefix,name,values):return prefix+' '+name+' '+ ' '.join(k+'='+v for k,v in values)
def expected_target():
    raw={};red={};named={}
    for r in EXPECTED['direct']:
        n=r['name'];old=words(r['legacy']);required=words(r['required'])
        raw[('PRODUCT',n)]=marker('R93_MAT4_PRODUCT',n,[('lhs',words(r['lhs'])),('rhs',words(r['rhs'])),('legacy',old),('actual',old),('operator',old),('required',required)])
        if r['classification']=='recover':
            test='r93_'+n;named[test]='FAILED';red[test]=('PRODUCT',n,old,required)
    world_cases=[*EXPECTED['world'],EXPECTED['overflowWorld']]
    for r in world_cases:
        n=r['name'];old=r['old'];a=auth(r['authored'])
        raw[('WORLD',n)]=marker('R93_MAT4_WORLD',n,[('authored_before',a),('authored_after',a),('rev_same','true'),*world_fields(old)])
        if r['classification']=='recover':
            test='r93_scene_'+n;named[test]='FAILED';red[test]=('WORLD',n,world(old),world(r['required']))
    for r in EXPECTED['duplicate']:
        n=r['name'];v=r['old']
        raw[('DUPLICATE',n)]=marker('R93_MAT4_DUPLICATE',n,[('authored_before',auth(r['authoredBefore'])),('before_world',world(r['beforeWorld'])),('mapping',result(v['mapping'],pairs)),('authored_after',auth(v['authored'])),('after_world',world(v['world'])),('revision_changed',boolean(v['revisionChanged'])),('roots',arr(v['roots'])),('len',integer(v['len']))])
        if r['classification']=='recover':
            test='r93_scene_duplicate_finite';named[test]='FAILED';red[test]=('DUPLICATE',n,dup(v),dup(r['required']))
    for n in ('r93_retained_finite_products','r93_retained_nonfinite_products','r93_retained_ordinary_world','r93_retained_scene_denials'):named[n]='ok'
    assert len(raw)==22 and len(red)==9 and len(named)==13 and EXPECTED['runtimeExpectations']==dict(allRawRowsPerProfile=22,directRows=16,duplicateRows=2,healthy=4,officialCases=7,oldRed=9,sceneWorldRows=4)
    return raw,red,named
RAW,RED,NAMES=expected_target()
def target(t):
    assert not BOOTSTRAP_ERROR.search(t)
    s=summary(t,NAMES)
    lines=[l for l in t.splitlines()if l.startswith('R93_')]
    assert len(lines)==len(set(lines))==22 and set(lines)==set(RAW.values()),'every complete actual direct/scene raw row must be literal'
    assert t.count('panicked at ')==9 and len(re.findall(r'R93_MAT4_(?:PRODUCT|WORLD|DUPLICATE)_REQUIRED ',t))==9
    for test,(kind,name,left,right) in RED.items():
        assert len(re.findall(r"thread '"+re.escape(test)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r93_mat4_product\.rs:\d+:\d+:",t))==1,test
        wanted='assertion '+chr(96)+'left == right'+chr(96)+' failed: R93_MAT4_'+kind+'_REQUIRED '+name
        assert t.count(wanted)==1,test
        f=re.search(re.escape(wanted)+r'\n\s*left: ([^\n]+)\n\s*right: ([^\n]+)',t)
        assert f and (f[1],f[2])==(left,right),test
        assert re.search(r'(?m)^    '+re.escape(test)+r'$',t),test
    return dict(summary=s,raw=lines,directRows=16,worldRows=4,duplicateRows=2)
def canon_nan_word(x):return 0x7fc00000 if x&0x7f800000==0x7f800000 and x&0x7fffff else x
def norm_marker(s):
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
    if group in SCENE:
        names=PRIOR['currentSceneSourceNamed'][group];s=summary(t,{n:'ok'for n in names})
        assert not any(l.startswith(PREFIXES)for l in t.splitlines())
        return dict(summary=s,raw=[],currentSourceNamed=True,priorRaw=False)
    pr=PRIOR['profiles'][p][group]
    s=summary(t,dict(pr['actualNamed']),pr['filtered']);assert s['actualNamed']==pr['actualNamed']and s['passed']==pr['passed']
    raw=[l for l in t.splitlines()if l.startswith(PREFIXES)]
    assert len(raw)==len(pr['raw'])==len(set(raw))and list(map(norm_marker,raw))==list(map(norm_marker,pr['raw'])),(p,group,'prior literal actual rows')
    return dict(summary=s,raw=raw,priorRaw=True)
def zero_normal(v):return [x if x&0x7fffffff else 0 for x in v]
def official(root):
    source=strict((root/'official-source.json').read_bytes());assert source=={k:OFFICIAL[k]for k in ('tar','modules','version','revision','scope')}
    exact_exit(root/'official.exit',0);assert (root/'official.stderr').read_bytes()==b''
    lines=(root/'official.stdout').read_bytes().splitlines();assert len(lines)==8 and lines[-1]==b'R93_OFFICIAL_MAT4_FINISHED 7'
    prefix=b'R93_OFFICIAL_MAT4 ';rows=[]
    for line,e in zip(lines[:-1],OFFICIAL['cases'],strict=True):
        assert line.startswith(prefix);r=strict(line[len(prefix):]);assert set(r)=={'name','lhs','rhs','product','revision'}
        assert r['name']==e['name'] and r['revision']=='188'and r['lhs']==e['lhs'] and r['rhs']==e['rhs']
        words(r['product']);assert zero_normal(r['product'])==zero_normal(e['required'])
        rows.append(r)
    return dict(rows=rows,source=source,stdout=info((root/'official.stdout').read_bytes()),scope=OFFICIAL['scope'])
def verify(root):
    t,sh=log(root,'source',0);src=strict(t)
    assert SOURCE['status']=='bound_exact_accepted_main_and_canonical'
    assert src['classification']=='actual_old_exact_focused_source'and src['actualHostedSource']is True
    for k,v in (('base','acceptedBase'),('baseTree','acceptedBaseTree'),('canonical','canonical'),('canonicalTree','canonicalTree'),('acceptedQualityRun','acceptedQualityRun')):assert src[k]==SOURCE[v]
    f0=SOURCE['fixture'];files={**SOURCE['baseFiles'],f0['path']:{k:v for k,v in f0.items()if k!='path'}}
    assert src['focusedClosure']==SOURCE['projectedCanonicalClosure']and src['focusedFiles']==files and src['fixture']==f0 and src['historicalPrior']==PRIOR['source']
    assert re.fullmatch('[0-9a-f]{40}',src['helper'])and re.fullmatch('[0-9a-f]{40}',src['helperTree'])
    if 'GITHUB_SHA'in os.environ:assert src['helper']==os.environ['GITHUB_SHA']
    v,vh=log(root,'versions',0);assert 'rustc 1.101.0 'in v and 'cargo 1.101.0 'in v and 'rustfmt 'in v and 'clippy 'in v
    assert re.search(r'^v24\.22\.3$',v,re.M)and re.search(r'^Python 3\.\d+\.\d+',v,re.M)
    _,oh=log(root,'oracle',0);assert(root/'oracle.log').read_bytes()==(HERE/'expected.json').read_bytes()
    _,fh=log(root,'fetch',0);profiles={}
    for p in PROFILES:
        t,h=log(root,p+'-compile',0);assert 'Executable tests/r93_mat4_product.rs'in t and not SUMMARY.search(t)
        t0,h0=log(root,p+'-mat4',101);row=target(t0)
        groups={}
        for group in GROUPS:
            t,ginfo=log(root,p+'-'+group,0);groups[group]=dict(log=ginfo,exit=0,**retained(t,group,p))
        assert sum(g['summary']['passed']for g in groups.values())==123 and sum(len(g['raw'])for g in groups.values())==180
        profiles[p]=dict(compile=h,mat4=dict(log=h0,exit=101,**row),retained=groups)
    assert set(profiles['debug']['mat4']['raw'])==set(profiles['release']['mat4']['raw'])
    return dict(classification='actual_r93_mat4_old_runtime_red_and_healthy_complete',source=src,setup=dict(source=sh,versions=vh,oracle=oh,fetch=fh),profiles=profiles,actualRuntimeRed=18,actualHealthy=8,actualRawRows=44,actualDirectRows=32,actualWorldRows=8,actualDuplicateRows=4,actualRetainedNamed=246,actualPriorNamed=214,actualCurrentSceneNamed=32,actualPriorNativeRawRows=360,official=official(root),prior=PRIOR['origin'],priorMap=info((HERE/'prior-r92-retained.json').read_bytes()),actualNativeRuntime=True,oracleRuntime=False,historicalNativeRerun=False)
def receipt_bytes(root):return(json.dumps(verify(root),sort_keys=True,indent=2)+'\n').encode()
def manifest(root):
    entries=list(root.iterdir());assert len(entries)==len(ARTIFACT_NAMES)==123 and {p.name for p in entries}==ARTIFACT_NAMES
    assert all(p.is_file()and not p.is_symlink()for p in entries)
    raw={p.name:p.read_bytes()for p in entries};listed={}
    for line in raw['SHA256SUMS'].decode('ascii').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)',line);assert m and m[2]not in listed;listed[m[2]]=m[1]
    assert len(listed)==122 and listed=={k:info(v)['sha256']for k,v in raw.items()if k!='SHA256SUMS'}
    assert raw['runner.exit']==raw['verify.exit']==raw['verify.tee.exit']==b'0\n'
    assert raw['verify.log']==receipt_bytes(root)
    return dict(manifestRows=122,artifactMembers=123,literalReceiptReplay=True,receipt=info(raw['verify.log']),allExpectationsVerified=True)
if __name__=='__main__':
    if len(sys.argv)==2:sys.stdout.buffer.write(receipt_bytes(Path(sys.argv[1])))
    else:
        assert len(sys.argv)==3 and sys.argv[1]=='--manifest'
        print(json.dumps(manifest(Path(sys.argv[2])),sort_keys=True))
