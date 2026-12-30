#!/usr/bin/env python3
"""Corrected-proof guard: actual command exits, loops and old-bound raw attachments."""
import hashlib
import json
import math
from pathlib import Path
import re
import stat
import struct
import sys

BASE = "cbb08792f5fd235deb08765d616d39da9b6d7da5"
BASE_TREE = "17cec5b0d434d328a4d15879d3483603a9ee7715"
BLOB = "c3e60903c9abb9d64e1e1bfc5787a5094291d223"
RASTER = "crates/tria-render/src/raster.rs"
CASES = [
    "diagonal", "anti-diagonal", "wide-sliver", "dense", "half-pixel",
    "shared-edge", "depth-tie", "clip-fan", "perspective", "small",
    "culled", "textured", "masked", "blended", "jitter",
    "wide-one-row", "tall-one-col",
]
PRIMARY = {
    "diagonal": (1021, 1021, 1022),
    "anti-diagonal": (1022, 1022, 1022),
    "wide-sliver": (4078, 4078, 1022),
    "dense": (523774, 521731, 0),
}
FALLBACK = {"small", "culled", "textured", "masked", "blended", "jitter", "wide-one-row", "tall-one-col"}
WORKERS = [0, 1, 4, 17]
PRODUCT = {'crates/tria-render/src/lib.rs': 'f060105670f80003e4bb9d3d307b522cf6f3192106b5be9ad6a2423f2ead73ff', 'crates/tria-render/src/raster.rs': '9aea4c56faf7cbe0ad457f5f7b16b685250f09c5deb41987bea4130f2044551e', 'crates/tria-render/src/scanline_spans.rs': '90454d9b779215eb890635d1a55e103d7b78595989fd516b6785f8f10e94fcf3', 'crates/tria-render/tests/r100_scanline_span_support/mod.rs': 'bb1091ec485ef0516df112dbb43d7e48655a8eca1e22349b0a079ad99266b146', 'crates/tria-render/tests/r100_scanline_span_legacy.rs': '48b52ddbca2ab7ed715632913b94caf41293e46216d5cf94f0a7a7c43e96fdaa', 'crates/tria-render/tests/r100_scanline_span_desired.rs': '2122f2d7ba4c4a005335e59dbc3f7193ce8d0691e7e397c86a075830f4e6ca40', 'crates/tria-render/tests/r100_scanline_span_api.rs': 'cd32da6552e48d5e10d900c07446726517a928a8192fcb8180d0d69dc788ce88', 'docs/CPU_SCANLINE_SPANS.md': 'e04019506f8deb6adc1bab46a5668cd5bde837bbfaf1934ce84c098336bbfabd'}
SCRIPTS = {
    "scripts/r100-cpu-scanline-corrected-proof/run.py",
    "scripts/r100-cpu-scanline-corrected-proof/verify.py",
    "scripts/r100-cpu-scanline-corrected-proof/accepted-old.json",
}
FILES = set(PRODUCT) | SCRIPTS
OLD_ARCHIVE = "4aa4960bf37c9c627716d6779fe903232016a4a0de3ee8b4256c6ab0e60d5efe"
OLD_BINDING = "c5d49369244a9cc12522de107dcc9db81788495599c6f5199c0c971b218e1f97"
LEGACY_MARKER = re.compile(r"(?:test [^\r\n]+ \.\.\. )?R100_SPAN_LEGACY case=([a-z-]+) workers=(\d+)")
WORK_MARKER = re.compile(r"(?:test [^\r\n]+ \.\.\. )?R100_SPAN_WORK case=([a-z-]+) workers=(\d+) candidates=(\d+) covered=(\d+) classified=(\d+) constraints=(\d+)")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(p):
    require(stat.S_ISREG(p.lstat().st_mode), f"nonregular input {p}")
    return p.read_bytes()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git_blob(b):
    return hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest()


