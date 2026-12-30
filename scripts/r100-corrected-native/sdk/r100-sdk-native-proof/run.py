#!/usr/bin/env python3
"""Isolated corrected SDK native source/registry test proof; no Web build."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE = "cbb08792f5fd235deb08765d616d39da9b6d7da5"
BASE_TREE = "17cec5b0d434d328a4d15879d3483603a9ee7715"
PATCH = "03bf8b13965c4294fc6a38fac21e6a2f0885770546b171719cec94d782904f65"
SCRIPT = "scripts/r100-sdk-native-proof/run.py"
PRODUCT = {'crates/tria-wasm/src/engine_tests.rs': {'sha256': 'cc85235248f8e57e14ced8a2fb0038d7cdcfa6bdbbbec449503d5c7d76c108df', 'bytes': 146565}, 'crates/tria-wasm/src/lights.rs': {'sha256': 'a0560a04529a87df446a53c1a9c37e9a02bcbe93466ba0a91f06c2e91605dc8e', 'bytes': 30901}, 'packages/tria-web/README.md': {'sha256': '634488840f3cdcc736bfcc11181f2fb148d67cedfab769791ca730f2131bdee1', 'bytes': 130381}, 'packages/tria-web/src/engine.ts': {'sha256': 'abb19e57ada4dbb67676bb1ae125eb2164db3ca50424200ddb851c388986ec71', 'bytes': 188522}, 'packages/tria-web/src/types.ts': {'sha256': 'e33c778eb6221abb0562bbc1098bd0ad116c93dbeb8e0652ce539d19b4e87b02', 'bytes': 51540}}
OLD = {'run': 52833236224, 'job': 163548240928, 'artifact': 18274367981, 'artifactSha256': 'f3b962f5624874fa081b55e44030ffce11831bd3fbc3211bb052a27a08eab64c', 'controlCommit': '36e4d05f1f9fa9d95553af38c40baaac3534178d', 'controlTree': '5e67315875024af7ddce9e35b0de51a629c08467'}
EXPECTED = {
    "r100_light_binding_matches_exact_authored_ownership_without_draw",
    "r100_light_binding_rejects_inconsistent_registry_without_resolving_pose",
    "r100_light_binding_rejects_corrupt_shadow_registry_and_keeps_metadata_on_overflow",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def record_source(out):
    assert not git("status", "--porcelain", "--untracked-files=all").strip()
    assert git("rev-parse", BASE + "^{tree}").decode().strip() == BASE_TREE
    assert git("show", "-s", "--format=%P", "HEAD").decode().split() == [BASE]
    assert set(git("diff", "--name-only", BASE, "HEAD").decode().splitlines()) == set(PRODUCT) | {SCRIPT}
    files = {}
    for path in [*PRODUCT, SCRIPT]:
        raw = (ROOT / path).read_bytes()
        assert raw == git("show", "HEAD:" + path)
        observed = digest(raw)
        if path in PRODUCT:
            assert observed == PRODUCT[path], path
        copies = out / "source" / "files" / path
        copies.parent.mkdir(parents=True, exist_ok=True)
        copies.write_bytes(raw)
        files[path] = {**observed, "gitBlob": git("rev-parse", "HEAD:" + path).decode().strip()}
    binding = {
        "acceptedBase": BASE, "acceptedTree": BASE_TREE,
        "laneCommit": git("rev-parse", "HEAD").decode().strip(),
        "laneTree": git("rev-parse", "HEAD^{tree}").decode().strip(),
        "parents": [BASE], "patchSha256": PATCH, "files": files,
        "oldSdkApiProofOnly": OLD,
        "scope": "native tria-wasm crate metadata/registry tests, no fresh Web or GPU claim",
        "rustc": subprocess.check_output(["rustc", "-Vv"], cwd=ROOT).decode(),
        "cargo": subprocess.check_output(["cargo", "-V"], cwd=ROOT).decode(),
    }
    dump(out / "source" / "manifest.json", binding)


def profile_run(out, profile):
    target = out / profile
    target.mkdir()
    argv = ["cargo", "test", "--manifest-path", "crates/tria-wasm/Cargo.toml", "--locked"]
    if profile == "release":
        argv.append("--release")
    argv += ["r100_light_binding", "--", "--nocapture", "--test-threads=1"]
    env = {**os.environ, "CARGO_TERM_COLOR": "never"}
    print("R100_SDK_NATIVE_COMMAND", profile, json.dumps(argv), flush=True)
    run = subprocess.run(argv, cwd=ROOT, env=env, capture_output=True)
    dump(target / "command.json", {"argv": argv, "environment": {"CARGO_TERM_COLOR": "never"}})
    (target / "stdout.log").write_bytes(run.stdout)
    (target / "stderr.log").write_bytes(run.stderr)
    (target / "exit.txt").write_text(f"{run.returncode}\n")
    print(run.stdout.decode(errors="replace"), end="", flush=True)
    print(run.stderr.decode(errors="replace"), end="", flush=True)
    print("R100_SDK_NATIVE_EXIT", profile, run.returncode, flush=True)
    text = run.stdout.decode(errors="strict")
    actual = re.findall(r"(?m)^test (?:[^\r\n]*::)?(r100_light_binding_[a-z_]+) \.\.\. (ok|FAILED|ignored)$", text)
    outcomes = re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;", text)
    passed = (run.returncode == 0
              and sorted(actual) == sorted((name,"ok") for name in EXPECTED)
              and outcomes == [("ok","3","0","0")])
    receipt = {"status":"PASS" if passed else "FAIL", "actualExit":run.returncode,
               "actualTests": actual, "actualSummaries": outcomes,
               "stdout":digest(run.stdout),"stderr":digest(run.stderr)}
    dump(target / "receipt.json", receipt)
    if not passed:
        print("R100_SDK_NATIVE_GUARD_FAILED", profile, flush=True)
    return passed


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: run.py FRESH_PROOF_DIRECTORY")
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=False)
    status = False
    try:
        record_source(out)
        # Always run both actual profile commands and preserve their original exits.
        debug = profile_run(out, "debug")
        release = profile_run(out, "release")
        status = debug and release
        assert not git("status", "--porcelain", "--untracked-files=no").strip()
    finally:
        (out / "SHA256SUMS").write_text("".join(
            f"{digest(path.read_bytes())['sha256']}  ./{path.relative_to(out).as_posix()}\n"
            for path in sorted(out.rglob("*"))
            if path.is_file() and path.name != "SHA256SUMS"
        ))
    return 0 if status else 1


if __name__ == "__main__":
    raise SystemExit(main())
