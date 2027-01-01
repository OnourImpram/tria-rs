#!/usr/bin/env python3
"""R106 asset OLD Web helper. Uses existing shared actual canonical consumer; no build/install."""
import argparse,hashlib,json,subprocess,tarfile
from pathlib import Path
B="827fcf19ead697b1dbd6f53f69fdf1b98658bb22"
F="884226ae5ebd304325e5ceabdf8b18daefa2facb06da7de90fde672f0f3c267d"
C="53abe913bb805cc28ff319dd20e0218b3844055135781846baca2c831d18c037"
G="32399dea835f48e6d91091a4006798e1682b6073e5e576ad0432912a440fbc54"
I="3a56aa2aa832a6cb7d9b04b801d2fd993ae6ee08782e0e5f11c095ad334dc7c9"
CAN="e9ab6f03fe168792dc5e54fdf36f4f33563b66bafb939d9768eaf3e2967ddfb0"
sha=lambda b:hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser();p.add_argument("--lane",required=True,type=Path);p.add_argument("--tree",required=True);p.add_argument("--consumer",required=True,type=Path);p.add_argument("--canonical",required=True,type=Path);p.add_argument("--out",required=True,type=Path)
a=p.parse_args();L=a.lane.resolve();E=a.out.resolve();Q=a.consumer.resolve();Z=a.canonical.resolve()
git=lambda *v:subprocess.check_output(["git","-C",str(L),*v])
assert git("rev-parse","HEAD^{tree}").decode().strip()==a.tree
assert [l[7:] for l in git("cat-file","-p","HEAD").decode().splitlines() if l.startswith("parent ")]==[B]
assert git("status","--porcelain")==b""
fixture=L/"packages/tria-web/test/r106-tga-rgb555.test.mjs";corpus=L/"crates/tria/tests/r106-tga-rgb555.tsv";guard=L/"scripts/verify-r106-tga-rgb555.py"
assert sha(fixture.read_bytes())==F and sha(corpus.read_bytes())==C and sha(guard.read_bytes())==G
assert Z.stat().st_size==3475164 and sha(Z.read_bytes())==CAN
pkg=Q/"node_modules/@tria-rs/web";assert pkg.is_dir();assert json.loads((Q/"package.json").read_text())["type"]=="module"
members={}
with tarfile.open(Z) as t:
    ms=t.getmembers();assert len(ms)==70 and len({m.name for m in ms})==70
    for m in ms:
        assert m.isfile() and m.name.startswith("package/") and ".." not in Path(m.name).parts
        n=m.name.removeprefix("package/");b=t.extractfile(m).read()
        assert (pkg/n).read_bytes()==b
        members[n]=sha(b)
assert set(members)=={v.relative_to(pkg).as_posix() for v in pkg.rglob("*") if v.is_file()}
for n in ["wasm/BUILD_BINDING.json","wasm/tria_wasm_bg.wasm","wasm/tria_wasm_gpu_bg.wasm","wasm/tria_wasm.js","wasm/tria_wasm_gpu.js"]:
    assert sha((L/"packages/tria-web"/n).read_bytes())==members[n]
E.mkdir(parents=True,exist_ok=False)
(E/"origin.json").write_text(json.dumps({"base":B,"checkout":git("rev-parse","HEAD").decode().strip(),"tree":a.tree,"fixture":F,"corpus":C,"guard":G,"installed":I,"canonical":CAN,"canonicalMembers":members},sort_keys=True)+"\n")
src=fixture.read_text()
for x,y in [("../src/index.ts","@tria-rs/web"),("../src/gpu.ts","@tria-rs/web/gpu"),("../wasm/tria_wasm_bg.wasm","./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"),("../wasm/tria_wasm_gpu_bg.wasm","./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"),("../../../crates/tria/tests/r106-tga-rgb555.tsv","./r106-tga-rgb555.tsv")]:
    assert src.count(x)==1;src=src.replace(x,y)
assert sha(src.encode())==I
inst=Q/"r106-tga-rgb555.test.mjs";ci=Q/"r106-tga-rgb555.tsv"
assert not inst.exists() and not ci.exists()
inst.write_text(src);ci.write_bytes(corpus.read_bytes())
(E/"source-fixture.mjs").write_bytes(fixture.read_bytes());(E/"installed-fixture.mjs").write_bytes(inst.read_bytes());(E/"corpus.tsv").write_bytes(corpus.read_bytes())
for label,js in [("source",fixture),("installed",inst)]:
    stdout,stderr,exitfile=(E/(label+x) for x in (".stdout",".stderr",".exit"))
    with stdout.open("wb") as so,stderr.open("wb") as se:
        cp=subprocess.run(["node","--test","--test-reporter=tap",str(js)],cwd=js.parent,stdout=so,stderr=se)
    exitfile.write_text(str(cp.returncode)+"\n")
    with (E/(label+".receipt.json")).open("wb") as so:
        subprocess.run(["python3",str(guard),"--repo",str(L),"--scope","web","--phase","old","--stdout",str(stdout),"--stderr",str(stderr),"--exit",str(exitfile)],check=True,stdout=so)
a,b=(json.loads((E/(n+".receipt.json")).read_text()) for n in ("source","installed"))
assert a["rawMarkerRows"]==b["rawMarkerRows"] and a["webRows"]==b["webRows"]==44 and a["oldValues"]==b["oldValues"]==28
(E/"joined.json").write_text(json.dumps({"status":"PASS","sourceInstalledLiteralExact":True,"markerSHA256":a["markerSha256"],"rows":44,"old":28},sort_keys=True)+"\n")
assert git("status","--porcelain")==b""
names=sorted(p.relative_to(E).as_posix() for p in E.rglob("*") if p.is_file())
(E/"SHA256SUMS").write_text("".join(f"{sha((E/n).read_bytes())}  {n}\n" for n in names))

