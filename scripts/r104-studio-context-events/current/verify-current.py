#!/usr/bin/env python3
"""Independent NEW browser event/owner/PNG audit for exact fresh corrected Studio."""
import argparse,hashlib,json,math,os,re,runpy,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
CPU='CPU · Rust/WASM'
ORDER=['detached-loss','detached-restore','native-current-loss-restore']
STATUS=['fixed_detached_context_ignored','fixed_detached_context_ignored','healthy_native_current_context_recovery']
def need(v,m):
    if not v:raise ValueError(m)
def read(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,'literal regular '+str(p));return p.read_bytes()
def unique(items):
    d={}
    for k,v in items:need(k not in d,'duplicate JSON key '+k);d[k]=v
    return d
J=lambda b:json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*xs):return subprocess.check_output(['git','-C',str(r),*xs],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
    c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(not git(r,'status','--porcelain','--untracked-files=no'),'clean exact source');return dict(commit=c,tree=t)
def integer(x):return type(x)is int and x>=0
def finite(x):return type(x)in(int,float) and math.isfinite(x)
def gl(s):return s['state']=='Ready' and s['owner'] is not None and s['engine']=='auto' and not s['autoDisabled'] and 'WebGL2'in s['backend'] and s['label']==s['backend']==s['autoLabel']
def cpu(s):return s['state']=='Lost' and s['owner']is None and s['engine']=='cpu' and s['backend']==CPU
def state(s):
    need(set(s)=={'gen','state','owner','canvas','connected','studio','engine','autoDisabled','autoLabel','label','backend','dirty','scene','playing','time','camera','notice','serial','gpuSerial','cpuSerial'},'exact state fields')
    need(all(integer(s[k])for k in ('gen','canvas','studio','serial','gpuSerial','cpuSerial'))and s['canvas']>0 and s['studio']>0,'state integer identity')
    need(s['owner']is None or integer(s['owner'])and s['owner']>0,'actual wrapper identity')
    need(s['connected']is True and s['scene']==0 and s['playing']is False and type(s['dirty'])is bool and type(s['autoDisabled'])is bool,'attached paused authored scene')
    need(finite(s['time'])and set(s['camera'])=={'yaw','pitch','zoom'}and all(finite(v)for v in s['camera'].values()),'finite camera/time')
    need(set(s['notice'])=={'text','hidden'}and isinstance(s['notice']['text'],str)and type(s['notice']['hidden'])is bool,'actual notice state')
    return s
def same_scene(a,b,zoom=False):
    need(a['studio']==b['studio']and a['scene']==b['scene']==0 and a['time']==b['time'] and a['playing']==b['playing']==False,'same actual authored document/time')
    if not zoom:need(a['camera']==b['camera'],'same camera')
    else:need(a['camera']['yaw']==b['camera']['yaw'] and a['camera']['pitch']==b['camera']['pitch'] and b['camera']['zoom']<a['camera']['zoom'],'trusted zoom response')
def owner(a,b):
    need(all(a[k]==b[k]for k in ('owner','canvas','gen','state','engine','label','autoLabel')),'same exact owner and routing')
def png_receipt(raw,fn,frame,kind,tag,route,decode):
    need(frame['name']==kind+'-'+tag+'.png'and fn==frame['name'],'exact capture name')
    b=read(raw/fn);need(M(b)=={k:frame[k]for k in ('bytes','sha256')},'literal raw PNG bytes')
    s=frame['stats'];need(s['sha256']==H(b)and s['captureAttempts']==1 and s['rejectedCaptures']==[],'clean actual composited capture')
    w,h=s['width'],s['height'];need(integer(w)and integer(h)and 0<w<=1280 and 0<h<=800,'bounded actual screenshot')
    need(s['colors']>=16 and s['coverage']>=.004 and s['occupiedCells']>=2,'browser capture positive witness')
    label=CPU if route=='cpu'else frame['state']['backend'];id='cpu'if route=='cpu'else'gpu'
    fs=s['canvasState'];f=s['gpuFence'];need(f['kind']==('cpu'if route=='cpu'else'webgl2')and f['serial']==s['renderSerial']==fs['serial']and integer(f['serial'])and f['serial']>0 and finite(f['ms'])and f['ms']>=0,'actual fence and successful frame')
    need(fs['id']==id and fs['backend']==label and fs['scene']=='0' and fs['hidden']is False and fs['documentHidden']is False and all(finite(x)and x>0 for x in fs['rect']+fs['physical']),'actual visible authorized route')
    st=state(frame['state']);need((cpu(st)if route=='cpu'else gl(st))and st['serial']>=f['serial'] and st['dirty']is False,'actual settled route after capture')
    width,height,pixels=decode(b,(w,h))
    need((width,height)==(w,h)and len(pixels)==w*h*4,'independent CRC/inflate pixels')
    # Independent nonblank sample, not a duplicate of the browser scorer.
    samples=[pixels[(y*w+x)*4:(y*w+x)*4+4]for y in range(0,h,max(1,h//96))for x in range(0,w,max(1,w//128))]
    colors={v[:3]for v in samples};need(len(colors)>=16 and sum(v[3]>0 for v in samples)==len(samples),'actual nonblank independent PNG sample')
    return dict(name=fn,**M(b),width=w,height=h,rgbaSha256=H(pixels),sampleColors=len(colors),fence=f['kind'],frameSerial=f['serial'])
def setup(tr):
    a,b=tr['setup']['first'],tr['setup']['replacement'];x,y=state(a['state']),state(b['state'])
    need(gl(x)and gl(y)and y['gen']==x['gen']+1 and y['owner']!=x['owner']and y['canvas']!=x['canvas'] and y['serial']>x['serial'],'actual independently acquired WebGL2 A then B')
    need(b['oldCanvas']==x['canvas']and b['oldConnected']is False and b['sameCanvas']is False and b['sameOwner']is False,'real detached obsolete A and current B')
    same_scene(x,y);need(x['backend']==y['backend'],'same actual backend')
    for q,t in ((a,x),(b,y)):
        n=q['native'];need(n['webgl2']is True and n['contextLost']is False and n['canvas']==t['canvas'] and all(isinstance(n[k],str)and n[k]for k in ('renderer','vendor')),'current real WebGL2 context')
        need(all(n[k]is None or isinstance(n[k],str)and n[k] for k in ('unmaskedRenderer','unmaskedVendor')),'actual adapter strings or unavailable')
    return x,y
def detached(tr,kind,first,current):
    o=tr['observation'];d=o['dispatch'];b,i=state(d['before']),state(d['immediate']);e=d['event'];z=state(o['settled'])
    need(gl(b)and b['dirty']is False,'real ready before injected obsolete DOM event');owner(current,b);same_scene(current,b)
    expected_type='webglcontextlost'if kind=='detached-loss'else'webglcontextrestored'
    need(e==dict(type=expected_type,target=first['canvas'],connectedBefore=False,currentBefore=False,connectedAfter=False,currentAfter=False,trusted=False,cancelable=kind=='detached-loss',prevented=False,dispatch=True),'explicit ignored untrusted detached event, no default prevention')
    need(i==b,'no immediate mutation of any observed owner/UI/gen/canvas/camera/time/notice/dirtiness/serial field')
    need(gl(z)and z['dirty']is False and z['notice']==b['notice'],'actual retained WebGL2 after obsolete event');owner(b,z);same_scene(b,z)
    a=o['action'];x,y=state(a['before']),state(a['after'])
    need(a['click']==dict(trusted=True,detail=1,id='in')and y['serial']>x['serial'],'actual trusted user zoom and fresh frame')
    owner(z,x);owner(x,y);same_scene(z,x);same_scene(x,y,True)
    return 'gpu',b,y
def native(tr,current):
    o=tr['observation'];a=o['invoked'];b=state(a['before']);owner(current,b);same_scene(current,b)
    need(gl(b)and a['api']=='WEBGL_lose_context.loseContext'and a['target']==b['canvas']and a['connected']is True,'actual extension call on current attached owner')
    e,f=o['events'];need(len(o['events'])==2,'exact genuine native event sequence')
    need(e['type']=='webglcontextlost'and e['trusted']is True and e['cancelable']is True and e['prevented']is True and e['nativeLost']is True and e['target']==a['target'] and e['targetConnected']is True and e['targetCurrent']is True,'trusted attached native lost event')
    x=state(e['state']);need(x['gen']==b['gen']+1 and x['state']=='Lost'and x['owner']is None and x['canvas']==b['canvas']and x['engine']=='cpu','legitimate current event retires own wrapper');same_scene(b,x)
    restore=o['restore'];z=state(restore['before'])
    need(restore['api']=='WEBGL_lose_context.restoreContext'and restore['target']==a['target']and restore['connected']is True and cpu(z)and z['canvas']==x['canvas']and z['gen']==x['gen'],'real restore on same lost attached context')
    need(f['type']=='webglcontextrestored'and f['trusted']is True and f['prevented']is False and f['nativeLost']is False and f['target']==a['target'],'trusted native restore event')
    y=state(f['state'])
    need(y['gen']==z['gen']+1 and y['canvas']!=z['canvas'] and y['serial']==z['serial'] and y['backend']==CPU,'same attached native restore advances exact ownership before fresh frame')
    ready=state(o['recovered']);need(gl(ready)and ready['gen']==y['gen']and ready['canvas']==y['canvas']and ready['owner']!=b['owner'],'actual restored WebGL2 owner')
    # Genuine native dispatch may run a microtask checkpoint between listeners.
    # Still require the exact newly attached canvas and generation, no stale
    # owner, and either the in-flight acquisition or its eventual same owner
    # already ready before the new renderer has published a frame.
    if y['state']=='Rebuilding':
        need(y['owner']is None and y['engine']==z['engine']=='cpu' and y['dirty']is z['dirty'],'in-flight native restore only')
    else:
        need(y['state']=='Ready'and y['owner']==ready['owner']and y['engine']==ready['engine']=='auto'and not y['autoDisabled']and y['label']==ready['label']==y['autoLabel']==ready['autoLabel'] and y['dirty']is True,'settled native listener observes exact recovered owner')
    same_scene(b,z);same_scene(z,y);same_scene(y,ready)
    return b,z,ready
def main():
    p=argparse.ArgumentParser();p.add_argument('host',type=Path);p.add_argument('source',type=Path);p.add_argument('pages',type=Path);p.add_argument('binding',type=Path);p.add_argument('evidence',type=Path);a=p.parse_args()
    t,r,pages,bp,e=map(lambda x:x.resolve(),(a.host,a.source,a.pages,a.binding,a.evidence));s=Path(__file__).resolve().parent
    host,base=ct(t),ct(r);B='af32491d0322505f51a4ea17528c97a077cb59b8'
    need(host['commit']==os.environ['GITHUB_SHA'] and host['commit']!=base['commit'] and git(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[B] and git(r,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[B],'actual current host and lane both direct B children')
    need(base['tree']=='7f15a79fa41e59fdce1823d85d1fd04a2085d09b'and git(r,'diff','--name-only',B,'HEAD').decode().splitlines()==['apps/studio/index.html'],'exact Studio product-only corrected lane')
    runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
    need(runner['runId']>0 and runner['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',runner['job']),'actual current hosted runner')
    for n in ('browser.cjs','verify-current.py','prepare-current.py','run-current.sh'):
        path=s/n;need(read(path)==git(t,'show','HEAD:'+path.relative_to(t).as_posix()),'literal current host proof input '+n)
    old=s.parent/'browser/browser.cjs';oldb=read(old)
    need(H(oldb)=='fa464297425a9639f0a518b50c67f1567fb5d58cb68548226c7ed366ef09e679' and oldb==git(t,'show','HEAD:'+old.relative_to(t).as_posix()),'unchanged frozen original actual-browser scenario')
    current=read(s/'browser.cjs');need(H(current)=='42cce5200558fc4e16f5ed13d47fb1cd66de40fe037854bfb4b94587d3d9aab5','exact current browser provenance adapter')
    need(oldb[:oldb.index(b'function provenance(')]==current[:current.index(b'function provenance(')] and oldb[oldb.index(b'async function waitFrame'):]==current[current.index(b'async function waitFrame'):],'every frozen actual scenario byte except provenance identical')
    originpath=s.parent/'browser/accepted-origin.json';ob=read(originpath);o=J(ob)
    need(H(ob)=='0ca8aaed979a0a320f6ae63e8862247cff84fb16315da9da1ffcf61f301b1e30'and ob==git(t,'show','HEAD:'+originpath.relative_to(t).as_posix()),'immutable previous accepted origin')
    prep=read(e/'prepare.json');prepared=J(prep)
    q=subprocess.run([sys.executable,'-B',str(s/'prepare-current.py'),str(t),str(r),str(pages),str(bp)],capture_output=True)
    need(q.returncode==0 and not q.stderr and q.stdout==prep,'independent literal current fresh Pages preparation replay')
    need(prepared['source']==base and prepared['host']==host and prepared['compileOrigin']==runner and prepared['currentBuildReused']is True,'fresh same-job actual corrected build')
    need(read(e/'prepare.exit')==read(e/'browser.exit')==b'0\n' and read(e/'prepare.stderr')==read(e/'browser.stderr')==b'','actual NEW healthy exits with no exception')
    report_bytes=read(e/'browser.json');report=J(report_bytes)
    expect=dict(host=host,source=base,currentRunner=runner,prepared=M(prep),compileOrigin=runner,previousAcceptedOrigin=M(ob),studio=prepared['studio'],currentBuildReused=True)
    need(report['source']==expect and runner['runId']!=o['compileOrigin']['runId'],'literal current producer and actual hosted runner same job, distinct old')
    need(report['schema']=='tria-r104-studio-context-browser-v1'and report['playwright']=='1.62.1'and report['browser']=='151.0.7922.34'and report['viewport']==[1280,800]and report['scene']==0,'pinned actual browser/tooling')
    need(report['launch']==dict(profile='default',mode='headless',args=['--enable-unsafe-webgpu','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--use-gl=angle','--use-angle=swiftshader']),'explicit software WebGL2 launch, not physical hardware')
    need((report['oldRed'],report['fixed'],report['healthy'])==(0,2,1),'both actual detached contexts corrected and native healthy')
    signals=report['signals'];need(all(signals[k]==[]for k in ('pageErrors','external','requestFailed','http')),'no script/network errors')
    for q in signals['console']:
        need(q['kind']in ORDER and q['type']in ('warning','error')and isinstance(q['message'],str),'literal console observation')
        if q['type']=='error':need(q['kind']==ORDER[2]and re.search(r'WebGL.*CONTEXT_LOST_WEBGL.*loseContext.*context lost',q['message'],re.I),'unexpected console error')
    need([(q['kind'],q['status'])for q in report['cases']]==list(zip(ORDER,STATUS)),'exact ordered actual browser NEW results')
    # Same accepted independent PNG decoder, literal pin to both B and NEW.
    name='scripts/r101-studio-export-gesture/verify.py';b=read(r/name)
    need(M(b)==o['sourceFiles'][name]and b==git(r,'show','HEAD:'+name),'literal retained independent PNG decoder')
    decode=runpy.run_path(str(r/name),run_name='r104_retained_png')['decode_png']
    raw=e/'raw';need(raw.is_dir()and not raw.is_symlink(),'raw directory');seen=set();rows=[];pictures=[]
    for q in report['cases']:
        kind=q['kind'];n=kind+'.json';trace=read(raw/n)
        need(q['trace']=={'name':n,**M(trace)},'literal actual browser trace');seen.add(n);tr=J(trace)
        need(tr['kind']==kind and tr['status']==q['status'],'trace/result join')
        first,current=setup(tr);frames=tr['frames']
        need(q['frames']==[{k:f[k]for k in ('name','bytes','sha256')}for f in frames],'complete literal frame inventory')
        if kind!=ORDER[2]:
            route,before,after=detached(tr,kind,first,current);plans=[('before','gpu'),('after-zoom',route)]
            owner(state(frames[0]['state']),before);owner(state(frames[-1]['state']),after)
            need(frames[0]['sha256']!=frames[-1]['sha256'],'same exact attached owner renders actual different image after trusted user zoom')
        else:
            before,lost,after=native(tr,current);plans=[('before','gpu'),('native-cpu','cpu'),('native-restored','gpu')]
            owner(state(frames[0]['state']),before);owner(state(frames[1]['state']),lost);owner(state(frames[-1]['state']),after)
        need(len(frames)==len(plans),'exact capture count')
        for f,(label,route)in zip(frames,plans):
            name=f['name'];need(name not in seen,'unique raw capture');seen.add(name)
            pictures.append(png_receipt(raw,name,f,kind,label,route,decode))
        rows.append(dict(kind=kind,status=q['status'],trace=q['trace'],pictures=len(plans),nativeAdapter=tr['setup']['replacement']['native']))
    need(len(seen)==10 and set(x.name for x in raw.iterdir())==seen,'exact 3 raw traces and 7 real PNG captures')
    result={'schema':'tria-r104-studio-context-browser-independent-current-v1','source':expect,'oldRed':0,'fixed':2,'healthy':1,'rawFiles':10,'pngs':7,'observations':rows,'pictures':pictures,'report':M(report_bytes),'signals':signals,'scope':'actual fresh corrected current Studio software-requested WebGL2 and fenced frames, two ignored synthetic obsolete DOM events and separately genuine native attached recovery; no physical GPU claim'}
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=='__main__':main()
