#!/usr/bin/env python3
"""R109-versioned R101 actual-runtime raw evidence gate; legacy verify.py remains frozen."""
import argparse,base64,gzip,hashlib,json,re,struct,subprocess,sys,zlib,copy
from pathlib import Path
from html.parser import HTMLParser
BASE='scripts/r101-studio-export-gesture/'
FIX='scripts/r97-studio-history-preview/fixtures.json'
OLD_SHA='4e6cadec0db2fc15af04da10fd92df81d7a2883a86245b9b08510a7bbd8589d9'
ROWS='builtin selected ready held held-json held-glb held-png cancelled cancelled-clean ready2 held2 committed committed-clean undone'.split()
HELD={'held','held-json','held-glb','held-png','held2'}
VIEWS=(('desktop',1440,900),('mobile',390,844))
LIVE_IDS=['backend', 'notice', 'preset-share-status', 'shader-copy-status', 'local-ibl-status', 'advanced-post-status', 'mat-override-scope', 'authored-roughness-status', 'authored-base-color-status', 'gizmo-effective', 'local-translation-status', 'frame-selection-status', 'frame-group-status', 'local-scale-status', 'local-rotation-status', 'imported-transform-status', 'scene-edit-history-preview', 'hierarchy-find-status', 'node-name-status', 'local-visibility-status', 'hierarchy-disclosure-status', 'selected-branch-export-status']
# Preserve the historical R101 schema; R109 intentionally inserts exactly one
# authored-material status at the fixed source position. No DOM filtering.
LIVE_IDS_R109=LIVE_IDS[:9]+['authored-metallic-status']+LIVE_IDS[9:]
SCOPE='Static SceneDocument JSON, not a full Studio project. Reopen supported content with the CLI or Web SDK; Open Asset does not load this document.'
GLB_SCOPE='Visible supported static local meshes only. Hidden nodes are omitted. This is not a full project or a lossless source export; animation, skinning, camera, environment and runtime effects are not preserved.'
READY='Ready: download the visible supported static triangle meshes. The native writer may also include supported punctual lights.'
UNSUPPORTED='Open a supported unanimated local static triangle-mesh GLB.'
DENY='Finish the pointer gizmo edit before exporting the scene.'
BRANCH_DENY='Finish the pointer gizmo edit before exporting a branch.'
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:dict(bytes=len(b),sha256=H(b))
def need(x,msg):
    if not x:raise AssertionError(msg)
def expected_live_ids(template,profile):
    """Validate an explicitly selected schema against authenticated source, never observed DOM."""
    class LiveRegions(HTMLParser):
        def __init__(self):
            super().__init__();self.ids=[]
        def handle_starttag(self,tag,attributes):
            attrs=dict(attributes)
            if attrs.get('role')=='status' or 'aria-live' in attrs:
                self.ids.append(attrs.get('id',''))
    parser=LiveRegions();parser.feed(template.decode('utf-8'));parser.close()
    need(profile in ('legacy','r109'),'unknown explicit live-region profile')
    expected=LIVE_IDS_R109 if profile=='r109' else LIVE_IDS
    need(parser.ids==expected,'tracked live-region schema differs from explicit profile (missing, duplicate, extra or reordered ID)')
    return list(expected)
