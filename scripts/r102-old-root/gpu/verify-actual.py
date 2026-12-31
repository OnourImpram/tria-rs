#!/usr/bin/env python3
"""Independent strict original hosted R102 particle test evidence admission."""
import argparse,hashlib,json,pathlib,re

def need(ok,why):
    if not ok:raise AssertionError(why)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check_pixel_progress(name,rgba,prev):
    black=bytes((0,0,0,255));need(len(rgba)==64*64*4,'actual whole readback byte length')
    def p(b,x,y):i=(y*64+x)*4;return b[i:i+4]
    need(p(rgba,2,2)==black,'background exact black')
    covered=sum(rgba[i:i+4]!=black for i in range(0,len(rgba),4));need(covered==0 if name=='empty' else covered>80,('nonblank or intentional empty actual readback',name,covered))
    if name=='cold':
        need(prev is None,'cold starts independent history');o=p(rgba,16,32);s=p(rgba,48,48)
        need(o[0]>o[2]>0 and p(rgba,48,16)[1]>0 and s[2]>s[0]>0,'cold independent color/position/order witness')
    else:
        need(prev is not None,'previous actual cold reference')
        if name=='camera':need(rgba!=prev and p(prev,9,32)!=black and p(rgba,9,32)==black and p(prev,26,32)==black and p(rgba,26,32)!=black,'camera independently shifts edge pixels without changing rows')
        elif name=='blend':need(rgba!=prev and p(rgba,20,32)[0]>p(prev,20,32)[0],'actual additive blend visible')
        elif name=='texture':
            a,b=p(prev,20,32),p(rgba,20,32);need(rgba!=prev and 0<b[0]<a[0] and 0<b[2]<a[2],'actual changed sprite visible')
        elif name=='active-edit':need(rgba!=prev and p(prev,52,16)[1]>0 and p(rgba,52,16)==black and p(prev,44,16)==black and p(rgba,44,16)[1]>0,'actual moved green particle exact center witnesses')
        elif name=='adjacent-reorder':
            a,b=p(prev,52,48),p(rgba,52,48);need(rgba!=prev and a[2]>a[0] and b[0]>b[2],'actual asymmetric alpha order switches color dominance')
        elif name=='typed-abort':need(rgba!=prev and p(prev,34,32)==black and p(rgba,34,32)[0]>0,'changed cold typed-abort red row witness')
        elif name=='backend-abort':
            a,b=p(prev,17,32),p(rgba,17,32);need(rgba!=prev and b[1]>a[1] and b[2]<a[2],'changed cold backend-abort row witness')
        elif name in ('empty','restore'):need(rgba!=prev,'actual empty/restored frame changes')
        else:need(rgba==prev,('actual unchanged current visual',name))
    return {'nonBlackPixels':covered,'background':list(p(rgba,2,2)),'wholeImage':pin(rgba),'witness':name}

