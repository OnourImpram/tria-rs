#!/usr/bin/env python3
"""Exact source-bound ordinary-equivalent Clippy/fmt preflight, no execution/build tests."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HOST = Path(__file__).resolve().parents[2]
SOURCE_COMMIT = "652ade51fff168b08651544123a78c1a5a8982b2"
SOURCE_TREE = "56dc933e35a8ed61476fd13f187f3b229ec2a679"
PARENT = "6c4ca8b91596c63e7fdd111d4c52e3d1835b9aa0"
PARENT_TREE = "890edaa92feff484fac5a7a4ad9e6bb1d468cb0d"
EXPECTED_FIXES = {
    "crates/tria-geometry/src/bvh/r100_frustum_subtree_tests.rs": "038c252150f700077ed963e00677e96eedab05cc309326d493c4336b6dc3b59e",
    "crates/tria-wgpu/src/draw_upload.rs": "5b7267fa5287e7b1387dc734bf4a8ef444045607cb27056626838c26fbfbada0",
}
METADATA = {"BUNDLE.json", "SHA256SUMS"}
MANIFESTS = {
    "core": "Cargo.toml",
    "gpu": "crates/tria-wgpu/Cargo.toml",
    "wasm": "crates/tria-wasm/Cargo.toml",
    "studio": "apps/studio/Cargo.toml",
    "game": "apps/showcase-game/Cargo.toml",
}
WASM = "wasm32-unknown-unknown"
CONTROL_PATHS = {".github/workflows/ci.yml", "scripts/r100-strict-lint/run.py"}


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def exact_source(repo, group, out):
    source = os.environ["SOURCE_COMMIT"]
    host = os.environ["GITHUB_SHA"]
    assert source == SOURCE_COMMIT and re.fullmatch("[0-9a-f]{40}", source)
    assert os.environ["GITHUB_REF"] == "refs/heads/proof/r100-strict-lint-v2"
    assert os.environ["SOURCE_TREE"] == SOURCE_TREE
    assert os.environ["ORIGINAL_CANDIDATE"] == PARENT
    assert os.environ["ORIGINAL_TREE"] == PARENT_TREE
    assert git(HOST,"rev-parse","HEAD").decode().strip() == host
    assert git(HOST,"show","-s","--format=%P","HEAD").decode().split() == [source]
    assert set(git(HOST,"diff","--name-only",source,"HEAD").decode().splitlines()) == CONTROL_PATHS
    assert git(repo,"rev-parse","HEAD").decode().strip() == source
    assert git(repo,"rev-parse","HEAD^{tree}").decode().strip() == SOURCE_TREE
    assert git(repo,"show","-s","--format=%P","HEAD").decode().split() == [PARENT]
    assert git(repo,"rev-parse",PARENT+"^{tree}").decode().strip() == PARENT_TREE
    assert not git(repo,"status","--porcelain","--untracked-files=all").strip()
    actual = set(git(repo,"diff","--name-only",PARENT,source).decode().splitlines())
    assert actual == set(EXPECTED_FIXES) | METADATA, actual
    diff = {}
    for name in sorted(actual):
        raw=(repo/name).read_bytes()
        assert raw==git(repo,"show",source+":"+name)
        if name in EXPECTED_FIXES:
            assert digest(raw)["sha256"]==EXPECTED_FIXES[name]
        orig=git(repo,"show",PARENT+":"+name)
        target=out/"source"/"files"/name
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        diff[name]={"old":{**digest(orig),"gitBlob":git(repo,"rev-parse",PARENT+":"+name).decode().strip()},
                    "source":{**digest(raw),"gitBlob":git(repo,"rev-parse",source+":"+name).decode().strip()}}
    controls={}
    for name in sorted(CONTROL_PATHS):
        raw=(HOST/name).read_bytes()
        assert raw==git(HOST,"show",host+":"+name)
        controls[name]={**digest(raw),"gitBlob":git(HOST,"rev-parse",host+":"+name).decode().strip()}
    result={
      "sourceCommit":source,"sourceTree":SOURCE_TREE,"sourceParents":[PARENT],"originalTree":PARENT_TREE,
      "hostCommit":host,"hostTree":git(HOST,"rev-parse","HEAD^{tree}").decode().strip(),
      "group":group,"sourceChanges":diff,"controlFiles":controls,
      "scope":"strict fmt and native/WASM all-targets/library Clippy only; no tests, runtime, Web generation, or package verification",
      "rustc":subprocess.check_output(["rustc","-Vv"],cwd=repo).decode(),
      "cargo":subprocess.check_output(["cargo","-V"],cwd=repo).decode(),
      "rustfmt":subprocess.check_output(["rustfmt","-V"],cwd=repo).decode(),
      "clippy":subprocess.check_output(["cargo","clippy","-V"],cwd=repo).decode(),
    }
    dump(out/"source"/"manifest.json",result)
    print("R100_STRICT_LINT_SOURCE",json.dumps(result,sort_keys=True),flush=True)


def commands(group):
    manifest=["--manifest-path",MANIFESTS[group]]
    common=manifest+["--locked","--workspace","--all-features"]
    rows=[
      ("format",["cargo","fmt",*manifest,"--all","--","--check"]),
      ("native-clippy",["cargo","clippy",*common,"--all-targets","--keep-going","--","-D","warnings"]),
      ("wasm-clippy",["cargo","clippy",*common,"--lib","--target",WASM,"--keep-going","--","-D","warnings"]),
    ]
    if group=="gpu":
        rows.append(("gpu-webgl-wasm",["cargo","clippy",*manifest,"--locked","--features","webgl","--lib","--target",WASM,"--keep-going","--","-D","warnings"]))
    return rows


def diagnostic_summary(stdout, stderr):
    # Raw output is authority. This summary only extracts convenience
    # locations and messages; never uses their absence to infer success.
    text=(stdout+b"\n"+stderr).decode(errors="replace")
    rows=[]
    current=None
    for line in text.splitlines():
        match=re.match(r"^(error(?:\[[^\]]+\])?|warning(?:\[[^\]]+\])?): (.*)$",line)
        if match:
            current={"level":match[1],"message":match[2],"location":None,"lint":None}
            rows.append(current)
        elif current is not None:
            m=re.match(r"^\s*-->\s+(.+:\d+:\d+)\s*$",line)
            if m and current["location"] is None:current["location"]=m[1]
            m=re.search(r"clippy::([a-z0-9_]+)",line)
            if m:current["lint"]=m[1]
    return {"diagnostics":rows,
            "formatDiffs":[line for line in text.splitlines() if line.startswith("Diff in ")]}


def capture(repo,out,name,argv):
    env={**os.environ,"CARGO_TERM_COLOR":"never"}
    print("R100_STRICT_LINT_COMMAND",name,json.dumps(argv),flush=True)
    try:
        proc=subprocess.run(argv,cwd=repo,env=env,capture_output=True)
        rc,stdout,stderr=proc.returncode,proc.stdout,proc.stderr
        spawned=True
    except OSError as exc:
        rc,stdout,stderr=127,b"",str(exc).encode()
        spawned=False
    (out/(name+".stdout")).write_bytes(stdout)
    (out/(name+".stderr")).write_bytes(stderr)
    (out/(name+".exit")).write_text(str(rc)+"\n")
    dump(out/(name+".command.json"),{"argv":argv,"CARGO_TERM_COLOR":"never","spawned":spawned})
    result={"name":name,"exit":rc,"spawned":spawned,"stdout":digest(stdout),"stderr":digest(stderr),
            **diagnostic_summary(stdout,stderr)}
    dump(out/(name+".summary.json"),result)
    print(stdout.decode(errors="replace"),end="",flush=True)
    print(stderr.decode(errors="replace"),end="",flush=True)
    print("R100_STRICT_LINT_EXIT",name,rc,flush=True)
    return result


def main():
    if len(sys.argv)!=4:raise SystemExit("usage: run.py SOURCE GROUP FRESH_EVIDENCE_DIR")
    repo=Path(sys.argv[1]).resolve();group=sys.argv[2];out=Path(sys.argv[3]).resolve()
    assert group in MANIFESTS
    out.mkdir(parents=True,exist_ok=False)
    results=[]
    try:
        exact_source(repo,group,out)
        for name,argv in commands(group):
            # Nonfail-fast: every exact command is attempted even when a
            # preceding formatting or Clippy command reports failure.
            results.append(capture(repo,out,name,argv))
        assert not git(repo,"status","--porcelain","--untracked-files=no").strip()
        summary={"group":group,"attempted":len(results),"expected":len(commands(group)),
                 "rows":results,"success":len(results)==len(commands(group)) and all(r["spawned"] and r["exit"]==0 for r in results)}
        dump(out/"summary.json",summary)
        print("R100_STRICT_LINT_SUMMARY",json.dumps(summary,sort_keys=True),flush=True)
        return 0 if summary["success"] else 1
    except Exception as exc:
        dump(out/"integrity-error.json",{"type":type(exc).__name__,"message":str(exc),"attempted":len(results)})
        raise
    finally:
        (out/"SHA256SUMS").write_text("".join(
            f"{digest(p.read_bytes())['sha256']}  ./{p.relative_to(out).as_posix()}\n"
            for p in sorted(out.rglob("*")) if p.is_file() and p.name!="SHA256SUMS"
        ))


if __name__=="__main__":
    raise SystemExit(main())
