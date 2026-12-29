#!/usr/bin/env python3
"""Strict R94 old runtime/red, exact prior selected actual retention and manifest."""
import argparse, collections,hashlib,json,re,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
E=json.loads((HERE/'expected.json').read_bytes());PR=json.loads((HERE/'prior-r93-actual.json').read_bytes());P=json.loads((HERE/'source-pins.json').read_bytes())
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
PROFILES=('debug','release');GROUPS=('mat4','mat3','look-at','r90_bounding_sphere','r89-quaternion','r88-homogeneous','numerics','quat','camera-lib','camera-picking','camera-multiview','v04','hierarchy','r54_duplicate_subtree','r56_batch_reparent','r56_batch_reparent_legacy')
CAPTURES=('versions','source','oracle','fetch',*(f'{p}-{g}'for p in PROFILES for g in ('compile','plane',*GROUPS)),'verify');assert len(CAPTURES)==41
SUMMARY=re.compile(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$')
TEST_LINE=re.compile(r'(?m)^test (\S+) \.\.\. (ok|FAILED|ignored)$')
BOOTSTRAP=re.compile(r'(?m)^(?:error\[E\d+\]|error: (?:could not compile|failed to|no matching package|could not find|no test target|invalid value)|fatal:|thread .+ panicked at .*cargo/)')
def word(v):assert type(v)is int and 0<=v<=0xffffffff;return str(v)
def arr(v,n):
    assert len(v)==n;return '['+', '.join(map(word,v))+']'
def option(v):return 'None'if v is None else 'Some('+word(v)+')'
def plane(v):
    if set(v)=={'plane'}:return 'Plane('+arr(v['plane'],4)+')'
    assert set(v)=={'error','context'}and v['error']in ('NonFiniteInput','DegenerateInput','InvalidRange')and v['context']in ('Plane::from_point_normal','Plane::new')
    return 'Error('+v['error']+' { context: '+json.dumps(v['context'])+' })'
def target_expected():
    raw={};red={};names={}
    for kind in ('ctor','new','distance','ray'):
        for r in E[kind]:
            name=r['name'];fmt=plane if kind in ('ctor','new')else option if kind=='ray'else word;legacy=fmt(r['legacy']);required=fmt(r['required'])
            fields=[]
            if kind in ('ctor','new'):
                fields=[('normal',arr(r['normal'],3)),('point',arr(r['point'],3))if kind=='ctor'else('d',word(r['d']))]
            elif kind in ('distance','ray'):
                b=arr([*r['normal'],r['d']],4);fields=[('plane_before',b),('plane_after',b)]
                if kind=='distance':fields+=[('point',arr(r['point'],3))]
                else:fields+=[('origin',arr(r['origin'],3)),('direction',arr(r['direction'],3)),('legacy_numerator',word(r['legacyNumerator'])),('legacy_denominator',word(r['legacyDenominator']))]
            prefix='R94_PLANE_'+kind.upper();raw[name]=prefix+' '+name+' '+' '.join(k+'='+v for k,v in [*fields,('legacy',legacy),('actual',legacy),('required',required)])
            assert r['red']==(legacy!=required)
            if r['red']:
                test='r94_plane_'+name;assert test not in names;names[test]='FAILED';red[test]=(prefix+'_REQUIRED '+name,legacy,required)
    for n in ('r94_plane_retained_constructor_and_new','r94_plane_retained_distance','r94_plane_retained_ray'):names[n]='ok'
    assert len(raw)==47 and len(names)==14 and len(red)==11
    return raw,red,names
RAW,RED,NAMES=target_expected()
def summary(t,names,filtered=0):
    assert not BOOTSTRAP.search(t)
    rows=SUMMARY.findall(t);assert len(rows)==1,rows
    k,a,b,i,m,f=rows[0];pa=sum(v=='ok'for v in names.values());fa=sum(v=='FAILED'for v in names.values());ig=sum(v=='ignored'for v in names.values())
    assert (k,int(a),int(b),int(i),int(m),int(f))==('FAILED'if fa else'ok',pa,fa,ig,0,filtered),rows
    named=TEST_LINE.findall(t);assert len(named)==len(names)and len({n for n,_ in named})==len(named)and dict(named)==names
    assert re.findall(r'(?m)^running (\d+) tests?$',t)==[str(len(names))]
    return dict(status=k,passed=pa,failed=fa,ignored=ig,measured=0,filtered=filtered,actualNamed=[list(x)for x in named])
def target(t):
    s=summary(t,NAMES)
    lines=[l for l in t.splitlines()if l.startswith('R94_PLANE_')]
    assert len(lines)==len(set(lines))==47 and set(lines)==set(RAW.values()),'all exact raw target observations required'
    assert t.count('panicked at ')==11 and len(re.findall(r'R94_PLANE_(?:CTOR|DISTANCE|RAY)_REQUIRED ',t))==11
    for test,(msg,left,right) in RED.items():
        assert len(re.findall(r"thread '"+re.escape(test)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r94_plane_finite\.rs:\d+:\d+:",t))==1,test
        want='assertion '+chr(96)+'left == right'+chr(96)+' failed: '+msg
        assert t.splitlines().count(want)==1,test
        m=re.search(re.escape(want)+r'\n\s*left: ([^\n]+)\n\s*right: ([^\n]+)',t);assert m and (m[1],m[2])==(left,right),test
        assert re.search(r'(?m)^    '+re.escape(test)+r'$',t),test
    return dict(summary=s,raw=lines,ctor=10,new=5,distance=14,ray=18)
# Preserve all user-authored input words, actual successful values, signed zero,
# and typed outcomes. Only prior diagnostic result fields explicitly identified
# as NaN observations can canonicalize a NaN payload/sign.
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
def retained(t,p,k):
    assert 'panicked at ' not in t
    g=PR['profiles'][p][k];prev=g['summary'];names=dict(prev['actualNamed']);assert len(names)==len(prev['actualNamed'])and prev['failed']==0
    now=summary(t,names,prev['filtered']);assert now==prev,(p,k,'named and ordered exact')
    rows=[l for l in t.splitlines()if re.match(r'^R(?:88|89|90|91|92|93)_',l)];assert len(rows)==len(g['raw'])and len(rows)==len(set(rows)),(p,k)
    assert list(map(norm_marker,rows))==list(map(norm_marker,g['raw'])),(p,k,'retained complete normalized raw')
    return dict(summary=now,raw=rows,literal=rows==g['raw'],priorLog=g['log'])
def official(out):
    assert (out/'official.exit').read_bytes()==b'0\n'and (out/'official.stderr').read_bytes()==b''
    src=json.loads((out/'official-source.json').read_bytes())
    assert src['version']=='0.188.0'and src['revision']=='188'and src['tar']==PR['officialTar']and len(src['modules'])==6
    assert set(src['modules'])=={'package/package.json','package/build/three.core.js','package/build/three.module.js','package/src/math/Plane.js','package/src/math/Ray.js','package/src/math/Vector3.js'}
    for n,v in src['modules'].items():
        assert type(v['bytes'])is int and v['bytes']>0 and re.fullmatch('[0-9a-f]{64}',v['sha256'])
        if n in PR['officialModules']:assert v==PR['officialModules'][n]
    raw=(out/'official.stdout').read_text().splitlines();rows=[json.loads(l)for l in raw]
    want=[('constructor_ordinary_point','ctor'),('constructor_negative_axis','ctor'),('distance_ordinary_positive','distance'),('distance_ordinary_negative','distance'),('ray_ordinary','ray'),('ray_parallel','ray')]
    assert len(rows)==len(want)==6
    def val(x):return struct.unpack('>f',struct.pack('>I',x))[0]
    for row,(name,k) in zip(rows,want,strict=True):
        assert set(row)=={'name','value'}and row['name']==name
        case=next(x for x in E[k]if x['name']==name);assert not case['red']
        expected=case['required'];expected=([val(x)for x in expected['plane']]if k=='ctor'else None if expected is None else val(expected))
        assert row['value']==expected,(name,row,expected)
    return {'rows':rows,'source':src,'scope':'ordinary represented only; no epsilon/extreme parity'}
def log(out,name,status):
    assert (out/(name+'.exit')).read_bytes()==f'{status}\n'.encode()and (out/(name+'.tee.exit')).read_bytes()==b'0\n',(name,status)
    raw=(out/(name+'.log')).read_bytes();assert raw
    t=raw.decode('utf-8');assert not BOOTSTRAP.search(t),name
    return t,info(raw)
def verify(out):
    setup={}
    for g in ('versions','source','oracle','fetch'):
        t,h=log(out,g,0);setup[g]=h
        if g=='versions':assert 'rustc 1.101.0' in t and 'cargo 1.101.0' in t and 'v24.22.3' in t and 'Python 3.12.' in t
    assert (out/'oracle.log').read_bytes()==(HERE/'expected.json').read_bytes()
    src=json.loads((out/'source.log').read_bytes());assert src['classification']=='actual_r94_old_exact_focused_source'and src['scope']['closure']==P['projectedCanonicalClosure']and src['scope']['files'][P['fixture']['path']]=={k:v for k,v in P['fixture'].items()if k!='path'} and src['prior']['members']==123 and src['prior']['manifestRows']==122 and src['historicalNativeRerun']is False
    assert src['prior']['artifact']==18138808168 and src['prior']['independentReceipt']==PR['productionIndependentReceipt']
    profiles={}
    for p in PROFILES:
        t,h=log(out,p+'-compile',0);assert 'Finished' in t and len(re.findall(r'(?m)^\s*Executable .*r94_plane_finite[^\n]*$',t))==1 and 'test result:'not in t
        t,g=log(out,p+'-plane',101);now=target(t);now['log']=g
        groups={}
        for k in GROUPS:
            t,g=log(out,p+'-'+k,0);groups[k]={**retained(t,p,k),'log':g}
        assert sum(v['summary']['passed']for v in groups.values())==136 and sum(len(v['raw'])for v in groups.values())==202
        profiles[p]={'compile':h,'plane':now,'retained':groups}
    assert profiles['debug']['plane']['raw']==profiles['release']['plane']['raw']
    for k in GROUPS:assert list(map(norm_marker,profiles['debug']['retained'][k]['raw']))==list(map(norm_marker,profiles['release']['retained'][k]['raw']))
    return dict(classification='actual_r94_plane_old_final_assertion_red_and_retained_complete',actualNativeRuntime=True,oldRuntimeRed=22,healthy=6,rawRows=94,retainedNamed=272,retainedRaw=404,source=src,setup=setup,profiles=profiles,official=official(out),historicalNativeRerun=False)
def manifest(out):
    names={f'{g}.{x}'for g in CAPTURES for x in ('log','exit','tee.exit')}|{'official.stdout','official.stderr','official.exit','official-source.json','runner.exit','SHA256SUMS'}
    files=list(out.iterdir());assert len(names)==129 and {p.name for p in files}==names and all(p.is_file()and not p.is_symlink()for p in files)
    rows={}
    for l in (out/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)',l);assert m and m[2]not in rows;m0,n=m.groups();rows[n]=m0
    assert len(rows)==128 and rows=={p.name:info(p.read_bytes())['sha256']for p in files if p.name!='SHA256SUMS'}
    assert (out/'runner.exit').read_bytes()==(out/'verify.exit').read_bytes()==(out/'verify.tee.exit').read_bytes()==b'0\n'
    got=verify(out);raw=(json.dumps(got,sort_keys=True,indent=2)+'\n').encode();assert raw==(out/'verify.log').read_bytes()
    return {'classification':'actual_r94_plane_old_manifest_hard_join','members':129,'manifestRows':128,'receipt':info(raw),'literalReceiptReplay':True,'oldRed':22,'healthy':6,'raw':94,'retainedNamed':272,'retainedRaw':404}
def selftest():
    head='running 14 tests\n'+'\n'.join(f'test {k} ... {v}'for k,v in NAMES.items())+'\n'+'\n'.join(RAW.values())+'\n'
    err='\n'.join(f"thread '{test}' (123) panicked at crates/tria/tests/r94_plane_finite.rs:168:5:\nassertion `left == right` failed: {m}\n  left: {l}\n right: {r}"for test,(m,l,r)in RED.items())
    tail='\n'+'\n'.join('    '+n for n in RED)+'\ntest result: FAILED. 3 passed; 11 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s\n'
    good=head+err+tail;assert target(good)['summary']['failed']==11
    bad=[good.replace(next(iter(RAW.values()))+'\n','',1),good+next(iter(RAW.values())),good.replace('left: '+next(iter(RED.values()))[1],'left: 0',1),good.replace('11 failed','10 failed',1),good.replace('R94_PLANE_CTOR_REQUIRED','UNRELATED_REQUIRED',1),good.replace('test '+next(iter(NAMES))+' ... FAILED','test '+next(iter(NAMES))+' ... ok',1),good+'\nerror[E0599]: missing\n']
    for t in bad:
        try:target(t)
        except AssertionError:pass
        else:raise AssertionError('tampered synthetic old accepted')
    for p in PROFILES:
        for k,g in PR['profiles'][p].items():
            a=g['summary'];t='running '+str(len(a['actualNamed']))+' tests\n'+'\n'.join(f'test {n} ... {v}'for n,v in a['actualNamed'])+'\n'+'\n'.join(g['raw'])+f"\ntest result: {a['status']}. {a['passed']} passed; {a['failed']} failed; {a['ignored']} ignored; {a['measured']} measured; {a['filtered']} filtered out; finished in 0.00s\n"
            assert retained(t,p,k)['literal']
    print('R94_PLANE_PURE_REHEARSAL_PASS raw=47 retained=202 per_profile named=136 intended_red=11 healthy=3 negative=7 actual_runtime=false')
def main():
    a=argparse.ArgumentParser();a.add_argument('out',type=Path,nargs='?');a.add_argument('--manifest',type=Path);a.add_argument('--self-test',action='store_true');p=a.parse_args()
    if p.self_test:assert p.out is None and p.manifest is None;selftest();return
    assert (p.out is None)!=(p.manifest is None)
    r=manifest(p.manifest)if p.manifest else verify(p.out)
    print(json.dumps(r,sort_keys=True,indent=None if p.manifest else 2))
if __name__=='__main__':main()
