#!/usr/bin/env python3
"""Independent strict R113 captured timeline camera observer. No browser runtime."""
import argparse,hashlib,json,pathlib,re
p=argparse.ArgumentParser()
p.add_argument('phase',choices=['old','new'])
p.add_argument('root',type=pathlib.Path)
p.add_argument('html',type=pathlib.Path)
p.add_argument('binding',type=pathlib.Path)
p.add_argument('raw',type=pathlib.Path)
p.add_argument('source_stdout',type=pathlib.Path)
p.add_argument('source_stderr',type=pathlib.Path)
p.add_argument('source_exit',type=pathlib.Path)
p.add_argument('browser_stdout',type=pathlib.Path)
p.add_argument('browser_stderr',type=pathlib.Path)
p.add_argument('browser_exit',type=pathlib.Path)
p.add_argument('--chromium-version')
p.add_argument('--expected-template-sha256',required=True)
p.add_argument('--expected-compiler-count',type=int,required=True)
a=p.parse_args()
if a.phase!='new' or a.expected_compiler_count<=0: raise AssertionError('ordinary current NEW only')
H=lambda b:hashlib.sha256(b).hexdigest()
P=lambda b:{'bytes':len(b),'sha256':H(b)}
read=lambda p:p.read_bytes()
J=lambda p:json.loads(read(p))
def need(v,m):
    if not v: raise AssertionError(m)
old=a.phase=='old'; want=1 if old else 0
for q in [a.source_stderr,a.browser_stderr]:need(read(q)==b'',q)
for q in [a.source_exit,a.browser_exit]:need(int(read(q))==want,q)
source=read(a.root/'apps/studio/index.html');text=source.decode()
need(H(source)==a.expected_template_sha256 and (H(source)=='c71d3af966a397e856081234b7c3c72243bc34149bfc8135232e6d7143d41cda')==old,'exact phase source identity')
marks=[('scenes','const SCENES = [','// Exact scene-builder file'),('state','let t = 0, yaw =','const forcedCpu ='),('timeline','function syncTimelinePosition() {','function syncSelectedClipRange() {'),('render','function renderFrame() {','// Orbit, zoom, gizmo manipulation'),('pointer','// Orbit, zoom, gizmo manipulation','// Wire controls'),('transport', "$('play').onclick =", "$('engine').onchange =")]
segments={}
for n,x,y in marks:
    need(text.count(x)==text.count(y)==1 and text.index(x)<text.index(y),n)
    segments[n]=H(text[text.index(x):text.index(y)].encode())
tap=read(a.source_stdout).decode()
def marker(prefix):
    return [json.loads(l.split(prefix,1)[1]) for l in tap.splitlines() if l.startswith('# '+prefix)]
need(marker('R113_TIMELINE_SOURCE ')==[{'sourceSHA256':H(source),'segments':segments}],'literal source marker')
rows=marker('R113_TIMELINE_ROW ')
need([r['label'] for r in rows]==['held-scrub','held-playback','idle-local','nonlocal','cancel'],'all exact controlled labels')
need(re.findall(r'^# pass (\d+)$',tap,re.M)==[str(3 if old else 5)] and re.findall(r'^# fail (\d+)$',tap,re.M)==[str(2 if old else 0)] and re.findall(r'^# tests (\d+)$',tap,re.M)==['5'],'exact TAP counts')
outcomes=re.findall(r'^(not ok|ok) (\d+) - (R113_[^\n]+)$',tap,re.M)
need([x[0] for x in outcomes]==(['not ok','not ok','ok','ok','ok'] if old else ['ok']*5) and [x[1] for x in outcomes]==list('12345'),'ordered exact per-test outcome')
for counter in ('cancelled','skipped','todo','suites'):
    need(re.findall(r'^# '+counter+r' (\d+)$',tap,re.M)==['0'],'no '+counter)
need(not re.search(r'^\s*(?:not )?ok \d+[^\n]*#\s*(?:SKIP|TODO)\b',tap,re.M|re.I),'no skipped/todo test directives')
titles=[x[2] for x in outcomes]
need(titles==['R113_REQUIRED held scrub advances time without changing captured camera basis','R113_REQUIRED live playback advances time without changing captured camera basis','R113_POSITIVE idle local timeline still orbits and scrubs','R113_POSITIVE nonlocal timeline preserves camera yaw','R113_POSITIVE cancel clears ownership and resumes normal local timeline camera'],'exact controlled test title inventory')
for r in rows[:2]:
    before,at,move,released=(r[k] for k in ('before','at','moved','released'))
    need(before['owner']==at['owner']==move['owner']==7 and released['owner'] is None and at['t']>before['t'] and at['last']['t']==at['t'] and not at['signals'],'controlled held actual time')
    need((at['last']['yaw']==before['last']['yaw'])!=old and (move['moves'][-1]['yaw']==before['last']['yaw'])!=old,'controlled phase yaw')
    need(abs(released['last']['yaw']-(.65+released['t']*.22))<1e-12,'released orbit basis')
