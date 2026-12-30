#!/usr/bin/env python3
"""Frozen R97 independently authored VOX actual old/current scoped proof guard."""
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
QRAW=(HERE/'r97-vox-import-expected.json').read_bytes()
need(pair(QRAW)==dict(bytes=204717,sha256='5d6b7641043952fa54db83ef4ff8cf4fdf46aa0159dddf7685e6000dc57fa4b1'),'exact authored oracle')
Q=load(QRAW);TAGS=tuple(Q['positives']);LIMITS=tuple(Q['limits'])
ENTRIES=('CPU','GPU-capable CPU');CASES=('healthy','owned','caps','denials')
TITLES=('retained PLY voxel surface controls','owned VOX exposed face surfaces','complete VOX extent and face caps','strict VOX chunks and atomic intrinsic file boundary')
def flat(xs):return [x for a in xs for x in a]
def fs(rows):
    a=flat(rows);return struct.pack('<'+'f'*len(a),*a)
def expected(tag,key):return Q['positives'][tag][key]['hex']
def linear(v):
    x=v/255
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def packet(b,tag):
    v=Q['positives'][tag];n=len(v['positions']);ni=len(v['indices'])
    need(len(b)==20+n*48+ni*4 and struct.unpack_from('<5I',b)==(1,0,n,ni,4),'complete exposed-face mesh packet')
    need(b[20:20+n*12]==fs(v['positions']) and b[20+n*12:20+n*24]==fs(v['normals']) and b[20+n*24:20+n*32]==bytes(n*8),'exact ordered positions, outward normals and positive-zero UV')
    need(b[20+n*48:]==struct.pack('<'+'I'*ni,*v['indices']),'complete ordered face indices')
    colors=struct.unpack('<'+'f'*(4*n),b[20+n*32:20+n*48])
    for i,rgba in enumerate(v['colors']):
        need(colors[4*i+3]==1 and all(math.isfinite(colors[4*i+c]) and abs(colors[4*i+c]-linear(rgba[c]))<2e-7 for c in range(3)),'exact opaque/sRGB represented colors')
    if v['packet']:need(b==unhex(v['packet']['hex']),'complete authored endpoint packet')
    return b
def frame(b,w,h):need(len(b)==w*h*4 and any(v>40 for i,v in enumerate(b)if i%4!=3),'complete visible actual RGBA')
def depth(b):
    need(len(b)==96*80*4,'complete actual depth');z=struct.unpack('<7680f',b)
    need(all(math.isfinite(x)and 0<=x<=1 for x in z)and min(z)<1,'finite visible depth')
def glb(b):
    need(len(b)>28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b)),'full GLB header')
    jl,jt=struct.unpack_from('<II',b,12);need(jt==0x4e4f534a and 28+jl<=len(b),'complete JSON extent');j=load(b[20:20+jl])
    bl,bt=struct.unpack_from('<II',b,20+jl);need(bt==0x004e4942 and 28+jl+bl==len(b),'complete binary chunk')
    data=b[28+jl:];node,=[n for n in j['nodes']if n.get('name')=='ordinary VOX'];p,=j['meshes'][node['mesh']]['primitives'];need(p.get('mode',4)==4,'ordinary triangles')
    a=p['attributes'];need(set(a)=={'POSITION','NORMAL','TEXCOORD_0','COLOR_0'},'actual existing ordinary export attributes')
    def get(i,n,w,fmt,ct):
        ac=j['accessors'][i];v=j['bufferViews'][ac['bufferView']];s=struct.calcsize('<'+fmt);start=v.get('byteOffset',0)+ac.get('byteOffset',0);stride=v.get('byteStride',s*w)
        need(ac['count']==n and ac['componentType']==ct and ac['type']=={1:'SCALAR',2:'VEC2',3:'VEC3',4:'VEC4'}[w]and v.get('buffer',0)==0 and not ac.get('normalized',False)and start>=v.get('byteOffset',0)and start+(n-1)*stride+s*w<=v.get('byteOffset',0)+v['byteLength']<=len(data),'full actual accessor extent')
        return b''.join(data[start+i*stride:start+i*stride+s*w]for i in range(n))
    v=Q['positives']['different-adjacent'];q=packet(unhex(v['packet']['hex']),'different-adjacent');n=len(v['positions']);ni=len(v['indices'])
    need(get(a['POSITION'],n,3,'f',5126)==q[20:20+n*12] and get(a['TEXCOORD_0'],n,2,'f',5126)==q[20+n*24:20+n*32] and get(a['COLOR_0'],n,4,'f',5126)==q[20+n*32:20+n*48],'complete GLB positions/UV/RGBA')
    no=struct.unpack('<'+'f'*(n*3),get(a['NORMAL'],n,3,'f',5126));need(tuple(no)==tuple(flat(v['normals'])),'outward GLB axis normals')
    i=p['indices'];ct=j['accessors'][i]['componentType'];need(ct in (5123,5125),'unsigned indices')
    f='H'if ct==5123 else'I';need(struct.unpack('<'+f*ni,get(i,ni,1,f,ct))==tuple(v['indices']),'complete GLB ordered topology')
