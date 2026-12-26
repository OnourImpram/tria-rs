#!/usr/bin/env python3
"""Exact extracted immutable R74 old and R73 corrected provider originals; no runtime rerun."""
import argparse,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--lut',type=Path,required=True);p.add_argument('--r73',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
sha=lambda b:hashlib.sha256(b).hexdigest();row=lambda b:{'bytes':len(b),'sha256':sha(b)}
def files(root):
    assert root.is_dir() and not root.is_symlink();out={}
    for x in root.rglob('*'):
        assert not x.is_symlink() and (x.is_dir() or x.is_file())
        if x.is_file():out[x.relative_to(root).as_posix()]=row(x.read_bytes())
    return out
lut=files(a.lut);r73=files(a.r73)
assert len(lut)==323 and lut['SHA256SUMS']['sha256']=='02ab6675cb8ae2cfb0212fc9d1e3c25b1642c188761dcc3b11365e0cd9fe6652' and lut['receipt.json']['sha256']=='7d82c30c77c7f3e3bfdb94f226637bc87d0ea584daa0a9b933c85fe03f3f000b'
manifest={}
for l in (a.lut/'SHA256SUMS').read_text().splitlines():
    d,n=l.split('  ',1);assert n.startswith('./') and n[2:] not in manifest;manifest[n[2:]]=d
assert len(manifest)==322 and manifest=={n:v['sha256'] for n,v in lut.items() if n!='SHA256SUMS'} and (a.lut/'exits.txt').read_bytes()==b'legacy=101\ncompile=101\nguard=0\n'
old=json.loads((a.lut/'receipt.json').read_bytes());assert old['verified'] and old['phase']=='legacy' and old['unresolved']==18 and old['actual_raw_count']==316
assert len(r73)==1173 and r73['scope-manifest.json']['sha256']=='459c2020100c7c43f28eb5669ea030335286fd22aac6a9bc94697b6ec682cab1' and r73['gpu-verified.json']['sha256']=='60f4b05b90409742f538ec11ae91ea910b8d2f422cd7b63d93e58a0139397021' and r73['retained-verified.json']['sha256']=='cd903f11bba4ff623d9046037852cb50978723a92c2ed46b969ff779914566f3'
r=json.loads((a.r73/'scope-manifest.json').read_bytes());assert r['verified'] and r['complete'] and r['files']=={n:v for n,v in r73.items() if n!='scope-manifest.json'}
assert r73['prior/gpu-verified.json']['sha256']=='f4eeee1b124cf3648b80c38933d1eb0d0950fb7e16d421ecd232bfc731a9b6cf'
expected={'gpu-raw':300,'r55-raw':72,'r69-raw':273,'r69-supp-raw':36,'r72-cpu-raw':31,'r72-gpu-raw':93};raw={n:v for n,v in r73.items() if n.split('/')[0] in expected}
assert len(raw)==805 and all(sum(n.startswith(k+'/') for n in raw)==v for k,v in expected.items())
assert not a.out.exists();a.out.write_text(json.dumps({'verified':True,'lut':{'artifact':17937025731,'run':52011036886,'members':323,'receipt':lut['receipt.json'],'manifest':lut['SHA256SUMS']},'r73':{'artifact':17933330581,'run':52001533068,'members':1173,'manifest':r73['scope-manifest.json'],'primary':r73['gpu-verified.json'],'retained':r73['retained-verified.json'],'full_current_raw':raw}},sort_keys=True,indent=2)+'\n');print('R74_PRIORS_PASS LUT323 R731173 retained805')
