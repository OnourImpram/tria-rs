#!/usr/bin/env python3
"""Bind the permanent R74 native capture proof to its exact current Git source."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

HERE = Path(__file__).resolve().parent
HELPER = "scripts/r74-display-capture"
FROZEN = {
    "fixture-pins.sha256": "0602e31d6584e5cfddcf1af15287e7ba485fd71bade0d9a5b8e3752f0b6f5fbe",
    "old-actual-joined.json": "cbabe4d9abf2d5a929966db7e4b49b25f506775674940079aea5b9bf47c9253f",
    "verify-r74-display-capture.py": "5c6c3d9e142819a41bdd8686648c61585e05cd974fd4ac6645446c77faa2d5de",
}
HELPERS = set(FROZEN) | {"run-quality.sh", "verify-quality-inputs.py"}
FIXTURES = {
    "crates/tria-wgpu/tests/r74_display_capture_api.rs",
    "crates/tria-wgpu/tests/r74_display_capture_desired.rs",
    "crates/tria-wgpu/tests/r74_display_capture_legacy.rs",
    "crates/tria-wgpu/tests/r74_display_capture_support/mod.rs",
}
# Current, NOT historical pins: future product changes must run the same regression.
CURRENT = (
    "Cargo.toml", "Cargo.lock", "rust-toolchain.toml",
    "crates/tria-render/src/frame.rs",
    "crates/tria-wgpu/Cargo.lock", "crates/tria-wgpu/Cargo.toml",
    "crates/tria-wgpu/shaders/clustered_pbr_v5.wgsl",
    "crates/tria-wgpu/src/baked_lightmap.rs", "crates/tria-wgpu/src/cache.rs",
    "crates/tria-wgpu/src/display_capture.rs", "crates/tria-wgpu/src/gpu.rs",
    "crates/tria-wgpu/src/lib.rs", "crates/tria-wgpu/src/pipeline.rs",
    "crates/tria-wgpu/src/readback.rs", "crates/tria-wgpu/src/scene.rs",
)


def need(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def data_row(data):
    return {"bytes": len(data), "sha256": digest(data)}


def manifest(data, keys):
    rows = {}
    text = data.decode("ascii")
    need(text.endswith("\n"), "manifest missing terminal newline")
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._/-]+)", line)
        need(match is not None, "invalid manifest row")
        sha, name = match.groups()
        p = PurePosixPath(name)
        need(not p.is_absolute() and ".." not in p.parts and p.as_posix() == name,
             "unsafe manifest path")
        need(name not in rows, "duplicate manifest entry")
        rows[name] = sha
    need(set(rows) == set(keys), "exact manifest inventory")
    return rows


def source_identity(head, commit, event_sha, github_actions):
    need(re.fullmatch(r"[0-9a-f]{40}", head) is not None, "invalid current HEAD")
    header = commit.split(b"\n\n", 1)[0]
    trees = [x.decode("ascii") for x in re.findall(rb"(?m)^tree ([0-9a-f]{40})$", header)]
    parents = [x.decode("ascii") for x in re.findall(rb"(?m)^parent ([0-9a-f]{40})$", header)]
    need(len(trees) == 1, "invalid exact commit tree")
    if github_actions:
        need(bool(event_sha), "GitHub Actions requires current GITHUB_SHA")
    if event_sha:
        need(event_sha == head, "current checkout does not match GITHUB_SHA")
    return {"commit": head, "tree": trees[0], "parents": parents,
            "github_sha": event_sha or None,
            "binding": "github_event_checkout" if github_actions else "local_git_checkout"}


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def tracked_bytes(root, path):
    p = root / path
    need(p.is_file() and not p.is_symlink(), "expected regular tracked file: " + path)
    data = p.read_bytes()
    need(data == git(root, "show", "HEAD:" + path), "worktree differs from HEAD: " + path)
    return data


def binding(root):
    root = root.resolve()
    need(Path(os.fsdecode(git(root, "rev-parse", "--show-toplevel").strip())).resolve() == root,
         "run against the exact Git repository root")
    need((root / HELPER).resolve() == HERE, "helper is not in current repository")
    need(not git(root, "status", "--porcelain", "--untracked-files=all"),
         "current checkout must be clean")
    # A skip-worktree/assume-unchanged entry can mask changed source from git status.
    tags = git(root, "ls-files", "-v", "-z").split(b"\0")
    need(all(not entry or entry.startswith(b"H ") for entry in tags),
         "unexpected hidden or unmerged tracked path")
    head = git(root, "rev-parse", "HEAD").decode("ascii").strip()
    identity = source_identity(head, git(root, "cat-file", "-p", head),
                               os.environ.get("GITHUB_SHA"),
                               os.environ.get("GITHUB_ACTIONS") == "true")
    need(git(root, "rev-parse", "HEAD^{tree}").decode("ascii").strip() == identity["tree"],
         "current commit/tree mismatch")
    tree = git(root, "ls-tree", "-r", "-z", "HEAD")
    helper_manifest = tracked_bytes(root, HELPER + "/helper-pins.sha256")
    helpers = manifest(helper_manifest, HELPERS)
    need(all(helpers[k] == v for k, v in FROZEN.items()), "frozen guard/old/fixture pin drift")
    helper_rows = {}
    for name, sha in helpers.items():
        data = tracked_bytes(root, HELPER + "/" + name)
        need(digest(data) == sha, "helper digest mismatch: " + name)
        helper_rows[name] = data_row(data)
    fixture_rows = {}
    for path, sha in manifest(tracked_bytes(root, HELPER + "/fixture-pins.sha256"), FIXTURES).items():
        data = tracked_bytes(root, path)
        need(digest(data) == sha, "frozen fixture digest mismatch: " + path)
        fixture_rows[path] = data_row(data)
    return {"source": identity, "tracked_clean": True,
            "git_tree_inventory": {**data_row(tree), "entries": tree.count(b"\0")},
            "helper_manifest": data_row(helper_manifest),
            "helper_files": helper_rows, "frozen_fixture_files": fixture_rows,
            "current_product_files": {name: data_row(tracked_bytes(root, name)) for name in CURRENT}}


def self_test():
    sha, head, tree, parent = "1" * 64, "2" * 40, "3" * 40, "4" * 40
    good = (sha + "  a/b\n").encode("ascii")
    need(manifest(good, {"a/b"}) == {"a/b": sha}, "positive manifest")
    header = ("tree " + tree + "\nparent " + parent + "\nauthor A <a@b> 0 +0000\n\nmessage\n").encode()
    need(source_identity(head, header, head, True)["parents"] == [parent], "event source identity")
    need(source_identity(head, header, None, False)["binding"] == "local_git_checkout", "local identity")
    bad = [
        (manifest, (good[:-1], {"a/b"})),
        (manifest, (good + good, {"a/b"})),
        (manifest, (good, {"a/c"})),
        (manifest, ((sha + "  ../b\n").encode(), {"../b"})),
        (manifest, ((sha + "  /a/b\n").encode(), {"/a/b"})),
        (manifest, ((sha + "  a//b\n").encode(), {"a//b"})),
        (manifest, (good.replace(b"1", b"G", 1), {"a/b"})),
        (source_identity, (head, header, parent, True)),
        (source_identity, (head, header, None, True)),
        (source_identity, ("bad", header, None, False)),
        (source_identity, (head, b"no tree\n\nmessage", head, True)),
    ]
    for fn, args in bad:
        try:
            fn(*args)
        except ValueError:
            continue
        raise AssertionError("invalid source binding accepted")
    print("Parser-only: three source/manifest positives, eleven malformed observations rejected. No native runtime claim.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[1])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if args.out is None:
        parser.error("--out is required unless --self-test is used")
    receipt = binding(args.root)
    args.out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
