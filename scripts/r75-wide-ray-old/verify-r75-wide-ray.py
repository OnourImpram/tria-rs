#!/usr/bin/env python3
"""Strict R75 actual native old runtime red and corrected green evidence."""
import argparse
import collections
import hashlib
import json
import pathlib
import re

H = lambda b: hashlib.sha256(b).hexdigest()
MODEL = "99ee9aa5420887cff9bca4145c6849a46fff5f351df9381bef824e5d4f92c427"
MARKER = r"R75 (?:direct|mesh|controls) [^\r\n]+"
CONTRACT = {
    "r75_bruteforce_selects_true_nearer_triangle_before_narrowing": "brute-ranking",
    "r75_near_first_preserves_selected_attributes_and_true_point": "near-first-point",
    "r75_split_bvh_selects_true_nearer_triangle_before_narrowing": "bvh-ranking",
    "r75_widened_direct_point_on_near_layer": "direct-point",
}
SPATIAL = {
    "all_shapes_have_outward_winding_visible_seams_and_nondegenerate_faces",
    "bounds_hierarchy_prunes_far_groups_and_ignores_invalid_callback_distances",
    "bvh_group_pairs_match_filtered_unrestricted_traversal",
    "bvh_matches_brute_force_for_seeded_oblique_rays_hit_and_miss",
    "dimensions_and_tessellation_are_checked_before_allocation",
    "precise_bvh_entry_orders_true_parameters_and_prunes_far_branches",
    "ties_empty_mesh_and_transformed_hit_coordinates_are_stable",
    "tiny_triangles_and_near_parallel_slabs_are_not_discarded",
    "transformed_bounds_cover_all_corners_and_reject_projection",
    "vertex_attributes_are_preserved_and_all_finite_even_outside_the_index_buffer",
    "webgpu_frustum_uses_zero_near_depth_and_conservative_boxes",
}
DIGEST = {
    "old": "b16c198d2cf76b04077b17c3cceea15b83b829ef9a2697302b6cf94d82f1ddaa",
    "corrected": "aa1f68b63a755d7f6063f81a45818dc6b0467b6b04e2cfac6f1e3cae2fc098a7",
}


def summary(s, target, n, failed):
    assert len(re.findall(r"(?m)^\s*Running tests/" + re.escape(target) + r"\.rs \(", s)) == 1
    assert re.findall(r"(?m)^running (\d+) tests?\s*$", s) == [str(n)]
    assert re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out", s) == [
        ("FAILED" if failed else "ok", str(n - failed), str(failed), "0", "0", "0")
    ]
    assert not re.search(r"(?m)^error\[E\d+\]:", s) and "could not compile" not in s


def runtime(raw, phase, model):
    s = raw.decode()
    groups = model["cases_by_test"]
    assert len(groups) == 7 and set(CONTRACT) == set(model["predicted_old_failed_tests"])
    assert set(groups) == set(model["predicted_old_failed_tests"]) | set(model["predicted_old_healthy_tests"])
    red = set(CONTRACT) if phase == "old" else set()
    n = len(groups)
    summary(s, "r75_wide_ray_nearest", n, len(red))
    heads = list(re.finditer(r"(?m)^test (r75_[a-z0-9_]+) \.\.\. ", s))
    assert collections.Counter(m[1] for m in heads) == collections.Counter(groups.keys())
    assert len(re.findall(r"(?m)^test .+? \.\.\. ", s)) == n
    observed = {}
    panics = []
    statuses = []
    for i, m in enumerate(heads):
        name = m[1]
        b = s[m.start():heads[i + 1].start() if i + 1 < n else len(s)]
        actual = re.findall(MARKER, b)
        expected = [r[phase] for r in groups[name]]
        assert actual == expected, (name, actual, expected)
        failed = name in red
        status = "FAILED" if failed else "ok"
        assert re.findall(r"(?m)^(ok|FAILED)$", b) == [status]
        statuses.append([name, status])
        observed[name] = actual
        d = re.findall(
            r"(?m)^thread '([^']+)'[^\n]* panicked at ([^:\n]+):(\d+):(\d+):\s*\n(R75_CONTRACT [a-z-]+)\s*$", b
        )
        if failed:
            assert len(d) == 1 and d[0][0] == name
            source = d[0][1].replace("\\", "/")
            assert source.endswith("crates/tria-geometry/tests/r75_wide_ray_nearest.rs")
            assert d[0][4] == "R75_CONTRACT " + CONTRACT[name]
            panics.append({"test": name, "source": source, "line": int(d[0][2]), "column": int(d[0][3]), "message": d[0][4]})
        else:
            assert not d and "panicked at" not in b and "R75_CONTRACT" not in b
    rows = sorted(r for group in observed.values() for r in group)
    assert len(rows) == len(set(rows)) == 26 and rows == sorted(re.findall(MARKER, s))
    digest = H("\n".join(rows).encode())
    assert digest == DIGEST[phase]
    assert len(re.findall(r"(?m)^thread .* panicked at ", s)) == len(red)
    errors = re.findall(r"(?m)^error:.*$", s)
    if red:
        assert len(panics) == len(red)
        assert len(re.findall(r"(?m)^failures:\s*$", s)) == 2
        assert set(re.findall(r"(?m)^    (r75_[a-z0-9_]+)\s*$", s)) == red
        assert len(errors) == 1 and "test failed, to rerun pass" in errors[0] and "r75_wide_ray_nearest" in errors[0]
    else:
        assert not errors and not re.search(r"(?m)^failures:", s)
    return {
        "tests": n,
        "passed": n - len(red),
        "failed": len(red),
        "ignored": 0,
        "markers": len(rows),
        "marker_sha256_sorted_no_terminal_lf": digest,
        "marker_rows": rows,
        "marker_rows_by_test": observed,
        "named_statuses": sorted(statuses),
        "expected_runtime_assertion_failures": sorted(panics, key=lambda x: x["test"]),
        "raw_bytes": len(raw),
        "raw_sha256": H(raw),
    }


