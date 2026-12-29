#!/usr/bin/env python3
"""Exact expanded V1 original actual archive, source and historical guard only."""
import argparse,json,runpy,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
O=json.loads((HERE/'prior-old-actual.json').read_bytes())
H=runpy.run_path(str(HERE/'historical'/'verify.py'),run_name='literal_old_actual_guard')
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def verify(prior):
    files=list(prior.iterdir())
    assert {p.name for p in files}==set(O['members']) and len(files)==71
    assert all(p.is_file() and not p.is_symlink() for p in files)
    assert {p.name:info(p.read_bytes()) for p in files}==O['members']
    hard=H['manifest'](prior)
    assert hard==O['hard'] and hard['literalReceiptReplay'] is True
    src=json.loads((prior/'source.log').read_bytes());old=json.loads((prior/'verify.log').read_bytes())
    o=O['original']
    assert src['chain']==[o['acceptedBase'],o['canonical'],o['helper']]
    assert src['scope']['closure']==O['sourceClosure'] and len(src['scope']['files'])==123
    assert old['source']==src and old['actualNativeRuntime'] is True
    assert all(old[k]==O[k] for k in ('oldRuntimeRed','rawRows','retainedNamed','retainedLiteralRaw'))
    assert old['healthy']==O['oldHealthy'] and old['threeJsPhysicsCounterpart'] is False
    return dict(classification='literal_original_r96_v1_old_actual_71_members_70_manifest_replayed_without_runtime',
        original=o,independentReceipt=O['independentReceipt'],hard=hard,sourceClosure=O['sourceClosure'],
        expandedMemberPinsExact=True,originalScopeProviderSuccess=True,wholeOtherScopeFailuresSeparate=True,historicalNativeRerun=False)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('prior',type=Path);p=a.parse_args()
    print(json.dumps(verify(p.prior),sort_keys=True,indent=2))
