#!/usr/bin/env python3
"""R107 asset NEW actual current source and canonical installed proof; no build or install."""
import argparse,hashlib,json,os,pathlib,subprocess,sys,tarfile,runpy
from pathlib import Path
sys.dont_write_bytecode=True
B="0e579d037f6efdcce8376e1d4838f16261943333"
BT="10c59554dfed2a94ade304525ba84038a31d1d37"
F="41b5d626a3a6e82f2c01c92ecc9a3024e4dfc7255504b4bebe851f66e5842654"
C="f08695458233986bacffdac4d2ebb2f0e073f181c304209258b89cea72e99d29"
G="7653d90f8ae7d5049a0a5dd205ba877e97716d1fa6d82cbe01adba0fa0ad0aee"
I="4cae5a81b3ecf261e690d6a308d9d64b0cd008a1f072a8004592ff6b38d434da"
PRODUCT="03a51d13f1a0235d1cb7890b39fe23887aa03c04acd6a5f045fc836cf9a59bbe"
CONTROLS="571c3e400a52e1eab32dfef0ae7e69aa60367feb352a4a455bf7c6f8c96eac5a"
JOIN="a8ff60236a895c85d828481e7fd44fd9b0485460c5f16cf85ac8cf7c45e16ce3"
TREE="175416396e9e729555469f78f3e510298540edb9"
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(q):
    assert q.is_file() and not q.is_symlink() and q.resolve()==q
    return q.read_bytes()
def dump(q,v):q.write_text(json.dumps(v,sort_keys=True,separators=(",",":"))+"\n")
p=argparse.ArgumentParser(description=__doc__)
for n in ("lane","consumer","canonical","out"):p.add_argument("--"+n,required=True,type=Path)
p.add_argument("--tree",required=True)
a=p.parse_args();L=a.lane.resolve();Q=a.consumer.resolve();Z=a.canonical.resolve();E=a.out.resolve()
def git(*v):
    return subprocess.check_output(["git","-C",str(L),*v],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"})
assert git("rev-parse","HEAD^{tree}").decode().strip()==a.tree==TREE
assert git("rev-parse",B+"^{tree}").decode().strip()==BT
assert [l[7:] for l in git("cat-file","-p","HEAD").decode().splitlines() if l.startswith("parent ")]==[B]
status=git("status","--porcelain").decode().splitlines()
diff=git("diff","--name-status",B,"HEAD").decode().splitlines()
assert len(diff)==9 and "M\tcrates/tria-assets/src/gltf/mod.rs" in diff
assert sha(read(L/"crates/tria-assets/src/gltf/mod.rs"))==PRODUCT
helper=Path(__file__).resolve().parent
assert sha(read(helper/"old-controls.json"))==CONTROLS and sha(read(helper/"verify-assets-old-new-join.py"))==JOIN
fixture=L/"packages/tria-web/test/r107-escaped-data-uri.test.mjs";corpus=L/"crates/tria/tests/r107-escaped-data-uri.tsv";guard=L/"scripts/verify-r107-escaped-data-uri.py"
for src,h in ((fixture,F),(corpus,C),(guard,G)):
    assert sha(read(src))==h and "A\t"+src.relative_to(L).as_posix() in diff
sys.path.insert(0,str(L/"scripts"))
from artifact_inputs import WEB_REBUILD_FILES
from web_sources import verify_current
from package import project
names={n for n,_ in project(L)}
binding=verify_current(L,names,require_tracked=True)
assert binding["mode"]=="fresh_build" and len(binding["inputs"]["files"])==466 and len(binding["outputs"])==11
assert binding["inputs"]["files"]["crates/tria-assets/src/gltf/mod.rs"]==PRODUCT
assert all(line.startswith(" M ") and line[3:] in WEB_REBUILD_FILES for line in status)
assert not git("diff","--cached","--name-only")
assert status  # Actual accepted compiler-input change must have a fresh binding.
CAN=sha(read(Z))
pkg=Q/"node_modules/@tria-rs/web"
assert pkg.is_dir() and json.loads(read(Q/"package.json"))["type"]=="module"
members={}
with tarfile.open(Z) as t:
    ms=t.getmembers();assert len(ms)==len({m.name for m in ms})==70
    for m in ms:
        assert m.isfile() and m.name.startswith("package/") and ".." not in Path(m.name).parts
        n=m.name.removeprefix("package/");b=t.extractfile(m).read();assert read(pkg/n)==b
        members[n]=sha(b)
        if not n.startswith("dist/"):assert read(L/"packages/tria-web"/n)==b
assert set(members)=={v.relative_to(pkg).as_posix() for v in pkg.rglob("*") if v.is_file()}
for n in ("wasm/BUILD_BINDING.json","wasm/tria_wasm_bg.wasm","wasm/tria_wasm_gpu_bg.wasm","wasm/tria_wasm.js","wasm/tria_wasm_gpu.js"):
    assert sha(read(L/"packages/tria-web"/n))==members[n]
assert not E.exists();E.mkdir(parents=True)
dump(E/"origin.json",{"base":B,"baseTree":BT,"checkout":git("rev-parse","HEAD").decode().strip(),"tree":a.tree,"fixture":F,"corpus":C,"guard":G,"installed":I,"product":PRODUCT,"canonical":CAN,"canonicalBytes":Z.stat().st_size,"canonicalMembers":members,"binding":binding})
g=runpy.run_path(str(guard));s=read(fixture);b=g["installed"](s)
assert sha(b)==I
inst=Q/"r107-escaped-data-uri.test.mjs";ci=Q/"r107-escaped-data-uri.tsv"
assert not inst.exists() and not ci.exists()
inst.write_bytes(b);ci.write_bytes(read(corpus))
(E/"source-fixture.mjs").write_bytes(s);(E/"installed-fixture.mjs").write_bytes(b);(E/"corpus.tsv").write_bytes(read(corpus))
for label,js in (("source",fixture),("installed",inst)):
    stdout,stderr,exitfile=(E/(label+x) for x in (".stdout",".stderr",".exit"))
    with stdout.open("wb") as so,stderr.open("wb") as se:
        cp=subprocess.run(["node","--test","--test-reporter=tap",str(js)],cwd=js.parent,stdout=so,stderr=se)
    exitfile.write_text(str(cp.returncode)+"\n")
    with (E/(label+".receipt.json")).open("wb") as so:
        subprocess.run(["python3","-B",str(guard),"--repo",str(L),"--scope","web","--phase","green","--stdout",str(stdout),"--stderr",str(stderr),"--exit",str(exitfile)],check=True,stdout=so)
x,y=(json.loads((E/(n+".receipt.json")).read_text()) for n in ("source","installed"))
assert x["rawMarkerRows"]==y["rawMarkerRows"] and x["markerRows"]==y["markerRows"]==47
assert x["markerSha256"]==y["markerSha256"] and x["oldValues"]==y["oldValues"]==0
with (E/"joined.json").open("wb") as so:
    subprocess.run(["python3","-B",str(helper/"verify-assets-old-new-join.py"),"--scope","web","--controls",str(helper/"old-controls.json"),
                    "--first",str(E/"source.receipt.json"),"--second",str(E/"installed.receipt.json")],
                   check=True,stdout=so)
assert git("status","--porcelain").decode().splitlines()==status
assert verify_current(L,names,require_tracked=True)==binding
assert sha(read(Z))==CAN and all(sha(read(pkg/n))==h for n,h in members.items())
files=sorted(q.relative_to(E).as_posix() for q in E.rglob("*") if q.is_file())
(E/"SHA256SUMS").write_text("".join(f"{sha(read(E/n))}  {n}\n" for n in files))
