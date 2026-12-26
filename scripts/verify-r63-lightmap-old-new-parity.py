#!/usr/bin/env python3
"""R63 exact historical legacy and desired lightmap raw-pair verification."""
import argparse
import hashlib
import json
import struct
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--legacy", type=Path, required=True)
    p.add_argument("--desired", type=Path, required=True)
    p.add_argument("--legacy-receipt", type=Path, required=True)
    p.add_argument("--desired-receipt", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    a = p.parse_args()
    baseline_bytes = a.baseline.read_bytes()
    assert digest(baseline_bytes) == "02d578ee4f6554c3e8a25c3b3428f42ce799a9e6d98fbf036af819335b9578d1"
    baseline = json.loads(baseline_bytes)
    old_differences = baseline["old_differences"]
    old_hashes = baseline["raw_sha256"]
    changed = set(baseline["expected_changed"])
    assert len(old_hashes) == 120 and len(changed) == 22
    assert len(old_differences) == 15 and sum(old_differences.values()) == 10752
    expected_changed = {
        f"{case}-{arm}.rgba"
        for case, count in old_differences.items() if count
        for arm in ("target", "worker")
    }
    assert changed == expected_changed
    legacy_receipt = json.loads(a.legacy_receipt.read_bytes())
    desired_receipt = json.loads(a.desired_receipt.read_bytes())
    assert legacy_receipt["classification"] == "legacy_baked_lightmap_capability_gap"
    assert desired_receipt["classification"] == "explicit_cpu_baked_lightmap_applied"
    assert legacy_receipt["exit"] == desired_receipt["exit"] == 0
    assert legacy_receipt["gap"] == 11 and desired_receipt["gap"] == 0
    assert legacy_receipt["controls"] == desired_receipt["controls"] == 4
    assert legacy_receipt["targets"] == desired_receipt["targets"] == 11
    assert legacy_receipt["rows"] == desired_receipt["rows"] == 15
    assert legacy_receipt["raw_count"] == 120 and desired_receipt["raw_count"] == 164
    assert legacy_receipt["invalid_rows"] == 0 and desired_receipt["invalid_rows"] == 22
    assert legacy_receipt["old_differences"] == desired_receipt["old_differences"] == old_differences

    def read(directory, name):
        path = directory / name
        assert path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        assert len(data) == 16384
        return data

    assert {p.name for p in a.legacy.iterdir()} == set(old_hashes)
    new_names = {p.name for p in a.desired.iterdir()}
    assert set(old_hashes) <= new_names and len(new_names) == 164
    invalid = new_names - set(old_hashes)
    assert len(invalid) == 44
    assert legacy_receipt["raw_sha256"] == old_hashes
    assert set(desired_receipt["raw_sha256"]) == new_names
    observed = set()
    total = 0
    for name, old_hash in old_hashes.items():
        old = read(a.legacy, name)
        new = read(a.desired, name)
        assert digest(old) == old_hash
        assert digest(new) == desired_receipt["raw_sha256"][name]
        if old != new:
            observed.add(name)
            case, arm = name.removesuffix(".rgba").rsplit("-", 1)
            assert arm in ("target", "worker")
            assert new == read(a.desired, f"{case}-reference.rgba")
            assert old == read(a.legacy, f"{case}-old.rgba")
            count = sum(old[i:i+4] != new[i:i+4] for i in range(0, len(old), 4))
            assert count == old_differences[case]
            total += count
    assert observed == changed and total == 2 * 10752
    for name in invalid:
        data = read(a.desired, name)
        assert name.startswith("invalid-")
        if name.endswith(".rgba"):
            assert data == bytes((11,22,33,44)) * 4096
        else:
            assert name.endswith(".depth-f32le")
            assert data == struct.pack("<f", .375) * 4096
        assert digest(data) == desired_receipt["raw_sha256"][name]
    result = {
        "schema":"tria-r63-cpu-baked-lightmap-exact-old-new-v1",
        "classification":"exact_legacy_and_explicit_baked_diffuse",
        "historical_raw_exact":120,
        "desired_main_raw_exact_old":98,
        "desired_target_worker_rgba_changed":22,
        "changed_pixel_occurrences":total,
        "desired_atomic_raw_exact":44,
        "observed_changed":sorted(observed),
        "baseline_map_sha256":digest(baseline_bytes),
        "legacy_receipt_sha256":digest(a.legacy_receipt.read_bytes()),
        "desired_receipt_sha256":digest(a.desired_receipt.read_bytes()),
    }
    a.receipt.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
