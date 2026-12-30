#!/usr/bin/env python3
"""Frozen R98 scene selector fixture and genuine scoped actual proof guard. Pure; never runs tests."""
import argparse,collections,hashlib,json,math,re,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
H=lambda b:hashlib.sha256(b).hexdigest()
P=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,separators=(',',':'),ensure_ascii=True).encode()
def need(x,msg):
    if not x:raise ValueError(msg)
def unique(rows):
    d={}
    for k,v in rows:need(k not in d,'duplicate '+k);d[k]=v
    return d
def L(v):return json.loads(v,object_pairs_hook=unique,parse_constant=lambda p:(_ for _ in ()).throw(ValueError(p)))
def unhex(v):need(isinstance(v,str)and len(v)%2==0 and re.fullmatch('[0-9a-f]*',v),'literal hex');return bytes.fromhex(v)
def fnv(b):
    n=0xcbf29ce484222325
    for v in b:n=((n^v)*0x100000001b3)&((1<<64)-1)
    return f'{n:016x}'
QRAW=(HERE/'r98-scene-selection-expected.json').read_bytes();need(P(QRAW)==dict(bytes=140234,sha256='b4306de5e77033baa3de8d896518ea54cf8be1fd0474b20cc468dad636cf5c3a'),'frozen authored oracle');Q=L(QRAW)
CASES=('healthy','base','standalone','json','url','preflight','raw','lifetime')
TITLES=('R98 asset CPU healthy authored default first implicit and variant','R98 base CPU healthy asset methods unavailable','R98 asset CPU standalone GLB explicit authored order and empty scene','R98 asset CPU JSON exact sidecars ordinal once and explicit default unchanged','R98 asset CPU URL JSON GLB redirected dependencies and capture before await','R98 asset CPU strict preflight ordinal invalid combination cap and no sidecars','R98 asset raw four scene routes exact JSON GLB and atomic native index denials','R98 asset CPU selected models independent resources remove and input owner')
NAMES=('LeftRoot','LeftRed','SharedBlue','RightRoot','RightGreen','LeftBlue','RightBlue','Unselected')
RAW_METHODS=('gltf_scene_dependency_names','glb_scene_dependency_names','load_gltf_scene','load_glb_scene')
CORE_FILE='crates/tria/tests/r98_gltf_scene_selection_tests.rs';RAW_FILE='crates/tria-wasm/src/models/r98_scene_selection_tests.rs';WEB_FILE='packages/tria-web/test/r98-scene-selection.test.mjs';TYPE_FILE='packages/tria-web/test/r98-scene-selection.types.ts'
NATIVE_NAMES={'core-healthy':('r98_existing_authored_scene_metadata_and_low_level_selection','r98_existing_resolver_limits_and_variant_are_unmodified'),'core-desired':('r98_explicit_selected_renderer_gltf_and_glb_match_independent_reference','r98_explicit_ordinal_before_resolver_and_legacy_source_caps','r98_explicit_scene_and_active_material_variant_are_distinct_selectors'),'raw-healthy':('models::r98_scene_selection_controls::r98_raw_existing_default_first_implicit_and_reference','models::r98_scene_selection_controls::r98_raw_existing_dependencies_and_active_variant'),'raw-desired':('models::r98_scene_selection_tests::r98_raw_selected_disjoint_public_routes_and_native_resolver','models::r98_scene_selection_tests::r98_raw_preflight_invalid_ordinal_before_resolver_and_ids','models::r98_scene_selection_tests::r98_raw_selected_models_independent_remove_survivor')}
OLD_CORE={'inspect_gltf_dependencies_with_scene':'E0425','load_gltf_with_scene':'E0425','from_parsed_gltf_scene':'E0599'}
OLD_RAW={k:'E0599' for k in (*RAW_METHODS,'gltf_bytes_from_scene')}

