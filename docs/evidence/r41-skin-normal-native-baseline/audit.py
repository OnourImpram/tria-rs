#!/usr/bin/env python3
"""Offline independent audit of the original R41 native baseline archives.

Pass an exact common test-only source tree (or the 21 pinned fixture files)
and a directory containing both original, unchanged provider ZIPs. This does
not execute any renderer or repair. It verifies the previous actual evidence.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import runpy
import stat
import sys
import zipfile

RUN = 51723208835
HELPER = "f58f5894d19d720f54938e128b2b2d7e3b7af3a2"
HELPER_TREE = "f1d93bc3a566c6063580a18f02273596a6cbb10a"
COMMON = "cc4b0416584433fa969c2c157b7c2186e0380450"
COMMON_TREE = "6fc0072e637a23d0b6cca0f9b419d14191c4d7ba"
BASE = "f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9"
GUARD = "ff35b9e1c35fa86cc314a573faa7ce13c995fc76ac02f52976577387e9c95a2a"
EXPECTED = {
    "cpu": {
        "job": 159894582815, "artifact": 17823218771, "bytes": 8432,
        "sha256": "20788b17342181c6836c245914b66926e92d24f7d2474439493b67e1651308a4",
        "members": 10, "witnesses": 4, "controls": 18,
        "receipt": "22d0e39e435cb611fd9309245c93668ba75d85fd5851421dda91437597a163d9",
        "raw_log": "0b21ca5172a0e3fa559d82433f156c7a3afb17ed17319130bd35196a1c87fee3",
    },
    "gpu": {
        "job": 159894582797, "artifact": 17823493010, "bytes": 10063,
        "sha256": "49efa5f47f112911bfe2ebd4d39cb2de3865dd1250898e21dcb21c2cbd7866f0",
        "members": 13, "witnesses": 12, "controls": 54,
        "receipt": "c80d72e01c198bf2c38b9145f6ddaa9ca7588c72240092085e4c8cb6e0b88ca7",
        "raw_log": "787a9ab52d686c0d1d006ec097a1541330fb303337e29c1f807a41be1f23d9b4",
    },
}
BASE_MEMBERS = {
    "SHA256SUMS", "classification.json", "helper-paths.txt", "launch-head.txt",
    "renderer.exit", "renderer.log", "source-paths.txt", "source-pins.tsv",
    "source.txt", "toolchain.txt",
}
GPU_MEMBERS = {"vulkan-icd.json", "vulkan-icd.sha256", "vulkan-packages.log"}
digest = lambda raw: hashlib.sha256(raw).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def audit(root, directory, lane):
    info = EXPECTED[lane]
    archive = directory / f"tria-r41-render-{lane}-baseline.zip"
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
                    HELPER, HELPER_TREE, COMMON, COMMON_TREE, BASE], "exact source lineage")
        require(z.read("launch-head.txt").decode().splitlines() == [HELPER, str(RUN), "1"],
                "exact run attempt")
        require(z.read("helper-paths.txt").decode().splitlines() == [
                    ".github/workflows/ci.yml", ".github/workflows/r41-guarded-native-baselines.yml"],
                "helper workflow-only scope")
        require(z.read("renderer.exit") == b"101\n", "actual intended red exit")
        paths = []
        for line in z.read("source-pins.tsv").decode().splitlines():
            mode, blob, h, size, p = line.split("\t")
            rel = PurePosixPath(p)
            require(not rel.is_absolute() and ".." not in rel.parts and chr(92) not in p,
                    "portable source path")
            b = (root / p).read_bytes()
            require(mode == "100644" and len(b) == int(size) and digest(b) == h
                    and hashlib.sha1(b"blob " + size.encode() + b"\0" + b).hexdigest() == blob,
                    f"exact fixture pin {p}")
            paths.append(p)
        require(len(paths) == len(set(paths)) == 21 and sorted(paths) ==
                z.read("source-paths.txt").decode().splitlines(), "complete exact fixture inventory")
        if lane == "gpu":
            h, icd = z.read("vulkan-icd.sha256").decode().strip().split("  ", 1)
            require(h == digest(z.read("vulkan-icd.json"))
                    and icd == "/usr/share/vulkan/icd.d/lvp_icd.json"
                    and "lvp" in json.loads(z.read("vulkan-icd.json"))["ICD"]["library_path"],
                    "actual pinned software Vulkan ICD")
            require(b"mesa-vulkan-drivers:amd64\t25.2.8-0ubuntu0.24.04.5"
                    in z.read("vulkan-packages.log"), "actual Mesa package")
        guard = root / "scripts/verify-r41-skin-normal-transform.py"
        require(digest(guard.read_bytes()) == GUARD, "unchanged exact owner guard")
        result = runpy.run_path(str(guard))["classify"](
            z.read("renderer.log").decode(errors="replace"), 101, lane == "gpu")
        replay = (json.dumps(result, indent=2) + "\n").encode()
        require(replay == z.read("classification.json") and digest(replay) == info["receipt"]
                and digest(z.read("renderer.log")) == info["raw_log"], "exact independent owner replay")
        require(result["status"] == "confirmed_guarded_red"
                and result["witnesses"] == result["differing"] == info["witnesses"]
                and result["controls"] == info["controls"] and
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
        "schema": "tria-r41-native-skin-normal-baseline-independent-audit-v1",
        "run": RUN, "helper": HELPER, "helper_tree": HELPER_TREE,
        "common": COMMON, "common_tree": COMMON_TREE, "base": BASE,
        "original_archives": [audit(root, directory, lane) for lane in ("cpu", "gpu")],
        "actual_renderer_replays": 0,
        "scope": "Offline independent exact raw archive verification and original guard replay; "
                 "actual original native CPU and software Vulkan color evidence, not a new render.",
    }
    print(json.dumps(report, indent=2))
