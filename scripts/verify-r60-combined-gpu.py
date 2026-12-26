#!/usr/bin/env python3
"""Join exact retained R58/R59 and corrected R60 native GPU evidence without rendering."""
import argparse,hashlib,json,re
from pathlib import Path
OLD={'r55':72,'r56':61,'r57':87,'r58-hdr':240,'r58-ssr':108,'hiz':32}
EXITS58='fetch gpu-fmt gpu-clippy regular-gpu r55 r56 r57 r58-hdr r58-hdr-guard r58-hdr-fallback r58-ssr r58-ssr-guard private-r55 private-r56 private-r57 private-r58 hiz hiz-guard temporal wave-b3 joined'.split()
EXITS59='r59-custom r59-custom-guard r23-identity r28-stage four-state preset-cache'.split()
EXITS60='r60-custom r60-custom-guard r60-old-new-parity'.split()
PRIOR_R59_RAW='00c7c4e8444c0b9a3a9e75dc49158d601176f1cf64c4478f19e397082e305df7'
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def obj(p):return json.loads(p.read_bytes())
def exit_set(root,names,own=None):
    actual={p.name for p in root.glob('*.exit')};expected={n+'.exit' for n in names}
    if own is not None and own+'.exit' in actual:
        expected.add(own+'.exit')
    need(actual==expected,'exact exit inventory '+root.name)
    for n in expected:need((root/n).read_text().strip()=='0','actual exit '+n)
def raw(root,r,expected,exts):
    m=r['raw'];fs=list(root.iterdir())
    need(len(m)==len(fs)==expected and {p.name for p in fs}==set(m) and all(p.is_file() and not p.is_symlink() and p.suffix in exts for p in fs),'exact raw inventory '+root.parent.name)
    for p in fs:
        b=p.read_bytes();need(m[p.name]=={'bytes':len(b),'sha256':sha(b)},'exact raw identity '+p.name)
    return sha(json.dumps(m,sort_keys=True,separators=(',',':')).encode())
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    try:
        d58=a.root/'r59-retained/r58-retained';d59=a.root/'r59-retained/r59-custom';d60=a.root/'r60-custom'
        exit_set(d58,EXITS58);exit_set(d59,EXITS59);exit_set(d60,EXITS60,'joined')
        need((d58/'terminal.txt').read_bytes()==b'R58_GPU_FAILURES 0\n' and (d59/'terminal.txt').read_bytes()==b'R59_GPU_ALL_CONTROLS_PASS\n' and (d60/'terminal.txt').read_bytes()==b'R60_GPU_ALL_CONTROLS_PASS\n','exact successful nested terminal receipts')
        r58=obj(d58/'combined-verified.json')
        need(r58['verified'] and r58['regularGpu']=={'passed':95,'ignored':143,'testBinaries':62} and r58['nativeActualRawFiles']==OLD,'exact retained R58+regular inventory')
        for lane,count in OLD.items():
            fs=list((d58/(lane+'-raw')).iterdir())
            need(len(fs)==count and all(p.is_file() and not p.is_symlink() and p.suffix==('.f32le' if lane=='hiz' else '.rgba') for p in fs),'retained actual raw '+lane)
        r59=obj(d59/'verified.json')
        need(r59['verified'] and r59['expected']=='green' and r59['exit']==0 and (r59['pairs'],r59['rawFiles'],r59['redModes'])==(178,356,0),'retained R59 exact guard')
        d59sha=raw(d59/'raw',r59,356,{'.rgba'})
        for lane in ('r23-identity','r28-stage','four-state','preset-cache'):
            t=(d59/(lane+'.log')).read_text();need(len(re.findall(r'(?m)^test result: ok\. 1 passed; 0 failed;',t))==1,'exact prior actual selector '+lane)
        r60=obj(d60/'verified.json');p60=obj(d60/'parity.json')
        need(r60['verified'] and r60['expected']=='green' and r60['exit']==0 and (r60['validPairs'],r60['rgba'],r60['diagnostics'],r60['rawFiles'],r60['redModes'])==(132,264,80,344,0),'corrected R60 exact guard')
        d60sha=raw(d60/'raw',r60,344,{'.rgba','.txt'})
        need(sum(n.endswith('.rgba') for n in r60['raw'])==264 and sum(n.endswith('.txt') for n in r60['raw'])==80,'R60 image/diagnostic exact lanes')
        need(p60['verified'] and (p60['rgbaExact'],p60['diagnosticsExact'],p60['rawFiles'],p60['oldPendingPerMode'],p60['newPendingPerMode'],p60['oldSubmittedPreserved'])==(264,80,344,40,1,33) and p60['oldReceiptSha256']=='608c537fd1062efd9e97b031278a3dccfe9a020a4bf0e23ea362fb28c8fcbeab' and p60['newReceiptSha256']==sha((d60/'verified.json').read_bytes()),'exact R60 old-new parity')
        need(all(c['pending']==[1]*40 and c['priorVariants']==33 and c['allRecovered'] for c in r60['cases']),'both native modes exact rejected retention')
        result={'verified':True,'regularGpu':r58['regularGpu'],'retainedOldRawFiles':OLD,'r59RetainedRaw':356,'r59RetainedRawInventorySha256':d59sha,'r59HistoricalRawDigestExactDiagnostic':d59sha==PRIOR_R59_RAW,'r60Raw':{'rgba':264,'diagnostics':80,'inventorySha256':d60sha},'allActualRawFiles':1300,'selectedActualExitsBeforeJoin':30,'oldNewParity':p60,'nestedReceiptSha256':{'r58':sha((d58/'combined-verified.json').read_bytes()),'r59':sha((d59/'verified.json').read_bytes()),'r60':sha((d60/'verified.json').read_bytes()),'parity':sha((d60/'parity.json').read_bytes())},'scope':'actual native software Vulkan, strict retained and corrected raw; historical R59 digest comparison diagnostic only; no device memory, latency or browser claim'}
    except Exception as e:result={'verified':False,'error':str(e)}
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,sort_keys=True));raise SystemExit(0 if result['verified'] else 1)
if __name__=='__main__':main()
