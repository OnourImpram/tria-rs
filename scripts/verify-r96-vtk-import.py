#!/usr/bin/env python3
"""Frozen R96 independently authored VTK actual old/current scoped proof guard."""
import argparse,hashlib,io,json,math,re,struct,tarfile
from pathlib import Path
def need(ok,msg):
    if not ok:raise ValueError(msg)
def pair(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,'duplicate field '+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def unhex(s):
    need(isinstance(s,str)and len(s)%2==0 and re.fullmatch(r'[0-9a-f]*',s),'complete literal hex');return bytes.fromhex(s)
HERE=Path(__file__).resolve().parent
QRAW=(HERE/'r96-vtk-import-expected.json').read_bytes()
need(pair(QRAW)==dict(bytes=107187,sha256='1c84626dca2cd63c707285ad033a223debc13993217dc3583538b8e90e4fa81b'),'exact authored oracle')
Q=load(QRAW);TAGS=tuple(Q['positives']);LIMITS=tuple(Q['limits'])
ENTRIES=('CPU','GPU-capable CPU');CASES=('healthy','owned','caps','denials')
TITLES=('retained PLY triangle controls','owned VTK ordered exact indexed surfaces','complete VTK byte count and token caps','strict VTK syntax and atomic intrinsic file boundary')
def flat(xs):return [x for a in xs for x in a]
def fs(rows):
    a=flat(rows);return struct.pack('<'+'f'*len(a),*a)
def expected(tag,key):return Q['positives'][tag][key]['hex']
def packet(b,tag):
    v=Q['positives'][tag];c=v['colors']is not None
    need(len(b)==20+5*(48 if c else 32)+24 and struct.unpack_from('<5I',b)==(1,0,5,6,4 if c else 0),'complete indexed triangle snapshot')
    need(b[20:80]==fs(Q['positions']) and b[80:140]==(fs(Q['normals'])if v['normal']else bytes(60))and b[140:180]==bytes(40),'exact position/normal signed bits and +0 UV words')
    need(b[-24:]==struct.pack('<6I',*Q['indices']),'exact raw triangle index order/occurrences')
    if c:
        a=struct.unpack('<20f',b[180:260])
        for i,rgb in enumerate(v['linearMathematical']):
            for k,x in enumerate(rgb):need(math.isfinite(a[4*i+k])and 0<=a[4*i+k]<=1 and abs(a[4*i+k]-x)<=Q['rgbTolerance'],'independent mathematical sRGB domain')
            need(struct.pack('<f',a[4*i+3])==struct.pack('<f',1.),'opaque exact stored alpha')
    if v['packet']is not None:need(b==unhex(expected(tag,'packet')),'complete independently authored plain/endpoint packet')
    return b
def frame(b,w,h):need(len(b)==w*h*4 and any(v>40 for i,v in enumerate(b)if i%4!=3),'complete visible actual RGBA')
def depth(b):
    need(len(b)==96*80*4,'complete actual depth');z=struct.unpack('<7680f',b)
    need(all(math.isfinite(x)and 0<=x<=1 for x in z)and min(z)<1,'finite visible depth')
def glb(b):
    need(len(b)>28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b)),'full GLB header')
    jl,jt=struct.unpack_from('<II',b,12);need(jt==0x4e4f534a and 28+jl<=len(b),'complete JSON extent');j=load(b[20:20+jl])
    bl,bt=struct.unpack_from('<II',b,20+jl);need(bt==0x004e4942 and 28+jl+bl==len(b),'complete binary chunk')
    data=b[28+jl:];node,=[n for n in j['nodes']if n.get('name')=='ordinary VTK'];p,=j['meshes'][node['mesh']]['primitives'];need(p.get('mode',4)==4,'ordinary triangles')
    a=p['attributes'];need(set(a)=={'POSITION','NORMAL','TEXCOORD_0','COLOR_0'},'actual existing ordinary export attributes')
    def get(i,n,w,fmt,ct):
        ac=j['accessors'][i];v=j['bufferViews'][ac['bufferView']];s=struct.calcsize('<'+fmt);start=v.get('byteOffset',0)+ac.get('byteOffset',0);stride=v.get('byteStride',s*w)
        need(ac['count']==n and ac['componentType']==ct and ac['type']=={1:'SCALAR',2:'VEC2',3:'VEC3',4:'VEC4'}[w]and v.get('buffer',0)==0 and not ac.get('normalized',False)and start>=v.get('byteOffset',0)and start+(n-1)*stride+s*w<=v.get('byteOffset',0)+v['byteLength']<=len(data),'full actual accessor extent')
        return b''.join(data[start+i*stride:start+i*stride+s*w]for i in range(n))
    q=packet(unhex(expected('ascii-color','packet')),'ascii-color')
    need(get(a['POSITION'],5,3,'f',5126)==q[20:80]and get(a['TEXCOORD_0'],5,2,'f',5126)==q[140:180]and get(a['COLOR_0'],5,4,'f',5126)==q[180:260],'independent full GLB position/UV/RGBA')
    no=struct.unpack('<15f',get(a['NORMAL'],5,3,'f',5126))
    # Existing GLB normalizes nonunit authored directions and fills zero from triangles.
    want=[(0.,0.,1.),(0.,0.,1.),(0.,0.,1.),(.25/math.sqrt(1.0625),0.,1./math.sqrt(1.0625)),(0.,1./math.sqrt(1.25),.5/math.sqrt(1.25))]
    need(all(abs(x-y)<2e-6 for x,y in zip(no,flat(want),strict=True)),'existing normalized GLB direction policy, not raw input-normal mutation')
    i=p['indices'];ct=j['accessors'][i]['componentType'];need(ct in (5123,5125),'unsigned GLB indices')
    f='H'if ct==5123 else'I';need(struct.unpack('<'+f*6,get(i,6,1,f,ct))==tuple(Q['indices']),'exact actual triangle indices')
