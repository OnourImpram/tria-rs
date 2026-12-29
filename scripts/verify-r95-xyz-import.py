#!/usr/bin/env python3
"""Frozen independent R95 XYZ actual raw evidence guard (no engine runtime)."""
import argparse,hashlib,io,json,math,re,struct,tarfile
from pathlib import Path
def need(ok,msg):
    if not ok:raise ValueError(msg)
def pair(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,'duplicate field '+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def unhex(s):
    need(isinstance(s,str)and len(s)%2==0 and re.fullmatch(r'[0-9a-f]*',s),'complete literal hex');return bytes.fromhex(s)
HERE=Path(__file__).resolve().parent
QRAW=(HERE/'r95-xyz-import-expected.json').read_bytes()
need(pair(QRAW)==dict(bytes=21051,sha256='0e8c56c1dbc84d20ca186cee8aff07e7a95e744123ded5a894496f446afef7f8'),'exact independent authored oracle')
Q=load(QRAW);TAGS=('plain','endpoints','midtones')
ENTRIES=('CPU','GPU-capable CPU')
CASES=('healthy','owned','caps','denials')
TITLES=('retained PCD PLY point controls','owned XYZ XYZRGB ordered exact clouds','complete XYZ byte line and point caps','strict XYZ syntax and atomic intrinsic file boundary')
LIMITS=('singleton','comment4096','comment4097','data4096','data4097','250000','250001','8388607','8388608','8388609')
def expected(tag,key):return Q['positives'][tag][key]['hex']
def rgb_values(b,tag,alpha):
    w=4 if alpha else 3;need(len(b)==5*w*4,'color full extent');v=struct.unpack('<'+'f'*(5*w),b)
    for i,rgb in enumerate(Q['positives'][tag]['linearMathematical']):
        for k,x in enumerate(rgb):
            a=v[i*w+k];need(math.isfinite(a)and 0<=a<=1 and abs(a-x)<=Q['officialMidtoneTolerance'],'independent represented midtone mathematical bound')
            if tag=='endpoints':need(struct.pack('<f',a)==struct.pack('<f',x),'exact endpoint f32 bits')
        if alpha:need(struct.pack('<f',v[i*w+3])==struct.pack('<f',1.),'opaque exact alpha')
    return v
def packet(b,tag):
    c=tag!='plain';need(len(b)==20+5*(52 if c else 36) and struct.unpack_from('<5I',b)==(1,2,5,5,4 if c else 0),'complete identity point packet shape')
    need(b[20:80]==unhex(Q['positives'][tag]['positions']) and b[80:180]==bytes(100),'complete positions incl signed zero, +0 normal and UV')
    need(b[-20:]==struct.pack('<5I',*range(5)),'identity point indices')
    if c:rgb_values(b[180:260],tag,True)
    if tag!='midtones':need(b==unhex(expected(tag,'packet')),'exact independent endpoint/plain packet')
    return b
def frame(b,w,h):need(len(b)==w*h*4 and any(x>40 for i,x in enumerate(b)if i%4!=3),'complete visible CPU RGBA')
def depth(b):
    need(len(b)==96*80*4,'complete depth bytes');v=struct.unpack('<'+'f'*(96*80),b)
    need(all(math.isfinite(x) and 0<=x<=1 for x in v) and any(x<1 for x in v),'finite actual ordinary depth')
def glb(b):
    need(len(b)>28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b)),'complete GLB header')
    jl,jt=struct.unpack_from('<II',b,12);need(jt==0x4e4f534a and 28+jl<=len(b),'complete GLB JSON');j=load(b[20:20+jl])
    bl,bt=struct.unpack_from('<II',b,20+jl);need(bt==0x004e4942 and 28+jl+bl==len(b),'complete GLB binary')
    data=b[28+jl:];node,=[n for n in j['nodes'] if n.get('name')=='ordinary XYZ'];p,=j['meshes'][node['mesh']]['primitives'];need(p['mode']==0,'ordinary GLB points')
    def get(i,n,w,fmt,ctype):
        a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];s=struct.calcsize('<'+fmt)
        start=v.get('byteOffset',0)+a.get('byteOffset',0);stride=v.get('byteStride',s*w)
        need(a['count']==n and a['componentType']==ctype and a['type']=={1:'SCALAR',2:'VEC2',3:'VEC3',4:'VEC4'}[w] and v.get('buffer',0)==0 and start+(n-1)*stride+s*w<=v.get('byteOffset',0)+v['byteLength']<=len(data),'exact accessor extent')
        return b''.join(data[start+i*stride:start+i*stride+s*w] for i in range(n))
    a=p['attributes'];need(set(a)=={'POSITION','TEXCOORD_0','COLOR_0'},'ordinary zero normal omitted, zero UV included')
    q=packet(unhex(expected('endpoints','packet')),'endpoints')
    need(get(a['POSITION'],5,3,'f',5126)==q[20:80]and get(a['TEXCOORD_0'],5,2,'f',5126)==q[140:180]and get(a['COLOR_0'],5,4,'f',5126)==q[180:260],'independent exact GLB stored streams')
    i=p['indices'];ct=j['accessors'][i]['componentType'];need(ct in (5123,5125),'ordinary unsigned indices')
    fmt='H'if ct==5123 else'I';need(struct.unpack('<'+fmt*5,get(i,5,1,fmt,ct))==tuple(range(5)),'ordinary exact identity GLB index stream')
