#!/usr/bin/env python3
"""Strict native R73 complete same-backend authored/references/coverage proof."""
import argparse,hashlib,json,math,re
from pathlib import Path
SIZE=64;SUB=32*32;N=SIZE*SIZE*4;CLEAR=bytes((0,0,0,255));CYAN=bytes((0,255,255,255))
MODES=(('full1','WebGpuFull',1),('full4','WebGpuFull',4),('tier1','WebGl2Downlevel',1))
ARMS=('subject-cold','subject-warm','legacy-ref','wanted-ref','coverage')
# Independent case inventory, not parsed from the Rust fixture.
# name, back, hand, basis, mapped, scale, double_sided, perspective, lit, selected
CASES=(
 ('front-positive',False,1,'authored',True,1,True,False,False,False),
 ('back-positive',True,1,'authored',True,1,True,False,False,False),
 ('front-negative',False,-1,'authored',True,1,True,False,False,False),
 ('back-negative',True,-1,'authored',True,1,True,False,False,False),
 ('front-derivative',False,1,'derivative',True,1,True,False,False,False),
 ('back-derivative',True,1,'derivative',True,1,True,False,False,False),
 ('front-single',False,1,'authored',True,1,False,False,False,False),
 ('back-single',True,1,'authored',True,1,False,False,False,False),
 ('front-no-map',False,1,'authored',False,1,True,False,False,False),
 ('back-no-map',True,1,'authored',False,1,True,False,False,False),
 ('front-zero-scale',False,1,'authored',True,0,True,False,False,False),
 ('back-zero-scale',True,1,'authored',True,0,True,False,False,False),
 ('front-contracted',False,1,'contracted',True,1,True,False,False,False),
 ('back-contracted',True,1,'contracted',True,1,True,False,False,False),
 ('back-reflected-legacy',True,1,'reflected',True,1,True,False,False,False),
 ('front-perspective',False,1,'authored',True,1,True,True,False,False),
 ('back-perspective',True,1,'authored',True,1,True,True,False,False),
 ('front-standard-light',False,1,'authored',True,1,True,False,True,False),
 ('back-standard-light',True,1,'authored',True,1,True,False,True,False),
 ('back-selected-legacy',True,1,'authored',True,1,True,False,False,True),
)
FAIL='R73 GPU authored tangent back-face X orientation differs from independent reference'
def need(ok,msg):
 if not ok:raise AssertionError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def row(b):return dict(bytes=len(b),sha256=sha(b))
def dump(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def target(c):return c[1] and not c[9] and c[4] and c[5]!=0 and c[6] and c[3] in ('authored','contracted')
def visible(c):return c[6] or not c[1]
def reference_normals(c):
 side=-1 if c[1] else 1
 if not c[4] or not c[5]:return (0.,0.,float(side)),(0.,0.,float(side))
 y=105/255;length=math.sqrt(2+y*y);x=1/length;y/=length;z=x*side
 if c[3]=='derivative':old=(x,y,z)
 elif c[3]=='reflected':old=(-x,y*c[2]*side,z)
 else:old=(x,y*c[2]*side,z)
 return old,((-old[0],old[1],old[2]) if target(c) else old)
def expected_codes(c,n):
 side=-1 if c[1] else 1
 if c[8]:
    x=max(0,min(1,n[0]*side));d=255*(12.92*x if x<=0.0031308 else 1.055*x**(1/2.4)-.055)
    return d,0.,0.,255.
 return (n[0]*side+1)*127.5,(n[1]+1)*127.5,(n[2]*side+1)*127.5,255.
def analytic_pixel(c,n,p,x,y):
 for actual,code in zip(p,expected_codes(c,n)):
    # Exact half-code only may be either tie rounding neighbor. Full
    # subject/reference comparison never uses a tolerance.
    need(actual in (127,128) if code==127.5 else actual==math.floor(code+.5),f'{c[0]} analytic ref pixel {x},{y}')
def reference(c,n,b):
 need(len(b)==N,'complete reference RGBA')
 outline=0
 for y in range(SIZE):
    for x in range(SIZE):
        p=b[(y*SIZE+x)*4:(y*SIZE+x)*4+4]
        if c[9]:
            if 24<=x<40 and 24<=y<40:analytic_pixel(c,n,p,x,y)
            if x<8 or x>=56 or y<8 or y>=56:need(p==CLEAR,'selected far clear')
            outline+=int(p[0]>200 and p[1]<50 and p[2]>200)
        elif visible(c) and 16<=x<48 and 16<=y<48:analytic_pixel(c,n,p,x,y)
        else:need(p==CLEAR,'complete clear outside analytic subject panel')
 need((outline>0)==c[9],'real selected outline witness')
 return outline
def coverage(c,b):
 need(len(b)==N,'complete coverage RGBA')
 want=b''.join(CYAN if visible(c) and 16<=x<48 and 16<=y<48 else CLEAR for y in range(SIZE) for x in range(SIZE))
 need(b==want,'literal full geometry coverage '+c[0]);return SUB if visible(c) else 0
def diff(a,b):return sum(a[i:i+4]!=b[i:i+4] for i in range(0,N,4))
def names():return {f'{m}-{c[0]}-{a}.rgba' for m,_,_ in MODES for c in CASES for a in ARMS}
def read(root):
 need(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}==names(),'exact raw inventory')
 results={}
 for p in sorted(root.iterdir()):
    need(p.is_file() and not p.is_symlink(),'exact regular raw')
    b=p.read_bytes();need(len(b)==N,'complete 64x64 RGBA')
    results[p.name]=b
 return results