def strict(b):
    def keys(rows):
        d={}
        for k,v in rows:
            need(k not in d,'duplicate JSON key '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=keys,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def safe(p):
    need(p.is_file() and not p.is_symlink() and p.resolve()==p,'unsafe artifact path '+str(p))
    return p.read_bytes()
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def tracked(r,n):
    b=safe(r/n);need(b==git(r,'show','HEAD:'+n),'untracked/changed source '+n);return b
def ct(r):
    a=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(len(a)==2 and all(re.fullmatch('[0-9a-f]{40}',v)for v in a)and not git(r,'status','--porcelain','--untracked-files=no'),'exact clean checkout')
    return dict(commit=a[0],tree=a[1])
def decode_png(raw,expected):
    need(raw.startswith(b'\x89PNG\r\n\x1a\n'),'not actual PNG')
    pos=8;data=[];shape=None;ended=False
    while pos<len(raw):
        need(pos+12<=len(raw),'truncated PNG chunk')
        n=struct.unpack_from('>I',raw,pos)[0];kind=raw[pos+4:pos+8];start=pos+8;end=start+n
        need(end+4<=len(raw),'PNG chunk length')
        chunk=raw[start:end];crc=struct.unpack_from('>I',raw,end)[0]
        need(zlib.crc32(kind+chunk)&0xffffffff==crc,'PNG CRC');pos=end+4
        if kind==b'IHDR':
            need(shape is None and len(chunk)==13,'PNG IHDR')
            w,h,bits,typ,comp,filt,inter=struct.unpack('>IIBBBBB',chunk)
            need((w,h)==expected and bits==8 and typ in (2,6) and (comp,filt,inter)==(0,0,0),'unsupported or unsafe screenshot encoding');shape=w,h,3 if typ==2 else 4
        elif kind==b'IDAT':
            need(shape is not None and not ended,'PNG IDAT order');data.append(chunk)
        elif kind==b'IEND':
            need(n==0 and pos==len(raw) and data and not ended,'PNG IEND');ended=True;break
        else:need(kind[0]&32,'unexpected critical PNG chunk')
    need(shape is not None and ended,'incomplete PNG')
    w,h,bpp=shape;stride=w*bpp;maxdata=(stride+1)*h
    dz=zlib.decompressobj();plain=dz.decompress(b''.join(data),maxdata+1)
    need(len(plain)==maxdata and dz.eof and not dz.unused_data and not dz.unconsumed_tail,'PNG inflate length')
    previous=bytearray(stride);pixels=bytearray()
    def paeth(a,b,c):
        p=a+b-c;pa=abs(p-a);pb=abs(p-b);pc=abs(p-c)
        return a if pa<=pb and pa<=pc else b if pb<=pc else c
    for y in range(h):
        start=y*(stride+1);kind=plain[start];row=bytearray(plain[start+1:start+1+stride]);need(kind<=4,'unknown PNG filter')
        for x in range(stride):
            a=row[x-bpp] if x>=bpp else 0;b=previous[x];c=previous[x-bpp] if x>=bpp else 0
            delta=0 if kind==0 else a if kind==1 else b if kind==2 else (a+b)//2 if kind==3 else paeth(a,b,c);row[x]=(row[x]+delta)&255
        if bpp==4:pixels.extend(row)
        else:
            for i in range(0,stride,3):pixels.extend(row[i:i+3]);pixels.append(255)
        previous=row
    return w,h,bytes(pixels)
def glb(raw):
    need(len(raw)>=28 and raw[:4]==b'glTF','GLB magic')
    version,total=struct.unpack_from('<II',raw,4);need(version==2 and total==len(raw),'GLB length')
    i=12;chunks=[]
    while i<len(raw):
        need(i+8<=len(raw),'GLB truncated chunk');sz,kind=struct.unpack_from('<I4s',raw,i);i+=8
        need(sz%4==0 and i+sz<=len(raw),'GLB extent');chunks.append((kind,raw[i:i+sz]));i+=sz
    need([k for k,_ in chunks] in ([b'JSON'],[b'JSON',b'BIN\0']),'GLB chunk inventory')
    return strict(chunks[0][1])
def provenance(a,report,want):
    t,b,p,bp,op,hp=(x.resolve() for x in (a.test_source,a.build_source,a.pages,a.binding,a.origin,a.expected_host))
    s=report['source'];host,build=ct(t),ct(b)
    need(s['host']==host and s['build']==build,'exact host and build checkout')
    expected=strict(safe(hp));need(expected==dict(host=host,build=build,runner=s['runner']),'actual expected host/run tuple')
    run=s['runner'];need(type(run['runId'])is int and run['runId']>0 and type(run['attempt'])is int and run['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',run['job']),'actual runner identity')
    old_bytes=tracked(t,BASE+'old-baseline.json');old=strict(old_bytes);need(H(old_bytes)==OLD_SHA and old['schema']=='tria-r101-studio-export-gesture-old-baseline-v1','immutable old origin pin')
    old_source=build==old['source'];need(s['isOld'] is old_source and old_source is (not want),'old/desired build provenance')
    if old_source:
        # The producer may package additional tests/workflows, but must be the
        # exact accepted main direct child and the served bytes remain B.
        need(git(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[old['source']['commit']],'old helper is direct child of accepted main')
        need(tracked(t,'apps/studio/index.html')==tracked(b,'apps/studio/index.html'),'old host template unchanged')
    files={n:pair(tracked(b,n))for n in ('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs',FIX)}
    tests={BASE+n:pair(tracked(t,BASE+n))for n in ('browser.cjs','verify.py','old-baseline.json','README.md')}
    need(s['sourceFiles']==files and s['testFiles']==tests,'exact frozen source files')
    fixture=tracked(t,FIX);need(fixture==tracked(b,FIX) and H(fixture)==old['fixture']['sha256'] and pair(fixture)==report['fixtureSource'],'exact fixture source')
    f=strict(fixture);wire=base64.b64decode(f['wire']['base64'],validate=True);need(pair(wire)==old['fixture']['wire']==report['wire'] and [n['name']for n in glb(wire)['nodes']]==['R97Left','R97Right'],'authored wire identity')
    html=safe(p/'studio/index.html');bb=safe(bp);binding=strict(bb)
    need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build') and len(html)<=8*1024*1024 and b'__WASM__'not in html,'actual Studio HTML/binding shape')
    need(binding['outputs']=={'dist/Tria-Studio.html':H(html)},'actual built HTML output')
    files=binding['inputs']['files'];need(H(json.dumps(files,sort_keys=True,separators=(',',':')).encode())==binding['inputs']['sha256'],'declared closure hash')
    for n,h in files.items():need(H(tracked(b,n))==h,'actual build input '+n)
    sys.path.insert(0,str(b/'scripts'));from artifact_inputs import input_snapshot
    names={n.decode()for n in git(b,'ls-tree','-r','--name-only','-z','HEAD').split(b'\0')if n}
    need(input_snapshot(b,names,'studio')==binding['inputs'],'actual full input closure independently recomputed')
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);need(m,'embedded WASM')
    with gzip.GzipFile(fileobj=__import__('io').BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
    need(wasm[:8]==b'\0asm\1\0\0\0'and len(wasm)<=64*1024*1024 and H(wasm)==binding['embedded_wasm_sha256'],'actual embedded WASM')
    built={**pair(html),'binding':pair(bb),'embeddedWasm':pair(wasm),'inputCount':len(files),'inputSha256':binding['inputs']['sha256']}
    need(s['built']==built,'actual runtime source binding')
    ob=safe(op);o=strict(ob);need(H(ob)==a.expected_origin_sha and s['origin']==pair(ob) and o['source']==build and o['studio']==built and o['compileOrigin']==s['compileOrigin'],'exact actual provider origin')
    if old_source:need(ob==old_bytes and built==old['studio'] and o['compileOrigin']==dict(runId=52857702425,attempt=1,job='build')and run['runId']!=o['compileOrigin']['runId'],'original accepted main compile reused, no new build')
    else:
        need(o['schema']=='tria-r101-studio-export-gesture-current-origin-v1' and o['mode']=='fresh_for_observation' and o['compileOrigin']['runId']>0 and o['compileOrigin']['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',o['compileOrigin']['job']),'fresh current compile provenance')
    return s
def history(s,row):
    u,r,nu,nr=(1,0,'transform',None)if row in ('committed','committed-clean')else (0,1,None,'transform')if row=='undone'else(0,0,None,None)
    need(s['history']==dict(undoCount=u,redoCount=r,nextUndo=nu,nextRedo=nr)and(s['undo'],s['redo'])==(bool(u),bool(r)),'actual history '+row)
def headers(s,want,row):
    x=s['headers'];active=row in HELD
    need(s['dragging'] is active and s['captured'] is active and (type(s['owner'])is int if active else s['owner']is None),'capture ownership '+row)
    for k in ('json','glb','png'):
        need(x[k]['tag']=='BUTTON'and x[k]['disabled']is False and x[k]['tabIndex']==0,'focusable header '+k)
    need(x['json']['describedBy']=='scene-json-export-scope'and x['glb']['describedBy']=='scene-glb-export-scope'and x['json']['label']=='Download static SceneDocument JSON'and x['glb']['label']=='Download visible static GLB'and x['glbScope']==GLB_SCOPE and s['notice']['role']=='status','retained labels/scope')
    if active:
        need(s['staticExport'] is True and s['nativeReadiness']=='ready'and s['branch']==dict(nodeId=None)and x['branch']['disabled']is True and x['branch']['tabIndex']==-1 and x['branch']['aria']=='true'and x['branchHint']==BRANCH_DENY,'retained native diagnostic and branch denial')
        need((x['json']['aria'],x['glb']['aria'],x['glbHint'])==('true','true',DENY)and x['jsonScope'].startswith(SCOPE)and DENY in x['jsonScope'] if want else (x['json']['aria'],x['glb']['aria'],x['glbHint'],x['jsonScope'])==(None,'false',READY,SCOPE),'actual target header readiness '+row)
    else:
        eligible=row!='builtin';need(s['staticExport']is eligible and x['jsonScope']==SCOPE and x['json']['aria']is None and x['glb']['aria']==str(not eligible).lower()and x['glbHint']==(READY if eligible else UNSUPPORTED),'retained idle readiness '+row)
def actual_lane(l,e,v,w,h,want,seen):
    need((l['view'],l['w'],l['h'])==(v,w,h)and l['oldLeaks']is(not want)and l['targetPassed']is want and list(l['caps'])==ROWS,'actual lane '+v)
    need(l['skip']['id']=='studio-skip-viewport'and l['skip']['focusVisible']is True,'actual initial focus bypass')
    raw={};caps=l['caps'];actions=l['actions']
    def read(ref,name):
        need(ref=={'file':name,**pair(safe(e/name))},'raw file SHA/name '+name);need(name not in seen,'duplicate raw '+name);seen.add(name);return safe(e/name)
    def same(x,y,keys=('pixels','png','document','packet','hierarchy','asset','branch')):
        for k in keys:need(raw[x][k]==raw[y][k],x+' != '+y+' '+k)
    for row,c in caps.items():
        s=c['state'];history(s,row);headers(s,want,row);need(s['scene']==(0 if row=='builtin'else 10)and s['busy']is s['playing']is False and s['backend']=='CPU · Rust/WASM'and s['engine']=='cpu','actual backend/scene '+row)
        need(s['physical'][0]>0 and s['physical'][1]>0 and s['serial']>0 and len(s['liveIds'])==len(set(s['liveIds'])),'actual raster/unique live region IDs')
        need(s['address']['path']=='/tria-rs/studio/' and s['address']['search']=='?scene=gltf-pbr-gallery&keep=opaque%20value'and s['address']['hash']=='#cpu','actual unchanged address')
        if row!='builtin':
            need([n['name']for n in s['tree']]==['R97Left','R97Right']and s['nativeName']==s['picked']=='R97Left'and [n['id']for n in s['tree']if n['selected']]==[l['ids'][0]],'retained actual selected root')
            need(s['parents']==[dict(nodeId=str(x),parentId=None)for x in l['ids']],'actual peer parents')
            need(s['gizmo']['hasTarget']is True and s['gizmo']['mode']=='Translate'and s['gizmo']['visible']is(row not in ('selected','cancelled-clean','committed-clean','undone')),'actual gizmo state '+row)
        need(re.search('no active drag',c['nativeBranchDenial'] or '') is not None if row in HELD else c['nativeBranchDenial'] is None,'actual native held branch failure')
        d={}
        for k,ext in [('pixels','rgba'),('png','png'),('document','json'),('packet','packet.json'),('hierarchy','tree.json'),('asset','glb'),('branch','branch.glb')]:
            missing=(k=='asset'and row=='builtin')or(k=='branch'and(row=='builtin'or row in HELD))
            need((c[k] is None)==missing,'literal raw inventory '+row+' '+k);d[k]=None if missing else read(c[k],v+'-'+row+'.'+ext)
        need(len(d['pixels'])==s['physical'][0]*s['physical'][1]*4 and len(set(d['pixels'][0::4]))>1,'nonblank actual CPU RGBA')
        need(decode_png(d['png'],tuple(s['physical']))[2]==d['pixels'],'decoded actual canvas PNG parity '+row)
        doc=strict(d['document']);packet=strict(d['packet']);need(doc['version']=='1.0.0'and packet['document'].encode()==d['document'] and isinstance(packet['omissions'],list),'native exact JSON packet')
        need(strict(d['hierarchy'])==dict(tree=s['tree'],parents=s['parents']),'exact native hierarchy')
        if row!='builtin':
            need([n['name']for n in doc['nodes']]==['R97Left','R97Right'],'native document names')
            mesh_nodes=[n for n in glb(d['asset'])['nodes']if 'mesh'in n]
            need([n['name']for n in mesh_nodes]==['R97Left','R97Right']and [n['translation']for n in mesh_nodes]==[n['translation']for n in doc['nodes']],'whole GLB authored transform parity')
        if d['branch']is not None:need([n['name']for n in glb(d['branch'])['nodes']if 'mesh'in n]==['R97Left'],'actual selected branch excludes peer')
        raw[row]=d
    need(len({tuple(c['state']['liveIds'])for c in caps.values()})==1 and len({json.dumps(c['state']['address'],sort_keys=True)for c in caps.values()})==1,'no extra live region, navigation or address mutation')
    def move(a,b):
        x,y=strict(raw[a]['document']),strict(raw[b]['document']);need(x['nodes'][0]['translation']!=y['nodes'][0]['translation'],'actual changed selected transform')
        z=copy.deepcopy(y);z['nodes'][0]['translation']=x['nodes'][0]['translation'];need(z==x and raw[a]['asset']!=raw[b]['asset']and raw[a]['pixels']!=raw[b]['pixels'],'only selected translation changed, actual image and GLB differ')
    for a,b in [('ready','held'),('ready2','held2'),('ready2','committed')]:move(a,b)
    for b in ('held-json','held-glb','held-png'):same('held',b,('pixels','document','packet','hierarchy','asset','branch'))
    same('selected','ready',('document','packet','hierarchy','asset','branch'))
    same('ready','cancelled',('document','packet','hierarchy','asset','branch'))
    for b in ('cancelled-clean','undone'):same('selected',b,('pixels','document','packet','hierarchy','asset','branch'))
    same('ready','ready2',('document','packet','hierarchy','asset','branch'))
    same('held2','committed',('document','packet','hierarchy','asset'))
    same('committed','committed-clean',('document','packet','hierarchy','asset','branch'))
    need(caps['ready']['state']['report']['open']is True and caps['ready']['state']['report']['hidden']is False,'existing user-open report positive')
    opened=caps['ready']['state']['report'];need(caps['held']['state']['report']==opened,'held report before action')
    if want:
        need(all(caps[n]['state']['report']==opened for n in ('held-json','held-glb','held-png')),'denied export preserves exact report')
    else:need(caps['held-json']['state']['report']['open']is False and caps['held-json']['state']['report']['hidden']is False and caps['held-json']['state']['report']!=opened,'old real report closes on leaked JSON')
    # Independently recover and validate every actual user download, trusted
    # event, focus, capture, and the non-event bounded/whole-lane count.
    specs=[('builtinGlb','export-glb','builtin-glb','builtin','asset','Tria-Studio-local-asset.glb','glb',False),('builtinJson','export-json','builtin-json','builtin','document','Tria-Studio-gltf-pbr-gallery.json','json',True),('idleJson','export-json','idle-json','selected','document','Tria-Studio-local-asset.json','json',True),('idleGlb','export-glb','idle-glb','selected','asset','Tria-Studio-local-asset.glb','glb',True),('idleBranch','export-selected-branch-glb','idle-branch','selected','branch','Tria-Studio-selected-branch.glb','glb',True),('heldJson','export-json','held-json','held','document','Tria-Studio-local-asset.json','json',not want),('heldGlb','export-glb','held-glb','held','asset','Tria-Studio-local-asset.glb','glb',not want),('heldPng','shot','held-png','held','png','Tria-Studio-local-asset.png','png',True),('cancelJson','export-json','cancel-json','cancelled-clean','document','Tria-Studio-local-asset.json','json',True),('cancelGlb','export-glb','cancel-glb','cancelled-clean','asset','Tria-Studio-local-asset.glb','glb',True),('commitJson','export-json','commit-json','committed-clean','document','Tria-Studio-local-asset.json','json',True),('commitGlb','export-glb','commit-glb','committed-clean','asset','Tria-Studio-local-asset.glb','glb',True)]
    downloads=[];held_owner=caps['held']['state']['owner'];png_pair=None
    for key,id,label,row,k,filename,ext,present in specs:
        x=actions[key];need((x['id'],x['label'])==(id,label)and x['downloadBefore']==len(downloads),'actual activation sequence '+key)
        held=row=='held';owner=held_owner if held else None
        for n in ('before','after'):
            s=x[n];need(s['active']['id']==id and s['active']['focusVisible'] is s['active']['documentHasFocus'] is True and s['owner']==owner and s['captured']is held and s['dragging']is held and s['history']==caps[row]['state']['history'],'actual focus/capture/history '+key+' '+n)
        need(x['event']['id']==x['keyEvent']['id']==id and x['event']['trusted']is x['keyEvent']['trusted']is True and x['event']['detail']==0 and x['keyEvent']['key']==(' 'if id=='export-glb'else'Enter'),'actual trusted keyboard click '+key)
        for event in (x['event'],x['keyEvent']):need(event['dragging']is event['captured']is held and event['owner']==owner,'owner retained at actual event '+key)
        need(x['route']['active']['id']==id and x['route']['active']['focusVisible']is True,'real focus route '+key)
        need((x['download'] is not None)==present,'actual download/denial '+key)
        need(x['timeoutMs']==(1200 if key in ('builtinGlb','heldJson','heldGlb')else 90000),'bounded observation '+key)
        if present:
            d=x['download'];need(d['filename']==filename,'actual suggested filename');b=read({n:z for n,z in d.items()if n!='filename'},v+'-'+label+'.download.'+ext)
            if k=='png':need(decode_png(b,tuple(caps[row]['state']['physical']))[2]==raw[row]['pixels'],'user PNG remains exact held preview');png_pair=pair(b)
            else:need(b==raw[row][k],'downloaded full wire equals native snapshot '+key)
            downloads.append(filename)
        else:need(x['after']['notice']['text']==(UNSUPPORTED if key=='builtinGlb'else DENY),'actual denial notice '+key)
        need(x['downloadAfter']==len(downloads),'no unaccounted actual downloads '+key)
    need(l['downloadNames']==downloads and l['downloadCount']==len(downloads)==(9 if want else 11),'whole actual lifetime download inventory')
    need(png_pair is not None,'positive held PNG')
    for label,captured_row,end in [('cancel','held','touchCancel'if v=='mobile'else'Escape'),('commit','held2','commit')]:
        g=actions[label];owner=caps[captured_row]['state']['owner'];kind='touch' if v=='mobile'else'mouse'
        need(g['owner']==owner and g['pointerType']==kind and g['end']==end and g['captureAtStart'] is g['captureBeforeEnd'] is True and g['captureAfter']is False,'actual owner lifecycle '+label)
        need(g['points']['hits']==['CANVAS','CANVAS'] and g['down']['type']=='pointerdown'and g['down']['target']=='CANVAS' and g['down']['id']==owner and g['down']['trusted']is True,'actual captured pointer admission')
        ev=g['events'];need(all(x['trusted']is True for x in ev)and all(any(x['type']==ty and x['id']==owner and x['pointerType']==kind for x in ev)for ty in ('pointerdown','pointermove','pointercancel'if end=='touchCancel'else'pointerup')),'raw real pointer event sequence')
        if end=='Escape':need(g['cancelRoute']['active']['id']=='viewport'and g['cancelRoute']['active']['focusVisible']is True,'actual refocused viewport cancellation')
    return dict(view=v,rows=14,snapshotFiles=91,downloads=len(downloads),heldWholeJsonDenied=want,heldWholeGlbDenied=want,heldPngExact=png_pair,retainedBranchDenied=True,reportPreserved=want,cancelRestored=True,committedOneUndo=True,heldDocument=pair(raw['held']['document']),initialDocument=pair(raw['ready']['document']),heldGlb=pair(raw['held']['asset']),initialGlb=pair(raw['ready']['asset']),physical=caps['held']['state']['physical'])
def main():
    p=argparse.ArgumentParser();p.add_argument('--expect',choices=('old','desired'),required=True)
    for k in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--expected-origin-sha',required=True);a=p.parse_args();want=a.expect=='desired';rb=safe(a.raw.resolve());report=strict(rb)
    need(report['schema']=='tria-r101-studio-export-gesture-v1'and report['targetPassed']is want and report['playwright']=='1.62.1'and report['signals']==dict(errors=[],external=[],http=[]),'actual completed browser observation')
    need(safe(a.runner_exit.resolve())==(b'0\n'if want else b'1\n'),'exact actual target red/green exit, setup errors excluded')
    need(want,'R109-versioned observer is desired-only; historical OLD uses verify.py')
    observer=tracked(a.test_source.resolve(),BASE+'verify-r109.py')
    need(observer==safe(Path(__file__).resolve()),'exact tracked R109 observer')
    source=provenance(a,report,want);e=a.evidence.resolve();need(e.is_dir()and not e.is_symlink(),'actual raw directory')
    expected_ids=expected_live_ids(tracked(a.build_source.resolve(),'apps/studio/index.html'),'r109')
    seen=set();lanes=[];need(len(report['lanes'])==len(report['noJs'])==2,'two actual browser lanes')
    for l,n,(v,w,h) in zip(report['lanes'],report['noJs'],VIEWS,strict=True):
        lanes.append(actual_lane(l,e,v,w,h,want,seen))
        need((n['view'],n['w'],n['h'])==(v,w,h) and n['json']==dict(tag='BUTTON',disabled=False,tabIndex=0,aria=None,describedBy='scene-json-export-scope') and n['glb']==dict(tag='BUTTON',disabled=False,tabIndex=0,aria='true',describedBy='scene-glb-export-scope') and n['png']==dict(tag='BUTTON',disabled=False,tabIndex=0,aria=None,describedBy=None)and n['jsonScope']==SCOPE and n['glbScope']==GLB_SCOPE and n['reportHidden']is True and n['reportOpen']is False and n['skipHidden']is True,'no-JS markup control')
        need(n['liveIds']==l['caps']['builtin']['state']['liveIds']==expected_ids and n['glbHint']=='Open a supported local static triangle-mesh GLB with visible meshes.','no-JS existing literal live-region IDs and initial fallback help')
    need(len(seen)==(200 if want else 204)and seen=={p.name for p in e.iterdir()if p.is_file()}and all(p.is_file()and not p.is_symlink()for p in e.iterdir()),'literal unique raw inventory')
    result=dict(schema='tria-r101-studio-export-gesture-receipt-v1',classification='observed_uncommitted_scene_header_download'if not want else'confirmed_header_export_gesture_guard',actualTargetPassed=want,result=a.expect,source=source,raw=pair(rb),rawFiles=len(seen),snapshotFiles=182,downloads=18 if want else 22,lanes=lanes,noJs=2,actualRunnerExit=0 if want else 1)
    result['statusSchema']='r109-authored-metallic-23';result['statusObserver']=pair(observer)
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=='__main__':main()
