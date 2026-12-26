#!/usr/bin/env python3
"""Exact R66 native inventory/slices; current raw is immutable, R65 view is derived."""
import argparse
import hashlib
import json
import re
from pathlib import Path

H = lambda b: hashlib.sha256(b).hexdigest()
D = lambda rows: H("\n".join(sorted(rows)).encode())
R63_GUARD_SHA = "8ad7caa7540d061dc39c6ee975da3dc3e691c6f71f4be47ad0dd5a12f5ceb2ff"
R65_GUARD_SHA = "1f746f11ffd1ba93da0cb6b3be6b483f7769158795d059382f8457fac374f793"
PLY_GUARD_SHA = "aaac747c9cee0c7d141aa95af1c5e14ce1282b4c19346ddff1bf19d43b6c8c3e"
SUMMARY = r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;"
TEST = r"(?m)^test ([A-Za-z0-9_]+) \.\.\. "
R66 = r"R66[_ /][^\r\n]+"
R65 = r"R65[_ /][^\r\n]+"
PRIOR_MARKERS = r"R(?:[1-5]\d|6[0-5]|[1-9])[_ /][^\r\n]+"
R57 = r"R57[_ /][^\r\n]+"

# Exact full prior totals and historical scoped markers independently verified
# from R65 native original 17898104472 (run 51912951749).
PROFILES = {
    "debug-full": {
        "label": "debug", "release": False, "prior": [1470,0,13,0,0],
        "prior_groups": 282, "prior_named": 281, "prior_markers": 6411,
        "r65_markers": 89,
        "r65_digest": "f2b9ed2f360409f074a290d6bc4b990fe4311dda4f1273a4016340330e1b8bb2",
        "new_passed": 20, "new_groups": 6, "new_markers": 123,
        "full": [1490,0,13,0,0], "full_groups": 288, "full_named": 287,
    },
    "release-six": {
        "label": "release", "release": True, "prior": [849,0,12,0,0],
        "prior_groups": 174, "prior_named": 173, "prior_markers": 5895,
        "r65_markers": 50,
        "r65_digest": "27352fa13bacf432585e512d369177b72a957a29906778e20c369d6b40d01aba",
        "new_passed": 18, "new_groups": 5, "new_markers": 119,
        "full": [867,0,12,0,0], "full_groups": 179, "full_named": 178,
    },
}


def target(label, release, passed, markers, digest, names, ply=None):
    return dict(label=label, release=release, passed=passed, markers=markers,
                digest=digest, names=tuple(names), ply=ply)