def errh(v):return v.encode().hex()
def rows_denials():
    return '|'.join(f"{x['name']}:{x['wire']['hex']}:{errh(x['error'])}"for x in Q['denials'])
def limit_values(name):
    n=250000 if name=='250000' else 0 if name in ('250001','comment4097','data4097','8388609') else 1
    error=None if n else Q['errors']['points'if name=='250001'else'bytes'if name=='8388609'else'line']
    p=Q['limits'][name];return p,n,error
def rows_limits():
    a=[]
    for name in LIMITS:
        p,n,error=limit_values(name);a.append(f"{name}:{p['bytes']}:{p['fnv']}:{n}:{errh(error or '')}")
    return '|'.join(a)
def marker(stdout,prefix):
    rows={}
    for l in stdout.splitlines():
        if not l.startswith(prefix+' '):continue
        fields=[v.split('=',1)for v in l[len(prefix)+1:].split()];need(all(len(x)==2 for x in fields),'complete native marker fields')
        r=unique(fields);k=r.pop('case');need(k not in rows,'duplicate raw case');rows[k]=r
    return rows
def packet_rows(r):
    rows=unique(x.split(':',1)for x in r.split('|'));need(tuple(rows)==TAGS,'exact ordered packet rows')
    return {k:packet(unhex(v),k)for k,v in rows.items()}