def rows_limits():
    return '|'.join(f"{k}:{v['input']['bytes']}:{v['input']['fnv']}:{v['vertices']}:{v['indices']}:{(v['error']or '').encode().hex()}"for k,v in Q['limits'].items())
def rows_denials():
    return '|'.join(f"{v['name']}:{v['wire']['hex']}:{v['error'].encode().hex()}"for v in Q['denials'])
def marker(stdout,p):
    rows={}
    for l in stdout.splitlines():
        if not l.startswith(p+' '):continue
        pairs=[x.split('=',1)for x in l[len(p)+1:].split()];need(all(len(x)==2 for x in pairs),'complete marker field')
        r=unique(pairs);k=r.pop('case');need(k not in rows,'unique raw case');rows[k]=r
    return rows
def packet_rows(s):
    r=unique(x.split(':',1)for x in s.split('|'));need(tuple(r)==TAGS,'exact packet order')
    return {k:packet(unhex(v),k)for k,v in r.items()}
def native(stdout,stderr,rc,lane):
    names={'core-healthy':['r96_vtk_native_existing_ply_triangle_controls'],'core-desired':['r96_vtk_native_owned_exact_surfaces','r96_vtk_native_complete_byte_count_and_token_caps','r96_vtk_native_exact_typed_mesh_denials'],
           'raw-healthy':['geometry::r96_vtk_import_controls::r96_vtk_raw_existing_ply_triangle_controls'],'raw-desired':['geometry::r96_vtk_import_tests::r96_vtk_raw_owned_exact_surfaces','geometry::r96_vtk_import_tests::r96_vtk_raw_complete_byte_count_and_token_caps','geometry::r96_vtk_import_tests::r96_vtk_raw_exact_typed_atomic_denials']}
    need(lane in names and rc==0 and not re.search(r'(?m)^error(?:\[|:)',stderr),'actual scoped native success')
    ns=names[lane];obs=re.findall(r'(?m)^test (\S+) \.\.\. (ok|FAILED|ignored[^\n]*)$',stdout)
    need(len(obs)==len(ns)and unique(obs)==dict.fromkeys(ns,'ok'),'sole exact actual native named outcomes')
    summary=re.findall(r'(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;',stdout)
    need(len(summary)==1 and int(summary[0][0])==len(ns),'exact actual count')
    r=marker(stdout,'R96_VTK_NATIVE'if lane.startswith('core')else'R96_VTK_RAW')
    if lane=='core-healthy':
        need(set(r)=={'ref-'+k for k in TAGS},'all existing PLY reference markers')
        for k in TAGS:
            v=r['ref-'+k];need(set(v)=={'ply','packet','retained'}and v['ply']==expected(k,'ply')and v['retained']=='true','exact retained PLY wire')
            packet(unhex(v['packet']),k)
    elif lane=='core-desired':
        need(set(r)=={'vtk-'+k for k in TAGS}|{'limits','denials'},'all actual desired VTK native markers')
        for k in TAGS:
            v=r['vtk-'+k];need(set(v)=={'vtk','ply','packet','owned','same_ply'}and v['vtk']==expected(k,'wire')and v['ply']==expected(k,'ply')and v['owned']==v['same_ply']=='true','independent literal VTK+PLY wires')
            packet(unhex(v['packet']),k)
    elif lane=='raw-healthy':
        need(set(r)=={'healthy'},'exact raw retained case');v=r['healthy'];need(set(v)=={'packets','frame','depth','glb','retained'}and v['retained']=='true','exact raw old healthy schema')
        packet_rows(v['packets']);frame(unhex(v['frame']),96,80);depth(unhex(v['depth']));glb(unhex(v['glb']))
    else:
        need(set(r)=={'owned','limits','denials'},'exact current raw cases');v=r['owned'];need(set(v)=={'packets','frame','depth','glb','same_ply','clone','retired_copy'}and v['same_ply']==v['clone']==v['retired_copy']=='true','exact current raw ownership')
        packet_rows(v['packets']);frame(unhex(v['frame']),96,80);depth(unhex(v['depth']));glb(unhex(v['glb']))
    if lane.endswith('desired'):
        need(r['limits']==dict(rows=rows_limits(),count='13',exact='true'),'complete all cap wires and exact typed outcomes')
        want=dict(rows=rows_denials(),count='59',exact='true')
        if lane=='raw-desired':want|=dict(unchanged='true',no_id_consumed='true')
        need(r['denials']==want,'complete exact 59 malformed wires and typed outcomes')
    return dict(lane=lane,passed=len(ns),names=ns,markers=r,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def missing(stdout,stderr,rc,lane):
    need(rc==101 and lane in ('core','raw'),'actual expected old compile exit')
    a=[load(x)for x in stdout.splitlines()if x];errors=[x['message']for x in a if x.get('reason')=='compiler-message'and x['message']['level']=='error']
    if lane=='core':code='E0432';token='parse_vtk';msg='unresolved import `tria_geometry::parse_vtk`';path='crates/tria-geometry/tests/r96_vtk_import.rs';line=2
    else:code='E0599';token='import_vtk';msg='no method named `import_vtk` found for mutable reference `&mut TriaEngine` in the current scope';path='crates/tria-wasm/src/geometry/r96_vtk_import_tests.rs';line=7
    src=(HERE.parent/path).read_bytes().splitlines(keepends=True);l=src[line-1];need(l.count(token.encode())==1,'exact source token');col=l.index(token.encode())+1;start=sum(map(len,src[:line-1]))+col-1
    need(len(errors)==1 and errors[0]['code']['code']==code and errors[0]['message']==msg,'sole exact old missing diagnostic')
    sp,=[x for x in errors[0]['spans']if x['is_primary']]
    need(sp['file_name'].endswith(path)or sp['file_name'].endswith(path.removeprefix('crates/tria-geometry/').removeprefix('crates/tria-wasm/')),'sole exact authored source path')
    need((sp['line_start'],sp['line_end'],sp['column_start'],sp['column_end'],sp['byte_start'],sp['byte_end'])==(line,line,col,col+len(token),start,start+len(token))and sp['text']==[dict(text=l.decode().rstrip('\n'),highlight_start=col,highlight_end=col+len(token))],'exact byte/span/source primary')
    need([x.get('success')for x in a if x.get('reason')=='build-finished']==[False]and not any(x.startswith('error:')and'could not compile'not in x for x in stderr.splitlines()),'sole original failed build')
    return dict(lane=lane,phase='old-missing',diagnostic=errors[0],stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def marked(s,p,tap=False):
    prefix=('# 'if tap else'')+p+' ';return [load(l[len(prefix):])for l in s.splitlines()if l.startswith(prefix)]
def part_rows(rows,owned=False):
    need(set(rows)==set(TAGS),'all distinct complete geometric rows')
    for tag,v in rows.items():
        need(set(v)==({'packet','ply','colors','vtk'}if owned else{'packet','ply','colors'})and v['ply']==expected(tag,'ply'),'literal independently authored PLY source')
        if owned:need(v['vtk']==expected(tag,'wire'),'literal independently authored VTK source')
        b=packet(unhex(v['packet']),tag);c=Q['positives'][tag]['colors']
        need(v['colors']is None if c is None else len(v['colors'])==20 and struct.pack('<20f',*v['colors'])==b[180:260],'all wrapper color rows match full raw snapshot')
def cap_packet(n,ni):
    return struct.pack('<5I',1,0,n,ni,0)+struct.pack('<3I',0,0,0x80000000)*n+bytes(n*20)+struct.pack('<3I',0,1,2)*(ni//3)
def web(stdout,stderr,rc,phase,reporter='tap'):
    old=phase=='old';need(phase in ('old','corrected')and reporter in ('tap','spec')and not stderr and rc==(1 if old else 0),'actual scoped Web exit')
    names=[e+': R96 '+t for e in ENTRIES for t in TITLES];statuses=['ok','not ok','not ok','not ok']*2 if old else ['ok']*8
    if reporter=='tap':
        ms=list(re.finditer(r'(?m)^(ok|not ok) (\d+) - (.+)$',stdout));need([(m[1],int(m[2]),m[3])for m in ms]==[(s,i,n)for i,(s,n)in enumerate(zip(statuses,names,strict=True),1)],'exact current own eight TAP names/outcomes')
        need(re.findall(r'(?m)^1\.\.(\d+)$',stdout)==['8'],'exact TAP plan')
        for k,v in (('tests',8),('suites',0),('pass',2 if old else 8),('fail',6 if old else 0),('cancelled',0),('skipped',0),('todo',0)):need(re.findall(r'(?m)^# '+k+r' (\d+)$',stdout)==[str(v)],'exact TAP summary '+k)
        if old:
            for i,m in enumerate(ms):
                if m[1]=='ok':continue
                s=stdout[m.end():ms[i+1].start()if i+1<len(ms)else len(stdout)]
                for k,v in (('error','R96_VTK_REQUIRED '+CASES[i%4]),('failureType','testCodeFailure'),('name','AssertionError'),('code','ERR_ASSERTION')):
                    quote="['"+chr(34)+"]?";need(len(re.findall(r"(?m)^[ \t]+"+k+r": "+quote+re.escape(v)+quote+r"[ \t]*$",s))==1,'genuine exact intended old failure '+k)
    else:
        need(not old,'old TAP only');obs=[m[1]for l in stdout.splitlines()if (m:=re.fullmatch(r'[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)',l))];need([n for n in obs if n in names]==names,'exact eight own source spec names; whole suite separately')
    rows=marked(stdout,'R96_VTK_WEB',reporter=='tap');need(len(rows)==8,'all eight complete raw markers')
    prior=None
    for i,entry in enumerate(ENTRIES):
        a=rows[4*i];need(set(a)=={'entry','case','control','rows','frame','glb','retained','clone'}and a['entry']==entry and a['case']=='healthy'and a['retained']is a['clone']is True,'exact existing healthy geometry controls')
        part_rows(a['rows']);f=unhex(a['frame']);b=unhex(a['glb']);frame(f,48,40);glb(b)
        need(a['control']==dict(frame=pair(f),glb=pair(b),packet=pair(unhex(a['rows']['ascii-color']['packet']))),'full retained picture/packet hashes')
        aa={k:v for k,v in a.items()if k!='entry'}
        if prior is None:prior=aa
        else:need(aa==prior,'both CPU-capable actual old retained literal')
        common=dict(entry=entry,control=a['control'])
        for j,case in enumerate(CASES[1:],1):
            row=rows[4*i+j]
            if old:need(row==common|dict(case=case+'-absent',types=['undefined','undefined'],errorClass='TypeError',unchanged=True),'real exact absence/no state mutation')
            elif case=='owned':
                need(set(row)=={'entry','case','control','rows','frame','glb','samePly','rawExact','clone','retiredCopy'}and all(row[k]is True for k in ('samePly','rawExact','clone','retiredCopy'))and row['entry']==entry and row['case']==case and row['control']==a['control']and row['frame']==a['frame']and row['glb']==a['glb'],'literal owned raw/current renderer control')
                part_rows(row['rows'],True);need(all({k:v for k,v in row['rows'][tag].items()if k!='vtk'}==a['rows'][tag]for tag in TAGS),'same-host actual PLY full packets, no tolerance')
            elif case=='caps':
                want=[]
                for n,v in Q['limits'].items():
                    nv=v['vertices'];ni=v['indices'];want.append(dict(name=n,input={k:v['input'][k]for k in ('bytes','sha256')},vertices=nv,indices=ni,error=v['error'],packet=pair(cap_packet(nv,ni))if nv else None))
                need(row==common|dict(case=case,rows=want,exact=True,unchanged=True),'all thirteen typed caps and complete independently authored max packet')
            else:
                want=[dict(name=v['name'],wire=v['wire']['hex'],error=v['error'])for v in Q['denials']]
                need(row==common|dict(case=case,rows=want,typed=59,invalidJs=14,rawCalls=0,coercions=0,crossRealm=2,poisonedGenuine=2,unchanged=True,noIdConsumed=True),'all exact 59 short typed wires and intrinsic pre-copy atomic checks')
    return dict(phase=phase,passed=2 if old else 8,failed=6 if old else 0,names=names,markers=rows,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def types(stdout,stderr,rc,phase):
    need(not stderr,'exact strict compiler diagnostic transport')
    if phase=='old':
        need(rc==2,'real old missing public declarations');r=stdout.splitlines();need(len(r)==2,'sole two missing positives')
        ls=(HERE.parent/'packages/tria-web/test/r96-vtk-import.types.ts').read_text().splitlines()
        for l,n in zip(r,(5,6),strict=True):
            c=ls[n-1].index('fromVtk')+1;need(re.fullmatch(r"(?:.*[/\\])?r96-vtk-import\.types\.ts\("+str(n)+','+str(c)+r"\): error TS2339: Property 'fromVtk' does not exist on type 'Geometries'\.",l),'exact missing positive span')
    else:need(phase=='corrected'and rc==0 and not stdout,'actual strict typed source/installed success')
    return dict(phase=phase,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()),exit=rc)
OFFICIAL_FILES={
'package/examples/jsm/loaders/VTKLoader.js':dict(bytes=30639,sha256='b04a8c85f27ddfe0ba38b82a9a1d25362160b7393152127cf6f71c474bb991bc'),
'package/examples/jsm/libs/fflate.module.js':dict(bytes=95583,sha256='51f7e38ab3b2c7b4bb55f54922c4a1adbd2d634423671b73334e52b39c3501cd'),
'package/build/three.module.js':dict(bytes=675006,sha256='39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d'),
'package/build/three.core.js':dict(bytes=1500994,sha256='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'),
'package/package.json':dict(bytes=3818,sha256='6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196')}
def official(stdout,stderr,rc,tar):
    need(rc==0 and not stderr and pair(tar)==dict(bytes=4490394,sha256='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'),'exact one original actual r188 source')
    with tarfile.open(fileobj=io.BytesIO(tar),mode='r:gz')as t:
        n=t.getnames();need(len(n)==len(set(n)),'unique source inventory')
        for k,v in OFFICIAL_FILES.items():need(n.count(k)==1 and t.getmember(k).isfile()and pair(t.extractfile(k).read())==v,'exact selected official source '+k)
    rows=marked(stdout,'R96_VTK_OFFICIAL');need(len(stdout.splitlines())==len(rows)==1,'one genuine positive source observation')
    r=rows[0];scope='valid ordinary legacy ASCII and big-endian binary indexed triangular POLYDATA positions, indices, authored normals and ASCII endpoint RGB only; no binary RGB, malformed-policy, caps, extra data, exporter or renderer parity'
    want=[]
    for tag in Q['official']:
        v=Q['positives'][tag];want.append(dict(case=tag,wire=v['wire']['hex'],positions=fs(Q['positions']).hex(),indices=struct.pack('<6I',*Q['indices']).hex(),normals=fs(Q['normals']).hex()if v['normal']else None,rgb=fs(v['linearMathematical']).hex()if v['colors']is not None else None,noUv=True,vertices=5,triangles=2))
    need(r==dict(revision=188,scope=scope,results=want),'exact five ordinary actual official valid cases only')
    return dict(actual=r,source=dict(tar=pair(tar),members=OFFICIAL_FILES),stdout=pair(stdout.encode()))
def main():
    a=argparse.ArgumentParser();a.add_argument('kind',choices=('native','missing','web','types','official'));a.add_argument('--lane');a.add_argument('--phase',choices=('old','corrected'),default='old');a.add_argument('--reporter',choices=('tap','spec'),default='tap')
    for n in ('stdout','stderr','exit','tar'):a.add_argument('--'+n,type=Path,required=n!='tar')
    x=a.parse_args();s=x.stdout.read_text();e=x.stderr.read_text();rc=int(x.exit.read_text())
    if x.kind=='native':v=native(s,e,rc,x.lane)
    elif x.kind=='missing':v=missing(s,e,rc,x.lane)
    elif x.kind=='web':v=web(s,e,rc,x.phase,x.reporter)
    elif x.kind=='types':v=types(s,e,rc,x.phase)
    else:v=official(s,e,rc,x.tar.read_bytes())
    print(json.dumps(v,sort_keys=True,indent=2))
if __name__=='__main__':main()
