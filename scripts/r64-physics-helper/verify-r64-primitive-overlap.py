#!/usr/bin/env python3
"""R64 primitive-overlap additive API baseline and corrected runtime guard."""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

# Independent expected shape, closed-volume and conservative AABB inventory.
CASES = [
    ("sphere-inside","sphere",True,True),
    ("sphere-tangent","sphere",True,True),
    ("sphere-ulp-in","sphere",True,True),
    ("sphere-ulp-out","sphere",False,False),
    ("sphere-aabb-corner","sphere",False,True),
    ("sphere-point-boundary","sphere",True,True),
    ("sphere-point-out","sphere",False,False),
    ("box-rotated-tangent","box",True,True),
    ("box-rotated-ulp-out","box",False,False),
    ("box-rotated-corner","box",False,True),
    ("box-point-boundary","box",True,True),
    ("box-point-out","box",False,False),
    ("box-rotated-long-axis","box",True,True),
    ("box-oblique-positive","box",True,True),
    ("box-oblique-corner","box",False,True),
    ("capsule-end-tangent","capsule",True,True),
    ("capsule-end-ulp-out","capsule",False,False),
    ("capsule-side-tangent","capsule",True,True),
    ("capsule-side-ulp-out","capsule",False,False),
    ("capsule-aabb-corner","capsule",False,True),
    ("capsule-point-boundary","capsule",True,True),
    ("capsule-point-out","capsule",False,False),
    ("capsule-oblique-positive","capsule",True,True),
    ("capsule-oblique-corner","capsule",False,True),
    ("capsule-zero-height-tangent","capsule",True,True),
    ("capsule-zero-height-ulp-out","capsule",False,False),
    ("wide-sphere-tangent","sphere",True,True),
    ("wide-sphere-ulp-out","sphere",False,False),
]
NAMES = {
    "legacy": {
        "r64_legacy_analytic_closed_primitive_reference_and_aabb_false_positives",
        "r64_legacy_trigger_snapshot_and_directional_sensor_exclusion",
    },
    "desired": {
        "r64_primitive_overlap_exact_closed_volume_and_translated_controls",
        "r64_primitive_overlap_roles_filters_and_immediate_pose_edits",
        "r64_primitive_overlap_invalid_domain_and_trigger_state",
    },
}

def H(raw):
    return hashlib.sha256(raw).hexdigest()

def expected_markers(phase):
    marker = "REFERENCE" if phase == "legacy" else "RESULT"
    rows = [
        f"R64_PRIMITIVE_OVERLAP_{marker} case={name} shape={shape} overlap={str(hit).lower()} aabb_touch={str(aabb).lower()}"
        for name,shape,hit,aabb in CASES
    ]
    if phase == "legacy":
        rows += [
            "R64_PRIMITIVE_OVERLAP_LEGACY_SUMMARY rows=28 aabb_false_positives=5 no_overlap_api_claim=true",
            "R64_PRIMITIVE_OVERLAP_LEGACY_TRIGGER snapshot=exact sensor_excluded_from_ray=true self_ray=zero no_state_change=true",
        ]
    else:
        rows += [
            "R64_PRIMITIVE_OVERLAP_CLOSED_SUMMARY rows=28 insertion_orders=2 translations=12 exact=true",
            *[
                f"R64_PRIMITIVE_OVERLAP_ROLES reverse={reverse} all=5 filtered=2 sensors=true sleeping=true kinematic=true planes_meshes_excluded=true immediate_edit=true state_exact=true"
                for reverse in ("false","true")
            ],
            "R64_PRIMITIVE_OVERLAP_INVALID invalid_queries=5 callback_calls=0 invalid_primitive_geometries=6 empty_world=true actual_trigger_snapshot=exact",
        ]
    return rows

