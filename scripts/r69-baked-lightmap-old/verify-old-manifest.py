#!/usr/bin/env python3
"""Fail-closed actual R69 old native scope, literal source/test lineage and complete raw."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

H=Path(__file__).resolve().parent
P=runpy.run_path(str(H/"verify-r69-gpu-baked-lightmap.py"))
PREFIX="scripts/r69-baked-lightmap-old/"
TESTS=(
    "crates/tria-wgpu/tests/r69_gpu_baked_lightmap_desired.rs",
    "crates/tria-wgpu/tests/r69_gpu_baked_lightmap_legacy.rs",
    "crates/tria-wgpu/tests/r69_gpu_baked_lightmap_support/mod.rs",
)
# All direct native renderer source roots, not just the code around the proposed API.
CRATES=("tria-camera","tria-geometry","tria-math","tria-render","tria-scene","tria-shadows","tria-splats","tria-wgpu")
EXPLICIT=("Cargo.toml","Cargo.lock","rust-toolchain.toml","crates/tria-wgpu/Cargo.lock",
          "crates/tria-render/tests/r63_baked_lightmap_support/mod.rs",
          "crates/tria-render/tests/r63_cpu_baked_lightmap_desired.rs",
          "crates/tria-render/tests/r63_cpu_baked_lightmap_legacy.rs")
HELPERS=tuple(PREFIX+n for n in ("run-lane.sh","verify-old-manifest.py","verify-r69-gpu-baked-lightmap.py",
                                "self-test-verifier.py","source-and-helper.paths"))
PRIMARY_SHA="0c27f39644db5c3164001335eff16902cf0c0d04bc0312267a66c7fc140acb23"
SYNTHETIC_SHA="b9266906f23466fae9cd68883703d5339c3cd3b81b9738447457edce4389dfc0"
STEMS=("identity-check","source-check","synthetic","cpu","gpu","desired","guard")
HEX40=re.compile(r"[0-9a-f]{40}")
HEX64=re.compile(r"[0-9a-f]{64}")

def need(ok,why):
    if not ok:raise AssertionError(why)

def sha(b):return hashlib.sha256(b).hexdigest()

def row(b):return dict(bytes=len(b),sha256=sha(b))

def dump(r):return (json.dumps(r,sort_keys=True,indent=2)+"\n").encode()

def git(source,*a):
    return subprocess.check_output(["git","-C",str(source),*a],
                                   env={**os.environ,"GIT_SHALLOW_FILE":"/dev/null"})

def hashes(root):
    files={}
    for p in root.rglob("*"):
        need(not p.is_symlink(),"no evidence symlinks")
        if p.is_dir():continue
        need(p.is_file(),"regular evidence files")
        n=p.relative_to(root).as_posix()
        need(n not in files and n!="scope-manifest.json","fresh exact manifest")
        files[n]=row(p.read_bytes())
    return dict(sorted(files.items()))

def expected_paths(source,base):
    roots=[f"crates/{n}/src" for n in CRATES]+["crates/tria-wgpu/shaders"]
    sources=set(git(source,"ls-tree","-r","--name-only",base,"--",*roots).decode().splitlines())
    sources.update(EXPLICIT)
    sources.update(f"crates/{n}/Cargo.toml" for n in CRATES)
    need(not (sources&set(TESTS)) and not (sources&set(HELPERS)), "product/test/helper paths distinct")
    return set(sources),set(TESTS),set(HELPERS)

def parse_pins(b):
    ns=[];rs={}
    for l in b.decode().splitlines():
        digest,n=l.split("  ",1);p=Path(n)
        need(HEX64.fullmatch(digest) and n and n not in rs and not p.is_absolute() and ".." not in p.parts and
             p.as_posix()==n,"strict literal source pin row")
        ns.append(n);rs[n]=digest
    need(ns==sorted(ns) and b==("".join(f"{rs[n]}  {n}\n" for n in ns)).encode(),"literal sorted pin framing")
    return ns,rs

def source_proof(root,source,pins):
    identity=(root/"source-identity.txt").read_text()
    keys=("helper","test","testTree","base","baseTree")
    ls=identity.splitlines()
    need(len(ls)==len(keys) and identity.endswith("\n") and
         all(x.startswith(k+"=") and HEX40.fullmatch(x[len(k)+1:]) for k,x in zip(keys,ls)),"exact source identity")
    need(identity==(root/"expected-source.txt").read_text() and (root/"identity-check.log").read_bytes()==b"",
         "actual expected identity match")
    v=dict(x.split("=",1) for x in ls);tree=(root/"helper-tree.txt").read_text()
    need(tree.endswith("\n") and HEX40.fullmatch(tree[:-1]),"helper tree")
    g=lambda *a:git(source,*a)
    need(g("rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD^^","HEAD~2^{tree}").decode().splitlines()==
         [v["helper"],tree.strip(),v["test"],v["testTree"],v["base"],v["baseTree"]],"direct exact helper/test/base Git identities")
    for c,p in ((v["helper"],v["test"]),(v["test"],v["base"])):
        need([l for l in g("cat-file","-p",c).decode().splitlines() if l.startswith("parent ")]==["parent "+p],"sole direct parent")
    product,tests,helpers=expected_paths(source,v["base"])
    b=pins.read_bytes();ns,rs=parse_pins(b)
    need(set(ns)==product|tests|helpers and (root/"source-pins.sha256").read_bytes()==b,
         "complete exact native source/test/helper pin domain")
    need((H/"source-and-helper.paths").read_bytes()==("\n".join(ns)+"\n").encode(),"exact checked path inventory")
    for n,d in rs.items():
        payload=g("show",v["helper"]+":"+n)
        need(sha(payload)==d and (source/n).read_bytes()==payload,"literal exact current source "+n)
        if n in product:
            need(g("show",v["base"]+":"+n)==payload==g("show",v["test"]+":"+n),"existing native product unchanged in old fixture "+n)
        elif n in tests:
            need(g("show",v["test"]+":"+n)==payload and n not in g("ls-tree","-r","--name-only",v["base"],"--",n).decode().splitlines(),
                 "new test-only source "+n)
    need((root/"source-check.log").read_text()=="".join(n+": OK\n" for n in ns),"literal all current pin checks")
    need(sha((H/"verify-r69-gpu-baked-lightmap.py").read_bytes())==PRIMARY_SHA and
         sha((H/"self-test-verifier.py").read_bytes())==SYNTHETIC_SHA,"immutable primary and pure guards")
    return dict(source=v,helperTree=tree.strip(),sourcePinsSha256=sha(b),sourcePinsCount=len(ns),
                productPaths=len(product),testPaths=len(tests),helperPaths=len(helpers))

def compile_red(log):
    # JSON Cargo diagnostics distinguish precise missing API from loader,
    # syntax, dependency or unrelated test errors. Any extra error fails closed.
    errors=[];finished=[]
    for line in log.splitlines():
        try:m=json.loads(line)
        except json.JSONDecodeError:continue
        if not isinstance(m,dict):continue
        if m.get("reason")=="build-finished":finished.append(m.get("success"))
        if m.get("reason")!="compiler-message":continue
        v=m["message"]
        if v.get("level")!="error":continue
        target=m.get("target",{});package=m.get("package_id","")
        need(target.get("name")=="r69_gpu_baked_lightmap_desired" and "tria-wgpu" in package,
             "only desired old API target can compile-red")
        code=(v.get("code") or {}).get("code")
        spans=[s for s in v.get("spans",[]) if s.get("is_primary")]
        need(spans and all(s["file_name"].endswith("r69_gpu_baked_lightmap_desired.rs") for s in spans),
             "only desired source missing API primary spans")
        errors.append(dict(code=code,message=v["message"],spans=[dict(file=s["file_name"],line=s["line_start"]) for s in spans]))
    need(finished==[False] and sorted(e["code"] for e in errors)==["E0432","E0599"],"exact two old missing API diagnostics")
    imports=next(e["message"] for e in errors if e["code"]=="E0432")
    method=next(e["message"] for e in errors if e["code"]=="E0599")
    need("unresolved import" in imports and all(n in imports for n in
         ("GpuBakedLightmap","GpuBakedLightmapFallback","GpuBakedLightmapStatus")) and
         "no method named" in method and "render_to_rgba_with_baked_lightmaps" in method,
         "exact proposed native API missing, not a setup failure")
    return dict(exact=True,errors=errors,buildFinished=False)

def verify(root,source,pins,files):
    cpu,gpu=P["path_inventory"]()
    raw={f"cpu-raw/{n}" for n in cpu}|{f"gpu-raw/{n}" for n in gpu}
    meta={f"{s}.{e}" for s in STEMS for e in ("log","exit")}
    meta|={"expected-source.txt","source-identity.txt","helper-tree.txt","source-pins.sha256",
           "icd-path.txt","icd.sha256","icd.json","rustc.txt","cargo.txt","mesa.txt","verified.json","terminal.txt"}
    need(len(raw)==393 and len(meta)==26 and set(files)==raw|meta and len(files)==419,"complete actual native scope")
    exits={n:(root/f"{n}.exit").read_text() for n in STEMS}
    need(exits=={n:"101\n" if n in ("gpu","desired") else "0\n" for n in STEMS},"exact expected old selected exits")
    identity=source_proof(root,source,pins)
    need((root/"synthetic.log").read_text()=="R69_BAKED_SYNTHETIC_PASS positives=5 negatives=12; not native evidence\n",
         "actual pure invented controls explicitly non-native")
    need((root/"terminal.txt").read_text()=="R69_BAKED_OLD cpu=0 gpu=101 desired=101 guard=0\n","exact actual old terminal")
    rustc,cargo=(root/"rustc.txt").read_text(),(root/"cargo.txt").read_text()
    need(rustc.startswith("rustc 1.101.0 ") and "release: 1.101.0\n" in rustc and cargo.startswith("cargo 1.101.0 "),
         "actual pinned toolchain")
    icd=(root/"icd-path.txt").read_text().strip()
    need(icd.startswith("/usr/share/vulkan/icd.d/lvp_icd") and icd.endswith(".json") and
         (root/"icd.sha256").read_text()==f"{sha((root/'icd.json').read_bytes())}  {icd}\n","actual software Vulkan ICD")
    need(all(k in (root/"mesa.txt").read_text() for k in ("mesa-vulkan-drivers","libvulkan1","libgl1-mesa-dri")),
         "actual Mesa package inventory")
    desired=compile_red((root/"desired.log").read_text())
    c=P["read_raw"](root/"cpu-raw",cpu)
    g=P["read_raw"](root/"gpu-raw",gpu)
    cp=P["cpu_verify"]((root/"cpu.log").read_text(),0,c)
    gp=P["gpu_verify"]((root/"gpu.log").read_text(),101,g,"old")
    primary=dict(verified=True,phase="old",cpu=cp,gpu=gp,counts={"cpu":120,"gpu":273},
                 raw={k:{n:P["byte_row"](b) for n,b in sorted(v.items())} for k,v in (("cpu",c),("gpu",g))},
                 qualification="Actual native per-backend full bytes and independently authored Lambertian emission references; no cross-backend byte equality, physical device performance, or general Three.js parity.")
    b=(root/"verified.json").read_bytes()
    need(b==dump(primary) and (root/"guard.log").read_text()=="R69_BAKED_INDEPENDENT_PASS old 22 393\n",
         "literal independent complete primary replay")
    need((cp["cases"],cp["positive"],cp["healthy"],gp["cases"],gp["oldRed"],gp["legacyFallbackPositive"],gp["zeroControls"],gp["mipControls"])==
         (15,11,4,45,22,11,12,3),"actual target and control counts")
    need(sum(files[n]["bytes"] for n in raw)==14487552,"all complete RGBA/depth payload bytes")
    return dict(**identity,rawCount=393,rawBytes=14487552,cpuRaw=120,gpuRaw=273,fullOldRed=22,
                primaryReceiptSha256=sha(b),cpu=cp,gpu={k:gp[k] for k in ("cases","fullTargets","legacyFallbackPositive","zeroControls","oldRed","rgba","adapters","mipControls")},
                desiredCompileRed=desired,qualification="Old executable native actual and independent source-only future API compile-red. No performance or physical GPU claim.")

def main():
    p=argparse.ArgumentParser()
    for k in ("root","source","pins","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    need(a.root.is_dir() and not a.root.is_symlink() and a.out==a.root/"scope-manifest.json" and not a.out.exists(),
         "fresh scoped evidence output")
    files={}
    try:
        files=hashes(a.root);r=dict(verified=True,complete=True,proof=verify(a.root,a.source,a.pins,files),files=files)
    except Exception as e:
        r=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_bytes(dump(r));print("R69_BAKED_OLD_MANIFEST",r["verified"],len(files))
    return 0 if r["verified"] else 1

if __name__=="__main__":raise SystemExit(main())