def main():
    p=argparse.ArgumentParser();p.add_argument('--evidence',required=True);p.add_argument('--phases',required=True);p.add_argument('--expect',choices=['old','desired'],required=True);p.add_argument('--exit',type=int,required=True);p.add_argument('--receipt',required=True);args=p.parse_args();d=pathlib.Path(args.evidence)
    manifest=pathlib.Path(args.phases).read_bytes();need(pin(manifest)['sha256']=='3a3712382fe7e91d214795f9c02ca59dcb8861476fc33dfbddc46b053485a3cf','frozen independent phase plan pin');plan=json.loads(manifest);need(len(plan['phases'])==26 and plan['rowBytes']==32 and plan['capacityBytes']==2097152 and plan['rawFiles']==206,'frozen plan size and bounds')
    metadata=json.loads((d/'metadata.json').read_bytes());need(metadata['parent']=='b81ccdda7a5fadb7279e458c78d9221f6ff46bf8' and metadata['baseTree']=='657013538b8b25164c4825a58be728d27a81737f','exact accepted R101 parent source');need(re.fullmatch('[0-9a-f]{40}',metadata['commit']) and re.fullmatch('[0-9a-f]{40}',metadata['tree']),'actual proof identities')
    b=(d/'actual.log').read_bytes();log=b.decode('utf8','strict');rows=[l.strip() for l in log.splitlines()];old=args.expect=='old'
    if old:
        need(metadata['tree']=='710bdf9245b360ae1c089d4c7c10d9af040e0c46' and metadata['oldPatchSha256']=='e976f9d9f2b403c47bb6373a25eea78802b24fcb83e3e860239cccdc2abd8808','exact old-only proof tree and overlay')
        need(args.exit==101 and log.count('R102 redundant native Full particle instance uploads after all exact healthy controls')==1 and re.search(r'left: 34\s+right: 0',log) is not None and re.search(r'test result: FAILED\. 0 passed; 1 failed;',log) is not None,'sole expected actual old terminal RED')
    else:need(args.exit==0 and re.search(r'test result: ok\. 1 passed; 0 failed;',log) is not None,'actual desired named test pass')
    need(len(re.findall(r'running 1 test',log))==1 and len(re.findall(r'thread .* panicked at',log))==int(old) and 'could not compile' not in log and 'NOT RUN:' not in log,'one isolated actual test, no compile or capability skip')
    def exactly(s):need(rows.count(s)==1,('unique actual trace row',s))
    raw=d/'raw';files={};draw_total=0;reports={}
    def get(n):
        f=raw/n;need(f.is_file() and not f.is_symlink() and n not in files,('unique actual raw file',n));b=f.read_bytes();files[n]=pin(b);return b
    total_targets=0
    for mode,samples in [('full1',1),('full4',4)]:
        adapters={};first={}
        for role in ('candidate','reference'):
            a=[r for r in rows if f'R102_PARTICLE_ADAPTER mode={mode} role={role} ' in r];need(len(a)==1 and f'tier=WebGpuFull samples={samples} ' in a[0] and 'llvmpipe' in a[0].lower() and 'device_type: Cpu' in a[0] and 'backend: Vulkan' in a[0],'actual adapter negotiated Full mode');m=re.search(r'first_instance=(true|false)',a[0]);need(m is not None,'actual draw route recorded');first[role]=m[1]=='true';adapters[role]=a[0]
        prior_capacity=0;replay=None;previous=None;calls=total=refbytes=unresolved=0;results=[]
        for ph in plan['phases']:
            n=ph['name'];cap=ph['capacity'];exp=ph[args.expect];ref=get(f'{mode}-{n}-reference.upload');act=get(f'{mode}-{n}-candidate.upload');rb=get(f'{mode}-{n}-reference.rgba');img=ph['candidateImage'];o=exp['offset']
            need(pin(ref)==ph['table'] and pin(act)=={'bytes':exp['bytes'],'sha256':exp['sha256']} and o%32==len(act)%32==0 and o+len(act)<=len(ref)<=cap,'actual exact independent whole rows and payload hash')
            need(ref[o:o+len(act)]==act,'actual bytes equal exact selected span')
            if prior_capacity!=cap:prior_capacity=cap;replay=bytearray([0xcd])*cap;need(o==0 and len(act)==len(ref),'replacement full initialization')
            need(replay is not None,'initialized host replay');replay[o:o+len(act)]=act;need(replay[:len(ref)]==ref,'exact active prefix replay from actual queue writes')
            pixel=check_pixel_progress(n,rb,previous);previous=rb
            if img:need(get(f'{mode}-{n}-candidate.rgba')==rb,'actual candidate whole image byte-exact vs cold same-backend actual image')
            for role,e,image in [('candidate',exp,img),('reference',ph['old'],True)]:
                drawn=ph['draws'] if image else [];exactly(f'R102_PARTICLE_ROW mode={mode} phase={n} role={role} calls={e["calls"]} offset={e["offset"]} bytes={e["bytes"]} capacity={cap} image={str(image).lower()} table_exact=true draws={len(drawn)}')
                for i,dw in enumerate(drawn):
                    a,z=dw['start'],dw['end'];actual=(a,z) if first[role] else (0,z-a);off=0 if first[role] else a*32
                    exactly(f'R102_PARTICLE_DRAW mode={mode} phase={n} role={role} index={i} logical={a}..{z} offset={off} actual={actual[0]}..{actual[1]} additive={str(dw["additive"]).lower()} textured=true first_instance={str(first[role]).lower()}');draw_total+=1
            if ph['fault'] in ('typed','backend'):exactly(f'R102_PARTICLE_ABORT mode={mode} phase={n} typed={str(ph["fault"]=="typed").lower()} real_backend={str(ph["fault"]=="backend").lower()} consumed_once=true writes=1 draws=0')
            if ph['fault']=='portable':need(get(f'{mode}-portable-denial-candidate.upload')==b'','portable rejection no queue bytes');exactly(f'R102_PARTICLE_PORTABLE mode={mode} nonfinite_particle=true new_revision=true typed_frame=true writes=0 draws=0')
            calls+=exp['calls'];total+=len(act);refbytes+=len(ref);unresolved+=(exp['offset'],exp['bytes'])!=(ph['desired']['offset'],ph['desired']['bytes']);results.append({'phase':n,'observed':{'offset':o,'calls':exp['calls'],**pin(act)},'desired':ph['desired'],'capacity':cap,'reference':pin(ref),'actualImage':pin(rb) if img else None,'actualColdImage':pixel,'draws':ph['draws'],'actualAbort':ph['fault'] if not img else None})
        need((calls,total,refbytes,unresolved)==((25,51380288,51380288,17) if old else (13,17826016,51380288,0)),'actual per-mode call/payload totals');exactly(f'R102_PARTICLE_MODE mode={mode} phases=26 unresolved={unresolved} calls={calls} bytes={total} reference_bytes={refbytes} raw=103');total_targets+=unresolved
        reports[mode]={'calls':calls,'bytes':total,'referenceBytes':refbytes,'unresolved':unresolved,'adapters':adapters,'firstInstance':first,'results':results}
    need(len(files)==206 and set(files)=={f.name for f in raw.iterdir()} and all(f.is_file() and not f.is_symlink() for f in raw.iterdir()),'all original raw files exactly consumed');need(sum('R102_PARTICLE_ROW ' in x for x in rows)==104 and sum('R102_PARTICLE_DRAW ' in x for x in rows)==draw_total,'exact actual row and draw trace inventories');need(sum('R102_PARTICLE_ABORT ' in x for x in rows)==4 and sum('R102_PARTICLE_PORTABLE ' in x for x in rows)==2,'all negative admission/fault controls');exactly(f'R102_PARTICLE_DONE phase={"legacy" if old else "desired"} modes=2 targets=34 unresolved={total_targets} raw=206')
    out={'classification':'strict_old_red_with_positive_actual_particle_queue_draw_readback' if old else 'strict_corrected_actual_particle_queue_draw_readback','source':metadata,'exit':args.exit,'actualLog':pin(b),'frozenPhases':pin(manifest),'rawFiles':files,'modes':reports,'actualDrawRows':draw_total,'scope':'Actual native software llvmpipe Vulkan Full1/negotiated Full4 queue arguments and rendered batch draw args, synchronous readback; no physical GPU, timing, VRAM or rival-superiority claim.'};pathlib.Path(args.receipt).write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(out['classification'],'206 actual raw files, draw rows',draw_total,'unresolved',total_targets)
if __name__=='__main__':main()