TARGETS = {
    ("tria-render", "tests/r66_cpu_display_lut_legacy.rs"): target(
        "r66-lut-legacy", True, 1, 23,
        "3d7825dac6d7fda3517bec3212f0f70d12f9247ea3c23d4b39496007ff4d5a64",
        ["r66_legacy_display_lut_profile"]),
    ("tria-render", "tests/r66_cpu_display_lut_desired.rs"): target(
        "r66-lut-desired", True, 3, 42,
        "8ff4de3a75a9034adb04c527ae5297d173ce5e61f6c73c280a905fc4256e1622",
        ["r66_desired_display_lut_profile","r66_desired_display_lut_identity_codes",
         "r66_desired_display_lut_invalid_atomic"]),
    ("tria-animation", "tests/r66_clip_retime_legacy.rs"): target(
        "r66-clip-legacy", True, 2, 8,
        "3acda84e865d5cc0560e53f9f394152421353f831d965a3bc4c79f4bf87b2194",
        ["r66_legacy_retime_vectors","r66_legacy_retime_rotations"]),
    ("tria-animation", "tests/r66_clip_retime_desired.rs"): target(
        "r66-clip-desired", True, 3, 14,
        "c60e42ce05b519a88a080b8f2dc196fafff9cec0d690ee6fbf6e1c3e97fc2c41",
        ["r66_desired_retime_vectors","r66_desired_retime_rotations","r66_desired_retime_domain"]),
    ("tria-geometry", "tests/r66_ply_face_colors.rs"): target(
        "r66-ply-geometry", True, 9, 32,
        "2dd5bd24a506732c408ea9f8ff0b2fbafa7981371804bd19e5cd5097dd041bbd",
        ["r66_prior_vertex_color_plain_points_and_strips",
         "r66_prior_partial_and_unsupported_color_schema","r66_prior_uv_chart_smooth_normals",
         "r66_desired_face_color_all_encodings_and_order","r66_desired_color_alias_and_unused_vertex",
         "r66_desired_quad_color_and_native_ply_flattening","r66_desired_combined_uv_and_normal_color_seams",
         "r66_desired_vertex_override_and_mixed_face_fallback","r66_desired_selected_domain_and_limits"],
        "geometry"),
    ("tria", "tests/r66_ply_face_colors.rs"): target(
        "r66-ply-facade", False, 2, 4, None,
        ["r66_prior_plain_ply_cpu_glb","r66_desired_face_ply_cpu_glb_matches_independent_bake"], "facade"),
}
R57_TARGETS = {
    ("tria-geometry", "tests/r57_ply_face_uv.rs"): target(
        "prior-geometry", True, 7, 20,
        "510b65568571fad0506b631a443ec24e41e525a96e70394c0af28b798cc00ddb",
        ["r57_prior_baked_vertex_uv_and_point_cloud","r57_prior_strip_concave_and_invalid_boundaries",
         "r57_desired_triangle_corner_uvs_all_encodings_and_property_orders",
         "r57_desired_polygon_corner_mapping_and_shared_no_seam",
         "r57_desired_seam_split_preserves_source_normals_and_rgba",
         "r57_desired_selected_corner_uv_malformed_records_reject",
         "r57_desired_split_uv_survives_existing_vertex_ply_export"]),
    ("tria", "tests/r57_ply_face_uv.rs"): target(
        "prior-facade", False, 2, 7,
        "fd9352162593c1571b7fb996225dad09d380abce67288caa54cafdfff30c4723",
        ["r57_prior_independent_baked_chart_reference_renders_and_exports",
         "r57_desired_face_corner_charts_match_baked_cpu_and_glb"]),
}


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def pinned(path, digest, label):
    raw = path.read_bytes()
    require(H(raw) == digest, f"{label} exact source digest")
    return raw


def load_guards(r63, r65, ply):
    g63 = pinned(r63,R63_GUARD_SHA,"R63")
    pinned(r65,R65_GUARD_SHA,"R65")
    gply = pinned(ply,PLY_GUARD_SHA,"PLY owner")
    ns = {"__name__":"retained_r63"}
    exec(compile(g63,str(r63),"exec"),ns)
    pn = {"__name__":"r66_owner_ply"}
    exec(compile(gply,str(ply),"exec"),pn)
    return ns["counts"],ns["split"],pn["classify"]


def validate_block(key, body, spec, marker_pattern, raw, ply_classify=None):
    require(re.findall(SUMMARY,body)==[("ok",str(spec["passed"]),"0","0","0","0")],
            f"{key} exact successful terminal")
    names = re.findall(TEST,body)
    require(sorted(names)==sorted(spec["names"]),f"{key} exact named tests")
    rows = re.findall(marker_pattern,body)
    require(len(rows)==spec["markers"],f"{key} exact marker count")
    if spec["digest"] is not None:
        require(D(rows)==spec["digest"],f"{key} exact marker digest")
    if spec["ply"] is not None:
        require(ply_classify is not None, "exact PLY owner guard missing")
        owner=ply_classify(body,0,spec["ply"])
        require(owner["classification"]=="confirmed_no_gap" and
                owner["passed"]==spec["passed"] and owner["markers"]==spec["markers"] and
                owner["marker_sha_no_lf"]==D(rows), f"{key} PLY owner grammar/actual reference")
    data=body.encode()
    require(raw.count(data)==1,f"{key} complete byte-unique actual full block")
    result={"package":key[0],"target":key[1],"passed":spec["passed"],"markers":len(rows),
            "marker_sha":D(rows),"test_names":sorted(names),
            "raw_bytes":len(data),"raw_sha":H(data),"raw_byte_offset":raw.index(data)}
    return rows,data,result


