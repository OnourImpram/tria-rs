#!/usr/bin/env python3
"""R60 draft archive-only classifier: no rendering, timing or driver-memory claim."""
import argparse, hashlib, json, re
from pathlib import Path

GOOD=33; BAD=40; W=64; H=64; LEN=94; BLACK=(0,0,0,255)
PREFIX='test gpu::r59_custom_pipeline_retention_tests::r60_actual_failed_custom_programs_do_not_accumulate ... '
ADAPTER=re.compile(r'R60_CUSTOM_ADAPTER mode=(\d+) tier=(WebGpuFull|WebGl2Downlevel) samples=1 (AdapterInfo \{ .+ \})')
VALID=re.compile(r'R60_CUSTOM_VALID mode=(\d+) phase=(seed|recover) index=(\d+) sources=(\d+) variants=(\d+) source_bytes=(\d+) rgba_exact=true positive=true fence=true')
PREFLIGHT=re.compile(r'R60_CUSTOM_PREFLIGHT mode=(\d+) phase=(before|after) prior=33 extent=true invalid_params=true cache_exact=true handles_exact=true')
REJECT=re.compile(r'R60_CUSTOM_REJECT mode=(\d+) index=(\d+) sources=(\d+) variants=(\d+) source_bytes=(\d+) prior=33 pending=(\d+) current_present=(true|false) backend_exact=true portable_valid=true healthy=true handles_exact=true')
CASE=re.compile(r'R60_CUSTOM_CASE mode=(\d+) classification=(confirmed_guarded_red|no_gap_observed) rejected=40 prior=33 recovery_full_exact=true all_old_handles_exact=true')
DONE=re.compile(r'R60_CUSTOM_DONE valid_pairs=132 rgba=264 diagnostics=80 red_modes=(\d+) complete=true')
FINAL='R60 custom shader rejected pipeline history must not accumulate'

