#!/usr/bin/env python3
"""Actual three native shared-Arc profiles, exact full frame and upload controls."""
import argparse,hashlib,json,runpy
from pathlib import Path
P=runpy.run_path(str(Path(__file__).with_name('verify-r70-baked-residency.py')))
need=P['need'];mark=P['mark'];exact=P['exact'];sha=P['sha'];N=P['N']
ROLES=('dark','seed-reference','mixed-reference','mixed-legacy','mixed-cold','mixed-warm','seed','mixed-after-seed','mixed-after-seed-warm')
def names():return {f'{m}-{r}.rgba' for m,_,_ in P['MODES'] for r in ROLES}
def half(b,right):
    return b''.join(b[y*384+int(right)*192:y*384+(int(right)+1)*192] for y in range(96))
def changed(a,b):return sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))
def verify(log,exit_code,root,phase):
    need(phase in ('old','corrected') and exit_code==0,'actual healthy shared-Arc selector')
    results=[l for l in log.splitlines() if l.startswith('test result:')]
    need(len(results)==1 and 'ok. 1 passed; 0 failed; 0 ignored; 0 measured;' in results[0],'exact selected native terminal')
    a=mark(log,'R70_SHARED_ADAPTER ');rows=mark(log,'R70_SHARED_ROW ');cases=mark(log,'R70_SHARED_CASE ')
    need((len(a),len(rows),len(cases))==(3,27,3),'complete actual profile rows')
    need(mark(log,'R70_SHARED_DONE ')==[f'phase={phase} modes=3 raw=27'],'exact shared terminal')
    expected=names();need(root.is_dir() and not root.is_symlink() and {x.name for x in root.iterdir()}==expected,'all27 whole raw paths')
    raw={}
    for n in sorted(expected):
        f=root/n;need(f.is_file() and not f.is_symlink(),'regular raw '+n);b=f.read_bytes()
        need(len(b)==N and b[:4]==bytes(4) and all(b[4*(48*96+x)+3]==255 for x in (24,72)),'complete raw and two opaque panels');raw[n]=b
    ri=0;out=[]
    for i,(mode,tier,samples) in enumerate(P['MODES']):
        t=mode=='tier1';seed_up=int(not t);promote=int(t or phase=='corrected')
        need(a[i].startswith(f'mode={mode} tier={tier} samples={samples} ') and 'llvmpipe' in a[i].lower() and 'backend: Vulkan' in a[i] and 'device_type: Cpu' in a[i],'actual software Vulkan adapter')
        d={r:raw[f'{mode}-{r}.rgba'] for r in ROLES};dark,seed,ref,legacy=(d[r] for r in ROLES[:4]);wanted=legacy if t else ref
        need(all(b[3::4]==dark[3::4] for b in d.values()),'complete alpha exact')
        need(half(dark,False)==half(seed,False) and half(dark,True)==half(legacy,True),'independent unlit opposite panel exact')
        need(half(ref,False)==half(legacy,False) and half(ref,True)==half(seed,True),'whole independent ordinary/baked references compose exact')
        left=changed(half(dark,False),half(legacy,False));right=changed(half(dark,True),half(seed,True));need(left==right==576,'nonvacuous exact projected panel coverage')
        need(all(d[r]==wanted for r in ('mixed-cold','mixed-warm','mixed-after-seed','mixed-after-seed-warm')),'all mixed cold/warm/promoted/fallback images exact')
        need(d['seed']==(dark if t else seed),'baked-only preseed image exact')
        expected_stats=((1,0,0,1),(0,1,1,2),(0,1,2,2),(0,0,2,2),(1,1,1,2),(0,0,1,2),(1,seed_up,seed_up,1 if t else 2),(0,promote,1,2),(0,0,1,2))
        for role,(mesh,texture,resident,draws) in zip(ROLES,expected_stats):
            exact(rows[ri],dict(mode=mode,role=role,mesh=mesh,texture=texture,resident=resident,draws=draws));ri+=1
        exact(cases[i],dict(mode=mode,phase=phase,same_arc='true',complete='true'))
        out.append(dict(mode=mode,positiveLeftPixels=left,positiveRightPixels=right,coldMixedUploads=1,seedUploads=seed_up,ordinaryAfterSeedUploads=promote,warmUploads=0,wholeBuffersExact=True))
    need(ri==27,'all shared raw rows');return dict(verified=True,phase=phase,rawCount=27,rows=out,adapters=a,raw={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(raw.items())})
def main():
    p=argparse.ArgumentParser();p.add_argument('--phase',required=True,choices=('old','corrected'));p.add_argument('--log',required=True,type=Path);p.add_argument('--exit-code',required=True,type=int);p.add_argument('--raw',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();need(not a.out.exists(),'fresh actual guard receipt');r=verify(a.log.read_text(),a.exit_code,a.raw,a.phase);a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print('R70_SHARED_INDEPENDENT_PASS',a.phase,27)
if __name__=='__main__':main()
