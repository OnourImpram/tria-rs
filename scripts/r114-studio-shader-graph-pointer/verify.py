#!/usr/bin/env python3
"""Strict actual R114 source + genuine browser raw guard. No browser execution."""
import argparse,hashlib,json,pathlib,re,gzip,base64
p=argparse.ArgumentParser()
for n in ('phase','root','html','binding','raw','source_stdout','source_stderr','source_exit','browser_stdout','browser_stderr','browser_exit'):
    p.add_argument(n,choices=['old','new'] if n=='phase' else None,type=str if n=='phase' else pathlib.Path)
p.add_argument('--expected-editor-sha256',required=True)
p.add_argument('--expected-compiler-count',type=int,required=True)
p.add_argument('--chromium-version',required=True)
a=p.parse_args();old=a.phase=='old'
H=lambda b:hashlib.sha256(b).hexdigest()
P=lambda b:{'bytes':len(b),'sha256':H(b)}
read=lambda p:p.read_bytes()
J=lambda p:json.loads(read(p))
def need(v,m):
    if not v:raise AssertionError(m)
for q in (a.source_stderr,a.browser_stderr):need(read(q)==b'',q)
for q in (a.source_exit,a.browser_exit):need(int(read(q))==(1 if old else 0),q)
editor=read(a.root/'apps/studio/node_editor.js');template=read(a.root/'apps/studio/index.html');html=read(a.html);binding=J(a.binding)
oldsha='69e6dba521fe67ee496794d31a9802f1884ec473dac087cb315aa3cfaa71adf9'
need(H(editor)==a.expected_editor_sha256 and (H(editor)==oldsha)==old,'exact phase editor')
need(binding['schema']=='tria-build-input-binding-v1' and binding['kind']=='studio' and binding['mode']=='fresh_build','actual fresh compiler mode')
inputs=binding['inputs']['files'];need(len(inputs)==a.expected_compiler_count and a.expected_compiler_count>0 and H(json.dumps(inputs,sort_keys=True,separators=(',',':')).encode())==binding['inputs']['sha256'],'exact compiler inventory')
for n,h in inputs.items():need(H(read(a.root/n))==h,n)
need(inputs['apps/studio/node_editor.js']==H(editor) and inputs['apps/studio/index.html']==H(template) and binding['outputs']=={'dist/Tria-Studio.html':H(html)},'exact editor/template/output compiler binding')
need(editor.replace(b'</script',b'<\\/script') in html,'literal emitted editor')
m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);need(m is not None,'actual embedded wasm');wasm=gzip.decompress(base64.b64decode(m[1],validate=True))
need(wasm[:8]==b'\0asm\1\0\0\0' and len(wasm)<=64*1024*1024 and H(wasm)==binding['embedded_wasm_sha256'],'native embedded WASM exact')
helper=read(a.root/'scripts/r77-studio-shader-editor/shader-editor-browser.cjs');need(H(helper)=='6afc66a5f0ee118e2dd561dbb4056c2fbf1fdfc7ea62f052ef8b9ca6aaebbbc7','immutable R77 observer')
tap=read(a.source_stdout).decode()
def marker(prefix):return [json.loads(l.split(prefix,1)[1]) for l in tap.splitlines() if l.startswith('# '+prefix)]
need(marker('R114_GRAPH_SOURCE ')==[{'sha256':H(editor),'bytes':len(editor)}],'actual controlled marker')
rows=marker('R114_GRAPH_ROW ');need([r['label'] for r in rows]==['foreign','cancel','reset-active','load-active','ordinary','idle-reset-load'],'controlled exact labels')
titles=['R114_REQUIRED foreign pointer motion and release never own a graph drag','R114_REQUIRED pointer cancellation retires drag and later independent movement is inert','R114_REQUIRED reset layout retires an active graph drag','R114_REQUIRED replacing graph document retires an active drag','R114_POSITIVE ordinary owner movement and release update only its node','R114_POSITIVE idle reset and replacement restore baseline layout without graph edits']
out=re.findall(r'^(not ok|ok) (\d+) - (R114_[^\n]+)$',tap,re.M)
need([x[0] for x in out]==(['not ok']*4+['ok']*2 if old else ['ok']*6) and [x[1] for x in out]==list('123456') and [x[2] for x in out]==titles,'exact controlled per-test outcomes')
for label,v in [('tests',6),('pass',2 if old else 6),('fail',4 if old else 0),('cancelled',0),('skipped',0),('todo',0),('suites',0)]:need(re.findall(r'^# '+label+r' (\d+)$',tap,re.M)==[str(v)],'exact TAP '+label)
need(not re.search(r'^\s*(?:not )?ok \d+[^\n]*#\s*(?:SKIP|TODO)\b',tap,re.M|re.I),'no test skip')
def shape(s,i=0):return dict(s['positions'])[str(i)]
r=rows[0];need(shape(r['owner'])!=shape(r['initial']) and (shape(r['foreignMove'])!=shape(r['owner']))==old and (shape(r['ownerAgain'])==shape(r['foreignMove']))==old and r['released']['listeners']==0,'foreign move/up actual evidence')
r=rows[1];need(r['before']['positions']==r['cancelled']['positions'] and (r['cancelled']['listeners']>0)==old and (r['later']!=r['cancelled'])==old,'cancel actual evidence')
r=rows[2];need(r['reset']['positions']==r['initial']['positions'] and r['reset']['viewBox']==r['initial']['viewBox'] and (r['reset']['listeners']>0)==old and (r['later']['viewBox']!=r['reset']['viewBox'])==old,'active reset actual stale viewport')
r=rows[3];need((r['loaded']['listeners']>0)==old and (r['later']['viewBox']!=r['loaded']['viewBox'])==old,'active replacement actual stale viewport')
r=rows[4];need(shape(r['initial'])!=shape(r['moved']) and r['initial']['positions'][1:]==r['moved']['positions'][1:] and r['released']==r['later'] and r['released']['positions']==r['moved']['positions'] and r['released']['listeners']==0,'healthy ordinary owner motion/release')
r=rows[5];need(r['initial']==r['reset'] and r['loaded']['listeners']==0,'healthy idle reset/load')
for r in rows:
    for k,v in r.items():
        if k!='label':need(v['applied']==[],'no controlled graph mutation')
