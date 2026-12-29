#!/usr/bin/env python3
"""Strict genuine old/current R93 organized PCD native/Web/official evidence."""
import argparse,hashlib,io,json,re,struct,tarfile
from pathlib import Path

def need(v,msg):
    if not v:raise ValueError(msg)
def pair(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def unique(rows):
    d={}
    for k,v in rows:need(k not in d,'duplicate JSON field '+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def unhex(s):
    need(isinstance(s,str)and len(s)%2==0 and re.fullmatch(r'[0-9a-f]*',s),'complete literal hex')
    return bytes.fromhex(s)
HERE=Path(__file__).resolve().parent
RAW=(HERE/'r93-pcd-organized-expected.json').read_bytes()
need(pair(RAW)==dict(bytes=48215,sha256='6e1290e55f20bbc2214e3ff9ae3f3f45054547ed16bb0391f5b2a0157349890e'),'exact independent authored raw oracle')
Q=load(RAW)
DIM='PCD requires an unorganized cloud of 1 to 250000 points with WIDTH equal to POINTS'
MODES=('ascii','binary','binary_compressed')
SHAPES=('3x2','2x3')
ENTRIES=('CPU','GPU-capable CPU')
TITLES=('retained ordinary flat PCD all encodings','retained dimension declaration denials','organized PCD all wire forms and owned row-major flatten','organized PCD body and schema typed denials')
NAMES={
 'flat':'r93_pcd_flat_existing_all_encodings','dimensions':'r93_pcd_organized_retained_dimension_denials',
 'ascii':'r93_pcd_organized_ascii_row_major','binary':'r93_pcd_organized_binary_row_major',
 'compressed':'r93_pcd_organized_lzf_row_major','body':'r93_pcd_organized_typed_body_denials',
 'boundary':'r93_pcd_organized_exact_250000_boundary'}
def literal_wire(k,s):return Q['wires'][k+'-'+s]['hex']
def errorhex(x):return x.encode().hex()
def expected_rows(kind,old=False,bits=None):
    if kind=='dimensions':
        cases=Q['dimensionDenials']
        if bits is not None:cases=cases+[dict(name='native-overflow',wire=Q['nativeOverflow'][str(bits)],error=DIM)]
    else:cases=Q['organizedBodyDenials']
    return [dict(name=x['name'],wire=x['wire']['hex'],error=x['oldError']if old else x['error'])for x in cases]
def row_string(rows):return '|'.join(f"{r['name']}:{r['wire']}:{errorhex(r['error'])}"for r in rows)
def native_words(stdout):
    rows={}
    for l in stdout.splitlines():
        if l.startswith('R93_PCD_ORGANIZED_NATIVE '):
            fields=[s.split('=',1)for s in l.removeprefix('R93_PCD_ORGANIZED_NATIVE ').split()]
            need(all(len(x)==2 for x in fields),'whole native marker key value')
            d=unique(fields);k=d['case'];need(k not in rows,'native marker repeated');rows[k]=d
    return rows
def native(stdout,stderr,rc,phase):
    old=phase=='old';need(phase in ('old','corrected')and rc==(101 if old else 0),'exact intended native exit')
    actual=re.findall(r'(?m)^test (r93_pcd_[a-z0-9_]+) \.\.\. (ok|FAILED)$',stdout)
    expect={v:('FAILED'if old and k not in ('flat','dimensions')else'ok')for k,v in NAMES.items()}
    need(len(actual)==7 and unique(actual)==expect,'exact seven native names, only intended failures')
    summary=re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured;',stdout)
    need(summary==[('FAILED','2','5','0','0')]if old else summary==[('ok','7','0','0','0')],'exact native summary')
    panics=re.findall(r'(?m)^R93_PCD_ORGANIZED_REQUIRED (ascii|binary|compressed|body|boundary)$',stdout+'\n'+stderr)
    # Each old failure must be the literal authored sentinel after the real parser
    # returned the exact guarded old denial; unrelated panics do not qualify.
    need(sorted(panics)==sorted(('ascii','binary','compressed','body','boundary'))if old else not panics,'all and only five literal native old sentinel panics')
    need(not any(l.startswith('error:') and not l.startswith('error: test failed, to rerun pass')for l in stderr.splitlines()),'no unrelated compiler/runner failure')
    d=native_words(stdout);want={}
    packet=Q['packet']['hex'];ex=Q['export']['hex']
    want['flat']=dict(case='flat',ascii=literal_wire('ascii','6x1'),binary=literal_wire('binary','6x1'),compressed=literal_wire('binary_compressed','6x1'),packet=packet,export=ex,source_owned='true',signed_zero='true',retained='true')
    want['dimensions']=dict(case='dimensions',rows=row_string(expected_rows('dimensions',bits=64)),count='19',pointer_bits='64',packet=packet,export=ex,retained='true')
    for kind,label in zip(MODES,('ascii','binary','compressed'),strict=True):
        k=('old_'if old else'')+label
        common=dict(case=k,wide=literal_wire(kind,'3x2'),tall=literal_wire(kind,'2x3'))
        want[k]=common| (dict(error=errorhex(DIM),count='2')if old else dict(packet=packet,export=ex,rows='6',source_owned='true',flattened='true'))
    k='old_body'if old else'body'
    want[k]=dict(case=k,rows=row_string(expected_rows('body',old)),count='15')|({}if old else dict(packet=packet,export=ex,exact_typed='true'))
    k='old_boundary'if old else'boundary';q=Q['max']
    common=dict(case=k,points=str(q['points']),width=str(q['width']),height=str(q['height']),input_bytes=str(q['input']['bytes']),input_fnv=q['input']['fnv'])
    want[k]=common|(dict(error=errorhex(DIM))if old else dict(export_bytes=str(q['flattenedExport']['bytes']),export_fnv=q['flattenedExport']['fnv'],over_points='250500',all_records='true',flattened='true',source_owned='true'))
    need(d==want,'every native complete literal raw wire/error/packet/export/boundary marker')
    return dict(phase=phase,names=expect,passed=2 if old else 7,failed=5 if old else 0,markers=d,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def floats(b):
    need(len(b)%4==0,'complete f32 words');return struct.unpack('<'+'f'*(len(b)//4),b)
def uints(b,s):
    n=struct.calcsize('<'+s);need(len(b)%n==0,'complete integer words');return struct.unpack('<'+s*(len(b)//n),b)
def glb(b):
    need(len(b)>28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b)),'whole GLB container and exact size')
    jl,jt=struct.unpack_from('<II',b,12);need(jt==0x4e4f534a and 28+jl<=len(b),'whole JSON chunk')
    j=load(b[20:20+jl]);bl,bt=struct.unpack_from('<II',b,20+jl);need(bt==0x004e4942 and 28+jl+bl==len(b),'whole BIN chunk')
    bin0=b[28+jl:];n,=[n for n in j['nodes']if n.get('name')=='organized PCD'];p=j['meshes'][n['mesh']]['primitives'][0];need(p['mode']==0,'ordinary point topology')
    def access(i,width,fmt,ct):
        a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];s=struct.calcsize('<'+fmt);base=v.get('byteOffset',0)+a.get('byteOffset',0);stride=v.get('byteStride',s*width)
        need(a['count']==6 and a['componentType']==ct and v.get('buffer',0)==0 and base+5*stride+s*width<=v.get('byteOffset',0)+v['byteLength']<=len(bin0),'bounded complete actual accessor extent')
        return tuple(x for k in range(6)for x in struct.unpack_from('<'+fmt*width,bin0,base+k*stride))
    for k,width,want in [('POSITION',3,Q['positionsBits']),('NORMAL',3,Q['normalsBits']),('TEXCOORD_0',2,'00'*48),('COLOR_0',4,Q['colorsBits'])]:
        need(access(p['attributes'][k],width,'f',5126)==floats(unhex(want)),'complete ordinary GLB '+k)
    ct=j['accessors'][p['indices']]['componentType'];need(ct in (5123,5125)and access(p['indices'],1,'H'if ct==5123 else'I',ct)==tuple(range(6)),'exact point occurrence order in GLB')
def healthy_web(r):
    frame=unhex(r['frame']);g=unhex(r['glb']);need(len(frame)==64*48*4 and any(x>40 for i,x in enumerate(frame)if i%4!=3),'actual complete visible CPU frame')
    glb(g);control=dict(frame=pair(frame)['sha256'],glb=pair(g)['sha256'],glbBytes=len(g))
    want=dict(entry=r['entry'],case='flat',wires={k:literal_wire(k,'6x1')for k in MODES},packet=Q['packet']['hex'],export=Q['export']['hex'],frame=r['frame'],glb=r['glb'],control=control,sourceOwned=True,retained=True,signedZero=True)
    need(r==want,'exact complete healthy actual flat control')
    return control
def marked(stdout,tag,tap=False):
    prefix=('# 'if tap else'')+tag+' '
    return [load(l[len(prefix):])for l in stdout.splitlines()if l.startswith(prefix)]
def web(stdout,stderr,rc,phase,reporter='tap'):
    old=phase=='old';need(phase in ('old','corrected')and reporter in ('tap','spec')and not stderr and rc==(1 if old else 0),'actual Web scoped exit')
    names=[e+': R93 '+t for e in ENTRIES for t in TITLES];statuses=(['ok','ok','not ok','not ok']*2 if old else['ok']*8)
    if reporter=='tap':
        matches=list(re.finditer(r'(?m)^(ok|not ok) (\d+) - (.+)$',stdout));need([(m[1],int(m[2]),m[3])for m in matches]==[(s,i,n)for i,(s,n)in enumerate(zip(statuses,names,strict=True),1)],'exact eight focused named TAP outcomes')
        need(re.findall(r'(?m)^1\.\.(\d+)$',stdout)==['8'],'exact TAP plan')
        for k,v in [('tests',8),('suites',0),('pass',4 if old else 8),('fail',4 if old else 0),('cancelled',0),('skipped',0),('todo',0)]:
            need(re.findall(r'(?m)^# '+k+r' (\d+)$',stdout)==[str(v)],'exact TAP '+k)
        if old:
            for i,m in enumerate(matches):
                if m[1]=='ok':continue
                b=stdout[m.end():matches[i+1].start()if i+1<len(matches)else len(stdout)]
                target='forms'if i%4==2 else'body'
                for k,v in [('error','R93_PCD_ORGANIZED_REQUIRED '+target),('name','AssertionError'),('code','ERR_ASSERTION'),('failureType','testCodeFailure')]:
                    need(len(re.findall(r"(?m)^[ \t]+"+k+r": ['\"]?"+re.escape(v)+r"['\"]?[ \t]*$",b))==1,'actual old missing sentinel '+k)
    else:
        need(not old,'old requires focused TAP')
        observed=[m[1]for l in stdout.splitlines()if (m:=re.fullmatch(r'[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)',l))]
        need([n for n in observed if n in names]==names,'exact all eight scoped success names')
    rows=marked(stdout,'R93_PCD_ORGANIZED_WEB',reporter=='tap');need(len(rows)==8,'eight complete raw Web markers; no arbitrary split recovery')
    controls=[]
    for i,entry in enumerate(ENTRIES):
        a=rows[4*i];need(a['entry']==entry,'healthy entry');control=healthy_web(a);controls.append({k:v for k,v in a.items()if k!='entry'})
        common=dict(entry=entry,control=control)
        want=common|dict(case='dimensions',rows=expected_rows('dimensions'),unchanged=True,noIdConsumed=True)
        need(rows[4*i+1]==want,'all 18 retained dimension denials exact, no ID consumed')
        obs=[]
        for k in MODES:
            for s in SHAPES:
                q=dict(name=k+'-'+s,wire=literal_wire(k,s))
                obs.append(q|(dict(error=DIM)if old else dict(packet=Q['packet']['hex'],export=Q['export']['hex'])))
        want=common|(dict(case='old-forms',rows=obs,unchanged=True,noIdConsumed=True,fetches=0)if old else dict(case='forms',rows=obs,sourceOwned=True,cloneIndependent=True,retiredSnapshot=True,flattened=True,frameExact=True,glbExact=True,fetches=0))
        need(rows[4*i+2]==want,'all six organized form raw wires and exact actual outcome/error/ownership')
        want=common|dict(case='old-body'if old else'body',rows=expected_rows('body',old),unchanged=True,noIdConsumed=True)|({}if old else dict(exactTyped=True))
        need(rows[4*i+3]==want,'all 15 organized body/schema error raw wires unchanged transaction')
    need(controls[0]==controls[1],'both CPU-capable entries full healthy manual/frame/GLB control exact')
    return dict(phase=phase,names=names,passed=4 if old else 8,failed=4 if old else 0,markers=rows,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
OFFICIAL_FILES={
'package/examples/jsm/loaders/PCDLoader.js':dict(bytes=16733,sha256='5931640bfcba801effbf6d6c5e73fdb318488d310dff14bf46aea016e867bf79'),
'package/build/three.module.js':dict(bytes=675006,sha256='39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d'),
'package/build/three.core.js':dict(bytes=1500994,sha256='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'),
'package/package.json':dict(bytes=3818,sha256='6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196')}
def official(stdout,stderr,rc,tar):
    need(rc==0 and not stderr and pair(tar)==dict(bytes=4490394,sha256='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'),'actual genuine official and immutable source')
    with tarfile.open(fileobj=io.BytesIO(tar),mode='r:gz')as t:
        names=t.getnames();need(len(names)==len(set(names)),'unique official tar')
        for k,v in OFFICIAL_FILES.items():need(names.count(k)==1 and t.getmember(k).isfile()and pair(t.extractfile(k).read())==v,'literal official source '+k)
    rows=marked(stdout,'R93_PCD_ORGANIZED_OFFICIAL');need(len(rows)==1 and len(stdout.splitlines())==1,'one complete official marker')
    rgb=b''.join(unhex(Q['colorsBits'])[i:i+12]for i in range(0,96,16)).hex()
    want=[]
    for k in MODES:
        for s in SHAPES:want.append(dict(case=k+'-'+s,wire=literal_wire(k,s),positionBits=Q['positionsBits'],normalBits=Q['normalsBits'],rgbBits=rgb,nonIndexed=True,points=6))
    expected=dict(revision=188,scope='positive ordinary consistent organized PCD parser in original file order; no grid metadata, rejection policy, renderer or exporter parity',results=want)
    need(rows[0]==expected,'all six genuine official positive exact bit arrays only')
    return dict(actual=rows[0],source=dict(tar=pair(tar),members=OFFICIAL_FILES),stdout=pair(stdout.encode()))
def main():
    a=argparse.ArgumentParser();a.add_argument('lane',choices=('native','web','official'));a.add_argument('--phase',choices=('old','corrected'),default='old');a.add_argument('--reporter',choices=('tap','spec'),default='tap')
    for k in ('stdout','stderr','exit','tar'):a.add_argument('--'+k,type=Path,required=k!='tar')
    x=a.parse_args();s=x.stdout.read_text();e=x.stderr.read_text();rc=int(x.exit.read_text())
    if x.lane=='native':v=native(s,e,rc,x.phase)
    elif x.lane=='web':v=web(s,e,rc,x.phase,x.reporter)
    else:v=official(s,e,rc,x.tar.read_bytes())
    print(json.dumps(v,sort_keys=True,indent=2))
if __name__=='__main__':main()
