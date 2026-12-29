#!/usr/bin/env python3
"""Fail-closed direct R90 corrected GPU owner source and exact old fixture lineage."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

MAIN = "3701e887bccf1c54a2c3b54ec864ef1f61241652"
MAIN_TREE = "9ee55b6c62f4e7297ba75f91ece551bf264d0e8d"
CANONICAL = "5337bb2ba821b8ea66cd0ee1fd8272f80459ac28"
CANONICAL_TREE = "73d5fac380054c2809fd7327fca0712e61f3ec82"
PREFORMAT = "3771b95bcc51efad4c6a88eab2d06ba42fd2c7b2"
PREFORMAT_TREE = "a7d761950d21e3b604ad7e98f4910a6a811cb217"
NORMALIZED = "76c710779c18ab2c6422e6368e3d9e380597da2f"
NORMALIZED_TREE = "01f1acd021a6e6d751300c27456b980d553e7eff"
SOURCE_MAP_SHA = "7d35432fe92191d3fe17041cf03560519d13c3a0fda34d91c57cb43db11dccc3"

def need(condition, message):
    if not condition:
        raise AssertionError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def strict(data):
    def obj(rows):
        result = {}
        for key, val in rows:
            need(key not in result, "duplicate JSON key: " + key)
            result[key] = val
        return result
    return json.loads(data, object_pairs_hook=obj)

def git(*args):
    return subprocess.check_output(["git", *args])

def identity(commit):
    need(git("rev-parse", commit).decode().strip() == commit, "literal commit identity")
    lines = git("cat-file", "-p", commit).split(b"\n\n", 1)[0].splitlines()
    tree = [line[5:].decode() for line in lines if line.startswith(b"tree ")]
    parents = [line[7:].decode() for line in lines if line.startswith(b"parent ")]
    need(len(tree) == 1, "single commit tree")
    return tree[0], parents

TOP = {".gitattributes", "Cargo.lock", "Cargo.toml", "rust-toolchain.toml", "rustfmt.toml",
       "scripts/r89-gpu-clearcoat-factors/verify.py",
       "scripts/r90-gpu-specular-maps/verify.py",
       "scripts/r90-studio-local-rotation/verify-rotation.py"}

# Frozen exact prospective fixture bytes, not generated or replaced in CI.
FROZEN = {
  "crates/tria-wgpu/tests/r90_gpu_specular_maps_api.rs": {
    "mode": "100644",
    "blob": "1a91edd0a91094656f1d6e3a366d003758805a55",
    "bytes": 615,
    "sha256": "04c389f813369ed03ee47e5386c3221e44412756213487900a5dc46b785e8a8e"
  },
  "crates/tria-wgpu/tests/r90_gpu_specular_maps_desired.rs": {
    "mode": "100644",
    "blob": "94f4540ab5c0e56d13ee2053ca5c8d04a6f7c3c5",
    "bytes": 1971,
    "sha256": "8d04bdf6755bdf51e99ff339b269722413465fa7243172ab2757f5b84bf7c3ef"
  },
  "crates/tria-wgpu/tests/r90_gpu_specular_maps_legacy.rs": {
    "mode": "100644",
    "blob": "7c597e86845a601e30283710fb2ed0a159a571a3",
    "bytes": 293,
    "sha256": "128c0d504775446535958b7cc18e291139eb043a01b08829d9bb79d7f132a913"
  },
  "crates/tria-wgpu/tests/r90_gpu_specular_maps_support/mod.rs": {
    "mode": "100644",
    "blob": "3b394ba46d1a9ec82f0a51c63f38e0f61a96c573",
    "bytes": 31845,
    "sha256": "ab248aa56078b8b5105c85afd75ecfb9f0668dfd7af52e104c55d17c6b2ea830"
  },
  "scripts/r90-gpu-specular-maps/verify.py": {
    "mode": "100644",
    "blob": "526157176bdab4126012de32c7ac6fa3db329053",
    "bytes": 21241,
    "sha256": "d63cc3855cdf1a6f6448dca312ec64683997b1f4794d4718a9bdc01096632275"
  }
}

def closure(commit):
    rows = {}
    for entry in git("ls-tree", "-r", "-z", commit).split(b"\0"):
        if not entry:
            continue
        spec, path = entry.split(b"\t", 1)
        path = path.decode()
        if not (path.startswith("crates/") or path in TOP):
            continue
        mode, typ, blob = spec.decode().split()
        need(typ == "blob" and mode in ("100644", "100755"), "regular tracked source: " + path)
        need(path not in rows, "unique tracked source: " + path)
        rows[path] = (mode, blob)
    return rows

def main():
    need(len(sys.argv) == 2, "usage: verify-source.py expected-helper-head")
    helper = sys.argv[1]
    need(git("rev-parse", "HEAD").decode().strip() == helper, "exact checked out helper")
    tree, parents = identity(helper)
    need(parents == [NORMALIZED], "sole exact normalized parent")
    need(identity(NORMALIZED) == (NORMALIZED_TREE, [PREFORMAT]), "exact normalized lineage")
    need(identity(PREFORMAT) == (PREFORMAT_TREE, [CANONICAL]), "exact product lineage")
    need(identity(CANONICAL) == (CANONICAL_TREE, [MAIN]), "exact genuine old canonical lineage")
    need(identity(MAIN)[0] == MAIN_TREE, "accepted exact old main tree")
    need(not git("status", "--porcelain", "--untracked-files=no"), "tracked clean")
    p = Path(__file__).with_name("source-pins.json")
    source = p.read_bytes()
    need(sha(source) == SOURCE_MAP_SHA, "owner source-map literal SHA")
    pins = strict(source)
    actual = closure(NORMALIZED)
    need(set(TOP) <= set(actual) and closure(helper) == actual, "complete normalized source closure and unchanged helper closure")
    need(set(pins) == set(actual), "exact pinned path set")
    old = closure(CANONICAL)
    for n, row in FROZEN.items():
        blob = git("show", CANONICAL + ":" + n)
        need(old.get(n) == (row["mode"], row["blob"]) and len(blob) == row["bytes"]
             and sha(blob) == row["sha256"] and git("show", PREFORMAT + ":" + n) == blob,
             "literal immutable genuine old fixture, unchanged before formatting " + n)
    # Python guard is not a formatter target. Rust formatting is admitted
    # only through the exact common normalized source map and root formatter gate.
    guard = "scripts/r90-gpu-specular-maps/verify.py"
    need(pins[guard] == FROZEN[guard], "literal frozen actual old/new oracle")
    product={
        "crates/tria-wgpu/shaders/specular_maps.wgsl": "A",
        "crates/tria-wgpu/src/specular_maps.rs": "A",
        "crates/tria-wgpu/src/lib.rs": "M",
        "crates/tria-wgpu/src/gpu.rs": "M",
        "crates/tria-wgpu/src/opacity_map.rs": "M",
        "crates/tria-wgpu/src/baked_lightmap.rs": "M",
        "crates/tria-wgpu/src/clearcoat_factors.rs": "M",
    }
    diff=git("diff", "--name-status", "--no-renames", CANONICAL, PREFORMAT).decode().splitlines()
    owner_delta={n:s for s,n in (line.split("\t",1) for line in diff) if n.startswith("crates/tria-wgpu/")}
    need(owner_delta == product, "exact seven native product paths, no ordinary shader/cache/fixture change")
    retained={
        "crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_api.rs":"bd1d719982eac55253c0dcd19851a56902310f8a0b7f6862210376eb4e3cb28e",
        "crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_legacy.rs":"b20c374d1385fd334af55bea5c868b9656a657d21e9f23872d4cb44232719e01",
        "crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_desired.rs":"06b071204eba71ca85eb9e0bac3c80081946c7b2fc57cfe24ade81a8ad1388c1",
        "crates/tria-wgpu/tests/r89_gpu_clearcoat_factors_support/mod.rs":"373000c6417319693d6c9aa25cbe10673942a29a87cf51bbeba57a8dc3ebd495",
        "scripts/r89-gpu-clearcoat-factors/verify.py":"744a018124b9e6f035a45f1f6025a0378a30edc6852248ae0a40d9ce925bfc88",
    }
    need(all(pins[n]["sha256"] == d for n,d in retained.items()), "exact R89 retained fixture/guard after sole two unused declarations removed")
    delta=git("diff", "--name-status", "--no-renames", MAIN, CANONICAL).decode().splitlines()
    changes={line.split("\t",1)[1]:line.split("\t",1)[0] for line in delta}
    need(len(changes)==len(delta) and all(changes.get(n)=="A" for n in FROZEN), "exact owner new test-only additions")
    total = 0
    for name, row in sorted(pins.items()):
        mode, blob = actual[name]
        path = Path(name)
        need(path.is_file() and not path.is_symlink() and path.resolve() == (Path.cwd() / name), "regular checkout source: " + name)
        data = path.read_bytes()
        observed = {"mode": mode, "blob": blob, "bytes": len(data), "sha256": sha(data)}
        need(observed == row, "direct Git mode/blob and bytes: " + name)
        # Full represented file bytes joined cryptographically to the Git blob;
        # no need to spawn a Git subprocess once per source.
        git_digest = hashlib.sha1(("blob " + str(len(data)) + "\0").encode() + data).hexdigest()
        need(git_digest == blob, "git object literal bytes: " + name)
        total += len(data)
    print(json.dumps({"schema": "tria-r90-native-gpu-corrected-source-v1", "helper": helper,
         "helperTree": tree, "canonical": CANONICAL, "canonicalTree": CANONICAL_TREE,
         "main": MAIN, "mainTree": MAIN_TREE, "preformat": PREFORMAT, "preformatTree": PREFORMAT_TREE,
         "normalized": NORMALIZED, "normalizedTree": NORMALIZED_TREE, "paths": len(pins), "sourceBytes": total,
         "sourceMap": {"bytes":len(source), "sha256":sha(source)},
         "allLiteral": True, "trackedClean": True}, sort_keys=True, indent=2))

if __name__ == "__main__":
    main()
