#!/usr/bin/env python3
"""Causal execution-only overlay for R38 packaging validator, not a rebuilt package."""
import hashlib, importlib.abc, importlib.machinery, importlib.util, runpy, sys, json
from pathlib import Path
root=Path('tria-evidence').resolve()
candidate=root/'r38-release-correction-preflight/package.py'
baseline=root/'r38-shared-relocation-test-only-original.py'
original=root/'r37-distribution-independent-audit/original.zip'
out=root/'r38-shared-relocation-corrected'
sha=lambda b:hashlib.sha256(b).hexdigest()
data=candidate.read_bytes()
assert len(data)==20508 and sha(data)=='b8623cca8707e8629b8c79889dec292a967e60feddd5cb1ffab70286cdbd5c29'
assert sha(baseline.read_bytes())=='52c6884120305140086f84991dc09ca00f8faf69e989ea11c25da0a948a98402'
assert original.stat().st_size==21776238 and sha(original.read_bytes())=='bea5b96d2c4b2737369f6d3ab079f6503180cdf7c03f29ff6ad6285b2c449c5a'
loads=[]
class ExactCodeLoader(importlib.abc.Loader):
    def __init__(self, origin):
        self.origin=Path(origin)
    def create_module(self,spec):
        return None
    def exec_module(self,module):
        prior=self.origin.read_bytes()
        assert hashlib.sha1(('blob %d\0'%len(prior)).encode()+prior).hexdigest()=='26ea434ad9f9819b111a1fe824c52a21de8a6ee4'
        assert self.origin.name=='package.py' and self.origin.parent.name=='scripts'
        loads.append({'originalHash':sha(prior),'candidateHash':sha(data),'originalPackageSourceFileUnchanged':True})
        exec(compile(data,str(self.origin),'exec'),module.__dict__)
        assert self.origin.read_bytes()==prior
class ExactCodeFinder(importlib.abc.MetaPathFinder):
    def find_spec(self,fullname,path,target=None):
        if fullname!='package':
            return None
        spec=importlib.machinery.PathFinder.find_spec(fullname,path)
        assert spec and spec.origin
        return importlib.util.spec_from_file_location(fullname,spec.origin,loader=ExactCodeLoader(spec.origin))
assert 'package' not in sys.modules
f=ExactCodeFinder();sys.meta_path.insert(0,f)
sys.argv=[str(baseline),str(original),'21776238','bea5b96d2c4b2737369f6d3ab079f6503180cdf7c03f29ff6ad6285b2c449c5a',str(out)]
rc=None
try:
    runpy.run_path(str(baseline),run_name='__main__')
except SystemExit as exc:
    rc=exc.code
finally:
    sys.meta_path.remove(f)
assert rc==0 and len(loads)==1
old=json.loads((root/'r38-shared-relocation-baseline/receipt.json').read_text())
new=json.loads((out/'receipt.json').read_text())
assert old['classification']=='confirmed_report_coverage_gap' and old['mutantOldArtifactGate']=='accepted'
assert new['classification']=='no_gap_observed' and new['classificationVerified']is True and new['mutantOldArtifactGate']=='rejected'
assert new['mutantOldArtifactError']=='Shared include receipt mismatch: missing tria / examples/atlas.rs / crates/tria-assets/fixtures/gallery.glb / fixtures/gallery.glb (count 1); unexpected '
assert {k:v for k,v in old.items()if k not in ('classification','mutantOldArtifactGate')}=={k:v for k,v in new.items()if k not in ('classification','mutantOldArtifactGate','mutantOldArtifactError')}
for name in ('original-crate-check.json','mutant-crate-check.json'):
    assert (out/name).read_bytes()==(root/'r38-shared-relocation-baseline'/name).read_bytes()
assert sha(original.read_bytes())=='bea5b96d2c4b2737369f6d3ab079f6503180cdf7c03f29ff6ad6285b2c449c5a'
receipt={'scope':'Only exact candidate package.py code executed in memory against unchanged accepted R37 source/artifact bytes, exact original guard. No regenerated binding, no rebuild, no original mutation.','codeOverlay':loads[0],'classification':new['classification'],'originalGateAccepted':True,'exactOriginalAndMutantReportBytesEqualToBaseline':True,'mutationRejected':new['mutantOldArtifactError'],'receiptSha256':sha((out/'receipt.json').read_bytes()),'originalArchiveUnchanged':True}
(out/'overlay-replay-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
