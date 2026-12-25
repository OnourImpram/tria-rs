#!/usr/bin/env python3
"""Offline independent original R41 corrected native renderer artifact audit.
Requires exact corrected source Git checkout, exact helper workflow bytes,
and the exact prior R40 native archive in the source tree. Does not execute
Rust, GPU, WASM or browser rendering.
"""
import hashlib
import json
import pathlib
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

HELPER = "4f3f124821c8998c816ed80ce088a196384a6ec3"
HELPER_TREE = "f125cd803a38923fa284ae892f335b9209899803"
SOURCE = "2dc9797f6ab28bcfef9e469e6612320314151ccf"
SOURCE_TREE = "b0c36a6fa728b1f1b294dea8580751c0fc8de442"
SOURCE_PARENT = "71dbd9751874f5eb94763a9fd4f7e972f99d9e23"
WORKFLOW_SHA = "5f0eed6a6ca4350031eabbc2901b4b54a1af80f94028210261494224203817f9"
FRAGMENT_SHA = "0cdd3e17eba53dca9f6cb1319b8fa606c006a7c510654d53e90b42859766cde6"
PINS_SHA = "58fa2d3243c5d1bbd4282079e696d4bb9c126744438f65edbe7a7abf89cfed13"
RUN = 51725360620
PRIOR = "docs/evidence/r40-final-native-orthographic-transparency-dual-uv-temporal/tria-r40-native-named-final.zip"
PRIOR_SHA = "54cff88e12e0d4f1b4a702286290005b63b826b6d70bd52c27ef87d5297fbf07"
ORIGINAL_R41_GUARD = "ff35b9e1c35fa86cc314a573faa7ce13c995fc76ac02f52976577387e9c95a2a"
EXPECTED = {
    "cpu": {
        "job": 159901596312, "artifact": 17825166458, "bytes": 29660,
        "sha256": "338a8841082ebe6e5d5dba79cd403e8602232271e0112a7191799e9a66ef6544",
        "members": 37,
    },
    "gpu": {
        "job": 159901596633, "artifact": 17825366767, "bytes": 35096,
        "sha256": "1177934bba23276540c9518e9dd5ff624b2cae346ad9433ffa9bb9c2fe7f18e7",
        "members": 44,
    },
}
COMMON_LABELS = {
    "renderer", "renderer-guard", "all-lib", "r38-compat", "r40-order", "r40-order-guard",
    "strict-clippy", "strict-fmt", "corrected-regression-guard",
}
CPU_LABELS = {"r15-skin-cpu", "posed-picking-cpu", "r23-mixed-pose-cpu", "r9-morph-cpu"}
GPU_LABELS = {"r9-morph-gpu", "tangent-morph-gpu", "r18-unpaired-gpu", "r16-skin-order-gpu",
              "r40-dual-uv-gpu", "shader-es300"}
