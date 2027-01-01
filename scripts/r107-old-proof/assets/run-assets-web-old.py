#!/usr/bin/env python3
"""R107 asset OLD actual source and existing canonical installed proof; no build or install."""
import argparse,hashlib,json,os,pathlib,subprocess,sys,tarfile,runpy
from pathlib import Path
sys.dont_write_bytecode=True
B="0e579d037f6efdcce8376e1d4838f16261943333"
BT="10c59554dfed2a94ade304525ba84038a31d1d37"
F="41b5d626a3a6e82f2c01c92ecc9a3024e4dfc7255504b4bebe851f66e5842654"
C="f08695458233986bacffdac4d2ebb2f0e073f181c304209258b89cea72e99d29"
G="7653d90f8ae7d5049a0a5dd205ba877e97716d1fa6d82cbe01adba0fa0ad0aee"
I="4cae5a81b3ecf261e690d6a308d9d64b0cd008a1f072a8004592ff6b38d434da"
CAN="a7976ba5e3aecf23c6b56cbc1abd3155e50fc41e995ce061310a95c86b24ce47"
BINDING="5687a21b3cb0db7ed9abfb3b21093452e0d7130cd9df57d7a6f683fdcbbfdaac"
OLD="1727252f882ba39f6bbeba29c9f81853f66c333523ea8ece8dbbbcf6d37d5b83"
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
assert git("rev-parse","HEAD^{tree}").decode().strip()==a.tree
assert git("rev-parse",B+"^{tree}").decode().strip()==BT
assert [l[7:] for l in git("cat-file","-p","HEAD").decode().splitlines() if l.startswith("parent ")]==[B]
assert not git("status","--porcelain")
diff=git("diff","--name-status",B,"HEAD").decode().splitlines()
assert all(l.startswith("A\t") for l in diff)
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
assert sha(read(L/"packages/tria-web/wasm/BUILD_BINDING.json"))==BINDING
assert all(read(L/n)==git("show",B+":"+n) for n in WEB_REBUILD_FILES)
assert Z.stat().st_size==3480653 and sha(read(Z))==CAN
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
dump(E/"origin.json",{"base":B,"baseTree":BT,"checkout":git("rev-parse","HEAD").decode().strip(),"tree":a.tree,"fixture":F,"corpus":C,"guard":G,"installed":I,"canonical":CAN,"canonicalBytes":Z.stat().st_size,"canonicalMembers":members,"binding":binding})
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
        subprocess.run(["python3","-B",str(guard),"--repo",str(L),"--scope","web","--phase","old","--stdout",str(stdout),"--stderr",str(stderr),"--exit",str(exitfile)],check=True,stdout=so)
x,y=(json.loads((E/(n+".receipt.json")).read_text()) for n in ("source","installed"))
assert x["rawMarkerRows"]==y["rawMarkerRows"] and x["markerRows"]==y["markerRows"]==47
assert x["markerSha256"]==y["markerSha256"]==OLD and x["oldValues"]==y["oldValues"]==29
dump(E/"joined.json",{"status":"PASS","sourceInstalledLiteralExact":True,"markerSHA256":OLD,"rows":47,"old":29})
assert not git("status","--porcelain")
assert verify_current(L,names,require_tracked=True)==binding
assert sha(read(Z))==CAN and all(sha(read(pkg/n))==h for n,h in members.items())
files=sorted(q.relative_to(E).as_posix() for q in E.rglob("*") if q.is_file())
(E/"SHA256SUMS").write_text("".join(f"{sha(read(E/n))}  {n}\n" for n in files))
