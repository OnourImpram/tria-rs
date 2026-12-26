#!/usr/bin/env python3
"""R59 archive-only strict shader retention oracle. No render/timing/VRAM claim."""
import argparse, hashlib, json, math, re
from pathlib import Path

SMALL=(64,64); GRID=(160,100); BLACK=(0,0,0,255); CHURN=80; LIMIT=32
STAGES=[f'churn-{i:02}' for i in range(CHURN)]+['warm-meta','warm-recent','initial-reopen','grid40','empty','after-empty-reopen','states4','after-invalid','after-clear']
PREFIX='test gpu::r59_custom_pipeline_retention_tests::r59_actual_custom_pipeline_inactive_history_is_bounded ... '
ROW=re.compile(r'R59_SHADER_ROW mode=(\d+) case=([\w-]+) width=(\d+) height=(\d+) draws=(\d+) triangles=(\d+) active=(\d+) sources=(\d+) variants=(\d+) source_bytes=(\d+) reference_variants=(\d+) probes=(\d+) fence=true full_exact=true')
ADAPTER=re.compile(r'R59_SHADER_ADAPTER mode=(\d+) tier=(\w+) samples=1 (AdapterInfo \{ .+ \})')
WARM=re.compile(r'R59_SHADER_WARM mode=(\d+) metadata_same_handle=true recent_same_handle=true initial_before=(true|false) initial_full_exact=true')
ACTIVE=re.compile(r'R59_SHADER_ACTIVE mode=(\d+) grid=40 active_all_present=true empty_initial_before_reopen=(true|false) reopen_full_exact=true')
VARIANTS=re.compile(r'R59_SHADER_VARIANTS mode=(\d+) four_distinct_handles=true invalid_extent_preserved=true invalid_params_preserved=true after_invalid_full_exact=true')
CASE=re.compile(r'R59_SHADER_CASE mode=(\d+) classification=(confirmed_guarded_red|no_gap_observed) churn=80 inactive_limit=32 controls_complete=true')
DONE=re.compile(r'R59_SHADER_DONE pairs=178 raw_files=356 red_modes=(\d+) full_actual=true')
FINAL='R59 custom shader inactive pipeline history must remain bounded'