def rows_limits():
    return '|'.join(f"{k}:{v['wire']['bytes']}:{v['wire']['fnv']}:{v.get('vertices',0)}:{v.get('indices',0)}:{v.get('packet',{}).get('fnv','0000000000000000')}:{(v['error']or '').encode().hex()}" for k,v in Q['limits'].items())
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
    names={'core-healthy':['r97_vox_native_existing_ply_surface_controls'],'core-desired':['r97_vox_native_owned_surface','r97_vox_native_bounded','r97_vox_native_exact_denials'],
           'raw-healthy':['geometry::r97_vox_import_controls::r97_vox_raw_existing_ply_surface_controls'],'raw-desired':['geometry::r97_vox_import_tests::r97_vox_raw_owned_surface','geometry::r97_vox_import_tests::r97_vox_raw_bounded','geometry::r97_vox_import_tests::r97_vox_raw_exact_atomic_denials']}
    need(lane in names and rc==0 and not re.search(r'(?m)^error(?:\[|:)',stderr),'actual scoped native success')
    ns=names[lane];obs=re.findall(r'(?m)^test (\S+) \.\.\. (ok|FAILED|ignored[^\n]*)$',stdout)
    need(len(obs)==len(ns)and unique(obs)==dict.fromkeys(ns,'ok'),'sole exact actual native named outcomes')
    summary=re.findall(r'(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;',stdout)
    need(len(summary)==1 and int(summary[0][0])==len(ns),'exact actual count')
    r=marker(stdout,'R97_VOX_NATIVE'if lane.startswith('core')else'R97_VOX_RAW')
    if lane=='core-healthy':
        need(set(r)=={'ref-'+k for k in TAGS},'all existing PLY reference markers')
        for k in TAGS:
            v=r['ref-'+k];need(set(v)=={'ply','packet','retained'}and v['ply']==expected(k,'ply')and v['retained']=='true','exact retained PLY wire')
            packet(unhex(v['packet']),k)
    elif lane=='core-desired':
        need(set(r)=={'vox-'+k for k in TAGS}|{'limits','denials'},'all actual desired VOX native markers')
        for k in TAGS:
            v=r['vox-'+k];need(set(v)=={'vox','ply','packet','owned','same_ply'}and v['vox']==expected(k,'wire')and v['ply']==expected(k,'ply')and v['owned']==v['same_ply']=='true','independent literal VOX+PLY wires')
            packet(unhex(v['packet']),k)
    elif lane=='raw-healthy':
        need(set(r)=={'healthy'},'exact raw retained case');v=r['healthy'];need(set(v)=={'packets','frame','depth','glb','retained'}and v['retained']=='true','exact raw old healthy schema')
        packet_rows(v['packets']);frame(unhex(v['frame']),96,80);depth(unhex(v['depth']));glb(unhex(v['glb']))
    else:
        need(set(r)=={'owned','limits','denials'},'exact current raw cases');v=r['owned'];need(set(v)=={'packets','frame','depth','glb','same_ply','clone','retired_copy'}and v['same_ply']==v['clone']==v['retired_copy']=='true','exact current raw ownership')
        packet_rows(v['packets']);frame(unhex(v['frame']),96,80);depth(unhex(v['depth']));glb(unhex(v['glb']))
    if lane.endswith('desired'):
        need(r['limits']==dict(rows=rows_limits(),count='8',exact='true'),'complete all cap wires and exact typed outcomes')
        want=dict(rows=rows_denials(),count='43',exact='true')
        if lane=='raw-desired':want|=dict(unchanged='true',no_id_consumed='true')
        need(r['denials']==want,'complete exact 43 malformed wires and typed outcomes')
    return dict(lane=lane,passed=len(ns),names=ns,markers=r,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def missing(stdout,stderr,rc,lane):
    need(rc==101 and lane in ('core','raw'),'actual expected old compile exit')
    a=[load(x)for x in stdout.splitlines()if x];errors=[x['message']for x in a if x.get('reason')=='compiler-message'and x['message']['level']=='error']
    if lane=='core':code='E0432';token='parse_vox';msg='unresolved import `tria_geometry::parse_vox`';path='crates/tria-geometry/tests/r97_vox_import.rs';line=2
    else:code='E0599';token='import_vox';msg='no method named `import_vox` found for mutable reference `&mut TriaEngine` in the current scope';path='crates/tria-wasm/src/geometry/r97_vox_import_tests.rs';line=7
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
        need(set(v)==({'packet','ply','colors','vox'}if owned else{'packet','ply','colors'})and v['ply']==expected(tag,'ply'),'literal independently authored PLY source')
        if owned:need(v['vox']==expected(tag,'wire'),'literal independently authored VOX source')
        b=packet(unhex(v['packet']),tag);n=len(Q['positives'][tag]['positions'])
        need(len(v['colors'])==n*4 and struct.pack('<'+'f'*(n*4),*v['colors'])==b[20+n*32:20+n*48],'exact wrapper/raw complete color stream')
def web_logical_markers(stdout,reporter):
    root=('# ' if reporter=='tap' else '')
    part=root+'R97_VOX_WEB_PART ';summary=root+'R97_VOX_WEB '
    pending=[];physical=[];result=[]
    for line in stdout.splitlines():
        if line.startswith(part):
            raw=line[len(part):];need(len(('R97_VOX_WEB_PART '+raw).encode())<60000,'bounded physical part')
            x=load(raw);need(set(x)=={'entry','case','tag','row'},'exact physical row schema')
            need(x['case'] in ('healthy','owned') and len(pending)<len(TAGS) and x['tag']==TAGS[len(pending)],'ordered unique physical tags')
            if pending:need((x['entry'],x['case'])==(pending[0]['entry'],pending[0]['case']),'single exact physical group')
            pending.append(x);physical.append(raw)
        elif line.startswith(summary):
            raw=line[len(summary):];need(len(('R97_VOX_WEB '+raw).encode())<60000,'bounded physical summary');x=load(raw)
            if x['case'] in ('healthy','owned'):
                need(len(pending)==len(TAGS) and x.get('rowCount')==len(TAGS) and x.get('partsSha256')==pair(('\n'.join(physical)+'\n').encode())['sha256'] and all((p['entry'],p['case'])==(x['entry'],x['case'])for p in pending),'all literal ordered physical rows and exact transport SHA')
                need('rows' not in x,'no ambiguous logical row payload')
                x.pop('rowCount');x.pop('partsSha256');x['rows']={p['tag']:p['row']for p in pending};pending=[];physical=[]
            else:
                need(not pending and 'rowCount' not in x and 'partsSha256' not in x,'no misplaced rows/summary')
            result.append(x)
    need(not pending,'complete physical grouping')
    return result
def web(stdout,stderr,rc,phase,reporter='tap'):
    old=phase=='old';need(phase in ('old','corrected')and reporter in ('tap','spec')and not stderr and rc==(1 if old else 0),'actual scoped Web exit')
    names=[e+': R97 '+t for e in ENTRIES for t in TITLES];statuses=['ok','not ok','not ok','not ok']*2 if old else ['ok']*8
    if reporter=='tap':
        ms=list(re.finditer(r'(?m)^(ok|not ok) (\d+) - (.+)$',stdout));need([(m[1],int(m[2]),m[3])for m in ms]==[(s,i,n)for i,(s,n)in enumerate(zip(statuses,names,strict=True),1)],'exact current own eight TAP names/outcomes')
        need(re.findall(r'(?m)^1\.\.(\d+)$',stdout)==['8'],'exact TAP plan')
        for k,v in (('tests',8),('suites',0),('pass',2 if old else 8),('fail',6 if old else 0),('cancelled',0),('skipped',0),('todo',0)):need(re.findall(r'(?m)^# '+k+r' (\d+)$',stdout)==[str(v)],'exact TAP summary '+k)
        if old:
            for i,m in enumerate(ms):
                if m[1]=='ok':continue
                s=stdout[m.end():ms[i+1].start()if i+1<len(ms)else len(stdout)]
                for k,v in (('error','R97_VOX_REQUIRED '+CASES[i%4]),('failureType','testCodeFailure'),('name','AssertionError'),('code','ERR_ASSERTION')):
                    quote="['"+chr(34)+"]?";need(len(re.findall(r"(?m)^[ \t]+"+k+r": "+quote+re.escape(v)+quote+r"[ \t]*$",s))==1,'genuine exact intended old failure '+k)
    else:
        need(not old,'old TAP only');obs=[m[1]for l in stdout.splitlines()if (m:=re.fullmatch(r'[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)',l))];need([n for n in obs if n in names]==names,'exact eight own source spec names; whole suite separately')
    rows=web_logical_markers(stdout,reporter);need(len(rows)==8,'all eight complete logical markers')
    prior=None
    for i,entry in enumerate(ENTRIES):
        a=rows[4*i];need(set(a)=={'entry','case','control','rows','frame','glb','retained','clone'}and a['entry']==entry and a['case']=='healthy'and a['retained']is a['clone']is True,'exact existing healthy geometry controls')
        part_rows(a['rows']);f=unhex(a['frame']);b=unhex(a['glb']);frame(f,48,40);glb(b)
        need(a['control']==dict(frame=pair(f),glb=pair(b),packet=pair(unhex(a['rows']['different-adjacent']['packet']))),'full retained picture/packet hashes')
        aa={k:v for k,v in a.items()if k!='entry'}
        if prior is None:prior=aa
        else:need(aa==prior,'both CPU-capable actual old retained literal')
        common=dict(entry=entry,control=a['control'])
        for j,case in enumerate(CASES[1:],1):
            row=rows[4*i+j]
            if old:need(row==common|dict(case=case+'-absent',types=['undefined','undefined'],errorClass='TypeError',unchanged=True),'real exact absence/no state mutation')
            elif case=='owned':
                need(set(row)=={'entry','case','control','rows','frame','glb','samePly','rawExact','clone','retiredCopy'}and all(row[k]is True for k in ('samePly','rawExact','clone','retiredCopy'))and row['entry']==entry and row['case']==case and row['control']==a['control']and row['frame']==a['frame']and row['glb']==a['glb'],'literal owned raw/current renderer control')
                part_rows(row['rows'],True);need(all({k:v for k,v in row['rows'][tag].items()if k!='vox'}==a['rows'][tag]for tag in TAGS),'same-host actual PLY full packets, no tolerance')
            elif case=='caps':
                want=[]
                for n,v in Q['limits'].items():
                    nv=v.get('vertices',0);ni=v.get('indices',0);want.append(dict(name=n,input={k:v['wire'][k]for k in ('bytes','sha256')},vertices=nv,indices=ni,error=v['error'],packet={k:v['packet'][k]for k in ('bytes','sha256')}if nv else None))
                need(row==common|dict(case=case,rows=want,exact=True,unchanged=True),'all eight typed caps and complete independently authored max packet')
            else:
                want=[dict(name=v['name'],wire=v['wire']['hex'],error=v['error'])for v in Q['denials']]
                need(row==common|dict(case=case,rows=want,typed=43,invalidJs=14,rawCalls=0,coercions=0,crossRealm=2,poisonedGenuine=2,unchanged=True,noIdConsumed=True),'all exact 43 short typed wires and intrinsic pre-copy atomic checks')
    return dict(phase=phase,passed=2 if old else 8,failed=6 if old else 0,names=names,markers=rows,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def types(stdout,stderr,rc,phase):
    need(not stderr,'exact strict compiler diagnostic transport')
    if phase=='old':
        need(rc==2,'real old missing public declarations');r=stdout.splitlines();need(len(r)==2,'sole two missing positives')
        ls=(HERE.parent/'packages/tria-web/test/r97-vox-import.types.ts').read_text().splitlines()
        for l,n in zip(r,(5,6),strict=True):
            c=ls[n-1].index('fromVox')+1;need(re.fullmatch(r"(?:.*[/\\])?r97-vox-import\.types\.ts\("+str(n)+','+str(c)+r"\): error TS2339: Property 'fromVox' does not exist on type 'Geometries'\.",l),'exact missing positive span')
    else:need(phase=='corrected'and rc==0 and not stdout,'actual strict typed source/installed success')
    return dict(phase=phase,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()),exit=rc)
OFFICIAL_FILES={
'package/examples/jsm/loaders/VOXLoader.js':dict(bytes=21957,sha256='7721a42e6c3e69a820c944e9b554a625bcc33f883c200d97261ee28b9a46060a'),
'package/build/three.module.js':dict(bytes=675006,sha256='39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d'),
'package/build/three.core.js':dict(bytes=1500994,sha256='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'),
'package/package.json':dict(bytes=3818,sha256='6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196')}
def official(stdout,stderr,rc,tar):
    need(rc==0 and not stderr and pair(tar)==dict(bytes=4490394,sha256='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'),'exact one original actual r188 source')
    with tarfile.open(fileobj=io.BytesIO(tar),mode='r:gz')as t:
        n=t.getnames();need(len(n)==len(set(n)),'unique source inventory')
        for k,v in OFFICIAL_FILES.items():need(n.count(k)==1 and t.getmember(k).isfile()and pair(t.extractfile(k).read())==v,'exact selected official source '+k)
    rows=marked(stdout,'R97_VOX_OFFICIAL');need(len(stdout.splitlines())==len(rows)==1,'one genuine positive source observation')
    r=rows[0];scope='valid selected single-model voxel exposed oriented unit-cell surfaces, normals, centered bounds and palette RGB only; no greedy mesh order, malformed policy, alpha, scene, renderer or performance parity'
    need(set(r)=={'revision','scope','results'} and r['revision']==188 and r['scope']==scope and [x['case']for x in r['results']]==Q['official'],'complete intended official scope/order')
    for x in r['results']:
        v=Q['positives'][x['case']];n=x['vertices'];need(v['wire']['hex']==x['wire'] and v['dims']==x['dims'] and flat(v['rows'])==x['rows'] and n==4*x['quads'],'literal original parser input/voxel records and complete quad extent')
        p,no,c,ix=[unhex(x[k])for k in ('positions','normals','rgb','indices')]
        need(len(p)==len(no)==len(c)==n*12 and len(ix)==n//4*24,'complete actual official raw arrays')
        ps=list(struct.iter_unpack('<3f',p));ns=list(struct.iter_unpack('<3f',no));rgb=list(struct.iter_unpack('<3f',c));indices=list(struct.iter_unpack('<6I',ix));dims=v['dims'];wanted={tuple(f[:5]):tuple(f[5:])for f in v['faces']};got=set()
        for k in range(0,n,4):
            pts=[(a+dims[0]/2,dims[1]/2-z,y+dims[2]/2)for a,y,z in ps[k:k+4]]
            nn=(ns[k][0],-ns[k][2],ns[k][1]);axes=[i for i,z in enumerate(nn)if abs(z)==1];need(len(axes)==1 and all(z==0 or abs(z)==1 for z in nn),'exact axis normal')
            d=axes[0];sg=int(nn[d]);u,w=(d+1)%3,(d+2)%3
            need(len(set(pts))==4 and all(z==int(z)for row in pts for z in row)and ns[k:k+4]==[ns[k]]*4 and rgb[k:k+4]==[rgb[k]]*4,'complete coherent four corners')
            lo=[int(min(p[i]for p in pts))for i in range(3)];hi=[int(max(p[i]for p in pts))for i in range(3)]
            need(lo[d]==hi[d] and hi[u]>lo[u] and hi[w]>lo[w] and indices[k//4]==(k,k+1,k+2,k,k+2,k+3),'complete indexed axis quad')
            du=[pts[1][i]-pts[0][i]for i in range(3)];dv=[pts[2][i]-pts[0][i]for i in range(3)]
            need((du[u]*dv[w]-du[w]*dv[u])*sg>0,'outward signed winding')
            for uu in range(lo[u],hi[u]):
                for ww in range(lo[w],hi[w]):
                    cell=lo[:];cell[d]-=int(sg>0);cell[u]=uu;cell[w]=ww;key=tuple(cell+[d,sg])
                    need(key in wanted and key not in got,'actual exactly one exposed unit face');got.add(key)
                    need(all(math.isfinite(a)and abs(a-linear(b))<2e-7 and (b not in (0,255)or a==b/255)for a,b in zip(rgb[k],wanted[key][:3],strict=True)),'actual selected palette RGB')
        need(got==set(wanted)and x['faces']==sorted(','.join(map(str,k))for k in wanted),'exact independent oriented unit-face set')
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