def analyze(raw, actual_exit, profile, counts, split, ply_classify, targets=TARGETS,
            retained=R57_TARGETS):
    require(actual_exit==b"0\n","actual full command exit must be zero")
    s=raw.decode()
    wanted={k:v for k,v in targets.items() if not profile["release"] or v["release"]}
    prior_ply={k:v for k,v in retained.items() if not profile["release"] or v["release"]}
    require(sum(v["passed"] for v in wanted.values())==profile["new_passed"]
            and len(wanted)==profile["new_groups"] and
            sum(v["markers"] for v in wanted.values())==profile["new_markers"],
            "explicit expected target totals")
    require(counts(s)==(profile["full"],profile["full_groups"]),"actual full inventory")
    prefix,blocks,order=split(s)
    require(len(blocks)==profile["full_named"] and set(wanted)<=set(blocks),
            "actual named group inventory")
    require(set(retained)&set(blocks)==set(prior_ply),"R57 package-qualified retained inventory")
    all_new=re.findall(R66,s)
    require(len(all_new)==profile["new_markers"],"actual full R66 marker count")
    all_old=re.findall(PRIOR_MARKERS,s)
    require(len(all_old)==profile["prior_markers"],"all retained historical marker count")
    r65_rows=re.findall(R65,s)
    require(len(r65_rows)==profile["r65_markers"] and D(r65_rows)==profile["r65_digest"],
            "exact retained R65 marker count and historical digest")
    parts=[prefix]
    observed=[]
    new_records={}
    new_data={}
    ply_data={}
    prior_records={}
    for key in order:
        block=blocks[key]
        if key in wanted:
            spec=wanted[key]
            require(not re.findall(PRIOR_MARKERS,block),f"{key}: prior marker in new target")
            rows,data,record=validate_block(key,block,spec,R66,raw,ply_classify)
            observed+=rows
            label=f'{profile["label"]}-{spec["label"]}.log'
            require(label not in new_data,"duplicate new target output")
            new_records[spec["label"]]={**record,"file":label}
            new_data[label]=data
            if spec["ply"]:
                ply_label=f'{spec["ply"]}-{profile["label"]}'
                require(ply_label not in ply_data,"duplicate PLY slice")
                ply_data[ply_label]=data
                new_records[spec["label"]]["ply_slice"]=ply_label+".log"
        else:
            require(not re.findall(R66,block),f"{key}: unexpected R66 marker outside owner target")
            parts.append(block)
            if key in prior_ply:
                spec=prior_ply[key]
                rows,data,record=validate_block(key,block,spec,R57,raw)
                label=f'{spec["label"]}-{profile["label"]}'
                require(label not in ply_data,"duplicate retained PLY slice")
                ply_data[label]=data
                prior_records[spec["label"]]={**record,"ply_slice":label+".log"}
    require(sorted(observed)==sorted(all_new),"all R66 markers are inside exact owner blocks")
    old="".join(parts); oldraw=old.encode()
    require(counts(old)==(profile["prior"],profile["prior_groups"]) and len(split(old)[1])==profile["prior_named"],
            "exact derived prior R65 inventory")
    require(not re.findall(R66,old) and re.findall(PRIOR_MARKERS,old)==all_old,
            "no new markers in prior view; retained order and content exact")
    result={
        "schema":"tria-r66-native-full-exact-prior-view-v1",
        "classification":"exact_r65_prior_and_r66_named_inventory",
        "profile":"release-six" if profile["release"] else "debug-full",
        "actual_raw_sha256":H(raw),"actual_raw_bytes":len(raw),
        "actual_exit":0,"actual_exit_sha256":H(actual_exit),
        "full_counts":profile["full"],"full_groups":profile["full_groups"],"full_named":profile["full_named"],
        "new_passed":profile["new_passed"],"new_markers":len(all_new),"new_marker_sha":D(all_new),
        "new_targets":new_records,"retained_r57_targets":prior_records,
        "prior_actual":{"run":51912951749,"artifact":17898104472,
          "archive_sha256":"aeef16822b0e64e55d569c7c0fca03983e13f8ca3104d031f178d9d789f4d081"},
        "prior_view_sha256":H(oldraw),"prior_view_bytes":len(oldraw),
        "prior_counts":profile["prior"],"prior_groups":profile["prior_groups"],"prior_named":profile["prior_named"],
        "prior_all_marker_count":len(all_old),"prior_all_marker_sha":D(all_old),
        "prior_r65_marker_count":len(r65_rows),"prior_r65_marker_sha":D(r65_rows),
        "scope":"Current R66 actual full log is immutable. Only exact new R66 integration blocks removed. R65 view and prior R57 PLY slices are derived from current actual, not independent historical execution. Retained old and new owner guards still required.",
    }
    return result,oldraw,new_data,ply_data


