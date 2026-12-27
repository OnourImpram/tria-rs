#!/usr/bin/env python3
"""Pin exact accepted regressions, canonical test-only native source and helper."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
BASE="860977d59977eb43b973dde5b2b6e5995aa0b95c"
BASE_TREE="fd949c44a2362553485cae86de718d832626a163"
TEST="a7a4923eb165f427b27b9c55055a26b60f91ec64"
TEST_TREE="2afcc2ff2b523959bb059eafebf3351a3fc7ac91"
TEST_NATIVE_DIGEST="861871ed83170bdc20aadafd894f09b349738a8af16c0236e58398aebff6f188"
TEST_NATIVE_COUNT=574
FIXTURE="crates/tria-geometry/tests/r78_uv_chart_tangents.rs"
TEST_FIXTURE="f5034d0acdbf5236b5cf11442f9e937bd104bc2096137c7aca43c19f858e417f"
NATIVE_ROOTS=["Cargo.toml","Cargo.lock"]+["crates/"+v for v in ("tria","tria-animation","tria-assets","tria-audio","tria-camera","tria-extras","tria-geometry","tria-lod","tria-math","tria-particles","tria-physics","tria-render","tria-scene","tria-shader","tria-shadows","tria-splats","tria-text")]
def H(raw):return hashlib.sha256(raw).hexdigest()
def row(b):return {"bytes":len(b),"sha256":H(b)}
def need(v,msg):
    if not v:raise AssertionError(msg)
def pin(root,out):
    def git(*a):return subprocess.check_output(["git","-C",str(root),*a])
    def lineage(v):return git("show","-s","--format=%H %T %P",v).decode().split()
    head=lineage("HEAD");base=lineage(BASE);test=lineage(TEST)
    need(base[:2]==[BASE,BASE_TREE] and test==[TEST,TEST_TREE,BASE] and head[2:]==[TEST],"exact accepted/test/helper lineage")
    need(head[0]==os.environ.get("GITHUB_SHA",head[0]) and not git("status","--porcelain","--untracked-files=no"),"exact clean event source")
    native=git("ls-tree","-r",BASE,"--",*NATIVE_ROOTS)
    need(len(native.splitlines())==560 and H(native)=="aef91cfdf22217716c91c87092b03a6e2498012df46d88a401299e952c91fad2","accepted complete native closure")
    current=git("ls-tree","-r",TEST,"--",*NATIVE_ROOTS)
    need(len(current.splitlines())==TEST_NATIVE_COUNT and H(current)==TEST_NATIVE_DIGEST and current==git("ls-tree","-r","HEAD","--",*NATIVE_ROOTS),"exact canonical native helper closure")
    need(not git("diff","--name-only",BASE,TEST,"--","crates/tria-geometry/src","crates/tria-math/src"),"old tangent implementation and math unchanged")
    f=(root/FIXTURE).read_bytes()
    need(H(f)==TEST_FIXTURE and len(f)==8806 and git("rev-parse",TEST+":"+FIXTURE).decode().strip()=="16192195bfef7ce6dbbde4468e12a4e117bac490","frozen exact original fixture")
    need(git("show",TEST+":"+FIXTURE)==f and f.splitlines()[124].strip()==b'assert_eq!(observed.as_slice(), expected, "R78 tangent chart direction/hand: {case}");',"exact original intentional assertion span")
    paths=["crates/tria-geometry/src/tangent.rs","crates/tria-geometry/src/mesh.rs","crates/tria-geometry/src/lib.rs","crates/tria-math/src/vec3.rs","crates/tria/tests/v04_integration.rs",FIXTURE]
    direct={p:row((root/p).read_bytes()) for p in paths};need(all((root/p).read_bytes()==git("show",TEST+":"+p) for p in paths),"direct exact raw source files")
    need(direct[paths[0]]["sha256"]=="9b4792e6ff4a0fd8d1827edcfbd6182083bf5bfa2cdb93e86a6430256de948ff","old implementation pin")
    out.write_text(json.dumps({"head":head,"test":test,"base":base,"nativeCount":TEST_NATIVE_COUNT,"nativeSHA256":H(current),"baseNativeCount":560,"baseNativeSHA256":H(native),"direct":direct},indent=2,sort_keys=True)+"\n")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();pin(a.root.resolve(),a.out.resolve())
