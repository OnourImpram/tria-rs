#!/usr/bin/env python3
"""Independent literal RGBA, marker and exact old/new R74 GPU display LUT guard."""
import argparse, hashlib, json, math, re, sys
from pathlib import Path

PALETTE=((0,0,0),(255,255,255),(255,0,0),(0,255,0),(0,0,255),(255,128,64),(128,64,192),(32,137,225),(225,188,137),(188,225,32),(137,32,188),(96,160,224),(224,96,160),(160,224,96))
CASES=(('identity','chart','identity',2,1,0),('permutation','chart','perm',2,1,768),('products-full','chart','product',2,1,768),('products-half','chart','product',2,.5,768),('curves-full','chart','curve',3,1,4096),('curves-half','chart','curve',3,.5,4096),('zero','chart','product',2,0,0),('after-exposure-permutation','chart-exposure','perm',2,1,768),('identity-max65','chart','identity',65,1,0),('codes-identity','codes','identity',2,1,0),('codes-permutation','codes','perm',2,1,272),('codes-zero','codes','curve',3,0,0),('render-permutation','render','perm',2,1,None),('render-exposure-fxaa-permutation','render-exposure-fxaa','perm',2,1,None))
REJECTS=(('negative','InvalidIntensity'),('nan','InvalidIntensity'),('above-one','InvalidIntensity'),('infinity','InvalidIntensity'),('alias','Aliased'),('source-usage','InvalidSource'),('destination-usage','InvalidDestination'),('source-format','InvalidSource'),('destination-format','InvalidDestination'),('source-mips','InvalidSource'),('destination-array','InvalidDestination'),('extent','ExtentMismatch'),('source-msaa','InvalidSource'),('source-array','InvalidSource'),('destination-mips','InvalidDestination'))
PROFILES=(('full1','WebGpuFull',1),('full4','WebGpuFull',4),('tier1','WebGl2Downlevel',1))
ROLES=('source','reference','output','repeat','source-after','prefill')
sha=lambda b:hashlib.sha256(b).hexdigest()

def need(v,msg):
    if not v: raise AssertionError(msg)

def dec(c):
    x=c/255
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4

def enc_code(x):
    x=max(0,min(1,x));return 255*(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)

def enc(x):return math.floor(enc_code(x)+.5)

def dims(s):return (17,16) if s=='codes' else (65,63) if s.startswith('render') else (64,64)

def source_literal(s):
    if s=='codes':return bytes(x for i in range(272) for c in [i%256] for x in [c,255-c,c^0xa5,c])
    if s.startswith('chart'):
        out=bytearray()
        for y in range(64):
            for x in range(64):
                i=y//16*4+x//16
                if i<len(PALETTE) and 4<=x%16<12 and 4<=y%16<12:
                    out.extend([*(enc(dec(c)*.5) if s=='chart-exposure' else c for c in PALETTE[i]),255])
                else:out.extend([0,0,0,96])
        return bytes(out)
    return None

def reference(raw,m,t):
    out=bytearray();margin=1.
    for i in range(0,len(raw),4):
        r,g,b=(dec(c) for c in raw[i:i+3])
        q={'identity':(r,g,b),'perm':(b,r,g),'product':(r*g,g*b,r*g*b),'curve':(1.5*r if r<=.5 else .5*r+.5,1-1.5*g if g<=.5 else .5*(1-g),.5*b if b<=.5 else 1.5*b-.5)}[m]
        u=[enc_code(x*(1-t)+v*t) for x,v in zip((r,g,b),q)]
        margin=min(margin,*(abs((v%1)-.5) for v in u));out.extend([*(math.floor(v+.5) for v in u),raw[i+3]])
    need(margin>.01,'unsafe code half-boundary');return bytes(out),margin

def gap(a,b):
    need(len(a)==len(b),'unequal image lengths');return sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))

def quality_render(raw):
    w,h=65,63;need(len(raw)==w*h*4,'render raw size');need(all(raw[i]==255 for i in range(3,len(raw),4)),'render alpha');colors=[raw[(31*w+x)*4:(31*w+x)*4+4] for x in (14,30,46)];need(len(set(colors))==3 and all(p[i]>p[(i+1)%3] and p[i]>p[(i+2)%3] for i,p in enumerate(colors)),'actual rendered RGB panel oracle')

