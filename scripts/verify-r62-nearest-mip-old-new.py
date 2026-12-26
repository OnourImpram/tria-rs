#!/usr/bin/env python3
"""R62 exact historical legacy/control parity and retained R43 actual test guards."""
import argparse
import hashlib
import itertools
import json
import re
from pathlib import Path

ROOT_RECEIPT = "1076e31b70522670ee6798ce44f571988b239ce08411afb65855484351c25b10"
ROOT_OUTER = "3f6206ad60554efe6ea45098af42e8dac423291f638bdde5629780fcdcd09fa5"
CASES = {
    "repeat-low", "repeat-high", "integer-two", "integer-four", "cap",
    "rho-one", "magnify", "half-below", "half-above", "rect-unrotated",
    "rect-rotated", "mirror", "clamp", "srgb-low", "srgb-high",
    "secondary-emissive", "perspective", "mask",
}
CONTROLS = {"rho-one", "magnify", "half-below", "rect-rotated", "mask"}
EXPECTED_CHANGED = {
    f"{case}-{arm}.rgba" for case in CASES - CONTROLS for arm in ("target", "worker")
}
EXPECTED_RAW = {
    f"{case}-{arm}.{extension}"
    for case in CASES
    for arm in ("old", "target", "worker", "reference")
    for extension in ("rgba", "depth-f32le")
} | {"repeat-high-disabled.rgba", "repeat-high-disabled.depth-f32le"}
assert len(EXPECTED_RAW) == 146 and len(EXPECTED_CHANGED) == 26


def H(b):
    return hashlib.sha256(b).hexdigest()


def validate_receipt(path, phase):
    j = json.loads(path.read_bytes())
    assert j["schema"] == "tria-r62-cpu-nearest-mip-independent-v1"
    assert j["phase"] == phase and j["exit"] == 0
    assert j["classification"] == (
        "legacy_level_zero_capability_gap" if phase == "legacy" else "explicit_nearest_mip_applied"
    )
    assert j["rows"] == 18 and j["targets"] == 13 and j["controls"] == 5
    assert j["gap"] == (13 if phase == "legacy" else 0)
    assert j["independent_old_differing_pixels"] == 10176
    assert j["raw_count"] == 146 and set(j["raw_sha256"]) == EXPECTED_RAW
    assert set(j["old_differences"]) == CASES
    assert all((n in CONTROLS) == (count == 0) for n, count in j["old_differences"].items())
    for case in CASES:
        m = j["raw_sha256"]
        assert m[f"{case}-target.rgba"] == m[f"{case}-worker.rgba"]
        reference = "old" if phase == "legacy" else "reference"
        assert m[f"{case}-target.rgba"] == m[f"{case}-{reference}.rgba"]
        assert len({m[f"{case}-{arm}.depth-f32le"] for arm in ("old","target","worker","reference")}) == 1
    for extension in ("rgba","depth-f32le"):
        assert j["raw_sha256"][f"repeat-high-disabled.{extension}"] == j["raw_sha256"][f"repeat-high-old.{extension}"]
    return j


def exact_log(log_path, exit_path, count):
    assert int(exit_path.read_text().strip()) == 0
    log = log_path.read_text()
    summaries = re.findall(
        r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",
        log,
    )
    assert len(summaries)==1 and summaries[0][:5]==("ok",str(count),"0","0","0"),summaries
    return log


def check_unit(log_path, exit_path, selector):
    log=exact_log(log_path,exit_path,1)
    assert len(re.findall(r"(?m)^test "+re.escape(selector)+r" \.\.\. ok\s*$",log))==1
    return {"selector":selector,"actual_log_sha256":H(log_path.read_bytes()),"exit":0}


