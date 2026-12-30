#!/usr/bin/env python3
"""Frozen R99 CPU raw/marker, independent integer geometry and represented f32 oracle."""
import hashlib,json,math,re,struct,sys,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
def need(ok,label):
    if not ok:raise ValueError(label)
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:
            need(k not in d,'duplicate JSON key '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda x:(_ for _ in()).throw(ValueError('nonfinite JSON')))
E=strict((HERE/'expected.json').read_bytes())
CASES=E['cases'];ERRORS=E['errors'];TRACES=E['traces']
ERROR_CODE={'early-transform':'invalid_transform','late-transform':'invalid_transform','invalid-camera':'invalid_camera'}
BLACK=bytes((0,0,0,255));SENT=bytes((37,19,71,43));BAD=0x7fc02345
def pin(b):return {'bytes':len(b),'sha256':H(b)}
def edge(a,b,p):return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
def inclusive(a,b):return a[1]>b[1] or a[1]==b[1] and a[0]<b[0]
def cover(p,x,y):
    p=[(2*a,2*b) for a,b in p]
    if edge(*p)<0:p[1],p[2]=p[2],p[1]
    q=(2*x+1,2*y+1)
    return all(edge(a,b,q)>=int(not inclusive(a,b)) for a,b in zip(p,p[1:]+p[:1]))
FANS=[[(0,60),(0,72),(72,72)],[(0,60),(72,72),(36,42)]]
def mask(case):
    g=E['geometry'][case];w,h=g['width'],g['height']
    if case in ('jitter','styled','invalid-camera'):return None
    def at(x,y):
        if case in ('clip-fan','clip-rotated'):return any(cover(p,x,y)for p in FANS)
        if case=='rounding-margin':return cover([(0,0),(100,0),(0,100)],x,y)
        if case=='budget':return cover([(0,0),(16,14),(16,16)],x,y)
        if case=='small':return 28<=x<36 and 21<=y<27
        if case=='outline':return 16<=x<48 and 12<=y<36
        if case=='late-transform':return 24<=x<40 and 18<=y<30
        if case in ('early-transform','blend','transmission'):return False
        return True
    return bytes(49 if at(x,y)else 48 for y in range(h)for x in range(w))
