#!/usr/bin/env python3
"""Offline independent replay of actual R42 CPU/software Vulkan corrected native evidence.

No rendering, cargo, network, or source mutation. Requires source Git objects
including exact tested and helper objects, original archives, and the exact
validation shell captured from the helper workflow.
"""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

RUN = 51735014739
HELPER = "c1ee4c87b354913fa6ba33f2c76a66787fd9bd8d"
HELPER_TREE = "4aa8c101e7eb81d594f8056ad05f5bf2f6c8f5aa"
TESTED = "b22349b6b7ebc1eccd8b2c56a3c695fff0964f9e"
TESTED_TREE = "3eb4b16c448f11515ce714fec7aed9f95cfeda85"
PRODUCT_PARENT = "4ebf794943e9264361b0d315de9578185a9e42a3"
COMMON = "3a8b5d6b5b1d90404e927c8458432b07c508cd1a"
BASE = "af0a66214dbf975bb8ef6104b16689741ac92ee1"
WORKFLOW = ".github/workflows/r42-native-corrected.yml"
WORKFLOW_SHA = "48a003c664f2c0700e0e8c82e5bdfa0ad3194926dcac5a87766e8444784673d3"
WRAPPER_SHA = "a04112152ba7a0fac471413a0b5a02c95f872905437fcb240927cffb027c0c6d"
PRIOR_PATH = "docs/evidence/r41-final-native-retained-renderer-controls/tria-r41-native-named-final.zip"
PRIOR_SHA = "fbdf9422970b6025d713240e25c24b7aaf184b2bb542bde833fa917ea70820f2"
EXPECTED = {
    "cpu": {
        "job": 159932537465, "artifact": 17829235249, "bytes": 40147,
        "sha256": "e97be6144788265d2148887fc6abd3b52dc906c40667ca99b5aade49265d1d55",
        "members": 49, "commands": 18, "witnesses": 16, "controls": 38, "compat": 2,
        "receipt": "450c99cf08e5866c8ba1facbdbdc4bb9dd07ad531e1710fbbada1bff03a4c4e2",
        "regression": "052745ae79f81716f9bee6783b4044690a2bd6583b80dec18124712390ec38fc",
        "raw_log": "32d03b33d6214c94b476c927dc03c076c2ca7b3d927daf8955c9548d32028983",
        "baseline": "438842e8c78e352b5117c71e4e46dcfded1415bfd0c3a49e5e83d1bed84ca5fe",
    },
    "gpu": {
        "job": 159932537884, "artifact": 17829325005, "bytes": 49073,
        "sha256": "7a6ae34681064f2110650626abca0bdc1d2a5d0c96f970174392a62922d3d49b",
        "members": 56, "commands": 20, "witnesses": 48, "controls": 114, "compat": 6,
        "receipt": "b932b13d85c16313a1ea9f7f901e1b59c87a14488b1eda586e4102b83e65068f",
        "regression": "fb43b590abddb30e4c02673bfdf677ed36e992f8e8a18aef51adf4d8530f0f5b",
        "raw_log": "69aef6106735a8ab67c0090c9d858677d681dfd9563cb1827987b031bf1ac71d",
        "baseline": "66afd7f539d1d154307aef33cd078a3bc6a786dc0fedde8efe8366eb09493bb1",
    },
}
SHARED_COMMANDS = {
    "all-lib", "corrected-regression-guard", "r36-model", "r36-model-guard",
    "r36-zero", "r38-compat", "r40-order", "r40-order-guard", "r41-normal",
    "r41-normal-guard", "renderer", "renderer-guard", "strict-clippy", "strict-fmt",
}
EXTRA = {
    "cpu": {"posed-picking-cpu", "r15-skin-cpu", "r23-mixed-pose-cpu", "r9-morph-cpu"},
    "gpu": {"r16-skin-order-gpu", "r18-unpaired-gpu", "r40-dual-uv-gpu", "r9-morph-gpu",
            "shader-es300", "tangent-morph-gpu"},
}
EXTRA_GPU_FILES = {"vulkan-icd.json", "vulkan-icd.sha256", "vulkan-packages.log"}
FILES = {
    "SHA256SUMS", "backend.txt", "classification.json", "full-render-regression.json",
    "helper-paths.txt", "r36-classification.json", "r36-owner-guard.py",
    "r40-classification.json", "r41-classification.json", "source-paths.txt",
    "source-pins.tsv", "source.txt", "toolchain.txt",
}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def need(v, label):
    if not v:
        raise ValueError(label)