def marks(log,p):
 out=[]
 for ln in log.splitlines():
    if p in ln:
        need(ln.count(p)==1,'exact marker framing');out.append(ln.split(p,1)[1].strip())
 return out
def fields(s):
 r={}
 for x in s.split():
    k,sep,v=x.partition('=');need(bool(k and sep and v and k not in r),'strict marker fields')
    r[k]=v
 return r
def verify(log,exit_code,raw,phase):
 need(phase in ('old','corrected'),'phase');old=phase=='old'
 need(exit_code==(101 if old else 0),'exact actual selected exit')
 terms=[l for l in log.splitlines() if l.startswith('test result:')]
 need(len(terms)==1 and terms[0].startswith('test result: '+('FAILED. 0 passed; 1 failed;' if old else 'ok. 1 passed; 0 failed;')) and '0 ignored; 0 measured; 0 filtered out;' in terms[0],'actual selected single terminal')
 need(log.count(FAIL)==int(old),'only intended assertion if old')
 if old:need(re.search(r'left: 15\s+right: 0',log) is not None,'exact old15 terminal assertion')
 adapters=marks(log,'R73_GPU_TANGENT_ADAPTER ');rows=marks(log,'R73_GPU_TANGENT_ROW ');mode_terms=marks(log,'R73_GPU_TANGENT_MODE ');done=marks(log,'R73_GPU_TANGENT_DONE ')
 need(len(adapters)==len(mode_terms)==3 and len(rows)==60 and done==[f'profiles=3 rows=60 unresolved={15 if old else 0} raw=300'],'all actual modes/rows/terminal')
 need(set(raw)==names() and all(len(b)==N for b in raw.values()),'exact complete whole raw inventory')
 targets=[];out=[];i=0
 for k,(mode,tier,samples) in enumerate(MODES):
    a=adapters[k];need(a.startswith(f'scope={mode} tier={tier} samples={samples} ') and 'llvmpipe' in a.lower() and 'backend: Vulkan' in a and 'device_type: Cpu' in a,'actual genuine software Vulkan')
    need(mode_terms[k]==f'scope={mode} rows=20 red={5 if old else 0} raw=100','each actual mode expected terminal')
    for c in CASES:
        n=c[0];b={arm:raw[f'{mode}-{n}-{arm}.rgba'] for arm in ARMS}
        legacy,wanted=reference_normals(c)
        a0=reference(c,legacy,b['legacy-ref']);a1=reference(c,wanted,b['wanted-ref']);need(a0==a1,'same selected outline witnesses')
        count=coverage(c,b['coverage']);gap=diff(b['legacy-ref'],b['wanted-ref']);red=int(old and target(c));wanted_diff=diff(b['subject-cold'],b['wanted-ref'])
        need(gap==(SUB if target(c) else 0) and wanted_diff==(SUB if red else 0),'exact nonvacuous reference separation and wanted mismatch '+n)
        need(b['subject-cold']==b['subject-warm']==b['legacy-ref' if red else 'wanted-ref'],'same-device complete exact endpoints and warm '+n)
        actual=fields(rows[i]);i+=1
        need(re.fullmatch(r'[1-9][0-9]*',actual.get('cold_mesh','')) is not None,'actual cold mesh upload')
        expected=dict(scope=mode,case=n,target=int(target(c)),gap=gap,actual_diff=wanted_diff,covered=count,outline=a0,cold_mesh=actual['cold_mesh'],warm_mesh=0,warm_texture=0,instances=1,triangles=2,draws=1,shadow=0,warm_exact='true',reference_exact='true',analytic='true')
        need(actual=={k:str(v) for k,v in expected.items()},'actual strict row '+n)
        if red:targets.extend(f'{mode}-{n}-{arm}.rgba' for arm in ('subject-cold','subject-warm'))
        out.append(dict(mode=mode,case=n,target=target(c),red=red,covered=count,outline=a0,legacyNormal=legacy,wantedNormal=wanted,actualDiff=wanted_diff,wholeBuffers={arm:row(x) for arm,x in b.items()}))
 need(i==60 and len(targets)==(30 if old else 0),'complete intended old/controls inventory')
 return dict(verified=True,phase=phase,oldRed=15 if old else 0,rawCount=300,rawBytes=300*N,actualAdapterMarkers=adapters,exactOldTargetPaths=sorted(targets),rows=out,raw={n:row(b) for n,b in sorted(raw.items())},qualification='Actual native same-backend ordinary authored tangent/normal-map RGBA and geometry coverage, no depth readback, physical GPU, cross-engine pixel or speed claim.')
