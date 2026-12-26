#!/usr/bin/env python3
"""Exact prior and corrected R67 actual evidence; no cross-host allowance."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

OLD = "0ee8abadf1f18e93047dfa9b28106f545c653a8e"
OLD_TREE = "36e0625c1d6cadd2a308f174d3505cdc0a815af9"
OLD_TEST = "b11485af3254bd2693e78420653e648a4bc44c1b"
OLD_TEST_TREE = "ea04475370f078c5c9422d86e8d47b3e62924389"
OLD_BASE = "5e713c957d4522d9c31aaddf40a9e15d84249f25"
OLD_BASE_TREE = "dd087959e5598c731d0baf573fd388d7e6937c0c"
OLD_ARTIFACT = dict(run=51928907469, job=160553176452, artifact=17903998426,
                    name="r67-radiance-old-proof", zipBytes=238455,
                    zipSha256="6abc9d7595e0264e6549829e4deefc9650097ef2f6fa92706a6ca55d3504f74d")
OLD_HELPER = "scripts/r67-radiance-old/"
OLD_PINS = "1616ced10a7aa3154c0e62beb8bd7d59157d4b867725f4356d35678baa6466c8"
PRIMARY_SHA = "d14075a48d795c12a4ac0e3cf02279c10d4d9db9627f9229721c77a8947814cb"
OLD_MANIFEST_SCRIPT = "e123b1276bdd54cb0001a526f1de520904e5353e8d59eb672539a9c7cbeb1fed"
OLD_MANIFEST = "e3378425f2e8beff331d92e54023976a79c94ef85636173878acd9e2d191eabc"
OLD_PRIMARY = "75d77cde1552e9491825e2531c2d148ab7b52548556a8e134991a3f927fd8edf"
NEW_SHADER = "1fb4d8b40349db8f86da367f750d1f5f9b96e05eec3bd8832e852459f3617073"
NEW_COMPOSED = 61086
HELPER = "scripts/r67-radiance-corrected/"
MODES = ("cpu", "full1", "full4", "tier1")
CASES = ("active", "ordinary", "zero_intensity", "zero_range",
         "outside_range", "low_radiance", "zero_color")
ROLES = ("dark", "reference-all", "reference-all-repeat", "reference-clustered",
         "reference-clustered-repeat", "factored-all", "factored-all-repeat",
         "factored-clustered", "factored-clustered-repeat")
KINDS = ("point", "spot")
N = 129*129*4
STEMS = ("source-check", "old-proof", "synthetic", "analytic", "cpu", "gpu",
         "guard", "naga", "glsl")


def need(ok, why):
    if not ok:
        raise AssertionError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def rev(repo, ref):
    return git(repo, "rev-parse", ref).decode().strip()


def hashes(root):
    d = {}
    need(root.is_dir() and not root.is_symlink(), "real evidence directory")
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(), "no evidence symlink")
        if p.is_file():
            b = p.read_bytes()
            d[p.relative_to(root).as_posix()] = dict(bytes=len(b), sha256=sha(b))
        else:
            need(p.is_dir(), "unexpected evidence member")
    return d


def expected_raw():
    return {f"{'cpu' if m == 'cpu' else 'gpu'}-raw/{m}-{k}-{c}-{r}.rgba"
            for m in MODES for k in KINDS for c in CASES for r in ROLES}


def pin_rows(b):
    d = {}
    for line in b.decode().splitlines():
        v, name = line.split("  ", 1)
        need(re.fullmatch("[0-9a-f]{64}", v) is not None and name and name not in d,
             "strict unique source pin rows")
        q = Path(name)
        need(not q.is_absolute() and ".." not in q.parts, "safe path")
        d[name] = v
    return d


def old_assets(repo):
    for ref, want in [(OLD+"^{tree}", OLD_TREE), (OLD+"^", OLD_TEST),
                      (OLD+"^^{tree}", OLD_TEST_TREE), (OLD+"^^", OLD_BASE),
                      (OLD+"^^^{tree}", OLD_BASE_TREE)]:
        need(rev(repo, ref) == want, "exact old Git ancestry " + ref)
    need(not git(repo, "diff", OLD_BASE, OLD, "--", "crates/tria-wgpu/src",
                 "crates/tria-wgpu/shaders", "crates/tria-render/src",
                 "Cargo.lock", "crates/tria-wgpu/Cargo.lock"), "old runtime source unchanged")
    b = git(repo, "show", OLD+":"+OLD_HELPER+"source-and-helper.sha256")
    need(sha(b) == OLD_PINS, "immutable old source pins")
    pins = pin_rows(b)
    need(len(pins) == 22, "exact old 22 paths")
    for path, digest in pins.items():
        need(sha(git(repo, "show", OLD+":"+path)) == digest, "old Git source " + path)
    primary = git(repo, "show", OLD+":"+OLD_HELPER+"verify-r67-punctual-radiance-factorization.py")
    manifest = git(repo, "show", OLD+":"+OLD_HELPER+"verify-r67-radiance-old-manifest.py")
    need(sha(primary) == PRIMARY_SHA and sha(manifest) == OLD_MANIFEST_SCRIPT,
         "exact immutable guard sources")
    return b, pins, primary, manifest


def primary_cmd(p, phase, root, receipt):
    return [sys.executable, "-B", str(p), "--phase", phase,
            "--analytic-log", str(root/"analytic.log"), "--analytic-exit", "0",
            "--cpu-log", str(root/"cpu.log"), "--cpu-exit", "0",
            "--cpu-raw", str(root/"cpu-raw"), "--gpu-log", str(root/"gpu.log"),
            "--gpu-exit", "101" if phase == "old" else "0",
            "--gpu-raw", str(root/"gpu-raw"), "--receipt", str(receipt)]


def old_replay(repo, old, out):
    b,pins,primary,manifest = old_assets(repo)
    allfiles = hashes(old)
    mf = old/"scope-manifest.json"; vr = old/"verified.json"
    need(sha(mf.read_bytes()) == OLD_MANIFEST and sha(vr.read_bytes()) == OLD_PRIMARY,
         "exact immutable independently admitted old manifest and receipt")
    m = json.loads(mf.read_bytes()); v = json.loads(vr.read_bytes())
    need(m["complete"] and m["verified"] and len(allfiles) == 525 and
         m["files"] == {n:x for n,x in allfiles.items() if n!="scope-manifest.json"},
         "actual old exact 525 extracted members and 524 file digests")
    need(set(v["raw"]) == {Path(n).name for n in expected_raw()} and
         v["rawCount"] == 504 and v["rawBytes"] == 504*N and v["gpuRedRows"] == 6 and
         v["gpuControls"] == 36 and v["expectedRetained"] == 480,
         "literal admitted old primary inventory")
    # Replay literal old scripts on a copy, never modify the downloaded old artifact.
    with tempfile.TemporaryDirectory(prefix="r67-prior-replay-") as td:
        t=Path(td); root=t/"old"
        shutil.copytree(old,root)
        (root/"scope-manifest.json").unlink()
        (t/"pins").write_bytes(b); (t/"primary.py").write_bytes(primary)
        (t/"manifest.py").write_bytes(manifest)
        ret = subprocess.run(primary_cmd(t/"primary.py","old",root,t/"primary.json"),
                             capture_output=True,text=True)
        need(ret.returncode==0 and ret.stdout=="R67_RADIANCE_INDEPENDENT_PASS old 6 504\n"
             and not ret.stderr and (t/"primary.json").read_bytes()==vr.read_bytes(),
             "literal frozen old primary byte-identical replay")
        ret = subprocess.run([sys.executable,"-B",str(t/"manifest.py"),"--root",str(root),
                              "--pins",str(t/"pins"),"--out",str(root/"scope-manifest.json")],
                             capture_output=True,text=True)
        need(ret.returncode==0 and ret.stdout=="R67_RADIANCE_OLD_MANIFEST True 524\n"
             and not ret.stderr and (root/"scope-manifest.json").read_bytes()==mf.read_bytes(),
             "literal frozen old manifest byte-identical replay")
    result=dict(verified=True,originalProvider=OLD_ARTIFACT,downloadedExtractedMembers=525,
                oldHelper=OLD,oldHelperTree=OLD_TREE,oldTest=OLD_TEST,oldTestTree=OLD_TEST_TREE,
                oldBase=OLD_BASE,oldBaseTree=OLD_BASE_TREE,sourcePinCount=22,
                sourcePinsSha256=OLD_PINS,oldPrimarySha256=OLD_PRIMARY,
                oldManifestSha256=OLD_MANIFEST,oldRawCount=504,oldRawBytes=504*N,
                primaryReplayByteExact=True,manifestReplayByteExact=True,
                zipNote="Provider original ZIP digest is separately pinned; download-artifact extraction is verified by immutable full member hashes, not relabeled as a ZIP byte check.")
    need(not out.exists(),"fresh prior replay receipt")
    out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R67_RADIANCE_PRIOR_PASS 525 504 22")


def current_pins(repo, pin_path, product, tree):
    need(rev(repo,"HEAD^")==product and rev(repo,"HEAD^^{tree}")==tree,
         "exact current helper parent product/tree")
    pins=pin_rows(pin_path.read_bytes())
    old=pin_rows(git(repo,"show",OLD+":"+OLD_HELPER+"source-and-helper.sha256"))
    allowed={n for n in old if not n.startswith(OLD_HELPER)} | {
        "crates/tria-wgpu/tests/wave0_webgl2_spike.rs",
        HELPER+"run-lane.sh",HELPER+"verify-r67-radiance-paired.py"}
    need(set(pins)==allowed and len(pins)==22,"exact current 22 source/helper paths")
    for n,h in pins.items():
        ref="HEAD:" if n.startswith(HELPER) else product+":"
        need(sha((repo/n).read_bytes())==h and sha(git(repo,"show",ref+n))==h,
             "exact current source/helper pin " + n)
    need(pins["crates/tria-wgpu/shaders/clustered_pbr_v5.wgsl"]==NEW_SHADER,
         "exact approved R67 shader source")
    need(pins["crates/tria-wgpu/shaders/local_lights_v5.wgsl"]==
         old["crates/tria-wgpu/shaders/local_lights_v5.wgsl"],"local shadow functions unchanged")
    return pins


def parity(old, current, ov, cv):
    raw=expected_raw()
    need(len(raw)==504 and ov["phase"]=="old" and cv["phase"]=="corrected"
         and ov["gpuRedRows"]==6 and cv["gpuRedRows"]==0
         and cv["gpuControls"]==36 and cv["cpuRows"]==14 and cv["gpuRows"]==42,
         "strict actual old/corrected primary classifications")
    targets=set(ov["expectedChangedOnCorrection"])
    need(targets==set(cv["expectedChangedOnCorrection"]) and len(targets)==24,
         "same frozen 24 target path inventory")
    need(set(ov["raw"])==set(cv["raw"])=={Path(n).name for n in raw},
         "all raw roles declared")
    changed=[];retained=[];unexpected=[];detail={};green=0
    for n in sorted(raw):
        key=Path(n).name; a=(old/n).read_bytes(); b=(current/n).read_bytes()
        need(len(a)==len(b)==N and ov["raw"][key]==dict(bytes=N,sha256=sha(a))
             and cv["raw"][key]==dict(bytes=N,sha256=sha(b)), "actual full SHA "+n)
        if key in targets:
            reference=n.rsplit("-active-",1)[0]+"-active-reference-all.rgba"
            goal=(old/reference).read_bytes()
            need(goal!=a and len(goal)==N,"nonvacuous original target reference")
            ok=b==goal and a!=b
        else:
            goal=a;ok=b==a
        if ok:
            if key in targets:
                changed.append(n)
                channels=[sum(x!=y for x,y in zip(a[ch::4],b[ch::4])) for ch in range(4)]
                need(channels[0]==channels[2]==channels[3]==0 and channels[1]>0,
                     "exact green-only original target delta")
                green+=channels[1]
            else:
                retained.append(n)
        else:
            unexpected.append(n)
        if key in targets or not ok:
            channels=[sum(x!=y for x,y in zip(goal[ch::4],b[ch::4])) for ch in range(4)]
            detail[n]=dict(oldSha256=sha(a),expectedSha256=sha(goal),actualSha256=sha(b),
                           expectedChange=key in targets,exact=ok,unexpectedByChannel=channels,
                           unexpectedMaxAbs=max(abs(x-y) for x,y in zip(goal,b)))
    return dict(verified=not unexpected and len(changed)==24 and len(retained)==480 and green==37656,
                exactChanged=changed,exactRetained=retained,unexpected=unexpected,detail=detail,
                targetChangedGreenBytes=green,expectedTargetChangedGreenBytes=37656,
                qualification="Exact old-reference and retained full-buffer SHA/bytes, no cross-host tolerance; if any host-specific drift, fail and preserve actual.")


def finish(repo,old,new,pin_path,product,tree):
    files={}
    result={}
    try:
        files=hashes(new)
        pins=current_pins(repo,pin_path,product,tree)
        raw=expected_raw()
        meta={f"{s}.{ext}" for s in STEMS for ext in ("log","exit")}
        meta|={"icd-path.txt","icd.sha256","icd.json","rustc.txt","cargo.txt","mesa.txt",
               "old-replay.json","verified.json","terminal.txt"}
        need(len(meta)==27 and set(files)==raw|meta,"exact 531 current evidence paths before manifest")
        for k in STEMS:
            need((new/f"{k}.exit").read_text()=="0\n","exact corrected command exit "+k)
        need((new/"source-check.log").read_text()=="".join(n+": OK\n" for n in pins),
             "all current source checks")
        need((new/"old-proof.log").read_text()=="R67_RADIANCE_PRIOR_PASS 525 504 22\n",
             "old exact replay before corrective execution")
        prior=json.loads((new/"old-replay.json").read_bytes())
        need(prior["verified"] and prior["oldRawCount"]==504 and
             prior["oldManifestSha256"]==OLD_MANIFEST and prior["oldPrimarySha256"]==OLD_PRIMARY and
             prior["sourcePinsSha256"]==OLD_PINS and prior["originalProvider"]==OLD_ARTIFACT,
             "exact prior actual receipt identity")
        need(sha((old/"scope-manifest.json").read_bytes())==OLD_MANIFEST and
             sha((old/"verified.json").read_bytes())==OLD_PRIMARY,"old actual receipts unchanged")
        need((new/"synthetic.log").read_text()=="R67_RADIANCE_SYNTHETIC_PASS positives=29 negatives=87; not native evidence\n",
             "pure guard diagnostic")
        need((new/"guard.log").read_text()=="R67_RADIANCE_INDEPENDENT_PASS corrected 0 504\n",
             "frozen corrected raw guard")
        term="R67_RADIANCE_CORRECTED source-check=0 old-proof=0 synthetic=0 analytic=0 cpu=0 gpu=0 guard=0 naga=0 glsl=0\n"
        need((new/"terminal.txt").read_text()==term,"full corrected terminal")
        rust=(new/"rustc.txt").read_text(); cargo=(new/"cargo.txt").read_text()
        need(rust.startswith("rustc 1.101.0 ") and "release: 1.101.0\n" in rust and
             cargo.startswith("cargo 1.101.0 "),"pinned official Rust")
        icd=(new/"icd-path.txt").read_text().strip()
        need(icd.startswith("/usr/share/vulkan/icd.d/lvp_icd") and icd.endswith(".json") and
             (new/"icd.sha256").read_text()==f"{sha((new/'icd.json').read_bytes())}  {icd}\n",
             "actual software Vulkan ICD")
        need(all(x in (new/"mesa.txt").read_text() for x in
                 ("mesa-vulkan-drivers","libvulkan1","libgl1-mesa-dri")),"actual Mesa package record")
        naga=(new/"naga.log").read_text();glsl=(new/"glsl.log").read_text()
        need(f"[WGSL OK] clustered_pbr_v5.wgsl ({NEW_COMPOSED} bytes)" in naga and
             naga.count("[WGSL OK]")==6 and "test result: ok. 1 passed; 0 failed;" in naga,
             "actual Naga full composed six-module validation")
        glsl_rows=re.findall(r"\[TIER1 ES300 OK\] ([a-z0-9_]+::[a-z0-9_]+) \(ubos=(\d+), tex=(\d+), storage=(\d+), glsl=(\d+) B\)",glsl)
        expected_entries=[f"pbr_tier1::{x}" for x in
                          ("vs_main","fs_main","fs_unlit_opaque_untextured","vs_unlit_opaque_untextured_static",
                           "fs_unlit_opaque_untextured_static","fs_selection","fs_primitive")]
        expected_entries += ["csm_tier1::vs_csm_depth","csm_tier1::fs_csm_depth"]
        # Remaining exact inventory is source-derived below; no arbitrary 24-row subset.
        test_src=(repo/"crates/tria-wgpu/tests/wave0_webgl2_spike.rs").read_text()
        start=test_src.index("let cases: [(&str, &str, &str, naga::ShaderStage); 24]")
        end=test_src.index("for (name, src, entry, stage) in cases",start)
        selected=re.findall(r'\(\s*"([a-z0-9_]+)"\s*,\s*&[a-z0-9_]+\s*,\s*"([a-z0-9_]+)"',test_src[start:end])
        source_entries=[name+"::"+entry for name,entry in selected]
        need(len(source_entries)==24 and source_entries[:9]==expected_entries and
             "test result: ok. 1 passed; 0 failed;" in glsl and
             [x[0] for x in glsl_rows]==source_entries and glsl.count("[TIER1 ES300 OK]")==24 and
             all(int(u)<=11 and int(t)<=16 and int(st)==0 and int(sz)>0 for _,u,t,st,sz in glsl_rows),
             "actual Tier1 ES300 lowering/budget for all exact 24 entries")
        ov=json.loads((old/"verified.json").read_bytes());cv=json.loads((new/"verified.json").read_bytes())
        joined=parity(old,new,ov,cv)
        result=dict(verified=joined["verified"],complete=True,parity=joined,
                    sourcePinsSha256=sha(pin_path.read_bytes()),sourcePinCount=len(pins),
                    product=product,productTree=tree,helper=rev(repo,"HEAD"),
                    helperTree=rev(repo,"HEAD^{tree}"),oldProvider=OLD_ARTIFACT,
                    independentCorrectedPrimarySha256=sha((new/"verified.json").read_bytes()),
                    currentRawCount=504,currentRawBytes=504*N,files=files)
    except Exception as e:
        result=dict(verified=False,complete=False,error=str(e),files=files)
    out=new/"scope-manifest.json"
    need(not out.exists(),"new manifest")
    out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R67_RADIANCE_CORRECTED_MANIFEST",result["verified"],len(files))
    return 0 if result["verified"] else 1


def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="mode",required=True)
    a=sub.add_parser("old");a.add_argument("--repo",type=Path,required=True)
    a.add_argument("--old",type=Path,required=True);a.add_argument("--out",type=Path,required=True)
    a=sub.add_parser("source")
    for n in ("repo","pins"): a.add_argument("--"+n,type=Path,required=True)
    for n in ("product","tree"): a.add_argument("--"+n,required=True)
    a=sub.add_parser("finish")
    for n in ("repo","old","new","pins"): a.add_argument("--"+n,type=Path,required=True)
    for n in ("product","tree"): a.add_argument("--"+n,required=True)
    a=p.parse_args()
    if a.mode=="old": old_replay(a.repo,a.old,a.out);return 0
    if a.mode=="source":
        for n in current_pins(a.repo,a.pins,a.product,a.tree): print(n+": OK")
        return 0
    return finish(a.repo,a.old,a.new,a.pins,a.product,a.tree)


if __name__=="__main__":
    raise SystemExit(main())