need(rows[2]['after']['last']['yaw']!=rows[2]['before']['last']['yaw'] and rows[2]['after']['t']==2 and rows[3]['after']['last']['yaw']==rows[3]['before']['last']['yaw'] and rows[3]['after']['t']==2 and rows[4]['after']['owner'] is None and rows[4]['fresh']['t']==3,'healthy source controls')
receipt=J(a.raw/'receipt.json');brief=J(a.browser_stdout)
need(receipt['schema']==brief['schema']=='tria-r113-studio-timeline-gizmo-browser-v1' and receipt['phase']==brief['phase']==a.phase and receipt['passed']==brief['passed']==(not old),'phase browser')
need(receipt['playwright']=='1.62.1' and re.fullmatch(r'[0-9]+(?:\.[0-9]+){3}',receipt['browser']) and receipt['signals']=={'errors':[],'external':[],'http':[]},'browser tool and error envelope')
# Exact browser version becomes mandatory when the isolated runner supplies its independently pinned value.
if a.chromium_version is not None:need(receipt['browser']==a.chromium_version,'exact runner-pinned Chromium build')
binding=J(a.binding);html=read(a.html)
need(binding['mode']=='fresh_build' and binding['inputs']['files']['apps/studio/index.html']==H(source) and H(html) in binding['outputs'].values(),'actual compiler binding')
inputs=binding['inputs']['files']
need(len(inputs)==receipt['source']['compilerCount']==a.expected_compiler_count and H(json.dumps(inputs,sort_keys=True,separators=(',',':')).encode())==binding['inputs']['sha256']==receipt['source']['compilerSHA256'],'compiler inventory')
for n,h in inputs.items():need(H(read(a.root/n))==h,n)
helper=read(a.root/'scripts/r107-studio-gizmo-camera/ordinary-browser.cjs');fixture=read(a.root/'scripts/r107-studio-gizmo-camera/fixture.glb')
need(H(helper)=='a98e06743a88a14b0c01dd61f80264590b04361a5c4213a2bdcd5943fb1ed2e6' and H(fixture)=='c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f','historical actual fixture')
need(receipt['source']=={'template':P(source),'studio':P(html),'binding':P(read(a.binding)),'compilerCount':a.expected_compiler_count,'compilerSHA256':binding['inputs']['sha256'],'helper':P(helper),'fixture':P(fixture)},'exact browser source')
cases=receipt['cases'];need([c['kind'] for c in cases]==['control','scrub','playback','cancel'],'exact case inventory')
files={'receipt.json'};documents={}
def hist(s,u,r=0):
    need(s['history']=={'undoCount':u,'redoCount':r,'nextUndo':'transform' if u else None,'nextRedo':'transform' if r else None} and [s['undo'],s['redo']]==[u>0,r>0],'native history')
def capture(c,name):
    row=c['caps'][name];s=row['state']
    for typ,suffix in [('pixel','rgba'),('document','json')]:
        v=row[typ];n=c['kind']+'-'+name+'.'+suffix
        need(v['file']==n and n not in files,'raw inventory');files.add(n)
        raw=read(a.raw/n);need(P(raw)=={k:v[k] for k in ('bytes','sha256')},n)
        if typ=='pixel':
            w,h=s['frame']['physical'];need(len(raw)==w*h*4 and all(v==255 for v in raw[3::4]) and any(raw[i]!=raw[i%4] for i in range(0,len(raw),4)),'actual nonflat RGBA')
        else:documents[c['kind'],name]=json.loads(raw)
    need(s['scene']==10 and s['backend']=='CPU · Rust/WASM' and s['frame']['scene']=='10' and not s['frame']['hidden'] and s['frame']['gpuHidden'] and not s['dirty'] and not s['busy'] and not s['playing'],'actual settled frame')
    return s
def D(c,n):return documents[c['kind'],n]
def nodes(c,n):return D(c,n)['nodes']
def camera(c,n):return D(c,n)['camera']
def held(s,owner):
    need(s['dragging'] and s['captured'] and s['owner']==owner,'capture ownership');hist(s,0)
