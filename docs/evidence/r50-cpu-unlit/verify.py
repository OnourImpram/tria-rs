#!/usr/bin/env python3
"""Replay the public numeric R50 receipt (stdlib only, no rendering required)."""
import collections
import csv
import hashlib
import json
import math
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = ("null", "final-1", "final-2")
CASES = {
    "fill": (1, 1, 2),
    "plain": (1, 1, 2),
    "clipped": (1, 1, 1),
    "posed_reflected": (1, 1, 2),
    "depth_tie_mask_blend": (2, 4, 8),
    "generic_fallbacks": (0, 7, 12),
    "many_glyphs": (1024, 1024, 2048),
    "mixed_lit": (1, 2, 4),
    "shadow_selection": (1, 2, 4),
}
WORKLOADS = {
    ("fill", "320x180"): 8,
    ("fill", "640x360"): 4,
    ("fill", "1024x576"): 2,
    ("many_glyphs", "640x360"): 3,
    ("mixed_lit", "640x360"): 2,
    ("generic_fallbacks", "640x360"): 3,
}


def read(name, header):
    with (HERE / name).open(newline="") as f:
        reader = csv.reader(f)
        assert next(reader) == header
        rows = list(reader)
    assert all(len(row) == len(header) for row in rows)
    return rows


def verify_hashes():
    names = set()
    for line in (HERE / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        assert Path(name).name == name and name not in names
        names.add(name)
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
    assert names == {"README.md", "controls.csv", "timings.csv", "summary.json", "source-map.json", "verify.py"}


def verify_controls(rows):
    all_rows = collections.defaultdict(dict)
    for run, case, workers, size, eligible, draws, tris, coverage, rgba, depth in rows:
        key = (case, workers, size)
        assert key not in all_rows[run]
        assert (int(eligible), int(draws), int(tris)) == CASES[case]
        assert int(coverage) > 8
        assert len(rgba) == len(depth) == 16
        int(rgba, 16)
        int(depth, 16)
        all_rows[run][key] = (eligible, draws, tris, coverage, rgba, depth)
    expected_controls = {(case, w, "129x73") for case in CASES for w in ("1", "4")}
    expected_timing = {(case, "1", size) for case, size in WORKLOADS}
    assert set(all_rows) == {"null-controls", "final-controls", *RUNS}
    for run in ("null-controls", "final-controls"):
        assert set(all_rows[run]) == expected_controls
    for run in RUNS:
        assert set(all_rows[run]) == expected_timing
    assert all_rows["null-controls"] == all_rows["final-controls"]
    assert all_rows["null"] == all_rows["final-1"] == all_rows["final-2"]
    return len(rows)


def verify_timings(rows):
    seen = set()
    blocks = collections.defaultdict(
        lambda: collections.defaultdict(
            lambda: collections.defaultdict(lambda: collections.defaultdict(list))
        )
    )
    for run, case, size, block, slot, route, reps, ns in rows:
        key = (case, size)
        block, slot, reps, ns = map(int, (block, slot, reps, ns))
        assert run in RUNS and key in WORKLOADS and reps == WORKLOADS[key]
        assert 0 <= block < 12 and 0 <= slot < 4 and ns > 0
        identity = (run, key, block, slot)
        assert identity not in seen
        seen.add(identity)
        order = ("generic","candidate","candidate","generic") if block % 2 == 0 else ("candidate","generic","generic","candidate")
        assert route == order[slot]
        blocks[run][key][block][route].append(ns)
    assert seen == {(run,k,b,s) for run in RUNS for k in WORKLOADS for b in range(12) for s in range(4)}
    summary = {}
    for run, workloads in blocks.items():
        result = {}
        for key, group in workloads.items():
            assert all(len(group[b][r]) == 2 for b in range(12) for r in ("generic","candidate"))
            values = {r: [x for b in range(12) for x in group[b][r]] for r in ("generic","candidate")}
            a,b = map(statistics.median,(values["generic"], values["candidate"]))
            ratios = [statistics.mean(group[b]["generic"])/statistics.mean(group[b]["candidate"]) for b in range(12)]
            q = lambda k: sorted(values[k])[math.ceil(.95*len(values[k]))-1]
            result["/".join(key)] = {
                "generic_median_ns": a,
                "candidate_median_ns": b,
                "median_ratio": a/b,
                "generic_p95_batch_average_ns": q("generic"),
                "candidate_p95_batch_average_ns": q("candidate"),
                "paired_block_ratio_median": statistics.median(ratios),
                "paired_blocks_faster": sum(x>1 for x in ratios),
                "paired_blocks": 12,
                "samples_per_route": 24,
                "min_block_ratio": min(ratios),
                "max_block_ratio": max(ratios),
            }
        summary[run] = result
    return summary


def main():
    verify_hashes()
    controls = read("controls.csv",["run","case","workers","size","eligible","draws","triangles","coverage","rgba_fnv64","depth_fnv64"])
    timings = read("timings.csv",["run","case","size","block","slot","route","reps","ns_per_frame"])
    expected = json.loads((HERE / "summary.json").read_text())
    assert verify_controls(controls) == expected["controls"] == 54
    assert len(timings) == expected["rows"] == 864
    assert verify_timings(timings) == expected["runs"]
    # Guard the inventory, not only its summary.
    try:
        verify_timings(timings[:-1])
    except AssertionError:
        pass
    else:
        raise AssertionError("missing sample accepted")
    print("R50 numeric receipt verified: 864 measurements, 54 exact recorded control rows, all summary values reproduced.")


if __name__ == "__main__":
    main()
