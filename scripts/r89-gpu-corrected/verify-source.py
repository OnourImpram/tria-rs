#!/usr/bin/env python3
"""Fail-closed literal source closure for the R89 corrected native GPU owner."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

MAIN = "6ed7ff8397fcfb49ac061867947e83d28545a8fa"
MAIN_TREE = "44542958b40ee8b7e568b28ce1d5b079bb2ef201"
CANONICAL = "d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8"
CANONICAL_TREE = "a138bd11f7e29c1367d6334f38cf85deaedae2f7"
NORMALIZED = "9daa6348d09721a5ddeb38f68c4fcae11f565c62"
NORMALIZED_TREE = "5c453b746fa07a1f0628af83652980dfc6c01550"
PREFORMAT = "6b340d4ee74f9d0097dcd62edd864ec7e601d2c7"
PREFORMAT_TREE = "3300cbbf66c3a91f10fef434c15ce70a05235cc8"
SOURCE_MAP_SHA = "8deb923840abce762c317f5cf80b3c99b6d12dfa610bd6b1c9de6488052bc10c"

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
       "scripts/r86-gpu-depth-capture/verify-depth.py",
       "scripts/r88-gpu-depth-resolve/verify.py",
       "scripts/r89-gpu-clearcoat-factors/verify.py"}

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
    need(identity(NORMALIZED) == (NORMALIZED_TREE, [PREFORMAT]), "exact normalized formatter lineage")
    need(identity(PREFORMAT) == (PREFORMAT_TREE, [CANONICAL]), "exact preformat product lineage")
    need(identity(CANONICAL) == (CANONICAL_TREE, [MAIN]), "exact old canonical lineage")
    need(identity(MAIN)[0] == MAIN_TREE, "accepted exact old main tree")
    need(not git("status", "--porcelain", "--untracked-files=no"), "tracked clean")
    p = Path(__file__).with_name("source-pins.json")
    source = p.read_bytes()
    need(sha(source) == SOURCE_MAP_SHA, "owner source-map literal SHA")
    pins = strict(source)
    actual = closure(NORMALIZED)
    need(set(TOP) <= set(actual) and closure(helper) == actual, "complete normalized source closure and unchanged helper closure")
    need(set(pins) == set(actual), "exact pinned path set")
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
    print(json.dumps({"schema": "tria-r89-native-gpu-corrected-source-v1", "helper": helper,
         "helperTree": tree, "normalized": NORMALIZED, "normalizedTree": NORMALIZED_TREE,
         "preformat": PREFORMAT, "preformatTree": PREFORMAT_TREE, "canonical": CANONICAL, "canonicalTree": CANONICAL_TREE,
         "main": MAIN, "mainTree": MAIN_TREE, "paths": len(pins), "sourceBytes": total,
         "sourceMap": {"bytes":len(source), "sha256":sha(source)},
         "allLiteral": True, "trackedClean": True}, sort_keys=True, indent=2))

if __name__ == "__main__":
    main()
