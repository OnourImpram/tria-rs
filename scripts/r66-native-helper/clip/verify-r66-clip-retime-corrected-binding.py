#!/usr/bin/env python3
"""Bind corrected R66 clip slices to genuine full runs and the exact old controls."""
import argparse
import base64
import collections
import hashlib
import json
import re
import runpy
from pathlib import Path

OLD_SHA = "f45d4e39c095de6ddd2c0ff4d3d4841d0dac06081a84c5823b12ecf18f43d2e8"
GUARD_SHA = "ed732e435c34f38476c39673163ed67a00e49328eb4e7737a051dfa994e8d230"
OLD_RECEIPT_SHA = "b477c344fa9ac3fd43dc0e708178cf21ad85adda8f3d7892d3fff5bd410ae4ce"
NUMERIC = {
    "legacy": "3acda84e865d5cc0560e53f9f394152421353f831d965a3bc4c79f4bf87b2194",
    "desired": "c60e42ce05b519a88a080b8f2dc196fafff9cec0d690ee6fbf6e1c3e97fc2c41",
    "combined": "4f3f4205a391500d08bc7eb1721dbd43ac96dd3a35d7cea2debfe84edfe4c162",
}

def H(b):
    return hashlib.sha256(b).hexdigest()

def markers(b):
    return re.findall(rb"R66_RETIME_[^\r\n]+", b)

def names(b):
    return re.findall(rb"(?m)^test (r66_[a-z0-9_]+) \.\.\.", b)

def D(rows):
    return H(b"\n".join(sorted(rows)))

class ImmutableOldPath:
    def __init__(self, files, name=""):
        self.files = files
        self.name = name
    def __truediv__(self, name):
        return ImmutableOldPath(self.files, self.name + str(name))
    def read_bytes(self):
        return self.files[self.name]
    def read_text(self):
        return self.read_bytes().decode()

def main():
    ap = argparse.ArgumentParser()
    for name in ("dir", "old-map", "guard", "fixture", "debug-full", "debug-exit", "release-full", "release-exit", "out"):
        ap.add_argument("--" + name, type=Path, required=True)
    a = ap.parse_args()
    assert H(a.old_map.read_bytes()) == OLD_SHA
    assert H(a.guard.read_bytes()) == GUARD_SHA
    old = json.loads(a.old_map.read_bytes())
    assert old["schema"] == "tria-r66-old-clip-retime-verified-v1"
    provenance = old["provenance"]
    assert provenance["artifact"] == 17901770199
    assert provenance["archive_sha256"] == "9b34a5c4bed09610668b89bac93e822ef5d5ea52a64e6cf123cdd5fe2c7ad2f7"
    assert provenance["guard_sha256"] == OLD_RECEIPT_SHA
    files = {}
    for name, rec in old["clip_files"].items():
        data = base64.b64decode(rec["base64"], validate=True)
        assert len(data) == rec["bytes"] and H(data) == rec["sha256"]
        files[name] = data
    assert len(files) == 14
    assert H(files["guard.json"]) == OLD_RECEIPT_SHA
    assert files["guard.exit"] == b"0\n" and files["guard.log"] == b""
    assert H(files["frozen-desired-fixture.rs"]) == "b9e1d65fb6cd04df17fe0ecd6e66ec189ca08dfa9d9f20e27299f7011d902880"
    frozen = runpy.run_path(str(a.guard), run_name="r66_pinned_guard")
    old_path = ImmutableOldPath(files)
    old_report = json.loads(files["guard.json"])
    assert old_report["classification"] == "guarded_missing_additive_retime"
    assert old_report["mode"] == "baseline"
    assert a.fixture.is_file() and a.fixture.as_posix().endswith("crates/tria-animation/tests/r66_clip_retime_desired.rs")
    for profile in ("debug", "release"):
        expected_old = {
            "legacy": frozen["runtime"](old_path, profile, "legacy"),
            "missing": frozen["missing"](old_path, profile, old_path / "frozen-desired-fixture.rs"),
        }
        assert old_report["profiles"][profile] == expected_old
    corrected = {}
    previous = {}
    profile_evidence = {}
    for profile, full, rc in (
        ("debug", a.debug_full, a.debug_exit),
        ("release", a.release_full, a.release_exit),
    ):
        assert rc.read_bytes() == b"0\n"
        source = full.read_bytes()
        reports = {}
        rows = []
        for phase in ("legacy", "desired"):
            stem = f"{phase}-{profile}"
            target = (a.dir / f"{stem}.log").read_bytes()
            assert (a.dir / f"{stem}.exit").read_bytes() == rc.read_bytes()
            header = rb"(?m)^ +Running tests/r66_clip_retime_" + phase.encode() + rb"\.rs \([^\r\n]+\)\r?\n"
            heads = list(re.finditer(header, source))
            assert len(heads) == 1
            start = heads[0].start()
            assert target.startswith(heads[0][0])
            assert source.count(target) == 1 and source[start:start+len(target)] == target
            reports[phase] = frozen["runtime"](a.dir, profile, phase)
            assert reports[phase]["actual_log_sha256"] == H(target)
            assert reports[phase]["marker_sha256"] == NUMERIC[phase] == D(markers(target))
            if phase == "legacy":
                baseline = files[f"legacy-{profile}.log"]
                assert collections.Counter(markers(baseline)) == collections.Counter(markers(target))
                assert collections.Counter(names(baseline)) == collections.Counter(names(target))
                previous[profile] = {
                    "old_raw_sha256": H(baseline),
                    "new_raw_sha256": H(target),
                    "legacy_named_rows_and_markers_exact": True,
                }
            rows += markers(target)
        assert len(rows) == 22 and D(rows) == NUMERIC["combined"]
        corrected[profile] = reports
        profile_evidence[profile] = {
            "whole_actual_sha256": H(source), "whole_actual_bytes": len(source),
            "actual_exit": 0, "tests": 5, "markers": len(rows),
            "combined_marker_sha256": D(rows), "full_unique_target_slices": True,
        }
    receipt = {
        "classification": "immutable_authored_retime_controls_pass",
        "mode": "corrected",
        "profiles": corrected,
        "scope": old_report["scope"],
    }
    replay = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    assert (a.dir / "guard.json").read_bytes() == replay
    assert (a.dir / "guard.exit").read_bytes() == b"0\n"
    assert (a.dir / "guard.log").read_bytes() == b""
    report = {
        "classification": "all_r66_clip_corrected_and_exact_old_controls",
        "old_original_provenance": provenance,
        "old_map_sha256": OLD_SHA, "old_guard_replayed_sha256": OLD_RECEIPT_SHA,
        "corrected_guard_replayed_sha256": H(replay), "guard_source_sha256": GUARD_SHA,
        "current_desired_fixture_sha256": H(a.fixture.read_bytes()),
        "retained_legacy_exact": previous, "actual_profiles": profile_evidence,
        "corrected_profiles": corrected,
    }
    a.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")

if __name__ == "__main__":
    main()
