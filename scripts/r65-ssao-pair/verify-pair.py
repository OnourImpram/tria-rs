#!/usr/bin/env python3
"""Strict same-run retained SSAO pair. Historical anchors reported separately."""
import argparse,base64,collections,hashlib,json,pathlib,re,sys,zlib
H=lambda b:hashlib.sha256(b).hexdigest()
MODES=('full1','full4','tier1')
CASES=('near-off','near-empty','near-repeat','near-zero','far-off','far-empty','parallel-off','parallel-empty','blocker-off','blocker-active','blocker-repeat','blocker-zero')
NAMES={f'{m}-{c}.rgba' for m in MODES for c in CASES}
BYTES=128*128*4
ACCEPTED='86c2c882f37b023412c530da58f291b9cf4509e33ccfc67f9724f56618f5e7f0'
OBSERVED='31c53445e9f645cb0d5530334c1f4cadff143276f17654feeebfeaee707dc521'
OLD='22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b'
OLD_TREE='932a4155d861d4b64e1c8369b5b5869dfced3be6'
NEW='a413028575a6746786b2f58a7a7b0e30997cc143'
NEW_TREE='150c20bfe1cd77ff850ffa0acf218b825c47d3b3'
def need(x,msg):
    if not x:raise AssertionError(msg)
def anchors(path):
    b=path.read_bytes();q=json.loads(b)
    need(q['schema']=='tria-r65-ssao-retained-exact-pair-anchors-v1','exact anchor schema')
    a=q['anchors'];p=q['payloads']
    need(set(a)=={'accepted_r64','observed_r65'} and a['accepted_r64']['archiveSha256']==ACCEPTED and a['observed_r65']['archiveSha256']==OBSERVED
         and a['accepted_r64']['archiveBytes']==165566 and a['observed_r65']['archiveBytes']==6136665
         and a['accepted_r64']['guardSha256']=='441bc94ac49f886e19d1dcbc0154fd323622a97e0957414c36a3f7832c828c47'
         and a['observed_r65']['guardSha256']=='bf50382bfcf38a27ecd5b2f2b805e6dda956751d3cd1e8e8ad831d8c0f7e5e47','exact original anchor provenance')
    need(all(set(v['raw'])==NAMES for v in a.values()),'exact anchors complete')
    need(set(p)=={x for v in a.values() for x in v['raw'].values()},'exact deduplicated full raw payload set')
    data={}
    for k,v in p.items():
        z=zlib.decompressobj();raw=z.decompress(base64.b64decode(v,validate=True),BYTES+1)
        need(z.eof and not z.unconsumed_tail and not z.unused_data and len(raw)==BYTES and H(raw)==k,'exact full anchor payload')
        data[k]=raw
    return {k:{n:data[d] for n,d in v['raw'].items()} for k,v in a.items()},H(b)
def actual(d,pins):
    need((d/'source-pin.txt').read_text().splitlines()==list(pins),'exact direct commit and tree')
    need((d/'status-before.txt').read_bytes()==b''==(d/'status-after.txt').read_bytes(),'clean tracked source')
    need((d/'source-check.txt').read_text().splitlines()==[l.split('  ',1)[1]+': OK' for l in CHECK],'exact fixture/locks/SSA0 guard hashes')
    for role in ('pure','actual','guard'):
        need((d/(role+'.exit')).read_text().strip()=='0','successful selected actual '+role)
    gfile=d/'verified.json';a=json.loads(gfile.read_bytes())
    need(a['verified'] is True and a['classification']=='green' and a['scope']=='gpu' and a['actualExit']==a['pureExit']==a['redModes']==0
         and a['rowCount']==a['rawFiles']==36 and len(a['modes'])==3,'actual same-run retained complete primary')
    need([x['mode'] for x in a['modes']]==list(MODES) and all(x['old'] is False and x['completeColdExact'] is True and x['positiveRoiCount']>=400 and x['positiveMaxDark']>=16 for x in a['modes']),'all three independent target and nonvacuous controls')
    adapters=[]
    for row in (d/'actual.log').read_text().splitlines():
        if 'R64_SSAO_ADAPTER ' in row:adapters.append(row.split('R64_SSAO_ADAPTER ',1)[1].strip())
    for row,(mode,tier,samples),g in zip(adapters, [('full1','WebGpuFull',1),('full4','WebGpuFull',4),('tier1','WebGl2Downlevel',1)],a['modes']):
        pre=f'mode={mode} tier={tier} samples={samples} hdr=Rgba16Float '
        need(row.startswith(pre) and row[len(pre):]==g['actualAdapter'] and 'llvmpipe' in row.lower() and 'device_type: Cpu' in row and 'backend: Vulkan' in row,'actual native adapter and profile')
    need(len(adapters)==3,'exact actual adapter count')
    paths=list((d/'raw').iterdir());need(all(p.is_file() and not p.is_symlink() for p in paths) and {p.name for p in paths}==NAMES,'complete actual raw paths')
    data={p.name:p.read_bytes() for p in paths}
    need(all(len(b)==BYTES for b in data.values()) and {n:{'bytes':len(b),'sha256':H(b)} for n,b in data.items()}==a['raw'],'exact complete guard raw hashes')
    return data,adapters,H(gfile.read_bytes())