def verify_fixture():
    need(Q['schema']=='r98-authored-gltf-scene-selection-v1' and Q['sceneNames']==['repeat','repeat',''] and Q['default']==1 and [r['source']for r in Q['implicit']]==[0,1,5,2,3,4,6,7],'literal authored scene metadata')
    need([[r['source']for r in s]for s in Q['scenes']]==[[2,0,1,5],[3,4,6,2],[]],'literal selected preorder')
    for pin in [Q['binary'],Q['png'],*Q['json'].values(),*Q['glb'].values()]:
        b=unhex(pin['hex']);need(P(b)=={k:pin[k]for k in ('bytes','sha256')} and fnv(b)==pin['fnv64'],'every literal wire and independent FNV/SHA')
        if 'text'in pin:need(pin['text'].encode('ascii')==b,'exact JSON source')
    b=unhex(Q['binary']['hex']);need(len(b)==104 and b[:36]==unhex(Q['positionBits']) and b[36:72]==unhex(Q['normalBits']) and b[72:96]==unhex(Q['uvBits'])and b[96:]==struct.pack('<3H',*Q['indices'])+b'\0\0','exact all geometry buffer bytes')
    web=(ROOT/WEB_FILE).read_text();v=re.search(r'(?m)^const Q=(\{.*\});$',web);need(v and L(v[1])==Q,'exact embedded JS fixture equivalent')
    a=(ROOT/'crates/tria/tests/support/r98_scene_selection_data.rs').read_bytes();b=(ROOT/'crates/tria-wasm/src/models/r98_scene_selection_data.rs').read_bytes();need(a==b,'two literal per-crate test data copies')
    return {'allExact':True,'oracle':P(QRAW),'dataCopies':P(a),'web':P(web.encode()),'wireCount':2+len(Q['json'])+len(Q['glb'])}

def glb(raw,ordinal,synthetic):
    need(len(raw)>=20 and raw[:12]==struct.pack('<4sII',b'glTF',2,len(raw)),'complete actual GLB header')
    n,t=struct.unpack_from('<I4s',raw,12);need(t==b'JSON' and n%4==0 and 20+n<=len(raw),'full JSON chunk');j=L(raw[20:20+n]);need(j['asset']['version']=='2.0'and j['scene']==0 and len(j['scenes'])==1,'normal single exported scene')
    rows=Q['scenes'][ordinal];nodes=j.get('nodes',[]);names=(["selected"] if synthetic else[])+[r['name']for r in rows];need([v.get('name','')for v in nodes]==names,'exact exported selected node order/names')
    by_name={v['name']:i for i,v in enumerate(nodes)};by_source={r['source']:by_name[r['name']]for r in rows};expected_roots=[by_source[r['source']]for r in rows if r['parent']is None]
    if synthetic:need(j['scenes'][0].get('nodes',[])==[0] and nodes[0].get('children',[])==expected_roots and 'mesh'not in nodes[0],'model root only');
    else:need(j['scenes'][0].get('nodes',[])==expected_roots,'native selected scene roots')
    if ordinal==2:
        need(20+n==len(raw) and not j.get('meshes')and not j.get('buffers'),'empty authored scene export no BIN/resources');return P(raw)
    need(28+n<=len(raw),'BIN chunk present');bl,bt=struct.unpack_from('<I4s',raw,20+n);need(bt==b'BIN\0'and bl%4==0 and 28+n+bl==len(raw),'complete bounded BIN chunk');data=raw[28+n:]
    def get(idx,typ,component,w,fmt):
        a=j['accessors'][idx];v=j['bufferViews'][a['bufferView']];sz=struct.calcsize('<'+fmt);stride=v.get('byteStride',sz*w);off=v.get('byteOffset',0)+a.get('byteOffset',0)
        need(a['type']==typ and a['componentType']==component and a['count']==3 and not a.get('normalized',False) and v['buffer']==0 and stride>=sz*w and 0<=off<=off+2*stride+sz*w<=v.get('byteOffset',0)+v['byteLength']<=len(data),'bounded authored accessor')
        return b''.join(data[off+i*stride:off+i*stride+sz*w]for i in range(3))
    for r in rows:
        v=nodes[by_source[r['source']]];need(v.get('translation',[0,0,0])==r['local'] and v.get('rotation',[0,0,0,1])==[0,0,0,1]and v.get('scale',[1,1,1])==[1,1,1]and v.get('children',[])==[by_source[i]for i in r['children']],'exact exported local transform and child order')
        if r['mesh'] is None:need('mesh'not in v,'no phantom mesh');continue
        p,=j['meshes'][v['mesh']]['primitives'];need(p.get('mode',4)==4,'triangles');a=p['attributes'];need(set(a)=={'POSITION','NORMAL','TEXCOORD_0'},'ordinary three attributes')
        need(get(a['POSITION'],'VEC3',5126,3,'f')==unhex(Q['positionBits'])and get(a['NORMAL'],'VEC3',5126,3,'f')==unhex(Q['normalBits'])and get(a['TEXCOORD_0'],'VEC2',5126,2,'f')==unhex(Q['uvBits']),'literal authored position normal UV')
        idx=p['indices'];ct=j['accessors'][idx]['componentType'];need(ct in (5123,5125),'unsigned index type');fmt='H'if ct==5123 else'I';need(list(struct.unpack('<3'+fmt,get(idx,'SCALAR',ct,1,fmt)))==Q['indices'],'ordered explicit triangle indices')
        mat=j['materials'][p['material']];need('KHR_materials_unlit'in mat.get('extensions',{})and mat.get('pbrMetallicRoughness',{}).get('baseColorFactor',[1,1,1,1])==[c/255 for c in Q['rgba'][r['mesh']]],'opaque unlit authored base color')
    return P(raw)

