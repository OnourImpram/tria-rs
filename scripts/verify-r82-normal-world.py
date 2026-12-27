#!/usr/bin/env python3
"""Fail closed on exact R82 authored normal-conversion old/corrected evidence."""
import argparse, hashlib, json, math, re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
MARK='# R82_NORMAL_WORLD '
SENTINEL='R82_NORMAL_WORLD_REQUIRED'
STATUS={'red':'confirmed_guarded_red','green':'no_gap_observed'}
TITLES=tuple((entry,title,case,healthy) for entry in ('CPU','GPU-capable CPU') for title,case,healthy in (
 ('retained authored hierarchy, point conversion and complete pixels','control',True),
 ('unit normal reflection shear translation and ownership','hierarchy',False),
 ('represented finite normal extremes without translation inverse','extremes',False),
 ('strict normal input packets owners and native denials','denials',False)))
NATIVE_NAMES=('r82_normal_world_native_existing_controls','r82_normal_world_native_reflection_shear_and_ownership','r82_normal_world_native_represented_extremes','r82_normal_world_native_fail_closed')
CONTROL='R82_NORMAL_WORLD_NATIVE legacy_points=5 native_normal_reference=5 hidden_group=true tangent_dots=2 translation_edit=true raw_point_pick=true complete_rgba=true glb_json_exact=true no_render_query=true'
DESIRED=(
 'R82_NORMAL_WORLD_NATIVE hierarchy_rows=4 reflected=true sheared=true hidden_group=true identity_mesh=true tangent_dots=2 translation_invariant=true both_directions=true owned=true complete_rgba=true glb_json_exact=true no_render_query=true',
 'R82_NORMAL_WORLD_NATIVE extreme_rows=3 translation_inverse_ignored=true point_inverse_still_rejected=true max_normal=true min_subnormal_normal=true both_directions=true no_render_query=true',
 'R82_NORMAL_WORLD_NATIVE invalid_normals=16 invalid_nodes=6 invalid_world=2 singular_point_forward_retained=true atomic=true complete_rgba=true glb_json_exact=true no_render_query=true')
GOLD=dict(rgba=dict(bytes=19200,sha256='03f221aa20aa3fbfc4ea1c509685ed8568e73072e7a8159393f1c8dcda06149b'),points=5,normalReferences=3,tangentDots=2)
TS_EXPECTED=[(4,45,'localNormalToWorld','localToWorld'),(5,45,'worldNormalToLocal','worldToLocal'),(6,47,'localNormalToWorld','localToWorld'),(7,47,'worldNormalToLocal','worldToLocal')]
NATIVE_EXPECTED={'node_local_normal_to_world':5,'node_world_normal_to_local':8}
SCOPE='Official r188 Vector3.applyNormalMatrix/Matrix3.getNormalMatrix mathematical reference only, no renderer'
CORE_SHA='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'
MAX=3.4028234663852886e38
MIN=2**-149

def need(v,m):
    if not v:raise ValueError(m)
def uniq(xs):
    d={}
    for k,v in xs:need(k not in d,'duplicate JSON '+k);d[k]=v
    return d
def unit(v):
    h=math.sqrt(sum(x*x for x in v));return [x/h for x in v]
def gold_check():
    b=bytearray(bytes([0,0,0,255])*80*60);i=4*(30*80+40);b[i:i+4]=bytes([0,255,0,255]);need(M(b)==GOLD['rgba'],'independent complete single green point oracle')
def cases(mode):
    gold_check();rows=[]
    for entry,_,case,healthy in TITLES:
        c=dict(entry=entry,case=case,gold=GOLD)
        if healthy:v=dict(legacyPointRows=5,scalarNormalReferences=3,hiddenGroup=True,tangentDots=2,translationEdit=True,rawPointPick=True,completeRgba=True,glbJsonExact=True,noRenderQuery=True)
        elif mode=='red':v=dict(case=case+'-absent',types=['undefined']*4,unchanged=True,errorClass='TypeError')
        elif case=='hierarchy':v=dict(rows=4,reflected=True,sheared=True,hiddenGroup=True,identityMesh=True,tangentDots=2,translationInvariant=True,bothDirections=True,owned=True,completeRgba=True,glbJsonExact=True,noRenderQuery=True)
        elif case=='extremes':v=dict(rows=3,translationInverseIgnored=True,pointInverseStillRejected=True,maxNormal=True,minSubnormalNormal=True,bothDirections=True,noRenderQuery=True,completeRgba=True)
        elif case=='denials':v=dict(invalidNormals=40,invalidIds=18,invalidJsRawCalls=0,coercions=0,readOnce=True,iteratorReads=0,nativeNodeDenials=6,invalidWorldDenials=2,malformedPackets=24,metadataReads=0,disposedRawCalls=0,reentrantDisposedRawCalls=0,laterGetterReadsAfterDispose=0,ownedRawOffset=True,singularPointForwardRetained=True,atomic=True,completeRgba=True,glbJsonExact=True)
        else:raise ValueError('unknown case')
        c.update(v);rows.append(c)
    return rows