report=J(a.raw/'receipt.json');brief=J(a.browser_stdout)
need(report['schema']==brief['schema']=='tria-r114-graph-pointer-browser-v1' and report['phase']==brief['phase']==a.phase and report['passed']==brief['passed']==(not old) and brief['cancelledNodeChanged']==old,'actual phase browser')
need(report['playwright']=='1.62.1' and report['browser']==a.chromium_version and report['signals']=={'errors':[],'external':[],'http':[]},'actual browser/version/error envelope')
need(report['source']=={'template':P(template),'editor':P(editor),'studio':P(html),'binding':P(read(a.binding)),'compilerCount':len(inputs),'compilerSHA256':binding['inputs']['sha256'],'embeddedWasm':P(wasm),'helper':P(helper)},'actual exact source provenance')
cases=report['cases'];need([c['kind'] for c in cases]==['cancel','ordinary'],'exact browser case inventory')
files={'receipt.json'}
def cap(c,k):
    q=c['caps'][k];s=q['state'];name=c['kind']+'-'+k
    for ext in ('rgba','json','wgsl'):
        v=q['files'][ext];n=name+'.'+ext;need(v['file']==n and n not in files,'unique '+n);files.add(n)
        b=read(a.raw/n);need(P(b)=={x:v[x] for x in ('bytes','sha256')},n)
        if ext=='rgba':
            w,h=q['pixels']['w'],q['pixels']['h'];need(len(b)==w*h*4 and all(x==255 for x in b[3::4]) and any(b[i:i+4]!=b[:4] for i in range(0,len(b),4)),'actual opaque nonflat RGBA')
        if ext=='json':need(b.decode()==s['graph'] and json.loads(b)['schema_version']==1,'actual canonical native graph')
        if ext=='wgsl':need(b.decode()==s['wgsl']==s['display'] and len(b)>0,'actual native WGSL displayed')
    need(s['scene']==7 and not s['playing'] and s['engine']=='cpu' and s['backend']=='CPU · Rust/WASM' and s['serial']==q['pixels']['serial'],'actual CPU fenced shader scene')
    return q
def shapes(q):return [(x['nodeIndex'],x['transform']) for x in q['state']['boxes']]
def native(a,b,same_frame=True):
    for k in ('graph','wgsl','display','scene','playing','t','yaw','pitch','zoom','engine','backend','tree','nativeName','undo','redo','address'):need(a['state'][k]==b['state'][k],'native unchanged '+k)
    need(a['files']['rgba']['sha256']==b['files']['rgba']['sha256'],'literal actual rendered frame invariant')
    if same_frame:need(a['state']['serial']==b['state']['serial'],'native frame fence unchanged')
