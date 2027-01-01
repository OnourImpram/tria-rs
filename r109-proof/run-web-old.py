#!/usr/bin/env python3
"""Run R109 BMP32 old source/installed once on already prepared shared canonical consumer."""
import argparse,hashlib,io,json,subprocess,tarfile
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
B="d2ce05970fe1e72fd85031e0190c756adf1bfb98"
CANONICAL="afd4d813393c0f05bc9677231a02506fd3be727a4c2a1cd378e21b547f4884b4"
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
for k in ("lane","consumer","out","canonical"):P.add_argument("--"+k,type=Path,required=True)
P.add_argument("--tree",required=True)
a=P.parse_args();L,Q,O,C=map(Path.resolve,(a.lane,a.consumer,a.out,a.canonical))
assert not O.exists();O.mkdir()
git=lambda *x:subprocess.check_output(["git","-C",str(L),*x])
assert git("rev-parse","HEAD^{tree}").decode().strip()==a.tree and git("show","-s","--format=%P","HEAD").decode().strip()==B
assert not git("status","--porcelain","--untracked-files=no")
for n,h in H.items():assert sha((L/n).read_bytes())==h
raw=C.read_bytes();assert len(raw)==3486278 and sha(raw)==CANONICAL
with tarfile.open(fileobj=io.BytesIO(raw)) as t:
    ms=t.getmembers();assert len(ms)==len({m.name for m in ms})==70 and all(m.isfile() and m.name.startswith("package/") and ".." not in Path(m.name).parts for m in ms)
    package=Q/"node_modules/@tria-rs/web";hashes={}
    for m in ms:
        n=m.name.removeprefix("package/");b=t.extractfile(m).read();assert (package/n).read_bytes()==b;hashes[n]=sha(b)
    assert {str(x.relative_to(package)) for x in package.rglob("*") if x.is_file()}==set(hashes)
assert json.loads((Q/"package.json").read_bytes())["type"]=="module"
binding=json.loads((L/"packages/tria-web/wasm/BUILD_BINDING.json").read_bytes())
assert binding["mode"]=="fresh_build" and len(binding["inputs"]["files"])==469 and len(binding["outputs"])==11
for n,h in {**binding["inputs"]["files"],**binding["outputs"]}.items():assert sha((L/n).read_bytes())==h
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
(O/"origin.json").write_text(json.dumps({"base":B,"lane":git("rev-parse","HEAD").decode().strip(),"tree":a.tree,"canonicalSHA256":CANONICAL,"canonicalMemberHashes":hashes,"sourceFixtureSHA256":sha(original),"installedFixtureSHA256":sha(installed),"fiveLiteralInverseExact":True,"bindingInputCount":469,"bindingOutputCount":11},sort_keys=True,indent=2)+"\n")
(O/"node-version.txt").write_bytes(subprocess.check_output(["node","--version"]))
receipts=[];errors=[]
for mode,fixture,cwd in (("source",src,L),("installed",target,Q)):
    with (O/(mode+".stdout")).open("wb") as stdout,(O/(mode+".stderr")).open("wb") as stderr:
        result=subprocess.run(["node","--test","--test-reporter=tap",str(fixture)],cwd=cwd,stdout=stdout,stderr=stderr)
    (O/(mode+".exit")).write_text(str(result.returncode)+"\n")
    guard=subprocess.run(["python3","-B",str(L/"scripts/verify-r109-bmp32-bgrx.py"),"--repo",str(L),"--scope","web","--phase","old","--stdout",str(O/(mode+".stdout")),"--stderr",str(O/(mode+".stderr")),"--exit",str(O/(mode+".exit"))],capture_output=True)
    (O/(mode+".guard.stderr")).write_bytes(guard.stderr)
    (O/(mode+".receipt.json")).write_bytes(guard.stdout)
    if guard.returncode!=0:errors.append(mode)
    else:receipts.append(json.loads(guard.stdout))
assert not errors,errors
assert len(receipts)==2 and receipts[0]["rawMarkerRows"]==receipts[1]["rawMarkerRows"]
(O/"joined-receipt.json").write_text(json.dumps({"status":"PASS","phase":"old","source":receipts[0],"installed":receipts[1],"literalMarkersExact":True},sort_keys=True,indent=2)+"\n")
assert not git("status","--porcelain","--untracked-files=no")
