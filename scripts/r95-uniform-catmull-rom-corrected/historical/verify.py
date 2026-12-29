#!/usr/bin/env python3
"""R95 prospective strict old final-assertion, complete raw and retained proof (unbound)."""
import argparse, ast, json, math, re, struct, hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
E=json.loads((HERE/'expected.json').read_bytes())
PR=json.loads((HERE/'prior-r94.json').read_bytes())
P=json.loads((HERE/'source-pins.json').read_bytes())
PROFILES=('debug','release')
GROUPS=('plane','mat4','mat3','look-at','r90_bounding_sphere','r89-quaternion','r88-homogeneous','numerics','quat','camera-lib','camera-picking','camera-multiview','v04','hierarchy','r54_duplicate_subtree','r56_batch_reparent','r56_batch_reparent_legacy')
CONSUMERS=('r80_sampled_tube_transport','r82_path_extrusion_transport')
CAPTURES=('versions','source','oracle','fetch',*(f'{p}-{g}'for p in PROFILES for g in ('compile','curve',*GROUPS,*CONSUMERS)),'verify')
assert len(CAPTURES)==47
SUMMARY=re.compile(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$')
TEST_LINE=re.compile(r'(?m)^test (\S+) \.\.\. (ok|FAILED|ignored)$')
BOOTSTRAP=re.compile(r'(?m)^(?:error\[E\d+\]|error: (?:could not compile|failed to|no matching package|could not find|no test target|invalid value)|fatal:|thread .+ panicked at .*cargo/)')
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def value(x):return struct.unpack('<f',struct.pack('<I',x))[0]
def summary(t,names,filtered=0):
    assert not BOOTSTRAP.search(t)
    rows=SUMMARY.findall(t);assert len(rows)==1,rows
    k,a,b,i,m,f=rows[0];pa=sum(v=='ok'for v in names.values());fa=sum(v=='FAILED'for v in names.values());ig=sum(v=='ignored'for v in names.values())
    assert (k,int(a),int(b),int(i),int(m),int(f))==('FAILED'if fa else'ok',pa,fa,ig,0,filtered),rows
    named=TEST_LINE.findall(t);assert len(named)==len(names)and len({n for n,_ in named})==len(named)and dict(named)==names
    assert re.findall(r'(?m)^running (\d+) tests?$',t)==[str(len(names))]
    return dict(status=k,passed=pa,failed=fa,ignored=ig,measured=0,filtered=filtered,actualNamed=[list(x)for x in named])
def sample_words(old):
    q=E['tube'];points=q['legacyPoints']if old else q['points'];tangent=q['legacyTangent']if old else q['tangent']
    fields=dict(points=points,trait_points=points,tangents=[tangent]*5,trait_tangents=[tangent]*5,single=[points[0]],empty_count=0,arc=0x7fc00000 if old else q['authored'][1][1])
    return 'SampleWords { '+', '.join(f'{k}: {v}'for k,v in fields.items())+' }'
def point_expected():
    raw={};red={};names={}
    for r in E['rows']:
        n=r['name'];old=r['legacy'];want=r['required'];p=r['points'];raw[n]=f"R95_CURVE_POINT {n} points_before={p} points_after={p} closed={str(r['closed']).lower()} kind={r['kind']} tension={r['tension']} t={r['t']} legacy={old} actual={old} compared={old} required={want}"
        assert r['red']==(old!=want)
        if r['red']:
            name='r95_curve_'+n;names[name]='FAILED';red[name]=('R95_CURVE_REQUIRED '+n,str(old),str(want))
    for n in ('r95_curve_retained_uniform','r95_curve_retained_nonuniform','r95_curve_retained_unavailable','r95_curve_retained_typed_inputs'):
        names[n]='ok'
    names['r95_curve_samples_and_tangents']='FAILED';names['r95_curve_tube_consumer']='FAILED'
    q=E['tube'];p=q['authored'];old=sample_words(True);want=sample_words(False)
    raw['samples']=f"R95_CURVE_SAMPLES points_before={p} points_after={p} parameters={q['parameters']} legacy={old} actual={old} required={want}"
    red['r95_curve_samples_and_tangents']=('R95_CURVE_SAMPLES_REQUIRED',old,want)
    typed='R95_CURVE_TYPED constructors=[InsufficientPoints { min: 2, got: 0 }, InsufficientPoints { min: 2, got: 1 }, NonFiniteInput { context: "CatmullRomCurve3::new" }, NonFiniteInput { context: "CatmullRomCurve3::new" }] tensions=['+', '.join(['NonFiniteInput { context: "CatmullRomCurve3::with_tension" }']*3)+'] tube_errors=[InvalidPrimitive, InvalidPrimitive, InvalidPrimitive, InvalidPrimitive, InvalidPrimitive, TooManyVertices]'
    raw['typed']=typed
    assert len(raw)==40 and len(red)==12 and len(names)==17
    return raw,red,names
RAW,RED,NAMES=point_expected()
def tube_reference(line):
    q=E['tube'];p=q['authored'];prefix=f"R95_CURVE_TUBE points_before={p} points_after={p} radius={q['radius']} tubular=4 radial=4 legacy=Err(NonFiniteVertex) actual=Err(NonFiniteVertex) required="
    assert line.startswith(prefix)
    required=line.removeprefix(prefix)
    m=re.fullmatch(r'Ok\(MeshWords \{ vertices: (\[.*\]), indices: (\[.*\]), bounds: (\[.*\]), topology: TriangleList \}\)',required)
    assert m
    v,idx,bounds=map(ast.literal_eval,m.groups())
    assert len(v)==25 and all(len(row)==8 and all(type(a)is int and 0<=a<=0xffffffff and math.isfinite(value(a))for a in row)for row in v)
    assert idx==q['indices']and bounds==q['bounds']
    normal=[(0,0,-1),(-1,0,0),(0,0,1),(1,0,0),(0,0,-1)]
    radius=value(q['radius']);center=value(q['authored'][0][0])
    for i,row in enumerate(v):
        ring,j=divmod(i,5);n=normal[j]
        assert row[1]==q['points'][ring][1] and row[6:]==[q['parameters'][ring],q['parameters'][j]]
        pos=[value(a)for a in row[:3]];got=[value(a)for a in row[3:6]]
        assert abs((pos[0]-center)/radius-n[0])<=2e-6 and abs(pos[2]/radius-n[2])<=2e-6
        assert all(abs(a-b)<=2e-6 for a,b in zip(got,n))
    return required
def target(t):
    s=summary(t,NAMES)
    lines=[l for l in t.splitlines()if l.startswith('R95_CURVE_')]
    assert len(lines)==len(set(lines))==41
    tube=[l for l in lines if l.startswith('R95_CURVE_TUBE ')];assert len(tube)==1
    assert set(lines)-set(tube)==set(RAW.values())
    required=tube_reference(tube[0]);red={**RED,'r95_curve_tube_consumer':('R95_CURVE_TUBE_REQUIRED','Err(NonFiniteVertex)',required)}
    assert len(red)==13 and t.count('panicked at ')==13
    for test,(msg,left,right) in red.items():
        assert len(re.findall(r"thread '"+re.escape(test)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r95_uniform_catmull_rom\.rs:\d+:\d+:",t))==1,test
        want='assertion '+chr(96)+'left == right'+chr(96)+' failed: '+msg
        assert t.splitlines().count(want)==1,(test,want)
        m=re.search(re.escape(want)+r'\n\s*left: ([^\n]+)\n\s*right: ([^\n]+)',t)
        assert m and (m[1],m[2])==(left,right),test
        assert re.search(r'(?m)^    '+re.escape(test)+r'$',t),test
    return dict(summary=s,raw=lines,pointRows=38,samples=1,tube=1,typed=1)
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
    assert 'panicked at 'not in t
    old=PR['profiles'][p][k];prev=old['summary'];names=dict(prev['actualNamed']);assert len(names)==len(prev['actualNamed'])and prev['failed']==0
    now=summary(t,names,prev['filtered']);assert now==prev,(p,k)
    rows=[l for l in t.splitlines()if re.match(r'^R(?:88|89|90|91|92|93|94)_',l)];assert len(rows)==len(old['raw'])and len(rows)==len(set(rows)),(p,k)
    assert list(map(norm_marker,rows))==list(map(norm_marker,old['raw'])),(p,k)
    return dict(summary=now,raw=rows,literal=rows==old['raw'],priorLog=old['log'])
R80_NAMES=('r80_prior_straight_frame','r80_prior_fine_circle_frame','r80_prior_exact_antipodal_sample','r80_prior_ordinary_spatial_frame','r80_prior_typed_denials','r80_desired_axis90_frame','r80_desired_mirror90_frame','r80_desired_near90_acute_frame','r80_desired_near90_obtuse_frame','r80_desired_near180_frame','r80_desired_near180_wide_dot_rounds')
R82_NAMES=('r82_prior_cardinal_and_antipodal_sections','r82_prior_initial_vertical_and_zero_tangent','r82_prior_ordinary_acute_spatial_section','r82_prior_typed_denials','r82_desired_negative_quarter_section_phase','r82_desired_near_antipodal_section_phase')
def consumer_retained(t,k):
    assert 'panicked at 'not in t
    is80=k==CONSUMERS[0];prefix='R80_TUBE_'if is80 else'R82_SWEEP_'
    names=R80_NAMES if is80 else R82_NAMES;s=summary(t,dict.fromkeys(names,'ok'))
    rows=[l for l in t.splitlines()if l.startswith(prefix)]
    assert len(rows)==len(set(rows))==(257 if is80 else 396)
    cases=['straight','fine','anti','spatial','axis90','mirror90','near90acute','near90obtuse','near180','near180_wide_dot_rounds']if is80 else ['straight','positive_quarter','x_quarter','antipode','vertical_up','vertical_down','zero_tangent','acute_spatial','negative_quarter','near_antipode']
    for case in cases:
        a=[l for l in rows if re.match(re.escape(prefix)+r'\w+ case='+re.escape(case)+r'(?: |$)',l)]
        n=5 if is80 and case in ('fine','spatial')else 3
        counts={tag:sum(l.startswith(prefix+tag+' ')for l in a)for tag in ('CASE','INDEX','INPUT','VERTEX','BOUNDS','RESULT')}
        assert counts=={'CASE':1,'INDEX':1,'INPUT':n,'VERTEX':5*n if is80 else 32,'BOUNDS':1,'RESULT':1},(k,case,counts)
        assert a[-1]==f'{prefix}RESULT case={case} '+('geometry=true phase=true'if is80 else'geometry=true point_mismatch=0 normal_mismatch=0')
    assert len([l for l in rows if l.startswith(prefix+'DENIAL ')])==(12 if is80 else 6)
    if is80:assert rows.count(prefix+'DENIAL_RESULT invalid_preflight_calls=0 center_point_calls=3 center_tangent_calls=4')==1
    return dict(summary=s,raw=rows,scope='current same-host frozen fixture and full raw; no historical raw equality claimed')
def log(out,name,status):
    assert (out/(name+'.exit')).read_bytes()==f'{status}\n'.encode()and (out/(name+'.tee.exit')).read_bytes()==b'0\n',(name,status)
    raw=(out/(name+'.log')).read_bytes();assert raw;t=raw.decode();assert not BOOTSTRAP.search(t)
    return t,info(raw)
def official(out):
    assert (out/'official.exit').read_bytes()==b'0\n'and (out/'official.stderr').read_bytes()==b''
    s=json.loads((out/'official-source.json').read_bytes());assert s['version']=='0.188.0'and s['revision']=='188'and s['tar']==P['officialTar']and s['modules']==P['officialModules']
    rows=[json.loads(x)for x in (out/'official.stdout').read_text().splitlines()]
    expected=[('constant_start',[[2,-3,4],[2,-3,4]],False,.5,0,[2,-3,4]),('constant_middle',[[2,-3,4],[2,-3,4]],False,.5,.5,[2,-3,4]),('constant_end',[[2,-3,4],[2,-3,4]],False,.5,1,[2,-3,4]),('opposite_quarter',[[-4,0,0],[4,0,0]],False,.5,.25,[-2,0,0]),('opposite_middle',[[-4,0,0],[4,0,0]],False,.5,.5,[0,0,0]),('closed_first_half',[[4,0,0],[2,0,0],[-4,0,0],[2,0,0]],True,.5,.125,[3.5,0,0]),('closed_wrap_half',[[4,0,0],[2,0,0],[-4,0,0],[2,0,0]],True,.5,.875,[3.5,0,0]),('closed_custom_tension',[[4,0,0],[2,0,0],[-4,0,0],[2,0,0]],True,.25,.125,[3.25,0,0]),('closed_join',[[4,0,0],[2,0,0],[-4,0,0],[2,0,0]],True,.5,1,[4,0,0])]
    assert len(rows)==len(expected)==9
    for r,(name,points,closed,tension,t,point) in zip(rows,expected,strict=True):assert r==dict(name=name,points=points,closed=closed,tension=tension,t=t,actual=point,expected=point)
    return dict(source=s,rows=rows,scope='selected ordinary uniform only, not f32 extreme or nonuniform parity')
def verify(out):
    assert P['status']=='bound_exact_accepted_main_and_canonical'
    setup={}
    for g in ('versions','source','oracle','fetch'):
        t,h=log(out,g,0);setup[g]=h
        if g=='versions':assert 'rustc 1.101.0'in t and 'cargo 1.101.0'in t and 'v24.22.3'in t and 'Python 3.12.'in t
    assert (out/'oracle.log').read_bytes()==(HERE/'expected.json').read_bytes()
    src=json.loads((out/'source.log').read_bytes());assert src['classification']=='actual_r95_old_exact_focused_source'and src['scope']['closure']==P['projectedCanonicalClosure']and src['prior']['members']==129 and src['prior']['manifestRows']==128 and src['historicalNativeRerun']is False
    profiles={}
    for p in PROFILES:
        t,h=log(out,p+'-compile',0);assert 'Finished'in t and len(re.findall(r'(?m)^\s*Executable .*r95_uniform_catmull_rom[^\n]*$',t))==1 and 'test result:'not in t
        t,g=log(out,p+'-curve',101);now=target(t);now['log']=g
        groups={}
        for k in GROUPS:
            t,g=log(out,p+'-'+k,0);groups[k]={**retained(t,p,k),'log':g}
        assert sum(v['summary']['passed']for v in groups.values())==150 and sum(len(v['raw'])for v in groups.values())==249
        consumer={}
        for k in CONSUMERS:
            t,g=log(out,p+'-'+k,0);consumer[k]={**consumer_retained(t,k),'log':g}
        assert sum(v['summary']['passed']for v in consumer.values())==17 and sum(len(v['raw'])for v in consumer.values())==653
        profiles[p]=dict(compile=h,curve=now,retained=groups,consumers=consumer)
    assert profiles['debug']['curve']['raw']==profiles['release']['curve']['raw']
    for k in GROUPS:assert list(map(norm_marker,profiles['debug']['retained'][k]['raw']))==list(map(norm_marker,profiles['release']['retained'][k]['raw']))
    for k in CONSUMERS:assert profiles['debug']['consumers'][k]['raw']==profiles['release']['consumers'][k]['raw']
    return dict(classification='actual_r95_uniform_catmull_rom_old_final_assertion_red_and_retained_complete',actualNativeRuntime=True,oldRuntimeRed=26,healthy=8,rawRows=82,retainedNamed=334,retainedRaw=1804,source=src,setup=setup,profiles=profiles,official=official(out),historicalNativeRerun=False)
def manifest(out):
    names={f'{g}.{x}'for g in CAPTURES for x in ('log','exit','tee.exit')}|{'official.stdout','official.stderr','official.exit','official-source.json','runner.exit','SHA256SUMS'}
    files=list(out.iterdir());assert len(names)==147 and {p.name for p in files}==names and all(p.is_file()and not p.is_symlink()for p in files)
    rows={}
    for l in (out/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)',l);assert m and m[2]not in rows;rows[m[2]]=m[1]
    assert len(rows)==146 and rows=={p.name:info(p.read_bytes())['sha256']for p in files if p.name!='SHA256SUMS'}
    assert (out/'runner.exit').read_bytes()==(out/'verify.exit').read_bytes()==(out/'verify.tee.exit').read_bytes()==b'0\n'
    got=verify(out);raw=(json.dumps(got,sort_keys=True,indent=2)+'\n').encode();assert raw==(out/'verify.log').read_bytes()
    return dict(classification='actual_r95_old_manifest_hard_join',members=147,manifestRows=146,receipt=info(raw),literalReceiptReplay=True,oldRed=26,healthy=8,raw=82,retainedNamed=334,retainedRaw=1804)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path,nargs='?');ap.add_argument('--manifest',type=Path);a=ap.parse_args();assert (a.out is None)!=(a.manifest is None)
    print(json.dumps(manifest(a.manifest)if a.manifest else verify(a.out),sort_keys=True,indent=None if a.manifest else 2))