def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def ideal(i):
    n=i+1; c=((n%5)/4,((n//5)%5)/4,((n//25)%5)/4,1.0)
    def quantize(x):
        y=12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055
        return int(max(0,min(y,1))*255+.5)
    return tuple(map(quantize,c))
def pixel(b,x,y):
    i=(y*W+x)*4;return tuple(b[i:i+4])
def diagnostic(i):
    return ("Validation Error\n\nCaused by:\n"
            f"  In Device::create_render_pipeline, label = 'R60 absent-fragment-{i:02}'\n"
            "    Error matching ShaderStages(FRAGMENT) shader requirements against the pipeline\n"
            "      Unable to find entry point 'fs_main'")
def verify(raw,log,exit_value,expect):
    t=log.read_text();markers=[];prefix=0
    for line in t.splitlines():
        if line.startswith(PREFIX+'R60_CUSTOM_ADAPTER '):
            line=line[len(PREFIX):];prefix+=1
        if line.startswith('R60_CUSTOM_'):markers.append(line)
        else:need('R60_CUSTOM_' not in line,'unknown marker framing')
    need(prefix in (0,1),'duplicate test prefix')
    it=iter(markers); inventory={}; adapters=[]; cases=[]
    red=expect=='red'
    def take(regex):
        line=next(it,'');m=regex.fullmatch(line)
        need(m is not None,'unexpected ordered marker '+line);return m
    def read(name):
        p=raw/name
        need(p.is_file() and not p.is_symlink() and name not in inventory,'exact regular raw '+name)
        b=p.read_bytes();inventory[name]={'bytes':len(b),'sha256':sha(b)};return b
    for mode,tier in enumerate(('WebGpuFull','WebGl2Downlevel')):
        m=take(ADAPTER);need((int(m[1]),m[2])==(mode,tier) and 'device_type: Cpu' in m[3] and 'backend: Vulkan' in m[3] and re.search(r'name: "[^"]*llvmpipe[^"]*"',m[3],re.I),'actual native software adapter');adapters.append(m[3])
        seed=[]; centers=[]; pending=[]
        def valid(phase,i,count):
            m=take(VALID);need((int(m[1]),m[2],*map(int,m.groups()[2:]))==(mode,phase,i,count,count,count*LEN),'exact ordered trustworthy cache row')
            a,b=[read(f'mode{mode}-{phase}-{i:02}-{route}.rgba') for route in ('subject','reference')]
            for img in (a,b):
                need(len(img)==W*H*4 and img[3::4]==bytes([255])*(W*H) and pixel(img,1,1)==BLACK,'complete opaque raw plus black control')
            p=pixel(a,32,32);w=ideal(i)
            need(a==b and p!=BLACK and all(abs(x-y)<=1 and (y not in (0,255) or x==y) for x,y in zip(p,w)),'actual same-backend exact reference plus independent analytic color')
            return a
        for i in range(GOOD):
            a=valid('seed',i,i+1);seed.append(a);centers.append(pixel(a,32,32))
        need(len(set(centers))==GOOD,'all actual authored seed colors different')
        m=take(PREFLIGHT);need((int(m[1]),m[2])==(mode,'before'),'preflight before, no committed or pending eviction')
        for i in range(BAD):
            m=take(REJECT);n=int(m[6]);current=m[7]=='true'
            need((int(m[1]),int(m[2]))==(mode,i),'exact ordered attempted backend rejection')
            need((int(m[3]),int(m[4]),int(m[5]))==(GOOD+n,GOOD+n,(GOOD+n)*LEN),'exact native source/variant count')
            if red:need(n==i+1 and current,'complete old rejected-history accumulation')
            else:need(n in (0,1) and current==(n==1),'at most current failed attempt, all older failed entries absent')
            b=read(f'mode{mode}-reject-{i:02}.txt')
            need(b.decode().rstrip()==diagnostic(i),'actual exact current missing-entry backend label/diagnostic')
            pending.append(n)
        m=take(PREFLIGHT);need((int(m[1]),m[2])==(mode,'after'),'preflight after, no committed or pending eviction')
        for i in range(GOOD):
            a=valid('recover',i,GOOD);need(a==seed[i],'complete immutable original recovery and reference bytes')
        m=take(CASE); classification='confirmed_guarded_red' if red else 'no_gap_observed'
        need((int(m[1]),m[2])==(mode,classification),'exact terminal case classification')
        cases.append({'mode':mode,'classification':classification,'priorVariants':GOOD,'rejected':BAD,'pending':pending,'allRecovered':True})
    need(adapters[0]==adapters[1],'same actual adapter across tiers')
    need(int(take(DONE)[1])==(2 if red else 0) and next(it,None) is None,'exact complete terminal')
    need(len(inventory)==344 and sum(n.endswith('.rgba') for n in inventory)==264 and sum(n.endswith('.txt') for n in inventory)==80 and {p.name for p in raw.iterdir()}==set(inventory),'exact actual raw inventory')
    if red:need(exit_value==101 and t.count(FINAL)==1 and t.count('test result: FAILED. 0 passed; 1 failed;')==1,'sole final old intended assertion')
    else:need(exit_value==0 and FINAL not in t and t.count('test result: ok. 1 passed; 0 failed;')==1,'actual corrected success')
    return {'verified':True,'expected':expect,'redModes':2 if red else 0,'rawFiles':344,'rgba':264,'diagnostics':80,'validPairs':132,'actualAdapters':adapters,'cases':cases,'raw':inventory,'logSha256':sha(log.read_bytes()),'exit':exit_value,'scope':'actual rejected-program history after validated attempts and still-live submitted cache, not driver memory or timing'}
def main():
    p=argparse.ArgumentParser()
    for n in ('raw','log','exit-file','out'):p.add_argument('--'+n,required=True,type=Path)
    p.add_argument('--expect',required=True,choices=['red','green']);a=p.parse_args()
    try:r=verify(a.raw,a.log,int(a.exit_file.read_text()),a.expect)
    except Exception as e:
        a.out.write_text(json.dumps({'verified':False,'error':str(e)},indent=2)+'\n');raise SystemExit(str(e))
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print('R60_CUSTOM_INDEPENDENT_PASS',r['validPairs'],r['rawFiles'],r['redModes'])
if __name__=='__main__':main()
