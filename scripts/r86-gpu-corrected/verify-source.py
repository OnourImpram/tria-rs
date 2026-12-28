#!/usr/bin/env python3
"""R86 corrected immutable source closure and historical sibling lineage gate."""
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
PREFIX = "scripts/r86-gpu-corrected"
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


def manifest_rows(filename):
    raw = (Path(PREFIX) / filename).read_bytes()
    result = {}
    for line in raw.decode("utf-8").splitlines():
        sha, path = line.split("  ", 1)
        assert re.fullmatch(r"[0-9a-f]{64}", sha) and path not in result
        result[path] = sha
    assert raw == "".join(f"{sha}  {p}\n" for p, sha in result.items()).encode()
    assert list(result) == sorted(result)
    return raw, result


def main():
    assert len(sys.argv) == 2
    base, old, can, fmt, normalized, helper = [
        object_id(p) for p in (
            "R86_MAIN_SHA", "R86_OLD_CANONICAL_SHA", "R86_CANONICAL_SHA",
            "R86_PREFORMAT_SHA", "R86_NORMALIZED_SHA", "GITHUB_SHA",
        )
    ]
    base_id, old_id, can_id, fmt_id, normalized_id, helper_id = map(identity, (base, old, can, fmt, normalized, helper))
    for id_, env in zip(
        (base_id, old_id, can_id, fmt_id, normalized_id),
        ("R86_MAIN_TREE", "R86_OLD_CANONICAL_TREE", "R86_CANONICAL_TREE", "R86_PREFORMAT_TREE", "R86_NORMALIZED_TREE"),
        strict=True,
    ):
        assert id_["tree"] == object_id(env), id_
    assert old_id["parents"] == can_id["parents"] == [base]
    assert fmt_id["parents"] == [can] and normalized_id["parents"] == [fmt] and helper_id["parents"] == [normalized]
    assert git("rev-parse", "HEAD").decode().strip() == helper
    assert git("rev-parse", "HEAD^{tree}").decode().strip() == helper_id["tree"]
    assert git("status", "--porcelain", "--untracked-files=no") == b""
    base_map, old_map, canonical_map, preformat_map, normalized_map, helper_map = map(
        tree_entries, (base, old, can, fmt, normalized, helper)
    )
    studio = "apps/studio/src/r86_local_ibl_tests.rs"
    assert {p for p in old_map.keys() | canonical_map.keys() if old_map.get(p) != canonical_map.get(p)} == {studio}
    for commit_map, digest in ((old_map, "b4d7f7bf39ff1b769f0d6494ee0b4ecd6fc93fd38dab3ff33cb16303fd934bc9"),
                               (canonical_map, "18c919cc2e258536f180b00fff774dbeaf1474fcf86b5e90ea3aad9e7dd39a34")):
        assert h(git("cat-file", "blob", commit_map[studio][2])) == digest
    old_manifest, old_rows = manifest_rows("old-source.sha256")
    assert h(old_manifest) == "4041eadf858726d209437b80d2febe97885dc322cdf6554c34f37d1ad0895197"
    assert len(old_rows) == 820
    assert list(old_rows) == sorted(p for p in old_map if native(p)) == sorted(p for p in canonical_map if native(p))
    old_total = 0
    for p, digest in old_rows.items():
        assert old_map[p] == canonical_map[p]
        data = git("cat-file", "blob", old_map[p][2])
        assert h(data) == digest, p
        old_total += len(data)
    assert old_total == 11489401
    manifest, rows = manifest_rows("source.sha256")
    assert h(manifest) == os.environ["R86_SOURCE_SHA"]
    assert len(rows) == int(os.environ["R86_SOURCE_COUNT"])
    assert list(rows) == sorted(p for p in normalized_map if native(p)) == sorted(p for p in helper_map if native(p))
    total = 0
    for p, digest in rows.items():
        assert helper_map[p] == normalized_map[p]
        mode, typ, blob = normalized_map[p]
        path = Path(p)
        assert mode in ("100644", "100755") and typ == "blob" and path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        got = bytes_map(data)
        assert got["blob"] == blob and got["sha256"] == digest, p
        total += len(data)
    assert total == int(os.environ["R86_SOURCE_TOTAL"])
    # Frozen actual old source before formatting. Exact normalized rows are
    # separately bound by root's admitted formatter archive and owner map.
    owner_pins = Path(PREFIX, "owner-source.json").read_bytes()
    assert h(owner_pins) == os.environ["R86_OWNER_SOURCE_SHA"]
    pins = json.loads(owner_pins)
    assert pins["canonical"] == can and pins["preformat"] == fmt and pins["normalized"] == normalized
    assert pins["normalized_tree"] == normalized_id["tree"]
    expected_pins = FROZEN.keys() | RETAINED.keys() | {
        "crates/tria-wgpu/src/depth_capture.rs", "crates/tria-wgpu/src/transient.rs",
        "crates/tria-wgpu/src/lib.rs", "crates/tria-wgpu/src/lighting_yaw.rs",
    }
    assert pins["paths"].keys() == expected_pins
    for p, record in FROZEN.items():
        check("old", old_map, record, p)
        check("canonical", canonical_map, record, p)
        if p != GPU:
            assert p not in base_map
    old_gpu = check("main", base_map, GPU_OLD["old"], GPU)
    can_gpu = check("canonical", canonical_map, GPU_OLD["new"], GPU)
    assert can_gpu == old_gpu + (b'\n#[cfg(all(test, not(target_arch = "wasm32")))]\n'
        b'#[path = "r86_ordinary_depth_graph_tests.rs"]\n'
        b'mod r86_ordinary_depth_graph_tests;\n')
    for p, record in RETAINED.items():
        check("main", base_map, record, p)
        check("canonical", canonical_map, record, p)
    for p, pair in pins["paths"].items():
        check("preformat", preformat_map, pair["preformat"], p)
        data = check("normalized", normalized_map, pair["normalized"], p)
        assert helper_map[p] == normalized_map[p] and Path(p).read_bytes() == data
        if p in FROZEN and p != GPU:
            assert pair["preformat"] == FROZEN[p], p
        if p in RETAINED:
            assert pair["preformat"] == RETAINED[p] and pair["normalized"] == RETAINED[p], p
        if p.endswith("verify-depth.py"):
            assert pair["normalized"] == FROZEN[p]
    result = {
        "schema": 1, "main": base_id, "old_canonical": old_id, "canonical": can_id,
        "preformat": fmt_id, "normalized": normalized_id, "helper": helper_id,
        "old_native_closure_v1_v2_literal_equal": True, "old_native_paths": 820,
        "old_native_bytes": old_total, "closure_count": len(rows), "closure_bytes": total,
        "closure_sha256": h(manifest), "owner_source_pins": pins, "tracked_status_clean": True,
    }
    Path(sys.argv[1]).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(f"R86_SOURCE_PASS main={base} canonical={can} normalized={normalized} helper={helper} closure={len(rows)} bytes={total} old_sibling_native_literal=true")


if __name__ == "__main__":
    main()
