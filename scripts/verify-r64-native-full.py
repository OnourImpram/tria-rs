#!/usr/bin/env python3
"""Preserve actual R64 full runtime logs; derive only exact R63 prior validation views."""
import argparse
import hashlib
import json
import re
from pathlib import Path

P = Path
H = lambda b: hashlib.sha256(b).hexdigest()
D = lambda rows: H("\n".join(sorted(rows)).encode())
R63_GUARD_SHA = "8ad7caa7540d061dc39c6ee975da3dc3e691c6f71f4be47ad0dd5a12f5ceb2ff"
R62_MARKER = r'R(?:[1-5]\d|60|61|62|[1-9])[_ /][^\n]+'
R63_MARKER = r'R63[_ /][^\n]+'
R64_MARKER = r'R64[_ /][^\n]+'
OLD_MARKERS = (R62_MARKER, R63_MARKER)
SUMMARY = r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
TEST = r'(?m)^test (.+?) \.\.\. [^\n]*$'

# Actual R63 full native V1 debug and release-six original, artifact 17891432734.
# Its corrected product (later source differs only renderer test lint) retained
# these exact inventory/marker digests; do not equate a derived view with runtime.
R63_ACTUAL = {
    "run": 51894718774, "artifact": 17891432734,
    "archive_sha256": "6c6b6a1ccab2d7b4a54e680f7f0cc9b28a3d972fc3791e2ab14e4acf67bf5d11",
}
PRIOR = {
    "debug-full": {
        "counts": [1430, 0, 13, 0, 0], "groups": 268, "named": 267,
        "r62_markers": 6018, "r62_marker_sha": "c8954866675dde341790e48735048361642b9683f64bff76e105b757b40832db",
        "r63_markers": 150, "r63_marker_sha": "63b93d357c5ba6569c061f551c5824d83cd9d2efbda8c1373bccf5eb1817ef58",
        "actual_log_bytes": 1530187, "actual_log_sha": "e70bac7b47d7aeae1e7f27a492a36aa75ce37f9d8a9718fa2358580f60e05b3e",
    },
    "release-six": {
        "counts": [821, 0, 12, 0, 0], "groups": 163, "named": 162,
        "r62_markers": 5588, "r62_marker_sha": "be37337623259699cc785ad4d475e8e0de3e83085f86f367768bf176b29a0d47",
        "r63_markers": 107, "r63_marker_sha": "216919ac249e5d500db256ed65da25fb974a255ddd8b90c04e17c2e095789738",
        "actual_log_bytes": 1405395, "actual_log_sha": "ced972468bb4e2aa4f1602801b9937b7063b2a08247705299039d86c077bf253",
    },
}
# R64 additions are frozen owner fixtures. Static digests derive from strict
# old actual controls and expected corrected marker rows, not actual green.
# Dynamic STL facade GLB bytes and valid blocker intensity need owner receipts.
TARGETS = {
    ("tria-render", "tests/r64_cpu_world_clip_legacy.rs"):
        ("r64-world-clip-legacy", True, 1, 16, "8839b1b20fe0d1a70f4933b80ba35a44f994eab8f75b4889e970799a6ce218c0",
         ["r64_legacy_world_cutaway_gap"]),
    ("tria-render", "tests/r64_cpu_world_clip_desired.rs"):
        ("r64-world-clip-desired", True, 1, 26, "3442402b866225eca03e603f68191d0563f22ab9406efe37a80426c6cf578969",
         ["r64_desired_world_cutaway_profile"]),
    ("tria-render", "tests/r64_cpu_world_clip_varying_legacy.rs"):
        ("r64-world-clip-varying-legacy", True, 1, 1, "cc7ab22a4db016e74e57d21ed0c747e91861eeef695ef20c15834a5ed6fbe9f4",
         ["r64_legacy_world_cutaway_varying_w_gap"]),
    ("tria-render", "tests/r64_cpu_world_clip_varying_desired.rs"):
        ("r64-world-clip-varying-desired", True, 1, 1, "693f53f0ba2160b75f4cec493311a4ed3a4185efad0e53194a3a73e546964f5d",
         ["r64_desired_world_cutaway_varying_w_continuity"]),
    ("tria-physics", "tests/r64_primitive_overlap_legacy.rs"):
        ("r64-primitive-overlap-legacy", True, 2, 30, "38111866e3c52b84f035bf7b56e9ccc3de6d76a262f9f326ee5d56ab5b63a4b9",
         ["r64_legacy_analytic_closed_primitive_reference_and_aabb_false_positives",
          "r64_legacy_trigger_snapshot_and_directional_sensor_exclusion"]),
    ("tria-physics", "tests/r64_primitive_overlap.rs"):
        ("r64-primitive-overlap-desired", True, 3, 32, "bdb92a2671b5cfc4939ff64033c584efce5844016ec4971a00d671e42ebdaa33",
         ["r64_primitive_overlap_exact_closed_volume_and_translated_controls",
          "r64_primitive_overlap_roles_filters_and_immediate_pose_edits",
          "r64_primitive_overlap_invalid_domain_and_trigger_state"]),
    ("tria-physics", "tests/r64_primitive_overlap_wide_exact.rs"):
        ("r64-primitive-overlap-wide", True, 2, 2, "b3e48e25a6b7a409d1aab8bae99425081b7df860fd65f6ebfa3ea871aab6385c",
         ["r64_primitive_overlap_wide_spherical_exact_orthogonal_and_axial_boundary",
          "r64_primitive_overlap_wide_spherical_exact_combined_radius_residual"]),
    ("tria-geometry", "tests/r64_stl_facet_colors.rs"):
        ("r64-stl-geometry", True, 6, 13, "35daebea1f7605084f7097d7e5ee2722e9d0a9641be7b907f9d3279c89092971",
         ["r64_prior_unmarked_and_incomplete_binary_records", "r64_prior_ascii_and_malformed_counts",
          "r64_desired_header_default_and_linear_facet_colors", "r64_desired_color_seam_and_same_color_weld",
          "r64_desired_complete_boundary_last_marker_and_trailing",
          "r64_desired_degenerate_zero_alpha_color_and_selected_limits"]),
    ("tria", "tests/r64_stl_facet_colors.rs"):
        ("r64-stl-facade", False, 2, 4, None,
         ["r64_prior_stl_plain_cpu_and_glb", "r64_desired_stl_rgb_cpu_and_glb"]),
    ("tria-render", "tests/r64_ssao_absent_depth.rs"):
        ("r64-ssao-cpu", True, 2, 29, None,
         ["r64_ssao_absent_depth_analytic", "actual_ssao_absent_depth_cpu"]),
}
PRIVATE_KEY = ("tria-render", "unittests src/lib.rs")
PRIVATE = "world_clip::tests::widened_halfspace_and_coplanar_perspective_weights"
# Original R64 old SSAO CPU artifact: exact owner archive SHA below.
# 24 row markers and two independent analytic markers remain exactly invariant.
SSAO_STABLE_SHA = "2cc75a3995484ffdd5ac49486e9cfea1d0b60c7ae5029745096b7b06ccc99e17"
SSAO_OLD_ARCHIVE_SHA = "df0b994ecdf9814dc36963624fc34f15c8dbc56b70c2e0cd37eb381eac9dcc2d"

