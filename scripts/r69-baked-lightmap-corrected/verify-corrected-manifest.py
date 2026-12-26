#!/usr/bin/env python3
"""Fail-closed current source + all429 current native raw + literal admitted old proof."""
import argparse,hashlib,json,os,re,runpy,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent
P=runpy.run_path(str(H/"verify-r69-gpu-baked-lightmap.py"))
S=runpy.run_path(str(H/"verify-r69-baked-supplement.py"))
O=runpy.run_path(str(H/"replay-old.py"))
need=P["need"]
sha=P["sha"]
row=P["byte_row"]
PREFIX="scripts/r69-baked-lightmap-corrected/"
CRATES=("tria-camera","tria-geometry","tria-math","tria-render","tria-scene","tria-shadows","tria-splats","tria-wgpu")
EXPLICIT=("Cargo.toml","Cargo.lock","rust-toolchain.toml","crates/tria-wgpu/Cargo.lock",
          "crates/tria-render/tests/r63_baked_lightmap_support/mod.rs","crates/tria-render/tests/r63_cpu_baked_lightmap_desired.rs",
          "crates/tria-render/tests/r63_cpu_baked_lightmap_legacy.rs")
TESTS=tuple("crates/tria-wgpu/tests/"+n for n in ("r69_gpu_baked_lightmap_desired.rs","r69_gpu_baked_lightmap_legacy.rs",
        "r69_gpu_baked_lightmap_support/mod.rs","r69_gpu_baked_lightmap_supplement.rs"))
HELPERS=tuple(PREFIX+n for n in ("run-lane.sh","verify-corrected-manifest.py","verify-r69-gpu-baked-lightmap.py",
    "verify-r69-baked-supplement.py","self-test-verifier.py","replay-old.py","source-and-helper.paths"))
STEMS=("identity-check","source-check","synthetic","prior-guard","pure","cpu","gpu","guard",
       "supplement","supplement-guard","legacy")
PRIMARY_SHA="0c27f39644db5c3164001335eff16902cf0c0d04bc0312267a66c7fc140acb23"

