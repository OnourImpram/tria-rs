#!/usr/bin/env python3
"""R86 immutable old source closure before/after gate."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

FROZEN = {
  "crates/tria-wgpu/src/r86_ordinary_depth_graph_tests.rs": {
    "blob": "e4279f2f2215407f84f4e193ba32b59ff97fa9f2",
    "bytes": 2958,
    "sha256": "54df9875b694027573d14a8bc94caf2f2760e0fdc50296b7f32d551937bb3656"
  },
  "crates/tria-wgpu/tests/r86_gpu_depth_capture_desired.rs": {
    "blob": "6aca5193c3571b7953c5d6e5f33180e5b12dd3ef",
    "bytes": 1228,
    "sha256": "598face2677338b6d3fdf6baff92726e6919778b0a3795a25b88282499e27476"
  },
  "crates/tria-wgpu/tests/r86_gpu_depth_capture_legacy.rs": {
    "blob": "8f6422ad034d59515229c50c47ec8c5d1710ef40",
    "bytes": 562,
    "sha256": "4d37e513a310535f3835d02025106615ca26fd8076bef9d18c19e0002edaa43a"
  },
  "crates/tria-wgpu/tests/r86_gpu_depth_capture_support/mod.rs": {
    "blob": "613cb34a288a39ae6a2c80a5b71322fd05814022",
    "bytes": 24554,
    "sha256": "e4615222228bf68f28c4402650dd1bc8517b9e355b05034913b627936ebf5d76"
  },
  "scripts/r86-gpu-depth-capture/verify-depth.py": {
    "blob": "a039eec090ed03d427fd7ee5aae0268b06e65f89",
    "bytes": 14330,
    "sha256": "989e7bfcdd3ffea008b72711ffb1bbf7a7928ace1b7446ec9e3af3adf2009848"
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "bytes": 261705,
    "sha256": "cc4464476758e5e252b4e82fcefa4eb1a7a43977171f07b086c7f6b2bb806fa7",
    "blob": "173cfa6d3dd1e000c384897c76cdb84b67d02d6b"
  }
}
RETAINED = {
  "crates/tria-wgpu/tests/r74_display_capture_desired.rs": {
    "blob": "a5d859182de729dfa4dd19f51fb8c908f72d683c",
    "bytes": 7290,
    "sha256": "5d03388a4529d0fa243c15ea8e5422abaecaf9c7e1210ca5b2855291e12c5e5b"
  },
  "crates/tria-wgpu/tests/r74_display_capture_support/mod.rs": {
    "blob": "8706882a0cb5caead8abb35718711ae185a0db6a",
    "bytes": 11193,
    "sha256": "c968f8604c206f1ec3f9ec5769f459edc55430e7cf49204d0aee95abf70b3a6b"
  },
  "crates/tria-wgpu/src/r54_static_bundle_tests.rs": {
    "blob": "35b852ae552299293c5a5dbb34cb92fb3800eff4",
    "bytes": 60733,
    "sha256": "7632fcf6d93f206ec39752e4bdc90573117e4bdc398fae5ca5a3ce47e0ba33cd"
  }
}
ROOT_FILES = {"AGENTS.md", "Cargo.toml", "Cargo.lock", "rust-toolchain.toml"}
PREFIX = "scripts/r86-gpu-old"
GPU = "crates/tria-wgpu/src/gpu.rs"
GPU_OLD = {
  "old": {
    "bytes": 261575,
    "sha256": "042e9f58c124edd41ea699ebbd403cd7e07db2a06e28fbbe020034bc92d07ff5",
    "blob": "aa0376905f81166e93d6be09babd9d44c7cf9347"
  },
  "new": {
    "bytes": 261705,
    "sha256": "cc4464476758e5e252b4e82fcefa4eb1a7a43977171f07b086c7f6b2bb806fa7",
    "blob": "173cfa6d3dd1e000c384897c76cdb84b67d02d6b"
  }
}

def h(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args])


def object_id(name):
    value = os.environ[name]
    assert re.fullmatch(r"[0-9a-f]{40}", value), (name, value)
    return value


def identity(commit):
    raw = git("cat-file", "commit", commit)
    header = raw.split(b"\n\n", 1)[0].splitlines()
    tree = [r[5:].decode("ascii") for r in header if r.startswith(b"tree ")]
    parents = [r[7:].decode("ascii") for r in header if r.startswith(b"parent ")]
    assert len(tree) == 1
    return {"commit": commit, "tree": tree[0], "parents": parents}


def tree_entries(commit):
    result = {}
    for row in git("ls-tree", "-rz", commit).split(b"\0"):
        if not row:
            continue
        meta, raw = row.split(b"\t", 1)
        mode, typ, blob = meta.decode("ascii").split()
        path = raw.decode("utf-8")
        assert path not in result
        result[path] = (mode, typ, blob)
    return result


def native(path):
    return path in ROOT_FILES or (path.startswith("crates/") and not path.startswith("crates/tria-wasm/"))


def bytes_map(data):
    return {
        "bytes": len(data),
        "sha256": h(data),
        "blob": hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest(),
    }


def check(owner, items, expected, path):
    mode, typ, blob = items[path]
    assert mode in ("100644", "100755") and typ == "blob" and blob == expected["blob"], path
    data = git("cat-file", "blob", blob)
    assert bytes_map(data) == expected, (owner, path)
    return data


def main():
    assert len(sys.argv) == 2
    main_sha = object_id("R86_MAIN_SHA")
    canonical_sha = object_id("R86_CANONICAL_SHA")
    main_id = identity(main_sha)
    can_id = identity(canonical_sha)
    helper_sha = object_id("GITHUB_SHA")
    helper_id = identity(helper_sha)
    assert git("rev-parse", "HEAD").decode().strip() == helper_sha
    assert git("rev-parse", "HEAD^{tree}").decode().strip() == helper_id["tree"]
    assert main_id["tree"] == object_id("R86_MAIN_TREE")
    assert can_id["tree"] == object_id("R86_CANONICAL_TREE")
    assert can_id["parents"] == [main_sha] and helper_id["parents"] == [canonical_sha]
    # Use literal commit headers, not rev-list %P whose shallow parent can be suppressed.
    assert git("status", "--porcelain", "--untracked-files=no") == b""
    main_map, canonical_map, helper_map = [tree_entries(x) for x in (main_sha, canonical_sha, helper_sha)]
    source_list = sorted(p for p in canonical_map if native(p))
    assert source_list == sorted(p for p in helper_map if native(p))
    assert ROOT_FILES <= set(source_list)
    assert all(helper_map[p] == canonical_map[p] for p in source_list)
    manifest = Path(PREFIX, "source.sha256").read_bytes()
    assert h(manifest) == os.environ["R86_SOURCE_SHA"]
    expected_count = int(os.environ["R86_SOURCE_COUNT"])
    expected_total = int(os.environ["R86_SOURCE_TOTAL"])
    rows = {}
    for line in manifest.decode("utf-8").splitlines():
        sha, p = line.split("  ", 1)
        assert re.fullmatch(r"[0-9a-f]{64}", sha) and p not in rows
        rows[p] = sha
    assert list(rows) == source_list and len(rows) == expected_count
    assert manifest == "".join(f"{sha}  {p}\n" for p, sha in rows.items()).encode()
    total = 0
    for p, sha in rows.items():
        path = Path(p)
        mode, typ, blob = canonical_map[p]
        assert mode in ("100644", "100755") and typ == "blob" and path.is_file() and not path.is_symlink(), p
        data = path.read_bytes()
        got = bytes_map(data)
        assert got["blob"] == blob and got["sha256"] == sha, p
        total += len(data)
    assert total == expected_total
    # Frozen R86 owner fixture-only module and guard; exact prior GPU file,
    # no executable source overlay, all guard bytes tracked in canonical.
    for p, record in FROZEN.items():
        assert helper_map[p] == canonical_map[p] and bytes_map(Path(p).read_bytes()) == record
        check("canonical", canonical_map, record, p)
        if p != GPU:
            assert p not in main_map, p
    check("main", main_map, GPU_OLD["old"], GPU)
    old_gpu = git("cat-file", "blob", GPU_OLD["old"]["blob"])
    new_gpu = Path(GPU).read_bytes()
    registration = (
        b'\n#[cfg(all(test, not(target_arch = "wasm32")))]\n'
        b'#[path = "r86_ordinary_depth_graph_tests.rs"]\n'
        b'mod r86_ordinary_depth_graph_tests;\n'
    )
    assert new_gpu == old_gpu + registration
    for p, record in RETAINED.items():
        check("main", main_map, record, p)
        check("canonical", canonical_map, record, p)
        assert helper_map[p] == canonical_map[p] and bytes_map(Path(p).read_bytes()) == record
    result = {
        "schema": 1, "main": main_id, "canonical": can_id, "helper": helper_id,
        "closure_count": len(rows), "closure_bytes": total, "closure_sha256": h(manifest),
        "frozen": FROZEN, "retained": RETAINED, "ordinary_test_registration_only": True,
        "tracked_status_clean": True,
    }
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"R86_SOURCE_PASS main={main_sha} canonical={canonical_sha} helper={helper_sha} closure={len(rows)} bytes={total}")


if __name__ == "__main__":
    main()