def node(raw,rc,mode,prior=None):
    text=raw.decode();ls=text.splitlines();count=2 if mode=='red' else 8
    need(rc==(1 if mode=='red' else 0) and ls[0]=='TAP version 13' and ls.count('1..8')==1,'exact TAP8 exit')
    for k,n in (('tests',8),('suites',0),('pass',count),('fail',8-count),('cancelled',0),('skipped',0),('todo',0)):
        need(re.findall(r'^# '+k+r' (\d+)$',text,re.M)==[str(n)],'exact TAP '+k)
    want=[('ok' if mode=='green' or good else 'not ok',str(i+1),entry+': R82 '+title) for i,(entry,title,_,good) in enumerate(TITLES)]
    need(re.findall(r'^(ok|not ok) (\d+) - (.+)$',text,re.M)==want,'all ordered eight test results')
    blocks=re.findall(r'^not ok [^\n]+\n(.*?^  \.\.\.$)',text,re.M|re.S);need(len(blocks)==8-count,'exact sentinel failures')
    for block in blocks:
        lines=block.splitlines();need(lines.count("  failureType: 'testCodeFailure'")==lines.count("  code: 'ERR_ASSERTION'")==lines.count("  name: 'AssertionError'")==1,'exact assertion class')
        errors=[x for x in lines if x.startswith('  error:')]
        if errors==['  error: |-']:
            i=lines.index('  error: |-');need([x.rstrip() for x in lines[i+1:i+7]]==['    '+SENTINEL,'    + actual - expected','',"    + 'undefined'","    - 'function'",''],'only literal local Node strict equality diff')
        else:need(errors==["  error: '"+SENTINEL+"'"],'only exact missing API assertion')
        need(lines.count("  expected: 'function'")==lines.count("  actual: 'undefined'")==lines.count("  operator: 'strictEqual'")==1,'actual uniformly absent pair')
    rows=[json.loads(x[len(MARK):],object_pairs_hook=uniq) for x in ls if x.startswith(MARK)];need(rows==cases(mode),'all8 exact markers')
    controls=[rows[0],rows[4]]
    if mode=='green':need(isinstance(prior,dict) and prior['classification']==STATUS['red'] and prior['tests']==8 and prior['positive']==2 and prior['guardedRed']==6 and prior['controls']==controls and prior['witnesses']==cases('red'),'retain actual admitted old controls')
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=count,guardedRed=8-count,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))

def types(raw,rc,mode):
    if mode=='green':need(rc==0 and raw==b'','strict successful actual');d=[]
    else:
        need(rc==2,'ordinary pinned TSC missing diagnostics')
        p=re.compile(r"(?:.*[/\\])?r82-normal-world\.types\.ts\((\d+),(\d+)\): error (TS2339|TS2551): Property '(localNormalToWorld|worldNormalToLocal)' does not exist on type 'Scene'\.(?: Did you mean '(localToWorld|worldToLocal)'\?)?")
        ms=[p.fullmatch(l) for l in raw.decode().splitlines()];need(len(ms)==4 and all(ms),'only exact missing pair diagnostics across both entries')
        d=[]
        for m,(l,c,method,suggestion) in zip(ms,TS_EXPECTED,strict=True):
            need((int(m[1]),int(m[2]),m[4])==(l,c,method) and ((m[3]=='TS2339' and m[5] is None) or (m[3]=='TS2551' and m[5]==suggestion)),'exact method/span and matching existing point suggestion')
            d.append(dict(line=l,column=c,method=method,code=m[3],**({'suggestion':suggestion} if m[5] else {})))
        need(d[0]['code']==d[2]['code'] and d[1]['code']==d[3]['code'],'both entries same exact diagnostic for each method')
    return dict(classification=STATUS[mode],rc=rc,diagnostics=d,rawBytes=len(raw),rawSha256=H(raw))