def source(root):
    manifest = json.loads(read(root / "source" / "manifest.json"))
    require((manifest["base"], manifest["baseTree"], manifest["baseRasterBlob"])
            == (BASE, BASE_TREE, BLOB), "accepted R99 base pin")
    require(re.fullmatch(r"[0-9a-f]{40}", manifest["checkout"]) is not None, "actual checkout")
    require(re.fullmatch(r"[0-9a-f]{40}", manifest["tree"]) is not None, "actual tree")
    require(manifest["parents"] == [BASE], "exact one local proof parent")
    require(manifest["rustc"].startswith("rustc ") and manifest["cargo"].startswith("cargo "), "tool observations")
    require(set(manifest["files"]) == FILES, "source inventory")
    for name, row in manifest["files"].items():
        b = read(root / "source" / "files" / name)
        require(row == {"bytes": len(b), "sha256": sha(b), "gitBlob": git_blob(b)}, f"source bytes: {name}")
        if name in PRODUCT:
            require(sha(b) == PRODUCT[name], f"exact corrected product/frozen test source {name}")
    original = read(root / "source" / "original-raster.rs")
    require(git_blob(original) == BLOB, "old raster original exact blob")
    old = read(root / "source" / "files" / "scripts/r100-cpu-scanline-corrected-proof/accepted-old.json")
    require(sha(old) == OLD_BINDING, "independent admitted old evidence binding")
    return manifest


def observed_lines(data, marker, start):
    out = {}
    for line in data.splitlines():
        if start not in line:
            continue
        m = marker.fullmatch(line)
        require(m is not None, f"malformed actual marker: {line}")
        values = m.groups()
        key = (values[0], int(values[1]))
        require(key not in out, f"duplicate marker {key}")
        out[key] = values
    return out


def commands(root, profile):
    p = root / profile
    prefix = ["cargo", "test", "--locked", "-p", "tria-render"]
    if profile == "release":
        prefix += ["--release"]
    suffix = ["--", "--nocapture", "--test-threads=1"]
    expected = {
        "legacy": prefix + ["--test", "r100_scanline_span_legacy"] + suffix,
        "desired": prefix + ["--test", "r100_scanline_span_desired"] + suffix,
        "production": prefix + ["--lib", "r100_scanline_span_production_"] + suffix,
        "api": prefix + ["--test", "r100_scanline_span_api", "--no-run"],
    }
    rows = {}
    for name, argv in expected.items():
        record = json.loads(read(p / (name + ".command.json")))
        require(record["argv"] == argv, f"{profile}/{name}: exact command")
        require(record["environment"]["CARGO_TERM_COLOR"] == "never", "plain cargo diagnostics")
        if name in ("legacy", "desired"):
            require(record["environment"]["TRIA_R100_SCANLINE_RAW"].endswith(f"/{profile}/raw"), "bound raw path")
        rc = int(read(p / (name + ".exit")).strip())
        require(rc == 0, f"{profile}/{name}: actual exit {rc}")
        stdout = read(p / (name + ".stdout")).decode("utf-8")
        stderr = read(p / (name + ".stderr")).decode("utf-8")
        rows[name] = (stdout, stderr)
    for name, count in (("legacy", 2), ("desired", 1), ("production", 2)):
        require(f"test result: ok. {count} passed; 0 failed; 0 ignored;" in rows[name][0], f"{name}: genuine test pass")
    for name in ("r100_scanline_span_production_integer_intervals", "r100_scanline_span_production_density_and_boundaries"):
        require(re.search(r"test .*" + name + r" \.\.\. ok", rows["production"][0]) is not None, f"actual helper test {name}")
    markers = observed_lines(rows["legacy"][0], LEGACY_MARKER, "R100_SPAN_LEGACY case=")
    cases = {(c,w) for c in CASES for w in WORKERS}
    require(set(markers) == cases, "all old-route control workers")
    work = observed_lines(rows["desired"][0], WORK_MARKER, "R100_SPAN_WORK case=")
    require(set(work) == cases, "all corrected actual work markers")
    observed = {}
    for (case, workers), (_, _, candidates, covered, classified, constraints) in work.items():
        values = tuple(map(int, (candidates, covered, classified, constraints)))
        c, v, r, t = values
        require(v <= c and r <= t <= 3*r, f"{case}/{workers}: genuine work relation")
        if case in PRIMARY:
            require(values[:3] == PRIMARY[case], f"{case}/{workers}: exact frozen coverage/work count")
        if case in FALLBACK:
            require(r == t == 0, f"{case}/{workers}: ordinary admission fallback")
        if case in observed:
            require(values == observed[case], f"{case}/{workers}: worker-independent work")
        observed[case] = values
    return {"tests":5, "newApiCompileExit":0, "work":observed}