def validate_ssao(rows):
    stable = [r for r in rows if r.startswith(("R64_SSAO_ROW ", "R64_SSAO_ANALYTIC "))]
    assert len(stable) == 26 and sum(r.startswith("R64_SSAO_ROW ") for r in stable) == 24
    assert D(stable) == SSAO_STABLE_SHA
    scopes = []
    for r in rows:
        if r.startswith("R64_SSAO_SCOPE "):
            m = re.fullmatch(r"R64_SSAO_SCOPE mode=(cpu1|cpu4) rows=12 old=false complete_cold_exact=true dark_roi=0 max_dark=0 positive_roi=(\d+) positive_max=(\d+) controls_exact=true", r)
            assert m, r
            positive, maximum = int(m[2]), int(m[3])
            assert 400 <= positive <= 576 and 16 <= maximum <= 255, r
            scopes.append((m[1], positive, maximum))
    assert len(scopes) == 2 and {m for m,_,_ in scopes} == {"cpu1","cpu4"}
    assert scopes[0][1:] == scopes[1][1:]
    assert rows.count("R64_SSAO_DONE backend=cpu rows=24 red=0 workers_exact=true") == 1

def validate_stl_facade(rows):
    # Actual original old fixture was independently audited. All prior rows and
    # baked-reference region counts remain fixed. Colored GLB byte length is
    # dynamic until genuinely observed; the owner strict guard still binds it.
    assert set(rows) >= {
        "R64 prior STL CPU coverage=2701 GLB bytes=1560 vertices=6 indices=12 colors=false color_diff=0 depth_diff=0",
        "R64 desired baked reference RGB pixels=1369/666/666 prior_plain_diff=2701",
        "R64 STL facade probe: vertices=10 indices=12 colors=true color_diff=0",
    }
    assert len([r for r in rows if re.fullmatch(
        r"R64 exact STL CPU RGB pixels=1369/666/666 GLB bytes=[1-9]\d* vertices=10 indices=12 color_diff=0 depth_diff=0", r)]) == 1