def points(ordinal,core=False):
    got={r['source']:r for r in Q['scenes'][ordinal]};rows=[]
    for r in Q['implicit']:
        if r['mesh']is None:continue
        x,y,_=r['world'];scale=32 if core else 64/(2*(4-.25)*math.tan(.9/2));px=math.floor(32+x*scale);py=math.floor(32-y*scale)
        color=Q['rgba'][r['mesh']]if r['source']in got else [0,0,0,255];rows.append((r['source'],px,py,color))
    return rows

def frame(raw,ordinal,core=False):
    need(len(raw)==64*64*4,'complete raw frame');colors={bytes([0,0,0,255]),*(bytes(c)for c in Q['rgba'])};need(all(raw[i:i+4]in colors for i in range(0,len(raw),4)),'exact opaque palette')
    for _,x,y,c in points(ordinal,core):need(raw[(y*64+x)*4:(y*64+x)*4+4]==bytes(c),'independent exact selected/excluded sample')
    if ordinal==2:need(raw==bytes([0,0,0,255])*4096,'empty exact black')
    else:need(sum(raw[i:i+4]!=bytes([0,0,0,255])for i in range(0,len(raw),4))>=3,'actual nonempty frame')
    return P(raw)

def depth(raw,ordinal,core):
    need(len(raw)==64*64*4,'complete raw depth');z=struct.unpack('<4096f',raw);need(all(math.isfinite(v)and 0<=v<=1 for v in z),'finite entire depth')
    for _,x,y,c in points(ordinal,core):need((z[y*64+x]==1)if c==[0,0,0,255]else(z[y*64+x]<1),'exact selected depth coverage')
    return P(raw)

def compile_missing(stdout,stderr,rc,lane):
    need(rc==101 and lane in ('core-desired','raw-desired'),'genuine old compile exit101 only desired')
    file,expected=(CORE_FILE,OLD_CORE)if lane.startswith('core')else(RAW_FILE,OLD_RAW);source=(ROOT/file).read_bytes();rows=[]
    for l in stdout.splitlines():
        if not l.startswith('{'):continue
        j=L(l)
        if j.get('reason')!='compiler-message':continue
        m=j['message']
        if m.get('level')!='error':continue
        c=m.get('code');need(isinstance(c,dict)and c.get('code') in set(expected.values()),'only named coded diagnostics')
        primary=[p for p in m['spans']if p['is_primary']];need(len(primary)==1,'sole primary span');p=primary[0];rel=file.split('/',2)[2]; actual_path=p['file_name'].replace('\\','/');need(actual_path in (file,rel) or actual_path.endswith('/'+file),'primary exact root/crate-relative frozen owning desired source')
        start,end=p['byte_start'],p['byte_end'];literal=source[start:end].decode();hit=[n for n in expected if (literal==n or literal.endswith('::'+n))]
        need(len(hit)==1 and hit[0]in m['message'] and c['code']==expected[hit[0]],'exact missing method/function and code/span')
        rows.append(dict(symbol=hit[0],code=c['code'],file=p['file_name'],byteStart=start,byteEnd=end,line=p['line_start'],column=p['column_start'],literal=literal,message=m['message']))
    need(len(rows)==len(expected)and {r['symbol']:r['code']for r in rows}==expected,'every exact primary intended missing diagnostic only');need('test result:'not in stdout,'no fake old test execution')
    return dict(classification='confirmed_guarded_red',actualExit=rc,diagnostics=sorted(rows,key=lambda r:r['byteStart']))

