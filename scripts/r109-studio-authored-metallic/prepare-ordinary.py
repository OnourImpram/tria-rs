#!/usr/bin/env python3
"""Bind the existing same-job ordinary Pages build to the exact current source."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

H = lambda b: hashlib.sha256(b).hexdigest()
M = lambda b: {"bytes": len(b), "sha256": H(b)}
PINS = {
    "browser.cjs": "da598f59e1a722963b185dafc72291d4cd30dc934b4aed802e728410ed77e84e",
    "verify.py": "b4b984e910114ade8097bc2dd2cc52f086a5b6ff64084a66b1b713d50be4761d",
    "fixture.py": "8fd1c715a97b59a2035c7a13c839503f5d25282fce5cfb12f1b148811b53c3b2",
    "static.glb": "a7c1eb9f7b8c057a547c16237f1096f7252a42b7f63844d56e186a0920d53fda",
    "animated.glb": "be31e56f3c604f24e6a22ca73be61b5393c1cb8676c4b7aaf2b9f56560c559d6",
}

def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve() == p, p
    return p.read_bytes()

def main():
    root, pages, binding = map(lambda x: Path(x).resolve(), sys.argv[1:])
    git = lambda *a: subprocess.check_output(["git", "-C", str(root), *a])
    commit, tree = git("rev-parse", "HEAD", "HEAD^{tree}").decode().splitlines()
    runner = {"run": int(os.environ["GITHUB_RUN_ID"]), "attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]), "job": os.environ["GITHUB_JOB"]}
    assert commit == os.environ["GITHUB_SHA"] and runner["job"] == "build" and runner["run"] > 0 and runner["attempt"] > 0
    assert not git("status", "--porcelain", "--untracked-files=no")
    folder = Path(__file__).resolve().parent
    assert folder == root / "scripts/r109-studio-authored-metallic"
    exact = {}
    inputs = [folder / f for f in (*PINS, "prepare-ordinary.py", "run-ordinary.sh")]
    inputs += [root / f for f in ("apps/studio/index.html", "apps/studio/src/lib.rs", "apps/studio/src/browser.rs", "apps/studio/src/r109_authored_metallic_tests.rs")]
    for p in inputs:
        n = p.relative_to(root).as_posix()
        raw = read(p)
        assert raw == git("show", "HEAD:" + n), n
        if p.parent == folder and p.name in PINS:
            assert H(raw) == PINS[p.name], n
        exact[n] = M(raw)
    sys.path.insert(0, str(root / "scripts"))
    from artifact_inputs import input_snapshot, verify_binding
    from package import project, validate_studio, STUDIO
    from build_pages import collect_pages_static, validate_landing, verify_output
    names = {n for n, _ in project(root)}
    assert names == set(git("ls-files", "-z").decode().rstrip("\0").split("\0")) - {"BUNDLE.json", "SHA256SUMS"}
    static = collect_pages_static(root, names)
    expected = validate_landing(static)
    verify_output(static, pages, expected)
    raw = read(binding)
    record = json.loads(raw)
    html = pages / "studio/index.html"
    verify_binding(root, names, "studio", record, {STUDIO: html})
    assert record["mode"] == "fresh_build" and record["embedded_wasm_sha256"] == validate_studio(html)
    assert record["inputs"] == input_snapshot(root, names, "studio")
    for n, h in record["inputs"]["files"].items():
        b = read(root / n)
        assert H(b) == h and b == git("show", "HEAD:" + n), n
    files = {n: M(read(pages / n)) for n in sorted(expected)}
    assert files[".nojekyll"] == M(b"")
    print(json.dumps({"schema": "tria-r109-studio-metallic-ordinary-v1", "source": {"commit": commit, "tree": tree}, "runner": runner, "compileOrigin": runner, "inputCount": len(record["inputs"]["files"]), "inputSHA256": record["inputs"]["sha256"], "binding": M(raw), "studio": M(read(html)), "embeddedWasmSHA256": record["embedded_wasm_sha256"], "pagesFiles": files, "sourcePins": exact, "reusedCurrentPagesBuild": True}, sort_keys=True, indent=2))

if __name__ == "__main__":
    main()
