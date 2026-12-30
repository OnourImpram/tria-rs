#!/usr/bin/env python3
"""Bind the complete asset lane source and original proof artifacts, including failures."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

BASE = "cbb08792f5fd235deb08765d616d39da9b6d7da5"
BASE_TREE = "17cec5b0d434d328a4d15879d3483603a9ee7715"
LANE_TREE = "6bd88d95fe98519ca67bb9343688c332b14cdb45"
FILES = {
    "crates/tria/src/export.rs", "crates/tria/tests/r100_unlit_glb.rs",
    "crates/tria/tests/r100_unlit_glb_corrected.rs", "docs/ASSETS.md",
    "packages/tria-web/README.md", "packages/tria-web/test/r100-unlit-glb.test.mjs",
    "scripts/r100-unlit-glb/run-corrected-native.sh",
    "scripts/r100-unlit-glb/verify-native-corrected.py",
}
OLD = {
    "run": 52834001309, "job": 163550644597, "artifact": 18274199250,
    "bytes": 124399,
    "sha256": "b1623774cfbe6d6466473c2f38d017c7f23e988098f369a3f19bcd7410d834f6",
}


def main():
    lane, evidence, original = map(lambda x: Path(x).resolve(), sys.argv[1:4])
    runner_exit = int(sys.argv[4])
    evidence.mkdir(exist_ok=True, parents=True)

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=lane)

    def record(raw):
        return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    assert git("rev-parse", BASE + "^{tree}").decode().strip() == BASE_TREE
    assert git("rev-parse", "HEAD^{tree}").decode().strip() == LANE_TREE
    assert git("show", "-s", "--format=%P", "HEAD").decode().split() == [BASE]
    assert set(git("diff", "--name-only", BASE, "HEAD").decode().splitlines()) == FILES
    assert record(original.read_bytes()) == {k: OLD[k] for k in ("bytes", "sha256")}
    files = {}
    for name in sorted(FILES):
        path = lane / name
        raw = path.read_bytes()
        assert raw == git("show", "HEAD:" + name)
        dest = evidence / "source" / "files" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        files[name] = {**record(raw), "gitBlob": git("rev-parse", "HEAD:" + name).decode().strip()}
    assert not git("status", "--porcelain", "--untracked-files=no").strip()
    manifest = {
        "scope": "native GLB only; frozen V2 default/no-assets tests and temporary observer",
        "base": BASE, "baseTree": BASE_TREE,
        "laneCommit": git("rev-parse", "HEAD").decode().strip(),
        "laneTree": LANE_TREE, "parents": [BASE],
        "oldArtifact": OLD, "actualRunnerExit": runner_exit, "files": files,
    }
    (evidence / "source" / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2)+"\n")
    (evidence / "SHA256SUMS").write_text("".join(
        f"{record(p.read_bytes())['sha256']}  ./{p.relative_to(evidence).as_posix()}\n"
        for p in sorted(evidence.rglob("*"))
        if p.is_file() and p.name != "SHA256SUMS"
    ))
    print("R100_ASSETS_NATIVE_SOURCE", json.dumps(manifest, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