def native(stdout,stderr,rc,lane,mode):
    need(lane in NATIVE_NAMES,'native lane');
    if mode=='old'and lane.endswith('desired'):return compile_missing(stdout,stderr,rc,lane)
    need(rc==0 and not re.search(r'(?m)^error(?:\[|:)',stderr),'actual native exit zero');names=NATIVE_NAMES[lane];rows=re.findall(r'(?m)^test (\S+) \.\.\. (ok|FAILED|ignored[^\n]*)$',stdout)
    # nocapture puts the first marker on the announcement line. Bound each actual result to its own named block.
    announces=list(re.finditer(r'(?m)^test (\S+) \.\.\. ',stdout));need(len(announces)==len(names) and {m[1]for m in announces}==set(names),'exact actual native names')
    for j,m in enumerate(announces):
        end=announces[j+1].start() if j+1<len(announces) else stdout.index('test result: ok.',m.end())
        block=stdout[m.end():end].strip();need(block=='ok' or block.endswith('\nok'),'actual named native test ok '+m[1]);need(not re.search(r'(?m)^(?:FAILED|ignored)',block),'no other outcome')
    sums=re.findall(r'(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;',stdout);need(len(sums)==1 and int(sums[0][0])==len(names),'exact actual test summary')
    prefix='R98_SCENE_CORE'if lane.startswith('core')else'R98_SCENE_RAW';lines=[l[l.index(prefix):]for l in stdout.splitlines()if prefix in l];pending={};checks=[];others=[]
    for l in lines:
        if l.startswith(prefix+'_BYTES '):
            _,label,ord,field,h=l.split(' ',4);ord=int(ord);need(ord in range(3)and field in ('rgba','depth','glb')and field not in pending,'exact ordered raw fields');pending[field]=(label,ord,unhex(h));continue
        m=re.fullmatch(prefix+r' (\S+) ordinal=(\d+) nodes=(\d+) rgba=([0-9a-f]{16}) depth=([0-9a-f]{16}) glb=([0-9a-f]{16}) (?:bytes=(\d+)|packet=([0-9a-f]{16}))',l)
        if not m:need(not pending,'no orphan raw bytes');others.append(l);continue
        label,ord,n,fr,dp,g,sz,packet=m.groups();ord=int(ord);need(set(pending)=={'rgba','depth','glb'}and all(v[:2]==(label,ord)for v in pending.values())and int(n)==len(Q['scenes'][ord]),'exact complete current raw group')
        a,b,c=[pending[f][2]for f in ('rgba','depth','glb')];need([fnv(a),fnv(b),fnv(c)]==[fr,dp,g]and (sz is None or int(sz)==len(c)),'complete raw digest exact');core=lane.startswith('core');frame(a,ord,core);depth(b,ord,core);glb(c,ord,not core)
        if packet is not None:
            expected=struct.pack('<5I',1,0,3,3,0)+unhex(Q['positionBits'])+unhex(Q['normalBits'])+unhex(Q['uvBits'])+struct.pack('<3I',*Q['indices']);need(packet==fnv(expected),'literal packet hash')
        checks.append(dict(label=label,ordinal=ord,rgba=P(a),depth=P(b),glb=P(c),framesRawExact=True));pending={}
    need(not pending,'no trailing raw group')
    expected={'core-healthy':collections.Counter({('default',1):1,('first',0):1,('empty-authored',2):1}),'core-desired':collections.Counter({**{('json',i):1 for i in range(3)},**{('glb',i):1 for i in range(3)},('still-default',1):3,('glb-sidecar',0):1,('core-material-not-variant',0):1}),'raw-healthy':collections.Counter({('default',1):1,('first',0):1,('empty-authored',2):1}),'raw-desired':collections.Counter({**{('json',i):1 for i in range(3)},**{('glb',i):1 for i in range(3)}})}
    need(collections.Counter((r['label'],r['ordinal'])for r in checks)==expected[lane],'all exact expected selected raw groups')
    # Every same ordinal in a lane must reproduce all represented raw bytes.
    for i in range(3):
        rs=[{k:v for k,v in r.items()if k!='label'}for r in checks if r['ordinal']==i];need(not rs or all(r==rs[0]for r in rs),'same ordinal same host complete raw exact')
    markers={'core-healthy':['legacy metadata=repeat,repeat,empty default=1 first=0 implicit=8 empty=0 low_level=3','legacy-denials=source-bytes,default-scene,scene-root variant-default=1 resolver-order=buffer,image'],'core-desired':['denials=6 ordinal-first=true limit-exact=true glb-sidecar=image-only','active-variant-combo=denied core-material-preserved=true'],'raw-healthy':['legacy default=1 first=0 implicit=8 empty=0','old dependency names exact, variant default retained'],'raw-desired':['typed=7 resolver=0 state-and-next-ids-preserved=true','selected-models=2 resources-independent=true removal-survived=true']}
    need(sorted(others)==sorted(prefix+' '+x for x in markers[lane]),'all exact extra native controls')
    return dict(classification='no_gap_observed',actualExit=rc,names=list(names),raw=checks,markers=others)

