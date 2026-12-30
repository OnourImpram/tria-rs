#!/usr/bin/env python3
"""R98 independent frozen raw/marker and exact old missing API guards.

No rendering. Analytic sibling maps derive from integer pixels, represented
projection, authored occurrence counts, and known old error chronology.
Opaque complete attachment bytes are always retained for old/current join.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct

N = 64
V = 4225
T = 8192
RED = bytes((255,0,0,255))
BLUE = bytes((0,0,255,255))
BLACK = bytes((0,0,0,255))
SENTINEL = bytes((37,19,71,43))
Z1 = struct.pack('<f',1)
ZH = struct.pack('<f',0.5)
ZP = struct.pack('<f',0.75)
NAN = struct.pack('<I',0x7fc02345)
CASES = ('ortho-six','persp-six','all-culled','boundary-uncertain',
         'perspective-cross','unreferenced-bounds','posed','styled','transparent',
         'outline-global','shadow-global','jitter-global','lit')
ERRORS = {'early-transform':'invalid_transform','late-transform':'invalid_transform',
          'invalid-camera':'invalid_camera'}
# considered, retained, culled, omitted original vertices/triangles, actual
# successful main-color constructor calls/input vertices/returned corners.
FIELDS = ('considered','retained','culled','omitted_vertices','omitted_triangles',
          'prepared_draws','prepared_vertices','prepared_corners')
def row(considered, culled, prepared, corners=None):
    return dict(zip(FIELDS,(considered,considered-culled,culled,culled*V,culled*T,
                           considered-culled,prepared,prepared if corners is None else corners)))
COUNT = {
    'ortho-six':row(26,24,2*V), 'persp-six':row(26,24,2*V),
    'all-culled':row(6,6,0), 'boundary-uncertain':row(7,1,6*V+4),
    'perspective-cross':row(1,0,V),'unreferenced-bounds':row(3,0,3*V+2),
    'posed':row(2,0,2*V),'styled':row(2,0,2048,12),
    'transparent':row(2,0,2*V),'outline-global':row(2,0,2*V),
    'shadow-global':row(2,0,2*V),'jitter-global':row(2,0,2*V),
    'lit':row(2,1,V),
}
def need(ok,why):
    if not ok:
        raise ValueError(why)
def pin(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def inside(x,y,r):
    return r[0]<=x<r[2] and r[1]<=y<r[3]
def analytic(c):
    if c in ('perspective-cross','outline-global'):
        return None
    pix=bytearray();dep=bytearray()
    for y in range(N):
        for x in range(N):
            if c in ERRORS:
                rgb=SENTINEL
                z=NAN if c=='invalid-camera' else ZH if c=='late-transform' and inside(x,y,(16,16,48,48)) else Z1
            elif c=='all-culled':
                rgb,z=BLACK,Z1
            elif c=='posed':
                rgb,z=((RED if x<32 else BLUE),ZH) if 16<=y<48 else (BLACK,Z1)
            elif c=='styled':
                rgb,z=(RED,ZH) if inside(x,y,(62,24,64,40)) else (BLUE,ZH) if inside(x,y,(0,28,2,36)) else (BLACK,Z1)
            elif inside(x,y,(16,16,48,48)):
                rgb,z=RED,ZP if c=='persp-six' else ZH
            else:
                rgb,z=BLACK,Z1
            pix.extend(rgb);dep.extend(z)
    return bytes(pix),bytes(dep)
def attachments(d,prefix,c,w):
    return d[f'{prefix}-{c}-w{w}.rgba'],d[f'{prefix}-{c}-w{w}.depth']
def nonanalytic(c,p,z):
    def rgba(x,y):return p[4*(y*N+x):4*(y*N+x+1)]
    def depth(x,y):return struct.unpack_from('<f',z,4*(y*N+x))[0]
    if c=='perspective-cross':
        # At the near plane local x=.25 => projected x=.25.
        # At the right edge local x=.5, world x=1, view d=3 => 1/3.
        # Pixel center x41 has ndc=.296875 within this interval, y32 inside.
        need(rgba(41,32)==RED and 0<depth(41,32)<1 and rgba(32,32)==BLACK,
             'independent near/eye crossing witness')
        need(all(math.isfinite(v[0]) and 0<=v[0]<=1 for v in struct.iter_unpack('<f',z)),
             'valid crossing complete depths')
    elif c=='outline-global':
        need(rgba(32,32)==RED and depth(32,32)==.5,'independent selected center')
        need(any(p[i:i+4] not in (RED,BLACK) for i in range(0,len(p),4)),
             'actual nonblank outline color')
    else:
        raise ValueError(c)
def raw_guard(d,prefix):
    need(prefix in ('legacy','desired'),'known exact phase')
    cases=CASES+tuple(ERRORS)
    want={f'{prefix}-{c}-w{w}.{e}' for c in cases for w in (1,4) for e in ('rgba','depth')}
    need(set(d)==want,'complete unique raw inventory')
    for c in cases:
        a=analytic(c)
        v=attachments(d,prefix,c,1)
        need(v==attachments(d,prefix,c,4),'worker-complete literal raw '+c)
        need(all(len(b)==N*N*4 for b in v),'whole raw length '+c)
        if a is not None:
            need(v==a,'independent whole analytic '+c)
        else:
            nonanalytic(c,*v)
    return {k:pin(v) for k,v in sorted(d.items())}
def raw_directory(p):
    root=Path(p)
    need(root.is_dir() and not root.is_symlink(),'actual raw directory')
    items=list(root.iterdir())
    need(all(x.is_file() and not x.is_symlink() for x in items),'only literal raw files')
    return {x.name:x.read_bytes() for x in items}
def join(a,b):
    ra=raw_guard(a,'legacy');rb=raw_guard(b,'desired')
    need({k.replace('legacy-','desired-',1):v for k,v in a.items()}==b,
         'literal complete old vs corrected raw, including partial-error depth')
    return {'legacy':ra,'desired':rb,'literalAll':True}
def expected_markers(phase):
    rows=[]
    for c in CASES:
        q=COUNT[c]
        for w in (1,4):
            if phase=='legacy':
                rows.append(f'R98_FRUSTUM_LEGACY case={c} workers={w} considered_input_draws={q["considered"]} original_input_vertices={q["prepared_vertices"]+q["omitted_vertices"]}')
            else:
                rows.append(f'R98_FRUSTUM_DESIRED case={c} workers={w} '+' '.join(f'{k}={q[k]}' for k in FIELDS))
    for c,e in ERRORS.items():
        for w in (1,4):
            rows.append(f'R98_FRUSTUM_{phase.upper()}_ERROR case={c} workers={w} error={e}')
    if phase=='desired':
        rows.append('R98_FRUSTUM_ZERO_WORKER actual=one-equivalent')
    rows.append(f'R98_FRUSTUM_{phase.upper()}_COMPLETE charts=13 errors=3 profiles_workers=2'+(' old_new_api_not_called=true' if phase=='legacy' else ''))
    return rows
def private_markers(which):
    if which=='work':
        return [f'R98_FRUSTUM_SCREENMESH case={c} actual_constructor_calls=26 actual_prepared_corners=109850' for c in ('ortho-six','persp-six')]
    if which=='margin':
        return ['R98_FRUSTUM_MARGIN initial_far=negative-epsilon mixed_far=positive-zero actual_corner_mix=true']
    raise ValueError(which)
def check_log(path,phase):
    b=Path(path).read_bytes()
    lines=b.decode('utf-8').splitlines()
    observed=[l for l in lines if l.startswith('R98_FRUSTUM_')]
    want=private_markers(phase) if phase in ('work','margin') else expected_markers(phase)
    need(observed==want,'exact ordered actual output rows '+phase)
    testname={'legacy':'r98_static_frustum_legacy_observation','desired':'r98_static_frustum_desired_observation',
              'work':'raster::r98_static_frustum_tests::r98_static_frustum_old_screenmesh_observation',
              'margin':'raster::r98_static_frustum_tests::r98_static_frustum_corner_margin_observation'}[phase]
    need(lines.count('test '+testname+' ... ok')==1 and sum(l=='running 1 test' for l in lines)==1
         and sum(bool(re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in [0-9.]+s',l)) for l in lines)==1,
         'one genuine named selected runtime success '+phase)
    need(not any('test result: FAILED' in l or 'panicked at' in l for l in lines),'no disguised runtime failure')
    return {'log':pin(b),'test':testname,'markers':observed}
def f32(x):
    return struct.unpack('<f',struct.pack('<f',x))[0]
def margin_model():
    z=struct.unpack('<f',struct.pack('<I',0x3f800001))[0]
    t=f32(.25/f32(.25-(-.5)))
    s=f32(1-t)
    mixed=f32(f32(z*s)+f32(z*t))
    w=f32(f32(1*s)+f32(1*t))
    need(t==struct.unpack('<f',struct.pack('<I',0x3eaaaaab))[0] and mixed==w==1
         and f32(1-z)==-2**-23,'exact current representable preclip arithmetic')
    return {'initial_far':f32(1-z),'t':t,'mixed_far':f32(w-mixed)}
def oracle():
    return {'schema':'r98-static-frustum-frozen-pure-v1','initialScope':'explicit static dense CPU admission; no runtime from pure model',
            'thresholdVertices':1024,'vertexBatch':131072,'lateOriginalOccurrences':32*V,
            'lateFirstBatchOriginalDraws':32,'lateSkippedModelDraws':31,
            'denseVertices':V,'denseTriangles':T,'oldObservedConstructorExpected':{'calls':26,'corners':26*V},
            'allExpectedReportCounts':COUNT,
            'rawAnalytic':{c:None if analytic(c) is None else {'rgba':pin(analytic(c)[0]),'depth':pin(analytic(c)[1])} for c in CASES+tuple(ERRORS)},
            'derivedNearMarginModel':margin_model(),'legacyMarkers':expected_markers('legacy'),
            'desiredMarkers':expected_markers('desired'),'privateWorkMarkers':private_markers('work'),
            'privateMarginMarkers':private_markers('margin'),'oldRawPerProfile':64,'desiredRawPerProfile':64,
            'oldMarkerRowsPerProfile':36,'correctedMarkerRowsPerProfile':70}
def self_test():
    # Pure high-margin and failure-coordinate model only; deliberately use
    # synthetic nonanalytic images for parser tamper tests, never actual claims.
    data={}
    for c in CASES+tuple(ERRORS):
        a=analytic(c)
        if a is None:
            px=bytearray(BLACK*(N*N));z=bytearray(Z1*(N*N))
            x=41 if c=='perspective-cross' else 32
            at=4*(32*N+x);px[at:at+4]=RED;z[at:at+4]=ZH
            if c=='outline-global':px[:4]=BLUE
            a=bytes(px),bytes(z)
        for w in (1,4):
            data[f'legacy-{c}-w{w}.rgba'],data[f'legacy-{c}-w{w}.depth']=a
    need(len(raw_guard(data,'legacy'))==64,'positive synthetic raw schema')
    desired={k.replace('legacy-','desired-',1):v for k,v in data.items()}
    need(join(data,desired)['literalAll'],'positive synthetic raw join')
    mutations=[]
    for name in ('legacy-ortho-six-w1.rgba','legacy-late-transform-w1.depth','legacy-invalid-camera-w4.depth','legacy-styled-w1.rgba'):
        d=dict(data);v=bytearray(d[name]);v[0]^=1;d[name]=bytes(v);mutations.append(d)
    d=dict(data);d.pop(next(iter(d)));mutations.append(d)
    d=dict(data);d['extra.depth']=b'junk';mutations.append(d)
    for i,d in enumerate(mutations):
        try:raw_guard(d,'legacy')
        except ValueError:pass
        else:raise ValueError('undetected mutation '+str(i))
    need(len(expected_markers('legacy'))==33 and len(expected_markers('desired'))==34,
         'exact selected marker counts')
    return {'selfTest':'pass','syntheticNegativeControls':len(mutations),'margin':margin_model()}
def main():
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--oracle',action='store_true')
    g.add_argument('--self-test',action='store_true')
    g.add_argument('--raw',nargs=2,metavar=('PHASE','DIR'))
    g.add_argument('--join',nargs=2,metavar=('LEGACY_DIR','DESIRED_DIR'))
    g.add_argument('--log',nargs=2,metavar=('PHASE','CAPTURE'))
    a=p.parse_args()
    r=oracle() if a.oracle else self_test() if a.self_test else raw_guard(raw_directory(a.raw[1]),a.raw[0]) if a.raw else join(*(raw_directory(x) for x in a.join)) if a.join else check_log(a.log[1],a.log[0])
    print(json.dumps(r,sort_keys=True,indent=2))
if __name__=='__main__':
    main()
