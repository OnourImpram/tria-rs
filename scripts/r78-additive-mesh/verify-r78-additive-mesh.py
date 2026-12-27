#!/usr/bin/env python3
"""Independent straight-alpha RGB coverage oracle and actual native evidence gate."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

N = 64
LEGACY = 'r78_legacy_ordinary_mesh_blending'
DESIRED = 'r78_desired_additive_blended_draws_and_atomic_admission'
API = 'r78_additive_mesh_api'
METHOD = 'render_with_additive_blended_draws'
CHARTS = (
    'single', 'before-opaque', 'overlap', 'overlap-reverse', 'request-reverse',
    'fractional-clear', 'alpha-only', 'zero-alpha', 'full-alpha', 'back',
    'double-back', 'equal-depth', 'behind', 'hidden', 'mixed-ordinary',
    'texture-alpha', 'texture-repeat', 'perspective', 'budget-256', 'late-clamp',
    'native-unlit',
)
DENIALS = (
    'invalid-duplicate', 'invalid-index', 'invalid-valid-first', 'invalid-budget',
    'invalid-selected', 'invalid-caster', 'invalid-opaque', 'invalid-mask',
    'invalid-transmission', 'invalid-lit', 'invalid-custom', 'invalid-line',
    'invalid-point', 'invalid-morph', 'invalid-skin', 'invalid-vertex-color',
    'invalid-other-map', 'invalid-linear-filter', 'invalid-stored-mip',
    'invalid-nearest-mip', 'invalid-linear-mip', 'invalid-compressed',
    'invalid-secondary-view', 'invalid-uv-overflow', 'invalid-tone-map',
    'invalid-exposure', 'invalid-bloom', 'invalid-ssao', 'invalid-dof',
    'invalid-outline', 'invalid-overlay', 'invalid-particles', 'invalid-splats',
    'invalid-camera',
)
LEGACY_CASES = tuple('legacy-' + n for n in CHARTS) + ('legacy-invalid-camera',)
DESIRED_CASES = tuple('desired-' + n for n in CHARTS) + ('desired-empty', 'desired-worker-clamp') + DENIALS
DELTA = dict(zip(CHARTS, (
    1024, 0, 1216, 1216, 1216, 1024, 1024, 0, 1024, 0, 1024, 0, 0, 0, 1024,
    512, 512, 1024, 1024, 1024, 1024,
), strict=True))
SENTINEL_RGBA = bytes((11, 29, 47, 83))
SENTINEL_DEPTH = struct.pack('<I', 0x7fc01234)

def H(b):
    return hashlib.sha256(b).hexdigest()

def row(b):
    return {'bytes': len(b), 'sha256': H(b)}

def need(ok, why):
    if not ok:
        raise AssertionError(why)

def strict(b):
    def unique(pairs):
        d = dict(pairs)
        need(len(d) == len(pairs), 'duplicate JSON key')
        return d
    return json.loads(b, object_pairs_hook=unique)

def byte(v):
    return math.floor(255 * min(1., max(0., v)) + 0.5)

def srgb(v):
    return byte(12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055)

def pixel(chart, new, x, y):
    # Hand-derived top-left integer pixel intervals and literal display codes
    # (IEC sRGB, linear alpha). No renderer arithmetic or runtime data is used
    # to construct these independent complete reference buffers.
    blue = (0, 0, 137, 255)
    red = (188, 0, 137 if new else 99, 255)
    green = (0, 188, 137 if new else 99, 255)
    center = 16 <= x < 48 and 16 <= y < 48
    if chart in ('before-opaque', 'back', 'behind', 'equal-depth', 'zero-alpha'):
        return blue, .25 if chart == 'equal-depth' else .75
    if chart == 'hidden':
        return ((188, 0, 99, 255) if center else blue), .75
    if chart in ('single', 'double-back', 'budget-256', 'native-unlit'):
        return (red if center else blue), .75
    if chart == 'full-alpha':
        return ((255, 0, 137 if new else 0, 255) if center else blue), .75
    if chart in ('overlap', 'overlap-reverse', 'request-reverse'):
        a = 8 <= x < 36 and 16 <= y < 40
        b = 28 <= x < 56 and 24 <= y < 48
        if a and b:
            color = (188, 188, 137, 255) if new else (
                (188, 137, 71, 255) if chart == 'overlap-reverse' else (137, 188, 71, 255))
        else:
            color = red if a else green if b else blue
        return color, .75
    if chart == 'fractional-clear':
        return ((188, 0, 137, 191) if new else (188, 0, 99, 159)) if center else (0, 0, 137, 64), 1.
    if chart == 'alpha-only':
        return (0, 0, 0, (191 if new else 159) if center else 64), 1.
    if chart == 'mixed-ordinary':
        inner = 24 <= x < 40 and 24 <= y < 40
        return ((137, 188, 99 if new else 71, 255) if inner else red if center else blue), .75
    if chart in ('texture-alpha', 'texture-repeat'):
        active = center and (x >= 32 if chart == 'texture-alpha' else x < 32)
        return (red if active else blue), .75
    if chart == 'late-clamp':
        return ((225 if new else 177) if center else 188, 0, 0, 255), .75
    if chart == 'perspective':
        if not center:
            return (0, 0, 137, 64), 1.
        # Projected pixel center s=(2x+1-32)/64; represented W=1.5/2.5.
        # The projective source fraction is (3s)/(5-2s), not affine s.
        # This is an independent closed-form rational, then IEC transfer.
        s = (2*x + 1 - 32) / 64
        a = .25 + .5 * 3*s / (5 - 2*s)
        b = .25 if new else .25 * (1-a)
        alpha = a+.25 if new else a + .25*(1-a)
        return (srgb(a), 0, srgb(b), byte(alpha)), 1.
    raise AssertionError('unknown chart ' + chart)

def expected(name):
    if name == 'legacy-invalid-camera' or name in DENIALS:
        return SENTINEL_RGBA * (N*N), SENTINEL_DEPTH * (N*N)
    if name in ('desired-empty', 'desired-worker-clamp'):
        chart, new = 'single', name == 'desired-worker-clamp'
    else:
        lane, chart = name.split('-', 1)
        need(lane in ('legacy', 'desired') and chart in CHARTS, 'named chart ' + name)
        new = lane == 'desired'
    c, d = bytearray(), bytearray()
    for y in range(N):
        for x in range(N):
            rgba, depth = pixel(chart, new, x, y)
            c.extend(rgba)
            d.extend(struct.pack('<f', depth))
    return bytes(c), bytes(d)

def image(bank, name, w):
    return bank[f'{name}-w{w}.rgba'], bank[f'{name}-w{w}.depth']

def marker_rows(lane):
    cases = LEGACY_CASES if lane == 'legacy' else DESIRED_CASES
    result = []
    for w in (1, 4):
        for n in cases:
            result.append(f'R78_ADDITIVE_MESH_{lane.upper()} case={n} workers={w} attachments=exact')
            if n == 'legacy-invalid-camera':
                result.append(f'R78_ADDITIVE_MESH_LEGACY_DENIAL workers={w} typed=InvalidCamera atomic=exact')
            if n in DENIALS:
                result.append(f'R78_ADDITIVE_MESH_DENIAL case={n} workers={w} typed=exact atomic=exact')
    result.append('R78_ADDITIVE_MESH_LEGACY_TERMINAL images=44 raw_buffers=88' if lane == 'legacy' else 'R78_ADDITIVE_MESH_DESIRED_TERMINAL images=114 raw_buffers=228 denials=68')
    need(len(result) == (47 if lane == 'legacy' else 183), 'literal chronology inventory')
    return result

def runtime(bank, log, rc, lane, legacy=None):
    cases = LEGACY_CASES if lane == 'legacy' else DESIRED_CASES
    test = LEGACY if lane == 'legacy' else DESIRED
    files = {f'{n}-w{w}.{ext}' for n in cases for w in (1,4) for ext in ('rgba','depth')}
    need(set(bank) == files and all(len(b) == 16384 for b in bank.values()), 'complete raw inventory ' + lane)
    need(rc == 0 and log.count(f'test {test} ... ') == 1 and len(re.findall(r'(?m)^running 1 test\s*$',log)) == 1 and not re.search(r'panicked at|error\[E', log), 'actual named test ' + lane)
    need(len(re.findall(r'(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$', log)) == 1, 'actual terminal ' + lane)
    marks = []
    for l in log.splitlines():
        if 'R78_ADDITIVE_MESH_' in l:
            m = re.fullmatch(r'(?:test ' + test + r' \.\.\. )?(R78_ADDITIVE_MESH_.+)', l)
            need(m is not None, 'marker grammar')
            marks.append(m[1])
    need(marks == marker_rows(lane), 'strict chronological markers ' + lane)
    counts = {}
    for n in cases:
        oracle = expected(n)
        for w in (1,4):
            actual = image(bank, n, w)
            need(actual == oracle, 'independent complete RGBA+depth ' + n + f' worker{w}')
            if lane == 'desired' and n.startswith('desired-'):
                need(legacy is not None, 'actual old baseline mandatory')
                ref = 'single' if n in ('desired-empty','desired-worker-clamp') else n.removeprefix('desired-')
                old = image(legacy, 'legacy-' + ref, w)
                need(actual[1] == old[1], 'whole ordinary depth preserved ' + n)
                count = sum(a != b for a,b in zip((actual[0][i:i+4] for i in range(0,16384,4)),
                    (old[0][i:i+4] for i in range(0,16384,4)), strict=True))
                want = 0 if n == 'desired-empty' else DELTA[ref]
                need(count == want, 'exact old/current pixel delta ' + n)
                counts[f'{n}-w{w}'] = count
        need(image(bank,n,1) == image(bank,n,4), 'workers exact ' + n)
    for w in (1,4):
        def chart(n):
            return image(bank,lane+'-'+n,w)
        need(chart('overlap') == chart('request-reverse'), 'request order does not reorder draws')
        need((chart('overlap') == chart('overlap-reverse')) == (lane == 'desired'), 'dyadic additive independent order and ordinary source-over contrast')
        if lane == 'desired':
            need(chart('single') == chart('worker-clamp'), 'worker clamp exact')
            need(chart('single') == chart('budget-256') == chart('native-unlit') == chart('double-back'), 'explicit positive chart parity')
    if lane == 'desired':
        need(sum(counts.values()) == 31872, 'literal changed pixel occurrence total')
    return {'test':test,'rc':rc,'markers':len(marks),'marker_sha256':H('\n'.join(marks).encode()),'raw_count':len(bank),'raw_bytes':sum(map(len,bank.values())),'old_current_pixel_deltas':counts,'raw':{n:row(b) for n,b in sorted(bank.items())}}

def compile_check(raw,stderr,rc,mode):
 need(rc==(101 if mode=='old' else 0),'exact API compile exit');lines=[strict(l) for l in raw.splitlines()]
 need(lines and lines[-1]=={'reason':'build-finished','success':mode=='corrected'},'Cargo terminal')
 errors=[x['message'] for x in lines if x.get('reason')=='compiler-message' and x['message']['level']=='error'];diagnostics=[]
 if mode=='old':
  coded=[m for m in errors if m['code'] is not None];other=[m for m in errors if m['code'] is None]
  need(len(coded)==1 and coded[0]['code']['code']=='E0599' and (not other or len(other)==1 and other[0]['message']=='aborting due to 1 previous error'),'sole intended compile absence')
  m=coded[0];prim=[p for p in m['spans'] if p['is_primary']]
  need(len(prim)==1 and prim[0]['file_name'].replace('\\','/').endswith('/tests/'+API+'.rs') and prim[0]['line_start']==prim[0]['line_end']==6,'frozen call site')
  need('no method named `render_with_additive_blended_draws`' in m['message'] and 'SoftwareFramebuffer' in m['message'],'specific missing method/owner')
  need(re.search(r'could not compile (`tria-render`|"tria-render") \(test (`'+API+r'`|"'+API+r'")\)',stderr.decode()) and not re.search(r'(?m)^error(?!: could not compile)',stderr.decode()),'no unrelated setup failure')
  diagnostics=[{'code':'E0599','method':'render_with_additive_blended_draws','line':6,'message':m['message']}]
 else:
  targets=[x for x in lines if x.get('reason')=='compiler-artifact' and x.get('target',{}).get('name')==API and x['target']['kind']==['test']]
  need(not errors and not re.search(rb'(?m)^error',stderr) and len(targets)==1,'actual sole selected corrected target')
 return {'rc':rc,'diagnostics':diagnostics,'jsonl':row(raw),'stderr':row(stderr)}

def read_run(d,lane,legacy=None):
 d=d/lane;fs=list((d/'raw').iterdir());need(all(f.is_file() and not f.is_symlink() for f in fs),'regular raw files')
 bank={f.name:f.read_bytes() for f in fs};return bank,runtime(bank,(d/'run.log').read_text(),int((d/'run.exit').read_text()),lane,legacy)

def audit(root,mode,prior):
 profiles={};banks={}
 for profile in ('debug','release'):
  d=root/profile;legacy,l=read_run(d,'legacy');profiles[profile]={'legacy':l,'api':compile_check((d/'api.jsonl').read_bytes(),(d/'api.stderr').read_bytes(),int((d/'api.exit').read_text()),mode)};banks[profile]={'legacy':legacy}
  if mode=='corrected':
   desired,res=read_run(d,'desired',legacy);profiles[profile]['desired']=res;banks[profile]['desired']=desired
 need(banks['debug']==banks['release'],'all profile raw exact')
 result={'classification':'actual_old_ordinary_mesh_blending_and_missing_additive_api' if mode=='old' else 'actual_corrected_additive_mesh_blending_and_atomic_admission','mode':mode,'profiles':profiles,'legacy_raw':176,'legacy_bytes':176*16384,'whole_profiles_exact':True}
 if mode=='corrected':
  need(prior is not None,'immutable actual old receipt required');b=prior.read_bytes();old=strict(b)
  need(old['classification']=='actual_old_ordinary_mesh_blending_and_missing_additive_api' and old['legacy_raw']==176 and old['legacy_bytes']==176*16384 and old['whole_profiles_exact'],'actual historical old class')
  for p in profiles:
   need(old['profiles'][p]['api']['rc']==101 and old['profiles'][p]['api']['diagnostics'][0]['method']=='render_with_additive_blended_draws','historical actual intended red')
   need(old['profiles'][p]['legacy']==profiles[p]['legacy'],'all actual old raw and marker hashes retained')
  result.update(historical_old=row(b),all_old_raw_retained=True,desired_raw=456,desired_bytes=456*16384)
 return result

def selftest():
    # Pure parser/oracle verification only, not a native runtime.
    def bank(cases):
        return {f'{n}-w{w}.{ext}':v for n in cases for w in (1,4) for ext,v in zip(('rgba','depth'),expected(n),strict=True)}
    def log(lane):
        t=LEGACY if lane=='legacy' else DESIRED
        return 'running 1 test\ntest '+t+' ... '+'\n'.join(marker_rows(lane))+'\nok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n'
    old=bank(LEGACY_CASES);new=bank(DESIRED_CASES);ll=log('legacy');dl=log('desired')
    runtime(old,ll,0,'legacy');runtime(new,dl,0,'desired',old)
    diag={'reason':'compiler-message','message':{'level':'error','code':{'code':'E0599'},'message':'no method named `'+METHOD+'` found for mutable reference `&mut SoftwareFramebuffer`','spans':[{'file_name':'crates/tria-render/tests/'+API+'.rs','line_start':6,'line_end':6,'is_primary':True}]}}
    raw=(json.dumps(diag)+'\n'+json.dumps({'reason':'build-finished','success':False})+'\n').encode()
    stderr=f'error: could not compile `tria-render` (test `{API}`) due to 1 previous error\n'.encode()
    compile_check(raw,stderr,101,'old')
    newraw=(json.dumps({'reason':'compiler-artifact','target':{'name':API,'kind':['test']}})+'\n'+json.dumps({'reason':'build-finished','success':True})+'\n').encode()
    compile_check(newraw,b'',0,'corrected')
    rejected=0
    def deny(fn,*args):
        nonlocal rejected
        try:fn(*args)
        except (AssertionError,ValueError,KeyError):rejected+=1
        else:raise AssertionError('malformed synthetic observation accepted')
    for args in ((raw.replace(b'E0599',b'E0308'),stderr,101,'old'),
        (raw.replace(METHOD.encode(),b'missing_other'),stderr,101,'old'),
        (raw,stderr+b'error: setup\n',101,'old'),(raw,stderr,0,'old'),
        (raw.replace(b'"line_start": 6',b'"line_start": 7'),stderr,101,'old'),
        (raw,stderr,101,'corrected')):
        deny(compile_check,*args)
    for lane,b,l,prior in (('legacy',old,ll,None),('desired',new,dl,old)):
        z=dict(b);n=next(iter(z));z[n]=bytes([z[n][0]^1])+z[n][1:];deny(runtime,z,l,0,lane,prior)
        z=dict(b);del z[n];deny(runtime,z,l,0,lane,prior)
        deny(runtime,b,l.replace('attachments=exact','attachments=wrong',1),0,lane,prior)
        deny(runtime,b,l,101,lane,prior)
    for n,i in [('invalid-caster-w4.depth',0),('desired-alpha-only-w1.rgba',4*(24*N+24)+3),
        ('desired-late-clamp-w4.rgba',4*(24*N+24)),('desired-perspective-w1.depth',4*(24*N+40))]:
        z=dict(new);z[n]=z[n][:i]+bytes([z[n][i]^1])+z[n][i+1:];deny(runtime,z,dl,0,'desired',old)
    deny(runtime,new,dl,0,'desired',None)
    need(rejected==19,'strict malformed observations')
    print('Parser-only: 21 exact analytic charts, 47/183 marker inventories; synthetic complete old and corrected buffers, six compile and thirteen raw negatives rejected. No native runtime claim.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--mode',choices=('old','corrected'));p.add_argument('--root',type=Path);p.add_argument('--prior',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
    if a.self_test:selftest()
    else:
        need(a.mode and a.root and a.out,'proof parameters');r=audit(a.root,a.mode,a.prior);a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print(r['classification'])