def web_logical(stdout,reporter):
    need(reporter in ('tap','spec'),'literal reporter');rows=[];raw=[];groups=[];prefix='# 'if reporter=='tap'else''
    for l in stdout.splitlines():
        if l.startswith(prefix+'R98_SCENE_BYTES '):
            t=l[len(prefix+'R98_SCENE_BYTES '):];need(len(t.encode())<32768,'bounded complete raw physical line');v=L(t);need(set(v)=={'case','path','frameRuns','glbHex'}and v['case']in CASES,'exact raw scene row');raw.append((t,v));continue
        if l.startswith(prefix+'R98_SCENE_WEB '):
            t=l[len(prefix+'R98_SCENE_WEB '):];v=L(t);need(v.get('case')in CASES and v['rawRows']==len(raw)and v['rawRowsSha256']==H('\n'.join(t for t,_ in raw).encode())and all(x['case']==v['case']for _,x in raw),'exact ordered raw scene summary')
            expect=[];case=v['case']
            if case=='healthy':expect=[(['control'],1),(['first'],0),(['empty'],2)]
            elif v.get('phase')!='absent':
                if case=='standalone':expect=[(['results',str(i)],i)for i in range(3)]
                elif case=='json':expect=[(['result'],0)]
                elif case=='url':expect=[(['results',str(i),'result'],o)for i,o in enumerate((0,0,2))]
                elif case=='raw':expect=[(['results',str(i)],i)for i in range(3)]
            need([x['path']for _,x in raw]==[a for a,_ in expect],'literal ordered raw row paths')
            for (_,x),(path,ord) in zip(raw,expect,strict=True):
                val=v
                for k in path:val=val[int(k)]if isinstance(val,list)else val[k]
                runs=x['frameRuns'];need(isinstance(runs,list)and len(runs)>0,'complete frame RLE');buf=bytearray();last=None
                for color,count in runs:
                    c=unhex(color);need(len(c)==4 and type(count)is int and 1<=count<=4096 and color!=last and len(buf)+4*count<=16384,'bounded canonical lossless RLE');buf.extend(c*count);last=color
                f=bytes(buf);g=unhex(x['glbHex']);need(H(f)==val['rgba']and H(g)==val['glb'],'full actual frame/GLB digests');frame(f,ord);glb(g,ord,True)
                if 'samples'in val:need(val['samples']==[[r,c]for r,_,_,c in points(ord)],'literal picked per-source colors')
            groups.append({'summary':v,'physical':[{**P(t.encode()),'row':x}for t,x in raw]});rows.append(v);raw=[]
    need(not raw and [v['case']for v in rows]==list(CASES),'eight exact ordered logical scene markers and no trailing rows')
    return dict(markers=rows,rawGroups=groups,markerRowsSha256=H(b'\n'.join(C(v)for v in rows)),physicalRows=sum(v['rawRows']for v in rows))

