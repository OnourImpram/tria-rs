#!/usr/bin/env python3
"""Invented parser controls only; no native evidence."""
import runpy
from pathlib import Path
V=runpy.run_path(str(Path(__file__).with_name('verify-r72-mask-alpha-order.py')))
blank,visible=V['pixels']()
def marker(prefix,d):return prefix+' '+' '.join(f'{k}={v}' for k,v in d.items())
def make(scope,phase):
    old=scope=='gpu' and phase=='old';modes=V['scopes'](scope);log=[];raw={}
    for i,m in enumerate(modes):
        if scope=='gpu':
            _,tier,samples=V['MODES'][i];log.append(f'R72_MASK_ADAPTER scope={m} tier={tier} samples={samples} AdapterInfo {{ name: "llvmpipe", backend: Vulkan, device_type: Cpu }}')
        raw[f'{m}-blank.rgba']=blank;log.append(marker('R72_MASK_ROW',dict(scope=m,case='blank',role='blank',cutoff='none',covered=0,**V['expected_stats'](m,'blank','blank'))))
        for c in V['CASES']:
            name,t,a,v,can,legacy,target=c
            for j,role in enumerate(V['ROLES']):
                show=V['is_visible'](name,role,old);raw[f'{m}-{name}-{role}.rgba']=visible if show else blank
                log.append(marker('R72_MASK_ROW',dict(scope=m,case=name,role=role,cutoff=V['tag'](can+(-1,0,1)[j%3]),covered=V['COVERED'] if show else 0,**V['expected_stats'](m,name,role))))
            log.append(marker('R72_MASK_CASE',dict(scope=m,case=name,**V['arithmetic'](c),red=int(old and target!='control'),uniform_proof='true',analytic_visible='true',varying_source='true')))
    log.append(f'R72_MASK_DONE scope={scope} profiles={len(modes)} cases={5*len(modes)} raw={31*len(modes)} red={6 if old else 0}')
    if old:log.extend([V['FAIL'],'  left: 6',' right: 0'])
    log.append('test result: '+('FAILED. 0 passed; 1 failed;' if old else 'ok. 1 passed; 0 failed;')+' 0 ignored; 0 measured;')
    return '\n'.join(log),raw
old,raw=make('gpu','old');new,raw2=make('gpu','corrected');cpu,cpu_raw=make('cpu','old');cpu2,cpu_raw2=make('cpu','corrected')
O=V['verify'](old,101,raw,'gpu','old');R=V['verify'](new,0,raw2,'gpu','corrected');C=V['verify'](cpu,0,cpu_raw,'cpu','old');C2=V['verify'](cpu2,0,cpu_raw2,'cpu','corrected')
assert V['prior_compare'](raw,O,raw2,R)['changedRawCount']==6 and V['prior_compare'](cpu_raw,C,cpu_raw2,C2)['changedRawCount']==0
neg=[]
def bad(name,f):
    try:f()
    except AssertionError:neg.append(name)
    else:raise AssertionError('negative accepted '+name)
bad('wrong-exit',lambda:V['verify'](old,0,raw,'gpu','old'))
bad('mask-error-hidden',lambda:V['verify'](old,101,{**raw,'full1-down-vary-equal.rgba':visible},'gpu','old'))
bad('partial-image',lambda:V['verify'](old,101,{**raw,'full4-neutral-ref-equal.rgba':b'\x01'+visible[1:]},'gpu','old'))
bad('wrong-cutoff',lambda:V['verify'](old.replace('cutoff=3a2ec340','cutoff=3a2ec341',1),101,raw,'gpu','old'))
bad('false-uniform-proof',lambda:V['verify'](old.replace('uniform_proof=true','uniform_proof=false',1),101,raw,'gpu','old'))
bad('wrong-upload',lambda:V['verify'](old.replace('mesh=1 uploads=1','mesh=1 uploads=0',1),101,raw,'gpu','old'))
bad('wrong-adapter',lambda:V['verify'](old.replace('backend: Vulkan','backend: Gl',1),101,raw,'gpu','old'))
bad('wrong-terminal',lambda:V['verify'](old.replace('raw=93 red=6','raw=93 red=5'),101,raw,'gpu','old'))
bad('unrelated-prior-drift',lambda:V['prior_compare'](raw,O,{**raw2,'full1-neutral-vary-above.rgba':visible},R))
bad('unadmitted-old-map',lambda:V['prior_compare'](raw,{**O,'verified':False},raw2,R))
assert len(neg)==10
print('R72_MASK_SYNTHETIC_PASS positives=4 prior_pairs=2 negatives=10; invented evidence only')
