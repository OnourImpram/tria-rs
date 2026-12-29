#!/usr/bin/env python3
"""Strict pure replay of exact V1 genuine old Mat3 evidence; V2 source carryforward only."""
import importlib.util,json,os,re,sys,tarfile,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
ORIGIN=json.loads((HERE/'prior-origin.json').read_bytes())
def prepare_old():
    spec=importlib.util.spec_from_file_location('r92_original_old_verifier',HERE/'old/verify.py')
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    files=list((HERE/'old').iterdir())
    assert all(p.is_file()and not p.is_symlink()for p in files)
    assert {p.name:old.info(p.read_bytes())for p in files}==ORIGIN['oldOwnerFiles']
    assert old.info((HERE/'old/helper-pins.sha256').read_bytes())==ORIGIN['oldOwnerManifest']
    return old
def replay(root,official):
    old=prepare_old()
    files=list(root.iterdir());assert all(p.is_file()and not p.is_symlink()for p in files)
    assert len(files)==93==len(ORIGIN['members']) and {p.name for p in files}==old.ARTIFACT_NAMES==set(ORIGIN['members'])
    raw={p.name:p.read_bytes()for p in files}
    assert {n:{**old.info(b),'crc32':f'{zlib.crc32(b):08x}'}for n,b in raw.items()}==ORIGIN['members']
    assert ORIGIN['providerScopeConclusion']=='success' and ORIGIN['wholeRunOtherScopeFailurePreserved']is True and ORIGIN['oldActualV2NotRerun']is True
    s=old.strict(raw['source.log'])
    assert s['helper']==ORIGIN['helper']and s['helperTree']==ORIGIN['helperTree']and s['canonical']==ORIGIN['canonicalV1']and s['canonicalTree']==ORIGIN['canonicalV1Tree']
    assert s['focusedClosure']==ORIGIN['focusedClosure']and s['base']==ORIGIN['acceptedBase']and s['baseTree']==ORIGIN['acceptedBaseTree']
    before=os.environ.get('GITHUB_SHA');os.environ['GITHUB_SHA']=ORIGIN['helper']
    try:
        proof=old.manifest(root);receipt=old.strict(raw['verify.log'])
    finally:
        if before is None:os.environ.pop('GITHUB_SHA',None)
        else:os.environ['GITHUB_SHA']=before
    assert proof['receipt']==ORIGIN['originalReceipt']and proof['literalReceiptReplay']is True
    assert receipt['actualRuntimeRed']==22 and receipt['actualHealthy']==4 and receipt['actualRawRows']==56 and receipt['actualRawNormalRoutes']==112
    assert receipt['actualRetainedNamed']==188 and receipt['actualPriorNativeRawRows']==304 and receipt['oldNonfiniteSuccessfulInverseRows']==4
    assert old.info(official.read_bytes())==ORIGIN['officialTar']==old.OFFICIAL['tar']
    with tarfile.open(official,'r:gz')as t:
        for n,expected in old.OFFICIAL['modules'].items():assert old.info(t.extractfile(n).read())==expected
        assert json.load(t.extractfile('package/package.json'))['version']=='0.188.0'
    result=dict(classification='actual_prior_original_v1_success_exact_archived_pure_replay_scope_only',origin=ORIGIN,archiveMembers=93,manifestRows=92,oldReplay=proof,wholeRunOtherScopeFailurePreserved=True,v1ActualNotV2=True,historicalNativeRerun=False,originalOldRuntimeRed=22,originalOldHealthy=4,originalRawRows=56,originalNormalRoutes=112,originalRetainedNamed=188,originalPriorRawRows=304,official=receipt['official'])
    return receipt,result
if __name__=='__main__':
    assert len(sys.argv)==3
    _,result=replay(*map(Path,sys.argv[1:]));print(json.dumps(result,sort_keys=True,indent=2))
