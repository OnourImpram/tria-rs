#!/usr/bin/env python3
"""Verify retained optional-feature bounds and feature-disabled actual libtest captures."""
import argparse
import hashlib
import json
import re
from pathlib import Path

TESTS = {
    "forged_inflated_lengths_are_rejected_before_rgba_or_gpu_load",
    "legacy_supercompressed_zero_dfd_planes_are_still_supported",
    "malformed_header_table_and_metadata_fail_closed",
    "raw_zstd_and_zlib_keep_exact_rgba_and_mip_tail",
    "real_basis_and_uastc_mip_chains_transcode_to_all_supported_targets",
    "valid_large_source_still_rejects_tight_dimensions_and_pixels",
    "zero_level_count_for_uncompressed_source_keeps_single_stored_level",
}

def need(ok, diagnostic):
    if not ok:
        raise ValueError(diagnostic)

def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def verify(raw, expected):
    need(raw["exit"] == b"0\n", "exact zero cargo exit")
    stdout = raw["stdout"].decode("utf-8")
    stderr = raw["stderr"].decode("utf-8")
    names = re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. (ok|FAILED|ignored)$", stdout)
    need(len(names) == len(expected) and {name for name, _ in names} == expected
         and all(result == "ok" for _, result in names), "exact retained case names and terminals")
    need(re.findall(r"(?m)^running (\d+) tests?$", stdout) == [str(len(expected))],
         "exact retained target inventory")
    terminal = re.findall(
        r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
        r"(\d+) measured; (\d+) filtered out; finished in [0-9.]+s$", stdout
    )
    need(terminal == [("ok", str(len(expected)), "0", "0", "0", "0")],
         "exact retained result inventory")
    need(not re.search(r"(?m)^error(?:\[[A-Z0-9]+\])?:", stderr)
         and "panicked at" not in stderr + stdout and "R71_KTX_ORIENTATION_" not in stdout,
         "no hidden errors/unexpected orientation markers")
    return {"test_names": sorted(expected), "result": len(expected),
            "raw": {k: digest(v) for k, v in raw.items()}}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    reports = {}
    for profile in ("debug", "release"):
        for case, expected in (("bounds", TESTS), ("feature_off", set())):
            label = f"{case}-{profile}"
            raw = {kind: (args.log_dir / f"{label}.{kind}").read_bytes()
                   for kind in ("stdout", "stderr", "exit")}
            reports[label] = verify(raw, expected)
    args.out.write_text(json.dumps({
        "classification": "actual_retained_ktx2_bounds_and_default_feature_off",
        "retainedPass": 14, "featureOffTests": 0, "profiles": reports,
    }, sort_keys=True, indent=2) + "\n")

if __name__ == "__main__":
    main()