def compare_prior(oldraw,oldr,newraw,newr):
 need(oldr['verified'] is True and oldr['phase']=='old' and oldr['raw']=={n:row(b) for n,b in sorted(oldraw.items())},'immutable actually admitted old receipt')
 expected=set(oldr['exactOldTargetPaths']);actual={n for n in newraw if newraw[n]!=oldraw[n]}
 need(set(oldraw)==set(newraw) and expected==actual and len(actual)==30,'only intended exact subjects change')
 for n in actual:
    ref=n.rsplit('-subject-',1)[0]+'-wanted-ref.rgba';oldref=n.rsplit('-subject-',1)[0]+'-legacy-ref.rgba'
    need(newraw[n]==oldraw[ref]==newraw[ref] and oldraw[n]==oldraw[oldref] and diff(oldraw[n],newraw[n])==SUB,'literal corrected to independent old desired reference '+n)
 return dict(exactOnlyExpectedChanges=True,changedRawCount=30,unchangedRawCount=270,changedRawPaths=sorted(actual))
def main():
 p=argparse.ArgumentParser();p.add_argument('--phase',choices=['old','corrected'],required=True);p.add_argument('--log',type=Path,required=True);p.add_argument('--exit-code',type=int,required=True);p.add_argument('--raw',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--prior-raw',type=Path);p.add_argument('--prior-receipt',type=Path);a=p.parse_args();need(not a.out.exists(),'fresh receipt')
 raw=read(a.raw);r=verify(a.log.read_text(),a.exit_code,raw,a.phase)
 if a.phase=='corrected':
    need(a.prior_raw and a.prior_receipt,'immutable admitted old required')
    rb=a.prior_receipt.read_bytes();r.update(compare_prior(read(a.prior_raw),json.loads(rb),raw,r));r['priorReceiptSha256']=sha(rb)
 else:need(not a.prior_raw and not a.prior_receipt,'old only')
 a.out.write_bytes(dump(r));print('R73_GPU_TANGENT_INDEPENDENT_PASS',a.phase,r['oldRed'],r['rawCount'])
if __name__=='__main__':main()
