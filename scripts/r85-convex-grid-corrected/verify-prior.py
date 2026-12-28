#!/usr/bin/env python3
"""Validate unchanged old provider members and exact shared official source before any new runtime."""
import hashlib,json,sys,tarfile
from pathlib import Path
if not __debug__:raise RuntimeError("strict assertions required")
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
assert len(sys.argv)==3
old,tar=map(Path,sys.argv[1:])
rows={}
for p in old.rglob("*"):
    assert p.is_file() and not p.is_symlink(),p
    n=p.relative_to(old).as_posix()
    assert "/" not in n and not n.startswith(".") and n not in rows
    rows[n]=p.read_bytes()
assert len(rows)==125
assert pin(rows["SHA256SUMS"])=={"bytes":14241,"sha256":"e8200f23f929d82113c7fbb48408f2d99e7ec4b4078acc015566cb4738574724"}
seen=set()
for line in rows["SHA256SUMS"].decode().splitlines():
    sha,name=line.split("  ./",1);assert name not in seen
    assert pin(rows[name])["sha256"]==sha;seen.add(name)
assert seen==set(rows)-{"SHA256SUMS"} and len(seen)==124
assert pin(rows["receipt.json"])=={"bytes":105421,"sha256":"3ef692d2906aea5824e2411a1f569b1293299372fe67ba943001ead579feae9d"}
assert rows["receipt.json"]==rows["independent-raw.log"]
assert pin(rows["source.json"])=={"bytes":22777,"sha256":"12bf7d8330ba76c5f5b394a05e98e2997e8d609305df8d7db39fc866244034c6"}
assert pin(rows["source-and-helper.sha256"])=={"bytes":10527,"sha256":"97135d5e6624e3c8d17981bc80042d3a6593d12e90f01864d046c87958cfe734"}
assert pin(rows["official.json"])=={"bytes":31557,"sha256":"1be6ed38dfbe82a2bbff843879ffb7a2ff8c514eced2219aac397573c86d3e0e"}
assert rows["official.json"]==rows["official.log"]
assert pin(rows["oracle.log"])=={"bytes":40060,"sha256":"e00c5aa7d4177163cba9c7233fb3f919b2cb85f9b914df178af4a8ab1c4bab3b"}
source=json.loads(rows["source.json"])
assert source["helper"]=="0590b44a1d9a356136768d2c247557d5631804d4" and source["helper_tree"]=="ca3e53d9bb4f6acb9f853c286aaddf23d31b3938"
assert source["canonical"]=="d4a97a71d3aaa5f911c4e623ef005029332725a1" and source["canonical_tree"]=="3bc3f66da7b0ac0abd646fcc685ae059e9917091"
assert source["canonical_entries"]==89 and source["base_entries"]==88 and source["canonical_scope_sha256"]=="cb44dbdd252e9421978804af0fc36161b40df12985045f04246717309788efc7"
assert json.loads(rows["receipt.json"])["per_profile"]=={"named_tests":12,"intended_old_rejections":8,"success_solids":7,"typed_denials":11,"total_rows":26,"retained_named_tests":4,"official_geometric_reference_charts":15}
assert pin(tar.read_bytes())=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
members={}
with tarfile.open(tar,"r:gz") as archive:
    for n,sha in (("examples/jsm/math/ConvexHull.js","7b7d53ed4533556f555440676d2cbc3680ffab32b1a910c79c9a522019bd3a06"),("examples/jsm/geometries/ConvexGeometry.js","f52f4c5f0cc42eaef25d7330e912693ae1d7a9b0df0a599cd35f5854e9ecb34e")):
        m=archive.getmember("package/"+n);assert m.isfile()
        b=archive.extractfile(m).read();assert pin(b)["sha256"]==sha
        members[n]=pin(b)
    m=archive.getmember("package/package.json");assert m.isfile()
    assert json.load(archive.extractfile(m))["version"]=="0.188.0"
assert [line.split()[0] for line in rows["official-sources.sha256"].decode().splitlines()]==[v["sha256"] for v in members.values()]
assert rows["official-tar.sha256"].decode().split()[0]=="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
print(json.dumps({"classification":"exact_immutable_V1_old_members_and_same_official_reference_reuse","provider":{"run":52265352413,"job":161629203411,"artifact":18035584941,"prior_original_zip":{"bytes":96586,"sha256":"cffe31ceeb2d25014d55cda731e99d37a2ed0ec54bc7ca650d63598f0beddf2f"},"official_artifact":18038041011},"independent_old_receipt":{"bytes":66074,"sha256":"552688ed061d368ed8bf6b39e230a0bd1e6b051df98f1fb5ead3e649a9280f59"},"old_members":{n:pin(b) for n,b in rows.items()},"old_manifest_rows":124,"official_source":pin(tar.read_bytes()),"official_members":members,"official_reused_literal_old_actual":True,"no_prior_Rust_or_Three_runtime_rerun":True},sort_keys=True,indent=2))
