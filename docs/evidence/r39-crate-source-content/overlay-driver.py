#!/usr/bin/env python3
"""Causal local replay with only the exact authorized validator Python source replaced in memory."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import types

p=Path(__file__).resolve().parent
baseline=p/"r39-crate-source-content-baseline-exact.py"
candidate=p/"r39-release-correction-source/package.py"
original=p/"r38-final-distribution-independent/original.zip"
prior=p/"r39-crate-source-content-baseline/receipt.json"
out=p/"r39-crate-source-content-corrected"
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(baseline.read_bytes())=="431a6f3d9a969f576d89023a0f91b73a4eaef4d5afec42b21c90472a5f5a6494"
assert sha(candidate.read_bytes())=="af6fbb0f429c124f058f911cd13c702b88e524935ab7f2bdf369368b84ba5870"
assert sha(original.read_bytes())=="0ca4794d4a4f1cca1fa145d660b72ce939fcc0556cb6d77803690be6dd19b76e"
ns=runpy.run_path(str(baseline),run_name="exact_r39_original_diagnostic")
run=ns["run"]
candidate_bytes=candidate.read_bytes()
def loader(root):
    original_source=root/"scripts/package.py"
    assert sha(original_source.read_bytes())=="b8623cca8707e8629b8c79889dec292a967e60feddd5cb1ffab70286cdbd5c29"
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(root/"scripts"))
    import verify_bundle
    # Keep original source and all bound inputs physically unchanged.
    package=types.ModuleType("package")
    package.__file__=str(original_source)
    package.__package__=""
    sys.modules["package"]=package
    exec(compile(candidate_bytes,str(candidate),"exec"),package.__dict__)
    assert sha(original_source.read_bytes())=="b8623cca8707e8629b8c79889dec292a967e60feddd5cb1ffab70286cdbd5c29"
    return package,verify_bundle
run.__globals__["load_validator"]=loader
rc=run(original,out)
actual=json.loads((out/"receipt.json").read_text())
old=json.loads(prior.read_text())
assert old["classification"]=="confirmed_guarded_red" and old["classificationVerified"]
assert rc==0 and actual["classification"]=="no_gap_observed" and actual["classificationVerified"] and actual["targetPass"]
assert actual["mutantGate"]=={"accepted":False,"type":"ValueError","message":old["expectedDenial"]}
assert old["originalGate"]==actual["originalGate"]==actual["restoredGate"]
keys=["innerBytes","innerSha256","sourceDigest","fullExactSourceCount","expectedCrateInventories",
      "exactSourceMemberCount","categoryCounts","completeOriginalByteRowsSha256","completeMutantByteRowsSha256",
      "sharedOccurrenceCount","rewrittenConsumerCount","exactCanonicalCopies","mismatch",
      "changedExtractedFiles","targetBlob","targetOriginalLine","targetMutantLine",
      "originalNested","mutantNested","nestedMembers","nestedMetadataSha256","originalReport","mutantReport",
      "onlyReportSemanticChanges","restoredOriginalInventory","originalInnerUnchanged"]
assert all(old[k]==actual[k] for k in keys)
assert (out/"exact-source-member-rows.json").read_bytes()==(prior.parent/"exact-source-member-rows.json").read_bytes()
assert all((out/name).read_bytes()==(prior.parent/name).read_bytes()
           for name in ("original-crate-check.json","mutant-crate-check.json"))
assert sha(original.read_bytes())==old["innerSha256"]
proof={"verified":True,"source":"R39 exact common test-only original script",
       "scope":"in-memory package.py code overlay only, actual original extracted source and binding input unchanged",
       "baselineScriptSha256":sha(baseline.read_bytes()),"correctedPackageSha256":sha(candidate_bytes),
       "originalInnerSha256":sha(original.read_bytes()),"baselineExit":1,"correctedExit":rc,
       "oldClassification":old["classification"],"newClassification":actual["classification"],
       "originalAndRestoredGate":actual["originalGate"],"mutantDenial":actual["mutantGate"],
       "stableFields":keys,"exactOriginalAllMemberRows":actual["exactSourceMemberCount"],
       "actualOnlyMismatch":actual["mismatch"],"originalAndMutantReportsAndSourceRowsByteIdentical":True,
       "originalUntouched":True}
(out/"overlay-proof.json").write_text(json.dumps(proof,indent=2)+"\n")
print(json.dumps(proof,indent=2))
sys.exit(rc)