def write_results(a, result, prior, targets, ply, raw, rc):
    files=[(a.prior_view,prior),(a.prior_exit,rc)]
    for name,data in targets.items():
        files.append((a.extract/name,data))
    for name,data in ply.items():
        files.append((a.ply_slices/(name+".log"),data))
        files.append((a.ply_slices/(name+".exit"),rc))
    result["retained_r63_guard_sha256"]=R63_GUARD_SHA
    result["retained_r65_guard_sha256"]=R65_GUARD_SHA
    result["ply_owner_guard_sha256"]=PLY_GUARD_SHA
    result["ply_slice_count"]=len(ply)
    files.append((a.receipt,json.dumps(result,sort_keys=True,indent=2).encode()+b"\n"))
    resolved=[x.resolve() for x,_ in files]
    require(len(resolved)==len(set(resolved)) and
            not set(resolved)&{a.log.resolve(),a.exit.resolve()} and
            all(not x.exists() and not x.is_symlink() for x,_ in files),
            "all outputs fresh, distinct and nonaliasing actual raw")
    require(a.log.read_bytes()==raw and a.exit.read_bytes()==rc,"actual inputs unchanged")
    for path,data in files:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
    require(a.log.read_bytes()==raw and a.exit.read_bytes()==rc,"actual inputs still unchanged")
    print(json.dumps({k:v for k,v in result.items() if k not in ("new_targets","retained_r57_targets")},sort_keys=True))