def native_compile(raw,err,rc):
    need(rc==101,'actual missing raw pair compile')
    rows=[json.loads(x,object_pairs_hook=uniq) for x in raw.decode().splitlines()];need(rows and rows[-1]=={'reason':'build-finished','success':False},'actual cargo failure')
    errors=[r['message'] for r in rows if r.get('reason')=='compiler-message' and r['message']['level']=='error'];coded=[m for m in errors if m.get('code') is not None];extra=[m for m in errors if m.get('code') is None]
    need(len(coded)==2 and all(x['code']['code']=='E0599' for x in coded) and (not extra or len(extra)==1 and extra[0]['message']=='aborting due to 2 previous errors'),'sole two intended E0599')
    d=[]
    for m in coded:
        spans=[s for s in m['spans'] if s['is_primary']];match=re.search(r'no method named `(node_local_normal_to_world|node_world_normal_to_local)`',m['message']);need(match is not None and 'TriaEngine' in m['message'],'exact missing authored method')
        method=match[1];line=NATIVE_EXPECTED[method];need(len(spans)==1 and spans[0]['file_name'].replace('\\','/').endswith('src/graph/r82_normal_world_tests.rs') and spans[0]['line_start']==spans[0]['line_end']==line,'exact frozen missing native span')
        d.append(dict(code='E0599',file=spans[0]['file_name'],line=line,method=method,message=m['message']))
    need({x['method'] for x in d}==set(NATIVE_EXPECTED),'both missing raw methods exactly once')
    need('could not compile `tria-wasm`' in err.decode() and 'due to 2 previous errors' in err.decode() and not re.search(r'^error(?!: could not compile)',err.decode(),re.M),'ordinary compiler terminal error')
    return dict(classification=STATUS['red'],rc=rc,diagnostics=sorted(d,key=lambda x:x['line']),stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))

def native_host(raw,err,rc,mode):
    need(rc==0,'actual native host passed');text=raw.decode();names=NATIVE_NAMES[:1] if mode=='red' else NATIVE_NAMES
    need(re.findall(r'^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;',text,re.M)==[str(len(names))],'actual native count')
    for n in names:need(len(re.findall(r'^test [^\n]*::'+n+r' \.\.\. ok$',text,re.M))==1,'exact named native test '+n)
    marks=sorted(re.findall(r'^R82_NORMAL_WORLD_NATIVE[^\n]+$',text,re.M));need(marks==sorted([CONTROL]+([] if mode=='red' else list(DESIRED))) and not re.search(r'^error',err.decode(),re.M),'exact old/current native markers')
    return dict(classification='old_healthy_control' if mode=='red' else STATUS['green'],rc=rc,passed=len(names),namedTests=list(names),markers=marks,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))

def reference_rows():
    return [
        ('reflected',[9,-48,2],[2/7,3/7,6/7]),
        ('shear',[1,2,3],unit([-34,31,75])),
        ('shear-translated',[1,2,3],unit([-34,31,75])),
        ('large-translation',[1,1,1],unit([8,2,1])),
        ('identity-max',[MAX,MAX,0],unit([1,1,0])),
        ('identity-min',[MIN,MIN,0],unit([1,1,0]))]
def official(raw,rc):
    gold_check();need(rc==0 and len(raw.decode().splitlines())==1,'actual official reference exit');v=json.loads(raw,object_pairs_hook=uniq)
    need(set(v)=={'scope','revision','coreSha256','rows','tangentDots'} and v['scope']==SCOPE and v['revision']=='188' and v['coreSha256']==CORE_SHA and len(v['rows'])==6,'exact pinned genuine r188 scalar reference')
    need(v['tangentDots']==[0,0],'two independent exact reflected tangent dots')
    for row,(name,local,world) in zip(v['rows'],reference_rows(),strict=True):
        need(set(row)=={'case','local','world','roundTrip'} and row['case']==name and row['local']==local,'exact literal official case')
        for a,b in ((row['world'],world),(row['roundTrip'],unit(local))):need(len(a)==len(b)==3 and all(type(x) in (int,float) and math.isfinite(x) and abs(x-y)<=1e-12 for x,y in zip(a,b,strict=True)),'analytic normalized authored reference')
    return dict(classification='official_normal_world_reference',rc=rc,rawBytes=len(raw),rawSha256=H(raw),witness=v)

