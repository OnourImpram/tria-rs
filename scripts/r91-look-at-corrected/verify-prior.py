#!/usr/bin/env python3
"""Replay the exact immutable failed old archive, without historical native runtime."""
import importlib.util,json,os,re,sys,tarfile,traceback
from pathlib import Path

HERE=Path(__file__).resolve().parent
ORIGIN=json.loads((HERE/'prior-origin.json').read_bytes())

def old_module():
    spec=importlib.util.spec_from_file_location('r91_original_old_verifier',HERE/'old/verify.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

class CorrectedPriorOnly:
    """All original verifier reads remain literal except the source-derived name inventory."""
    def __truediv__(self,name):
        return HERE/'prior-r90-retained-corrected.json' if name=='prior-r90-retained.json' else HERE/'old'/name

def prepare_old():
    old=old_module()
    original=(HERE/'old/prior-r90-retained.json').read_bytes()
    fixed=(HERE/'prior-r90-retained-corrected.json').read_bytes()
    a=b'controls_pointer::tests::y_up_pointer_controls_do_not_erase_a_rolled_camera'
    b=b'controls_pointer::y_up_pointer_controls_do_not_erase_a_rolled_camera'
    assert original.count(a)==1 and original.count(b)==0
    assert fixed==original.replace(a,b) and fixed.replace(b,a)==original
    assert old.info(original)==ORIGIN['oldPrior'] and old.info(fixed)==ORIGIN['correctedPrior']
    files=list((HERE/'old').iterdir())
    assert all(p.is_file()and not p.is_symlink()for p in files)
    assert {p.name:old.info(p.read_bytes())for p in files}==ORIGIN['oldOwnerFiles']
    assert old.info((HERE/'old/helper-pins.sha256').read_bytes())==ORIGIN['oldOwnerManifest']
    return old,fixed

def replay(root,official):
    old,fixed=prepare_old()
    files=list(root.iterdir())
    assert all(p.is_file()and not p.is_symlink()for p in files)
    assert len(files)==81==len(ORIGIN['members']) and {p.name for p in files}==old.ARTIFACT_NAMES==set(ORIGIN['members'])
    raw={p.name:p.read_bytes()for p in files}
    import zlib
    assert {k:{**old.info(v),'crc32':f'{zlib.crc32(v):08x}'}for k,v in raw.items()}==ORIGIN['members']
    listed={}
    for line in raw['SHA256SUMS'].decode('ascii').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)',line);assert m and m[2]not in listed
        listed[m[2]]=m[1]
    assert len(listed)==80 and listed=={k:old.info(v)['sha256']for k,v in raw.items()if k!='SHA256SUMS'}
    assert ORIGIN['providerConclusion']=='failure'
    assert raw['runner.exit']==raw['verify.exit']==b'1\n' and raw['verify.tee.exit']==b'0\n'
    assert b'line 127, in summary' in raw['verify.log'] and raw['verify.log'].endswith(b'AssertionError\n')
    source=json.loads(raw['source.log'])
    assert source['helper']==ORIGIN['helper']and source['helperTree']==ORIGIN['helperTree']
    assert source['canonical']==ORIGIN['canonical']and source['canonicalTree']==ORIGIN['canonicalTree']
    before=os.environ.get('GITHUB_SHA')
    os.environ['GITHUB_SHA']=ORIGIN['helper']
    try:
        try:old.verify(root)
        except AssertionError:
            trace=traceback.extract_tb(sys.exc_info()[2])
            assert [t.name for t in trace][-3:]==['verify','retained','summary']and trace[-1].lineno==127
        else:raise AssertionError('original failed expectation unexpectedly passed')
        old.PRIOR=old.strict(fixed)
        old.HERE=CorrectedPriorOnly()
        receipt=old.verify(root)
        literal=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
        assert old.info(literal)==ORIGIN['exactPureReplay']
    finally:
        if before is None:os.environ.pop('GITHUB_SHA',None)
        else:os.environ['GITHUB_SHA']=before
    assert receipt['actualRuntimeRed']==16 and receipt['actualHealthy']==6
    assert receipt['actualRawMatrixRows']==52 and receipt['actualRawCameraRows']==52 and receipt['actualRawProjectionRows']==2
    assert receipt['actualRetained']==152 and receipt['actualPriorNativeRawRows']==198
    assert old.info(official.read_bytes())==ORIGIN['officialTar']==old.OFFICIAL['tar']
    with tarfile.open(official,'r:gz')as t:
        for name,expected in old.OFFICIAL['modules'].items():
            assert old.info(t.extractfile(name).read())==expected
        assert json.load(t.extractfile('package/package.json'))['version']=='0.188.0'
    result=dict(classification='actual_prior_original_failed_archive_exact_pure_supplement_replay_no_native_rerun',origin=ORIGIN,rawMembers=81,manifestRows=80,originalFailurePreserved=True,oldReplay=old.info(literal),allOriginalRuntimeAndCameraRows=106,priorActualRetained=152,priorHistoricalRaw=198,official=receipt['official'],historicalNativeRerun=False,actualNativeRuntime=False)
    return receipt,result

if __name__=='__main__':
    assert len(sys.argv)==3
    _,summary=replay(Path(sys.argv[1]),Path(sys.argv[2]))
    print(json.dumps(summary,sort_keys=True,indent=2))
