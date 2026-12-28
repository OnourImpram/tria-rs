#!/usr/bin/env python3
"""Replay the exact downloaded old artifact, no old runtime."""
import hashlib,json,os,runpy,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=runpy.run_path(str(HERE/"previous/verify.py"))
P=json.loads((HERE/"prior-old.json").read_bytes())
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def expected_report():
 return dict(classification="literal_independent_admitted_prior_old_archive_members_and_verifier",origin=P["origin"],
    memberMap=info((HERE/"prior-old.json").read_bytes()),actualOldMemberCount=99,actualOldManifestRows=98,
    exactOldOwnerReceipt=P["ownerReceipt"],runtimeRed=14,healthy=4,retained=34,rawRows=48,retainedR88Rows=36,
    originalArtifactVerifiedExtractedMembers=True,oldNativeRerun=False,oldOfficialRerun=False)
def main(root):
 assert P["origin"]==dict(run="52404577821",job="162101523641",artifact="18096371132",
  helper="a861301a0fb3d143109fa5d3ec4f92cbc939e6a4",tree="05f0d329b3b661a0cd688f1262d217ed5490f5a7",
  archive={"bytes":59499,"sha256":"39a0beb4fdf7178e53179206fd2edf92cc4b13dac6862c1e803063c3d832cf56"},
  providerLog={"bytes":574043,"sha256":"6e1a123b978f8ea2ba68c5ddcc1943fcaa56c1629c8c9cecbbd26bf2eb611c33"},
  independentReceipt={"bytes":212538,"sha256":"6577f3db07e09b058425194141ad5bc4fae6f92d0db05a42cd6ee3acd83d6372"})
 entries=list(root.iterdir());assert len(entries)==99 and all(p.is_file()and not p.is_symlink()for p in entries)
 assert {p.name:info(p.read_bytes())for p in entries}==P["archiveMembers"]
 original_env=os.environ.get("GITHUB_SHA");os.environ["GITHUB_SHA"]=P["origin"]["helper"]
 try:
  replay=OLD["manifest"](root)
  assert replay==dict(manifestRows=98,artifactMembers=99,literalReceiptReplay=True,receipt=P["ownerReceipt"],allExpectationsVerified=True)
  assert OLD["receipt_bytes"](root)==(root/"verify.log").read_bytes()
 finally:
  if original_env is None:os.environ.pop("GITHUB_SHA")
  else:os.environ["GITHUB_SHA"]=original_env
 receipt=json.loads((root/"verify.log").read_bytes())
 assert receipt["source"]["helper"]==P["origin"]["helper"] and receipt["source"]["helperTree"]==P["origin"]["tree"]
 assert info((root/"verify.log").read_bytes())==P["ownerReceipt"]
 assert receipt["profiles"]==P["profiles"] and receipt["official"]==P["official"] and receipt["officialSource"]==P["officialSource"]
 print(json.dumps(expected_report(),sort_keys=True,indent=2))
if __name__=="__main__":main(Path(sys.argv[1]))
