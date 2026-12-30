#!/usr/bin/env python3
"""Execute source-bound R100 corrected CPU proof; retain original bytes and exits."""
import hashlib
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = "cbb08792f5fd235deb08765d616d39da9b6d7da5"
BASE_TREE = "17cec5b0d434d328a4d15879d3483603a9ee7715"
RASTER = "crates/tria-render/src/raster.rs"
RASTER_BLOB = "c3e60903c9abb9d64e1e1bfc5787a5094291d223"
PRODUCT = ['crates/tria-render/src/lib.rs', 'crates/tria-render/src/raster.rs', 'crates/tria-render/src/scanline_spans.rs', 'crates/tria-render/tests/r100_scanline_span_support/mod.rs', 'crates/tria-render/tests/r100_scanline_span_legacy.rs', 'crates/tria-render/tests/r100_scanline_span_desired.rs', 'crates/tria-render/tests/r100_scanline_span_api.rs', 'docs/CPU_SCANLINE_SPANS.md']
SCRIPTS = ['scripts/r100-cpu-scanline-corrected-proof/run.py', 'scripts/r100-cpu-scanline-corrected-proof/verify.py', 'scripts/r100-cpu-scanline-corrected-proof/accepted-old.json']


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(p, b):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b)


def dump(p, data):
    write(p, (json.dumps(data, indent=2, sort_keys=True) + "\n").encode())


def run(output, name, args, env=None):
    env = {**os.environ, "CARGO_TERM_COLOR": "never", **(env or {})}
    print("R100_CPU_CORRECTED_COMMAND", name, json.dumps(args), flush=True)
    r = subprocess.run(args, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)
    dump(output / (name + ".command.json"), {"argv": args,
         "environment": {key: env[key] for key in ("CARGO_TERM_COLOR", "TRIA_R100_SCANLINE_RAW") if key in env}})
    write(output / (name + ".stdout"), r.stdout)
    write(output / (name + ".stderr"), r.stderr)
    write(output / (name + ".exit"), (str(r.returncode) + "\n").encode())
    print("R100_CPU_CORRECTED_EXIT", name, r.returncode, flush=True)
    return r.returncode


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: run.py FRESH_PROOF_DIRECTORY")
    out = pathlib.Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=False)
    if git("status", "--porcelain", "--untracked-files=all").strip():
        raise SystemExit("dirty initial source; use a committed proof checkout")
    assert git("rev-parse", BASE + "^{tree}").decode().strip() == BASE_TREE
    assert git("rev-parse", BASE + ":" + RASTER).decode().strip() == RASTER_BLOB
    subprocess.run(["git", "merge-base", "--is-ancestor", BASE, "HEAD"],
                   cwd=ROOT, check=True)
    head = git("rev-parse", "HEAD").decode().strip()
    tree = git("rev-parse", "HEAD^{tree}").decode().strip()
    parents = git("show", "-s", "--format=%P", "HEAD").decode().split()
    assert parents == [BASE], "exact local proof commit parent"
    original = git("show", BASE + ":" + RASTER)
    write(out / "source" / "original-raster.rs", original)
    files = {}
    assert set(git("diff", "--name-only", BASE, "HEAD").decode().splitlines()) == {*PRODUCT,*SCRIPTS}
    for f in [*PRODUCT, *SCRIPTS]:
        actual = (ROOT / f).read_bytes()
        assert actual == git("show", "HEAD:" + f)
        write(out / "source" / "files" / f, actual)
        files[f] = {"bytes": len(actual), "sha256": sha(actual),
                    "gitBlob": git("rev-parse", "HEAD:" + f).decode().strip()}
    dump(out / "source" / "manifest.json", {
        "base": BASE, "baseTree": BASE_TREE, "baseRasterBlob": RASTER_BLOB,
        "checkout": head, "tree": tree,
        "parents": parents,
        "rustc": subprocess.check_output(["rustc", "-Vv"]).decode().strip(),
        "cargo": subprocess.check_output(["cargo", "-V"]).decode().strip(),
        "files": files,
    })
    run(out, "fetch", ["cargo", "fetch", "--locked"])
    for profile in ("debug", "release"):
        directory = out / profile
        raw = directory / "raw"
        raw.mkdir(parents=True)
        flags = ["--release"] if profile == "release" else []
        base = ["cargo", "test", "--locked", "-p", "tria-render", *flags]
        suffix = ["--", "--nocapture", "--test-threads=1"]
        env = {"TRIA_R100_SCANLINE_RAW": str(raw)}
        run(directory, "legacy", [*base, "--test", "r100_scanline_span_legacy", *suffix], env)
        run(directory, "desired", [*base, "--test", "r100_scanline_span_desired", *suffix], env)
        run(directory, "production", [*base, "--lib", "r100_scanline_span_production_", *suffix])
        run(directory, "api", [*base, "--test", "r100_scanline_span_api", "--no-run"])
    # Verify before generating final original artifact hash inventory.
    verifier = ROOT / "scripts" / "r100-cpu-scanline-corrected-proof" / "verify.py"
    rc = run(out, "verify", [sys.executable, "-B", str(verifier), str(out)])
    manifest = []
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS":
            manifest.append(f"{sha(p.read_bytes())}  ./{p.relative_to(out).as_posix()}\n")
    write(out / "SHA256SUMS", "".join(manifest).encode())
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
