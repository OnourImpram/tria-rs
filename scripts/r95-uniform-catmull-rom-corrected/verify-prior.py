#!/usr/bin/env python3
"""Literal original R95 old archive join. No old runtime replay."""
import json,runpy,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
O=json.loads((HERE/'prior-old-actual.json').read_bytes())
OLD=runpy.run_path(str(HERE/'historical'/'verify.py'))
info=OLD['info']
def verify(root):
    assert O['original']['scopeProviderSuccess']is True and O['original']['wholeOriginalRunFailureSeparate']is True
    files=list(root.iterdir());assert len(files)==147 and all(p.is_file()and not p.is_symlink()for p in files)
    assert {p.name for p in files}==set(O['members'])
    for p in files:
        b=p.read_bytes();assert {**info(b),'crc32':f'{zlib.crc32(b):08x}'}==O['members'][p.name],p.name
    assert info((root/'verify.log').read_bytes())==O['ownerReceipt']
    assert OLD['manifest'](root)==O['hard']
    source=json.loads((root/'source.log').read_bytes());assert source==O['source']
    r=json.loads((root/'verify.log').read_bytes())
    assert r['source']==source and r['actualNativeRuntime']is True and r['oldRuntimeRed']==26 and r['healthy']==8 and r['rawRows']==82 and r['retainedNamed']==334 and r['retainedRaw']==1804 and r['historicalNativeRerun']is False
    return dict(classification='actual_original_r95_old_147_members_146_manifest_and_literal_receipt_replayed_no_historical_runtime',original=O['original'],members=147,manifestRows=146,ownerReceipt=O['ownerReceipt'],independentReceipt=O['independentReceipt'],hard=O['hard'],sourceScope=source['scope']['closure'],oldNativeRuntimeRed=26,oldHealthy=8,raw=82,retainedNamed=334,retainedRaw=1804,originalScopeProviderSuccess=True,originalWholeRunFailureSeparate=True)
