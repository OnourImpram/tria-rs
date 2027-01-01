#!/usr/bin/env python3
"""Run R109 BMP32 NEW source/installed once on the shared actual freshly produced canonical package."""
import argparse,hashlib,io,json,subprocess,tarfile,sys
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
B="d2ce05970fe1e72fd85031e0190c756adf1bfb98"
OLD_CONTROLS="db97ff71f489a91b1ec1c3d696152035b7461e546dfad9791927e8cc353c1156"
H={
 "crates/tria/tests/r109-bmp32-bgrx.tsv":"e033bceda63f7a7411d476398c90603b1f4214c529a9fd17629e3c9b624652ef",
 "packages/tria-web/test/r109-bmp32-bgrx.test.mjs":"a2840e8423cacbeb6bda60b11f200d69586865f94a8ade83254f738a009aa0da",
 "scripts/verify-r109-bmp32-bgrx.py":"9310ceeb12934d19d716d14d19b167c5e4945b9bbcfc4a9b86df4e321160a28e",
 "scripts/r109-bmp32-bgrx-reference.mjs":"25d9bac21c156b05377f763a739f2a3741e8cbec4c9c9303501f4012ad09ba8d",
 "crates/tria/tests/r87_bmp24.rs":"091ffefd6f688f318d56224f26119048ded09ad0c19ec54466ee9c31caad389d",
}
# Actual literal inverse fixture source, no runtime/build logic transformation.
INSTALLED="c221cdc724099ae43ddbc31724cf894deba360abc3b80d9e7efa42e715cf3049"
REPLACEMENTS=[
 (b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
 (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
 (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
 (b'new URL("../../../crates/tria/tests/r109-bmp32-bgrx.tsv",import.meta.url)',b'new URL("./r109-bmp32-bgrx.tsv",import.meta.url)')]
P=argparse.ArgumentParser()
for k in ("lane","consumer","out","canonical","old-controls","join"):P.add_argument("--"+k,type=Path,required=True)
P.add_argument("--tree",required=True)
a=P.parse_args();L,Q,O,C=map(Path.resolve,(a.lane,a.consumer,a.out,a.canonical))
assert not O.exists();O.mkdir()
git=lambda *x:subprocess.check_output(["git","-C",str(L),*x])
assert git("rev-parse","HEAD^{tree}").decode().strip()==a.tree and git("show","-s","--format=%P","HEAD").decode().strip()==B
# Product source is clean; exactly the current build's generated SDK copies may differ.
def generated_only():
    status=git("status","--porcelain","--untracked-files=no").decode().splitlines()
    allowed=set(binding["outputs"])|{"packages/tria-web/wasm/BUILD_BINDING.json","packages/tria-web/wasm/SOURCES.sha256"}
    assert all(row[:2]==" M" and row[3:] in allowed for row in status),status

for n,h in H.items():assert sha((L/n).read_bytes())==h
assert sha((L/"crates/tria-assets/src/image_decoders.rs").read_bytes())=="09f9d3ce07ccd0002e8822a8461e71a371bd821d552abcda466e56032083e020"
assert sha((L/"crates/tria-assets/src/model.rs").read_bytes())=="d0b4a99dd2c1d51c9342260cb348f18a26e2ec15d63d19d0cf863ef840c66905"
assert sha(a.old_controls.resolve().read_bytes())==OLD_CONTROLS
raw=C.read_bytes();canonical_sha=sha(raw)
with tarfile.open(fileobj=io.BytesIO(raw)) as t:
    ms=t.getmembers();assert len(ms)==len({m.name for m in ms})==70 and all(m.isfile() and m.name.startswith("package/") and ".." not in Path(m.name).parts for m in ms)
    package=Q/"node_modules/@tria-rs/web";hashes={};members={}
    for m in ms:
        n=m.name.removeprefix("package/");b=t.extractfile(m).read();assert (package/n).read_bytes()==b;hashes[n]=sha(b);members[n]=b
    assert {str(x.relative_to(package)) for x in package.rglob("*") if x.is_file()}==set(hashes)
assert json.loads((Q/"package.json").read_bytes())["type"]=="module"
binding=json.loads((L/"packages/tria-web/wasm/BUILD_BINDING.json").read_bytes())
assert binding["mode"]=="fresh_build" and len(binding["inputs"]["files"])>=469 and len(binding["outputs"])==11
for n,h in {**binding["inputs"]["files"],**binding["outputs"]}.items():assert sha((L/n).read_bytes())==h
generated_only()
sys.dont_write_bytecode=True;sys.path.insert(0,str(L/"scripts"))
from web_sources import verify_current
names=set(git("ls-tree","-r","--name-only","HEAD").decode().splitlines())
assert verify_current(L,names,require_tracked=True)==binding
assert members["wasm/BUILD_BINDING.json"]==(L/"packages/tria-web/wasm/BUILD_BINDING.json").read_bytes()
assert len([n for n in members if n.startswith("dist/")])==30
for n,b in members.items():
    # Fresh Web producer emits into the lane's dist directory; all package members
    # must be those exact current lane outputs, not a replacement tarball.
    assert (L/"packages/tria-web"/n).read_bytes()==b

src=L/"packages/tria-web/test/r109-bmp32-bgrx.test.mjs";original=src.read_bytes();installed=original
for old,new in REPLACEMENTS:assert installed.count(old)==1 and installed.count(new)==0;installed=installed.replace(old,new)
assert sha(installed)==INSTALLED
inverse=installed
for old,new in reversed(REPLACEMENTS):assert inverse.count(new)==1;inverse=inverse.replace(new,old)
assert inverse==original
target=Q/"r109-bmp32-bgrx.test.mjs";corpus=Q/"r109-bmp32-bgrx.tsv"
assert not target.exists() and not corpus.exists()
target.write_bytes(installed);corpus.write_bytes((L/"crates/tria/tests/r109-bmp32-bgrx.tsv").read_bytes())
(O/"source-fixture.mjs").write_bytes(original);(O/"installed-fixture.mjs").write_bytes(installed);(O/"corpus.tsv").write_bytes(corpus.read_bytes())
(O/"origin.json").write_text(json.dumps({"base":B,"lane":git("rev-parse","HEAD").decode().strip(),"tree":a.tree,"canonicalSHA256":canonical_sha,"canonicalBytes":len(raw),"canonicalMemberHashes":hashes,"sourceFixtureSHA256":sha(original),"installedFixtureSHA256":sha(installed),"fiveLiteralInverseExact":True,"bindingInputCount":len(binding["inputs"]["files"]),"bindingOutputCount":11,"bindingSHA256":sha(members["wasm/BUILD_BINDING.json"])},sort_keys=True,indent=2)+"\n")
(O/"node-version.txt").write_bytes(subprocess.check_output(["node","--version"]))
receipts=[];errors=[]
for mode,fixture,cwd in (("source",src,L),("installed",target,Q)):
    with (O/(mode+".stdout")).open("wb") as stdout,(O/(mode+".stderr")).open("wb") as stderr:
        result=subprocess.run(["node","--test","--test-reporter=tap",str(fixture)],cwd=cwd,stdout=stdout,stderr=stderr)
    (O/(mode+".exit")).write_text(str(result.returncode)+"\n")
    guard=subprocess.run(["python3","-B",str(L/"scripts/verify-r109-bmp32-bgrx.py"),"--repo",str(L),"--scope","web","--phase","green","--stdout",str(O/(mode+".stdout")),"--stderr",str(O/(mode+".stderr")),"--exit",str(O/(mode+".exit"))],capture_output=True)
    (O/(mode+".guard.stderr")).write_bytes(guard.stderr)
    (O/(mode+".receipt.json")).write_bytes(guard.stdout)
    if guard.returncode!=0:errors.append(mode)
    else:receipts.append(json.loads(guard.stdout))
assert not errors,errors
assert len(receipts)==2 and receipts[0]["rawMarkerRows"]==receipts[1]["rawMarkerRows"]
joined=subprocess.run(["python3","-B",str(a.join.resolve()),"--scope","web","--old-controls",str(a.old_controls.resolve()),"--first",str(O/"source.receipt.json"),"--second",str(O/"installed.receipt.json")],capture_output=True)
(O/"join.stderr").write_bytes(joined.stderr);(O/"joined-receipt.json").write_bytes(joined.stdout)
assert joined.returncode==0 and not joined.stderr
generated_only()
