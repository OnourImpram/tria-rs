#!/usr/bin/env python3
"""Frozen independent R99 branch GLB evidence guard. Does not execute Rust, Node, compilers or providers."""
import argparse,collections,hashlib,json,math,re,struct,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
H=lambda b:hashlib.sha256(b).hexdigest()
P=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,separators=(',',':'),ensure_ascii=True).encode()
def need(v,msg):
    if not v:raise ValueError(msg)
def unique(items):
    out={}
    for k,v in items:need(k not in out,'duplicate key '+k);out[k]=v
    return out
def L(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def unhex(s):
    need(type(s)is str and len(s)%2==0 and re.fullmatch(r'[0-9a-f]*',s),'literal lowercase hex')
    return bytes.fromhex(s)
POS=[-.25,-.25,0.,.25,-.25,0.,0.,.25,0.]
NOR=[0.,0.,1.]*3
UV=[0.,0.,1.,0.,.5,1.]
COLORS={'red-a':[1,0,0,1],'red-b':[1,0,0,1],'green':[0,1,0,1]}
NAMES=['ancestor','selected','red-a','red-b','green','masked']
LOCAL={'ancestor':[1,0,0],'selected':[-.5,0,0],'red-a':[-.5,-.5,0],'red-b':[.5,-.5,0],'green':[0,.5,0],'masked':[0,0,0],'outside':[0,-1,0],'point':[0,0,0],'plain':[0,0,0]}
BAD=[('points','topology'),('lines','topology'),('toon','shading model'),('skin-index','skin'),('joints','skin'),('weights','skin'),('both','skin'),('morph','morph targets'),('node-weights','morph weights'),('compressed-base','compressed'),('compressed-normal','compressed'),('compressed-mr','compressed'),('compressed-ao','compressed'),('compressed-emissive','compressed'),('stale-geometry','bindings'),('stale-material','bindings')]
ENTRIES=['CPU','GPU-capable CPU'];KINDS=['control','branch','denials','transport']
TITLES=[e+': R99 '+s for e in ENTRIES for s in ['existing whole export and manually isolated reference','selected branch placement and owned result','selected active denials and strict primitive bounds','intrinsic result transport and liveness']]
def parse_glb(b):
    need(len(b)>=28 and len(b)<=64*1024*1024 and b[:4]==b'glTF' and struct.unpack_from('<II',b,4)==(2,len(b)),'complete GLB header')
    n,t=struct.unpack_from('<I4s',b,12);need(t==b'JSON' and n%4==0 and 20+n+8<=len(b),'exact JSON chunk')
    j=L(b[20:20+n]);m,t=struct.unpack_from('<I4s',b,20+n);binary=b[28+n:]
    need(t==b'BIN\0'and m==len(binary) and m%4==0,'exact BIN chunk')
    need(j['asset']['version']=='2.0'and len(j['buffers'])==1 and j['buffers'][0]['byteLength']==len(binary),'embedded one buffer')
    for v in j['bufferViews']:
        need(v.get('buffer',0)==0 and 0<=v.get('byteOffset',0)<=len(binary)and 0<v['byteLength']<=len(binary)-v.get('byteOffset',0),'every buffer view bounded')
    return j,binary
def values(j,b,i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];w={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    fmt={5123:'H',5125:'I',5126:'f'}[a['componentType']];sz=struct.calcsize('<'+fmt);start=v.get('byteOffset',0)+a.get('byteOffset',0);stride=v.get('byteStride',sz*w)
    need(a['count']>0 and stride>=sz*w and start+(a['count']-1)*stride+sz*w<=v.get('byteOffset',0)+v['byteLength'],'complete bounded typed stream')
    return [x for k in range(a['count']) for x in struct.unpack_from('<'+fmt*w,b,start+k*stride)]
def png(raw):
    need(raw[:8]==b'\x89PNG\r\n\x1a\n','PNG signature');pos=8;data=b'';ih=None;end=False
    while pos<len(raw):
        n=struct.unpack_from('>I',raw,pos)[0];tag=raw[pos+4:pos+8];payload=raw[pos+8:pos+8+n]
        need(pos+12+n<=len(raw)and struct.unpack_from('>I',raw,pos+8+n)[0]==zlib.crc32(tag+payload),'PNG exact CRC')
        pos+=12+n
        if tag==b'IHDR':need(ih is None,'one IHDR');ih=struct.unpack('>IIBBBBB',payload)
        elif tag==b'IDAT':data+=payload
        elif tag==b'IEND':need(n==0 and pos==len(raw),'exact IEND');end=True
    need(end and ih==(2,2,8,6,0,0,0),'exact RGBA 2x2')
    d=zlib.decompress(data);need(len(d)==18,'exact PNG scans')
    out=[];prev=[0]*8
    for y in range(2):
        mode=d[y*9];need(mode in range(5),'PNG filter');row=[]
        for x,v in enumerate(d[y*9+1:y*9+9]):
            a=row[x-4]if x>=4 else 0;b=prev[x];c=prev[x-4]if x>=4 else 0
            pa=abs(b-c);pb=abs(a-c);pc=abs(a+b-2*c)
            t=0 if mode==0 else a if mode==1 else b if mode==2 else (a+b)//2 if mode==3 else a if pa<=pb and pa<=pc else b if pb<=pc else c
            row.append((v+t)&255)
        out.extend(row);prev=row
    need(out==[255,0,0,255,0,255,0,255,0,0,255,255,255,255,255,255],'literal original decoded RGBA')
def hierarchy(j):
    roots=j['scenes'][j['scene']]['nodes'];nodes=j['nodes'];out=[];seen=set()
    def visit(i,parent):
        need(type(i)is int and 0<=i<len(nodes)and i not in seen,'unique acyclic node');seen.add(i);n=nodes[i];out.append((n,parent))
        for c in n.get('children',[]):visit(c,n['name'])
    for i in roots:visit(i,None)
    need(len(seen)==len(nodes),'no unreferenced serialized nodes')
    return out
def glb(raw,variant='chart',textured=False,official=False):
    j,b=parse_glb(raw);rows=hierarchy(j);names=[n['name']for n,_ in rows]
    if variant=='whole':
        need(names==NAMES+['sibling','outside','sun'],'exact whole visible owner and default light')
        need('KHR_lights_punctual'in j.get('extensions',{}),'actual retained sun')
        need(any(7-.25 in values(j,b,p['attributes']['POSITION'])for m in j['meshes']for p in m['primitives']),'excluded-only vertex actually present whole')
        return P(raw)
    if variant=='permissive':
        need(names==['plain','point'] and [p.get('mode',4)for m in j['meshes']for p in m['primitives']]==[4,0],'old writer genuinely admits points')
        return P(raw)
    if variant=='raw-box':
        need(names==['raw']and len(j['meshes'])==1 and len(j['materials'])==1,'actual direct raw box')
        for p in j['meshes'][0]['primitives']:
            need(p.get('mode',4)==4 and len(values(j,b,p['attributes']['POSITION']))>0 and len(values(j,b,p['indices']))>0,'actual box streams')
        return P(raw)
    expected={'chart':NAMES,'leaf':NAMES[:3],'moved':['outside']+NAMES[1:],
              'shear':NAMES,'singular':NAMES,'promoted':NAMES[1:],'direct-local':NAMES[1:],
              'masked':NAMES+['point'],'hidden':NAMES}[variant]
    need(names==expected,'exact branch names '+variant)
    seen_meshes=set();seen_materials=set();red_mesh=None
    for n,parent in rows:
        name=n['name'];ep=None if name==expected[0]else expected[0] if name=='selected' else 'selected'
        need(parent==ep,'exact parent '+name)
        pos=LOCAL[name];scale=[2,1,1]if name=='ancestor'else[1,1,1]
        if name=='selected'and variant=='promoted':pos=[0,0,0];scale=[2,1,1]
        if name=='selected'and variant=='singular':scale=[-1,0,1]
        need(n.get('translation',[0,0,0])==pos and n.get('scale',[1,1,1])==scale,'authored local TRS '+name)
        rotation=n.get('rotation',[0,0,0,1]);want=[0,0,.6,.8]if name=='selected'and variant in ('shear','singular')else[0,0,0,1]
        need(len(rotation)==4 and all(abs(x-y)<=1e-6 for x,y in zip(rotation,want,strict=True))and 'matrix'not in n,'retained local quaternion, no matrix flatten')
        if name not in COLORS:need('mesh'not in n,'transform-only shell or masked node');continue
        mesh=n['mesh'];seen_meshes.add(mesh);parts=j['meshes'][mesh]['primitives'];need(len(parts)==1,'one exact primitive')
        if name=='red-a':red_mesh=mesh
        if name=='red-b':need(mesh==red_mesh,'shared red mesh use')
        p=parts[0];need(p.get('mode',4)==4 and set(p['attributes'])=={'POSITION','NORMAL','TEXCOORD_0'},'exact static triangle attributes')
        for key,expected_values in [('POSITION',POS),('NORMAL',NOR),('TEXCOORD_0',UV)]:need(values(j,b,p['attributes'][key])==expected_values,'literal ordered '+key)
        need(values(j,b,p['indices'])==[0,1,2],'literal ordered indices')
        mat=p['material'];seen_materials.add(mat);m=j['materials'][mat];pbr=m.get('pbrMetallicRoughness',{})
        color=[1,1,1,1]if name=='green'and textured else COLORS[name]
        need(pbr.get('baseColorFactor',[1,1,1,1])==color and 'KHR_materials_unlit'in m.get('extensions',{}),'exact opaque unlit endpoint material')
        if textured and name=='green':
            ti=pbr['baseColorTexture']['index'];t=j['textures'][ti];sampler=j['samplers'][t['sampler']]
            need(sampler['wrapS']==33071 and sampler['wrapT']==33648 and sampler['magFilter']==9728 and sampler['minFilter']==9728,'retained nearest sampling and wrap')
            im=j['images'][t['source']];need(im['mimeType']=='image/png'and 'uri'not in im,'embedded PNG only')
            v=j['bufferViews'][im['bufferView']];off=v.get('byteOffset',0);png(b[off:off+v['byteLength']])
        else:need('baseColorTexture'not in pbr,'no excluded texture slot')
    need(seen_meshes==set(range(len(j['meshes']))) and seen_materials==set(range(len(j['materials']))),'no unreachable mesh/material data')
    need(len(j.get('images',[]))==int(textured)and len(j.get('textures',[]))==int(textured),'exact image/texture inventory')
    need(not any(k in j for k in ['animations','skins','cameras'])and 'KHR_lights_punctual'not in j.get('extensions',{}),'no runtime, skin, camera or lights')
    return P(raw)
def frame(b,textured=False,depth=False):
    need(len(b)==64*48*4,'entire 64x48 frame/depth')
    centers=[(16,32),(48,32),(32,16)]
    if depth:
        z=struct.unpack('<3072f',b);need(all(math.isfinite(v)and 0<=v<=1 for v in z),'finite complete depth')
        need(all(z[y*64+x]<1 for x,y in centers) and z[0]==1,'selected depths and background')
    else:
        palette={bytes([0,0,0,255]),bytes([255,0,0,255]),bytes([0,255,0,255])}
        if textured:palette|={bytes([0,0,255,255]),bytes([255,255,255,255])}
        need(all(b[i:i+4]in palette for i in range(0,len(b),4)),'opaque exact color palette')
        at=lambda x,y:b[(y*64+x)*4:(y*64+x+1)*4]
        need(at(16,32)==at(48,32)==bytes([255,0,0,255])and at(0,0)==bytes([0,0,0,255]),'independent red and background sample')
        need(at(32,16) in palette-{bytes([0,0,0,255])} if textured else at(32,16)==bytes([0,255,0,255]),'independent selected green/texture sample')
    return P(b)
NATIVE_NAMES={
 'core-healthy':['r99_existing_permissive_branch_and_placement','r99_existing_whole_and_visible_branch'],
 'core-desired':['r99_bounded_branch_exact_wire_and_placement','r99_bounded_branch_exact_work_limits','r99_bounded_branch_typed_admission_and_exclusions'],
 'raw-healthy':['r99_static_branch_glb_controls::r99_raw_existing_whole_reference_and_branch'],
 'raw-desired':['r99_static_branch_glb_tests::r99_raw_bounded_branch_full_identity_and_wire','r99_static_branch_glb_tests::r99_raw_bounded_scope_rejects_only_selected_active']}
def compile_missing(stdout,stderr,rc,lane):
    need(rc==101 and lane in ('core-desired','raw-desired'),'genuine intended compile exit101')
    path,symbol=('crates/tria/tests/r99_static_branch_glb_tests.rs','visible_static_branch_bounded')if lane=='core-desired'else('crates/tria-wasm/src/r99_static_branch_glb_tests.rs','export_scene_glb_branch')
    source=(ROOT/path).read_bytes();found=[]
    for line in stdout.splitlines():
        if not line.startswith('{'):continue
        j=L(line)
        if j.get('reason')!='compiler-message' or j['message']['level']!='error':continue
        m=j['message'];need(m.get('code',{}).get('code')=='E0599'and symbol in m['message'],'sole missing method E0599')
        spans=[s for s in m['spans']if s['is_primary']];need(len(spans)==1,'sole primary error');s=spans[0];p=s['file_name'].replace('\\','/')
        need(p in (path,path.split('/',2)[2])or p.endswith('/'+path),'exact new test fixture diagnostic source')
        literal=source[s['byte_start']:s['byte_end']].decode()
        need(literal==symbol and s['line_start']==source[:s['byte_start']].count(b'\n')+1,'exact primary missing symbol bytes')
        found.append(dict(symbol=symbol,code='E0599',file=s['file_name'],byteStart=s['byte_start'],byteEnd=s['byte_end'],line=s['line_start'],column=s['column_start'],literal=literal,message=m['message']))
    need(len(found)==1 and 'test result:'not in stdout,'only intended old red, no test execution')
    return dict(actualExit=101,classification='confirmed_guarded_red',diagnostics=found)
def native(stdout,stderr,rc,lane,mode):
    need(lane in NATIVE_NAMES and mode in ('old','corrected'),'native lane/mode')
    if mode=='old'and lane.endswith('desired'):return compile_missing(stdout,stderr,rc,lane)
    need(rc==0 and not re.search(r'(?m)^error(?:\[|:)',stderr),'genuine native success')
    names=NATIVE_NAMES[lane];ann=list(re.finditer(r'(?m)^test (\S+) \.\.\. ',stdout))
    need([m[1]for m in ann]==names,'literal ordered actual test names')
    for i,m in enumerate(ann):
        end=ann[i+1].start()if i+1<len(ann)else stdout.index('test result: ok.',m.end())
        block=stdout[m.end():end].strip();need(block=='ok'or block.endswith('\nok'),'all named tests actual ok')
    summary=re.findall(r'(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;',stdout)
    need(len(summary)==1 and int(summary[0][0])==len(names),'exact native summary')
    out={};caps={};markers=[]
    for line in stdout.splitlines():
        if 'R99_BRANCH_'not in line:continue
        line=line[line.index('R99_BRANCH_'):]
        if line.startswith('R99_BRANCH_BYTES '):
            _,tag,field,h=line.split(' ',3);k=(tag,field);need(k not in out,'unique raw wire');b=unhex(h)
            if field in ('rgba','depth'):frame(b,tag=='texture',field=='depth')
            else:
                variant=field if field!='glb'else tag if tag in ('leaf','permissive','promoted')else'chart'
                if tag=='scope':variant='masked'if field=='filtered'else'hidden'
                glb(b,variant,tag=='texture')
            out[k]=P(b)
        elif line.startswith('R99_BRANCH_CAP '):
            _,tag,n,h=line.split();need(tag not in caps and 0<int(n)<=64*1024*1024 and re.fullmatch(r'[0-9a-f]{16}',h),'exact cap compact witness')
            caps[tag]=dict(bytes=int(n),fnv64=h)
        else:markers.append(line)
    pairs={(t,f)for t in ('plain','texture')for f in ('glb','rgba','depth')}
    if lane.endswith('healthy'):
        pairs|={(t,'whole')for t in ('plain','texture')}
        if lane=='core-healthy':pairs|={('permissive','glb'),('leaf','glb')};expect=['R99_BRANCH_CORE existing permissive=points ancestor_shells=true masked_empty_denied=true']
        else:expect=[]
    elif lane=='core-desired':
        pairs|={(t,f)for t in ('plain','texture')for f in ('leaf','moved','shear','singular')};pairs.add(('promoted','glb'))
        expect=['R99_BRANCH_LIMITS 7 exact and 7 over']+[f'R99_BRANCH_DENIAL {k} {v} hidden/masked/unrelated/shell=true unchanged=true'for k,v in BAD]+['R99_BRANCH_DENIAL additional node=3 meshes=2 empty-with-valid=true transform=1']
        need(set(caps)=={'vertices','indices','texture-bytes','bindings','nodes','candidates','name-bytes'} and caps['name-bytes']['bytes']>=1048576,'all seven actual cap witnesses')
    else:
        pairs|={('scope','filtered'),('scope','hidden')}
        expect=[f'R99_BRANCH_RAW {t} cap=exact,under,over,zero,max+1 stale=true owned=true no_id=true unchanged=true'for t in ('plain','texture')]+['R99_BRANCH_RAW scope active-point-denied=true mask-allowed=true hidden-allowed=true hidden-root-denied=true unchanged=true']
    need(set(out)==pairs and sorted(markers)==sorted(expect)and (lane=='core-desired'or not caps),'all exact lane wires and controls')
    return dict(actualExit=0,classification='no_gap_observed',names=names,wires=[dict(tag=t,field=f,**out[t,f])for t,f in sorted(out)],capWitnesses=caps,markers=markers)
def web_logical(stdout,reporter):
    need(reporter in ('tap','spec'),'exact reporter')
    pre='# 'if reporter=='tap'else'';raw=[];groups=[];rows=[]
    for line in stdout.splitlines():
        marker='R99_BRANCH_WEB_BYTES '
        if line.startswith(pre+marker):
            t=line[len(pre+marker):];v=L(t)
            need(len(t.encode())<32768 and set(v)=={'entry','kind','label','hex'}and v['entry']in ENTRIES and v['kind']in KINDS,'bounded complete physical row')
            raw.append((t,v));continue
        marker='R99_BRANCH_WEB '
        if not line.startswith(pre+marker):continue
        v=L(line[len(pre+marker):]);entry,kind=v['entry'],v['kind'];need(entry in ENTRIES and kind in KINDS,'known logical marker')
        need(all(x['entry']==entry and x['kind']==kind for _,x in raw)and v['wireCount']==len(raw)and v['wireSha256']==H('\n'.join(t for t,_ in raw).encode()),'exact physical order/count/hash')
        fields=['entry','kind','wireCount','wireSha256'];wires=['reference']
        if kind=='control':
            fields+=['wholeRetained','manualReference','unchanged'];need(all(v[k]is True for k in fields[4:]),'actual retained control');wires+=['whole','rgba']
        elif v.get('absent')is True:
            fields+=['absent','types','wrapperError','rawError','unchanged'];need(v['types']==['undefined','undefined']and v['wrapperError']==v['rawError']=='TypeError'and v['unchanged']is True,'true previous absent APIs')
        elif kind=='branch':
            fields+=['owned','unchanged','reparent','next','imported'];need(all(v[k]is True for k in ['owned','unchanged','reparent'])and v['next']==10 and v['imported']==(entry=='GPU-capable CPU'),'exact branch result')
            wires+=['leaf','moved','texture','rgba'];wires+=['reload']if v['imported']else[]
        elif kind=='denials':
            fields+=['primitiveIds','primitiveCaps','coercions','calls','scope','raw','unchanged'];need([v[k]for k in fields[4:]]==[10,10,0,0,True,True,True],'strict primitive denial and no call');wires+=['masked','raw']
        else:
            fields+=['oneCall','poisonTraps','invalid','deadCalls','postLive','unchanged'];need([v[k]for k in fields[4:]]==[True,0,6,0,True,True],'exact ownership and liveness')
        need(set(v)==set(fields)and [x['label']for _,x in raw]==wires,'exact logical and raw schema')
        actual={}
        for _,x in raw:
            b=unhex(x['hex']);label=x['label'];actual[label]=b
            if label in ('rgba','reload'):frame(b)
            else:glb(b,{'reference':'chart','texture':'chart','raw':'raw-box'}.get(label,label),label=='texture')
        if 'reload'in actual:need(actual['reload']==actual['rgba'],'actual literal fresh import frame')
        groups.append(dict(summary=v,physical=[dict(**P(t.encode()),row=x)for t,x in raw]));rows.append(v);raw=[]
    need(not raw and [(v['entry'],v['kind'])for v in rows]==[(e,k)for e in ENTRIES for k in KINDS],'all exact eight ordered markers')
    refs=[unhex(g['physical'][0]['row']['hex'])for g in groups];need(all(v==refs[0]for v in refs),'same-host canonical manual GLB literal all eight')
    return dict(markers=rows,rawGroups=groups,markerRowsSha256=H(b'\n'.join(C(v)for v in rows)),physicalRows=sum(v['wireCount']for v in rows))
def web(stdout,stderr,rc,mode,reporter):
    need(mode in ('old','corrected')and rc==(1 if mode=='old'else 0)and not stderr,'actual scoped process result')
    q=web_logical(stdout,reporter)
    need([v.get('absent',False)for v in q['markers']]==([False,True,True,True]*2 if mode=='old'else[False]*8),'exact intended old absence or current actual')
    if reporter=='tap':
        r=re.findall(r'(?m)^(ok|not ok) (\d+) - ((?:CPU|GPU-capable CPU): R99 [^\n]+)$',stdout)
        need([v[2]for v in r]==TITLES and [int(v[1])for v in r]==list(range(1,9)),'actual eight TAP tests')
        need([v[0]for v in r]==(['ok','not ok','not ok','not ok']*2 if mode=='old'else['ok']*8),'actual old2/6 or desired8')
        if mode=='old':
            blocks=re.split(r'(?m)^not ok \d+ - ',stdout)[1:]
            need(len(blocks)==6 and all('R99_STATIC_BRANCH_REQUIRED'in b and 'ERR_ASSERTION'in b for b in blocks),'actual six exact intended failures')
        for k,n in [('tests',8),('pass',2 if mode=='old'else 8),('fail',6 if mode=='old'else 0),('cancelled',0),('skipped',0),('todo',0)]:need(re.search(r'(?m)^# '+k+' '+str(n)+r'$',stdout),'exact TAP count '+k)
    else:
        r=re.findall(r'(?m)^([✔✖]) ((?:CPU|GPU-capable CPU): R99 .+?) \([^\n]*\)$',stdout)
        need([v[1]for v in r]==TITLES and [v[0]for v in r]==(['✔','✖','✖','✖']*2 if mode=='old'else['✔']*8),'exact scoped spec results')
    return dict(actualExit=rc,tests=8,passed=2 if mode=='old'else 8,**q)
def types(stdout,stderr,rc,mode):
    need(not stderr and rc==(2 if mode=='old'else 0),'actual tsc exit')
    if mode=='corrected':need(not stdout,'corrected strict diagnostics empty');return dict(actualExit=rc,diagnostics=[])
    rows=[]
    for l in stdout.splitlines():
        m=re.fullmatch(r'((?:.*[/\\])?r99-static-branch-glb\.types\.ts)\((\d+),(\d+)\): error TS2339: Property \'exportGlbBranch\' does not exist on type \'TriaEngine\'\.',l)
        need(m,'only exact missing declaration TS2339');rows.append(dict(path=m[1],line=int(m[2]),column=int(m[3]),code='TS2339'))
    need([(v['line'],v['column'])for v in rows]==[(4,24),(5,26)],'exact positive declarations, all @ts-expect-error retained')
    return dict(actualExit=rc,diagnostics=rows)
def official(stdout,stderr,rc):
    need(rc==0 and not stderr,'genuine r188 positive execution')
    rows=[]
    for l in stdout.splitlines():
        need(l.startswith('R99_BRANCH_OFFICIAL '),'official raw only')
        v=L(l.removeprefix('R99_BRANCH_OFFICIAL '));need(set(v)=={'revision','case','bytes','sha256','hex','sourceWorld','sourceUnchanged'}and v['revision']==188 and v['sourceWorld']==[[-1,-.5,0],[1,-.5,0],[0,.5,0]]and v['sourceUnchanged']is True,'exact official ordinary authored reference')
        b=unhex(v['hex']);need(P(b)==dict(bytes=v['bytes'],sha256=v['sha256']),'complete official bytes')
        glb(b,'direct-local'if v['case']=='direct-local'else'chart',official=True);rows.append(v)
    need([v['case']for v in rows]==['direct-local','explicit-shell'],'two exact genuine r188 cases')
    return dict(actualExit=rc,outputs=rows,scope='valid static authored hierarchy and streams; direct local export vs explicit shell; no denial, render, bytes, skin or animation parity')
def main():
    p=argparse.ArgumentParser();p.add_argument('lane',choices=[*NATIVE_NAMES,'web','types','official']);p.add_argument('mode',choices=['old','corrected']);p.add_argument('stdout',type=Path);p.add_argument('stderr',type=Path);p.add_argument('exit',type=int);p.add_argument('--reporter',default='tap',choices=['tap','spec'])
    a=p.parse_args();o=a.stdout.read_text();e=a.stderr.read_text()
    q=(native(o,e,a.exit,a.lane,a.mode)if a.lane in NATIVE_NAMES else web(o,e,a.exit,a.mode,a.reporter)if a.lane=='web'else types(o,e,a.exit,a.mode)if a.lane=='types'else official(o,e,a.exit))
    print(json.dumps(q,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
