#!/usr/bin/env python3
"""R61 corrected HDR raw digest binding to the independently audited actual baseline."""
import argparse
import hashlib
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--baseline", type=Path, required=True)
ap.add_argument("--corrected", type=Path, required=True)
ap.add_argument("--backend", choices=["cpu", "gpu"], required=True)
ap.add_argument("--receipt", type=Path, required=True)
args = ap.parse_args()
H = lambda b: hashlib.sha256(b).hexdigest()
base = json.loads(args.baseline.read_bytes())
assert base["schema"] == "tria-r61-hdr-offaxis-baseline-raw-map-v1"
assert base["source"] == "8c0c4d623ed6c1dd860c270f3580a8ff2d8ce9ea"
assert base["source_tree"] == "384df5d9c409431109e038df1e5118f3842a5572"
old = base["backends"][args.backend]
assert old["archive_sha256"] == (
    "abf06f5660870e479816695a6c4d62f10de3a0decb823b44b2de0b8b8b74f074"
    if args.backend == "cpu" else "c5cd486adb67bb3e84a6c5afd80878119a4b36860a8524c4486e6579a7e914fa"
)
new = json.loads(args.corrected.read_bytes())
assert new["schema"] == "tria-r61-native-offaxis-hdr-subviews-independent-v1"
assert new["backend"] == args.backend and new["phase"] == "corrected"
assert new["classification"] == "confirmed_offaxis_profile_applied" and new["exit"] == 0
before, after = old["raw_sha256"], new["raw_sha256"]
assert before.keys() == after.keys() and len(before) == 194
modes = ("cpu",) if args.backend == "cpu" else ("full1", "full4")
expected_changed = {
    f"{mode}-{scenario}-{tile}-target.rgba"
    for mode in modes
    for scenario in ("identity", "translated-roll", "foreground", "exposure")
    for tile in ("nw", "ne", "sw", "se")
}
expected_changed |= {
    f"{mode}-{name}.rgba"
    for mode in modes
    for name in ("pole-north-target", "pole-south-target", "optical-target", "optical-sky-only", "cache-target")
}
assert expected_changed <= before.keys() and len(expected_changed) == 21 * len(modes)
actual_changed = {k for k in before if before[k] != after[k]}
assert actual_changed == expected_changed, {
    "unexpected_changed": sorted(actual_changed - expected_changed),
    "expected_change_missing": sorted(expected_changed - actual_changed),
}
receipt = {
    "schema": "tria-r61-hdr-offaxis-prior-raw-exact-v1",
    "backend": args.backend,
    "baseline_archive_sha256": old["archive_sha256"],
    "baseline_map_sha256": H(args.baseline.read_bytes()),
    "corrected_guard_sha256": H(args.corrected.read_bytes()),
    "raw_count": len(before),
    "changed_rgba_count": len(actual_changed),
    "unchanged_rgba_count": sum(k.endswith(".rgba") for k in before if k not in actual_changed),
    "unchanged_depth_count": sum(k.endswith(".depth-f32le") for k in before if k not in actual_changed),
    "exact_expected_change_inventory": True,
    "changed": sorted(actual_changed),
}
args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
print(json.dumps(receipt, sort_keys=True))