def xy(s):
    m=re.fullmatch(r'translate\((-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)\)',s);need(m is not None,'actual node transform');return tuple(map(float,m.groups()))
def motion(a,b):
    u,v=xy(shapes(a)[0][1]),xy(shapes(b)[0][1]);need(abs(v[0]-u[0]-26)<=2 and abs(v[1]-u[1]-12)<=2,'actual requested endpoint layout delta')
    need(shapes(a)[1:]==shapes(b)[1:],'only admitted node moved')
def event(es,**want):return any(all(x.get(k)==v for k,v in want.items()) for x in es)
c=cases[0];need(list(c['caps'])==['before','cancelled','later'] and c['passed']==(not old),'cancel actual capture inventory')
b,q,l=(cap(c,k) for k in ('before','cancelled','later'));native(b,q);native(b,l)
need(len(shapes(b))==21 and shapes(b)==shapes(q) and b['viewBox']==q['viewBox'] and shapes(b)[1:]==shapes(l)[1:],'cancel before unrelated motion')
need((shapes(b)==shapes(l) and b['viewBox']==l['viewBox'])==(not old),'actual post-cancel node ownership')
if old:motion(b,l)
es=c['events'];owner=c['owner'];ind=c['independent'];need(owner!=ind and owner>0 and ind>0,'independent pointer identity')
down=next(i for i,x in enumerate(es) if x['type']=='pointerdown' and x['pointer']==owner and x['pointerType']=='touch' and x['trusted'] and x['node']==c['hit']['id'])
cancel=next(i for i,x in enumerate(es) if i>down and x['type']=='pointercancel' and x['pointer']==owner and x['pointerType']=='touch' and x['trusted'])
need(any(i>cancel and x['type']=='pointermove' and x['pointer']==ind and x['pointerType']=='mouse' and x['buttons']==0 and x['trusted'] and abs(x['x']-c['hit']['x']-26)<=2 and abs(x['y']-c['hit']['y']-12)<=2 for i,x in enumerate(es)),'actual trusted unrelated post-cancel pointer')
c=cases[1];need(c['passed'] is True and list(c['caps'])==['before','moved','released','later','reset','changed','restored'],'healthy exact inventory')
b,m,u,l,r,x,y=(cap(c,k) for k in ('before','moved','released','later','reset','changed','restored'))
for q in (m,u,l,r):native(b,q)
native(b,y,False);motion(b,m);need(shapes(m)==shapes(u)==shapes(l) and u['viewBox']==l['viewBox'],'ordinary release later inert')
need(shapes(b)==shapes(r)==shapes(y) and b['viewBox']==r['viewBox']==y['viewBox'],'idle reset/reload exact layout')
need(x['state']['preset']=='1' and x['state']['graph']!=b['state']['graph'] and x['state']['wgsl']!=b['state']['wgsl'] and x['state']['serial']>r['state']['serial'] and y['state']['serial']>x['state']['serial'],'healthy native graph replacement/fresh actual fence')
es=c['events'];owner=c['owner'];need(event(es,type='pointerdown',pointer=owner,pointerType='mouse',node=c['hit']['id'],trusted=True) and event(es,type='pointermove',pointer=owner,buttons=1,trusted=True) and event(es,type='pointerup',pointer=owner,trusted=True),'ordinary actual owner movement/release')
need(event(es,type='keydown',key='Enter',text='Reset Layout',trusted=True) and event(es,type='change',id='shader-preset',trusted=True),'healthy actual reset/preset event')
need(set(x.name for x in a.raw.iterdir())==files and len(files)==brief['rawFiles']==31,'exact raw10 frames +10 graphs+10 WGSL +receipt')
print(json.dumps({'schema':'tria-r114-graph-pointer-independent-v1','phase':a.phase,'controlledTargets':4,'controlledHealthy':2,'browserTargets':1,'browserHealthy':1,'rawFiles':31,'receipt':P(read(a.raw/'receipt.json')),'compilerInputs':len(inputs),'cancelledNodeChanged':old,'scope':'trusted actual page pointer and graph layout; native CPU/WASM invariant'},sort_keys=True))
