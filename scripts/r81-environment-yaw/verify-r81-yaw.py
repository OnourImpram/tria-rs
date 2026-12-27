#!/usr/bin/env python3
"""Strict R81 native environment yaw proof. No actual runtime claims in self-test."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import re
import struct

PROFILES = ('debug', 'release')
WORKERS = (1, 4)
CHARTS = {
    'empty': (None, None),
    'bg-zero': (0, None), 'bg-negzero': (0, None),
    'bg-plus45': (1, None), 'bg-minus45': (-1, None),
    'bg-plus90': (2, None), 'bg-minus90': (-2, None),
    'bg-plus180': (4, None), 'bg-minus180': (-4, None),
    'light-zero': (None, 0), 'light-negzero': (None, 0),
    'light-plus45': (None, 1), 'light-minus45': (None, -1),
    'light-plus90': (None, 2), 'light-minus90': (None, -2),
    'light-plus180': (None, 4), 'light-minus180': (None, -4),
    'both-same': (2, 2), 'both-opposite': (2, -2),
    'both-oblique': (1, -1), 'both-reverse': (-2, 2),
}
MIRRORS = {'mirror-zero':0,'mirror-plus90':2,'mirror-minus90':-2,
           'mirror-plus180':4,'mirror-minus180':-4}
SKIES = {'sky-no-ibl':(2,False,.5), 'sky-offaxis':(-2,True,.5),
         'sky-zero-intensity':(1,False,0.)}
POSITIVES = tuple(CHARTS) + tuple(MIRRORS) + tuple(SKIES)
EXTRA = ('worker-zero','worker-high')
DENIALS = tuple(
    v for name in ('nan','pos-inf','neg-inf','above','below')
    for v in (f'invalid-background-{name}', f'invalid-lighting-{name}')
) + (
    'invalid-lighting-missing','invalid-lighting-procedural','invalid-background-procedural',
    'invalid-background-shape','invalid-background-intensity-negative',
    'invalid-background-intensity-nan','invalid-background-range','invalid-background-ortho',
    'invalid-lighting-combined','invalid-lighting-jitter',
    'invalid-frame-tone','invalid-frame-exposure','invalid-frame-fxaa','invalid-frame-alpha',
    'invalid-frame-overlay','invalid-frame-particles','invalid-frame-splats',
    'invalid-draw-texture','invalid-draw-normal','invalid-draw-blend','invalid-draw-mask',
    'invalid-draw-optical','invalid-draw-coat','invalid-draw-anisotropy',
    'invalid-draw-selected','invalid-draw-caster','invalid-draw-pose',
    'invalid-draw-hidden','invalid-draw-custom','invalid-frame-camera',
)
LEFT=(4,8,12,24); RIGHT=(20,8,28,24); BADGE=(13,12,19,20)
BG=((1,0,0),(0,1,0),(0,1,0),(0,0,1),(0,0,1),(1,1,0),(1,1,0),(1,0,0))
LAT=(.25,1,.5,.75)
LX=(-.125,.25,.125); LZ=(.25,-.125,0.)
BLACK=bytes((0,0,0,255)); MAGENTA=bytes((255,0,255,255))
SENTINEL=bytes((11,29,47,83))*1024
NAN_D32=struct.pack('<I',0x7fc01234)*1024
DEPTH={v:struct.pack('<f',v) for v in (1.,.75,.5)}
WITNESSES=('plus-x','plus-z','minus-x','minus-z','zenith','ground','diagonal',
           'half-intensity','seam-negative','seam-positive','top','bottom','translated',
           'raw-resolution','hdr-before-scale','independent-ibl','opaque','mask','blend')
R56_CASES={f'{n}{s}.rgba':129*97*4 for n in WITNESSES for s in ('','-old','-reference')}
R56_CASES.update({f'glass-{n}{s}.rgba':129*129*4 for n in ('straight','bent') for s in ('','-background')})
R61_CASES={}
def r61(name,size):
    for suffix in ('rgba','depth-f32le'): R61_CASES[f'cpu-{name}.{suffix}']=size*4
for scenario in ('identity','translated-roll','foreground','exposure'):
    for suffix in ('target','legacy'):r61(f'{scenario}-full-{suffix}',64*64)
    for tile in ('center','nw','ne','sw','se'):
        for suffix in ('target','reference','legacy'):r61(f'{scenario}-{tile}-{suffix}',32*32)
for name in ('jitter','combined','skew','wrong-eye','orthographic','intensity','source','post'):
    for suffix in ('target','legacy'):r61(f'fallback-{name}-{suffix}',32*32)
for pole in ('north','south'):
    r61(f'pole-{pole}-full',9)
    for x in ('target','legacy'):r61(f'pole-{pole}-{x}',2)
r61('optical-full',64*64)
for name in ('target','sky-only','legacy'):r61('optical-'+name,32*32)
r61('cache-full',64*64)
for name in ('target','legacy'):r61('cache-'+name,32*32)
assert len(POSITIVES)==29 and len(DENIALS)==40 and len(R56_CASES)==61 and len(R61_CASES)==194

def need(p,message):
    if not p: raise AssertionError(message)
def pair(data):
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def inside(rect,x,y):
    return rect[0]<=x<rect[2] and rect[1]<=y<rect[3]
def srgb(values):
    def enc(v):
        v=max(0.,min(1.,v))
        q=(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055)*255
        return math.floor(q+.5)
    return bytes([*(enc(v) for v in values),255])
def sky(cols,x,y,off=False,intensity=.5):
    if cols is None:return BLACK
    dx=(2*(x+.5)/32-1+(.25 if off else 0.))/4
    dy=(1-2*(y+.5)/32+(-.25 if off else 0.))/4
    # Analytic longitude shift, not the implementation's ray rotation.
    col=math.atan2(-1,dx)%math.tau/math.tau*8-.5+cols
    row=math.acos(dy/math.sqrt(dx*dx+dy*dy+1.))/math.pi*4-.5
    a,b=math.floor(col),math.floor(row)
    fx,fy=col-a,row-b
    gain=LAT[max(0,min(3,b))]*(1-fy)+LAT[max(0,min(3,b+1))]*fy
    return srgb((BG[a%8][c]*(1-fx)+BG[(a+1)%8][c]*fx)*gain*intensity for c in range(3))
def lit(cols,nx,nz):
    theta=(cols or 0)*math.pi/4
    xx=nx*math.cos(theta)-nz*math.sin(theta)
    zz=nx*math.sin(theta)+nz*math.cos(theta)
    return srgb(.375+a*xx+b*zz+(nz/8 if c==2 else 0.) for c,(a,b) in enumerate(zip(LX,LZ)))
def analytic(name):
    b=bytearray();d=bytearray()
    if name in EXTRA:name='both-opposite'
    for y in range(32):
        for x in range(32):
            if name in CHARTS:
                bg,light=CHARTS[name]
                if inside(LEFT,x,y):p,z=lit(light,0.,1.),.75
                elif inside(RIGHT,x,y):p,z=lit(light,.6,.8),.75
                elif inside(BADGE,x,y):p,z=MAGENTA,.75
                else:p,z=sky(bg,x,y),1.
            elif name in SKIES:
                cols,off,intensity=SKIES[name]
                p,z=sky(cols,x,y,off,intensity),1.
            else:raise AssertionError('not analytic color chart')
            b.extend(p);d.extend(DEPTH[z])
    return bytes(b),bytes(d)
def mirror_check(name,rgba,depth):
    turn=MIRRORS[name]
    for y in range(32):
        for x in range(32):
            i=4*(y*32+x);p=rgba[i:i+4]
            l,r,b=inside(LEFT,x,y),inside(RIGHT,x,y),inside(BADGE,x,y)
            need(depth[i:i+4]==DEPTH[.5 if l or r or b else 1.],f'{name} depth {x},{y}')
            need(p[3]==255,f'{name} alpha')
            if l:
                bright={0:(0,),2:(1,),-2:(2,),4:(0,2),-4:(0,2)}[turn]
                dark=set(range(3))-set(bright)
                need(min(p[i] for i in bright)>max(p[i] for i in dark)+16,f'{name} sharp direction {x},{y}')
            elif r:need(p!=BLACK,f'{name} rough nonempty')
            else:need(p==(MAGENTA if b else BLACK),f'{name} unchanged region')

def verify_pair(role,name,rgba,depth):
    need(len(rgba)==len(depth)==4096,f'{role}/{name} complete attachments')
    if role=='denial':
        need((rgba,depth)==(SENTINEL,NAN_D32),f'{name} atomic sentinel')
    elif name in MIRRORS:mirror_check(name,rgba,depth)
    else:need((rgba,depth)==analytic(name),f'{role}/{name} independent analytic bytes')

def full_inventory(folder,expected):
    need(folder.is_dir() and not folder.is_symlink(),str(folder))
    actual={p.name:p for p in folder.iterdir()}
    need(set(actual)==set(expected),f'{folder.name} missing={set(expected)-set(actual)} extra={set(actual)-set(expected)}')
    out={}
    for n,p in actual.items():
        need(p.is_file() and not p.is_symlink(),str(p))
        b=p.read_bytes();need(len(b)==expected[n],f'{n} complete byte size')
        out[n]=b
    return out

def log_read(folder,name,want):
    exit_path=folder/f'{name}.exit';log_path=folder/f'{name}.log'
    need(exit_path.read_text().strip()==str(want),f'{folder.name}/{name} exit')
    return log_path.read_text()
def one_test(log,name):
    need(re.findall(r'^test result: ok\. 1 passed; 0 failed; 0 ignored;.*$',log,re.M).__len__()==1,f'{name} exact test count')
    need(re.search(r'^test '+re.escape(name)+r' .*ok$',log,re.M) is not None or f'test {name} ... ' in log,f'{name} executed')
def marks(log,prefix):
    return [l[l.index(prefix):] for l in log.splitlines() if prefix in l]
def expected_image_mark(role,name,w):
    return f'R81_ENV_YAW_IMAGE role={role} case={name} workers={w} rgba=4096 depth=4096'
def verify_main(folder,phase):
    desired=phase=='corrected'
    inv={}
    def add(role,cases):
        for w in WORKERS:
            for name in cases:
                for suffix in ('rgba','depth'):inv[f'{role}-{name}-w{w}.{suffix}']=4096
    add('legacy',POSITIVES)
    if desired:
        add('desired',POSITIVES+EXTRA);add('denial',DENIALS)
    files=full_inventory(folder/'raw',inv)
    for role,names in [('legacy',POSITIVES)]+([('desired',POSITIVES+EXTRA),('denial',DENIALS)] if desired else []):
        for name in names:
            for w in WORKERS:
                r,d=(files[f'{role}-{name}-w{w}.{s}'] for s in ('rgba','depth'))
                verify_pair(role,name,r,d)
                if w==4:
                    need((r,d)==tuple(files[f'{role}-{name}-w1.{s}'] for s in ('rgba','depth')),f'{role}/{name} worker exact')
                if role=='desired':
                    oldname='both-opposite' if name in EXTRA else name
                    need((r,d)==tuple(files[f'legacy-{oldname}-w{w}.{s}'] for s in ('rgba','depth')),f'{name} independent old authoring exact')
    # Exact same-authoring healthy witnesses and real differences from
    # ordinary unrotated lookup, not all-identical or wrong-axis proof.
    get=lambda name:files[f'legacy-{name}-w1.rgba']
    for a,b in [('bg-zero','bg-negzero'),('light-zero','empty'),('light-negzero','empty'),
                ('bg-plus180','bg-minus180'),('light-plus180','light-minus180'),
                ('mirror-plus180','mirror-minus180')]:
        need(get(a)==get(b),f'{a}/{b} exact')
    for name,(bg,light) in CHARTS.items():
        old=get('bg-zero' if bg is not None else 'empty')
        changed=sum(old[i:i+4]!=get(name)[i:i+4] for i in range(0,4096,4))
        if light not in (None,0) and bg is None:need(changed==256,f'{name} two diffuse panels changed')
        if bg not in (0,None):need(changed>0,f'{name} actual visible yaw difference')
    for name in MIRRORS:
        if name=='mirror-zero':continue
        ref=get('mirror-zero');dst=get(name)
        for rect in (LEFT,RIGHT):
            need(any(ref[4*(y*32+x):4*(y*32+x)+4]!=dst[4*(y*32+x):4*(y*32+x)+4]
                     for y in range(rect[1],rect[3]) for x in range(rect[0],rect[2])),f'{name} real lobe difference')
    legacy=log_read(folder,'legacy',0)
    one_test(legacy,'r81_legacy_independent_environment_authoring_controls')
    expect=[expected_image_mark('legacy',n,w) for w in WORKERS for n in POSITIVES]
    need(marks(legacy,'R81_ENV_YAW_IMAGE ')==expect,'legacy marker order')
    need(marks(legacy,'R81_ENV_YAW_LEGACY_TERMINAL ')==[
        'R81_ENV_YAW_LEGACY_TERMINAL charts=21 mirrors=5 skies=3 workers=2 images=58 raw=116'],'legacy terminal')
    api=log_read(folder,'api',0 if desired else 101)
    errors=re.findall(r'^error\[(E\d+)\]: (.*)$',api,re.M)
    if desired:need(not errors and 'Finished' in api and 'Executable' in api,'desired API compile')
    else:
        need(len(errors)==1 and errors[0][0]=='E0599' and
             'no method named `render_with_environment_yaw`' in errors[0][1],
             f'sole intended missing method: {errors}')
        need(re.search(r'crates/tria-render/tests/r81_environment_yaw_api\.rs:6:\d+',api) is not None,'frozen API line')
    rows={'legacy':expect,'api':'compiled' if desired else 'sole E0599'}
    if desired:
        log=log_read(folder,'desired',0);one_test(log,'r81_desired_independent_yaw_and_atomic_admission')
        images=[];denials=[]
        for w in WORKERS:
            images.extend(expected_image_mark('desired',n,w) for n in POSITIVES+EXTRA)
            images.extend(expected_image_mark('denial',n,w) for n in DENIALS)
            denials.extend(f'R81_ENV_YAW_DENIAL case={n} workers={w} typed=exact atomic=exact' for n in DENIALS)
        need(marks(log,'R81_ENV_YAW_IMAGE ')==images,'desired image order')
        need(marks(log,'R81_ENV_YAW_DENIAL ')==denials,'denial order')
        need(marks(log,'R81_ENV_YAW_DESIRED_TERMINAL ')==[
            'R81_ENV_YAW_DESIRED_TERMINAL charts=21 mirrors=5 skies=3 extra_workers=2 denials=40 workers=2 images=142 raw=284'],'desired terminal')
        rows.update(desired=images,denial=denials)
    return {n:pair(v) for n,v in sorted(files.items())},rows

def prior(folder):
    out={}
    for scope,inventory,test in [('r56',R56_CASES,'r56_cpu_independent_hdr_background'),('r61',R61_CASES,'r61_cpu_hdr_offaxis_subviews')]:
        log=log_read(folder,scope,0);one_test(log,test)
        markers=marks(log,'R56_CPU_' if scope=='r56' else 'R61_HDR_')
        need(len(markers)==(21 if scope=='r56' else 37),f'{scope} retained marker count')
        if scope=='r61':need(markers[-1]=='R61_HDR_TERMINAL mode=cpu desired=20 gaps=0 controls=16','retained R61 terminal')
        raw=full_inventory(folder/scope,inventory)
        if scope=='r61':
            for scenario in ('identity','translated-roll','foreground','exposure'):
                for tile in ('center','nw','ne','sw','se'):
                    for suf in ('rgba','depth-f32le'):
                        need(raw[f'cpu-{scenario}-{tile}-target.{suf}']==raw[f'cpu-{scenario}-{tile}-reference.{suf}'],'retained R61 full crop exact')
            for name in ('jitter','combined','skew','wrong-eye','orthographic','intensity','source','post'):
                for suf in ('rgba','depth-f32le'):
                    need(raw[f'cpu-fallback-{name}-target.{suf}']==raw[f'cpu-fallback-{name}-legacy.{suf}'],'retained R61 fallback')
        out[scope]={'raw':{n:pair(v) for n,v in sorted(raw.items())},'markers':markers}
    return out

def audit(directory,phase,old=None):
    expected={}
    for p in PROFILES:
        raw,rows=verify_main(directory/p,phase)
        expected[p]={'raw':raw,'markers':rows,'prior':prior(directory/p)}
    need(expected['debug']==expected['release'],'complete profile identical raw / markers')
    if phase=='corrected':
        need(old is not None and old['phase']=='old' and old['profiles']['debug']==old['profiles']['release'],'actual old receipt required')
        for p in PROFILES:
            current=expected[p];baseline=old['profiles'][p]
            need({k:v for k,v in current['raw'].items() if k.startswith('legacy-')}==baseline['raw'],'all old complete controls retained')
            need(current['markers']['legacy']==baseline['markers']['legacy'] and current['prior']==baseline['prior'],'all prior controls retained')
    return {'schema':'tria-r81-cpu-environment-yaw-observation-v1','phase':phase,'profiles':expected,
            'primaryRaw':sum(len(v['raw']) for v in expected.values()),
            'retainedR56R61Raw':sum(sum(len(x['raw']) for x in v['prior'].values()) for v in expected.values())}

def self_test():
    rgba,depth=analytic('both-opposite')
    verify_pair('legacy','both-opposite',rgba,depth)
    verify_pair('desired','worker-zero',rgba,depth)
    verify_pair('denial',DENIALS[0],SENTINEL,NAN_D32)
    malformed=[
        ('legacy','both-opposite',rgba[:-1],depth),
        ('legacy','both-opposite',rgba,depth[:-4]),
        ('legacy','both-opposite',bytes([rgba[0]^1])+rgba[1:],depth),
        ('legacy','both-opposite',rgba,bytes([depth[0]^1])+depth[1:]),
        ('legacy','both-same',rgba,depth),
        ('legacy','bg-plus90',rgba,depth),
        ('denial',DENIALS[0],bytes([12])+SENTINEL[1:],NAN_D32),
        ('denial',DENIALS[0],SENTINEL,NAN_D32[:-4]+struct.pack('<I',0x7fc00000)),
    ]
    for args in malformed:
        try:verify_pair(*args)
        except AssertionError:pass
        else:raise AssertionError('self-test mutation admitted')
    maps={n:tuple(pair(x) for x in analytic(n)) for n in tuple(CHARTS)+tuple(SKIES)}
    print(json.dumps({'classification':'pure-oracle-only','analyticCharts':len(maps),'negativeCases':len(malformed),'analyticDigest':pair(json.dumps(maps,sort_keys=True,separators=(',',':')).encode())},sort_keys=True))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--self-test',action='store_true')
    p.add_argument('--phase',choices=('old','corrected'))
    p.add_argument('--evidence',type=Path)
    p.add_argument('--old-receipt',type=Path)
    p.add_argument('--old-sha')
    a=p.parse_args()
    if a.self_test:self_test()
    else:
        need(a.phase and a.evidence,'actual phase/evidence required')
        old=None
        if a.phase=='corrected':
            b=a.old_receipt.read_bytes()
            need(hashlib.sha256(b).hexdigest()==a.old_sha,'immutable old receipt digest')
            old=json.loads(b)
        print(json.dumps(audit(a.evidence,a.phase,old),sort_keys=True,indent=2))
