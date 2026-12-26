#!/usr/bin/env python3
"""Strict actual decoded one-level shared backing, whole pixels and R70 boundary."""
import argparse,hashlib,json
from pathlib import Path
MODES=(('full1','WebGpuFull',1),('full4','WebGpuFull',4),('tier1','WebGl2Downlevel',1))
ROLES=('plain-reference','reference','srgb-reference','mip-reference','retired-representative-reference','shared-cold','shared-warm','separate-allocation','srgb-separate','mip-policy-separate','after-representative-drop','after-clear','all-views-retired','baked-dark-reference','baked-lod-reference','baked-implicit-reference','baked-ordinary-view','baked-active','baked-promoted','baked-after-ordinary','baked-ordinary-warm','baked-retired')
N=96*96*4;FAIL='R71 immutable decoded one-level sampling views have separate native storage allocations'
def need(ok,why):
    if not ok:raise AssertionError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def mark(log,prefix):
    r=[]
    for l in log.splitlines():
        if prefix in l:need(l.count(prefix)==1,'strict marker framing');r.append(l.split(prefix,1)[1].strip())
    return r
def exact(s,expected):
    d={}
    for v in s.split():
        k,sep,x=v.partition('=');need(k and sep and x and k not in d,'exact fields');d[k]=x
    need(d=={k:str(v) for k,v in expected.items()},'actual row '+s)
def names():return {f'{m}-{r}.rgba' for m,_,_ in MODES for r in ROLES}
def read(root):
    n=names();need(len(n)==66 and root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}==n,'all66 actual complete raw paths');r={}
    for s in sorted(n):
        p=root/s;need(p.is_file() and not p.is_symlink(),'regular raw');b=p.read_bytes();need(len(b)==N and b[:4]==bytes(4),'complete raw and clear');r[s]=b
    return r
def pixel(b,x,y):i=(y*96+x)*4;return b[i:i+4]
def diff(a,b):return sum(a[i:i+4]!=b[i:i+4] for i in range(0,N,4))
def stats(old,tier1):
    n=3 if old else 1;t=int(not tier1);u=int(old)
    # mesh uploads, actual texture uploads, logical resident views, unique
    # genuine descriptors, logical resident mip1/mip7, instances, color draws.
    return ((1,0,0,0,0,0,4,1),(0,3,3,3,3,0,4,3),(0,1,4,4,4,0,4,4),(0,1,5,5,4,1,4,4),(0,0,5,5,4,1,4,3),
            (1,n,3,n,3,0,4,3),(0,0,3,n,3,0,4,3),(0,1,4,n+1,4,0,4,4),(0,1,5,n+2,5,0,4,4),(0,1,6,n+3,5,1,4,4),(0,u,3,n,3,0,4,3),(1,n,3,n,3,0,4,3),(0,0,0,0,0,0,4,1),
            (1,0,0,0,0,0,1,1),(0,1,1,1,1,0,1,1),(0,1,2,2,1,1,1,1),(1,1,1,1,1,0,4,1),(0,t,1+t,1+t,1+t,0,1,1),(0,1,2,2,1,1,1,1),(0,0,2,2,1,1,1,1),(0,0,2,2,1,1,4,1),(0,0,0,0,0,0,1,1))
