#!/usr/bin/env python3
"""Independent pure raw guard. No browser, compiler, PCM synthesis or provider work."""
import argparse,base64,gzip,hashlib,io,json,math,os,re,struct,subprocess,sys
from pathlib import Path
D='scripts/r103-studio-audio-activation/'
PRODUCT=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/scenes.rs','crates/tria-audio/src/lib.rs']
TEST=[D+n for n in ('browser.cjs','verify.py','old-baseline.json','README.md','run-old.sh')]
VIEWS=('desktop','mobile')
CASES=('healthy','rejected-module','held-module','no-worklet')
OLD=('old_false_on_after_module_rejection','old_false_on_while_module_held','old_false_on_without_worklet')
FIX=('fixed_retry_connected','fixed_pending_no_false_on','fixed_unavailable_off')
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise AssertionError(m)
def pairs(xs):
    d={}
    for k,v in xs:
        need(k not in d,'duplicate JSON member '+k);d[k]=v
    return d
J=lambda b:json.loads(b,object_pairs_hook=pairs,parse_constant=lambda k:(_ for _ in ()).throw(ValueError(k)))
def read(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,'regular exact file '+str(p));return p.read_bytes()
def git(r,*a):
    return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
    c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(not git(r,'status','--porcelain','--untracked-files=no'),'clean source')
    return dict(commit=c,tree=t)
def direct(r,n):
    b=read(r/n);need(b==git(r,'show','HEAD:'+n),'literal source '+n);return b
def ev(r,t):return [v for v in r['trace']['events']if v['type']==t]
def on(r):return r['button']['pressed']=='true' and r['button']['label']=='Audio On'
def off(r):return r['button']['pressed']=='false' and r['button']['label']=='Audio Off'
def connected(r):
    e=ev(r,'worklet-connected')
    return len(e)==r['trace']['portCount']==1 and e[0]['real']is e[0]['destination']is True and e[0]['port']==1
def no_audio(r):
    return r['trace']['totalPosts']==r['trace']['nonzeroPosts']==r['trace']['pcmCount']==r['trace']['portCount']==0 and not ev(r,'worklet-connected')
def stable(a,b):need(all(a[k]==b[k]for k in ('scene','backend','serial','time','playing','hasAudio','history','tree','camera')),'authored/render state retained')
def ordered(r,*ts):
    seq=r['trace']['events'];pos=[]
    for t in ts:
        matches=[i for i,e in enumerate(seq)if e['type']==t]
        need(len(matches)==1,'one actual '+t);pos.append(matches[0])
    need(pos==sorted(set(pos)),'actual ordered '+str(ts))
def streaming(r):
    return on(r)and connected(r)and r['trace']['nonzeroPosts']>0 and r['trace']['totalPosts']>=2 and len(ev(r,'add-native-resolved'))==1