def dump(r):return (json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
def git(source,*a):
    return subprocess.check_output(["git","-C",str(source),*a],env={**os.environ,"GIT_SHALLOW_FILE":"/dev/null"})

def paths(source,product):
    roots=[f"crates/{n}/src" for n in CRATES]+["crates/tria-wgpu/shaders"]
    out=set(git(source,"ls-tree","-r","--name-only",product,"--",*roots).decode().splitlines())
    out.update(EXPLICIT);out.update(f"crates/{n}/Cargo.toml" for n in CRATES)
    out.update(TESTS);out.update(HELPERS)
    return sorted(out)

def verify(root,source,old_source,pins,files):
    keys=("helper","product","productTree")
    literal=(root/"source-identity.txt").read_text()
    vals=literal.splitlines()
    need(len(vals)==3 and literal.endswith("\n") and all(v.startswith(k+"=") and
         re.fullmatch(r"[0-9a-f]{40}",v.split("=",1)[1]) for k,v in zip(keys,vals)),"exact normalized source identity")
    ids=dict(v.split("=",1) for v in vals)
    need(literal==(root/"expected-source.txt").read_text() and (root/"identity-check.log").read_bytes()==b"","source identity exact")
    helper_tree=(root/"helper-tree.txt").read_text().strip()
    g=lambda *a:git(source,*a)
    need(g("rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}").decode().splitlines()==
         [ids["helper"],helper_tree,ids["product"],ids["productTree"]],"direct current helper/product Git")
    need([l for l in g("cat-file","-p",ids["helper"]).decode().splitlines() if l.startswith("parent ")]==
         ["parent "+ids["product"]],"sole direct product parent")
    names=paths(source,ids["product"])
    need((H/"source-and-helper.paths").read_bytes()==("\n".join(names)+"\n").encode(),"exact complete current source inventory")
    declared=pins.read_bytes()
    expected=[]
    for n in names:
        b=g("show",ids["helper"]+":"+n)
        need((source/n).read_bytes()==b,"current direct bytes "+n)
        if n not in HELPERS:need(g("show",ids["product"]+":"+n)==b,"helper has no product/test changes "+n)
        expected.append(sha(b)+"  "+n+"\n")
    need(declared=="".join(expected).encode()==(root/"source-pins.sha256").read_bytes(),"exact all current source pins")
    need((root/"source-check.log").read_text()=="".join(n+": OK\n" for n in names),"complete actual hash check")
    need(sha((H/"verify-r69-gpu-baked-lightmap.py").read_bytes())==PRIMARY_SHA,"immutable primary oracle bytes")
    need(all((root/f"{s}.exit").read_text()=="0\n" for s in STEMS),"all exact selected and independent guard exits")
    need((root/"synthetic.log").read_text()=="R69_BAKED_SYNTHETIC_PASS positives=5 negatives=12; not native evidence\n","guard pure synthetic only")
    prior=O["replay"](root/"prior",old_source)
    need((root/"prior-replayed.json").read_bytes()==dump(prior) and
         (root/"prior-guard.log").read_text()=="R69_BAKED_OLD_LITERAL_REPLAY_PASS 419 393 22\n","old original exact replay")
    rustc,cargo=(root/"rustc.txt").read_text(),(root/"cargo.txt").read_text()
    need(rustc.startswith("rustc 1.101.0 ") and "release: 1.101.0\n" in rustc and cargo.startswith("cargo 1.101.0 "),"actual pinned compiler")
    icd=(root/"icd-path.txt").read_text().strip()
    need(icd.startswith("/usr/share/vulkan/icd.d/lvp_icd") and icd.endswith(".json") and
         (root/"icd.sha256").read_text()==f"{sha((root/'icd.json').read_bytes())}  {icd}\n","actual software Vulkan ICD")
    need(all(k in (root/"mesa.txt").read_text() for k in ("mesa-vulkan-drivers","libvulkan1","libgl1-mesa-dri")),"actual package inventory")
    pure=(root/"pure.log").read_text()
    need(all(pure.count("test baked_lightmap::tests::"+n+" ... ok")==1 for n in
             ("r69_baked_shader_and_limits","r69_baked_contiguous_runs_preserve_record_order")) and
         pure.count("test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured;")==1,"actual two pure Naga/layout/order tests")
    cpu_paths,gpu_paths=P["path_inventory"]()
    c=P["read_raw"](root/"cpu-raw",cpu_paths);q=P["read_raw"](root/"gpu-raw",gpu_paths)
    cp=P["cpu_verify"]((root/"cpu.log").read_text(),0,c)
    gp=P["gpu_verify"]((root/"gpu.log").read_text(),0,q,"corrected")
    old_c=P["read_raw"](root/"prior/cpu-raw",cpu_paths)
    old_q=P["read_raw"](root/"prior/gpu-raw",gpu_paths)
    old_primary=(root/"prior/verified.json").read_bytes()
    parity=P["prior_verify"](old_q,q,json.loads(old_primary),old_c,c)
    expected=dict(verified=True,phase="corrected",cpu=cp,gpu=gp,counts={"cpu":120,"gpu":273},
        raw={k:{n:row(b) for n,b in sorted(v.items())} for k,v in (("cpu",c),("gpu",q))},
        qualification="Actual native per-backend full bytes and independently authored Lambertian emission references; no cross-backend byte equality, physical device performance, or general Three.js parity.",
        priorParity=parity,priorReceiptSha256=sha(old_primary))
    need((root/"verified.json").read_bytes()==dump(expected) and
         (root/"guard.log").read_text()=="R69_BAKED_INDEPENDENT_PASS corrected 0 393\n","exact complete current core replay")
    supp=S["verify"]((root/"supplement.log").read_text(),0,root/"supplement-raw")
    need((root/"supplement-verified.json").read_bytes()==dump(supp) and
         (root/"supplement-guard.log").read_text()=="R69_BAKED_SUPPLEMENT_INDEPENDENT_PASS 3 36\n","complete actual supplemental replay")
    log=(root/"legacy.log").read_text();P["selected"](log,0,0)
    need(P["marker"](log,"R69_BAKED_DONE ")==["modes=3 rows=45 old=22"] and
         len(P["marker"](log,"R69_BAKED_FRAME "))==273 and len(P["marker"](log,"R69_BAKED_ROW "))==45,
         "retained ordinary API actual all old cases, no extra raw")
    need((root/"terminal.txt").read_text()=="R69_BAKED_CORRECTED pure=0 cpu=0 gpu=0 guard=0 supplement=0 supplement-guard=0 legacy=0\n","literal terminal")
    own={f"cpu-raw/{n}" for n in c}|{f"gpu-raw/{n}" for n in q}|{f"supplement-raw/{n}" for n in supp["raw"]}
    meta={f"{s}.{e}" for s in STEMS for e in ("log","exit")}
    meta|={"expected-source.txt","source-identity.txt","helper-tree.txt","source-pins.sha256","icd-path.txt","icd.sha256","icd.json",
           "rustc.txt","cargo.txt","mesa.txt","verified.json","supplement-verified.json","prior-replayed.json","terminal.txt"}
    old_members={f"prior/{n}" for n in json.loads((root/"prior/scope-manifest.json").read_bytes())["files"]}|{"prior/scope-manifest.json"}
    need(len(own)==429 and len(meta)==36 and len(old_members)==420 and set(files)==own|meta|old_members and len(files)==885,
         "complete current+prior actual member inventory")
    return dict(source=ids,helperTree=helper_tree,sourcePinsCount=len(names),sourcePinsSha256=sha(declared),prior=prior,
         currentCoreRaw=393,currentSupplementRaw=36,currentRaw=429,priorRaw=393,fullArchiveMembers=886,
         changedCore=44,retainedCore=349,coreReceiptSha256=sha((root/"verified.json").read_bytes()),
         supplementReceiptSha256=sha((root/"supplement-verified.json").read_bytes()),parity=parity,
         qualification="Exact current same-backend complete buffers; historical old literal identity; no tolerance or timing claim.")

def main():
    p=argparse.ArgumentParser()
    for k in ("root","source","old-source","pins","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();need(a.root.is_dir() and not a.root.is_symlink() and a.out==a.root/"scope-manifest.json" and not a.out.exists(),
       "fresh exact current manifest")
    files={}
    try:
        for f in a.root.rglob("*"):
            need(not f.is_symlink(),"no evidence symlinks")
            if f.is_dir():continue
            need(f.is_file(),"regular evidence member")
            files[f.relative_to(a.root).as_posix()]=row(f.read_bytes())
        files=dict(sorted(files.items()))
        proof=verify(a.root,a.source,a.old_source,a.pins,files)
        result=dict(verified=True,complete=True,proof=proof,files=files)
    except Exception as e:
        result=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_bytes(dump(result));print("R69_BAKED_CORRECTED_MANIFEST",result["verified"],len(files))
    return 0 if result["verified"] else 1

if __name__=="__main__":raise SystemExit(main())
