#!/usr/bin/env python3
"""Guarded test-first probe for failed --write-checkout destination admission.

Only a synthetic, isolated Git checkout and sibling sentinel under a fresh
TemporaryDirectory are touched. No real checkout metadata, package output,
network, external path, or source mutation is involved. The oracle computes
metadata independently and observes actual child process exits and bytes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

BASELINE = "f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9"
BASELINE_VERIFIER = "6a86f13572650d21f41ee4371977f5dc269f427aa029f9469a51f7962792fd13"
META, MANIFEST = "BUNDLE.json", "SHA256SUMS"
GOOD = b"Matched all 4 SHA-256 digests and bundle counters\n"
STALE = {META: b"R41 stale bundle metadata\n", MANIFEST: b"R41 stale checksum metadata\n"}
SENTINEL = b"Independent self-authored R41 sibling sentinel: unchanged on refusal.\n"
DIR_SENTINEL = b"Independent self-authored R41 directory child sentinel.\n"
SRC = {"src/lib.rs": b"pub fn r41_fixture() -> u32 {\n    41\n}\n",
       "notes.txt": b"Release metadata fixture.\n"}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def regular(data):
    return {"kind": "regular", "bytes": len(data), "sha256": sha(data)}

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def oracle(source):
    # Deliberately not imported from verify_bundle.py.
    require(set(source) == {"scripts/verify_bundle.py", *SRC}, "exact fixture source paths")
    rust = [data for name, data in source.items() if name.endswith(".rs")]
    counters = {"project_files": len(source), "project_bytes": sum(map(len, source.values())),
                "rust_files": len(rust), "rust_lines": sum(len(data.splitlines()) for data in rust),
                "rust_bytes": sum(map(len, rust)), "vendor_files": 0, "vendor_bytes": 0}
    meta = (json.dumps(counters, indent=2) + "\n").encode()
    all_bytes = {**source, META: meta}
    sums = "".join(f"{sha(all_bytes[name])}  {name}\n" for name in sorted(all_bytes)).encode()
    return {META: meta, MANIFEST: sums}, counters

def git_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               PYTHONDONTWRITEBYTECODE="1")
    return env

def git(root, *args):
    r = subprocess.run(["git", "-C", str(root), *args], env=git_env(), capture_output=True, check=True)
    require(r.stderr == b"", "unexpected Git setup stderr")
    return r.stdout

def index(root):
    b = git(root, "ls-files", "--stage", "-z")
    names = {row.split(b"\t", 1)[1].decode() for row in b.rstrip(b"\0").split(b"\0")}
    require(names == {META, MANIFEST, "scripts/verify_bundle.py", *SRC}, "exact tracked fixture inventory")
    return sha(b)

def snapshot(case):
    result = {}
    for folder, dirs, files in os.walk(case, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in sorted(dirs + files):
            p = Path(folder) / name
            key = p.relative_to(case).as_posix()
            mode = p.lstat().st_mode
            if stat.S_ISLNK(mode):
                result[key] = {"kind": "symlink", "target": os.readlink(p)}
            elif stat.S_ISDIR(mode):
                result[key] = {"kind": "directory"}
            elif stat.S_ISREG(mode):
                result[key] = regular(p.read_bytes())
            else:
                raise ValueError("unexpected fixture path kind: " + key)
    require("checkout" in result and "sentinel.txt" in result, "complete fixture snapshot")
    return result

def changed(before, after):
    return sorted(key for key in set(before) | set(after) if before.get(key) != after.get(key))

def invoke(case, verb, evidence, label):
    repo = case / "checkout"
    before = snapshot(case)
    index_before = index(repo)
    r = subprocess.run([sys.executable, "-B", "scripts/verify_bundle.py", verb],
                       cwd=repo, env=git_env(), capture_output=True, check=False)
    after = snapshot(case)
    index_after = index(repo)
    require(index_before == index_after, label + ": fixture Git index changed")
    for n, raw in (("stdout", r.stdout), ("stderr", r.stderr)):
        (evidence / (label + "." + n + ".log")).write_bytes(raw)
    (evidence / (label + ".exit")).write_text(str(r.returncode) + "\n")
    record = {"verb": verb, "exit": r.returncode,
              "stdoutSha256": sha(r.stdout), "stderrSha256": sha(r.stderr),
              "stdoutBytes": len(r.stdout), "stderrBytes": len(r.stderr),
              "indexSha256": index_before, "before": before, "after": after,
              "changedPaths": changed(before, after)}
    (evidence / (label + ".state.json")).write_text(json.dumps(record, indent=2) + "\n")
    return record, r.stdout, r.stderr

def create_fixture(case, source, kind):
    repo = case / "checkout"
    repo.mkdir(parents=True)
    (case / "sentinel.txt").write_bytes(SENTINEL)
    for n, b in {**source, **STALE}.items():
        f = repo / n
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)
    git(repo, "-c", "init.defaultBranch=fixture", "init", "--quiet")
    git(repo, "config", "core.autocrlf", "false")
    git(repo, "add", "--", META, MANIFEST, "scripts/verify_bundle.py", *SRC)
    index(repo)
    if kind == "missing":
        (repo / META).unlink()
        (repo / MANIFEST).unlink()
    elif kind in ("bundle-link", "checksum-link"):
        target = META if kind == "bundle-link" else MANIFEST
        p = repo / target
        p.unlink()
        p.symlink_to("../sentinel.txt")
        require(p.is_symlink() and p.resolve() == case / "sentinel.txt"
                and os.readlink(p) == "../sentinel.txt", "actual sibling symlink control")
    elif kind == "checksum-directory":
        p = repo / MANIFEST
        p.unlink()
        p.mkdir()
        (p / "child.txt").write_bytes(DIR_SENTINEL)
    else:
        require(kind == "regular-stale", "known fixture kind")
    return repo

def positive(case, kind, source, expected, evidence):
    create_fixture(case, source, kind)
    write, stdout, stderr = invoke(case, "--write-checkout", evidence, kind + "-write")
    require(write["exit"] == 0 and stdout == GOOD and stderr == b"", kind + ": exact successful regeneration")
    after = dict(write["before"])
    for n, raw in expected.items():
        after["checkout/" + n] = regular(raw)
    require(write["after"] == after, kind + ": exact independent metadata and unchanged other paths")
    checked, stdout, stderr = invoke(case, "--checkout", evidence, kind + "-verify")
    require(checked["exit"] == 0 and stdout == GOOD and stderr == b""
            and checked["before"] == checked["after"] == after, kind + ": regular verify no-write")
    return {"case": kind, "outcome": "positive_pass", "writeExit": 0, "verifyExit": 0,
            "changedPaths": write["changedPaths"], "exactIndependentMetadata": True,
            "indexUnchanged": True}

def invalid(case, kind, source, expected, evidence):
    repo = create_fixture(case, source, kind)
    invalid_name = META if kind == "bundle-link" else MANIFEST
    control, out, err = invoke(case, "--checkout", evidence, kind + "-verify-control")
    known_control = (b"Malformed SHA256SUMS line\n" if kind == "bundle-link"
                     else b"Missing or non-regular file: SHA256SUMS\n")
    require(control["exit"] == 1 and out == b"" and err == known_control
            and control["before"] == control["after"], kind + ": exact existing read-only rejection")
    trial, out, err = invoke(case, "--write-checkout", evidence, kind + "-write")
    require(trial["before"] == control["after"] and trial["exit"] == 1 and out == b"",
            kind + ": exact write refusal exit and unchanged admission prestate")
    old_after = dict(trial["before"])
    if kind == "bundle-link":
        old_after["sentinel.txt"] = regular(expected[META])
        old_after["checkout/" + MANIFEST] = regular(expected[MANIFEST])
        old_error = b"Missing or non-regular file: BUNDLE.json\n"
    elif kind == "checksum-link":
        old_after["sentinel.txt"] = regular(expected[MANIFEST])
        old_after["checkout/" + META] = regular(expected[META])
        old_error = b"Missing or non-regular file: SHA256SUMS\n"
    else:
        old_after["checkout/" + META] = regular(expected[META])
        old_error = f"[Errno 21] Is a directory: {str(repo / MANIFEST)!r}\n".encode()
        require(trial["before"]["checkout/" + MANIFEST + "/child.txt"] == regular(DIR_SENTINEL),
                "self-authored directory child before")
    corrected_error = f"Invalid checkout metadata destination: {invalid_name}\n".encode()
    if trial["after"] == old_after and err == old_error:
        outcome = "write_before_refusal"
    elif trial["after"] == trial["before"] and err == corrected_error:
        outcome = "refused_before_writes"
    else:
        raise ValueError(kind + ": wrong error or effects (not the guarded target)")
    return {"case": kind, "outcome": outcome, "verifyControlExit": 1, "writeExit": 1,
            "invalidDestination": invalid_name, "changedPaths": trial["changedPaths"],
            "beforeSentinel": trial["before"]["sentinel.txt"],
            "afterSentinel": trial["after"]["sentinel.txt"],
            "readOnlyControlUnchanged": True, "indexUnchanged": True}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verifier", type=Path, help="Exact immutable verify_bundle.py, copied into the synthetic checkout")
    parser.add_argument("evidence", type=Path, help="New evidence directory, not inside a synthetic checkout")
    parser.add_argument("--verifier-sha256", default=BASELINE_VERIFIER,
                        help="Exact explicitly reviewed verifier bytes (default: accepted R40 baseline)")
    ns = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{64}", ns.verifier_sha256) is not None, "exact verifier SHA required")
    verifier = ns.verifier.read_bytes()
    require(sha(verifier) == ns.verifier_sha256, "verifier bytes do not match pin")
    evidence = ns.evidence.resolve()
    evidence.mkdir()
    source = {**SRC, "scripts/verify_bundle.py": verifier}
    expected, counters = oracle(source)
    result = {"scope": "actual isolated synthetic checkout CLI, no external sentinel or candidate mutation",
              "baseline": BASELINE, "verifierSha256": sha(verifier),
              "positiveControls": [], "targetCases": [],
              "expectedMetadata": {name: regular(data) for name, data in expected.items()},
              "expectedCounters": counters, "classification": "inconclusive", "classificationVerified": False}
    rc = 2
    try:
        with tempfile.TemporaryDirectory(prefix="tria-r41-checkout-metadata-") as td:
            scratch = Path(td).resolve()
            for kind in ("regular-stale", "missing"):
                result["positiveControls"].append(positive(scratch / kind, kind, source, expected, evidence))
                print("R41_CHECKOUT_METADATA_CONTROL", kind, "positive_pass")
            for kind in ("bundle-link", "checksum-link", "checksum-directory"):
                x = invalid(scratch / kind, kind, source, expected, evidence)
                result["targetCases"].append(x)
                print("R41_CHECKOUT_METADATA_TARGET", kind, x["outcome"])
        outcomes = [c["outcome"] for c in result["targetCases"]]
        require(len(result["positiveControls"]) == 2 and len(outcomes) == 3, "five actual guarded cases")
        if outcomes == ["write_before_refusal"] * 3:
            result.update(classification="confirmed_guarded_red", classificationVerified=True,
                          targetPass=False, healthyControls=5, targetCasesCount=3)
            rc = 1
        elif outcomes == ["refused_before_writes"] * 3:
            result.update(classification="no_gap_observed", classificationVerified=True,
                          targetPass=True, healthyControls=5, targetCasesCount=3)
            rc = 0
        else:
            raise ValueError("mixed guarded results")
    except Exception as error:
        result["error"] = type(error).__name__ + ": " + str(error)
    finally:
        result["exit"] = rc
        (evidence / "receipt.json").write_text(json.dumps(result, indent=2) + "\n")
        print("R41_CHECKOUT_METADATA_SUMMARY", result["classification"],
              "healthy_controls=" + str(result.get("healthyControls", 0)),
              "target_cases=" + str(len(result["targetCases"])), "exit=" + str(rc))
    return rc

if __name__ == "__main__":
    sys.exit(main())