def validate_target(key, body, spec):
    name, _, passed, markers, digest, names = spec
    assert re.findall(SUMMARY, body) == [("ok", str(passed), "0", "0", "0", "0")], key
    assert sorted(re.findall(TEST, body)) == sorted(names), key
    assert all(not re.findall(p, body) for p in OLD_MARKERS), key
    rows = re.findall(R64_MARKER, body)
    assert len(rows) == markers, (key, len(rows), markers)
    if digest is not None:
        assert D(rows) == digest, (key, D(rows), digest)
    elif name == "r64-ssao-cpu":
        validate_ssao(rows)
    elif name == "r64-stl-facade":
        validate_stl_facade(rows)
    else:
        raise AssertionError(name)
    return rows

def prior_private_block(body):
    match = re.findall(r"(?m)^test " + re.escape(PRIVATE) + r" \.\.\. ok\n", body)
    assert len(match) == 1 and not re.findall(R64_MARKER, body)
    previous = body.replace(match[0], "", 1)
    running = re.findall(r"(?m)^running (\d+) tests\n", body)
    assert len(running) == 1 and int(running[0]) > 1
    n = int(running[0])
    previous = previous.replace(f"running {n} tests\n", f"running {n-1} tests\n", 1)
    result = re.findall(SUMMARY, body)
    assert len(result) == 1 and result[0][0] == "ok" and int(result[0][1]) > 1
    assert (result[0][2], result[0][4], result[0][5]) == ("0", "0", "0")
    # Preserve the existing ignored opt-in renderer timing tests exactly.
    passed = int(result[0][1])
    previous = previous.replace(f"test result: ok. {passed} passed;", f"test result: ok. {passed-1} passed;", 1)
    assert len(re.findall(TEST, previous)) == len(re.findall(TEST, body)) - 1
    assert all(re.findall(p, previous) == re.findall(p, body) for p in OLD_MARKERS)
    # Explicitly retain the already accepted R63 private lightmap test.
    assert re.findall(r"(?m)^test baked_lightmap::tests::r63_baked_lightmap_transform_domain \.\.\. ok\n", previous) == [
        "test baked_lightmap::tests::r63_baked_lightmap_transform_domain ... ok\n"]
    return previous

