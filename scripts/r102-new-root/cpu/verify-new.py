#!/usr/bin/env python3
"""Strict NEW proof verifier; requires actual candidate execution output and admitted original OLD bytes."""
import hashlib
import json
import math
import re
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = "b81ccdda7a5fadb7279e458c78d9221f6ff46bf8"
BASE_TREE = "657013538b8b25164c4825a58be728d27a81737f"
PINS = {
    "crates/tria-render/src/raster.rs": "96e70390750710fb82086a6325f5ba5396e4c5d3f0595e5a888b007e8045e185",
    "crates/tria-render/src/r102_medium_band_index_tests.rs": "f1f18a590d21e20f41a32cb2622cf0c0479e328953255f7802972aaf19eb9a0f",
}
HELPER_PREFIX = "scripts/r102-medium-band-proof/"
OLD_RASTER = "ee560f0171efff32da3f5b5273cd937efbb9d3a2b250f25f0e442833b645fba3"
PATCH = "0cbc8167a729d15fd9fccd58ee438b924b74f0195ca49d2ef8b07131085eb45a"
PRODUCT_PATCH = "1bec5c67ce93e8805a519823192b61eec449625b66447aff9450e66cbdd0c2d4"
OLD_ARTIFACT = 18311235387
OLD_ARCHIVE_BYTES = 95868
OLD_ARCHIVE_SHA256 = "442fde68361d3b3fa0597cec57cd273574a44aa9b0ba64713aa80b5e3e83fcc2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def direct(n, bands):
    return (0, n * bands, 0, 0, 0, 0, n * bands)


def indexed(n, visits, cells, refs, fallback):
    return (n, visits, 1, cells, refs, fallback, n + visits)


ROWS = {
    ("control-grid", 0): direct(512, 1),
    ("control-grid", 1): direct(512, 1),
    ("control-grid", 2): direct(512, 8),
    ("low-count", 8): direct(32, 32),
    ("legacy-dense", 1): direct(2048, 1),
    ("legacy-dense", 8): indexed(2048, 2048, 32, 2048, 0),
    ("fullspan-deny", 8): (0,) * 7,
    ("zero-cell-deny", 8): (0,) * 7,
    ("zero-ref-deny", 8): (0,) * 7,
    ("blend-order", 1): direct(515, 1),
    ("blend-order", 8): direct(515, 32),
    ("blend-order", 17): direct(515, 64),
    ("required-grid", 1): direct(512, 1),
    ("required-grid", 4): direct(512, 16),
    ("required-grid", 8): direct(512, 32),
    ("required-grid", 17): direct(512, 64),
    ("required-min", 1): direct(128, 1),
    ("required-min", 8): direct(128, 32),
    ("required-min", 17): direct(128, 64),
}
# Exact desired work table was frozen before OLD runtime.
# The candidate must match every row, not merely pass the test assertions.
DESIRED = {
    **ROWS,
    ("required-grid", 4): indexed(512, 512, 16, 512, 0),
    ("required-grid", 8): indexed(512, 1024, 32, 1024, 0),
    ("required-grid", 17): indexed(512, 2048, 64, 2048, 0),
    ("required-min", 17): indexed(128, 1024, 64, 1024, 0),
    ("blend-order", 8): indexed(515, 1120, 32, 1027, 3),
    ("blend-order", 17): indexed(515, 2240, 64, 2051, 3),
    ("fullspan-deny", 8): (512, 0, 0, 0, 0, 0, 512),
    ("zero-ref-deny", 8): (1, 0, 0, 0, 0, 0, 1),
}
CASES = {
    "control-grid": ((128, 512), [0, 1, 2]),
    "low-count": ((128, 512), [8]),
    "legacy-dense": ((64, 256), [1, 8]),
    "blend-order": ((128, 512), [1, 8, 17]),
    "clipped-mask-selected": ((127, 513), [1, 8, 17]),
    "required-grid": ((128, 512), [1, 4, 8, 17]),
    "required-min": ((128, 512), [1, 8, 17]),
}
MARKER = re.compile(
    r"R102_MEDIUM_WORK case=([a-z-]+) workers=(\d+) builds=(\d+) "
    r"visits=(\d+) attached=(\d+) cells=(\d+) refs=(\d+) "
    r"fallback=(\d+) total=(\d+)"
)
NAMES = {
    "raster::r102_medium_band_index_tests::r102_medium_band_index_positive_controls",
    "raster::r102_medium_band_index_tests::r102_medium_band_index_required_actual_work",
}
FAILED = "raster::r102_medium_band_index_tests::r102_medium_band_index_required_actual_work"


def source(checkout):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(checkout), *args])

    def gs(*args):
        return git(*args).decode().strip()

    head = gs("rev-parse", "HEAD")
    tree = gs("rev-parse", "HEAD^{tree}")
    parents = gs("show", "-s", "--format=%P", "HEAD").split()
    assert parents == [BASE], parents
    assert gs("rev-parse", BASE + "^{tree}") == BASE_TREE
    assert sha(git("show", BASE + ":crates/tria-render/src/raster.rs")) == OLD_RASTER
    changed = git("diff", "--name-only", "-z", BASE, head).decode().split("\0")[:-1]
    assert set(PINS) == {p for p in changed if not p.startswith(HELPER_PREFIX)}, changed
    for name, expected in PINS.items():
        raw = (checkout / name).read_bytes()
        assert sha(raw) == expected and git("show", head + ":" + name) == raw, name
    assert not gs("status", "--porcelain", "--untracked-files=normal")
    return {
        "commit": head,
        "tree": tree,
        "parents": parents,
        "baseTree": BASE_TREE,
        "changed": changed,
        "sourcePins": PINS,
        "oldRaster": OLD_RASTER,
        "frozenOldPatch": PATCH,
        "productPatch": PRODUCT_PATCH,
    }


