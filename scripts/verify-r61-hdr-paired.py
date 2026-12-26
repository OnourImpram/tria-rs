#!/usr/bin/env python3
"""Strict same-runner R61 GPU HDR old/new raw receipt; historical digests are diagnostics only."""
import argparse
import hashlib
import json
from pathlib import Path

GUARD_SCHEMA = "tria-r61-native-offaxis-hdr-subviews-independent-v1"
HISTORICAL_SHA = "46d00d0750658b1f3a1b3864e8da5c4fdd6d4884a15d91209424df8fe824fe78"
MODES = ("full1", "full4")
EXPECTED = {
    f"{mode}-{scenario}-{tile}-target.rgba"
    for mode in MODES
    for scenario in ("identity", "translated-roll", "foreground", "exposure")
    for tile in ("nw", "ne", "sw", "se")
} | {
    f"{mode}-{name}.rgba"
    for mode in MODES
    for name in (
        "pole-north-target", "pole-south-target", "optical-target",
        "optical-sky-only", "cache-target",
    )
}
assert len(EXPECTED) == 42


def digest(b):
    return hashlib.sha256(b).hexdigest()


def arm(path, phase):
    receipt = json.loads((path / "primary.json").read_bytes())
    expected_rc = 101 if phase == "baseline" else 0
    assert receipt["schema"] == GUARD_SCHEMA
    assert receipt["backend"] == "gpu" and receipt["phase"] == phase
    assert receipt["classification"] == (
        "confirmed_documented_offaxis_profile_gap" if expected_rc else
        "confirmed_offaxis_profile_applied"
    )
    assert receipt["exit"] == expected_rc == int((path / "actual.exit").read_text())
    assert int((path / "primary.exit").read_text()) == 0
    assert receipt["actual_log_sha256"] == digest((path / "actual.log").read_bytes())
    assert receipt["raw_count"] == 194
    assert set(receipt["modes"]) == set(MODES)
    for mode in MODES:
        assert receipt["modes"][mode] == {
            "desired": 20, "controls": 16, "gaps": 20 if expected_rc else 0,
            "rgba_files": 97, "depth_files": 0,
        }
    assert len(receipt["adapters"]) == 2
    for mode, samples, adapter in zip(MODES, (1, 4), receipt["adapters"]):
        assert adapter.startswith(f"mode={mode} tier=WebGpuFull samples={samples} ")
        assert "backend: Vulkan" in adapter and "device_type: Cpu" in adapter
        assert "llvmpipe" in adapter.lower() or "lavapipe" in adapter.lower()
    raw = {}
    for p in sorted((path / "raw").iterdir()):
        assert p.is_file() and not p.is_symlink() and p.suffix == ".rgba", p
        b = p.read_bytes()
        assert len(b) in (8, 36, 4096, 16384), p
        raw[p.name] = b
    assert len(raw) == 194 and EXPECTED <= raw.keys()
    assert {k: digest(v) for k, v in raw.items()} == receipt["raw_sha256"]
    return receipt, raw


def delta(before, after):
    assert before.keys() == after.keys()
    rows = {}
    for n in sorted(before):
        a, b = before[n], after[n]
        assert len(a) == len(b), n
        if a == b:
            continue
        d = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
        rows[n] = {
            "channel_bytes": len(d),
            "pixels": len({i // 4 for i, _, _ in d}),
            "max_abs_delta": max(abs(x - y) for _, x, y in d),
            "channels": sorted({i % 4 for i, _, _ in d}),
            "before_sha256": digest(a),
            "after_sha256": digest(b),
        }
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--old", type=Path, required=True)
    p.add_argument("--new", type=Path, required=True)
    p.add_argument("--historical", type=Path, required=True)
    p.add_argument("--repeat", type=Path)
    p.add_argument("--receipt", type=Path, required=True)
    a = p.parse_args()
    hist_bytes = a.historical.read_bytes()
    assert digest(hist_bytes) == HISTORICAL_SHA
    hist = json.loads(hist_bytes)
    assert hist["schema"] == "tria-r61-hdr-offaxis-baseline-raw-map-v1"
    assert hist["source"] == "8c0c4d623ed6c1dd860c270f3580a8ff2d8ce9ea"
    assert hist["source_tree"] == "384df5d9c409431109e038df1e5118f3842a5572"
    h = hist["backends"]["gpu"]
    assert h["archive_sha256"] == "c5cd486adb67bb3e84a6c5afd80878119a4b36860a8524c4486e6579a7e914fa"
    old, before = arm(a.old, "baseline")
    new, after = arm(a.new, "corrected")
    assert old["adapters"] == new["adapters"]
    assert h["raw_sha256"].keys() == before.keys() == after.keys()
    rows = delta(before, after)
    actual = set(rows)
    required = EXPECTED
    unexpected = sorted(actual - required)
    missing = sorted(required - actual)
    passed = not unexpected and not missing
    receipt = {
        "schema": "tria-r61-hdr-same-runner-pair-v1",
        "scope": "Actual software Vulkan same-runner old101/new0, exact raw byte comparison. No physical GPU or cross-host byte claim.",
        "adapters": old["adapters"],
        "old_primary_sha256": digest((a.old / "primary.json").read_bytes()),
        "new_primary_sha256": digest((a.new / "primary.json").read_bytes()),
        "historical_map_sha256": HISTORICAL_SHA,
        "historical_old_changed": sorted(n for n, b in before.items() if digest(b) != h["raw_sha256"][n]),
        "historical_new_changed": sorted(n for n, b in after.items() if digest(b) != h["raw_sha256"][n]),
        "raw_count": len(before),
        "unchanged_rgba": len(before) - len(rows),
        "required_changed_rgba": len(required),
        "actual_changed_rgba": len(rows),
        "unexpected_changed": unexpected,
        "required_change_missing": missing,
        "exact_same_runner_parity": passed,
        "raw_delta": rows,
    }
    if a.repeat is not None:
        rep, repeat = arm(a.repeat, "baseline")
        assert rep["adapters"] == old["adapters"]
        aa = delta(before, repeat)
        receipt["diagnostic_a_a"] = {
            "repeat_primary_sha256": digest((a.repeat / "primary.json").read_bytes()),
            "exact": not aa,
            "raw_delta": aa,
        }
    a.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print("R61_HDR_PAIRED", json.dumps({
        "passed": passed, "raw": len(before), "unchanged": len(before)-len(rows),
        "required_changed": len(required), "actual_changed": len(rows),
        "unexpected": unexpected, "missing": missing,
    }, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