def compare(x,y):
    need(set(x)==set(y)==NAMES,'same complete raw set')
    result={}
    for n in sorted(x):
        if x[n]==y[n]:continue
        d=[[i//4%128,i//4//128,i%4,a,b] for i,(a,b) in enumerate(zip(x[n],y[n])) if a!=b]
        result[n]={'bytes':len(d),'pixels':len({(a,b) for a,b,*_ in d}),'maxChannelDelta':max(abs(a-b) for _,_,_,a,b in d),
                   'coordinatesChannelsAndValues':d,'oldSha256':H(x[n]),'newSha256':H(y[n])}
    return {'completeRawCount':len(x),'exactRawCount':len(x)-len(result),'differentRawCount':len(result),'differences':result}
def main(a):
    global CHECK
    CHECK=a.source_check.read_text().splitlines()
    hist,anchor_sha=anchors(a.anchors)
    old,oa,og=actual(a.root/'old',(OLD,OLD_TREE));new,na,ng=actual(a.root/'new',(NEW,NEW_TREE))
    # Same complete native adapter receipts, Rust/driver and lock manifest checks.
    need(oa==na,'same real adapter reported')
    need((a.root/'old/toolchain.txt').read_bytes()==(a.root/'new/toolchain.txt').read_bytes() and
         b'rustc 1.101.0' in (a.root/'old/toolchain.txt').read_bytes() and
         b'cargo 1.101.0' in (a.root/'old/toolchain.txt').read_bytes(),'same pinned toolchain')
    need((a.root/'old/mesa-packages.txt').read_bytes()==(a.root/'new/mesa-packages.txt').read_bytes(),'same actual Mesa/Vulkan package versions')
    p=compare(old,new);anchors_comparison={f'{anchor}_to_{arm}':compare(v,b) for anchor,v in hist.items() for arm,b in [('old',old),('new',new)]}
    report={'verified':p['exactRawCount']==36,'rawPerArm':36,'sameReportedAdapter':True,'adapters':oa,'actualRawBytesPerArm':36*BYTES,
            'sameRunnerExact':p,'historicalCrossAnchorComparisons':anchors_comparison,'historicalInputAnchors':{'sha256':anchor_sha,'acceptedR64':ACCEPTED,'observedR65':OBSERVED},
            'oldGuardSha256':og,'newGuardSha256':ng,
            'notes':'A same-run exact result is a scoped no-regression comparison, not a pass of the previous failed historical wrapper or proof of the external cause. Cross-anchor differences are separately reported in full; no tolerance.'}
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for x in ('root','anchors','source-check','out'):p.add_argument('--'+x,type=pathlib.Path,required=True)
    a=p.parse_args()
    try:r=main(a)
    except Exception as e:r={'verified':False,'error':str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    print('R65_SSAO_RETAINED_PAIR',r.get('verified'),r.get('sameRunnerExact',{}).get('exactRawCount'),{k:v['exactRawCount'] for k,v in r.get('historicalCrossAnchorComparisons',{}).items()},r.get('error'))
    sys.exit(0 if r['verified'] else 2)