def false_stream(r):return on(r)and no_audio(r)and r['notice']['hidden']is False and 'streaming live 3D PCM'in r['notice']['text']
def validate_trace(q,view,kind,expected,raw):
    rows=q['rows'];actions=q['actions'];wanted={'healthy':['initial','armed','streaming','off','off-settled','resumed'],'rejected-module':['initial','initial-failure','retry'],'held-module':['initial','held','held-second-click','released'],'no-worklet':['initial','unavailable']}[kind]
    need(q['view']==view and q['kind']==kind and list(rows)==wanted,'exact row inventory')
    seq={'healthy':['audio-btn','scene-4','audio-btn','audio-btn'],'rejected-module':['audio-btn']*2,'held-module':['audio-btn']*2,'no-worklet':['audio-btn']}[kind]
    need([e['id']for e in actions]==seq and all(e['type']=='click'and e['trusted']is True and (e['detail']==0)==(view=='desktop')for e in actions),'trusted real activations')
    prev=None
    for r in rows.values():
        t=r['trace'];need(r['backend']=='CPU · Rust/WASM'and r['playing']is False and r['hasAudio']==(r['scene']==4)and r['scene']in (0,4),'actual paused native rendered scene')
        need(type(r['serial'])is int and r['serial']>0 and t['pcmCount']==min(t['totalPosts'],8) and 0<=t['nonzeroPosts']<=t['totalPosts'],'exact bounded PCM counts')
        need(not ev(r,'pcm-invalid')and not ev(r,'connect-repeat')and not ev(r,'add-native-rejected'),'no invalid native wire or unexpected native failure')
        need(all(e['blob']is True for e in ev(r,'add-start')),'real worklet blob input')
        if prev:
            b=prev['trace'];need(t['events'][:len(b['events'])]==b['events'] and all(t[k]>=b[k]for k in ('totalPosts','nonzeroPosts','pcmCount','contextCount','portCount')),'monotonic literal runtime observations')
        prev=r
    final=rows[wanted[-1]];a=rows['initial']
    need(off(a)and a['trace']['events']==[]and no_audio(a)and a['button']['tabIndex']==0 and a['scene']==(0 if kind=='healthy'else 4),'actual idle baseline')
    need(ev(final,'click')==actions,'all actual trusted activations match raw trace')
    if kind=='healthy':
        b,d,e,f,g=(rows[k]for k in wanted[1:]);stable(a,b);stable(d,e);stable(e,f);stable(f,g)
        need(on(b)and connected(b)and not b['hasAudio']and b['trace']['totalPosts']==0 and 'armed'in b['notice']['text'],'healthy armed no PCM')
        ordered(b,'add-start','add-native-resolved','worklet-connected');need(len(ev(b,'resume-resolved'))==1,'actual resumed audio context')
        need(d['serial']>b['serial']and d['scene']==4 and streaming(d),'actual scene switch and nonzero PCM')
        need(off(e)and len(ev(e,'suspend-resolved'))==1 and off(f)and f['trace']['totalPosts']==e['trace']['totalPosts'],'actual off and no continued PCM')
        need(streaming(g)and g['trace']['totalPosts']>=f['trace']['totalPosts']+2 and len(ev(g,'add-start'))==1 and len(ev(g,'resume-resolved'))==2,'healthy resume same worklet')
        status='healthy'
    elif kind=='rejected-module':
        b,d=rows['initial-failure'],rows['retry'];stable(a,b);stable(b,d)
        need(off(b)and no_audio(b)and len(ev(b,'add-start'))==len(ev(b,'add-injected-rejection'))==1 and 'R103 controlled module rejection'in b['notice']['text'],'controlled first module failure actual off')
        ordered(b,'add-start','add-injected-rejection')
        need(on(d)and d['button']['active']==b['button']['active'],'retry activation actual terminal and focus retained')
        if expected=='old':
            need(false_stream(d)and len(ev(d,'add-start'))==1 and not ev(d,'add-native-resolved')and len(ev(d,'resume-resolved'))==1,'old false On after real browser-facing module rejection')
            status=OLD[0]
        else:
            need(streaming(d)and len(ev(d,'add-start'))==2 and len(ev(d,'add-injected-rejection'))==1,'current genuine module retry and native PCM')
            status=FIX[0]
    elif kind=='held-module':
        b,d,e=rows['held'],rows['held-second-click'],rows['released'];stable(a,b);stable(b,d);stable(d,e)
        need(b['button']['pressed']=='false'and not on(b)and b['trace']['held']is True and no_audio(b)and len(ev(b,'add-start'))==1,'actual first genuinely held module')
        need(d['trace']['held']is True and no_audio(d)and len(ev(d,'add-start'))==1 and not ev(d,'add-released')and not ev(d,'add-native-resolved'),'second activation before true module completion')
        if expected=='old':
            need(false_stream(d)and len(ev(d,'resume-resolved'))==1,'old false On before held native module')
            status=OLD[1]
        else:
            need(not on(d)and d['button']['pressed']=='false'and d['button']['tabIndex']==0 and d['button']['disabled']is False,'pending duplicate activation fail-closed and focusable')
            status=FIX[1]
        need(streaming(e)and e['trace']['held']is False and len(ev(e,'add-start'))==1,'real held module release final streaming')
        ordered(e,'add-start','add-released','add-native-resolved','worklet-connected')
    else:
        b=rows['unavailable'];stable(a,b)
        need(no_audio(b)and ev(b,'worklet-capability-absent')and not ev(b,'add-start'),'actual controlled worklet absence no native connection')
        if expected=='old':
            need(false_stream(b)and len(ev(b,'resume-resolved'))==1,'old false On without capability')
            status=OLD[2]
        else:
            need(off(b)and not b['notice']['hidden']and re.search('audio',b['notice']['text'],re.I)and re.search('worklet|unsupported|unavailable',b['notice']['text'],re.I)and 'streaming live 3D PCM'not in b['notice']['text'],'unavailable capability fails closed')
            status=FIX[2]
    need(status==q['status'],'source-independent raw classification matches runtime')
    pcm=q['pcm'];need(len(pcm)==final['trace']['pcmCount']and len(pcm)<=8,'actual exact PCM raw inventory')
    nz=0
    for i,x in enumerate(pcm,1):
        name=f'{view}-{kind}-pcm-{i:02}.f32le';need(x['seq']==i and x['port']==1 and x['finite']is True and x['file']==name,'exact actual post sequence')
        b=read(raw/name);need(len(b)==8192 and M(b)==dict(bytes=x['bytes'],sha256=x['sha256']),'literal exact 2048 f32 wire')
        f=struct.unpack('<2048f',b);cnt=sum(v!=0 for v in f)
        need(all(math.isfinite(v)for v in f)and cnt==x['nonzero'],'actual finite nonzero PCM values');nz+=bool(cnt)
    need(nz<=final['trace']['nonzeroPosts'],'PCM count bound')
    if streaming(final):need(nz>0,'real Rust/WASM spatial emitter sent nonzero raw f32')
    if kind=='no-worklet'or (kind=='rejected-module'and expected=='old'):need(not pcm,'exact no PCM for false-on cases')
    return dict(status=status,finalPosts=final['trace']['totalPosts'],nonzeroPosts=final['trace']['nonzeroPosts'],pcm=len(pcm),rows=len(rows),clicks=len(actions),rawNames=[x['file']for x in pcm])
