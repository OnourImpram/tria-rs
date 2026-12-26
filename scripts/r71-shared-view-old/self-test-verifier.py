#!/usr/bin/env python3
"""Invented parser cases only; never actual native evidence."""
import runpy
from pathlib import Path
V=runpy.run_path(str(Path(__file__).resolve().with_name('verify-r71-shared-views.py')))
N=96*96*4
def panel(colors):
    a=bytearray(N)
    for (cx,cy),rgb in zip(((24,24),(72,24),(24,72),(72,72)),colors):
        for y in range(cy-10,cy+10):
            for x in range(cx-10,cx+10):
                i=(y*96+x)*4;a[i:i+4]=bytes((*rgb,255))
    return bytes(a)
red=(170,0,0);green=(0,105,0);mix=(140,65,0)
a=panel((red,green,mix,red));b=panel((red,green,mix,(80,20,0)));m=panel((red,green,mix,(40,20,0)));plain=panel(((10,20,30),)*4);ret=panel((green,red,mix,green));dark=panel(((0,0,0),)*4);lod=panel(((100,80,0),)*4);imp=panel(((70,40,0),)*4)
def make(old):
    log=[];raw={}
    for mode,tier,samples in V['MODES']:
        t=mode=='tier1';baked=dark if t else lod
        log.append(f'R71_SHARED_VIEW_ADAPTER mode={mode} tier={tier} samples={samples} AdapterInfo {{ name: "llvmpipe", backend: Vulkan, device_type: Cpu }}')
        vals=(plain,a,b,m,ret,a,a,a,b,m,ret,ret,plain,dark,lod,imp,a,baked,imp,baked,a,dark)
        for role,data,stats in zip(V['ROLES'],vals,V['stats'](old,t)):
            raw[f'{mode}-{role}.rgba']=data
            row=' '.join(f'{k}={v}' for k,v in zip(('mesh','uploads','resident','unique','mip1','mip7','instances','draws'),stats));log.append(f'R71_SHARED_VIEW_ROW mode={mode} role={role} {row}')
        log.append(f'R71_SHARED_VIEW_CASE mode={mode} old={3 if old else 0} shared_backing_exact=true sampler_outputs_distinct=true representative_retired=true baked_promotion_exact=true')
    log.append(f'R71_SHARED_VIEW_DONE modes=3 rows=66 old={9 if old else 0}')
    if old:log.append(V['FAIL'])
    log.append('test result: '+('FAILED. 0 passed; 1 failed;' if old else 'ok. 1 passed; 0 failed;')+' 0 ignored; 0 measured;')
    return '\n'.join(log),raw
old,raw=make(True);new,raw2=make(False)
assert V['verify'](old,101,raw,'old')['oldRed']==9
assert V['verify'](new,0,raw2,'corrected')['oldRed']==0 and raw==raw2
neg=0
def bad(f):
    global neg
    try:f()
    except AssertionError:neg+=1
    else:raise AssertionError('negative passed')
bad(lambda:V['verify'](old,0,raw,'old'))
bad(lambda:V['verify'](old.replace('backend: Vulkan','backend: Gl',1),101,raw,'old'))
bad(lambda:V['verify'](old.replace('role=shared-cold mesh=1 uploads=3','role=shared-cold mesh=1 uploads=0',1),101,raw,'old'))
bad(lambda:V['verify'](new.replace('representative_retired=true','representative_retired=false',1),0,raw2,'corrected'))
bad(lambda:V['verify'](old,101,{**raw,'full1-shared-cold.rgba':plain},'old'))
bad(lambda:V['verify'](old,101,{**raw,'full4-baked-promoted.rgba':dark},'old'))
bad(lambda:V['verify'](new,0,{**raw2,'tier1-baked-active.rgba':lod},'corrected'))
bad(lambda:V['verify'](old.replace('modes=3 rows=66 old=9','modes=3 rows=66 old=0'),101,raw,'old'))
assert neg==8
print('R71_SHARED_VIEW_SYNTHETIC_PASS positives=2 negatives=8; invented evidence only')
