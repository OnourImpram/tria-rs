#!/usr/bin/env python3
"""Exact admitted V1 Plane raw replay; no historical provider/runtime repetition."""
import argparse,hashlib,json,runpy,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
O=json.loads((HERE/'prior-old-actual.json').read_bytes())
P=json.loads((HERE/'current-pins.json').read_bytes())
C=json.loads((HERE/'old-v1-to-v2-carry.json').read_bytes())
HIST=HERE/'historical'
def verify(prior):
    assert info((HERE/'prior-old-actual.json').read_bytes())==P['oldArchivePins']
    assert info((HERE/'old-v1-to-v2-carry.json').read_bytes())==P['carryforward']==O['v2Carryforward']
    assert C['originalActual']==O['original'] and C['independentReceipt']==O['independentReceipt']
    assert C['selectedSource']==O['source']['scope'] and C['selectedSource']['closure']==P['canonicalScope']
    for n,v in O['ownerFiles'].items():
        b=(HIST/Path(n).name).read_bytes()
        assert info(b)=={k:x for k,x in v.items()if k!='blob'},n
        assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==v['blob'],n
    files=list(prior.iterdir());assert all(p.is_file()and not p.is_symlink()for p in files)
    assert len(files)==129 and {p.name for p in files}==set(O['members'])
    for p in files:
        b=p.read_bytes();assert {**info(b),'crc32':f'{zlib.crc32(b):08x}'}==O['members'][p.name],p.name
    old=runpy.run_path(str(HIST/'verify.py'))
    joined=old['manifest'](prior)
    assert joined==O['ownerManifest'] and joined['receipt']==O['ownerReceipt']
    raw=(prior/'verify.log').read_bytes();assert info(raw)==O['ownerReceipt']
    receipt=json.loads(raw)
    assert receipt['classification']=='actual_r94_plane_old_final_assertion_red_and_retained_complete'and receipt['actualNativeRuntime']is True and receipt['historicalNativeRerun']is False
    assert receipt['oldRuntimeRed']==22 and receipt['healthy']==6 and receipt['rawRows']==94 and receipt['retainedNamed']==272 and receipt['retainedRaw']==404
    assert receipt['source']==O['source']==json.loads((prior/'source.log').read_bytes())
    assert receipt['official']['rows']==O['official']['actualRows'] and receipt['official']['source']==O['official']['source']
    assert receipt['source']['scope']==C['selectedSource'] and receipt['source']['prior']['artifact']==18138808168
    return dict(classification='exact_original_r94_v1_old_actual_archive_replayed_no_new_runtime',original=O['original'],independentReceipt=O['independentReceipt'],oldOwnerReceipt=O['ownerReceipt'],members=129,manifestRows=128,oldRuntimeRed=22,oldHealthy=6,rawRows=94,retainedNamed=272,retainedRaw=404,oldSource=receipt['source'],v2SourceCarryforward=O['v2Carryforward'],official=receipt['official'],historicalNativeRerun=False)
def main():
    a=argparse.ArgumentParser();a.add_argument('prior',type=Path);p=a.parse_args()
    print(json.dumps(verify(p.prior.resolve()),sort_keys=True,indent=2))
if __name__=='__main__':main()
