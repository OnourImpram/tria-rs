#!/usr/bin/env python3
"""Classify only exact native R59 fixture outcomes; unrelated failures fail closed."""
import json
import re
import sys
from pathlib import Path

positive = {
    "r59_prior_baked_geometry_is_nonvacuous_and_flattens",
    "r59_prior_ordinary_nodes_accept_same_override_values",
    "r59_prior_instancing_without_overrides_retains_rest_and_exact_budget",
    "r59_prior_shared_animation_aliases_and_default_rest",
    "r59_prior_malformed_weight_count_and_skin_rejected",
}
red = {
    "r59_desired_shared_override_legacy_json_graph": "legacy JSON admission",
    "r59_desired_shared_override_filter_aware_glb_render_and_roundtrip": "filter-aware GLB admission",
    "r59_desired_shared_override_clip_switch_rest_and_gpu_weights": "shared animation load",
    "r59_desired_shared_override_budget_charges_generated_values": "exact sample budget admission",
}
expected = positive | set(red)
mode, log, rc_file = sys.argv[1:]
assert mode in {"baseline", "corrected"}
s = Path(log).read_text()
rc = int(Path(rc_file).read_text().strip())
starts = list(re.finditer(r"(?m)^test (r59_\w+) \.\.\. ", s))
assert len(starts) == len(expected)
assert {m[1] for m in starts} == expected
assert len({m[1] for m in starts}) == len(starts)
rows = {}
for i, m in enumerate(starts):
    block = s[m.end(): starts[i+1].start() if i+1<len(starts) else s.index("\ntest result:",m.end()) if "\ntest result:" in s[m.end():] else len(s)]
    # libtest emits status as its own line with --nocapture and one thread.
    status = re.search(r"(?m)^(ok|FAILED)$", block)
    if status is None:
        status = re.match(r"(ok|FAILED)\b", block)
    assert status is not None, (m[1], block)
    status = status[1]
    rows[m[1]] = {"status": status, "markers": re.findall(r"(?m)^R59 [^\n]+", block)}
    # The first stdout may be attached to the test start line; recover it too.
    if block.startswith("R59 "):
        first = block.splitlines()[0]
        if first not in rows[m[1]]["markers"]:
            rows[m[1]]["markers"].insert(0, first)
    if mode == "baseline" and m[1] in red:
        assert status == "FAILED", (m[1], block)
        diagnostic = f'R59 desired {red[m[1]]}: Unsupported("per-instance skin or morph weights")'
        assert diagnostic in block, (m[1], block)
        assert block.count("panicked at") == 1, (m[1], block)
        rows[m[1]]["cause"] = diagnostic
    else:
        assert status == "ok" and "panicked at" not in block, (m[1],block)
if mode == "baseline":
    assert rc == 101
    assert re.search(r"test result: FAILED\. 5 passed; 4 failed; 0 ignored; 0 measured; 0 filtered out",s)
    assert s.count("panicked at") == 4
else:
    assert rc == 0
    assert re.search(r"test result: ok\. 9 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out",s)
    assert "panicked at" not in s
all_markers = [m for row in rows.values() for m in row["markers"]]
assert any(re.search(r"R59 prior independent desired_vs_default pixel differences=[1-9]\d*",m) for m in all_markers)
for label in ("baked reference GLB","ordinary node overrides","instance defaults", "shared authored animation","clip switch rest fallback","GPU mode to baked CPU"):
    match = [m for m in all_markers if f"R59 shared {label} coverage=" in m]
    assert match and all(re.search(r"coverage=[1-9]\d+ color_diff=0 depth_diff=0",m) for m in match),label
assert "R59 prior malformed array lengths and valid skin+EXT unsupported" in all_markers
assert "R59 shared retained source channel one and GPU mode weight vectors exact overrides=false" in all_markers
if mode == "corrected":
    for label in ("shared explicit rest","flattened shared explicit rest GLB"):
        assert any(re.search(rf"R59 shared {label} coverage=[1-9]\d+ color_diff=0 depth_diff=0",m) for m in all_markers)
    assert "R59 shared retained source channel one and GPU mode weight vectors exact overrides=true" in all_markers
    assert any(m.startswith("R59 shared exact sample budget 14 and rejecting 13; encoded bytes ") for m in all_markers)
print(json.dumps({"classification": "confirmed_guarded_compatibility_gap" if mode=="baseline" else "confirmed_guarded_corrected","mode":mode, "exit":rc,"rows":rows,"marker_count":len(all_markers)}, indent=2, sort_keys=True))