def extent(case):
    if case in PRIMARY:
        return 1024, 1024
    if case in ("small", "invalid-camera"):
        return 64, 64
    if case == "wide-one-row":
        return 4096, 1
    if case == "tall-one-col":
        return 1, 4096
    return 256, 256


def view_raw(root, profile, old):
    raw = root / profile / "raw"
    require(raw.is_dir() and not raw.is_symlink(), "ordinary raw directory")
    cases = [*CASES, "invalid-camera"]
    labels = [f"{route}-{c}-w{w}" for route in ("legacy","ordinary","desired") for c in cases for w in (1,4)]
    expected = {f"{label}.{suffix}" for label in labels for suffix in ("rgba","depth")}
    require({p.name for p in raw.iterdir()} == expected, f"{profile}: exact raw file inventory")
    hashes = {}
    for c in cases:
        w,h = extent(c)
        n = w*h
        for suffix in ("rgba","depth"):
            baseline = read(raw / f"legacy-{c}-w1.{suffix}")
            for workers in (1,4):
                old_name = f"legacy-{c}-w{workers}.{suffix}"
                receipt = old["rawLegacyPerProfile"][old_name]
                for route in ("legacy","ordinary","desired"):
                    name = f"{route}-{c}-w{workers}.{suffix}"
                    b = read(raw / name)
                    require(len(b)==4*n, f"{profile}/{name}: actual attachment extent")
                    require(b==baseline, f"{profile}/{name}: exact actual route/worker equality")
                    row = {"sha256": sha(b), "bytes": len(b)}
                    require(row==receipt, f"{profile}/{name}: matches actual admitted old attachment")
                    hashes[name]=row
    require(set(hashes)==expected, "all raw members audited")
    return hashes


def verify(root):
    manifest = source(root)
    old = json.loads(read(root/"source"/"files"/"scripts/r100-cpu-scanline-corrected-proof/accepted-old.json"))
    require(old["oldArchiveSha256"] == OLD_ARCHIVE and len(old["rawLegacyPerProfile"]) == 72, "admitted original archive")
    require(json.loads(read(root/"fetch.command.json"))["argv"] == ["cargo","fetch","--locked"], "exact dependency fetch")
    require(int(read(root/"fetch.exit").strip()) == 0, "locked dependency fetch success")
    read(root/"fetch.stdout")
    read(root/"fetch.stderr")
    profiles={}
    for profile in ("debug","release"):
        profiles[profile]={"commands":commands(root,profile), "raw":view_raw(root,profile,old)}
    require(profiles["debug"]["commands"]==profiles["release"]["commands"], "debug/release actual work equality")
    for name in profiles["debug"]["raw"]:
        require(read(root/"debug"/"raw"/name)==read(root/"release"/"raw"/name), f"actual debug/release attachment identity: {name}")
    return {"status":"PASS","source":manifest,"profiles":profiles,"cases":len(CASES),
            "actualOutputFilesPerProfile":216,"oldArchiveSha256":OLD_ARCHIVE,
            "scope":"actual corrected native CPU candidate loop/constraint work and literal attachment identity; no elapsed, GPU or general parity claim"}


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve()), indent=2, sort_keys=True))