def runtime(directory, phase, profile):
    stem = f"{phase}-{profile}"
    raw = (directory / f"{stem}.log").read_bytes()
    assert (directory / f"{stem}.exit").read_text().strip() == "0"
    text = raw.decode()
    names = re.findall(r"^test (r64_[a-z0-9_]+) \.\.\.", text, re.M)
    assert collections.Counter(names) == collections.Counter(NAMES[phase]), (stem,names)
    summaries = re.findall(
        r"^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out",
        text, re.M,
    )
    assert summaries == [("ok",str(len(names)),"0","0","0","0")], (stem,summaries)
    rows = re.findall(r"R64_PRIMITIVE_OVERLAP_[^\r\n]+", text)
    wanted = expected_markers(phase)
    assert collections.Counter(rows) == collections.Counter(wanted), (
        stem,collections.Counter(wanted)-collections.Counter(rows),collections.Counter(rows)-collections.Counter(wanted)
    )
    return {
        "actual_log_sha256":H(raw),
        "passed":len(names),
        "markers":len(rows),
        "marker_sha256":H("\n".join(sorted(rows)).encode()),
    }

def missing(directory, profile, fixture):
    stem = f"desired-check-{profile}"
    assert (directory / f"{stem}.exit").read_text().strip() == "101"
    raw = (directory / f"{stem}.jsonl").read_bytes()
    logs = [json.loads(line) for line in raw.splitlines()]
    errors = [item for item in logs if item.get("reason")=="compiler-message" and item["message"]["level"]=="error"]
    assert len(errors)==1 and [item["success"] for item in logs if item.get("reason")=="build-finished"]==[False]
    row=errors[0]; msg=row["message"]; text=msg["message"]
    assert msg.get("code",{}).get("code")=="E0599"
    assert "no method named" in text and "overlap_sphere_primitives_filtered" in text and "PhysicsWorld" in text
    target=row["target"];path="crates/tria-physics/tests/r64_primitive_overlap.rs"
    assert target["name"]=="r64_primitive_overlap" and "test" in target["kind"]
    assert target["src_path"].replace("\\","/").endswith(path)
    spans=[span for span in msg["spans"] if span["is_primary"]]
    expected=[i for i,line in enumerate(fixture.read_text().splitlines(),1) if ".overlap_sphere_primitives_filtered(" in line]
    assert len(spans)==len(expected)==1 and spans[0]["line_start"]==expected[0]
    file=spans[0]["file_name"].replace("\\","/")
    assert file=="tests/r64_primitive_overlap.rs" or file.endswith(path)
    assert any(".overlap_sphere_primitives_filtered(" in line["text"] for line in spans[0]["text"])
    stderr=(directory/f"{stem}.stderr").read_bytes()
    assert b"could not compile" in stderr
    return {"exit":101,"error":"E0599","line":expected[0],"type":"PhysicsWorld","stdout_sha256":H(raw),"stderr_sha256":H(stderr),"fixture_sha256":H(fixture.read_bytes())}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=["baseline","corrected"],required=True)
    p.add_argument("--dir",type=Path,required=True)
    p.add_argument("--fixture",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    assert len(CASES)==28 and sum(not hit and aabb for _,_,hit,aabb in CASES)==5
    assert len(expected_markers("legacy"))==30 and len(expected_markers("desired"))==32
    profiles={}
    for profile in ("debug","release"):
        entry={"legacy":runtime(a.dir,"legacy",profile)}
        if a.mode=="baseline":
            entry["missing"]=missing(a.dir,profile,a.fixture)
        else:
            entry["desired"]=runtime(a.dir,"desired",profile)
        profiles[profile]=entry
    phases=("legacy",) if a.mode=="baseline" else ("legacy","desired")
    for phase in phases:
        assert profiles["debug"][phase]["marker_sha256"]==profiles["release"][phase]["marker_sha256"]
    a.out.write_text(json.dumps({
        "classification":"guarded_missing_additive_api" if a.mode=="baseline" else "additive_controls_pass",
        "mode":a.mode,
        "profiles":profiles,
        "scope":"Read-only closed sphere/primitive volume query, bounded sphere/box/capsule only; no simulation or unsupported shape query claim",
    },indent=2,sort_keys=True)+"\n")

if __name__=="__main__":
    main()