def check_zip(z):
    need(z.testzip() is None, "provider ZIP CRC")
    names = z.namelist()
    for info in z.infolist():
        p = PurePosixPath(info.filename)
        need(not p.is_absolute() and ".." not in p.parts and chr(92) not in info.filename
             and len(p.parts) == 1 and stat.S_ISREG(info.external_attr >> 16), "portable regular ZIP member")
    manifest = {}
    for line in z.read("SHA256SUMS").decode().splitlines():
        h, n = line.split("  ", 1)
        need(re.fullmatch("[0-9a-f]{64}", h) and n.startswith("./"), "manifest member shape")
        n = n[2:]
        need(n not in manifest, "unique manifest member")
        manifest[n] = h
    need(len(names) == len(set(names)) and set(manifest) == set(names)-{"SHA256SUMS"}, "exact manifested inventory")
    need(all(digest(z.read(n))==h for n,h in manifest.items()), "all original member SHA-256s")
    return manifest

def audit(root, corrected, baseline, wrapper, lane):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args])
    need(git("rev-parse", HELPER+"^{tree}").decode().strip()==HELPER_TREE
         and git("rev-parse", HELPER+"^").decode().strip()==TESTED
         and git("rev-parse", TESTED+"^{tree}").decode().strip()==TESTED_TREE
         and git("rev-parse", TESTED+"^").decode().strip()==PRODUCT_PARENT
         and git("rev-parse", PRODUCT_PARENT+"^").decode().strip()==COMMON,
         "exact Git workflow/source ancestry")
    expected_helper = [".github/workflows/ci.yml",WORKFLOW]
    need(sorted(git("diff","--name-only",TESTED,HELPER).decode().splitlines())==expected_helper
         and digest(git("show",HELPER+":"+WORKFLOW))==WORKFLOW_SHA,
         "exact workflow-only helper")
    need(digest(wrapper) == WRAPPER_SHA, "exact decoded hosted renderer wrapper")
    regression_py = wrapper.decode().split("<<'PYR42_RENDER'\n", 1)[1].split("\nPYR42_RENDER", 1)[0]
    info=EXPECTED[lane]
    current=corrected/f"tria-r42-render-{lane}-corrected.zip"
    orig=baseline/f"tria-r42-render-{lane}-baseline.zip"
    raw=current.read_bytes()
    need(len(raw)==info["bytes"] and digest(raw)==info["sha256"], "exact corrected provider bytes")
    need(digest(orig.read_bytes())==info["baseline"], "exact original baseline provider bytes")
    prev=git("show",TESTED+":"+PRIOR_PATH)
    need(digest(prev)==PRIOR_SHA, "exact retained R41 final source evidence")
    with zipfile.ZipFile(io.BytesIO(prev)) as z:
        old_guard=z.read("renderer-guard.py")
        old_shader=z.read("shader-es300.log").decode()
    gpu=lane=="gpu"
    with zipfile.ZipFile(current) as z, zipfile.ZipFile(orig) as old:
        manifest=check_zip(z); check_zip(old)
        commands=SHARED_COMMANDS|EXTRA[lane]
        expected_files=FILES|{f"{c}.{ext}" for c in commands for ext in ("log","exit")}
        if gpu: expected_files|=EXTRA_GPU_FILES
        need(set(z.namelist())==expected_files and len(z.namelist())==info["members"],
             "exact original corrected ZIP membership")
        need(z.read("source.txt").decode().splitlines()==[HELPER,HELPER_TREE,TESTED,TESTED_TREE,PRODUCT_PARENT],
             "exact recorded source lineage")
        need(z.read("helper-paths.txt").decode().splitlines()==expected_helper
             and z.read("backend.txt")==lane.encode()+b"\n", "helper scope/lane")
        exits={c:int(z.read(c+".exit")) for c in sorted(commands)}
        need(len(exits)==info["commands"] and all(v==0 for v in exits.values()), "all actual command exits zero")
        paths=[]
        for line in z.read("source-pins.tsv").decode().splitlines():
            mode,blob,h,size,p=line.split("\t"); rel=PurePosixPath(p)
            need(not rel.is_absolute() and ".." not in rel.parts and chr(92) not in p, "portable source pin")
            b=git("show",TESTED+":"+p)
            need(mode=="100644" and len(b)==int(size) and digest(b)==h
                 and hashlib.sha1(b"blob "+size.encode()+b"\0"+b).hexdigest()==blob
                 and git("ls-tree",TESTED,"--",p).decode().strip()==f"{mode} blob {blob}\t{p}",f"exact source pin {p}")
            paths.append(p)
        need(len(paths)==len(set(paths))==107 and sorted(paths)==
             z.read("source-paths.txt").decode().splitlines()==sorted(git("diff","--name-only",BASE,TESTED).decode().splitlines()),
             "exact full 107 source delta pins")
        if gpu:
            h,icd=z.read("vulkan-icd.sha256").decode().strip().split("  ",1)
            need(h==digest(z.read("vulkan-icd.json")) and icd=="/usr/share/vulkan/icd.d/lvp_icd.json"
                 and "lvp" in json.loads(z.read("vulkan-icd.json"))["ICD"]["library_path"], "real lvp ICD")
            need(b"mesa-vulkan-drivers:amd64\t25.2.8-0ubuntu0.24.04.5" in z.read("vulkan-packages.log"),
                 "real Mesa package")
        need(z.read("r36-owner-guard.py")==old_guard and digest(old_guard)=="c7adb8c9c3a7760766cdd88ae2ab7dac1e71d51b5adce9d499d8936f6834a78f",
             "exact archived R36 owner guard")
        guards=[
            ("renderer","classification.json",git("show",TESTED+":scripts/verify-r42-skin-tangent-handedness.py")),
            ("r41-normal","r41-classification.json",git("show",TESTED+":scripts/verify-r41-skin-normal-transform.py")),
            ("r40-order","r40-classification.json",git("show",TESTED+":scripts/verify-r40-orthographic-transparency.py")),
            ("r36-model","r36-classification.json",old_guard),
        ]
        replayed={}
        for label,name,source in guards:
            ns={"__name__":"offline_audit","__file__":label+".py"}
            exec(compile(source,label+".py","exec"),ns)
            r=ns["classify"](z.read(label+".log").decode(errors="replace"),exits[label],gpu)
            expected=z.read(name); replay=(json.dumps(r,indent=2)+"\n").encode()
            need(replay==expected and r["status"]=="confirmed_no_gap" and r["cargo_exit"]==0,
                 f"byte-identical complete original {label} owner strict replay")
            replayed[label]=r
        r=replayed["renderer"]
        need(digest(z.read("classification.json"))==info["receipt"] and
             digest(z.read("renderer.log"))==info["raw_log"] and
             (r["witnesses"],r["controls"],r["compat"],len(r["adapters"]),r["differing"])
             ==(info["witnesses"],info["controls"],info["compat"],3 if gpu else 0,0)
             and all(a["desired_diff"]==0 and a["legacy_diff"]==a["separation"]==1024 and a["actual"]==a["desired"] for a in r["witness_rows"]),
             "all original complete actual desired witnesses")
        # Independent exact same-driver recorded oracle row invariance. This is
        # not a claim that arbitrary historical image files are byte-identical.
        before=json.loads(old.read("classification.json"))
        need(before["status"]=="confirmed_guarded_red" and before["cargo_exit"]==101, "actual pre-correction reference receipt")
        old_refs=[{k:v for k,v in x.items() if k not in ("actual","desired_diff","legacy_diff")} for x in before["witness_rows"]]
        new_refs=[{k:v for k,v in x.items() if k not in ("actual","desired_diff","legacy_diff")} for x in r["witness_rows"]]
        need(old_refs==new_refs and before["control_rows"]==r["control_rows"] and before["compat_rows"]==r["compat_rows"],
             "all original observed control/compatibility and desired/legacy reference rows unchanged")
        prior_r41_path=f"docs/evidence/r41-skin-normal-native-corrected/tria-r41-render-{lane}-corrected.zip"
        with zipfile.ZipFile(io.BytesIO(git("show",TESTED+":"+prior_r41_path))) as prior41:
            prev_r41=json.loads(prior41.read("classification.json"))
        need(all(prev_r41[k]==replayed["r41-normal"][k] for k in ("witness_rows","control_rows")),
             "all original R41 skin-normal owner numeric rows unchanged")
        # Run only the exact hosted Python regression guard, not its Cargo or
        # shell setup commands. It consumes already-recorded immutable logs.
        with tempfile.TemporaryDirectory(prefix="tria-r42-corrected-raw-audit-") as td:
            d=Path(td)
            for n in z.namelist():
                (d/n).write_bytes(z.read(n))
            proc=subprocess.run([sys.executable,"-B","-",lane,str(d)],input=regression_py.encode(),
                                cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
            need(proc.stdout==z.read("corrected-regression-guard.log") and not proc.stderr
                 and (d/"full-render-regression.json").read_bytes()==z.read("full-render-regression.json")
                 and digest(z.read("full-render-regression.json"))==info["regression"],
                 "exact full original regression guard replay, stdout and receipt")
        shader_changes=[]
        if gpu:
            markers=lambda s:re.findall(r"(?m)(?:\[WGSL OK\]|\[TIER1 ES300 OK\]|R38_TANGENT_INTERFACE)[^\n]+",s)
            cur_markers=markers(z.read("shader-es300.log").decode());prev_markers=markers(old_shader)
            need(len(cur_markers)==len(prev_markers)==26, "exact native shader marker inventory")
            shader_changes=[{"old":a,"new":b} for a,b in zip(prev_markers,cur_markers,strict=True) if a!=b]
            need(len(shader_changes)==5
                and all(re.sub(r"\d+ (?:bytes|B)","SIZE",a["old"])==re.sub(r"\d+ (?:bytes|B)","SIZE",a["new"]) for a in shader_changes),
                "only observed intended PBR shader code-size diagnostic differences")
        return {**info,"archive":current.name,"allMemberSha256":manifest,"sourcePins":len(paths),
                "actualExits":exits,"exactOwnerReplays":list(replayed),"exactFullRegressionReplay":True,
                "baselineReferenceRowsEqual":True,"baselinePositiveRowsEqual":True,"baselineCompatRowsEqual":True,
                "r41PriorNumericRowsEqual":True,"classification":r,"regressionReceipt":json.loads(z.read("full-render-regression.json")),
                "shaderMarkerChanges":shader_changes}

if __name__=="__main__":
    if len(sys.argv)!=5:
        raise SystemExit("usage: audit.py <source Git root> <corrected ZIP directory> <baseline ZIP directory> <exact renderer-validation.sh>")
    root,corrected,baseline,validation=map(Path,sys.argv[1:])
    wrapper=validation.read_bytes()
    report={"schema":"tria-r42-native-skin-tangent-corrected-independent-audit-v1","run":RUN,"helper":HELPER,
            "helperTree":HELPER_TREE,"source":TESTED,"sourceTree":TESTED_TREE,"productParent":PRODUCT_PARENT,
            "common":COMMON,"acceptedBase":BASE,"workflowSha256":WORKFLOW_SHA,"validationSha256":WRAPPER_SHA,
            "actualRendererReplays":0,"scope":"Independent replay of original actual raw logs and complete receipts only; same-backend CPU and software Vulkan, not a fresh render, physical GPU, all pose, image archive or performance claim.",
            "originalArchives":[audit(root,corrected,baseline,wrapper,lane) for lane in ("cpu","gpu")]}
    print(json.dumps(report,indent=2))