def main():
    p=argparse.ArgumentParser()
    for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--expect',choices=('old','desired'),required=True)
    p.add_argument('--expected-origin-sha',required=True)
    a=p.parse_args();raw,code,T,B,P,bp,op,eh,e=(getattr(a,n.replace('-','_')).resolve()for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence'))
    host,build=ct(T),ct(B);expected=J(read(eh));need(expected['host']==host and expected['build']==build,'exact separately pinned host/product source')
    need(host==build or git(T,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[build['commit']],'test-only host exact base')
    runner=expected['runner'];need(type(runner['runId'])is type(runner['attempt'])is int and runner['runId']>0 and runner['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',runner['job']),'actual runner identity')
    old=direct(T,D+'old-baseline.json');need(H(old)=='e42d95de6add98d3d64775a661c42b63844a79b95af6744e41c102602d16f3d0','frozen original baseline')
    o=read(op);need(H(o)==a.expected_origin_sha,'externally pinned origin bytes');origin=J(o)
    html=read(P/'studio/index.html');bb=read(bp);binding=J(bb)
    need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build'),'actual build mode')
    sys.path.insert(0,str(B/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding
    from package import project,validate_studio,STUDIO
    names={n for n,_ in project(B)};verify_binding(B,names,'studio',binding,{STUDIO:P/'studio/index.html'})
    need(input_snapshot(B,names,'studio')==binding['inputs'],'full actual Studio source input closure')
    for n,h in binding['inputs']['files'].items():need(H(direct(B,n))==h,'literal bound input '+n)
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);need(m and b'__WASM__'not in html,'actual built Studio')
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as f:wasm=f.read(64*1024*1024+1)
    need(wasm[:8]==b'\0asm\1\0\0\0'and len(wasm)<=64*1024*1024 and H(wasm)==binding['embedded_wasm_sha256']==validate_studio(P/'studio/index.html'),'complete native WASM binding')
    built={**M(html),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(binding['inputs']['files']),'inputSha256':binding['inputs']['sha256']}
    files={n:M(direct(B if n in PRODUCT else T,n))for n in PRODUCT+TEST}
    baseline=J(old)
    if a.expect=='old':
        need(o==old and origin['source']==build==baseline['source']and built==baseline['studio']and runner['runId']!=origin['compileOrigin']['runId']and {n:files[n]for n in PRODUCT}==baseline['sourceFiles'],'exact original accepted R102 Pages artifact binding')
    else:
        need(origin['schema']=='tria-r103-studio-audio-current-origin-v1'and origin['source']==build and built==origin['studio']and origin['compileOrigin']==runner and build!=baseline['source'],'same-job fresh corrected product source')
    rr=read(raw);q=J(rr);s=q['source'];is_old=a.expect=='old'
    need(s==dict(host=host,source=build,**runner,files=files,built=built,origin=M(o),compileOrigin=origin['compileOrigin'],isOld=is_old),'actual source and origin literal')
    need(q['schema']=='tria-r103-studio-audio-activation-v1'and q['playwright']=='1.62.1'and q['browser']=='151.0.7922.34'and q['signals']==dict(errors=[],external=[],http=[]),'actual browser and clean signals')
    need(read(code)==(b'1\n'if is_old else b'0\n')and q['targetPassed']is(not is_old)and q['oldRedCount']==(6 if is_old else 0)and q['fixedCount']==(0 if is_old else 6)and q['healthyCount']==2,'actual runner intended red or green, never setup failure')
    obs=q['observations'];need([(x['view'],x['kind'])for x in obs]==[(v,c)for v in VIEWS for c in CASES],'exact two lanes x four scenarios')
    seen=set();summary=[]
    for x in obs:
        v,k=x['view'],x['kind'];t=x['trace'];name=f'{v}-{k}.json';need(t['file']==name and name not in seen,'unique raw trace');b=read(e/name);need(M(b)==dict(bytes=t['bytes'],sha256=t['sha256']),'actual raw trace hash');seen.add(name)
        r=validate_trace(J(b),v,k,a.expect,e)
        need(all(r[n]==x[n]for n in ('status','finalPosts','nonzeroPosts','pcm')),'exact raw trace/report join')
        for n in r['rawNames']:need(n not in seen,'unique actual raw PCM');seen.add(n)
        summary.append(dict(view=v,kind=k,**r))
    need(e.is_dir()and set(x.name for x in e.iterdir())==seen and all(x.is_file()and not x.is_symlink()for x in e.iterdir()),'exact raw evidence inventory')
    result=dict(schema='tria-r103-studio-audio-activation-independent-v1',source=s,classification='observed_false_spatial_audio_activation'if is_old else'confirmed_audio_activation_retry_and_pending_ownership',actualRunnerExit=1 if is_old else 0,actualTargetPassed=not is_old,oldRedCount=6 if is_old else 0,fixedCount=0 if is_old else 6,healthyCount=2,raw=M(rr),rawFiles=len(seen),observations=summary,scope='actual trusted browser activation; native AudioWorklet connection and Rust/WASM PCM sends, not physical sound or hardware claim')
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=='__main__':main()