def spatial(raw):
    s = raw.decode()
    summary(s, "spatial", 11, 0)
    named = re.findall(r"(?m)^test ([a-z0-9_]+) \.\.\. (ok)$", s)
    assert len(named) == 11 and {n for n, v in named} == SPATIAL
    assert len(re.findall(r"(?m)^test .+? \.\.\. ", s)) == 11
    assert not re.search(r"(?m)^error:|^failures:|panicked at|^R75 ", s)
    return {"passed": 11, "failed": 0, "ignored": 0, "named_statuses": sorted(map(list, named)), "raw_bytes": len(raw), "raw_sha256": H(raw)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase", choices=("old", "corrected"), required=True)
    p.add_argument("--dir", type=pathlib.Path, required=True)
    p.add_argument("--out", type=pathlib.Path, required=True)
    a = p.parse_args()
    e = a.dir
    raw = (e / "analytic.json").read_bytes()
    assert H(raw) == MODEL
    model = json.loads(raw)
    assert model["classification"] == "independent_Fraction_plane_barycentric_IEEE_f32_predictions_no_native_runtime"
    profiles = {}
    for mode in ("debug", "release"):
        exitcode = 101 if a.phase == "old" else 0
        assert (e / f"{mode}-current.exit").read_bytes() == f"{exitcode}\n".encode()
        result = runtime((e / f"{mode}-current.log").read_bytes(), a.phase, model)
        result["actual_exit"] = exitcode
        assert (e / f"{mode}-spatial.exit").read_bytes() == b"0\n"
        prior = spatial((e / f"{mode}-spatial.log").read_bytes())
        prior["actual_exit"] = 0
        profiles[mode] = {"target": result, "retained_spatial": prior}
    for k in ("marker_rows", "marker_rows_by_test", "named_statuses", "expected_runtime_assertion_failures"):
        assert profiles["debug"]["target"][k] == profiles["release"]["target"][k]
    assert profiles["debug"]["retained_spatial"]["named_statuses"] == profiles["release"]["retained_spatial"]["named_statuses"]
    result = {
        "classification": "actual_old_native_widened_ray_point_and_ranking_runtime_red_confirmed" if a.phase == "old" else "actual_corrected_native_widened_ray_point_and_ranking_pass",
        "phase": a.phase,
        "analytic_sha256": MODEL,
        "profiles": profiles,
        "scope": "Object-space direct triangle and nearest MeshData/MeshBvh ray hit, exact represented layered planes, true tie, hit attributes and retained spatial tests. No world affine/deformed, scene draw/picking, arbitrary exact arithmetic, allocation, hardware or performance claim follows from these raw fixtures.",
    }
    a.out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()