def verify(log,exit_code,raw,phase):
    old=phase=='old';need(exit_code==(101 if old else 0),'exact selected exit code');term=[x for x in log.splitlines() if x.startswith('test result:')];need(len(term)==1 and ('FAILED. 0 passed; 1 failed;' if old else 'ok. 1 passed; 0 failed;') in term[0] and '0 ignored; 0 measured;' in term[0],'exact native selected terminal');need(log.count(FAIL)==int(old),'only intended terminal failure')
    adapters=mark(log,'R71_SHARED_VIEW_ADAPTER ');rows=mark(log,'R71_SHARED_VIEW_ROW ');cases=mark(log,'R71_SHARED_VIEW_CASE ');need((len(adapters),len(rows),len(cases))==(3,66,3),'exact all native rows');need(mark(log,'R71_SHARED_VIEW_DONE ')==[f'modes=3 rows=66 old={9 if old else 0}'],'exact actual old/healthy target total');j=0;out=[]
    for i,(m,tier,samples) in enumerate(MODES):
        t=m=='tier1';need(adapters[i].startswith(f'mode={m} tier={tier} samples={samples} ') and 'llvmpipe' in adapters[i].lower() and 'backend: Vulkan' in adapters[i] and 'device_type: Cpu' in adapters[i],'actual software Vulkan adapter');d={r:raw[f'{m}-{r}.rgba'] for r in ROLES}
        a=d['reference'];red,green,blend,repeat=(pixel(a,x,y) for x,y in ((24,24),(72,24),(24,72),(72,72)));need(red[0]>0 and red[1:]==bytes((0,0,255)) and green[0]==0 and green[1]>0 and green[2:]==bytes((0,255)) and blend[0]>blend[1]>0 and blend[2:]==bytes((0,255)) and repeat==red,'nonvacuous same-backing distinct sampler reference')
        need(all(d[r]==a for r in ('shared-cold','shared-warm','separate-allocation')),'all whole shared/copy renders exact independent separate backing');need(d['srgb-separate']==d['srgb-reference'] and pixel(d['srgb-reference'],72,72)!=blend,'distinct color-space control and exact reference');need(d['mip-policy-separate']==d['mip-reference'],'ordinary generated mip policy exact reference');need(d['after-representative-drop']==d['after-clear']==d['retired-representative-reference'],'surviving aliases and clear exact independent reference');need(d['plain-reference']==d['all-views-retired'],'whole retirement output exact');need(all(d[r][3::4]==a[3::4] for r in ROLES[:13]),'all four-panel alpha exact')
        dark,lod,imp=(d[r] for r in ('baked-dark-reference','baked-lod-reference','baked-implicit-reference'));need(diff(dark,lod)>100,'nonvacuous baked lighting reference');need(d['baked-active']==d['baked-after-ordinary']==(dark if t else lod),'baked scope exact active/legacy and no demotion');need(d['baked-promoted']==imp,'ordinary promotion exact independently authored');need(d['baked-ordinary-view']==d['baked-ordinary-warm'] and d['baked-retired']==dark,'retained ordinary view and baked retirement exact');need(all(d[r][3::4]==dark[3::4] for r in ('baked-lod-reference','baked-implicit-reference','baked-active','baked-promoted','baked-after-ordinary','baked-retired')),'baked alpha exact')
        for role,(mesh,up,res,unique,m1,m7,inst,draws) in zip(ROLES,stats(old,t)):
            exact(rows[j],dict(mode=m,role=role,mesh=mesh,uploads=up,resident=res,unique=unique,mip1=m1,mip7=m7,instances=inst,draws=draws));j+=1
        exact(cases[i],dict(mode=m,old=3 if old else 0,shared_backing_exact='true',sampler_outputs_distinct='true',representative_retired='true',baked_promotion_exact='true'));out.append(dict(mode=m,oldTargets=3 if old else 0,logicalViewCount=3,actualSharedUniqueDescriptors=3 if old else 1,coldUploads=3 if old else 1,newAliasUploads=1 if old else 0,sourceIdentityPositive=True,samplerDistinct=True,retirementAndBakedExact=True))
    need(j==66,'complete actual rows');return dict(verified=True,phase=phase,oldRed=9 if old else 0,rawCount=66,rows=out,adapters=adapters,logicalSharedSourceBaseBytes=16384,raw={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(raw.items())},qualification='Actual native software Vulkan descriptor identity and logical upload counts; no physical VRAM, performance, or cross-backend claim.')
def main():
    p=argparse.ArgumentParser();p.add_argument('--phase',required=True,choices=('old','corrected'));p.add_argument('--log',required=True,type=Path);p.add_argument('--exit-code',required=True,type=int);p.add_argument('--raw',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--prior-raw',type=Path);p.add_argument('--prior-receipt',type=Path);a=p.parse_args();need(not a.out.exists(),'fresh exact receipt');raw=read(a.raw);r=verify(a.log.read_text(),a.exit_code,raw,a.phase)
    if a.phase=='corrected':
        need(a.prior_raw and a.prior_receipt,'literal admitted prior old original');old=read(a.prior_raw);receipt=json.loads(a.prior_receipt.read_bytes());need(receipt['verified'] is True and receipt['phase']=='old' and receipt['oldRed']==9 and receipt['raw']=={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(old.items())},'exact admitted old map');need(raw==old,'all66 complete prior/current raw exact');r['priorReceiptSha256']=sha(a.prior_receipt.read_bytes());r['all66PriorExact']=True
    else:need(not a.prior_raw and not a.prior_receipt,'old actual only')
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print('R71_SHARED_VIEW_INDEPENDENT_PASS',a.phase,r['oldRed'],66)
if __name__=='__main__':main()
