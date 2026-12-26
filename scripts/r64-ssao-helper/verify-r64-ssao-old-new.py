#!/usr/bin/env python3
"""Exact old/new full-buffer R64 SSAO portable scope check, no rendering or tolerance."""
import argparse,base64,hashlib,json,pathlib,sys,zlib,collections,struct,math
H=lambda b:hashlib.sha256(b).hexdigest()
PIN='b3646331e9c661ca40e1dac519b4d6c523a067cd1d76e4878841926c2c2375c0'
OLD=(
 'near-off','near-empty','near-repeat','near-zero','far-off','far-empty',
 'parallel-off','parallel-empty','blocker-off','blocker-active','blocker-repeat','blocker-zero')
MODES={'cpu':('cpu1','cpu4'),'gpu':('full1','full4','tier1')}
TARGET={'near-empty','near-repeat'}; POSITIVE={'blocker-active','blocker-repeat'}
BYTES=128*128*4
def need(x,m):
    if not x:raise ValueError(m)
def mode_and_case(n):
    m,c=n.split('-',1);case,ext=c.rsplit('.',1)
    return m,case,ext
def payloads(map_path,scope):
    b=map_path.read_bytes();need(H(b)==PIN,'exact old actual raw map pin')
    m=json.loads(b)
    need(m['source']=={'testOnlyCommit':'76904d2c9dff05afc4605378f7449f673e6ac0c5','testOnlyTree':'c6da7ada767c9254e96a85d1884aabbc458a6ebb','helper':'07f0f6b4a7d578df5308d9cbce9c2eda669a6358','helperTree':'cc2185187436ab9b0b40634ffe74e0d53c7345ce'},'exact old actual provenance')
    s=m['scopes'][scope]
    allnames={n for src in m['scopes'].values() for n in src['files'].values()}
    need(set(m['payloads'])==allnames and len(allnames)==12,'exact complete deduplicated old payload inventory')
    unpacked={}
    for digest,encoded in m['payloads'].items():
        z=zlib.decompressobj();raw=z.decompress(base64.b64decode(encoded,validate=True),BYTES+1)
        need(z.eof and not z.unconsumed_tail and not z.unused_data and len(raw)==BYTES and H(raw)==digest,'old full payload exact byte reconstruction')
        unpacked[digest]=raw
    expected={f'{m}-{c}.{t}' for m in MODES[scope] for c in OLD for t in (('rgba','f32le') if scope=='cpu' else ('rgba',))}
    need(set(s['files'])==expected,'complete old actual mode/case raw inventory')
    return {n:unpacked[digest] for n,digest in s['files'].items()},s
def verify(a):
    old,s=payloads(a.baseline,a.scope)
    current=json.loads(a.current.read_text())
    need(current.get('verified') is True and current.get('classification')=='green' and current.get('scope')==a.scope and current.get('actualExit')==0 and current.get('pureExit')==0 and current.get('redModes')==0 and current.get('rawFiles')==len(old),'actual current primary green')
    need(set(current['raw'])==set(old),'exact current primary raw inventory')
    paths=list(a.raw.iterdir())
    need(all(p.is_file() and not p.is_symlink() for p in paths) and {p.name for p in paths}==set(old),'exact current full raw paths')
    now={p.name:p.read_bytes() for p in paths}
    need(all(len(b)==BYTES and current['raw'][n]=={'bytes':BYTES,'sha256':H(b)} for n,b in now.items()),'current primary receipt and exact raw bytes')
    unexpected=[];results={};fixed=0;targets=0;positive=0
    for n,was in sorted(old.items()):
        m,c,ext=mode_and_case(n);is_target=ext=='rgba' and c in TARGET;is_positive=ext=='rgba' and c in POSITIVE
        new=now[n];changed=was!=new;issues=[]
        result={'oldSha256':H(was),'newSha256':H(new),'equal':not changed,'class':'target' if is_target else 'genuine-blocker' if is_positive else 'retained-exact'}
        if is_target or is_positive:
            cold=now[f'{m}-{"blocker-off" if is_positive else "near-off"}.rgba']
            changed_pixels=0;darkened=0;outside=0;hist=collections.Counter();first_bad=[]
            for i,(before,after,ref) in enumerate(zip(zip(*[iter(was)]*4),zip(*[iter(new)]*4),zip(*[iter(cold)]*4))):
                if before!=after:
                    changed_pixels+=1;delta=after[0]-before[0];hist[delta]+=1
                    if delta<0 or before[3]!=after[3] or ref!=(255,255,255,255):
                        if len(first_bad)<12:first_bad.append({'x':i%128,'y':i//128,'old':before,'new':after,'cold':ref})
                    darkened+=int(delta<0 or before[3]!=after[3])
                    outside+=int(ref!=(255,255,255,255))
            result.update(changedPixels=changed_pixels,negativeOrAlphaChangePixels=darkened,outsideOccupiedPixels=outside,redByteDeltaHistogram=dict(sorted(hist.items())),firstUnexpectedPixels=first_bad)
            if darkened:issues.append('old→new darkness or alpha changed opposite to removing nonnegative sample')
            if outside:issues.append('changed outside independently admitted occupied color')
            if is_target:
                targets+=1
                if not changed or new!=cold:issues.append('target must change exactly to full cold')
            else:
                positive+=1
                # Primary frozen guard independently requires true blocker ROI and repeat.
                delta=[255-new[(y*128+x)*4] for y in range(16,112) for x in range(56,62)]
                count=sum(v>=8 for v in delta);mx=max(delta)
                result.update(realBlockerRoiCount=count,realBlockerMaximum=mx)
                if count<400 or mx<16:issues.append('actual blocker nonvacuity lost')
        else:
            fixed+=1
            if changed:
                issues.append('historical retained control or depth changed; no tolerance')
                result['differentBytes']=sum(x!=y for x,y in zip(was,new))
                if ext=='f32le':
                    ov=struct.unpack('<16384f',was);nv=struct.unpack('<16384f',new)
                    result['differentDepthValues']=sum(x!=y for x,y in zip(ov,nv))
                    result['maxAbsDepthDelta']=max(abs(x-y) for x,y in zip(ov,nv))
        if issues:unexpected.append({'file':n,'issues':issues})
        results[n]=result
    expected_fixed=(24+16) if a.scope=='cpu' else 24
    need((fixed,targets,positive)==(expected_fixed,2*len(MODES[a.scope]),2*len(MODES[a.scope])),'exact full expected raw partition')
    return {'verified':not unexpected,'scope':a.scope,'oldProvider':{k:v for k,v in s.items() if k!='files'},'oldMapSha256':PIN,'oldRawFiles':len(old),'currentRawFiles':len(now),'requiredExactRetained':fixed,'intendedChangedToCold':targets,'genuineBlockerControls':positive,'unexpected':unexpected,'results':results,'qualification':'Exact cross-archive unchanged controls and complete old/new target/positive byte audit. Positive active pixels may only lighten on occupied geometry; no numerical tolerance or waiver. A cross-host discrepancy is an investigation, not proof of product failure.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--scope',choices=tuple(MODES),required=True)
    for f in ('baseline','raw','current','out'):p.add_argument('--'+f,type=pathlib.Path,required=True)
    a=p.parse_args()
    try:r=verify(a)
    except Exception as e:r={'verified':False,'scope':a.scope,'error':str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in r.items() if k!='results'},sort_keys=True))
    return 0 if r['verified'] else 1
if __name__=='__main__':sys.exit(main())
