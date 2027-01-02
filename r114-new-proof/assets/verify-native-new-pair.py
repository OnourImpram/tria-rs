#!/usr/bin/env python3
"""Strict R114 native OLD/NEW pair and separately approved healthy-control proof."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

OLD_SHA = "2bee17e45a618b4d7a6529911d05b351e7773dbac4aae3f795b158dabc1d72aa"
GUARD_SHA = "aeac2528c9541fac29cb1afe1a1a8ea866c62357fcb4d4b4c76fd867d966812a"
SUP_SHA = "b521999e6aef330724a75a4115a293ea51d48b0e37c457f84871a4132639d14c"
ART_SHA = "5e35b20e9db661359f58ac4bcae9c0b0f6b0b99f9fbb76a617a747719e91a274"
OLD_MARKER = "0dc09c4f2b641e1bde6be4493c5ecd3c67aa3e3e5b9515618c6c62903c71bfbf"
OLD_RECEIPT = "f6cffe778ae7f90bb4a6283a2261a6d735a8017aba7f145c19165852891dabf6"
TESTS = ("r114_mapd_paired_legacy_resolution", "r114_mapd_shared_image_cache_roles")
COMPAT = (
    "paired=5 exact_calls=true raw_slots=true prior_diffuse=true",
    "cache_orders=2 policy_views=3 repeated_reuse=true exact_cap=48 short_cap=47 raw_preserved=true",
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def guard_native(g, root, p):
    stdout = (p / "stdout").read_bytes()
    stderr = (p / "stderr").read_bytes()
    assert (p / "exit").read_bytes() == b"0\n"
    assert (p / "guard.exit").read_bytes() == b"0\n"
    assert (p / "guard.stderr").read_bytes() == b""
    result = g["native"](root, stdout.decode("utf8", errors="strict"),
                         stderr.decode("utf8", errors="strict"), 0, False)
    literal, records = g["raw_records"](stdout.decode(), "R114_MAPD_NATIVE ", True)
    receipt = (json.dumps(result, sort_keys=True) + "\n").encode()
    assert (p / "receipt.json").read_bytes() == receipt
    assert result["tests"] == result["passed"] == 3 and result["failed"] == result["divergences"] == 0
    assert result["rows"] == 23 and result["retained"] == 11
    return literal, records, {
        "stdoutBytes": len(stdout), "stdoutSha256": sha(stdout),
        "stderrBytes": len(stderr), "stderrSha256": sha(stderr),
        "exit": 0, "guardExit": 0, "receiptSha256": sha(receipt),
        "markerSha256": result["markerSha256"],
    }


def compat(p, profile):
    stdout = (p / "stdout").read_bytes()
    stderr = (p / "stderr").read_bytes()
    command = (p / "command").read_text(encoding="utf8").strip()
    assert command.split() == ["cargo", "test", "--locked", "--offline"] + (
        ["--release"] if profile == "release" else []
    ) + ["-p", "tria", "--all-features", "--test", "r114_mtl_mapd_compat", "--", "--nocapture", "--test-threads=1"]
    assert (p / "exit").read_bytes() == b"0\n"
    s, e = stdout.decode("utf8", errors="strict"), stderr.decode("utf8", errors="strict")
    assert re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ", s) == list(TESTS)
    assert re.findall(r"(?m)^(?:test [A-Za-z0-9_]+ \.\.\. )?R114_MAPD_COMPAT (.+)$", s) == list(COMPAT)
    assert len(re.findall(r"(?m)^ok$", s)) == 2
    summaries = re.findall(r"(?m)^test result: (.*)$", s)
    assert len(summaries) == 1 and summaries[0].startswith("ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;")
    assert not re.search(r"(?m)^error(?:\[[^]]+\])?:", e)
    assert "panicked at" not in s + e and "FAILED" not in s
    return {"tests": 2, "passed": 2, "exit": 0, "stdoutSha256": sha(stdout), "stderrSha256": sha(stderr), "markerSha256": sha("\n".join(COMPAT).encode())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--old-controls", required=True, type=Path)
    parser.add_argument("--proof", required=True, type=Path,
                        help="assets proof directory containing debug/release and compat-debug/compat-release")
    a = parser.parse_args()
    gpath = a.root / "scripts/verify-r114-mtl-mapd.py"
    assert sha(gpath.read_bytes()) == GUARD_SHA
    assert sha((a.root / "crates/tria/tests/r114_mtl_mapd_compat.rs").read_bytes()) == SUP_SHA
    g = runpy.run_path(str(gpath), run_name="r114_frozen_guard")
    wire = a.old_controls.read_bytes()
    assert sha(wire) == OLD_SHA
    old = g["unique_json"](wire)
    assert old["artifactSha256"] == ART_SHA and old["markerSha256"] == OLD_MARKER
    assert old["receiptSha256"] == OLD_RECEIPT and old["frozenGuardSha256"] == GUARD_SHA
    old_literal = old["literal"]
    assert len(old_literal) == 23 and sha("\n".join(old_literal).encode()) == OLD_MARKER
    old_records = [g["unique_json"](s) for s in old_literal]
    corpus = g["fixtures"](a.root)
    assert g["check_rows"](old_records, corpus, True, False) == 12
    profiles = {}
    markers = []
    for profile in ("debug", "release"):
        p = a.proof / profile
        command = (p / "command").read_text(encoding="utf8").strip()
        assert command.split() == ["cargo", "test", "--locked", "--offline"] + (
            ["--release"] if profile == "release" else []
        ) + ["-p", "tria", "--all-features", "--test", "r114_mtl_mapd", "--", "--nocapture", "--test-threads=1"]
        lit, records, report = guard_native(g, a.root, p)
        retained = corrected = 0
        for prior, current, before, after, row in zip(old_literal, lit, old_records, records, corpus, strict=True):
            assert before["case"] == after["case"] == row["case"]
            if row["group"] == "target":
                assert prior != current
                assert before["observed"] == row["old"] and after["observed"] == row["new"]
                corrected += 1
            else:
                assert prior == current
                retained += 1
        assert (corrected, retained) == (12,11)
        profiles[profile] = report | {"corrected": corrected, "literalRetained": retained,
                                      "supplement": compat(a.proof / ("compat-" + profile), profile)}
        markers.append(lit)
    assert markers[0] == markers[1]
    print(json.dumps({"oldArtifactSha256": ART_SHA, "oldMarkerSha256": OLD_MARKER,
                      "oldReceiptSha256": OLD_RECEIPT, "oldControlsSha256": OLD_SHA,
                      "frozenGuardSha256": GUARD_SHA, "supplementFixtureSha256": SUP_SHA,
                      "profiles": profiles, "literalCurrentProfileParity": True}, sort_keys=True))


if __name__ == "__main__":
    main()
