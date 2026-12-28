#!/usr/bin/env python3
"""Exact previously admitted immutable R85 old archive extraction and offline replay provenance."""
import hashlib,json,re,stat,sys
from pathlib import Path
def sha(b): return hashlib.sha256(b).hexdigest()
prior,proof,pinpath=(Path(p).resolve() for p in sys.argv[1:])
p=pinpath.read_bytes()
assert len(p)==119173 and sha(p)=="56dfd28606ddbcd70c6f723aa0bf4e74139e93bc6e0fbddeca6d417d27b3a461"
d=json.loads(p); old=d["old"]
assert (old["run"],old["job"],old["artifact"])==(52268626660,161639758819,18039196687)
assert old["archive"]=={"bytes":118859,"sha256":"c9a3d3742e70fbf7e659a221a738772f4d29e0c73fe993e6ec467c1d68d902ab"}
assert old["independentReceipt"]=={"bytes":67205,"sha256":"a060782a13f1cf743141621944e0a5fcc4ac3545f6c9a1e9cef44eacd2c05441"}
assert (old["helper"], old["helperTree"],old["canonical"],old["canonicalTree"])==("b9272497529de1ec4c65d4c507217d4a76577492","2272599f57a9755c4978d7961bedff7b6abdcad9","e00dd0023de51a1d83e3312cd6192a28834837be","417aad37655f39eddec0a234da9860e6936208c7")
assert prior.is_dir() and not prior.is_symlink()
files={}
for f in sorted(prior.rglob("*")):
    assert not f.is_symlink(),f
    if f.is_dir():continue
    assert stat.S_ISREG(f.stat().st_mode),f
    b=f.read_bytes(); files[f.relative_to(prior).as_posix()]={"bytes":len(b),"sha256":sha(b)}
assert len(files)==443 and files==old["members"]
manifest={}
for line in (prior/"SHA256SUMS").read_text().splitlines():
    m=re.fullmatch(r"([0-9a-f]{64})  \./(.+)",line)
    assert m and m[2] not in manifest
    assert all(x not in ("",".","..") for x in m[2].split("/")) and "\\" not in m[2]
    manifest[m[2]]=m[1]
assert manifest=={k:v["sha256"] for k,v in files.items() if k!="SHA256SUMS"}
assert files["SHA256SUMS"]["sha256"]=="d87418257e50c57bf8337c29cf0af447e98379387a76532c00947d48fcdbfdea"
assert old["statuses"]=={"preflight":0,"compile":101,"runtime":101,"guard":1,"runner":1}
for n,want in old["statuses"].items():
    assert (prior/(n+".status")).read_text()==f"{want}\n"
assert not (prior/"verified.json").exists()
assert "AssertionError" in (prior/"guard.log").read_text()
assert len([n for n in files if n.startswith("raw/")])==424
assert old["adapter"]==d["adjacent"]["adapter"]
(proof/"prior-original-SHA256SUMS").write_bytes((prior/"SHA256SUMS").read_bytes())
(proof/"prior-check.json").write_text(json.dumps({**old,"all443_members_exact":True,"original_hosted_failure_preserved":True,"manifest_verified":442},sort_keys=True,separators=(",",":"))+"\n")
print("R85_PRIOR_ACTUAL_EXACT members=443 manifest=442 original_guard=1 runner=1")