def need(ok,why):
    if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def rgb(i):
    n=i+1
    return ((n%5)/4,((n//5)%5)/4,((n//25)%5)/4,1.)
def literal(i):
    c=rgb(i)
    return '@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(%.2f, %.2f, %.2f, 1.00); }'%c[:3]
def ideal(i):
    def f(x):
        y=12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055
        return int(max(0,min(1,y))*255+.5)
    return tuple(map(f,rgb(i)))
def probes(case):
    if case.startswith('churn-'):return SMALL,[(32,32,int(case.split('-')[1]))],1
    if case in ('warm-meta','warm-recent'):return SMALL,[(32,32,79 if case=='warm-meta' else 78)],1
    if case in ('initial-reopen','after-empty-reopen','after-clear'):return SMALL,[(32,32,0)],1
    if case=='grid40':return GRID,[(i%8*20+10,i//8*20+10,40+i) for i in range(40)],40
    if case=='empty':return SMALL,[],0
    if case in ('states4','after-invalid'):return SMALL,[(i%2*32+16,i//2*32+16,79) for i in range(4)],4
    raise ValueError(case)
def pixel(b,size,x,y):
    q=(y*size[0]+x)*4;return tuple(b[q:q+4])
def verify(raw,log,rc,expect,prior=None):
    text=log.read_text();markers=[];prefix=0
    for line in text.splitlines():
        if line.startswith(PREFIX+'R59_SHADER_ADAPTER '):
            line=line[len(PREFIX):];prefix+=1
        if line.startswith('R59_SHADER_'):markers.append(line)
        else:need('R59_SHADER_' not in line,'unknown marker framing')
    need(prefix in (0,1),'duplicate test prefix')
    src_len=len(literal(0));need(len({literal(i) for i in range(80)})==len({ideal(i) for i in range(80)})==80 and all(len(literal(i))==src_len and ideal(i)!=BLACK for i in range(80)),'independent source/analytic color diversity')
    iterator=iter(markers); inventory={};cases=[];allrows={};adapters=[]
    def take(regex):
        line=next(iterator,'');m=regex.fullmatch(line);need(m is not None,'expected exact marker, got '+line);return m
    target_red=expect=='red'
    for mode,tier in enumerate(('WebGpuFull','WebGl2Downlevel')):
        m=take(ADAPTER);need(int(m[1])==mode and m[2]==tier and 'device_type: Cpu' in m[3] and 'backend: Vulkan' in m[3] and re.search(r'name: "[^"]*llvmpipe[^"]*"',m[3],re.I),'genuine software adapter')
        adapters.append(m[3]);images={};rowmap={};centers=[]
        for case in STAGES:
            if case=='grid40':
                m=take(WARM);need(int(m[1])==mode and m[2]==str(target_red).lower(),'actual warm/old inactive presence')
            if case=='states4':
                m=take(ACTIVE);need(int(m[1])==mode and m[2]==str(target_red).lower(),'active grid/empty reopen membership')
            if case=='after-clear':
                need(int(take(VARIANTS)[1])==mode,'actual four variants/preflight failure controls')
            m=take(ROW);size,points,active=probes(case)
            expected_prefix=(mode,case,*size,len(points),2*len(points),active)
            need((int(m[1]),m[2],*map(int,m.groups()[2:7]))==expected_prefix,'actual row ordered geometry '+case)
            sources,variants,source_bytes,reference_variants,probes_count=map(int,m.groups()[7:])
            need(reference_variants==(4 if case in ('states4','after-invalid','after-clear') else 1),'same source parameter-only reference reuse')
            need(probes_count==len(points) and variants>=active and sources<=variants and source_bytes==sources*src_len,'actual source/variant inventory '+case)
            rowmap[case]=(sources,variants,source_bytes)
            if case.startswith('churn-'):
                i=int(case.split('-')[1]);n=i+1 if target_red else min(i+1,LIMIT+1)
                need(sources==variants==n,'exact source churn prefix '+case)
            elif case in ('warm-meta','warm-recent','initial-reopen'):
                n=CHURN if target_red else LIMIT+1;need(sources==variants==n,'warm history exact count '+case)
            elif case=='grid40':
                need(sources==variants and (variants==CHURN if target_red else 40<=variants<=40+LIMIT),'all active grid preserved')
            elif case=='empty':
                need(sources==variants and (variants==CHURN if target_red else variants<=LIMIT),'inactive-only retention count')
            elif case=='after-empty-reopen':
                need(sources==variants and (variants==CHURN if target_red else 1<=variants<=LIMIT+1),'old snapshot recompilation bound')
            elif case=='states4':
                need((sources,variants)==(CHURN,CHURN+3) if target_red else 4<=variants<=LIMIT+4,'four current distinct variant safety')
            elif case=='after-invalid':
                need(rowmap[case]==rowmap['states4'],'rejected frames preserve inventory')
            elif case=='after-clear':
                need(sources==variants==1,'clear/recreate exact count')
            payloads=[]
            for route in ('subject','reference'):
                name=f'mode{mode}-{case}-{route}.rgba';p=raw/name
                need(p.is_file() and not p.is_symlink(),'regular actual raw '+name)
                data=p.read_bytes();need(len(data)==size[0]*size[1]*4 and data[3::4]==bytes([255])*(size[0]*size[1]),'complete opaque actual RGBA '+name)
                need(pixel(data,size,1,1)==BLACK,'clear control '+name)
                inventory[name]={'bytes':len(data),'sha256':sha(data)};payloads.append(data)
            a,b=payloads;need(a==b,'same-backend full independent reference '+case)
            for x,y,i in points:
                p=pixel(a,size,x,y);w=ideal(i)
                need(p!=BLACK and all(abs(u-v)<=1 and (v not in (0,255) or u==v) for u,v in zip(p,w)),'independent positive analytic color '+case)
            if case.startswith('churn-'):centers.append(pixel(a,size,32,32))
            if case=='empty':need(a==bytes(BLACK)*(size[0]*size[1]),'literal empty frame')
            images[case]=a
            if case in ('warm-meta','warm-recent','initial-reopen','after-empty-reopen','after-clear','after-invalid'):
                ref={'warm-meta':'churn-79','warm-recent':'churn-78','initial-reopen':'churn-00','after-empty-reopen':'churn-00','after-clear':'churn-00','after-invalid':'states4'}[case]
                need(a==images[ref],'immutable full control '+case)
        need(len(set(centers))==80,'actual all distinct image probe colors')
        m=take(CASE);need(int(m[1])==mode and m[2]==('confirmed_guarded_red' if target_red else 'no_gap_observed'),'exact terminal per mode')
        cases.append({'mode':mode,'classification':m[2],'churnLast':rowmap['churn-79'],'grid40':rowmap['grid40'],'empty':rowmap['empty'],'states4':rowmap['states4'],'all80ActualColors':True})
        allrows[str(mode)]=rowmap
    need(adapters[0]==adapters[1],'same actual adapter across modes')
    need(int(take(DONE)[1])==(2 if target_red else 0) and next(iterator,None) is None,'complete actual terminal marker inventory')
    need(len(inventory)==356 and {p.name for p in raw.iterdir()}==set(inventory),'exact actual raw inventory')
    if target_red:need(rc==101 and text.count(FINAL)==1 and 'test result: FAILED. 0 passed; 1 failed;' in text,'sole intentional old final failure')
    else:need(rc==0 and FINAL not in text and 'test result: ok. 1 passed; 0 failed;' in text,'actual corrected terminal success')
    if prior is not None:
        need(prior['verified'] and prior['expected']=='red','verified original old baseline')
        need(inventory==prior['raw'],'all old/new actual full pixels exact')
    return {'verified':True,'expected':expect,'redModes':2 if target_red else 0,'pairs':178,'rawFiles':356,'sourceBytesPerText':src_len,'actualAdapters':adapters,'cases':cases,'rows':allrows,'raw':inventory,'logSha256':sha(log.read_bytes()),'exit':rc,'oldNewAllRawExact':prior is not None,'scope':'actual native pipeline handle/cache entry and source-string bytes only; no GPU memory/latency claim'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);p.add_argument('--log',type=Path,required=True);p.add_argument('--exit-file',type=Path,required=True);p.add_argument('--expect',choices=['red','green'],required=True);p.add_argument('--prior',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    try:r=verify(a.raw,a.log,int(a.exit_file.read_text()),a.expect,json.loads(a.prior.read_text()) if a.prior else None)
    except Exception as e:
        a.out.write_text(json.dumps({'verified':False,'error':str(e)},indent=2)+'\n');raise SystemExit(str(e))
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print('R59_SHADER_INDEPENDENT_PASS',r['pairs'],r['rawFiles'],r['redModes'])
if __name__=='__main__':main()