for c in cases:
    k=c['kind']; names=['ready','held1']+(['timeline'] if k!='control' else [])+(['held2'] if k!='cancel' else [])+['released']+(['undone'] if k!='cancel' else [])+['idle-before','idle-after']
    need(list(c['caps'])==names,k+' case frame inventory');s={n:capture(c,n) for n in names};pointer=c['pointer'];owner=pointer['owner'];need(pointer['pointerType']=='mouse' and pointer['down']['trusted'] and pointer['down']['pointer']==owner,'trusted down')
    need(any(e['type']=='gotpointercapture' and e['trusted'] and e['pointer']==owner for e in pointer['events']) and any(e['type']=='lostpointercapture' and e['trusted'] and e['pointer']==owner for e in pointer['events']),'actual capture lifecycle')
    hist(s['ready'],0);held(s['held1'],owner);need(camera(c,'ready')==camera(c,'held1') and nodes(c,'ready')!=nodes(c,'held1'),'healthy initial drag')
    if k!='control':
        x=c['action'];held(s['timeline'],owner);need(s['timeline']['t']>s['held1']['t']+.5 and nodes(c,'timeline')==nodes(c,'held1'),'time progresses but authored pose unchanged')
        need((camera(c,'timeline')==camera(c,'held1'))==x['frozen']==(not old),'captured camera policy')
        ev=x['events']
        if k=='playback':
            w=x['playingWitness'];need(w['state']['playing'] and w['state']['captured'] and w['state']['owner']==owner and w['state']['t']>s['held1']['t']+.6 and w['document']['nodes']==nodes(c,'held1'),'actively playing actual native witness')
            need((w['document']['camera']==camera(c,'held1'))==(not old),'live camera policy')
            need(len([e for e in ev if e['type']=='click' and e['id']=='play' and e['trusted'] and e['owner']==owner and e['captured']])==2,'two trusted play activations')
        else:
            need(any(e['type']=='keydown' and e['id']=='scrub' and e['key']=='End' and e['trusted'] and e['owner']==owner and e['captured'] for e in ev) and any(e['type']=='input' and e['id']=='scrub' and e['trusted'] and e['owner']==owner and e['captured'] for e in ev),'trusted scrub')
    else:need(c['action'] is None,'control no timeline intervention')
    need(not s['released']['dragging'] and not s['released']['captured'] and s['released']['owner'] is None,'released owner')
    if k=='cancel':
        hist(s['released'],0);need(nodes(c,'ready')==nodes(c,'released') and any(e['type']=='keydown' and e['key']=='Escape' and e['trusted'] for e in pointer['events']),'cancel exact authored rollback')
    else:
        held(s['held2'],owner);hist(s['released'],1);hist(s['undone'],0,1);need(nodes(c,'released')==nodes(c,'held2') and nodes(c,'undone')==nodes(c,'ready'),'one command and undo exact')
        need([m['index'] for m in pointer['motion']]==[1,2] and all(m['event']['trusted'] and m['event']['pointer']==owner for m in pointer['motion']),'two actual endpoint moves')
    need(s['idle-after']['t']!=s['idle-before']['t'] and camera(c,'idle-after')!=camera(c,'idle-before') and nodes(c,'idle-after')==nodes(c,'idle-before'),'idle timeline retains orbit and authored state')
base=cases[0];comparisons=[]
for c in cases[1:3]:
    need(c['pointer']['points']==base['pointer']['points'] and c['pointer']['rect']==base['pointer']['rect'] and nodes(c,'ready')==nodes(base,'ready') and nodes(c,'held1')==nodes(base,'held1'),'exact matched pointer baseline')
    x,y=nodes(c,'held2'),nodes(base,'held2');dy=x[0]['translation'][1]-y[0]['translation'][1];same=x==y
    need(same!=old and (abs(dy)>1e-4 if old else abs(dy)<1e-6),'authored pose outcome')
    if not old:need(camera(c,'held2')==camera(base,'held2'),'frozen captured camera basis')
    comparisons.append({'kind':c['kind'],'frozen':not old,'dy':dy,'same':same})
need(comparisons==receipt['comparisons']==brief['comparisons'],'independent comparison')
need(set(x.name for x in a.raw.iterdir())==files and len(files)==59 and brief['rawFiles']==59,'complete raw witness inventory')
print(json.dumps({'schema':'tria-r113-studio-timeline-gizmo-independent-v1','phase':a.phase,'controlledTargets':2,'controlledHealthy':3,'browserTargets':2,'browserHealthy':2,'rawFiles':len(files),'receipt':P(read(a.raw/'receipt.json')),'comparisons':comparisons,'compilerInputs':a.expected_compiler_count,'scope':'actual trusted CPU/WASM page pointer and timeline, no physical GPU'},sort_keys=True))
