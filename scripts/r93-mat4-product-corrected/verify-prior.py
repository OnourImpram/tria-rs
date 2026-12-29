#!/usr/bin/env python3
"""Replay exact original actual old R93 native scope, no historical runtime."""
import importlib.util,json,os,sys,tarfile,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
ORIGIN=json.loads((HERE/'prior-origin.json').read_bytes())
def prepare_old():
    spec=importlib.util.spec_from_file_location('r93_original_old_verifier',HERE/'old/verify.py')
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    files=list((HERE/'old').iterdir())
    assert all(p.is_file()and not p.is_symlink()for p in files)
    assert {p.name:old.info(p.read_bytes())for p in files}==ORIGIN['oldOwnerFiles']
    assert old.info((HERE/'old/helper-pins.sha256').read_bytes())==ORIGIN['oldOwnerManifest']
    return old
def replay(root,official):
    old=prepare_old()
    files=list(root.iterdir());assert all(p.is_file()and not p.is_symlink()for p in files)
    assert len(files)==123==len(ORIGIN['members'])and {p.name for p in files}==old.ARTIFACT_NAMES==set(ORIGIN['members'])
    raw={p.name:p.read_bytes()for p in files}
    assert {n:{**old.info(b),'crc32':f'{zlib.crc32(b):08x}'}for n,b in raw.items()}==ORIGIN['members']
    assert ORIGIN['providerScopeConclusion']=='success'and ORIGIN['wholeOldRunRootAdmitted']is True
    s=old.strict(raw['source.log'])
    assert s['helper']==ORIGIN['helper']and s['helperTree']==ORIGIN['helperTree']and s['canonical']==ORIGIN['canonical']and s['canonicalTree']==ORIGIN['canonicalTree']
    assert s['focusedClosure']==ORIGIN['focusedClosure']and s['base']==ORIGIN['acceptedBase']and s['baseTree']==ORIGIN['acceptedBaseTree']
    before=os.environ.get('GITHUB_SHA');os.environ['GITHUB_SHA']=ORIGIN['helper']
    try:
        proof=old.manifest(root);receipt=old.strict(raw['verify.log'])
    finally:
        if before is None:os.environ.pop('GITHUB_SHA',None)
        else:os.environ['GITHUB_SHA']=before
    assert proof['receipt']==ORIGIN['originalReceipt']and proof['literalReceiptReplay']is True
    assert receipt['actualRuntimeRed']==18 and receipt['actualHealthy']==8 and receipt['actualRawRows']==44
    assert receipt['actualDirectRows']==32 and receipt['actualWorldRows']==8 and receipt['actualDuplicateRows']==4
    assert receipt['actualRetainedNamed']==246 and receipt['actualPriorNamed']==214 and receipt['actualCurrentSceneNamed']==32 and receipt['actualPriorNativeRawRows']==360
    assert old.info(official.read_bytes())==ORIGIN['officialTar']==old.OFFICIAL['tar']
    with tarfile.open(official,'r:gz')as t:
        assert len(t.getnames())==len(set(t.getnames()))
        for n,expected in old.OFFICIAL['modules'].items():assert old.info(t.extractfile(n).read())==expected
        assert json.load(t.extractfile('package/package.json'))['version']=='0.188.0'
    result=dict(classification='actual_prior_original_success_exact_archived_pure_replay_scope_only',origin=ORIGIN,archiveMembers=123,manifestRows=122,oldReplay=proof,historicalNativeRerun=False,originalOldRuntimeRed=18,originalOldHealthy=8,originalRawRows=44,originalRetainedNamed=246,originalPriorRawRows=360,official=receipt['official'])
    return receipt,result
if __name__=='__main__':
    assert len(sys.argv)==3
    _,result=replay(*map(Path,sys.argv[1:]));print(json.dumps(result,sort_keys=True,indent=2))
