#!/usr/bin/env python3
"""Offline independent replay of exact R41 metadata destination raw evidence.

Read the losslessly encoded actual baseline/corrected raw logs and path states,
and exact Python suite receipts. No subprocess, product execution, Git mutation,
filesystem sentinel manipulation or compiler is involved.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

OLD_SHA="6a86f13572650d21f41ee4371977f5dc269f427aa029f9469a51f7962792fd13"
NEW_SHA="5a7d325da545b60eac61ec20e69b1b841aba705ece9c751dee493243a7ba9d9d"
OLD_RECEIPT="0fce11d76710a73d307bf92ef17d4945fae52f05300342dc239e07b664126d72"
NEW_RECEIPT="57545b99db434211e1ab89c6782d0d7d5ee50cbc4782f46ed226a8b619a4b0cb"
PY_RECEIPT="44ffb2f7a5f280764df614d8d5154b97b4ba0139cefbe6cf7eec756bedf6e542"
META,MANIFEST="BUNDLE.json","SHA256SUMS"
SOURCE={"src/lib.rs":b"pub fn r41_fixture() -> u32 {\n    41\n}\n","notes.txt":b"Release metadata fixture.\n"}
SENTINEL=b"Independent self-authored R41 sibling sentinel: unchanged on refusal.\n"
DIR_CHILD=b"Independent self-authored R41 directory child sentinel.\n"
KINDS=("regular-stale","missing","bundle-link","checksum-link","checksum-directory")
GOOD=b"Matched all 4 SHA-256 digests and bundle counters\n"

def sha(b):return hashlib.sha256(b).hexdigest()
def reg(b):return {"kind":"regular","bytes":len(b),"sha256":sha(b)}
def no_duplicates(pairs):
 d=dict(pairs);assert len(d)==len(pairs);return d
def read_bundle(path,count):
 raw=path.read_bytes();data=json.loads(raw,object_pairs_hook=no_duplicates)
 assert set(data)=={"scope","members"} and len(data["members"])==count
 files={}
 for n,row in data["members"].items():
  assert Path(n).name==n and set(row)=={"bytes","sha256","text"}
  b=row["text"].encode("utf8");assert len(b)==row["bytes"]and sha(b)==row["sha256"]
  files[n]=b
 return files,sha(raw)
def expected(verifier):
 source={**SOURCE,"scripts/verify_bundle.py":verifier}
 # Independent from product verifier and original probe helper.
 d=dict(project_files=3,project_bytes=sum(len(x)for x in source.values()),rust_files=1,
        rust_lines=3,rust_bytes=len(SOURCE["src/lib.rs"]),vendor_files=0,vendor_bytes=0)
 metadata=(json.dumps(d,indent=2)+"\n").encode()
 state={**source,META:metadata}
 sums="".join(sha(state[p])+"  "+p+"\n"for p in sorted(state)).encode()
 return {META:metadata,MANIFEST:sums},d
def changed(before,after):return sorted(n for n in set(before)|set(after)if before.get(n)!=after.get(n))
def verify_one(files,verifier,kind):
 corrected=kind=="corrected";rec=json.loads(files["receipt.json"]);pin=NEW_RECEIPT if corrected else OLD_RECEIPT
 assert sha(files["receipt.json"])==pin
 mode="no_gap_observed"if corrected else "confirmed_guarded_red";actual_exit=0 if corrected else 1
 assert rec["classification"]==mode and rec["classificationVerified"]is True and rec["targetPass"]is corrected and rec["exit"]==actual_exit
 assert rec["healthyControls"]==5 and rec["targetCasesCount"]==3 and rec["verifierSha256"]==sha(verifier)
 assert "error" not in rec
 meta,counters=expected(verifier);assert rec["expectedCounters"]==counters and rec["expectedMetadata"]=={n:reg(b)for n,b in meta.items()}
 labels={f"{case}-{verb}"for case in KINDS for verb in ("write","verify" if case in KINDS[:2]else "verify-control")}
 assert set(files)=={label+"."+suffix for label in labels for suffix in ("state.json","stdout.log","stderr.log","exit")}|{"receipt.json",f"r41-checkout-metadata-{kind}-actual.log",f"r41-checkout-metadata-{kind}-actual.exit"}
 assert files[f"r41-checkout-metadata-{kind}-actual.exit"]==f"{actual_exit}\n".encode()
 markers=files[f"r41-checkout-metadata-{kind}-actual.log"].decode().splitlines()
 target_outcome="refused_before_writes" if corrected else "write_before_refusal"
 assert markers==[f"R41_CHECKOUT_METADATA_CONTROL {name} positive_pass"for name in KINDS[:2]]+[f"R41_CHECKOUT_METADATA_TARGET {name} {target_outcome}"for name in KINDS[2:]]+[f"R41_CHECKOUT_METADATA_SUMMARY {mode} healthy_controls=5 target_cases=3 exit={actual_exit}"]
 states={}
 for label in sorted(labels):
  s=json.loads(files[label+".state.json"]);assert int(files[label+".exit"])==s["exit"] and re.fullmatch(r"[0-9a-f]{64}",s["indexSha256"])
  for channel in ("stdout","stderr"):
   b=files[label+"."+channel+".log"];assert len(b)==s[channel+"Bytes"] and sha(b)==s[channel+"Sha256"]
  assert s["changedPaths"]==changed(s["before"],s["after"])
  for snap in (s["before"],s["after"]):
   for n,b in {**SOURCE,"scripts/verify_bundle.py":verifier}.items():assert snap["checkout/"+n]==reg(b)
  states[label]=s
 for case in KINDS:
  w=states[case+"-write"];v=states[case+("-verify"if case in KINDS[:2]else "-verify-control")]
  assert w["indexSha256"]==v["indexSha256"]
  assert v["before"]==v["after"]
  if case in KINDS[:2]:
   want=dict(w["before"]);want.update({"checkout/"+n:reg(b)for n,b in meta.items()})
   assert w["after"]==want==v["before"] and w["exit"]==v["exit"]==0
   assert all(files[case+"-"+verb+".stdout.log"]==GOOD and files[case+"-"+verb+".stderr.log"]==b"" for verb in ("write","verify"))
  else:
   assert w["before"]==v["after"] and w["exit"]==v["exit"]==1 and w["before"]["sentinel.txt"]==reg(SENTINEL)
   assert files[case+"-write.stdout.log"]==files[case+"-verify-control.stdout.log"]==b""
   bad=META if case=="bundle-link"else MANIFEST
   if case.endswith("-link"):assert w["before"]["checkout/"+bad]=={"kind":"symlink","target":"../sentinel.txt"}
   else:assert w["before"]["checkout/"+MANIFEST]=={"kind":"directory"} and w["before"]["checkout/"+MANIFEST+"/child.txt"]==reg(DIR_CHILD)
   assert files[case+"-verify-control.stderr.log"]==(b"Malformed SHA256SUMS line\n" if case=="bundle-link"else b"Missing or non-regular file: SHA256SUMS\n")
   want=dict(w["before"])
   if corrected:
    assert files[case+"-write.stderr.log"]==f"Invalid checkout metadata destination: {bad}\n".encode()
   elif case=="bundle-link":
    want.update({"sentinel.txt":reg(meta[META]),"checkout/"+MANIFEST:reg(meta[MANIFEST])})
    assert files[case+"-write.stderr.log"]==b"Missing or non-regular file: BUNDLE.json\n"
   elif case=="checksum-link":
    want.update({"sentinel.txt":reg(meta[MANIFEST]),"checkout/"+META:reg(meta[META])})
    assert files[case+"-write.stderr.log"]==b"Missing or non-regular file: SHA256SUMS\n"
   else:
    want["checkout/"+META]=reg(meta[META])
    assert re.fullmatch(rb"\[Errno 21\] Is a directory: '[^'\n]+/tria-r41-checkout-metadata-[^/'\n]+/checksum-directory/checkout/SHA256SUMS'\n",files[case+"-write.stderr.log"])
   assert w["after"]==want
   rr=next(x for x in rec["targetCases"]if x["case"]==case)
   assert rr["outcome"]==target_outcome and rr["changedPaths"]==changed(w["before"],want)
   assert rr["beforeSentinel"]==w["before"]["sentinel.txt"]and rr["afterSentinel"]==want["sentinel.txt"]
 return rec
def verify_python(files):
 assert sha(files["receipt.json"])==PY_RECEIPT;rec=json.loads(files["receipt.json"])
 suites={"release_quality":24,"package_inventory":22,"web_sources":9,"dependency_inventory":6,
         "native_readback_evidence":4,"npm_package_inventory":4,"three_release_renderer_input":6}
 assert set(files)=={n+s for n in set(suites)|{"wiring_gate","full-checkout-write","full-checkout-verify"}for s in (".log",".exit")}|{"receipt.json"}
 for n,count in suites.items():
  b=files[n+".log"];r=rec["unittestSuites"][n]
  assert r=={"passed":count,"exit":0,"sha256":sha(b)} and files[n+".exit"]==b"0\n"
  assert re.findall(rb"(?m)^Ran (\d+) tests? in ",b)==[str(count).encode()]and re.search(rb"(?m)^OK$",b)
 assert rec["passedUnittests"]==sum(suites.values())==75
 w=files["wiring_gate.log"];assert rec["wiringGateExit"]==0 and rec["wiringGateSha256"]==sha(w) and files["wiring_gate.exit"]==b"0\n" and w.count(b"[PASS]")==3 and b"All wiring_gate self-tests passed."in w
 for n in ("full-checkout-write","full-checkout-verify"):
  b=files[n+".log"];assert b==b"Matched all 3733 SHA-256 digests and bundle counters\n" and files[n+".exit"]==b"0\n"
  assert rec[n]=={"exit":0,"matched":3733,"logSha256":sha(b)}
 assert rec["isolatedWorkingTreeChanges"]==[META,MANIFEST]and rec["offlineGateExecuted"]is False and "cargo executable absent" in rec["reason"]
 return rec
def main(argv):
 assert len(argv)==4,"usage: audit.py EVIDENCE_DIR ORIGINAL_VERIFIER CORRECTED_VERIFIER"
 root,old_path,new_path=map(Path,argv[1:]);old=old_path.read_bytes();new=new_path.read_bytes()
 assert sha(old)==OLD_SHA and sha(new)==NEW_SHA and len(new)-len(old)==558
 before,old_bundle=read_bundle(root/"baseline-raw.json",43);after,new_bundle=read_bundle(root/"corrected-raw.json",43);python,py_bundle=read_bundle(root/"python-raw.json",21)
 a=verify_one(before,old,"baseline");b=verify_one(after,new,"corrected");p=verify_python(python)
 assert a["positiveControls"]==b["positiveControls"]
 for case in KINDS[2:]:
  assert before[case+"-verify-control.stderr.log"]==after[case+"-verify-control.stderr.log"]
 assert b["expectedCounters"]["project_bytes"]-a["expectedCounters"]["project_bytes"]==558
 assert {k:v for k,v in a["expectedCounters"].items()if k!="project_bytes"}=={k:v for k,v in b["expectedCounters"].items()if k!="project_bytes"}
 print(json.dumps({"scope":"Actual original and corrected raw evidence independently replayed without executing product or fixture",
  "baselineVerifierSha256":OLD_SHA,"correctedVerifierSha256":NEW_SHA,
  "baselineRawSha256":old_bundle,"correctedRawSha256":new_bundle,"pythonRawSha256":py_bundle,
  "baselineReceiptSha256":OLD_RECEIPT,"correctedReceiptSha256":NEW_RECEIPT,"pythonReceiptSha256":PY_RECEIPT,
  "baselineRawMembers":43,"correctedRawMembers":43,"pythonRawMembers":21,
  "originalClassification":a["classification"],"correctedClassification":b["classification"],
  "actualChildCallsEach":10,"healthyControlsEach":5,"oldForbiddenEffects":3,"correctedNoWrites":3,
  "ordinaryReceiptsExact":True,"readOnlyErrorMessagesExact":True,"existingPythonUnittests":75,"wiringControls":3,
  "offlineCargoExecuted":p["offlineGateExecuted"],"isolatedFullCheckoutChecksEach":3733,"allExact":True},indent=2))
if __name__=="__main__":main(sys.argv)
