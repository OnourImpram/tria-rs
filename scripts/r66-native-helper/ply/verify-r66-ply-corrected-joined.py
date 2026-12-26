#!/usr/bin/env python3
"""Replay strict R66 corrected PLY receipts and verify exact retained controls."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

E, H = map(Path, sys.argv[1:])
sha = lambda b: hashlib.sha256(b).hexdigest()
digest = lambda rows: sha("\n".join(sorted(rows)).encode())
read = lambda n: (E / n).read_bytes()
assert sha((H / "verify-r66-ply-face-colors.py").read_bytes()) == "aaac747c9cee0c7d141aa95af1c5e14ce1282b4c19346ddff1bf19d43b6c8c3e"
assert sha((H / "r66-official-r188-ply-face-colors.mjs").read_bytes()) == "c33bcaad6581991c809fa079b1f965bb44900853e8112cf8a19a6208bf5e11b1"
old_hash = {
    "geometry-debug": "c5fe36ccc45e6670cc5b4d580a88111ba9336a559fe67b2a6c67a68ec4c97a5a",
    "geometry-release": "9de0c880ebb5b1d900489e6f88efae73f7eb5f45674b05e6fcb9054f07241b89",
    "facade-debug": "37d4471735ce97f0d70a6da4ee22c1a20bc371c3f80376de5fe2fa2ffdafe01a",
    "facade-release": "e9d7d552bbdf8e1b8c26b94536905769b32b90ac8ca4d99fe08fe570f00a65d3",
}
summary = r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;"
prior_names = {
    "geometry": {
        "r57_prior_baked_vertex_uv_and_point_cloud",
        "r57_prior_strip_concave_and_invalid_boundaries",
        "r57_desired_triangle_corner_uvs_all_encodings_and_property_orders",
        "r57_desired_polygon_corner_mapping_and_shared_no_seam",
        "r57_desired_seam_split_preserves_source_normals_and_rgba",
        "r57_desired_selected_corner_uv_malformed_records_reject",
        "r57_desired_split_uv_survives_existing_vertex_ply_export",
    },
    "facade": {
        "r57_prior_independent_baked_chart_reference_renders_and_exports",
        "r57_desired_face_corner_charts_match_baked_cpu_and_glb",
    },
}
prior_digest = {
    "geometry": "510b65568571fad0506b631a443ec24e41e525a96e70394c0af28b798cc00ddb",
    "facade": "fd9352162593c1571b7fb996225dad09d380abce67288caa54cafdfff30c4723",
}
def zero(n):
    assert read(n + ".exit") == b"0\n", n
def no_errors(log):
    assert not re.search(r"(?m)^error(?:\[E\d+\])?: |^thread .* panicked at", log)

zero("fixture-pins")
zero("official-reference")
official = read("official-reference.log")
assert sha(official) == "74222f1e643c8bbad075b935ba9a27f7e948968bc4da0b7c7977fa29d2372333"
off = json.loads(official)
assert off["classification"] == "official_r188_scoped_ply_face_rgb_endpoints"
assert len(off["cases"]) == 6 and off["revision"] == "188"
assert off["archiveSha256"] == "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
assert off["loaderSha256"] == "f6890c15fd623e7aa5130ddff91694771600499225a87f3c45541be6744fcf9f"
results, retained = {}, {}
for mode in ("debug", "release"):
    old_rows = []
    for lane, passed, markers in (("geometry", 9, 32), ("facade", 2, 4)):
        label = lane + "-" + mode
        zero(label)
        zero(label + "-guard")
        old = H / "old" / (label + "-guard.json")
        assert sha(old.read_bytes()) == old_hash[label]
        raw = read(label + ".log")
        rbytes = read(label + "-guard.json")
        r = json.loads(rbytes)
        # Re-run the exact immutable classifier on these bytes. The hosted
        # JSON must be the same receipt, not merely a claimed green status.
        actual = subprocess.run(
            [sys.executable, "-B", str(H / "verify-r66-ply-face-colors.py"),
             lane, str(E / (label + ".log")), "0", "--baseline", str(old)],
            capture_output=True, check=True)
        assert actual.stdout == rbytes and actual.stderr == b""
        assert read(label + "-guard.stderr") == b""
        assert (r["classification"], r["tests"], r["passed"], r["failed"], r["markers"], r["exit"]) == (
            "confirmed_no_gap", passed, passed, 0, markers, 0)
        assert r["raw_sha256"] == sha(raw) and r["raw_bytes"] == len(raw)
        assert r["baseline_prior_rows_exact"] is True
        assert r["baseline_receipt_sha256"] == old_hash[label]
        if lane == "geometry":
            assert r["marker_sha_no_lf"] == "2dd5bd24a506732c408ea9f8ff0b2fbafa7981371804bd19e5cd5097dd041bbd"
        else:
            cpu = r["cpu_reference"]
            assert (cpu["coverage"], cpu["red"], cpu["blue"], cpu["plain_glb_bytes"], cpu["baked_diff"]) == (
                3075, 1538, 1537, 1492, 0)
            assert cpu["actual_glb_bytes"] > 0
        zero("prior-" + label)
        prior = read("prior-" + label + ".log").decode()
        no_errors(prior)
        assert re.findall(summary, prior) == [("ok", str(len(prior_names[lane])), "0", "0", "0", "0")]
        names = re.findall(r"(?m)^test (r57_[a-z0-9_]+) \.\.\. ", prior)
        assert len(names) == len(prior_names[lane]) and set(names) == prior_names[lane]
        rows = re.findall(r"R57[_ /][^\r\n]+", prior)
        assert len(rows) == (20 if lane == "geometry" else 7) and digest(rows) == prior_digest[lane]
        old_rows.extend(rows)
        results[label] = r
        retained[label] = {"passed": len(names), "markers": len(rows), "marker_sha": digest(rows)}
    assert len(old_rows) == 27 and digest(old_rows) == "d89067a365b02adff1d29e2a308e181f631b3afc45e8eef5728045a0ef26e26b"
    zero("gaussian-" + mode)
    g = read("gaussian-" + mode + ".log").decode()
    no_errors(g)
    assert re.findall(summary, g) == [("ok", "2", "0", "0", "0", "3")]
    names = re.findall(r"(?m)^test ([^\n]+?) \.\.\. ok$", g)
    expected = ["tests::parses_ascii_ply_cloud_with_bounds", "tests::parses_binary_little_endian_3dgs_ply_with_sh_and_rejects_malformed"]
    assert len(names) == 2 and set(names) == set(expected)
    retained["gaussian-" + mode] = {"passed": 2, "names": expected}
for lane in ("geometry", "facade"):
    left, right = (results[lane + "-" + mode] for mode in ("debug", "release"))
    assert left["rows"] == right["rows"] and left["marker_sha_no_lf"] == right["marker_sha_no_lf"]
    assert left["cpu_reference"] == right["cpu_reference"]
print(json.dumps({
    "classification": "all_r66_ply_corrected_green_and_retained_controls",
    "old_provider_artifact": 17901770199,
    "old_archive_sha256": "9b34a5c4bed09610668b89bac93e822ef5d5ea52a64e6cf123cdd5fe2c7ad2f7",
    "official_sha256": sha(official),
    "profiles": results,
    "retained": retained,
}, sort_keys=True, indent=2))