def main():
    p=argparse.ArgumentParser()
    p.add_argument("log",type=P)
    p.add_argument("exit",type=P)
    p.add_argument("--profile",choices=tuple(PRIOR),required=True)
    p.add_argument("--extract",type=P,required=True)
    p.add_argument("--prior-view",type=P,required=True)
    p.add_argument("--receipt",type=P,required=True)
    p.add_argument("--r63-guard",type=P,required=True)
    a=p.parse_args()
    assert a.log.resolve()!=a.prior_view.resolve()
    assert a.exit.read_bytes()==b"0\n"
    guard=a.r63_guard.read_bytes()
    assert H(guard)==R63_GUARD_SHA
    ns={"__name__":"retained_r63"}
    exec(compile(guard,str(a.r63_guard),"exec"),ns)
    counts,split=ns["counts"],ns["split"]
    raw=a.log.read_bytes();s=raw.decode()
    release=a.profile=="release-six"; label="release" if release else "debug"
    prior=PRIOR[a.profile]
    expect={k:v for k,v in TARGETS.items() if not release or v[1]}
    new_count=sum(t[2] for t in expect.values())+1
    new_markers=sum(t[3] for t in expect.values())
    assert (new_count,len(expect),new_markers)==((20,9,150) if release else (22,10,154))
    full_counts,full_groups=counts(s)
    wanted=prior["counts"].copy();wanted[0]+=new_count
    assert full_counts==wanted and full_groups==prior["groups"]+len(expect),(full_counts,full_groups)
    prefix,blocks,order=split(s)
    assert len(blocks)==prior["named"]+len(expect)
    assert (set(expect)|{PRIVATE_KEY})<=set(blocks)
    all_new=re.findall(R64_MARKER,s);assert len(all_new)==new_markers
    r62_rows,r63_rows=(re.findall(p,s) for p in OLD_MARKERS)
    assert (len(r62_rows),D(r62_rows))==(prior["r62_markers"],prior["r62_marker_sha"])
    assert (len(r63_rows),D(r63_rows))==(prior["r63_markers"],prior["r63_marker_sha"])
    a.extract.mkdir(parents=True,exist_ok=True)
    receipts={};seen_new=[];parts=[prefix]
    for k in order:
        body=blocks[k]
        if k in expect:
            name=expect[k][0]
            rows=validate_target(k,body,expect[k]);seen_new+=rows
            data=body.encode();out=a.extract/f"{label}-{name}.log";out.write_bytes(data)
            assert raw.count(data)==1
            receipts[name]={"passed":expect[k][2],"markers":len(rows),"marker_sha":D(rows),
                "raw_bytes":len(data),"raw_sha":H(data),"independent_owner_guard_required":True}
        elif k==PRIVATE_KEY:
            data=body.encode();out=a.extract/f"{label}-r64-world-clip-private-lib.log";out.write_bytes(data)
            assert raw.count(data)==1
            receipts["r64-world-clip-private"]={"passed_delta":1,"exact_new_test":PRIVATE,"raw_bytes":len(data),"raw_sha":H(data)}
            parts.append(prior_private_block(body))
        else:
            assert not re.findall(R64_MARKER,body),k
            parts.append(body)
    assert sorted(seen_new)==sorted(all_new)
    old="".join(parts);old_raw=old.encode()
    assert counts(old)==(prior["counts"],prior["groups"])
    assert len(split(old)[1])==prior["named"]
    assert not re.findall(R64_MARKER,old)
    assert re.findall(R62_MARKER,old)==r62_rows and re.findall(R63_MARKER,old)==r63_rows
    assert a.log.read_bytes()==raw
    a.prior_view.write_bytes(old_raw)
    result={"schema":"tria-r64-native-full-exact-prior-view-v1","profile":a.profile,
        "classification":"exact_r63_prior_and_r64_named_inventory",
        "actual_raw_sha256":H(raw),"actual_raw_bytes":len(raw),"actual_exit":0,
        "full_counts":full_counts,"full_groups":full_groups,"full_named":len(blocks),
        "new_passed":new_count,"new_markers":new_markers,"new_marker_sha":D(all_new),"new_targets":receipts,
        "prior_actual":R63_ACTUAL,"prior_actual_log_sha256":prior["actual_log_sha"],"prior_actual_log_bytes":prior["actual_log_bytes"],
        "prior_view_sha256":H(old_raw),"prior_view_bytes":len(old_raw),"prior_counts":prior["counts"],
        "prior_groups":prior["groups"],"prior_named":prior["named"],
        "prior_r62_marker_count":len(r62_rows),"prior_r62_marker_sha":D(r62_rows),
        "prior_r63_marker_count":len(r63_rows),"prior_r63_marker_sha":D(r63_rows),
        "retained_r63_guard_sha256":H(guard),
        "scope":"Derived R63 validation view, not a historical or independently executed runtime. Exact R64 new target blocks and one private test removed; original R64 actual log and extracted full blocks retained. Unmodified R63 inventory/guards must pass on this derived view."}
    a.receipt.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="new_targets"},sort_keys=True))

if __name__=="__main__":
    main()