def web(stdout,stderr,rc,mode,reporter):
    need(not stderr and rc==(1 if mode=='old'else 0),'actual Web exit/stderr');q=web_logical(stdout,reporter)
    if reporter=='tap':
        results=re.findall(r'(?m)^(ok|not ok) (\d+) - (R98 (?:asset|base|asset raw)[^\n]+)$',stdout);need(len(results)==8 and [r[2]for r in results]==list(TITLES)and [int(r[1])for r in results]==list(range(1,9)),'all exact eight TAP names/order')
        need([r[0]for r in results]==(['ok']*2+['not ok']*6 if mode=='old'else['ok']*8),'old2/6 or corrected8/0 only')
        if mode=='old':
            blocks=re.split(r'(?m)^not ok \d+ - ',stdout)[1:];need(len(blocks)==6,'six actual old rejected blocks')
            for b,c in zip(blocks,CASES[2:],strict=True):need('error: ' in b and ('R98_SCENE_SELECTION_REQUIRED '+c)in b and 'ERR_ASSERTION'in b,'exact scoped actual old assertion '+c)
        for key,count in [('tests',8),('pass',2 if mode=='old'else 8),('fail',6 if mode=='old'else 0),('cancelled',0),('skipped',0),('todo',0)]:need(re.search(r'(?m)^# '+key+r' '+str(count)+r'$',stdout) is not None,'exact TAP '+key)
    else:
        # Whole-source spec logs use an exact owner-name subset; aggregate total is checked by shared owner.
        names=re.findall(r'(?m)^\s*([✔✖]) (R98 (?:asset|base|asset raw)[^\n]+?) \([0-9.eE+-]+ms\)$',stdout);need(len(names)==8 and [n for _,n in names]==list(TITLES)and [x for x,_ in names]==(['✔']*2+['✖']*6 if mode=='old'else['✔']*8),'exact source owner eight reporter names')
    if mode=='old':need([r.get('phase')for r in q['markers'][2:]]==['absent']*6 and all(r['raw']==['undefined']*4 for r in q['markers'][2:])and q['physicalRows']==3,'all six genuine old missing raw and wrapper scoped markers')
    else:need(all(r.get('phase') is None for r in q['markers']) and q['physicalRows']==13,'all eight current and thirteen complete raw positive rows')
    return dict(classification='confirmed_guarded_red'if mode=='old'else'no_gap_observed',actualExit=rc,**q)

def types(stdout,stderr,rc,mode):
    if mode=='corrected':need(rc==0 and not stdout.strip()and not stderr.strip(),'actual strict zero/no diagnostics');return dict(classification='no_gap_observed',actualExit=rc)
    rows=re.findall(r'(?m)^((?:.*[/\\])?r98-scene-selection\.types\.ts)\((\d+),(\d+)\): error TS(\d+): (.+)$',stdout+'\n'+stderr)
    need(rc!=0 and len(rows)==2 and [(int(r[1]),int(r[2]))for r in rows]==[(5,23),(6,34)]and all(r[3]=='2353'and "'sceneOrdinal' does not exist in type 'ModelOptions'"in r[4]for r in rows),'sole exact two missing excess-property positives')
    need(len(re.findall(r'(?m)error TS\d+:',stdout+'\n'+stderr))==2,'no other TS error');return dict(classification='confirmed_guarded_red',actualExit=rc,diagnostics=rows)

def official(stdout,stderr,rc):
    need(rc==0 and not stderr.strip(),'actual pinned Three.js exit zero');lines=[l for l in stdout.splitlines()if l.startswith('R98_SCENE_OFFICIAL ')];need(len(lines)==1,'one actual official scoped result');v=L(lines[0].removeprefix('R98_SCENE_OFFICIAL '));need(v['revision']==188 and len(v['outputs'])==2,'actual r188')
    for x,(tag,pin)in zip(v['outputs'],[('json',Q['json']['official_json']),('glb',Q['glb']['official_glb'])],strict=True):
        need(x['tag']==tag and x['wire']==pin['sha256']and x['default']==1 and len(x['scenes'])==3,'exact authored official input/default')
        for i,r in enumerate(x['scenes']):
            want=Q['scenes'][i];need(r==dict(ordinal=i,sourceScene=i,roots=[x['source']for x in want if x['parent'] is None],rows=[{k:x[k]for k in ('source','parent','local','world','mesh')}for x in want]),'exact official source ordinal and static TRS ancestry')
    return dict(classification='no_gap_observed',actualExit=rc,official=v)

def main():
    a=argparse.ArgumentParser();a.add_argument('lane',choices=('fixture','native','web','types','official'));a.add_argument('--scope',choices=tuple(NATIVE_NAMES));a.add_argument('--mode',choices=('old','corrected'),default='old');a.add_argument('--reporter',choices=('tap','spec'),default='tap');a.add_argument('--stdout',type=Path);a.add_argument('--stderr',type=Path);a.add_argument('--exit',type=Path);q=a.parse_args();v=verify_fixture()
    if q.lane!='fixture':
        need(q.stdout and q.stderr and q.exit,'all actual raw files required');s=q.stdout.read_text();e=q.stderr.read_text();r=int(q.exit.read_text().strip());v=({'native':lambda:native(s,e,r,q.scope,q.mode),'web':lambda:web(s,e,r,q.mode,q.reporter),'types':lambda:types(s,e,r,q.mode),'official':lambda:official(s,e,r)}[q.lane]())
    print(json.dumps(v,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
