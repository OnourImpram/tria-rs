#!/usr/bin/env python3
"""R86 test-only lineage and literal bytes gate. No runtime or write."""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ACCEPTED = "3f928c115d7b200ce60cceada805025ab216a18b"
ACCEPTED_TREE = "e3b972e1166dc280f12ffde8afb1cb370a3fd9de"
CANONICAL_TREE = "becb30780ec7e5c486c7fef65b3529b1d1ad405d"
SOURCE_MAP_SHA = "d791a76475247e480e8ddf5568721bdc50c64db57ad39c3c4ff098892f56026f"
CONTROL = {"scripts/r86-root-proof/root-gate.py", "scripts/r86-root-proof/source-map.json",
           "scripts/r86-root-proof/helper-map.json", "scripts/r86-root-old/verify.sh", ".github/workflows/ci.yml"}
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def insist(ok, message):
    if not ok:
        raise SystemExit("R86 ROOT GATE: " + message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe(path):
    p = pathlib.PurePosixPath(path)
    insist(not p.is_absolute() and p.as_posix() == path and path and
            all(x not in ("", ".", "..") for x in p.parts) and
            "\\" not in path and "\x00" not in path and "\n" not in path, "unsafe path")
    return p


def checked_map(path, expected):
    raw = pathlib.Path(path).read_bytes()
    insist(sha(raw) == expected, "map SHA mismatch")
    data = json.loads(raw)
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", default=".")
    p.add_argument("--source-map", required=True)
    p.add_argument("--mode", choices=("staged", "canonical", "hosted"), required=True)
    p.add_argument("--canonical")
    p.add_argument("--helper")
    p.add_argument("--helper-map")
    p.add_argument("--helper-map-sha")
    a = p.parse_args()
    root = pathlib.Path(a.repo).resolve()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args])

    def identity(commit):
        v = git("show", "-s", "--format=%H%n%T%n%P", commit).decode().splitlines()
        insist(len(v) == 3, "invalid identity")
        return v[0], v[1], v[2].split()

    def delta(before, after=None):
        args = ["diff", "--name-status", "--no-renames", "-z"]
        args += ["--cached", before] if after is None else [before, after]
        raw = git(*args).split(b"\x00")
        insist(raw[-1] == b"" and (len(raw)-1) % 2 == 0, "delta shape")
        rows = {}
        for k, v in zip(raw[0:-1:2], raw[1:-1:2]):
            path = v.decode("utf-8")
            safe(path)
            insist(path not in rows, "duplicate delta path")
            rows[path] = k.decode("ascii")
        return rows

    def object_row(ref, row, staged=False):
        path = row["path"]
        q = root / safe(path)
        insist(row["mode"] in ("100644", "100755") and HEX40.fullmatch(row["blob"]) and
                HEX64.fullmatch(row["sha256"]), "source metadata")
        if staged:
            spec = git("ls-files", "-s", "--", path).decode().split()
            insist(spec[:3] == [row["mode"],row["blob"],"0"], "index row mismatch " + path)
            raw = git("show", ":"+path)
        else:
            spec = git("ls-tree", ref, "--", path).decode().split()
            insist(spec[:3] == [row["mode"],"blob",row["blob"]], "tree row mismatch " + path)
            raw = git("show", ref+":"+path)
        insist(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "Git blob bytes " + path)
        insist(q.is_file() and not q.is_symlink() and q.read_bytes() == raw,
                "disk bytes " + path)
        insist(sha(raw) == row["sha256"], "digest " + path)

    sm = checked_map(a.source_map, SOURCE_MAP_SHA)
    insist(sm["schema"] == "tria-r86-root-test-only-provisional" and
            sm["accepted"] == ACCEPTED and sm["acceptedTree"] == ACCEPTED_TREE and
            sm["canonicalTree"] == CANONICAL_TREE, "source map identity")
    insist(identity(ACCEPTED)[:2] == (ACCEPTED, ACCEPTED_TREE), "accepted identity")
    paths = [r["path"] for r in sm["changes"]]
    insist(len(paths) == len(set(paths)) == 25, "source map inventory")
    if a.mode == "staged":
        insist(git("rev-parse","HEAD").decode().strip() == ACCEPTED, "staged parent")
        insist(git("write-tree").decode().strip() == CANONICAL_TREE, "staged tree")
        changes = delta(ACCEPTED)
        insist(changes == {r["path"]:r["status"] for r in sm["changes"]}, "staged changed paths")
        insist(not git("diff","--name-only","-z"), "unstaged edits")
        for row in sm["changes"]:
            object_row(None, row, staged=True)
    elif a.mode == "canonical":
        insist(a.canonical == "d8573f7b834a13e6554901a1245949b29e8a1321", "canonical pin")
        insist(identity(a.canonical) == (a.canonical,CANONICAL_TREE,[ACCEPTED]), "canonical lineage")
        insist(git("rev-parse","HEAD").decode().strip() == a.canonical, "canonical checkout")
        insist(not git("status","--porcelain","--untracked-files=all"), "dirty canonical checkout")
        changes = delta(ACCEPTED,a.canonical)
        insist(changes == {r["path"]:r["status"] for r in sm["changes"]}, "canonical changed paths")
        for row in sm["changes"]:
            object_row(a.canonical,row)
    else:
        insist(a.canonical == "d8573f7b834a13e6554901a1245949b29e8a1321" and HEX40.fullmatch(a.helper or ""), "identity args")
        insist(HEX64.fullmatch(a.helper_map_sha or ""), "helper manifest sha")
        insist(identity(a.canonical) == (a.canonical,CANONICAL_TREE,[ACCEPTED]), "canonical lineage")
        helper_identity = identity(a.helper)
        insist(helper_identity[0] == a.helper and helper_identity[2] == [a.canonical] and
               git("rev-parse","HEAD").decode().strip() == a.helper, "helper lineage")
        insist(not git("status","--porcelain","--untracked-files=all"), "dirty helper checkout")
        changes = delta(ACCEPTED,a.canonical)
        insist(changes == {r["path"]:r["status"] for r in sm["changes"]}, "canonical changed paths")
        for row in sm["changes"]:
            object_row(a.canonical,row)
        hm = checked_map(a.helper_map,a.helper_map_sha)
        insist(hm["schema"] == "tria-r86-root-helper-files" and hm["canonical"] == a.canonical,
               "helper map identity")
        helper_paths = [r["path"] for r in hm["files"]]
        insist(len(helper_paths) == len(set(helper_paths)) and not set(helper_paths) & CONTROL,
               "helper inventory")
        insist(all(safe(s).parts[0] == "scripts" and len(safe(s).parts) > 2 and
                   safe(s).parts[1].startswith("r86-") for s in helper_paths),
               "non-R86 helper")
        hdelta = delta(a.canonical,a.helper)
        insist(set(hdelta) == set(helper_paths) | CONTROL, "unknown helper changes")
        insist(hdelta[".github/workflows/ci.yml"] == "M" and
               all(v=="A" for k,v in hdelta.items() if k!=".github/workflows/ci.yml"),
               "helper change kinds")
        for row in hm["files"]:
            object_row(a.helper,row)
    print(json.dumps({"mode":a.mode,"accepted":ACCEPTED,"canonicalTree":CANONICAL_TREE,
                      "testPaths":25,"sourceMapSHA":SOURCE_MAP_SHA,"status":"pass"},sort_keys=True))


if __name__ == "__main__":
    main()