META = {
    "SHA256SUMS", "backend.txt", "classification.json", "full-render-regression.json",
    "helper-paths.txt", "launch-head.txt", "r40-classification.json", "source-paths.txt",
    "source-pins.tsv", "source.txt", "toolchain.txt",
}
GPU_META = {"vulkan-icd.json", "vulkan-icd.sha256", "vulkan-packages.log"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def verify(root, evidence, lane, workflow, fragment):
    gpu = lane == "gpu"
    info = EXPECTED[lane]
    archive = evidence / f"tria-r41-render-{lane}-corrected.zip"
    data = archive.read_bytes()
    require(len(data) == info["bytes"] and sha(data) == info["sha256"], "provider exact archive")
    require(git(root, "rev-parse", SOURCE + "^{tree}").decode().strip() == SOURCE_TREE, "exact source Git tree")
    require(git(root, "rev-parse", SOURCE + "^").decode().strip() == SOURCE_PARENT, "exact direct source parent")
    require(sha(workflow.read_bytes()) == WORKFLOW_SHA and sha(fragment.read_bytes()) == FRAGMENT_SHA, "pinned workflow and reviewed exact execution fragment")
    wrapper = fragment.read_text().split("<<'PYR41_RENDER'\n", 1)[1].split("\nPYR41_RENDER\n", 1)[0]
    labels = COMMON_LABELS | (GPU_LABELS if gpu else CPU_LABELS)
    expected_members = META | {label + suffix for label in labels for suffix in (".log", ".exit")}
    if gpu:
        expected_members |= GPU_META
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None, "archive CRC")
        names = z.namelist()
        require(len(names) == len(set(names)) == info["members"] and set(names) == expected_members, "exact original member inventory")
        manifests = {}
        for i in z.infolist():
            p = pathlib.PurePosixPath(i.filename)
            require(stat.S_ISREG(i.external_attr >> 16) and not p.is_absolute() and ".." not in p.parts and chr(92) not in i.filename, "portable regular ZIP member")
        for line in z.read("SHA256SUMS").decode().splitlines():
            h,p = line.split("  ", 1)
            require(re.fullmatch("[0-9a-f]{64}", h) and p.startswith("./") and p[2:] not in manifests, "unique manifest member")
            manifests[p[2:]] = h
        require(set(manifests) == set(names) - {"SHA256SUMS"}, "complete original internal manifest")
        for name,h in manifests.items():
            require(sha(z.read(name)) == h, f"manifest {name}")
        require(z.read("source.txt").decode().splitlines() == [HELPER, HELPER_TREE, SOURCE, SOURCE_TREE, SOURCE_PARENT], "exact helper/source lineage")
        require(z.read("launch-head.txt").decode().splitlines() == [HELPER], "exact launched helper")
        require(z.read("helper-paths.txt").decode().splitlines() == [".github/workflows/ci.yml", ".github/workflows/r41-corrected-native.yml"], "helper paths exactly workflow-only")
        require(z.read("backend.txt").decode().strip() == lane, "actual lane")
        require(sha(z.read("source-pins.tsv")) == PINS_SHA, "exact reviewed source pin TSV")
        paths = []
        for line in z.read("source-pins.tsv").decode().splitlines():
            mode,blob,h,n,p = line.split("\t")
            raw = git(root, "show", SOURCE + ":" + p)
            require(len(raw) == int(n) and sha(raw) == h and hashlib.sha1(b"blob " + n.encode() + b"\0" + raw).hexdigest() == blob, f"source bytes {p}")
            require(git(root, "ls-tree", SOURCE, "--", p).decode().strip() == f"{mode} blob {blob}\t{p}", f"source mode {p}")
            paths.append(p)
        require(len(paths) == len(set(paths)) == 109 and sorted(paths) == z.read("source-paths.txt").decode().splitlines(), "exact source file inventory")
        require(all(z.read(label + ".exit") == b"0\n" for label in labels), "all original actual captured commands exit zero")
        if gpu:
            h,p = z.read("vulkan-icd.sha256").decode().strip().split("  ",1)
            require(h == sha(z.read("vulkan-icd.json")) and p == "/usr/share/vulkan/icd.d/lvp_icd.json" and "lvp" in json.loads(z.read("vulkan-icd.json"))["ICD"]["library_path"], "actual pinned lavapipe")
            require(b"mesa-vulkan-drivers:amd64\t25.2.8-0ubuntu0.24.04.5" in z.read("vulkan-packages.log"), "actual software Vulkan package")
        g1 = git(root,"show",SOURCE+":scripts/verify-r41-skin-normal-transform.py")
        g2 = git(root,"show",SOURCE+":scripts/verify-r40-orthographic-transparency.py")
        require(sha(g1) == ORIGINAL_R41_GUARD, "original owner guard unchanged")
        ns1,ns2 = {"__name__":"independent_r41_guard"},{"__name__":"independent_r40_guard"}
        exec(compile(g1,"<exact R41 guard>","exec"),ns1)
        exec(compile(g2,"<exact R40 guard>","exec"),ns2)
        r1=ns1["classify"](z.read("renderer.log").decode(errors="replace"),0,gpu)
        r2=ns2["classify"](z.read("r40-order.log").decode(errors="replace"),0,gpu)
        require((json.dumps(r1,indent=2)+"\n").encode()==z.read("classification.json"), "R41 exact owner receipt replay")
        require((json.dumps(r2,indent=2)+"\n").encode()==z.read("r40-classification.json"), "R40 exact owner receipt replay")
        baseline=evidence/f"tria-r41-render-{lane}-baseline.zip"
        if not baseline.is_file():
            baseline=evidence.parent/"r41-skin-normal-native-baseline"/baseline.name
        require(sha(baseline.read_bytes())==({
            "cpu":"20788b17342181c6836c245914b66926e92d24f7d2474439493b67e1651308a4",
            "gpu":"49efa5f47f112911bfe2ebd4d39cb2de3865dd1250898e21dcb21c2cbd7866f0",
        }[lane]),"exact original independent guarded baseline")
        before=zipfile.ZipFile(baseline)
        original=json.loads(before.read("classification.json"))
        require(original["status"]=="confirmed_guarded_red" and r1["status"]=="confirmed_no_gap","original guarded red to corrected no-gap")
        require(original["control_rows"]==r1["control_rows"],"all original positive control semantic rows byte-equal")
        for old,new in zip(original["witness_rows"],r1["witness_rows"]):
            require(old["key"]==new["key"] and old["desired"]==new["actual"]==new["desired"] and old["legacy"]==old["actual"]==new["legacy"] and old["coverage"]==new["coverage"]==256 and old["desired_diff"]==new["legacy_diff"]==256 and old["legacy_diff"]==new["desired_diff"]==0,"exact actual before/after witness")
        with tempfile.TemporaryDirectory(prefix="r41-original-offline-") as td:
            tmp=pathlib.Path(td)
            dest=tmp/"prior"/PRIOR
            dest.parent.mkdir(parents=True)
            prior=git(root,"show",SOURCE+":"+PRIOR)
            require(sha(prior)==PRIOR_SHA,"exact prior R40 evidence")
            dest.write_bytes(prior)
            extracted=tmp/"actual";extracted.mkdir()
            for name in names:
                (extracted/name).write_bytes(z.read(name))
            replay=subprocess.run([sys.executable,"-B","-c",wrapper,lane,str(extracted)],cwd=tmp/"prior",capture_output=True)
            require(replay.returncode==0 and replay.stdout==z.read("corrected-regression-guard.log") and replay.stderr==b"", "exact strict combined regression guard replay")
            require((extracted/"full-render-regression.json").read_bytes()==z.read("full-render-regression.json"),"byte-identical full-scope receipt")
        return {**info,"archive":archive.name,"manifest_entries":len(manifests),"all_member_hashes":manifests,
                "source_pins":len(paths),"actual_exits":len(labels),"all_exits_zero":True,
                "original_guard_replay_exact":True,"retained_orthographic_guard_replay_exact":True,
                "full_regression_guard_replay_exact":True,"prior_R41_positive_rows_exact":len(r1["control_rows"]),
                "before_after_witness_rows_exact":len(r1["witness_rows"]),
                "classification":r1,"full_scope":json.loads(z.read("full-render-regression.json"))}


if __name__=="__main__":
    if len(sys.argv)!=6:
        raise SystemExit("usage: audit.py <exact source Git tree> <original evidence dir> <cpu|gpu> <exact workflow> <exact execution fragment>")
    root,evidence,workflow,fragment=map(pathlib.Path,(sys.argv[1],sys.argv[2],sys.argv[4],sys.argv[5]))
    row=verify(root.resolve(),evidence.resolve(),sys.argv[3],workflow.resolve(),fragment.resolve())
    print(json.dumps({"schema":"tria-r41-corrected-native-renderer-independent-v1","run":RUN,"helper":HELPER,"helper_tree":HELPER_TREE,"source":SOURCE,"source_tree":SOURCE_TREE,"actual_new_renders":0,"audit":row},indent=2))
