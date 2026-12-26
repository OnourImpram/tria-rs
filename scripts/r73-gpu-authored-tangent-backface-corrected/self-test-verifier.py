"""Synthetic parser contract only; no actual native or GPU work."""
import math,runpy
from pathlib import Path
V=runpy.run_path(str(Path(__file__).with_name('verify-r73-gpu-authored-tangent-backface.py')))
M=V['MODES'];C=V['CASES'];A=V['ARMS'];S=V['SIZE'];N=V['SUB'];CLEAR=V['CLEAR'];CYAN=V['CYAN']
def literal(c,n):
 p=bytes(math.floor(x+.5) for x in V['expected_codes'](c,n))
 return b''.join(bytes((255,0,255,255)) if c[9] and ((14<=x<16 and 16<=y<48) or (48<=x<50 and 16<=y<48)) else p if V['visible'](c) and 16<=x<48 and 16<=y<48 else CLEAR for y in range(S) for x in range(S))
def fixture(old):
 raw={};logs=[]
 for mode,tier,samples in M:
    logs.append(f'R73_GPU_TANGENT_ADAPTER scope={mode} tier={tier} samples={samples} AdapterInfo {{ name: "llvmpipe synthetic", device_type: Cpu, backend: Vulkan }}')
    for c in C:
        legacy,wanted=V['reference_normals'](c);a=literal(c,legacy);b=literal(c,wanted);red=old and V['target'](c)
        subject=a if red else b
        cov=b''.join(CYAN if V['visible'](c) and 16<=x<48 and 16<=y<48 else CLEAR for y in range(S) for x in range(S))
        for arm,r in zip(A,(subject,subject,a,b,cov)):raw[f'{mode}-{c[0]}-{arm}.rgba']=r
        outline=V['reference'](c,legacy,a)
        logs.append(f'R73_GPU_TANGENT_ROW scope={mode} case={c[0]} target={int(V["target"](c))} gap={N if V["target"](c) else 0} actual_diff={N if red else 0} covered={N if V["visible"](c) else 0} outline={outline} cold_mesh=1 warm_mesh=0 warm_texture=0 instances=1 triangles=2 draws=1 shadow=0 warm_exact=true reference_exact=true analytic=true')
    logs.append(f'R73_GPU_TANGENT_MODE scope={mode} rows=20 red={5 if old else 0} raw=100')
 logs.append(f'R73_GPU_TANGENT_DONE profiles=3 rows=60 unresolved={15 if old else 0} raw=300')
 if old:logs.extend((V['FAIL'],'left: 15','right: 0'))
 logs.append('test result: '+('FAILED. 0 passed; 1 failed;' if old else 'ok. 1 passed; 0 failed;')+' 0 ignored; 0 measured; 0 filtered out; finished in 1s')
 return '\n'.join(logs)+'\n',raw,101 if old else 0
log,old,rc=fixture(True);l2,new,r2=fixture(False)
r=V['verify'](log,rc,old,'old');n=V['verify'](l2,r2,new,'corrected');assert V['compare_prior'](old,r,new,n)['changedRawCount']==30
def reject(f):
 try:f();raise RuntimeError('negative accepted')
 except AssertionError:pass
for bad in (log.replace('left: 15','left: 14'),log.replace('backend: Vulkan','backend: Gl',1),log.replace('warm_mesh=0','warm_mesh=1',1),log.replace('rows=60 unresolved=15','rows=59 unresolved=15',1),log.replace('outline=128','outline=0',1)):
 assert bad!=log;reject(lambda:V['verify'](bad,rc,old,'old'))
for name,mutation in [
 ('full1-back-positive-subject-cold',lambda b:bytes([b[0]^1])+b[1:]),
 ('full1-front-positive-coverage',lambda b:b[:-4]),
 ('full4-back-negative-legacy-ref',lambda b:b'\0'*len(b)),
 ('tier1-back-selected-legacy-legacy-ref',lambda b:bytes([1])+b[1:]),
]:
 x=dict(old);k=name+'.rgba';x[k]=mutation(x[k]);reject(lambda:V['verify'](log,rc,x,'old'))
x=dict(old);x.pop('full1-back-positive-coverage.rgba');reject(lambda:V['verify'](log,rc,x,'old'))
x=dict(new);x['full1-front-positive-subject-cold.rgba']=bytes([1])+x['full1-front-positive-subject-cold.rgba'][1:];reject(lambda:V['compare_prior'](old,r,x,n))
print('R73_GPU_TANGENT_SYNTHETIC_PASS positives=2 prior_pairs=1 negatives=11; invented evidence only')