def native(stdout,stderr,rc,lane):
    names={'core-healthy':['r95_xyz_native_existing_pcd_ply_controls'],'core-desired':['r95_xyz_native_owned_exact_clouds','r95_xyz_native_complete_byte_row_and_line_caps','r95_xyz_native_strict_ascii_rows_typed_denials'],
           'raw-healthy':['geometry::r95_xyz_import_controls::r95_xyz_raw_existing_pcd_ply_controls'],'raw-desired':['geometry::r95_xyz_import_tests::r95_xyz_raw_owned_exact_clouds','geometry::r95_xyz_import_tests::r95_xyz_raw_complete_byte_row_and_line_caps','geometry::r95_xyz_import_tests::r95_xyz_raw_typed_atomic_denials']}
    need(lane in names and rc==0 and not re.search(r'(?m)^error(?:\[|:)',stderr),'actual scoped native success')
    ns=names[lane];obs=re.findall(r'(?m)^test (\S+) \.\.\. (ok|FAILED|ignored[^\n]*)$',stdout)
    need(len(obs)==len(ns)and unique(obs)==dict.fromkeys(ns,'ok'),'sole exact native names and outcomes')
    summary=re.findall(r'(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;',stdout)
    need(len(summary)==1 and int(summary[0][0])==len(ns),'actual exact native summary')
    r=marker(stdout,'R95_XYZ_NATIVE'if lane.startswith('core')else'R95_XYZ_RAW')
    if lane=='core-healthy':
        need(set(r)=={'ref-'+k for k in (*TAGS,'ply')},'exact retained core native marker set')
        for tag in TAGS:
            v=r['ref-'+tag];need(set(v)=={'pcd','packet','owned'}and v['pcd']==expected(tag,'pcd') and v['owned']=='true','exact retained PCD wire')
            packet(unhex(v['packet']),tag)
        need(r['ref-ply']==dict(ply=Q['ply']['hex'],packet=expected('plain','packet'),retained='true'),'exact retained PLY point wire')
    elif lane=='core-desired':
        need(set(r)=={'xyz-'+k for k in TAGS}|{'limits','denials'},'exact corrected core marker set')
        for tag in TAGS:
            v=r['xyz-'+tag];need(set(v)=={'xyz','pcd','packet','owned','same_pcd'}and v['xyz']==expected(tag,'xyz')and v['pcd']==expected(tag,'pcd')and v['owned']==v['same_pcd']=='true','all owned raw native wires')
            packet(unhex(v['packet']),tag)
    elif lane=='raw-healthy':
        need(set(r)=={'healthy'},'exact retained raw marker set')
        v=r['healthy'];need(set(v)=={'packets','frame','depth','glb','retained'} and v['retained']=='true','retained raw control schema')
        packet_rows(v['packets']);frame(unhex(v['frame']),96,80);depth(unhex(v['depth']));glb(unhex(v['glb']))
    else:
        need(set(r)=={'owned','limits','denials'},'exact corrected raw marker set')
        v=r['owned'];need(set(v)=={'packets','frame','depth','glb','same_pcd','clone','retired_copy'}and v['same_pcd']==v['clone']==v['retired_copy']=='true','corrected raw owned schema')
        packet_rows(v['packets']);frame(unhex(v['frame']),96,80);depth(unhex(v['depth']));glb(unhex(v['glb']))
    if lane.endswith('desired'):
        need(r['limits']==dict(rows=rows_limits(),count='10',exact='true'),'all exact ten limit raw inputs, outcomes and FNV')
        expect=dict(rows=rows_denials(),count='36',exact='true')
        if lane=='raw-desired':expect|=dict(unchanged='true',no_id_consumed='true')
        need(r['denials']==expect,'complete exact typed short denial wire and outcomes')
    return dict(lane=lane,passed=len(ns),names=ns,markers=r,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def missing(stdout,stderr,rc,lane):
    need(rc==101 and lane in ('core','raw'),'actual expected old compiler status')
    msgs=[load(l)for l in stdout.splitlines()if l];errs=[x['message']for x in msgs if x.get('reason')=='compiler-message'and x['message']['level']=='error']
    if lane=='core':
        code='E0432';token='parse_xyz';msg='unresolved import `tria_geometry::parse_xyz`';path='crates/tria-geometry/tests/r95_xyz_import.rs';line=2
    else:
        code='E0599';token='import_xyz';msg='no method named `import_xyz` found for mutable reference `&mut TriaEngine` in the current scope';path='crates/tria-wasm/src/geometry/r95_xyz_import_tests.rs';line=7
    source=(HERE.parent/path).read_text().splitlines()[line-1];need(source.count(token)==1,'exact intended frozen missing source line');col=source.index(token)+1
    need(len(errs)==1 and errs[0]['code']['code']==code and errs[0]['message']==msg,'sole exact expected missing method/symbol diagnostic')
    s,=[x for x in errs[0]['spans']if x['is_primary']]
    need(s['file_name'].endswith(path) or (lane=='core'and s['file_name'].endswith(path.removeprefix('crates/tria-geometry/')))or(lane=='raw'and s['file_name'].endswith(path.removeprefix('crates/tria-wasm/'))),'exact primary source file')
    need(s['line_start']==s['line_end']==line and s['column_start']==col and s['column_end']==col+len(token)and s['byte_end']-s['byte_start']==len(token)and len(s['text'])==1 and s['text'][0]['text']==source,'exact intended primary token span')
    need([x.get('success')for x in msgs if x.get('reason')=='build-finished']==[False] and not any(l.startswith('error:')and 'could not compile'not in l for l in stderr.splitlines()),'sole failed build and no unrelated error')
    return dict(lane=lane,phase='old-missing',diagnostic=errs[0],stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def marked(stdout,prefix,tap=False):
    p=('# 'if tap else'')+prefix+' ';return [load(l[len(p):])for l in stdout.splitlines()if l.startswith(p)]
def parts_rows(rows,owned=False):
    need(set(rows)==set(TAGS),'exact all three cloud raw rows')
    for tag,v in rows.items():
        keys={'packet','pcd','colors'}|({'xyz'}if owned else set())
        need(set(v)==keys and v['pcd']==expected(tag,'pcd'),'complete literal PCD reference wire')
        if owned:need(v['xyz']==expected(tag,'xyz'),'independent literal XYZ source wire')
        p=packet(unhex(v['packet']),tag)
        if tag=='plain':need(v['colors']is None,'no invented plain colors')
        else:need(len(v['colors'])==20 and struct.pack('<20f',*v['colors'])==p[180:260],'exact wrapper colors vs raw native packet')
def limit_packet(n):
    pre=struct.pack('<5I',1,2,n,n,0);positions=struct.pack('<3I',0,0,0x80000000)*n
    return pre+positions+bytes(n*20)+struct.pack('<'+'I'*n,*range(n))
def web(stdout,stderr,rc,phase,reporter='tap'):
    old=phase=='old';need(phase in ('old','corrected') and reporter in ('tap','spec')and not stderr and rc==(1 if old else 0),'actual scoped Web exit')
    names=[e+': R95 '+title for e in ENTRIES for title in TITLES]
    statuses=['ok','not ok','not ok','not ok']*2 if old else ['ok']*8
    if reporter=='tap':
        ms=list(re.finditer(r'(?m)^(ok|not ok) (\d+) - (.+)$',stdout))
        need([(m[1],int(m[2]),m[3])for m in ms]==[(s,i,n)for i,(s,n)in enumerate(zip(statuses,names,strict=True),1)],'exact all eight own TAP test names and statuses')
        need(re.findall(r'(?m)^1\.\.(\d+)$',stdout)==['8'],'exact TAP plan')
        for k,v in (('tests',8),('suites',0),('pass',2 if old else 8),('fail',6 if old else 0),('cancelled',0),('skipped',0),('todo',0)):
            need(re.findall(r'(?m)^# '+k+r' (\d+)$',stdout)==[str(v)],'exact TAP count '+k)
        if old:
            for i,m in enumerate(ms):
                if m[1]=='ok':continue
                section=stdout[m.end():ms[i+1].start()if i+1<len(ms)else len(stdout)]
                for k,v in (('error','R95_XYZ_REQUIRED '+CASES[i%4]),('failureType','testCodeFailure'),('name','AssertionError'),('code','ERR_ASSERTION')):
                    quote="['"+chr(34)+"]?"
                    need(len(re.findall(r"(?m)^[ \t]+"+k+r": "+quote+re.escape(v)+quote+r"[ \t]*$",section))==1,'exact genuine old missing sentinel '+k)
    else:
        need(not old,'old scoped TAP only')
        observed=[m[1]for l in stdout.splitlines()if (m:=re.fullmatch(r'[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)',l))]
        need([n for n in observed if n in names]==names,'exact own eight spec success names, whole actual aggregate separately')
    rows=marked(stdout,'R95_XYZ_WEB',reporter=='tap');need(len(rows)==8,'all eight complete actual raw markers')
    prior=None
    for i,entry in enumerate(ENTRIES):
        a=rows[4*i];need(set(a)=={'entry','case','control','rows','frame','glb','retained','clone'} and a['entry']==entry and a['case']=='healthy'and a['retained']is a['clone']is True,'exact old healthy reference marker schema')
        parts_rows(a['rows']);f=unhex(a['frame']);b=unhex(a['glb']);frame(f,48,40);glb(b)
        need(a['control']==dict(frame=pair(f),glb=pair(b),packet=pair(unhex(a['rows']['endpoints']['packet']))),'exact frame/glb/packet raw fingerprints')
        aa={k:v for k,v in a.items()if k!='entry'}
        if prior is None:prior=aa
        else:need(aa==prior,'both actual CPU-capable healthy entry evidence literal')
        common=dict(entry=entry,control=a['control'])
        for j,case in enumerate(CASES[1:],1):
            row=rows[4*i+j]
            if old:
                need(row==common|dict(case=case+'-absent',types=['undefined','undefined'],errorClass='TypeError',unchanged=True),'exact old missing no mutation')
            elif case=='owned':
                need(set(row)=={'entry','case','control','rows','frame','glb','samePcd','rawExact','clone','retiredCopy'}and all(row[k]is True for k in ('samePcd','rawExact','clone','retiredCopy'))and row['entry']==entry and row['case']==case and row['control']==a['control']and row['frame']==a['frame']and row['glb']==a['glb'],'current exact own source and reference pictures')
                parts_rows(row['rows'],True)
                need(all({k:v for k,v in row['rows'][tag].items()if k!='xyz'}==a['rows'][tag]for tag in TAGS),'same-host PCD literal raw snapshot, no tolerance')
            elif case=='caps':
                want=[]
                for n in LIMITS:
                    p,points,error=limit_values(n);want.append(dict(name=n,input={k:p[k]for k in ('bytes','sha256')},points=points,error=error,packet=pair(limit_packet(points))if points else None))
                need(row==common|dict(case=case,rows=want,exact=True,unchanged=True),'current all ten raw bound inputs/packets and typed denials')
            else:
                want=[dict(name=v['name'],wire=v['wire']['hex'],error=v['error'])for v in Q['denials']]
                need(row==common|dict(case=case,rows=want,typed=36,invalidJs=14,rawCalls=0,coercions=0,crossRealm=2,poisonedGenuine=2,unchanged=True,noIdConsumed=True),'current all 36 exact typed malformed + pre-copy JS gate')
    return dict(phase=phase,passed=2 if old else 8,failed=6 if old else 0,names=names,markers=rows,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def types(stdout,stderr,rc,phase):
    need(not stderr,'exact strict TS diagnostic transport')
    if phase=='old':
        need(rc==2,'actual missing public declaration');rows=stdout.splitlines();need(len(rows)==2,'two exact positive TS2339')
        src=(HERE.parent/'packages/tria-web/test/r95-xyz-import.types.ts').read_text().splitlines()
        for l,n in zip(rows,(5,6),strict=True):
            c=src[n-1].index('fromXyz')+1
            need(re.fullmatch(r'(?:.*[/\\])?r95-xyz-import\.types\.ts\('+str(n)+','+str(c)+r"\): error TS2339: Property 'fromXyz' does not exist on type 'Geometries'\.",l),'exact missing method span')
    else:need(phase=='corrected'and rc==0 and not stdout,'actual strict typed source/installed success')
    return dict(phase=phase,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()),exit=rc)
OFFICIAL_FILES={
'package/examples/jsm/loaders/XYZLoader.js':dict(bytes=3352,sha256='7ac5b00a247578a07752bdabdae82b428f31b9178ff78e113ac3fef3d85e3c35'),
'package/build/three.module.js':dict(bytes=675006,sha256='39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d'),
'package/build/three.core.js':dict(bytes=1500994,sha256='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'),
'package/package.json':dict(bytes=3818,sha256='6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196')}
def official(stdout,stderr,rc,tar):
    need(rc==0 and not stderr and pair(tar)==dict(bytes=4490394,sha256='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'),'genuine pinned r188 source')
    with tarfile.open(fileobj=io.BytesIO(tar),mode='r:gz')as t:
        n=t.getnames();need(len(n)==len(set(n)),'unique official source inventory')
        for k,v in OFFICIAL_FILES.items():need(n.count(k)==1 and t.getmember(k).isfile()and pair(t.extractfile(k).read())==v,'literal official source '+k)
    rows=marked(stdout,'R95_XYZ_OFFICIAL');need(len(stdout.splitlines())==len(rows)==1,'one actual genuine reference result')
    r=rows[0];need(set(r)=={'revision','scope','results'}and r['revision']==188 and r['scope']=='valid ordinary XYZ/XYZRGB positions and optional linear RGB only; no malformed-policy, caps, alpha, index, normal, UV, exporter or renderer parity'and len(r['results'])==3,'exact scoped official schema')
    for tag,row in zip(TAGS,r['results'],strict=True):
        need(set(row)=={'case','wire','positions','rgb','nonIndexed','noNormal','noUv','points'}and row['case']==tag and row['wire']==expected(tag,'xyz')and row['positions']==Q['positives'][tag]['positions']and row['nonIndexed']is row['noNormal']is row['noUv']is True and row['points']==5,'actual exact ordinary official input/positions/nonindexed')
        if tag=='plain':need(row['rgb']is None,'no invented RGB')
        else:rgb_values(unhex(row['rgb']),tag,False)
    return dict(actual=r,source=dict(tar=pair(tar),members=OFFICIAL_FILES),stdout=pair(stdout.encode()))
def main():
    a=argparse.ArgumentParser();a.add_argument('kind',choices=('native','missing','web','types','official'));a.add_argument('--lane');a.add_argument('--phase',choices=('old','corrected'),default='old');a.add_argument('--reporter',choices=('tap','spec'),default='tap')
    for k in ('stdout','stderr','exit','tar'):a.add_argument('--'+k,type=Path,required=k!='tar')
    x=a.parse_args();s=x.stdout.read_text();e=x.stderr.read_text();rc=int(x.exit.read_text())
    if x.kind=='native':v=native(s,e,rc,x.lane)
    elif x.kind=='missing':v=missing(s,e,rc,x.lane)
    elif x.kind=='web':v=web(s,e,rc,x.phase,x.reporter)
    elif x.kind=='types':v=types(s,e,rc,x.phase)
    else:v=official(s,e,rc,x.tar.read_bytes())
    print(json.dumps(v,sort_keys=True,indent=2))
if __name__=='__main__':main()
