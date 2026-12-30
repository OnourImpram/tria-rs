#!/usr/bin/env python3
"""One observed ordinary R99 fresh Web binding; no full SDK/installed tests or remote mutation."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve()
HELPERS = {".github/workflows/ci.yml", "scripts/r99-ordinary-web-refresh.py"}
PACKAGE = "packages/tria-web/"
SHARED = "crates/tria/tests/support/r99_static_branch_glb.rs"
RELOCATED = "crates/tria-wasm/tests/support/r99_static_branch_glb.rs"
RUST = ("rustc 1.101.0 (4fe83d837 2026-12-22)\nbinary: rustc\n"
        "commit-hash: 4fe83d837d4fb63f0c49e9bf5c74ea07cb8ced25\n"
        "commit-date: 2026-12-22\nhost: x86_64-unknown-linux-gnu\n"
        "release: 1.101.0\nLLVM version: 23.1.8")
CARGO = "cargo 1.101.0 (6b5fa4792 2026-12-16)"
BINDGEN = "wasm-bindgen 0.2.105"
PYTHON = "3.12.16"
from artifact_inputs import (WEB_REBUILD_FILES, WEB_OUTPUT_NAMES, WEB_REPORT,
                             WEB_STAMP, WEB_CONTRACT, file_sha, input_snapshot)
from package import project
from web_sources import verify_current

FILES = set(WEB_REBUILD_FILES)  # 8 modules + 2 binding files + 3 notice/license files.
STAGES = {
    "rustc": ["rustc", "-Vv"],
    "cargo": ["cargo", "-V"],
    "bindgen": ["wasm-bindgen", "--version"],
    "targets": ["rustup", "target", "list", "--installed"],
    "crate-preflight": ["python3", "-B", "scripts/crate_bundle.py", "--preflight"],
    "cargo-fetch": ["cargo", "fetch", "--locked", "--manifest-path", "crates/tria-wasm/Cargo.toml"],
    "build": ["python3", "-B", "scripts/web_sources.py", "--build"],
    "verify": ["python3", "-B", "scripts/web_sources.py"],
    "notices": ["python3", "-B", "scripts/notices.py", "--web", "--check"],
}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def metadata(b):
    return dict(bytes=len(b), sha256=sha(b))

def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")

def load(path):
    return json.loads(path.read_bytes())

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)

def files_under(root):
    root = root.resolve()
    out = {}
    for p in root.rglob("*"):
        need(not p.is_symlink() and p.resolve() == p, "unsafe evidence path")
        if p.is_dir():
            continue
        need(p.is_file(), "nonregular evidence path")
        out[p.relative_to(root).as_posix()] = metadata(p.read_bytes())
    return out

def raw_status():
    # Staged changes are forbidden. Only generated tracked files may change
    # after the build; untracked nonignored files would invalidate the proof.
    need(not git("diff", "--cached", "--name-only", "-z"), "unexpected staged change")
    need(not git("ls-files", "--others", "--exclude-standard", "-z"), "unexpected untracked source")
    paths = set(filter(None, git("diff", "--name-only", "-z", "HEAD", "--").decode().split("\0")))
    return sorted(paths)

def identity(commit, tree, cleaning):
    need(re.fullmatch(r"[0-9a-f]{40}", commit) and re.fullmatch(r"[0-9a-f]{40}", tree), "bad source pins")
    helper = git("rev-parse", "HEAD").decode().strip()
    helper_tree = git("rev-parse", "HEAD^{tree}").decode().strip()
    need(git("rev-list", "--parents", "-n", "1", helper).decode().split() == [helper, commit],
         "helper must have sole exact ordinary parent")
    need(git("rev-parse", commit + "^{tree}").decode().strip() == tree, "wrong ordinary parent tree")
    changed = set(filter(None, git("diff", "--name-only", "-z", commit, helper).decode().split("\0")))
    need(changed == HELPERS, "helper overlays must be exactly CI/checker, no product edits")
    changed_now = raw_status()
    need(set(changed_now) <= (set() if cleaning else FILES), "non-generated actual source changes")
    names = {n for n, _ in project(ROOT)}
    snapshot = input_snapshot(ROOT, names, "web")
    need("scripts/package.py" in snapshot["files"] and SHARED in snapshot["files"] and
         not HELPERS.intersection(snapshot["files"]), "ordinary package/shared include binding absent or helper leaks")
    for name, digest in snapshot["files"].items():
        need(sha(git("show", commit + ":" + name)) == digest, "input not exact ordinary parent: " + name)
    # Docs and package policy are not touched by the overlay. If a doc is a
    # compile-time include it is also in the bound source-input map above.
    docs = ("README.md", "CHANGELOG.md", "docs/THREEJS_REFERENCE.md",
            "docs/CPU_LOCAL_LIGHT_LISTS.md", "docs/STUDIO_LOCAL_TEXTURED_GLTF.md",
            "docs/LOCAL_CLOSEST_SURFACE_POINT.md", "docs/EXTERNAL_ASSET_WORKFLOW.md",
            "packages/tria-web/README.md", "scripts/package.py", SHARED)
    doc_hashes = {}
    for name in docs:
        digest = file_sha(ROOT / name)
        need(digest == sha(git("show", commit + ":" + name)), "ordinary doc/policy mismatch: " + name)
        doc_hashes[name] = digest
    need(b'"crates/tria/tests/support/r99_static_branch_glb.rs": "tests/support/r99_static_branch_glb.rs"'
         in (ROOT / "scripts/package.py").read_bytes(), "R99 shared fixture allowlist not present")
    need(len(FILES) == 13 and len(WEB_OUTPUT_NAMES) == 11, "unexpected output contract inventory")
    return dict(ordinaryCommit=commit, ordinaryTree=tree, helperCommit=helper, helperTree=helper_tree,
                helperOnlyPaths=sorted(HELPERS), inputs=snapshot, ordinaryDocumentationAndPolicy=doc_hashes)

def capture(out, stage):
    cmd = STAGES[stage]
    done = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    (out / (stage + ".stdout")).write_bytes(done.stdout)
    (out / (stage + ".stderr")).write_bytes(done.stderr)
    (out / (stage + ".exit")).write_text(str(done.returncode) + "\n")
    dump(out / (stage + ".command.json"), dict(argv=cmd, cwd=str(ROOT), exit=done.returncode))
    print(stage, "exit", done.returncode, flush=True)
    for stream in (done.stdout, done.stderr):
        if stream:
            print(stream.decode("utf-8", errors="replace"), flush=True)
    need(done.returncode == 0, stage + " failed")

def raw_witness(out, stage):
    cmd = load(out / (stage + ".command.json"))
    need(cmd == dict(argv=STAGES[stage], cwd=str(ROOT), exit=0), "invalid command receipt: " + stage)
    need((out / (stage + ".exit")).read_bytes() == b"0\n", "invalid process exit: " + stage)
    (out / (stage + ".stderr")).read_bytes()
    return (out / (stage + ".stdout")).read_bytes()

def tools_witness(out):
    for name, wanted in (("rustc", RUST), ("cargo", CARGO), ("bindgen", BINDGEN)):
        need(raw_witness(out, name).decode().strip() == wanted, "wrong actual " + name)
    need(sys.version.split()[0] == PYTHON and "wasm32-unknown-unknown" in raw_witness(out, "targets").decode().splitlines(),
         "wrong Python or missing WASM target")
    return {"rustc": RUST, "cargo": CARGO, "wasm-bindgen": BINDGEN, "python": PYTHON}

def preflight_witness(out):
    report = json.loads(raw_witness(out, "crate-preflight"))
    need(report["shared_destinations"].get(RELOCATED) == SHARED and report["external_literal_includes"] >= 1,
         "approved R99 shared include not actually recognized by preflight")
    return report

def result(out, before, after):
    need(before == after, "ordinary sources or inputs moved during build")
    tools = tools_witness(out)
    preflight = preflight_witness(out)
    raw_witness(out, "cargo-fetch")
    built = raw_witness(out, "build")
    verified = raw_witness(out, "verify")
    notified = raw_witness(out, "notices")
    # A fresh build calls the existing producer once. Its result and a separate
    # strict check must both identify the bound input/output counts.
    line = f"Bound {len(before['inputs']['files'])} source files and {len(WEB_OUTPUT_NAMES)} generated files".encode()
    for text in (built, verified):
        need(b"Fresh Web binding matches current sources and both module output inventories." in text and line in text,
             "producer or strict binding check absent")
    need(b"packages/tria-web/THIRD_PARTY.txt matches" in notified, "offline notice check absent")
    names = {n for n, _ in project(ROOT)}
    binding = verify_current(ROOT, names, require_tracked=True)
    need(binding["mode"] == "fresh_build" and binding["tools"] == tools and binding["options"]["contract"] == WEB_CONTRACT and
         binding["inputs"] == before["inputs"], "binding provenance mismatch")
    need(set(binding["outputs"]) == WEB_OUTPUT_NAMES, "binding output map mismatch")
    outmap = {}
    for n in sorted(FILES):
        original = (ROOT / n).read_bytes()
        delivered = (out / "files" / n).read_bytes()
        need(original == delivered, "delivered file differs from actual build: " + n)
        outmap[n] = metadata(delivered)
        if n in WEB_OUTPUT_NAMES:
            need(binding["outputs"][n] == sha(delivered), "binding digest mismatch: " + n)
        if n.endswith(".wasm"):
            need(delivered[:8] == b"\x00asm\x01\x00\x00\x00" and len(delivered) > 1024, "invalid WASM: " + n)
        if n.endswith(".js") or n.endswith(".d.ts"):
            if not n.endswith("_bg.wasm.d.ts"):
                need(b"node_hierarchy_snapshot" in delivered and b"export_scene_glb_branch" in delivered,
                     "missing R99 ABI declaration/glue: " + n)
    need(set(files_under(out / "files")) == FILES, "unexpected archived generated file")
    changed = raw_status()
    need(WEB_REPORT in changed and WEB_STAMP in changed, "ordinary binding and stamp were not refreshed")
    need(set(changed) <= FILES, "unexpected modified files")
    return dict(schema="tria-r99-ordinary-web-refresh-v1", allExact=True, identity=before, tools=tools,
                ownBuildCount=1, fullSdkTestsRun=False, installedPackageTestsRun=False,
                cratePreflight=preflight, generatedOutputCount=len(FILES), generatedOutputs=outmap,
                trackedChanged=changed, bindingDigest=outmap[WEB_REPORT], stampDigest=outmap[WEB_STAMP])

def observe(commit, tree, out):
    out.mkdir(parents=True, exist_ok=True)
    need({p.name for p in out.iterdir()} == {"setup.log", "setup.exit"} and
         (out / "setup.exit").read_bytes() == b"0\n", "missing successful exact setup receipt")
    before = identity(commit, tree, True)
    dump(out / "source-before.json", before)
    for stage in ("rustc", "cargo", "bindgen", "targets"):
        capture(out, stage)
    tools_witness(out)
    capture(out, "crate-preflight")
    preflight_witness(out)
    capture(out, "cargo-fetch")
    # One fresh compile/producer invocation only; no SDK/test/pack reruns.
    capture(out, "build")
    capture(out, "verify")
    capture(out, "notices")
    after = identity(commit, tree, False)
    dump(out / "source-after.json", after)
    for n in sorted(FILES):
        p = out / "files" / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((ROOT / n).read_bytes())
    value = result(out, before, after)
    dump(out / "result.json", value)
    print("Bound", len(FILES), "actual delivered generated files; no new SDK or installed tests")

def seal(commit, tree, out):
    out.mkdir(parents=True, exist_ok=True)
    need(not (out / "manifest.json").exists(), "existing manifest")
    dump(out / "manifest.json", dict(schema="tria-r99-ordinary-web-refresh-archive-v1",
         ordinaryCommit=commit, ordinaryTree=tree, files=files_under(out)))
    print("Sealed actual or partial evidence")

def hard(commit, tree, out):
    manifest = load(out / "manifest.json")
    actual = files_under(out)
    del actual["manifest.json"]
    need(manifest == dict(schema="tria-r99-ordinary-web-refresh-archive-v1",
         ordinaryCommit=commit, ordinaryTree=tree, files=actual), "archive manifest mismatch")
    fixed = {"setup.log", "setup.exit", "source-before.json", "source-after.json", "result.json"}
    allowed = fixed | {"files/" + n for n in FILES} | {stage + suffix for stage in STAGES
        for suffix in (".command.json", ".stdout", ".stderr", ".exit")}
    need(set(actual) == allowed and (out / "setup.exit").read_bytes() == b"0\n", "unexpected or missing raw evidence member")
    now = identity(commit, tree, False)
    before = load(out / "source-before.json")
    after = load(out / "source-after.json")
    need(now == before == after, "actual source identity differs")
    r = result(out, before, after)
    need(r == load(out / "result.json"), "fresh result differs in independent recomputation")
    print(json.dumps(dict(allExact=True, files=len(actual) + 1, buildCount=1,
        ordinaryCommit=commit, ordinaryTree=tree, generatedFiles=len(FILES),
        bindingDigest=r["bindingDigest"], stampDigest=r["stampDigest"]), sort_keys=True))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("pre", "observe", "seal", "hard"))
    p.add_argument("--source-commit", required=True)
    p.add_argument("--source-tree", required=True)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.mode == "pre":
        print(json.dumps(identity(a.source_commit, a.source_tree, True), sort_keys=True))
        return
    need(a.out is not None and not a.out.resolve().is_relative_to(ROOT), "evidence path must be outside source")
    globals()[a.mode](a.source_commit, a.source_tree, a.out.resolve())

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, KeyError, TypeError) as error:
        sys.exit(str(error))
