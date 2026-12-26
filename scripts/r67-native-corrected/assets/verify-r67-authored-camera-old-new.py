#!/usr/bin/env python3
"""Offline exact R67 authored-camera old-to-corrected actual proof; no native rerun."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

OLD_SHA = "48f4c23abbb9ffa2e919e612f8ec7354cca19007cec4de4538a393ba71027edd"
GUARD_SHA = "468a7a6c3aaa52254943fefe532c1054839bb9eb5e3563999223d7707a8533da"
LEGACY_DIGEST = "1da3c5c9f971c8c5d93cc038afa788730680c3b6be51e9f601ee2f6ce9d3a490"
DESIRED_DIGEST = "df0b9be558ec67a16c05f56e9a824e2a70fb90fac1e6f943f2a2b14f093d54f8"
R53_DIGEST = "98aeefbbfaa658c05203eb47142c99919c72abfc00018ddd8b6c651b464cfc39"
OLD_RAW = {
    "camera.bin": (68, "4e239cfb20a17eb720c967bbb9b99371619a5891fa06d620ecd53278b1e9c2b8"),
    "source.gltf": (1687, "ef4dec933ff5b43e1672743860397b2dacf5b0e4d3617238a684f5a0c369eeb1"),
    "legacy-orthographic.glb": (1856, "c57a7e392d4dacbc5008d68c5cab06165188e5b39d67c29d3e2091966e0ed70d"),
    "legacy-perspective.glb": (1860, "9798c0a6bfc54b854fd89412cf773aa2e28579f80d5b0cc7a69761027ba3f15c"),
    "legacy-plain.glb": (2128, "15164defc8781af79c44e07f4731fd9f543c08032737a68628c0c27c1770e278"),
}
NEW = {"authored.glb", "authored-plus-perspective.glb", "authored-partial.glb", "authored-unmapped.glb"}
OFFICIAL_SHA = "a36c62592f1a5985ca5ecafc2ed50ec43f1377b902c152b12a9babaf806cd110"

def H(data):
    return hashlib.sha256(data).hexdigest()

def payload(data):
    return {"bytes": len(data), "sha256": H(data)}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--old-receipt", type=Path, required=True)
    p.add_argument("--dir", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    p.add_argument("--guard", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    # Replay the original frozen guard against the new actual logs/raw bytes.
    # No compiler, CPU render or external network operation takes place here.
    old_bytes = a.old_receipt.read_bytes()
    assert len(old_bytes) == 13761 and H(old_bytes) == OLD_SHA
    assert H(a.guard.read_bytes()) == GUARD_SHA
    old = json.loads(old_bytes)
    assert old["classification"] == "guarded_missing_additive_camera_export"
    assert old["legacy_marker_digest"] == LEGACY_DIGEST
    assert old["desired_expected_marker_digest"] == DESIRED_DIGEST
    r = subprocess.run([sys.executable, "-B", str(a.guard), "--phase", "corrected", "--dir", str(a.dir),
                        "--fixture", str(a.fixture)], capture_output=True)
    now_bytes = (a.dir / "joined.json").read_bytes()
    assert r.returncode == 0 and r.stderr == b"" and r.stdout == now_bytes
    now = json.loads(now_bytes)
    assert now["classification"] == "authored_camera_exchange_green"
    assert now["legacy_marker_digest"] == LEGACY_DIGEST
    assert now["desired_expected_marker_digest"] == DESIRED_DIGEST
    assert set(old["profiles"]) == set(now["profiles"]) == {"debug", "release"}
    complete = {}
    profiles = {}
    for phase in ("debug", "release"):
        before, after = old["profiles"][phase], now["profiles"][phase]
        assert before["desired"]["classification"] == "exact_missing_additive_api" and before["desired"]["code"] == "E0599"
        assert (before["legacy"]["tests"], before["legacy"]["markers"], before["legacy"]["marker_sha256"]) == (2, 3, LEGACY_DIGEST)
        assert (after["legacy"]["tests"], after["legacy"]["markers"], after["legacy"]["marker_sha256"]) == (2, 3, LEGACY_DIGEST)
        assert (after["desired"]["tests"], after["desired"]["markers"], after["desired"]["marker_sha256"]) == (3, 5, DESIRED_DIGEST)
        assert set(before["retained"]) == set(after["retained"]) == {"r44-asset", "r44-native", "r53-native"}
        for label, count, markers in (("r44-asset", 8, 0), ("r44-native", 10, 0), ("r53-native", 4, 10)):
            b, n = before["retained"][label], after["retained"][label]
            assert (b["tests"], b["markers"], b["names"], b["marker_sha256"]) == (n["tests"], n["markers"], n["names"], n["marker_sha256"])
            assert n["tests"] == count and n["markers"] == markers
        assert after["retained"]["r53-native"]["marker_sha256"] == R53_DIGEST
        assert before["raw"]["source_bytes"] == after["raw"]["source_bytes"] == OLD_RAW["source.gltf"][0]
        assert before["raw"]["source_sha256"] == after["raw"]["source_sha256"] == OLD_RAW["source.gltf"][1]
        assert before["raw"]["buffer_sha256"] == after["raw"]["buffer_sha256"] == OLD_RAW["camera.bin"][1]
        for name in OLD_RAW.keys() - {"source.gltf", "camera.bin"}:
            assert before["raw"]["glb"][name] == after["raw"]["glb"][name]
            assert (before["raw"]["glb"][name]["bytes"], before["raw"]["glb"][name]["sha256"]) == OLD_RAW[name]
        folder = a.dir / phase / "raw"
        assert {x.name for x in folder.iterdir()} == OLD_RAW.keys() | NEW
        buffers = {x.name: x.read_bytes() for x in folder.iterdir()}
        for name, (n, sha) in OLD_RAW.items():
            assert len(buffers[name]) == n and H(buffers[name]) == sha, (phase, name)
        for name in NEW:
            assert (after["raw"]["glb"][name]["bytes"], after["raw"]["glb"][name]["sha256"]) == (len(buffers[name]), H(buffers[name]))
        complete[phase] = buffers
        profiles[phase] = {"old_legacy_raw_files_byte_exact": 5,
                           "old_legacy_raw": {name: payload(buffers[name]) for name in sorted(OLD_RAW)},
                           "new_authored_glb": {name: payload(buffers[name]) for name in sorted(NEW)},
                           "legacy_test_count": 2, "legacy_marker_digest": LEGACY_DIGEST,
                           "new_desired_test_count": 3, "new_desired_marker_digest": DESIRED_DIGEST,
                           "retained_test_counts": {k: v["tests"] for k, v in after["retained"].items()},
                           "retained_r53_marker_digest": R53_DIGEST}
    assert complete["debug"] == complete["release"], "full raw profile equality"
    assert (a.dir / "official.exit").read_bytes() == b"0\n"
    assert H((a.dir / "official.log").read_bytes()) == OFFICIAL_SHA
    assert old["official"] == now["official"] and now["official"]["sha256"] == OFFICIAL_SHA
    report = {"classification": "authored_camera_exchange_old_new_exact",
              "old_original": {"run": 51928907469, "job": 160553176275, "artifact": 17905205214,
                               "bytes": 225904, "sha256": "20ea07da8d3f54e339e0cabcb19f9568d8f2062926d1c76d9edd77ddf18bda1d"},
              "old_owner_receipt": payload(old_bytes), "new_owner_receipt": payload(now_bytes),
              "guard_sha256": GUARD_SHA, "original_guard_byte_replay": True,
              "actual_new_test_count": 6, "actual_healthy_legacy_and_retained": 48,
              "actual_old_missing_additive_checks": 2, "old_new_legacy_raw_exact_count": 10,
              "corrected_debug_release_complete_raw_exact_count": 9,
              "official_reference_unchanged": True, "official_reference_sha256": OFFICIAL_SHA,
              "profiles": profiles}
    a.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("R67 authored camera old/new strict PASS: 48 retained, 6 desired, 10 legacy raw exact, 9 profile-equal, official exact")

if __name__ == "__main__":
    main()