def images(profile):
    raw = profile / "raw"
    expected = {
        f"{name}-w{worker}.{kind}"
        for name, (_, workers) in CASES.items()
        for worker in workers
        for kind in ("rgba", "depth")
    }
    assert len(expected) == 38
    assert set(p.name for p in raw.iterdir()) == expected
    copies = {}
    for name, (size, workers) in CASES.items():
        pixels = size[0] * size[1]
        reference = {}
        for worker in workers:
            for kind in ("rgba", "depth"):
                key = f"{name}-w{worker}.{kind}"
                data = (raw / key).read_bytes()
                assert len(data) == pixels * 4, key
                copies[key] = data
                if kind in reference:
                    assert data == reference[kind], key
                else:
                    reference[kind] = data
        colors, depths = reference["rgba"], reference["depth"]
        if name in ("control-grid", "low-count", "legacy-dense", "required-grid", "required-min"):
            assert colors == bytes((255, 0, 0, 255)) * pixels, name
            assert depths == struct.pack("<f", 0.5) * pixels, name
        elif name == "blend-order":
            assert depths == struct.pack("<f", 1.0) * pixels
            distinct = {tuple(value) for value in struct.iter_unpack("<4B", colors)}
            assert len(distinct) > 1 and distinct != {(0, 0, 0, 255)}
        else:
            values = [z for (z,) in struct.iter_unpack("<f", depths)]
            assert all(math.isfinite(z) and 0.0 <= z <= 1.0 for z in values)
            assert any(z < 1.0 for z in values) and any(z == 1.0 for z in values)
    return copies


def profile_result(profile):
    assert (profile / "exit.txt").read_text().strip() == "0"
    cmd = (profile / "command.txt").read_text().strip().split()
    exact = ["cargo", "test", "--locked", "-p", "tria-render", "--lib"]
    if profile.name == "release":
        exact.append("--release")
    exact += ["r102_medium_band_index", "--", "--nocapture", "--test-threads=1"]
    assert cmd == exact, cmd
    stdout = (profile / "stdout.txt").read_bytes()
    stderr = (profile / "stderr.txt").read_bytes()
    text = stdout.decode() + "\n" + stderr.decode()
    assert text.count("R102_MEDIUM_POSITIVE_CONTROLS_PASSED") == 1
    assert "R102_MEDIUM_BAND_INDEX_REQUIRED:" not in text
    assert text.count("R102_MEDIUM_DESIRED_WORK_PASSED") == 1
    assert re.findall(
        r"test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;", text
    ) == [("ok", "2", "0", "0")]
    assert set(re.findall(r"(?m)^test (raster::r102_medium_band_index_tests::\w+) \.\.\.", text)) == NAMES
    assert not re.findall(r"(?m)^    (raster::r102_medium_band_index_tests::\w+)$", text)
    actual = {}
    for case, worker, *fields in MARKER.findall(text):
        key = case, int(worker)
        assert key not in actual, key
        actual[key] = tuple(map(int, fields))
    assert actual == DESIRED, (actual, DESIRED)
    attachments = images(profile)
    return {
        "exit": 0,
        "positivePass": 1,
        "desiredPass": FAILED,
        "actualWork": {f"{a}-w{b}": list(v) for (a, b), v in sorted(actual.items())},
        "raw": {k: {"bytes": len(v), "sha256": sha(v)} for k, v in sorted(attachments.items())},
        "stdoutSha256": sha(stdout),
        "stderrSha256": sha(stderr),
    }, attachments


def main():
    checkout, proof, old_archive = map(Path, sys.argv[1:])
    pin = source(checkout)
    recorded = json.loads((proof / "source.json").read_text())
    assert pin == recorded, "source mismatch"
    debug, debug_raw = profile_result(proof / "debug")
    release, release_raw = profile_result(proof / "release")
    assert debug_raw == release_raw, "literal raw debug/release mismatch"
    # Compare literal bytes, not just new within-run parity or a synthetic oracle.
    old_bytes = old_archive.read_bytes()
    assert len(old_bytes) == OLD_ARCHIVE_BYTES and sha(old_bytes) == OLD_ARCHIVE_SHA256
    with zipfile.ZipFile(old_archive) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names)) == 92
        for profile, candidate in (("debug", debug_raw), ("release", release_raw)):
            prefix = profile + "/raw/"
            assert {name for name in names if name.startswith(prefix)} == {
                prefix + name for name in candidate
            }
            for name, data in candidate.items():
                assert archive.read(prefix + name) == data, profile + "/" + name
    result = {
        "source": pin,
        "scope": "actual NEW debug/release ordinary CPU source-primitive work; no timing or physical GPU claim",
        "positivePasses": 2,
        "desiredPasses": 2,
        "originalOldArtifact": OLD_ARTIFACT,
        "originalOldArchiveSha256": OLD_ARCHIVE_SHA256,
        "literalRawEqualToOriginalOld": True,
        "actualWorkRowsPerProfile": 19,
        "rawPerProfile": 38,
        "literalRawEqualAcrossProfiles": True,
        "profiles": {"debug": debug, "release": release},
        "requiredDesiredWork": {f"{a}-w{b}": list(v) for (a, b), v in sorted(DESIRED.items())},
    }
    (proof / "new-verified.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print("R102_MEDIUM_NEW_VERIFIED", 2, 2, 19, 38)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--source":
        print(json.dumps(source(Path(sys.argv[2])), sort_keys=True, indent=2))
    else:
        main()
