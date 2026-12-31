#!/usr/bin/env python3
"""Strict test-only R102 raw, actual source and old/desired classification verifier."""
import argparse,base64,gzip,hashlib,io,json,re,struct,subprocess,sys
from pathlib import Path
BASE='scripts/r102-studio-legacy-import-transaction/'
FIX='scripts/r96-studio-import-recovery/fixtures.json'
HDR_SRC='apps/studio/src/r86_local_ibl_tests.rs'
SOURCE='b81ccdda7a5fadb7279e458c78d9221f6ff46bf8'
TREE='657013538b8b25164c4825a58be728d27a81737f'
OLD_PIN='e2da87f6a990bff88d8d1d9d864ca60674697e03e4a60b21f03b2fbe78b4a832'
PRODUCT=('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs')
NORMAL=BASE+'normalized-v2/'
TESTS=(FIX,HDR_SRC,BASE+'old-baseline.json',BASE+'browser.cjs',BASE+'verify.py',BASE+'README.md',NORMAL+'browser.cjs',NORMAL+'verify.py',NORMAL+'README.md',NORMAL+'source-check.cjs',NORMAL+'prepare-current.py',NORMAL+'run-current.sh')
VIEWS=(('desktop',1440,900),('mobile',390,844))
CASES=('pair-redo','single-redo','pair-aba','single-cancelled-gesture')
ROWS=('reference-single','wrong','cancel','reference-pair',*[s for tag in CASES for s in ([tag+'-edited',tag+'-anchor-hidden',tag+'-anchor',tag+'-held',tag+'-drag',tag+'-cancelled-visible',tag+'-intervened',tag+'-result'] if tag.endswith('gesture') else [tag+'-edited',tag+'-anchor',tag+'-held',tag+'-redone',tag+'-intervened',tag+'-result'] if tag.endswith('aba') else [tag+'-edited',tag+'-anchor',tag+'-held',tag+'-redone',tag+'-result'])], 'rehabilitate',*[f'overlay-only-{n}' for n in ('edited','anchor-hidden','anchor','held','intervened','result')],'hdr-idle-edited','hdr-idle-anchor','hdr-idle-adopted','hdr-magic-edited','hdr-magic-anchor','hdr-magic-held','hdr-magic-redone','hdr-magic-result')
EXT='r75-paired.gltf';BIN='R75Geometry.bin';GLB='r75-embedded.glb';INCOMING='r102-incoming.glb';HDR='r102-ambient.hdr';HDR_MAGIC='r102-ambient-magic.glb'
LEFT,RIGHT='R75PairRed','R75PairBlue'
STALE='Could not load asset: The scene changed while reading these files. Choose the local asset again.'
WRONG='Could not load asset: Choose the named .bin companion "R75Geometry.bin", not "wrong.bin".'
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:dict(bytes=len(b),sha256=H(b))
def need(x,msg):
    if not x:raise AssertionError(msg)