def self_test(counts,split,ply_classify):
    # Tiny parser-only fixture with intentionally synthetic historical digests.
    # The actual CLI never accepts caller-provided expected counts or digests.
    def block(pkg,name,test_name,marker):
        return (f"     Running tests/{name}.rs (/tmp/native/build/{pkg}/abcdef/out/{name}-0123)\n"
                f"\nrunning 1 test\n"
                f"test {test_name} ... {marker}\nok\n\n"
                "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n")
    old1=block("tria-render","old_control","old_control","R65_SYNTHETIC prior=true")
    old2=block("tria-geometry","r57_ply_face_uv","old_chart","R57_SYNTHETIC prior=true")
    new1=block("tria-render","r66_lut","r66_a","R66_LUT_SYNTHETIC target=true")
    new2=block("tria-animation","r66_clip","r66_b","R66_CLIP_SYNTHETIC control=true")
    prefix="   Compiling pinned synthetic test\n"
    raw=(prefix+old1+new1+old2+new2).encode()
    retained={("tria-geometry","tests/r57_ply_face_uv.rs"):target(
        "prior-geometry",True,1,1,D(["R57_SYNTHETIC prior=true"]),["old_chart"])}
    new={("tria-render","tests/r66_lut.rs"):target(
        "r66-lut",True,1,1,D(["R66_LUT_SYNTHETIC target=true"]),["r66_a"]),
        ("tria-animation","tests/r66_clip.rs"):target(
        "r66-clip",True,1,1,D(["R66_CLIP_SYNTHETIC control=true"]),["r66_b"])}
    profile=dict(label="debug",release=False,prior=[2,0,0,0,0],prior_groups=2,prior_named=2,
        prior_markers=2,r65_markers=1,r65_digest=D(["R65_SYNTHETIC prior=true"]),
        new_passed=2,new_groups=2,new_markers=2,full=[4,0,0,0,0],full_groups=4,full_named=4)
    def check(data,rc=b"0\n"):
        return analyze(data,rc,profile,counts,split,ply_classify,new,retained)
    receipt,prior,slices,ply=check(raw)
    require(prior==(prefix+old1+old2).encode() and set(slices)=={"debug-r66-lut.log","debug-r66-clip.log"}
            and ply=={"prior-geometry-debug":old2.encode()} and receipt["new_markers"]==2,
            "exact synthetic prior and package slice output")
    bad=[
        (raw,b"101\n"),
        (raw.replace(new1.encode(),b"",1),b"0\n"),
        (raw+new1.encode(),b"0\n"),
        (raw.replace(b"tria-animation/abcdef/out/r66_clip",b"tria-render/abcdef/out/r66_clip",1),b"0\n"),
        (raw.replace(b"R66_LUT_SYNTHETIC target=true",b"R66_LUT_SYNTHETIC target=false",1),b"0\n"),
        (raw.replace(b"R65_SYNTHETIC prior=true",b"R65_SYNTHETIC prior=false",1),b"0\n"),
        (raw.replace(b"R57_SYNTHETIC prior=true",b"R57_SYNTHETIC prior=false",1),b"0\n"),
        (raw.replace(b"r66_a ...",b"r66_unknown ...",1),b"0\n"),
        (raw.replace(b"1 passed; 0 failed;",b"0 passed; 1 failed;",1),b"0\n"),
        (raw.replace(b"R65_SYNTHETIC prior=true",b"R66_STRAY unsupported=true",1),b"0\n"),
        (b"R66_STRAY preamble=true\n"+raw,b"0\n"),
        (raw.replace(b"old_chart ...",b"unexpected_chart ...",1),b"0\n"),
    ]
    for i,(data,rc) in enumerate(bad):
        try:
            check(data,rc)
        except (AssertionError,ValueError,KeyError):
            continue
        raise AssertionError(f"malformed synthetic control accepted {i}")
    # Output path alias controls must fail before any output file writes.
    from tempfile import TemporaryDirectory
    from types import SimpleNamespace
    with TemporaryDirectory() as directory:
        root=Path(directory); log=root/"actual.log"; exit_path=root/"actual.exit"
        log.write_bytes(raw); exit_path.write_bytes(b"0\n")
        for prior_alias,receipt_alias in ((root/"same",root/"receipt"),(root/"view",log)):
            args=SimpleNamespace(log=log,exit=exit_path,prior_view=prior_alias,
                prior_exit=(prior_alias if receipt_alias!=log else root/"prior.exit"),
                extract=root/"targets",ply_slices=root/"ply",receipt=receipt_alias)
            try:
                write_results(args,receipt.copy(),prior,slices,ply,raw,b"0\n")
            except AssertionError:
                require(set(root.iterdir())=={log,exit_path} and log.read_bytes()==raw,
                        "alias rejection left actual inputs untouched")
                continue
            raise AssertionError("output alias accepted")
    print(json.dumps({"classification":"synthetic_splitter_only_no_runtime","positive":1,
                      "rejected":len(bad)+2,"exact_prior_bytes":True,"exact_package_slices":True},sort_keys=True))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("log",type=Path,nargs="?")
    p.add_argument("exit",type=Path,nargs="?")
    p.add_argument("--profile",choices=tuple(PROFILES))
    p.add_argument("--extract",type=Path)
    p.add_argument("--ply-slices",type=Path)
    p.add_argument("--prior-view",type=Path)
    p.add_argument("--prior-exit",type=Path)
    p.add_argument("--receipt",type=Path)
    p.add_argument("--r63-guard",type=Path,required=True)
    p.add_argument("--r65-guard",type=Path,required=True)
    p.add_argument("--ply-guard",type=Path,required=True)
    p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    counts,split,ply_classify=load_guards(a.r63_guard,a.r65_guard,a.ply_guard)
    if a.self_test:
        require(not any((a.log,a.exit,a.profile,a.extract,a.ply_slices,a.prior_view,a.prior_exit,a.receipt)),
                "self-test never accepts runtime inputs")
        self_test(counts,split,ply_classify)
        return
    require(all((a.log,a.exit,a.profile,a.extract,a.ply_slices,a.prior_view,a.prior_exit,a.receipt)),
            "complete actual input/output contract")
    raw=a.log.read_bytes()
    rc=a.exit.read_bytes()
    result,old,targets,ply=analyze(raw,rc,PROFILES[a.profile],counts,split,ply_classify)
    write_results(a,result,old,targets,ply,raw,rc)


if __name__=="__main__":
    main()
