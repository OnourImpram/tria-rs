#!/usr/bin/env python3
"""Offline independent audit of the original R42 native baseline archives.

Pass an exact common test-only source tree (or the exact pinned source files plus Git objects)
and a directory containing both original, unchanged provider ZIPs. This does
not execute any renderer or repair. It verifies the previous actual evidence.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import runpy
import stat
import subprocess
import sys
import zipfile

RUN = 51733787538
HELPER = "a11d764a2c85fb0bbb38e00be58eedec52e7baa1"
HELPER_TREE = "fc410b29c4ae5a79132c228da13ccb2442aa8f6c"
COMMON = "3a8b5d6b5b1d90404e927c8458432b07c508cd1a"
COMMON_TREE = "beb35e3a445bb71d76314e043018ab9ed35c9475"
EVIDENCE_PARENT = "8c53f92d245a8897a5bc6bcb58c927fa9e08a864"
BASE = "af0a66214dbf975bb8ef6104b16689741ac92ee1"
GUARD = "a54213c6bc62f77836d1c6df1517b5cc388e635d3fda2e26e26418f9858c0b28"
EXPECTED = {
    "cpu": {
        "job": 159928632447, "artifact": 17827787673, "bytes": 13623,
        "sha256": "438842e8c78e352b5117c71e4e46dcfded1415bfd0c3a49e5e83d1bed84ca5fe",
        "members": 9, "witnesses": 16, "controls": 38, "compat": 2,
        "receipt": "7b6a63c2767000c6afed96864df3539a450764905400c1de731cd8a13e12ab7c",
        "raw_log": "aa5d061b1e08d5ef75a2870cce8ea6c3afbe70cf09a4e4a3817d4cfe7c45289e",
    },
    "gpu": {
        "job": 159928632685, "artifact": 17828128986, "bytes": 16233,
        "sha256": "66afd7f539d1d154307aef33cd078a3bc6a786dc0fedde8efe8366eb09493bb1",
        "members": 12, "witnesses": 48, "controls": 114, "compat": 6,
        "receipt": "857493816cc55d88de0d3ca7544e34bc7c2405334818af1fc36a87a5bb28ab70",
        "raw_log": "81ec6d33b669684ca68060f761c4a68f76ab7adf527a1e3c605dc123ea5cf352",
    },
}
BASE_MEMBERS = {
    "SHA256SUMS", "classification.json", "helper-paths.txt",
    "renderer.exit", "renderer.log", "source-paths.txt", "source-pins.tsv",
    "source.txt", "toolchain.txt",
}
GPU_MEMBERS = {"vulkan-icd.json", "vulkan-icd.sha256", "vulkan-packages.log"}
digest = lambda raw: hashlib.sha256(raw).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def audit(root, directory, lane):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args])
    require(git("rev-parse", COMMON+"^{tree}").decode().strip() == COMMON_TREE and
            git("rev-parse", COMMON+"^").decode().strip() == EVIDENCE_PARENT and
            git("rev-parse", EVIDENCE_PARENT+"^").decode().strip() == BASE,
            "exact independent common Git source lineage")
    info = EXPECTED[lane]
    archive = directory / f"tria-r42-render-{lane}-baseline.zip"
    raw = archive.read_bytes()
    require(len(raw) == info["bytes"] and digest(raw) == info["sha256"], "provider ZIP")
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None, "ZIP CRC")
        names = z.namelist()
        expected_names = BASE_MEMBERS | (GPU_MEMBERS if lane == "gpu" else set())
        require(len(names) == len(set(names)) == info["members"] and set(names) == expected_names,
                "exact original ZIP membership")
        for i in z.infolist():
            p = PurePosixPath(i.filename)
            require(not p.is_absolute() and ".." not in p.parts and chr(92) not in i.filename
                    and stat.S_ISREG(i.external_attr >> 16), "portable regular ZIP member")
        manifests = {}
        for line in z.read("SHA256SUMS").decode().splitlines():
            h, n = line.split("  ", 1)
            require(re.fullmatch("[0-9a-f]{64}", h) and n.startswith("./"), "strict hash member")
            n = n[2:]
            require(n not in manifests, "unique manifest member")
            manifests[n] = h
        require(set(manifests) == set(names) - {"SHA256SUMS"}, "complete exact hash inventory")
        for n, h in manifests.items():
            require(digest(z.read(n)) == h, f"manifest {n}")
        require(z.read("source.txt").decode().splitlines() == [
                    HELPER, HELPER_TREE, COMMON, COMMON_TREE, EVIDENCE_PARENT], "exact source lineage")
        require(z.read("helper-paths.txt").decode().splitlines() == [
                    ".github/workflows/ci.yml", ".github/workflows/r42-native-baseline.yml"],
                "helper workflow-only scope")
        require(z.read("renderer.exit") == b"101\n", "actual intended red exit")
        paths = []
        for line in z.read("source-pins.tsv").decode().splitlines():
            mode, blob, h, size, p = line.split("\t")
            rel = PurePosixPath(p)
            require(not rel.is_absolute() and ".." not in rel.parts and chr(92) not in p,
                    "portable source path")
            b = git("show", COMMON+":"+p)
            require(git("ls-tree", COMMON, "--", p).decode().strip() ==
                    f"{mode} blob {blob}\t{p}", "exact source Git tree entry")
            require(mode == "100644" and len(b) == int(size) and digest(b) == h
                    and hashlib.sha1(b"blob " + size.encode() + b"\0" + b).hexdigest() == blob,
                    f"exact fixture pin {p}")
            paths.append(p)
        require(len(paths) == len(set(paths)) == 77 and sorted(paths) ==
                z.read("source-paths.txt").decode().splitlines(), "complete exact fixture inventory")
        require(sorted(paths) == sorted(git("diff", "--name-only", BASE, COMMON).decode().splitlines()),
                "complete exact Git diff inventory from accepted source plus evidence parent")
        if lane == "gpu":
            h, icd = z.read("vulkan-icd.sha256").decode().strip().split("  ", 1)
            require(h == digest(z.read("vulkan-icd.json"))
                    and icd == "/usr/share/vulkan/icd.d/lvp_icd.json"
                    and "lvp" in json.loads(z.read("vulkan-icd.json"))["ICD"]["library_path"],
                    "actual pinned software Vulkan ICD")
            require(b"mesa-vulkan-drivers:amd64\t25.2.8-0ubuntu0.24.04.5"
                    in z.read("vulkan-packages.log"), "actual Mesa package")
        guard = root / "scripts/verify-r42-skin-tangent-handedness.py"
        require(digest(guard.read_bytes()) == GUARD and guard.read_bytes() == git("show", COMMON+":scripts/verify-r42-skin-tangent-handedness.py"), "unchanged exact owner guard")
        result = runpy.run_path(str(guard))["classify"](
            z.read("renderer.log").decode(errors="replace"), 101, lane == "gpu")
        replay = (json.dumps(result, indent=2) + "\n").encode()
        require(replay == z.read("classification.json") and digest(replay) == info["receipt"]
                and digest(z.read("renderer.log")) == info["raw_log"], "exact independent owner replay")
        require(result["status"] == "confirmed_guarded_red"
                and result["witnesses"] == result["differing"] == info["witnesses"]
                and result["controls"] == info["controls"] and result["compat"] == info["compat"] and
                len(result["adapters"]) == (3 if lane == "gpu" else 0), "complete actual guarded red")
        return {
            **info, "archive": archive.name, "manifest_entries": len(manifests),
            "all_member_hashes": manifests, "source_pins": len(paths),
            "exact_owner_replay": True, "classification": result,
        }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: audit.py <exact common fixture tree> <original ZIP directory>")
    root, directory = map(Path, sys.argv[1:])
    report = {
        "schema": "tria-r42-native-skin-tangent-handedness-baseline-independent-audit-v1",
        "run": RUN, "helper": HELPER, "helper_tree": HELPER_TREE,
        "common": COMMON, "common_tree": COMMON_TREE, "evidence_parent": EVIDENCE_PARENT, "base": BASE,
        "original_archives": [audit(root, directory, lane) for lane in ("cpu", "gpu")],
        "actual_renderer_replays": 0,
        "scope": "Offline independent exact raw archive verification and original guard replay; "
                 "actual original native CPU and software Vulkan color evidence, not a new render.",
    }
    print(json.dumps(report, indent=2))