def check_r43(log_path, exit_path):
    log=exact_log(log_path,exit_path,7)
    rows=re.findall(r"R43_CPU_MIP_WITNESS camera=(\w+) slot=(\w+) space=(\w+) phase=(0\.5|1\.5) coverage=(\d+) legacy_diff=(\d+) reference_diff=(\d+) worker=(\w+)",log)
    expected=set(itertools.product(
        ("Identity","Ortho","Perspective","Slanted","NearClip"),
        ("Base","EmissiveSecondary"),("Linear","Srgb"),("0.5","1.5"),
    ))
    assert len(rows)==40 and {r[:4] for r in rows}==expected
    for camera,slot,space,phase,coverage,old,ref,workers in rows:
        assert int(coverage)>200 and int(coverage)//2<int(old)<=int(coverage)
        assert ref=="0" and workers=="exact"
    fixed={
        "SUMMARY":r"witnesses=40 differing=0",
        "EXPLICIT":r"npot_wrap_rows=36",
        "RECT_ROTATION":r"rho_unrotated=1\.5 rho_rotated=0\.25 level_zero_exact=true",
    }
    for marker,payload in fixed.items():
        assert len(re.findall(r"R43_CPU_MIP_"+marker+r" "+payload+r"(?:\r?$)",log,re.M))==1
    fractional=re.findall(r"R43_CPU_MIP_FRACTIONAL coverage=1024 lower_separation=(\d+) upper_separation=(\d+)",log)
    assert len(fractional)==1 and all(500<int(n)<=1024 for n in fractional[0])
    masks=re.findall(r"R43_CPU_MIP_MASK phase=(0\.5|1\.5) coverage=(\d+) exact=true",log)
    assert len(masks)==2 and set(masks)=={("0.5","1024"),("1.5","0")}
    pbr=re.findall(r"R43_CPU_MIP_PBR slot=(\w+) rotation=([0-9.]+) legacy_diff=(\d+) reference_diff=(\d+) worker=(\w+)",log)
    assert len(pbr)==6
    assert {(s,float(rot)) for s,rot,*_ in pbr}==set(itertools.product(("Normal","MetallicRoughness","OcclusionSecondary"),(0.,1.5707964)))
    assert all(int(old)>500 and ref=="0" and workers=="exact" for _,_,old,ref,workers in pbr)
    assert len(re.findall(r"R43_CPU_MIP_",log))==52
    return {"exit":0,"tests":7,"marker_rows":52,"old_witness_rows":40,
            "old_coverage":sum(int(r[4]) for r in rows),
            "old_differing_pixels":sum(int(r[5]) for r in rows),
            "all_reference_differences_zero":True,"pbr_rows":6,
            "actual_log_sha256":H(log_path.read_bytes())}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--legacy",type=Path,required=True)
    p.add_argument("--desired",type=Path,required=True)
    p.add_argument("--r43-log",type=Path,required=True)
    p.add_argument("--r43-exit",type=Path,required=True)
    p.add_argument("--unit-log",type=Path,required=True)
    p.add_argument("--unit-exit",type=Path,required=True)
    p.add_argument("--gradient-log",type=Path,required=True)
    p.add_argument("--gradient-exit",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args()
    b=json.loads(a.baseline.read_bytes())
    assert b["schema"]=="tria-r62-nearest-mip-baseline-raw-map-v1"
    assert b["source"]=="5869081a3e00c7a9fe4f89b819024161801bd127"
    assert b["source_tree"]=="ae1bf4342da23f8cc9af70f2772cb6d97d9d07ed"
    assert b["provider_outer_sha256"]==ROOT_OUTER and b["legacy_receipt_sha256"]==ROOT_RECEIPT
    assert b["raw_count"]==146 and set(b["raw_sha256"])==EXPECTED_RAW
    legacy=validate_receipt(a.legacy,"legacy");desired=validate_receipt(a.desired,"desired")
    assert legacy["old_differences"]==b["old_differences"]==desired["old_differences"]
    prior=b["raw_sha256"]
    assert legacy["raw_sha256"]==prior,sorted(n for n in prior if prior[n]!=legacy["raw_sha256"][n])
    now=desired["raw_sha256"]
    actual={n for n in prior if prior[n]!=now[n]}
    assert actual==EXPECTED_CHANGED,{"unexpected":sorted(actual-EXPECTED_CHANGED),"missing":sorted(EXPECTED_CHANGED-actual)}
    receipt={
        "schema":"tria-r62-nearest-mip-corrected-parity-v1",
        "scope":"Actual same-engine native CPU exact raw; explicit policy only. Legacy full image/depth and controls exact historical. No GPU/GLB/Web parity claim.",
        "baseline_map_sha256":H(a.baseline.read_bytes()),
        "legacy_receipt_sha256":H(a.legacy.read_bytes()),
        "desired_receipt_sha256":H(a.desired.read_bytes()),
        "legacy_exact_raw":146,"desired_changed_rgba":26,
        "desired_unchanged_rgba":sum(n.endswith(".rgba") for n in prior if n not in actual),
        "desired_unchanged_depth":sum(n.endswith(".depth-f32le") for n in prior if n not in actual),
        "desired_unchanged_raw":len(prior)-len(actual),"changed":sorted(actual),
        "r43":check_r43(a.r43_log,a.r43_exit),
        "private_unit":check_unit(a.unit_log,a.unit_exit,"frame::tests::r62_nearest_mip_represented_ties_and_fallbacks"),
        "prior_gradient_unit":check_unit(a.gradient_log,a.gradient_exit,"raster::tests::perspective_mip_gradient_uses_local_quotient_and_relatives"),
    }
    assert receipt["desired_unchanged_rgba"]==47 and receipt["desired_unchanged_depth"]==73
    a.receipt.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print(json.dumps(receipt,sort_keys=True))


if __name__=="__main__":
    main()