def self_test():
    def tap(mode):
        out=['TAP version 13'];rs=cases(mode)
        for i,(entry,title,_,good) in enumerate(TITLES):
            ok=mode=='green' or good;out.extend([MARK+json.dumps(rs[i],separators=(',',':')),('ok' if ok else 'not ok')+f' {i+1} - {entry}: R82 {title}'])
            if not ok:out.extend(['  ---',"  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  expected: 'function'","  actual: 'undefined'","  operator: 'strictEqual'",'  ...'])
        n=2 if mode=='red' else 8;out.extend(['1..8','# tests 8','# suites 0',f'# pass {n}',f'# fail {8-n}','# cancelled 0','# skipped 0','# todo 0','# duration_ms 1']);return ('\n'.join(out)+'\n').encode()
    old=tap('red');new=tap('green');prior=node(old,1,'red');node(new,0,'green',prior)
    ts=''.join(f"r82-normal-world.types.ts({l},{c}): error TS2339: Property '{m}' does not exist on type 'Scene'.\n" for l,c,m,_ in TS_EXPECTED).encode();types(ts,2,'red')
    sug=''.join(f"r82-normal-world.types.ts({l},{c}): error TS2551: Property '{m}' does not exist on type 'Scene'. Did you mean '{s}'?\n" for l,c,m,s in TS_EXPECTED).encode();types(sug,2,'red');types(b'',0,'green')
    msgs=[{'reason':'compiler-message','message':{'code':{'code':'E0599'},'level':'error','message':f'no method named `{m}` found for reference TriaEngine','spans':[{'file_name':'src/graph/r82_normal_world_tests.rs','is_primary':True,'line_start':l,'line_end':l}]}} for m,l in NATIVE_EXPECTED.items()]
    cr=(''.join(json.dumps(x)+'\n' for x in msgs+[{'reason':'build-finished','success':False}])).encode();ce=b'error: could not compile `tria-wasm` (lib test) due to 2 previous errors\n';native_compile(cr,ce,101)
    def host(mode):
        n=NATIVE_NAMES[:1] if mode=='red' else NATIVE_NAMES;return ('\n'.join([f'test graph::fixture::{x} ... ok' for x in n]+[CONTROL]+([] if mode=='red' else list(DESIRED))+[f'test result: ok. {len(n)} passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s'])+'\n').encode()
    h0,h1=host('red'),host('green');native_host(h0,b'',0,'red');native_host(h1,b'',0,'green');ref=(json.dumps(dict(scope=SCOPE,revision='188',coreSha256=CORE_SHA,tangentDots=[0,0],rows=[dict(case=n,local=l,world=w,roundTrip=unit(l)) for n,l,w in reference_rows()]))+'\n').encode();official(ref,0)
    negative=[lambda:node(old,0,'red'),lambda:node(old.replace(SENTINEL.encode(),b'wrong'),1,'red'),lambda:node(old.replace(b'hiddenGroup',b'wrong'),1,'red'),lambda:node(old.replace(b'# pass 2',b'# pass 1'),1,'red'),lambda:node(old.replace(b"  actual: 'undefined'",b"  actual: 'string'"),1,'red'),lambda:node(new,0,'green'),lambda:node(new,0,'green',{**prior,'positive':1}),lambda:node(new.replace(b'"invalidNormals":40',b'"invalidNormals":38'),0,'green',prior),lambda:node(new.replace(b'# todo 0',b'# todo 1'),0,'green',prior),lambda:types(sug.replace(b"'localToWorld'?",b"'worldToLocal'?"),2,'red'),lambda:types(ts.replace(b'TS2339',b'TS2345'),2,'red'),lambda:types(ts+ts,2,'red'),lambda:types(b'warning',0,'green'),lambda:native_compile(cr.replace(b'E0599',b'E0609'),ce,101),lambda:native_compile(cr.replace(b'"line_start": 5',b'"line_start": 6'),ce,101),lambda:native_host(h0.replace(CONTROL.encode(),b'other'),b'',0,'red'),lambda:native_host(h1.replace(b'translation_invariant=true',b'translation_invariant=false'),b'',0,'green'),lambda:official(ref.replace(CORE_SHA.encode(),b'0'*64),0),lambda:official(ref.replace(b'"tangentDots": [0, 0]',b'"tangentDots": [0, 1]'),0)]
    for f in negative:
        try:f()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError('invalid synthetic guard accepted')
    print(f'SYNTHETIC ONLY: 9 positive / {len(negative)} negative parser controls')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--kind',choices=('node','types','native-compile','native-host','official'));p.add_argument('--mode',choices=tuple(STATUS));p.add_argument('--log',type=Path);p.add_argument('--stderr',type=Path);p.add_argument('--exit',dest='exit_path',type=Path);p.add_argument('--receipt',type=Path);p.add_argument('--prior',type=Path);a=p.parse_args()
    if a.self_test:self_test();return
    need(all((a.kind,a.mode,a.log,a.stderr,a.exit_path,a.receipt)),'actual raw and new receipt required');raw=a.log.read_bytes();err=a.stderr.read_bytes();ex=a.exit_path.read_bytes();need(re.fullmatch(rb'(?:0|1|2|101)\n',ex) is not None,'exact exit file');rc=int(ex);prior=json.loads(a.prior.read_bytes(),object_pairs_hook=uniq) if a.prior else None
    if a.kind=='native-compile':need(a.mode=='red','old only');v=native_compile(raw,err,rc)
    elif a.kind=='native-host':v=native_host(raw,err,rc,a.mode)
    else:
        need(not err,'unexpected separate stderr');v=node(raw,rc,a.mode,prior) if a.kind=='node' else types(raw,rc,a.mode) if a.kind=='types' else official(raw,rc)
    v.update(exitSha256=H(ex),stderrBytes=len(err),stderrSha256=H(err));need(not a.receipt.exists(),'new receipt only');a.receipt.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n');print(v['classification'])
if __name__=='__main__':main()
