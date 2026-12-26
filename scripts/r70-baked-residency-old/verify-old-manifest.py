#!/usr/bin/env python3
"""Exact full old native scope, actual resource/complete RGBA and source closure."""
import argparse,hashlib,json,os,re,runpy,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent
P=runpy.run_path(str(H/"verify-r70-baked-residency.py"))
need=P["need"];sha=P["sha"]
PREFIX="scripts/r70-baked-residency-old/"
CRATES=("tria","tria-animation","tria-assets","tria-audio","tria-camera","tria-extras",
        "tria-geometry","tria-lod","tria-math","tria-particles","tria-physics","tria-render",
        "tria-scene","tria-shader","tria-shadows","tria-splats","tria-text","tria-wgpu")
EXPLICIT=("AGENTS.md","Cargo.toml","Cargo.lock","rust-toolchain.toml",
          "crates/tria-wgpu/Cargo.lock","crates/tria-wgpu/README.md")
FIXTURE="crates/tria-wgpu/src/r70_baked_level_zero_residency_tests.rs"
REGISTRATION="crates/tria-wgpu/src/gpu.rs"
FIXTURE_SHA="799e49260e8efbb2c05a97e3a0e1040e6104ce310d14b795d693399d0a545fea"
GUARD_SHA="41975fbc2f5c9bbb1274af1f5dea7be760d1e69e29f5bf196a0a34d173a195a5"
SUFFIX=b'\n#[cfg(all(test, not(target_arch = "wasm32")))]\n#[path = "r70_baked_level_zero_residency_tests.rs"]\nmod r70_baked_level_zero_residency_tests;\n'
HELPERS=tuple(PREFIX+n for n in ("run-lane.sh","verify-old-manifest.py","verify-r70-baked-residency.py","self-test-verifier.py","source-and-helper.paths"))
STEMS=("identity-check","source-check","synthetic","gpu","guard")
def dump(r):return (json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
def file_row(b):return dict(bytes=len(b),sha256=sha(b))
def git(source,*a):
    return subprocess.check_output(["git","-C",str(source),*a],env={**os.environ,"GIT_SHALLOW_FILE":"/dev/null"})
def source_paths(source,base):
    roots=[f"crates/{n}/src" for n in CRATES]+["crates/tria-wgpu/shaders"]
    b=set(git(source,"ls-tree","-r","--name-only",base,"--",*roots).decode().splitlines())
    b.update(EXPLICIT);b.update(f"crates/{n}/Cargo.toml" for n in CRATES)
    need(REGISTRATION in b and FIXTURE not in b and not b&set(HELPERS),"exact native product closure")
    return b
def verify(root,source,pins,files):
    expected=(root/"expected-source.txt").read_text()
    actual=(root/"source-identity.txt").read_text()
    keys=("helper","test","testTree","base","baseTree")
    ls=actual.splitlines()
    need(actual==expected and actual.endswith("\n") and len(ls)==5 and all(x.startswith(k+"=") and
        re.fullmatch(r"[0-9a-f]{40}",x.split("=",1)[1]) for k,x in zip(keys,ls)),"exact source identity")
    need((root/"identity-check.log").read_bytes()==b"","literal identity match")
    v=dict(x.split("=",1) for x in ls);helper_tree=(root/"helper-tree.txt").read_text().strip();g=lambda *a:git(source,*a)
    need(re.fullmatch(r"[0-9a-f]{40}",helper_tree) and
         g("rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD^^","HEAD~2^{tree}").decode().splitlines()==
         [v["helper"],helper_tree,v["test"],v["testTree"],v["base"],v["baseTree"]],"direct helper, test, accepted source identities")
    need(v["baseTree"]=="086418123a95bc12842c2067e6c64dfe74f598d8","exact accepted R69 product tree")
    for c,p in ((v["helper"],v["test"]),(v["test"],v["base"])):
        need([l for l in g("cat-file","-p",c).decode().splitlines() if l.startswith("parent ")]==["parent "+p],"sole direct source parent")
    product=source_paths(source,v["base"])
    names=sorted(product|{FIXTURE}|set(HELPERS));b=pins.read_bytes()
    need((H/"source-and-helper.paths").read_bytes()==("\n".join(names)+"\n").encode(),"exact native source inventory")
    expected_pins=[]
    for n in names:
        current=g("show",v["helper"]+":"+n)
        need((source/n).read_bytes()==current,"exact checked source bytes "+n)
        expected_pins.append(sha(current)+"  "+n+"\n")
        if n==FIXTURE:
            need(sha(current)==FIXTURE_SHA and g("show",v["test"]+":"+n)==current,"exact frozen fixture")
        elif n==REGISTRATION:
            need(g("show",v["base"]+":"+n)+SUFFIX==current==g("show",v["test"]+":"+n),"only exact cfg test module registration")
        elif n in product:
            need(g("show",v["base"]+":"+n)==current==g("show",v["test"]+":"+n),"unchanged exact native product "+n)
    need(b=="".join(expected_pins).encode()==(root/"source-pins.sha256").read_bytes(),"exact current source pin hashes")
    need((root/"source-check.log").read_text()=="".join(n+": OK\n" for n in names),"all actual source check rows")
    need(sha((H/"verify-r70-baked-residency.py").read_bytes())==GUARD_SHA,"frozen independent guard")
    raw_names={"raw/"+n for n in P["names"]()}
    meta={f"{s}.{e}" for s in STEMS for e in ("log","exit")}
    meta|={"expected-source.txt","source-identity.txt","helper-tree.txt","source-pins.sha256","icd-path.txt",
           "icd.sha256","icd.json","rustc.txt","cargo.txt","mesa.txt","verified.json","terminal.txt"}
    need(len(raw_names)==180 and len(meta)==22 and set(files)==raw_names|meta and len(files)==202,"complete exact actual old inventory")
    need({n:(root/f"{n}.exit").read_text() for n in STEMS}=={n:"101\n" if n=="gpu" else "0\n" for n in STEMS},"actual expected guarded old exits")
    need((root/"synthetic.log").read_text()=="R70_BAKED_MIP_SYNTHETIC_PASS positives=2 negatives=8; invented evidence only\n","pure invented parser controls")
    need((root/"terminal.txt").read_text()=="R70_BAKED_MIP_OLD gpu=101 guard=0\n","literal expected actual old terminal")
    rustc,cargo=(root/"rustc.txt").read_text(),(root/"cargo.txt").read_text()
    need(rustc.startswith("rustc 1.101.0 ") and "release: 1.101.0\n" in rustc and cargo.startswith("cargo 1.101.0 "),"actual pinned toolchain")
    icd=(root/"icd-path.txt").read_text().strip()
    need(icd.startswith("/usr/share/vulkan/icd.d/lvp_icd") and icd.endswith(".json") and
         (root/"icd.sha256").read_text()==f"{sha((root/'icd.json').read_bytes())}  {icd}\n","actual LVP software Vulkan descriptor")
    need(all(k in (root/"mesa.txt").read_text() for k in ("mesa-vulkan-drivers","libvulkan1","libgl1-mesa-dri")),"actual Mesa inventory")
    r=P["verify"]((root/"gpu.log").read_text(),101,P["read"](root/"raw"),"old")
    need((root/"verified.json").read_bytes()==dump(r) and
         (root/"guard.log").read_text()=="R70_BAKED_MIP_INDEPENDENT_PASS old 8 180\n","complete old native independent replay")
    need(sum(files[n]["bytes"] for n in raw_names)==180*96*96*4,"all complete actual RGBA byte count")
    return dict(source=v,helperTree=helper_tree,sourcePinsCount=len(names),sourcePinsSha256=sha(b),
                nativeProductPaths=len(product),exactOldRed=8,rawCount=180,rawBytes=180*96*96*4,
                primaryReceiptSha256=sha((root/"verified.json").read_bytes()),
                qualification="Exact descriptor and same-Arc lifecycle on actual native software Vulkan; logical bytes only, no physical allocation or speed claim.")
def main():
    p=argparse.ArgumentParser()
    for k in ("root","source","pins","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    need(a.root.is_dir() and not a.root.is_symlink() and a.out==a.root/"scope-manifest.json" and not a.out.exists(),"fresh complete scoped manifest")
    files={}
    try:
        for p in a.root.rglob("*"):
            need(not p.is_symlink(),"no evidence symlinks")
            if p.is_dir():continue
            need(p.is_file(),"regular evidence")
            files[p.relative_to(a.root).as_posix()]=file_row(p.read_bytes())
        files=dict(sorted(files.items()))
        r=dict(verified=True,complete=True,proof=verify(a.root,a.source,a.pins,files),files=files)
    except Exception as e:
        r=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_bytes(dump(r));print("R70_BAKED_MIP_OLD_MANIFEST",r["verified"],len(files))
    return 0 if r["verified"] else 1
if __name__=="__main__":raise SystemExit(main())