def verify_compile(log,exit_code):
    s=Path(log).read_text();need(exit_code==101,'old desired build must fail101');es=re.findall(r'^error\[(E\d+)\]: ([^\n]+)',s,re.M);need(len(es)==2 and sorted(e for e,_ in es)==['E0432','E0599'],'expected only unresolved import/method');need(any('GpuDisplayColorLutError' in v for e,v in es if e=='E0432') and any('apply_display_color_lut' in v for e,v in es if e=='E0599'),'wrong compile red symbols');need(not re.search(r'^error: (?!could not compile)',s,re.M),'unrelated compile error');return {'actual_compile_exit':101,'actual_compile_errors':es,'log_sha256':sha(Path(log).read_bytes())}

def verify(log,raw,phase,exit_code,old=None):
    s=Path(log).read_text();base=Path(raw);expected_files=set();rows=[];reject_rows=[];all_raw={};profiles=[];total_targets=total_missing=0;source_anchor={}
    def get(name,w,h):
        p=base/(name+'.rgba');need(p.is_file() and not p.is_symlink(),'missing/unsafe '+p.name);b=p.read_bytes();need(len(b)==w*h*4,'size '+p.name);expected_files.add(p.name);all_raw[p.name]={'bytes':len(b),'sha256':sha(b)};return b
    def marker(prefix):return re.findall(r'^(?:test r74_gpu_display_lut_'+phase+r' \.\.\. )?('+prefix+r'[^\n]*)',s,re.M)
    observed_a=marker('R74_LUT_ADAPTER ');observed_r=marker('R74_LUT_ROW ');observed_x=marker('R74_LUT_REJECT ');observed_m=marker('R74_LUT_MODE ');observed_done=marker('R74_LUT_DONE ')
    need(tuple(map(len,(observed_a,observed_r,observed_x,observed_m,observed_done)))==(3,42,32,3,1),'exact marker counts');ri=xi=0
    for ai,(scope,tier,samples) in enumerate(PROFILES):
        a=observed_a[ai];need(a.startswith(f'R74_LUT_ADAPTER scope={scope} tier={tier} samples={samples} AdapterInfo {{') and re.search(r'name: "[^"\n]*llvmpipe[^"\n]*"',a,re.I) and 'device_type: Cpu' in a and 'backend: Vulkan' in a,'genuine software Vulkan adapter');profiles.append(a);red=targets=0;plain=None
        for name,src,mode,size,intensity,static_gap in CASES:
            w,h=dims(src);files={r:get(f'{scope}-{name}-{r}',w,h) for r in ROLES};literal=source_literal(src)
            if literal is not None:need(files['source']==literal,'literal source '+name)
            else:
                quality_render(files['source'])
                if src=='render':plain=files['source']
                else:need(plain is not None and files['source']!=plain,'real exposure FXAA control')
            wanted,margin=reference(files['source'],mode,intensity);g=gap(files['source'],wanted);need(g==static_gap if static_gap is not None else g>1000,'analytic gap '+name);need(files['reference']==wanted,'independently computed full desired '+name)
            support=scope!='tier1';target=support and g>0;target_out=wanted if phase=='desired' and support else files['source'];missing=target and files['output']!=wanted;targets+=target;red+=missing;need(files['output']==files['repeat']==target_out and files['source']==files['source-after'],'full output/source/repeat '+name);need(files['output'][3::4]==files['source'][3::4] and files['prefill']==bytes([17,19,23,37])*(w*h),'alpha or sentinel '+name)
            m=f'R74_LUT_ROW scope={scope} case={name} width={w} height={h} size={size} intensity={intensity:g} target={str(target).lower()} supported={str(support).lower()} desired_diff={g} actual_diff={gap(files["output"],files["source"])} unresolved={str(missing).lower()} source_exact=true repeat_exact=true alpha_exact=true';need(observed_r[ri]==m,'row marker '+name);ri+=1;rows.append({'scope':scope,'case':name,'desired_diff':g,'target':target,'min_output_half_code_margin':margin,'unresolved':missing})
            source_anchor[f'{scope}-{name}']=all_raw[f'{scope}-{name}-source.rgba']
        rejects=REJECTS if scope!='tier1' else (('tier-full','UnsupportedTier'),('tier-zero','UnsupportedTier'))
        for name,kind in rejects:
            w,h=(16,16) if name=='extent' else (17,16);before=get(f'{scope}-reject-{name}-before',w,h);after=get(f'{scope}-reject-{name}-after',w,h)
            expected=source_literal('codes') if name=='alias' else bytes([0,0,0,255] if name=='destination-usage' else [17,19,23,37])*(w*h);need(before==after==expected,'rejection sentinel '+name)
            observed='typed' if phase=='desired' else 'not-called';m=f'R74_LUT_REJECT scope={scope} case={name} expected={kind} observed={observed} width={w} height={h} untouched=true';need(observed_x[xi]==m,'rejection marker '+name);xi+=1;reject_rows.append({'scope':scope,'case':name,'expected':kind,'actual':observed,'sentinel_exact':True})
        need(targets==(0 if scope=='tier1' else 9),'exact profile targets');need(observed_m[ai]==f'R74_LUT_MODE scope={scope} rows=14 targets={targets} unresolved={red} rejects={len(rejects)} raw={84+2*len(rejects)}','mode marker');total_targets+=targets;total_missing+=red
    need(total_targets==18 and total_missing==(18 if phase=='legacy' else 0),'global target inventory');need(observed_done==[f'R74_LUT_DONE phase={phase} profiles=3 rows=42 targets=18 controls=24 unresolved={total_missing} rejects=32 raw=316'],'terminal exact');need(len(expected_files)==316 and expected_files=={p.name for p in base.iterdir()} and all(p.is_file() and not p.is_symlink() for p in base.iterdir()),'raw inventory')
    if phase=='legacy':need(exit_code==101 and 'R74 GPU display color LUT intended missing capability' in s and re.search(r'left: 18\s+right: 0',s) and re.search(r'test result: FAILED\. 0 passed; 1 failed; 0 ignored;',s),'old deliberate terminal failure only')
    else:need(exit_code==0 and re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',s) and not re.search(r'panicked at',s),'corrected terminal actual')
    result={'verified':True,'phase':phase,'exit':exit_code,'actual_raw_count':316,'profiles':profiles,'rows':rows,'rejects':reject_rows,'targets':18,'controls':24,'unresolved':total_missing,'raw':all_raw,'source_anchor':source_anchor,'log_sha256':sha(Path(log).read_bytes()),'qualification':'actual same-backend complete RGBA and independent analytic reference; exact source and sentinel. No physical GPU, timing, universal f64/f32 or depth parity claim.'}
    if old is not None:
        need(phase=='desired' and old['phase']=='legacy' and old['verified'] is True and old['actual_raw_count']==316 and old['unresolved']==18 and set(old['raw'])==set(all_raw),'prior immutable old receipt');changed={n for n,v in all_raw.items() if v!=old['raw'][n]};want={f'{r["scope"]}-{r["case"]}-{role}.rgba' for r in rows if r['target'] for role in ('output','repeat')};need(len(want)==36 and changed==want,'strict previous raw endpoint difference inventory');need(all(all_raw[n]==old['raw'][n.rsplit('-',1)[0]+'-reference.rgba'] for n in want),'strict prior independent desired endpoint hashes');result['old_new']={'expected_changed':36,'retained':280,'exact_prior_target_reference':True}
    return result

def pure():
    margins=[];gaps=[]
    for name,src,mode,size,t,g in CASES:
        raw=source_literal(src)
        if raw is None:continue
        ref,margin=reference(raw,mode,t);need(gap(raw,ref)==g,'frozen analytic count '+name);margins.append(margin);gaps.append([name,g])
    c=source_literal('codes');need(set(c[3::4])==set(range(256)) and len(c)==1088 and c[:4]==bytes([0,255,165,0]),'alpha/endpoints/odd width');need(len(CASES)==14 and len(REJECTS)==15,'fixture inventory');return {'pure_only':True,'literal_cases':gaps,'min_code_half_margin':min(margins),'raw_count':316,'expected_changed':36,'retained':280}

def main():
    p=argparse.ArgumentParser();p.add_argument('--phase',choices=('legacy','desired'));p.add_argument('--log');p.add_argument('--raw');p.add_argument('--exit',type=int);p.add_argument('--old-receipt');p.add_argument('--compile-log');p.add_argument('--compile-exit',type=int);p.add_argument('--out');p.add_argument('--pure',action='store_true');a=p.parse_args()
    if a.pure:print(json.dumps(pure(),sort_keys=True));return
    need(a.phase and a.log and a.raw and a.exit is not None and a.out,'actual input required');old=json.loads(Path(a.old_receipt).read_text()) if a.old_receipt else None;result=verify(a.log,a.raw,a.phase,a.exit,old)
    if a.phase=='legacy':need(a.compile_log and a.compile_exit is not None,'actual desired API compile-red required');result['compile']=verify_compile(a.compile_log,a.compile_exit)
    elif a.compile_log or a.compile_exit is not None:raise AssertionError('old compile proof not accepted as new')
    path=Path(a.out);need(not path.exists(),'receipt exists');path.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(f'PASS R74 {a.phase} 316 raw, targets=18 controls=24 unresolved={result["unresolved"]} rejects=32 sha256={sha(path.read_bytes())}')

if __name__=='__main__':main()