def strict(b):
    def keys(rows):
        d={}
        for k,v in rows:need(k not in d,'duplicate key '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=keys,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def safe(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,'unsafe path '+str(p));return p.read_bytes()
def git(r,*args):return subprocess.check_output(['git','-C',str(r),*args])
def tracked(r,n):
    b=safe(r/n);need(b==git(r,'show','HEAD:'+n),'changed tracked source '+n);return b
def ct(r):
    a=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(len(a)==2 and all(re.fullmatch('[0-9a-f]{40}',n)for n in a)and not git(r,'status','--porcelain','--untracked-files=no'),'exact clean git checkout')
    return dict(commit=a[0],tree=a[1])
def provenance(a,d,want):
    t,b,p,bp,op,hp=(x.resolve()for x in (a.test_source,a.build_source,a.pages,a.binding,a.origin,a.expected_host));s=d['source']
    host,build=ct(t),ct(b);need((s['commit'],s['tree'],s['buildCommit'],s['buildTree'])==(host['commit'],host['tree'],build['commit'],build['tree']),'exact source and host')
    run=dict(runId=s['runId'],attempt=s['attempt'],job=s['job']);need(type(run['runId'])is int and run['runId']>0 and type(run['attempt'])is int and run['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',run['job']),'actual runner tuple')
    need(strict(safe(hp))==dict(host=host,build=build,runner=run),'external exact host pin')
    ob=tracked(t,BASE+'old-baseline.json');old=strict(ob);need(H(ob)==OLD_PIN and old['source']==dict(commit=SOURCE,tree=TREE),'frozen accepted B')
    is_old=build==old['source'];need(is_old is (not want)and s['isOld']is is_old,'old/current actual source mode')
    if is_old:
        need(git(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[SOURCE],'old test/host direct child of accepted B')
        for n in PRODUCT:need(tracked(t,n)==tracked(b,n),'old host product byte-equivalent '+n)
    pins={n:pair(tracked(b,n))for n in PRODUCT};need(not is_old or pins==old['sourceFiles'],'accepted old product pins')
    need(s['files']=={**pins,**{n:pair(tracked(t,n))for n in TESTS}},'literal source/test files')
    fixture=tracked(t,FIX);need(pair(fixture)==old['fixture']['source']==d['fixtureSource']and fixture==tracked(b,FIX),'literal accepted fixture')
    f=strict(fixture);need(f['schema']=='tria-r96-admitted-r75-literal-wires-v1' and set(f['files'])=={EXT,BIN,GLB},'accepted fixture names')
    wires={n:pair(base64.b64decode(x['base64'],validate=True))for n,x in f['files'].items()}
    need(all(wires[n]=={k:x[k]for k in ('bytes','sha256')}for n,x in f['files'].items()),'literal accepted fixture wires')
    hdr=b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 2 +X 4\n'+bytes([224,24,16,131,200,32,24,131])*4
    need(pair(tracked(t,HDR_SRC))==old['fixture']['hdrSource'] and pair(hdr)==old['fixture']['hdrWire'],'literal admitted R86 HDR reference')
    wires[HDR]=pair(hdr);need(d['wires']==wires,'actual fixture wire pins')
    html=safe(p/'studio/index.html');bb=safe(bp);binding=strict(bb);need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build')and len(html)<=8*1024*1024 and b'__WASM__'not in html,'actual HTML binding')
    need(binding['outputs']=={'dist/Tria-Studio.html':H(html)},'literal HTML output')
    files=binding['inputs']['files'];need(H(json.dumps(files,sort_keys=True,separators=(',',':')).encode())==binding['inputs']['sha256'],'closure declared hash')
    for n,h in files.items():need(H(tracked(b,n))==h,'build input '+n)
    sys.path.insert(0,str(b/'scripts'));from artifact_inputs import input_snapshot
    names={n.decode()for n in git(b,'ls-tree','-r','--name-only','-z','HEAD').split(b'\0')if n}
    need(input_snapshot(b,names,'studio')==binding['inputs'],'independent full Studio closure')
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);need(m,'embedded WASM')
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
    need(wasm[:8]==b'\0asm\1\0\0\0'and len(wasm)<=64*1024*1024 and H(wasm)==binding['embedded_wasm_sha256'],'actual WASM bytes')
    built={**pair(html),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(files),'inputSha256':binding['inputs']['sha256']}
    o_bytes=safe(op);o=strict(o_bytes);need(H(o_bytes)==a.expected_origin_sha and s['origin']==pair(o_bytes)and o['source']==build and o['studio']==built==s['built'] and o['compileOrigin']==s['compileOrigin'],'actual served bytes and precise external origin')
    if is_old:need(o_bytes==ob and built==old['studio']and o['compileOrigin']==dict(runId=52910887995,attempt=1,job='build')and run['runId']!=o['compileOrigin']['runId'],'exact original accepted Pages compile reused')
    else:need(o['schema']=='tria-r102-studio-legacy-import-current-origin-v2'and o['normalization']=='gizmo-overlay-paired-hidden-full-frame-v2'and o['mode']=='fresh_for_observation'and o['compileOrigin']==run,'current same Pages compile')
    need(s['normalization']=='gizmo-overlay-paired-hidden-full-frame-v2','normalized V2 exact scenario identity')
    return s,wires
def glb(b):
    need(b[:4]==b'glTF'and struct.unpack_from('<II',b,4)==(2,len(b)),'GLB header')
    pos=12;chunks=[]
    while pos<len(b):
        need(pos+8<=len(b),'GLB chunk header');n,k=struct.unpack_from('<I4s',b,pos);pos+=8;need(n%4==0 and pos+n<=len(b),'GLB chunk extent');chunks.append((k,b[pos:pos+n]));pos+=n
    need([k for k,_ in chunks] in ([b'JSON'],[b'JSON',b'BIN\0']),'GLB chunk order')
    return strict(chunks[0][1])
def actual_click(a,id,v):
    e=a['event'];need(a['id']==e['id']==id and e['trusted']is True and type(e['detail'])is int and (e['detail']==0)==(v=='desktop')and a['activation']==('keyboard'if v=='desktop'else'touch'),'actual trusted activation '+id)
    if v=='desktop':need(a['focus']['id']==id and a['focus']['focusVisible']is True and a['focus']['documentHasFocus']is True,'actual keyboard focus '+id)
def history(s,u,r):
    need(s['history']==dict(undoCount=u,redoCount=r,nextUndo='transform'if u else None,nextRedo='transform'if r else None)and (s['undo'],s['redo'])==(bool(u),bool(r)),'native exact authored history')
def doc(raw,x,y=0):
    d=strict(raw['document']);need([n['name']for n in d['nodes']]==[LEFT,RIGHT]and [n['translation']for n in d['nodes']]==[[x,y,0],[.625,0,0]],'actual author transforms')
    for label in ('asset','branch'):
        b=raw[label]
        if b is None:continue
        j=glb(b);ns=[n for n in j['nodes']if 'mesh'in n]
        need([n['name']for n in ns]==([LEFT]if label=='branch'else[LEFT,RIGHT])and [n['translation']for n in ns]==([[x,y,0]]if label=='branch'else[[x,y,0],[.625,0,0]]),'actual static GLB node transforms')
    return d
def selected(s,u,r,x):
    history(s,u,r);need(s['name']==GLB and s['nativeName']==s['picked']==LEFT and s['translation']==dict(nodeId=str(s['tree'][0]['id']),translation=[x,0,0])and [n['id']for n in s['tree']if n['selected']]==[s['tree'][0]['id']],'actual selected authored row')
def fresh(s,raw,name,reference,prior=None):
    history(s,0,0);need(s['name']==name and s['scene']==10 and not s['nativeName'] and s['picked']=='—' and not any(n['selected']for n in s['tree'])and s['branch']['nodeId']is None and not s['busy']and not s['dragging']and s['staticExport']is (name!=EXT),'actual genuine fresh scene')
    need([n['name']for n in s['tree']]==[LEFT,RIGHT]and not s['iblNative']['custom'],'fresh scene names/source')
    if prior:need(s['tree'][0]['id']>prior['tree'][-1]['id'],'actual new native IDs')
    doc(raw,-.625);need(all(raw[k]==reference[k]for k in ('pixels','document','packet','asset'))and raw['branch']is None,'actual valid replacement equals healthy independent wire')
def same_state(a,b,overlay=None):
    keys=('scene','name','t','yaw','pitch','zoom','playing','dragging','owner','captured','backend','engine','physical','staticExport','address','settings','direct','groupFrame','undo','redo','tree','parents','nativeName','picked','branch','translation','restoreNative','gizmo','history','readiness','iblNative')
    for k in keys:
        if k=='gizmo' and overlay is not None:
            need((a[k]['visible'],b[k]['visible'])==overlay and a[k]['hasTarget']is b[k]['hasTarget']is True and {n:x for n,x in a[k].items()if n!='visible'}=={n:x for n,x in b[k].items()if n!='visible'},'exact explicitly controlled gizmo overlay')
        else:need(a[k]==b[k],'same authoritative scene/history/selection '+k)
def visual_overlay(a,b,ra,rb,from_visible,to_visible):
    same_state(a,b,(from_visible,to_visible))
    need([{k:x for k,x in n.items()if k!='tabIndex'}for n in a['hierarchy']]==[{k:x for k,x in n.items()if k!='tabIndex'}for n in b['hierarchy']],'same visible semantic hierarchy')
    need(all(ra[k]==rb[k]for k in ('document','packet','hierarchy','asset','branch'))and ra['pixels']!=rb['pixels'],'actual overlay raster difference, all five whole native wires equal')
def overlay_gate(g,h):
    expect=dict(name=h['heldName'],started=True,releaseReady=True,resolved=h['resolveStart'],busy=True)
    need(g==dict(before=expect,after=expect),'same actual original pending read before and after trusted Hide')
def same_author(a,b):
    need({k:v for k,v in a.items()if k!='iblNative'}=={k:v for k,v in b.items()if k!='iblNative'},'exact normalized state')
def recovery(s,problem):
    t=s['target'];need(t['counts']==[1,1,1,1]and t['message']['text']==(problem or '')and t['group']['hidden']is (problem is None)and t['group']['role']=='region'and t['group']['liveDescendants']==0 and s['notice']['role']=='status','actual persistent single recovery region')
    for k in ('retry','dismiss'):
        x=t[k];enabled=problem is not None and not s['busy'];need(x['disabled']is not enabled and x['ariaDisabled']==str(not enabled).lower()and x['tabIndex']==(0 if enabled else -1),'recovery actionability')
def chooser(a,v,names,wires,button='open'):
    actual_click(a['action'],button,v)
    need(a['input']=={'id':'file','accept':['.bin','.exr','.glb','.gltf','.hdr','.obj','.otf','.ply','.ttf'],'multiple':True} and a['chooserDelta']==1,'actual legacy chooser')
    need(a['selected']==[dict(name=n,bytes=wires[GLB if n==INCOMING else HDR if n==HDR_MAGIC else BIN if n=='wrong.bin' else n]['bytes'])for n in names],'actual selected names and lengths')
def verify_hold(h,release,v,names,gate,wires):
    chooser(h['action'],v,names,wires)
    need(h['heldName']==gate and h['actualReadStarted']is h['busy']is True and h['action']['reads']==h['action']['selected']and h['action']['reads'][-1]['name']==gate,'real read order and busy')
    expected=wires[GLB if gate==INCOMING else HDR if gate==HDR_MAGIC else gate]
    actual=base64.b64decode(release['base64'],validate=True);need(pair(actual)==expected and {k:v for k,v in release.items()if k!='base64'}==dict(name=gate,actualOriginalRead=True,**expected),'actual original deferred read bytes')
def actual_lane(l,e,v,w,h,want,wires,seen):
    need((l['view'],l['w'],l['h'])==(v,w,h)and l['targetPassed']is want and l['chooserCount']==19 and l['downloads']==0,'actual lane and whole chooser inventory')
    caps=l['caps'];need(len(ROWS)==43 and set(caps)==set(ROWS),'exact 43 row inventory')
    raw={};exts={'pixels':'rgba','document':'json','packet':'packet.json','hierarchy':'tree.json','asset':'glb','branch':'branch.glb'}
    for row,c in caps.items():
        s=c['state'];need(s['scene']==10 and s['engine']=='cpu' and s['backend']=='CPU · Rust/WASM'and not s['playing'],'actual CPU route')
        rb={}
        for k,ext in exts.items():
            q=c[k]
            if q is None:need(k in ('asset','branch'),'required raw missing');rb[k]=None;continue
            name=v+'-'+row+'.'+ext;need(q['file']==name and name not in seen,'literal unique raw file');seen.add(name);b0=safe(e/name);need(pair(b0)=={k:q[k]for k in ('bytes','sha256')},'raw byte pin')
            if k=='pixels':need((q['w'],q['h'],q['serial'])==(*s['physical'],s['serial'])and len(b0)==q['w']*q['h']*4 and len(set(b0))>2,'actual raw RGBA dimensions')
            if k in ('asset','branch'):glb(b0)
            rb[k]=b0
        need((rb['asset']is not None)==s['staticExport'] and (rb['branch']is not None)==(s['branch']['nodeId']is not None),'authoritative native availability')
        need(strict(rb['hierarchy'])==dict(tree=s['tree'],parents=s['parents']) and strict(rb['packet'])['document']==rb['document'].decode(),'exact native packet/tree join')
        raw[row]=rb
    st=lambda row:caps[row]['state']
    refs={'pair':raw['reference-pair'],'single':raw['reference-single']}
    fresh(st('reference-single'),refs['single'],INCOMING,refs['single']);fresh(st('reference-pair'),refs['pair'],EXT,refs['pair'])
    need(all(refs['pair'][k]==refs['single'][k]for k in ('pixels','document')),'genuine source pair and embedded whole doc/frame')
    for tag in ('wrong','cancel'):
        need(raw[tag]==refs['single'],'actual wrong/cancel unchanged raw');same_state(st('reference-single'),st(tag));recovery(st(tag),WRONG)
    a=l['actions'];chooser(a['reference-single'],v,[INCOMING],wires);chooser(a['wrong'],v,[EXT,'wrong.bin'],wires);chooser(a['cancel'],v,[],wires,'retry-local-import');chooser(a['reference-pair'],v,[EXT,BIN],wires,'retry-local-import')
    need(a['wrong']['reads']==[dict(name=EXT,bytes=wires[EXT]['bytes'])]and a['cancel']['reads']==[],'invalid companion rejected before bin read, true cancel')
    need(set(l['cases'])==set(CASES),'exact intended witnesses')
    result=[]
    for tag in CASES:
        is_pair=tag.startswith('pair-');aba=tag.endswith('aba');gesture=tag.endswith('gesture');q=l['cases'][tag]
        ed,anchor,held=map(lambda n:tag+'-'+n,('edited','anchor','held'));inter=q['intervened'];final=tag+'-result'
        need(inter==tag+('-intervened'if aba or gesture else '-redone'),'exact intervention row')
        selected(st(ed),1,0,-.25);selected(st(anchor),0,1,-.625);selected(st(held),0,1,-.625)
        need(not st(anchor)['busy']and st(held)['busy']and st(inter)['busy']and not st(final)['busy']and raw[anchor]==raw[held] and st(anchor)['serial']==st(held)['serial'],'actual read held without scene mutation')
        doc(raw[anchor],-.625);doc(raw[ed],-.25);need(raw[anchor]['document']!=raw[ed]['document']and raw[anchor]['pixels']!=raw[ed]['pixels'],'actual authored local edit')
        verify_hold(q['hold'],q['release'],v,[EXT,BIN]if is_pair else[INCOMING],BIN if is_pair else INCOMING,wires)
        chooser(a[tag+'-source-load'],v,[GLB],wires);actual_click(a[tag+'-translate']['action'],'apply-local-translation',v);actual_click(a[tag+'-undo'],'undo-edit',v)
        need(a[tag+'-translate']['events'] and all(x['trusted']is True and x['id']=='local-position-x'for x in a[tag+'-translate']['events'])and a[tag+'-translate']['events'][-1]['value']=='-0.25','actual trusted authored numeric edit')
        if gesture:
            actual_click(a[tag+'-show'],'gizmo-visible',v);g=q['gesture'];s=st(tag+'-drag');need(s['dragging']is s['captured']is s['busy']is True and s['owner']==g['owner']and raw[tag+'-drag']['branch']is None and raw[tag+'-drag']['asset']is not None,'actual captured native gesture')
            history(s,0,1);d0=doc(raw[held],-.625);d1=strict(raw[tag+'-drag']['document']);moved=d1['nodes'][0]['translation'];need(moved[0]==-.625 and moved[1]!=0 and moved[2]==0,'actual pointer movement of selected node');doc(raw[tag+'-drag'],-.625,moved[1])
            d1['nodes'][0]['translation']=d0['nodes'][0]['translation'];need(d1==d0 and raw[tag+'-drag']['pixels']!=raw[held]['pixels'],'actual moved preview only')
            k='touch'if v=='mobile'else'mouse';end='touchCancel'if v=='mobile'else'Escape';need(g['pointerType']==k and g['end']==end and g['captureAtStart']is g['captureBeforeEnd']is True and g['captureAfter']is False and g['points']['hits']==['CANVAS','CANVAS'],'accepted captured gesture lifecycle')
            need(all(x['trusted']is True for x in g['events'])and all(any(x['type']==ty and x['id']==g['owner'] and x['pointerType']==k for x in g['events'])for ty in ('pointerdown','pointermove','pointercancel'if v=='mobile'else'pointerup')),'actual trusted gesture and release')
            hidden=tag+'-anchor-hidden';cancelled=tag+'-cancelled-visible'
            selected(st(hidden),0,1,-.625);selected(st(cancelled),0,1,-.625)
            need(not st(hidden)['busy'] and st(anchor)['serial']>st(hidden)['serial'] and st(cancelled)['busy'] and not st(cancelled)['dragging'] and not st(cancelled)['captured'] and st(cancelled)['serial']>s['serial'],'real held gesture cancellation settled')
            visual_overlay(st(hidden),st(anchor),raw[hidden],raw[anchor],False,True)
            visual_overlay(st(held),st(cancelled),raw[held],raw[cancelled],True,True)
            actual_click(a[tag+'-hide'],'gizmo-visible',v);overlay_gate(g['overlayGate'],q['hold'])
            visual_overlay(st(cancelled),st(inter),raw[cancelled],raw[inter],True,False)
            need(raw[hidden]==raw[inter] and st(inter)['serial']>st(cancelled)['serial'],'full unmodified hidden frames and all five native wires exact before/after gesture cancellation')
            same_state(st(hidden),st(inter));selected(st(inter),0,1,-.625)
        else:
            need(q['gesture']is None,'no synthetic gesture')
            redone=tag+'-redone';actual_click(a[tag+'-redo'],'redo-edit',v);selected(st(redone),1,0,-.25);need(raw[redone]==raw[ed] and raw[redone]!=raw[held],'actual Redo matches earlier accepted edit')
            if aba:actual_click(a[tag+'-undo-aba'],'undo-edit',v);selected(st(inter),0,1,-.625);need(raw[held]==raw[inter],'exact ABA returns identical raw and history');same_state(st(held),st(inter))
        if want:
            need(q['result']=='retained'and raw[final]==raw[inter]and st(final)['serial']==st(inter)['serial']and st(final)['active']['id']==st(inter)['active']['id'],'exact stale retained scene and focus')
            same_state(st(inter),st(final));recovery(st(final),STALE);need(st(final)['notice']['text']==STALE and not st(final)['notice']['hidden'],'exact stale announcement')
        else:
            need(q['result']=='legacy_replaced'and st(final)['serial']>st(inter)['serial'],'specific actual old late replacement, not arbitrary error')
            fresh(st(final),raw[final],EXT if is_pair else INCOMING,refs['pair'if is_pair else'single'],st(inter));recovery(st(final),None);need(not st(final)['notice']['text'].startswith('Could not load asset:'),'old valid fresh success')
        result.append(q['result'])
    chooser(a['rehabilitate'],v,[EXT,BIN],wires,'retry-local-import'if want else'open');fresh(st('rehabilitate'),raw['rehabilitate'],EXT,refs['pair'],st('pair-redo-result'));recovery(st('rehabilitate'),None)
    # Independently reject false invalidation caused by Hide alone.
    tag='overlay-only';ed,hidden,anchor,held,inter,final=(tag+'-'+n for n in ('edited','anchor-hidden','anchor','held','intervened','result'))
    chooser(a[tag+'-source-load'],v,[GLB],wires);actual_click(a[tag+'-translate']['action'],'apply-local-translation',v);actual_click(a[tag+'-undo'],'undo-edit',v)
    need(a[tag+'-translate']['events'] and all(x['trusted']is True and x['id']=='local-position-x'for x in a[tag+'-translate']['events']) and a[tag+'-translate']['events'][-1]['value']=='-0.25','actual overlay-only authored edit before hold')
    selected(st(ed),1,0,-.25);doc(raw[ed],-.25)
    for r in (hidden,anchor,held,inter):selected(st(r),0,1,-.625);doc(raw[r],-.625)
    need(raw[ed]['document']!=raw[hidden]['document']and raw[ed]['pixels']!=raw[hidden]['pixels'],'actual overlay-only prior edit')
    actual_click(a[tag+'-show'],'gizmo-visible',v);actual_click(a[tag+'-hide'],'gizmo-visible',v)
    need(not st(hidden)['busy'] and st(anchor)['serial']>st(hidden)['serial'] and not st(anchor)['busy'] and st(held)['busy'] and st(inter)['busy'] and not st(final)['busy'] and not any(st(r)['dragging']or st(r)['captured'] or st(r)['owner']is not None for r in (hidden,anchor,held,inter,final)),'no accepted gesture in overlay-only control')
    need(raw[anchor]==raw[held]and st(anchor)['serial']==st(held)['serial'],'overlay-only real read hold untouched');same_state(st(anchor),st(held))
    visual_overlay(st(hidden),st(anchor),raw[hidden],raw[anchor],False,True)
    visual_overlay(st(held),st(inter),raw[held],raw[inter],True,False)
    need(raw[hidden]==raw[inter]and st(inter)['serial']>st(held)['serial'],'overlay-only complete hidden frame/raw match');same_state(st(hidden),st(inter))
    h=a[tag+'-load'];verify_hold(h['hold'],h['release'],v,[INCOMING],INCOMING,wires);overlay_gate(h['overlayGate'],h['hold'])
    need(type(h['pointerStart'])is int and h['pointerStart']>=0 and isinstance(h['pointerEvents'],list) and all(x['trusted']is True and x['type']not in ('pointerdown','gotpointercapture')for x in h['pointerEvents']),'actual no new canvas gesture during overlay-only hold')
    fresh(st(final),raw[final],INCOMING,refs['single'],st(inter));recovery(st(final),None)
    need(st(final)['serial']>st(inter)['serial']and not st(final)['notice']['text'].startswith('Could not load asset:'),'Hide alone did not invalidate actual legacy replacement')
    # In-place existing HDR adoption does not replace scene or consume history.
    for tag in ('hdr-idle','hdr-magic'):
        chooser(a[tag+'-source-load'],v,[GLB],wires);actual_click(a[tag+'-translate']['action'],'apply-local-translation',v);actual_click(a[tag+'-undo'],'undo-edit',v)
        before=tag+'-anchor'if tag=='hdr-idle'else tag+'-redone';after=tag+'-adopted'if tag=='hdr-idle'else tag+'-result'
        if tag=='hdr-idle':chooser(a['hdr-idle-load'],v,[HDR],wires);need(a['hdr-idle-load']['reads']==a['hdr-idle-load']['selected'],'actual healthy HDR read')
        else:
            actual_click(a['hdr-magic-redo'],'redo-edit',v);verify_hold(a['hdr-magic-load']['hold'],a['hdr-magic-load']['release'],v,[HDR_MAGIC],HDR_MAGIC,wires)
            need(raw[tag+'-held']==raw[tag+'-anchor'] and raw[tag+'-redone']==raw[tag+'-edited'],'actual held magic HDR through real Redo')
        selected(st(before),0 if tag=='hdr-idle'else 1,1 if tag=='hdr-idle'else 0,-.625 if tag=='hdr-idle'else -.25)
        selected(st(after),0 if tag=='hdr-idle'else 1,1 if tag=='hdr-idle'else 0,-.625 if tag=='hdr-idle'else -.25)
        need(st(before)['iblNative']==dict(custom=False,width=None,height=None)and st(after)['iblNative']==dict(custom=True,width=4,height=2)and st(after)['serial']>st(before)['serial']and not st(after)['busy'],'actual in-place IBL adoption')
        for k in ('tree','parents','picked','nativeName','history','translation','gizmo','address','settings'):need(st(before)[k]==st(after)[k],'in-place HDR preserves '+k)
        for k in ('hierarchy','asset','branch'):need(raw[before][k]==raw[after][k],'in-place HDR preserves '+k)
        docs=[strict(raw[r]['document'])for r in (before,after)]
        for d in docs:
            for k in ('sky','environment'):d.pop(k,None)
        need(docs[0]==docs[1] and [o for o in strict(raw[after]['packet'])['omissions']if o['code']=='environment_image']==[dict(code='environment_image',path='stage',message='the HDR environment image is not stored')],'actual HDR document omission and unchanged authored state')
        recovery(st(after),None)
    return dict(view=v,rows=len(caps),actualChooserCount=l['chooserCount'],oldRedCount=0 if want else len(result),fixedCount=len(result)if want else 0,healthyRetained=['single','pair','wrong','cancel','rehabilitate','hdr-extension','hdr-magic-during-redo','overlay-only-held-read'],cases=result)
def main():
    p=argparse.ArgumentParser();p.add_argument('--expect',choices=('old','desired'),required=True)
    for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--expected-origin-sha',required=True);a=p.parse_args();want=a.expect=='desired'
    rb=safe(a.raw.resolve());d=strict(rb)
    need(d['schema']=='tria-r102-studio-legacy-import-transaction-v2'and d['browser']=='151.0.7922.34' and d['targetPassed']is want and d['playwright']=='1.62.1' and d['signals']==dict(errors=[],external=[],http=[]),'actual complete old/desired observation')
    need(safe(a.runner_exit.resolve())==(b'0\n'if want else b'1\n'),'exact intended runner exit (setup=2 cannot pass)')
    s,wires=provenance(a,d,want);e=a.evidence.resolve();need(e.is_dir()and not e.is_symlink(),'safe actual raw directory');seen=set();lanes=[]
    need(len(d['lanes'])==len(d['noJs'])==2,'actual desktop/mobile and no-JS')
    for l,n,(v,w,h)in zip(d['lanes'],d['noJs'],VIEWS,strict=True):
        lanes.append(actual_lane(l,e,v,w,h,want,wires,seen));need(n['count']==[1,1,1,1]and n['hidden']==[True]*4 and isinstance(n['script'],str)and bool(n['script']),'existing no-JS hidden recovery controls')
    need(len(seen)==(498 if want else 486)and seen=={x.name for x in e.iterdir()}and all(x.is_file()and not x.is_symlink()for x in e.iterdir()),'exact complete raw file inventory')
    print(json.dumps(dict(schema='tria-r102-studio-legacy-import-transaction-receipt-v2',classification='confirmed_stale_legacy_replacement_discard'if want else'observed_valid_late_legacy_replacement_erased_intervening_transaction',result=a.expect,actualTargetPassed=want,actualRunnerExit=0 if want else 1,source=s,raw=pair(rb),rawFiles=len(seen),rowsPerLane=43,lanes=lanes,noJs=2,hdrPolicy='in_place_extension_and_magic_retained'),sort_keys=True,indent=2))
if __name__=='__main__':main()