def f32(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def bits(x):return struct.pack('>f',x).hex()
def verify_oracle():
    need(E['schema']=='tria-r99-cpu-local-list-independent-expected-v1','exact oracle schema')
    need(len(CASES)==len(set(CASES)) and len(ERRORS)==3 and not set(CASES)&set(ERRORS) and set(TRACES)==set(E['oldTrace'])==set(E['desiredTrace']),'exact fixture oracle inventory')
    for c in CASES+ERRORS:
        g=E['geometry'][c];m=mask(c)
        got=None if m is None else {'pixels':m.count(b'1'),'sha256':H(m)}
        need(g['mask']==got and g['bytesPerAttachment']==4*g['width']*g['height'],'independent integer top-left mask '+c)
    f=[]
    for p in FANS:
        rows=[cover(p,x,y)for y in range(96)for x in range(96)]
        strips=[sum(rows[i*8*96:(i+1)*8*96])for i in range(12)]
        f.append((rows,{'pixels':sum(rows),'sha256':H(bytes(49 if x else 48 for x in rows))},strips))
    need(not any(x and y for x,y in zip(f[0][0],f[1][0]))and [x[1]for x in f]==E['clipFan']['masks']and [x[2]for x in f]==E['clipFan']['strips'],'independent clipped fan coverage and strips')
    # Reconstruct represented arithmetic from exact integer edges and source
    # canonical corner order without calling any Rust or renderer.
    sc=65536;t=[(0,0),(100*sc,0),(0,100*sc)];q=(59*sc+sc//2,7*sc+sc//2)
    ed=[edge(t[1],t[2],q),edge(t[2],t[0],q),edge(t[0],t[1],q)]
    w=list(map(f32,ed));s=f32(f32(w[0]+w[1])+w[2]);abc=[f32(x/s)for x in w]
    corners=[(1,1,1),(1,1,-1),(1,-1,1)]
    pos=[f32(f32(f32(corners[0][k]*abc[0])+f32(corners[1][k]*abc[1]))+f32(corners[2][k]*abc[2]))for k in range(3)]
    delta=f32(2-pos[0]);r=struct.unpack('>f',bytes.fromhex('3f7fffff'))[0]
    want={'edges':ed,'weights':list(map(bits,abc)),'position':list(map(bits,pos)),'distance':bits(delta),'range':bits(r)}
    need(want==E['representedMargin']and delta<r<1.,'independent represented rounding excursion')
    ratio=f32(delta/r);q=f32(f32(f32(ratio*ratio)*ratio)*ratio);win=f32(1-q)
    attenuation=f32(f32(win*win)/f32(f32(delta*delta)+1));need(f32(attenuation*2**44)>0.49,'actual old radial formula independent positive oracle')
    margin=512*2**-23
    for rb,expected in [('3f7ffbff',True),('3f7ffc00',False),('3f7ffc01',False)]:
        v=struct.unpack('>f',bytes.fromhex(rb))[0]
        need((math.nextafter(1.,-math.inf)>math.nextafter(v+margin,math.inf))==expected,'strict outward threshold '+rb)
    n=lambda c:E['geometry'][c]['mask']['pixels']
    for c in TRACES:
        if c=='distributed':o=[n(c)*64]*3;v=[n(c)*4]*3;lists=[4096,32]
        elif c in ('clip-fan','clip-rotated'):o=[n(c)*16]*3;v=[432*2+864*3]*3;lists=[64,2]
        elif c in ('sparse','occluded','physical'):o=[n(c)*64]*3;v=[n(c)*4]*3;lists=[256,2]
        elif c in ('all-far','dense'):o=[n(c)*64]*3;v=o if c=='dense' else [0]*3;lists=[256,int(c!='dense')*2]
        elif c in ('few','small'):o=[n(c)*(4 if c=='few'else 64)]*3;v=o;lists=[0,0]
        elif c=='cap':o=[n(c)*257,0,0];v=o;lists=[0,0]
        elif c=='budget':o=[n(c)*257*256,0,0];v=[n(c)*256,0,0];lists=[65536,256]
        elif c=='rounding-margin':o=[n(c)*32,0,0];v=[n(c),0,0];lists=[32,1]
        elif c=='threshold':o=[n(c)*16,0,0];v=[n(c)*2,0,0];lists=[32,2]
        elif c in ('point-order-a','point-order-b'):o=[n(c)*32,0,0];v=[n(c)*3,0,0];lists=[64,2]
        elif c in ('spot-order-a','spot-order-b'):o=[0,n(c)*32,n(c)*32];v=[0,n(c)*3,n(c)*3];lists=[64,2]
        elif c=='mixed-order':o=[n(c)*32,n(c),n(c)];v=[n(c)*2,n(c),n(c)];lists=[66,2]
        elif c=='unusual':o=[n(c)*64,n(c)*64,n(c)*54];v=[n(c)*14,n(c)*17,n(c)*7];lists=[256,2]
        elif c in ('unlit','no-lights'):o=[0]*3;v=o;lists=[0,0]
        else:raise ValueError(c)
        need(E['oldTrace'][c]==o and E['desiredTrace'][c]=={'visits':v,'lists':lists},'independent genuine expected work formula '+c)
    need(E['rawPerPhasePerProfile']==4*len(CASES+ERRORS)and E['rawBytesPerPhasePerProfile']==sum(4*x['bytesPerAttachment']for x in E['geometry'].values()),'exact raw count/size')
    return E
def check_pair(case,rgba,dep):
    g=E['geometry'][case];w,h=g['width'],g['height'];n=w*h
    need(len(rgba)==len(dep)==4*n,'complete RGBA/depth '+case)
    dz=list(struct.unpack('<'+'I'*n,dep));m=mask(case);kind=g['depthKind']
    if case in ERRORS:
        need(rgba==SENT*n,'exact pre-error color sentinel '+case)
        want=[BAD]*n if case=='invalid-camera'else [0x3f000000 if q==49 else 0x3f800000 for q in m]
        need(dz==want,'exact pre-/late-error depth chronology '+case);return
    d=list(struct.unpack('<'+'f'*n,dep));need(all(math.isfinite(x)and 0<=x<=1 for x in d),'finite depth '+case)
    if m is not None:
        got=bytes(49 if x<1 else 48 for x in d)
        need(got==m,'literal independent mask '+case)
    if kind=='planar':need(dz==[0x3f000000 if q==49 else 0x3f800000 for q in m],'planar exact depth '+case)
    pixels=[rgba[i:i+4]for i in range(0,len(rgba),4)]
    if case not in ('point-order-a','spot-order-a','mixed-order','unusual'):
        need(any(p!=BLACK for p in pixels),'nonblank '+case)
    if case in ('point-order-a','spot-order-a','mixed-order'):
        need(pixels[24*65+32]==BLACK,'cancellation literal center '+case)
    if case in ('point-order-b','spot-order-b'):
        need(pixels[24*65+32][0]>70,'small term preserved '+case)
    if case=='rounding-margin':need(pixels[7*100+59][0]>40,'adversarial actual old positive pixel')
def raw_inventory(directory,phase):
    need(phase in ('legacy','desired'),'exact phase')
    directory=Path(directory)
    names={f'{phase}-{c}-w{w}.{k}'for c in CASES+ERRORS for w in (1,4)for k in ('rgba','depth')}
    actual={p.name for p in directory.iterdir()if p.is_file()and not p.is_symlink()}
    need(actual==names and len(list(directory.iterdir()))==len(names)==E['rawPerPhasePerProfile'],'complete exact raw files, not missing or extras')
    out={}
    for c in CASES+ERRORS:
        for w in (1,4):
            q=f'{phase}-{c}-w{w}';r=(directory/(q+'.rgba')).read_bytes();d=(directory/(q+'.depth')).read_bytes()
            check_pair(c,r,d)
            out[q+'.rgba']=pin(r);out[q+'.depth']=pin(d)
        for k in ('rgba','depth'):
            need((directory/f'{phase}-{c}-w1.{k}').read_bytes()==(directory/f'{phase}-{c}-w4.{k}').read_bytes(),'literal single/multiworker '+c)
    return out
def read_named(path,name,prefix):
    b=Path(path).read_bytes();lines=b.decode('utf-8').splitlines()
    need(lines.count('running 1 test')==1 and lines.count('test '+name+' ... ok')==1,'exact one named actual test '+name)
    need(sum(bool(re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [0-9.]+s',s))for s in lines)==1,'exact successful libtest terminal '+name)
    need(not any('panicked at' in l or 'test result: FAILED'in l for l in lines),'no actual failure '+name)
    return {'log':pin(b),'name':name,'markers':[l for l in lines if l.startswith(prefix)]}
def public_markers(phase):
    tag='R99_LOCAL_'+phase.upper()
    rows=[]
    for c in CASES:
        for w in (1,4):
            if phase=='desired'and w==1:
                rows.append(('work',c))
            rows.append(f'{tag} case={c} workers={w}')
    for c in ERRORS:
        rows.extend(f'{tag}_ERROR case={c} workers={w} error={ERROR_CODE[c]}'for w in (1,4))
    if phase=='desired':rows.append('R99_LOCAL_ZERO_WORKER actual=one-equivalent')
    rows.append(f'{tag}_COMPLETE charts={len(CASES)} errors=3 profiles_workers=2')
    return rows
def verify_public(path,phase):
    name='r99_local_light_list_'+phase+'_observation'
    out=read_named(path,name,'R99_LOCAL_')
    want=public_markers(phase);got=out['markers']
    need(len(want)==len(got),'exact full public marker count')
    for a,b in zip(want,got):
        if type(a)is str:need(a==b,'literal public marker '+a);continue
        _,c=a
        mat=re.fullmatch(r'R99_LOCAL_WORK case='+re.escape(c)+r' point=(\d+) spot=(\d+) prepared_spot=(\d+) classifications=(\d+) restricted=(\d+)',b)
        need(mat is not None,'exact actual report syntax '+c)
        v=list(map(int,mat.groups()));need(v[2]<=v[1],'actual prepared spot subset '+c)
        if c in E['desiredTrace']:
            q=E['desiredTrace'][c];need(v==q['visits']+q['lists'],'independent exact actual report '+c)
        elif c in ('mask','blend','transmission','posed','shadow','jitter','styled','skinned','outline'):
            need(v[3:]==[0,0],'actual unchanged fallback '+c)
        else:need(v[3]>0 and v[4]>0,'actual restricted list '+c)
    return out
PRIVATE_NAMES={
'trace':'raster::r99_local_light_list_tests::r99_local_light_list_old_trace',
'fan':'raster::r99_local_light_list_tests::r99_local_light_list_clip_fan_actual',
'margin':'raster::r99_local_light_list_tests::r99_local_light_list_represented_margin_actual',
'unusual':'raster::r99_local_light_list_tests::r99_local_light_list_unusual_spot_observation',
}
def private_markers(key):
    if key=='trace':
        rows=[]
        for c in TRACES:
            a,b,d=E['oldTrace'][c]
            rows.append(f'R99_LOCAL_OLD_TRACE case={c} point={a} spot={b} prepared_spot={d}')
        rows.append(f'R99_LOCAL_OLD_TRACE_COMPLETE cases={len(TRACES)} actual_single_worker=true')
        return rows
    return {'fan':['R99_LOCAL_CLIP_FAN actual_world_snap_iw=true fan_counts=432,864 strip_counts=48,384;58,256,397,153'],
       'margin':['R99_LOCAL_MARGIN actual_pos=3f800001,3f59999b,be428f5d actual_dist=3f7ffffe range=3f7fffff naive_outside=true old_keeps=true strict_threshold=true,false,false'],
       'unusual':['R99_LOCAL_UNUSUAL actual_cone_none=true positive_old_fallback=true']}[key]
def verify_private(path,key):
    out=read_named(path,PRIVATE_NAMES[key],'R99_LOCAL_')
    need(out['markers']==private_markers(key),'complete exact genuine actual private marker '+key)
    return out
OFFICIAL={
'package/examples/jsm/tsl/lighting/ClusteredLightsNode.js':{'bytes':30395,'sha256':'776396921559f143cc46f2d4039f7dfab2d633416bd1da73e2299f3624ec0ac4'},
'package/examples/jsm/lighting/ClusteredLighting.js':{'bytes':4240,'sha256':'28d00d4a745a8927d7e0f0d8664d94d23d98ffea120ff54183b40973be45bf17'},
'package/src/renderers/shaders/ShaderChunk/lights_pars_begin.glsl.js':{'bytes':6156,'sha256':'7b27314868a06dede1ee8abae357796ee2610277f197039db966bc22da22a841'},
}
def official(path):
    p=Path(path);want={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}
    need(pin(p.read_bytes())==want,'exact official r188 source tar')
    out={}
    with tarfile.open(p,'r:gz')as t:
        for n,v in OFFICIAL.items():
            rows=[x for x in t.getmembers()if x.name==n]
            need(len(rows)==1 and rows[0].isfile(),'exact official unique regular module')
            b=t.extractfile(rows[0]).read();need(pin(b)==v,'exact official module '+n);out[n]=v
    return {'source':want,'modules':out,'conceptOnlyNotAlgorithmParity':True}
def self_test():
    verify_oracle()
    n=64*48;m=mask('sparse');solid=struct.pack('<I',0x3f000000)*n
    rgba=bytes((15,20,25,255))*n;check_pair('sparse',rgba,solid)
    neg=0
    for c,r,d in [('sparse',rgba[:-1],solid),('sparse',rgba,struct.pack('<I',0x3f800000)+solid[4:]),('sparse',BLACK*n,solid),('early-transform',SENT*n,solid),('invalid-camera',SENT*n,struct.pack('<I',0x7fc02346)*n),('late-transform',BLACK*n,struct.pack('<I',0x3f800000)*n)]:
        try:check_pair(c,r,d)
        except ValueError:neg+=1
        else:raise ValueError('tamper accepted '+c)
    need(neg==6 and m.count(b'1')==n,'six independent raw negatives')
    return {'oracle':pin((HERE/'expected.json').read_bytes()),'pureRawTamperDenials':neg,'nativeRuntime':False}
if __name__=='__main__':
    if sys.argv[1:]==['--oracle']:print(json.dumps(verify_oracle(),indent=2))
    elif sys.argv[1:]==['--self-test']:print(json.dumps(self_test(),sort_keys=True))
    elif len(sys.argv)==3 and sys.argv[1]=='--official':print(json.dumps(official(sys.argv[2]),sort_keys=True,indent=2))
    else:raise SystemExit('expected --oracle, --self-test, or --official <tar>')
