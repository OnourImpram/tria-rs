#!/usr/bin/env python3
"""Strict R40 prior documented single-UV baseline guard; no renderer execution."""
import json
import re
import sys
from pathlib import Path

TARGET = "r40_gltf_dual_uv_slots"
POS = [
    "r40_dual_uv_source_json_and_glb_keep_both_uvs_and_maps",
    "r40_dual_uv_independent_baked_cpu_reference_has_visible_slot_effects",
    "r40_dual_uv_same_set_and_equal_array_controls_remain_correct",
    "r40_dual_uv_missing_third_set_and_public_asset_mismatch_keep_fallback",
    "r40_dual_uv_secondary_normal_and_metallic_roughness_remain_unsupported",
    "r40_dual_uv_same_view_budget_and_shared_instance_control",
]
RED = {
    "r40_dual_uv_desired_retain_base0_opposite_slots": "retain-base0",
    "r40_dual_uv_desired_retain_base1_opposite_slots": "retain-base1",
    "r40_dual_uv_desired_cpu_base0_matches_baked_slot_reference": "cpu-base0",
    "r40_dual_uv_desired_cpu_base1_matches_baked_slot_reference": "cpu-base1",
    "r40_dual_uv_desired_glb_base0_roundtrip_keeps_slot_coordinate_ids": "glb-base0",
    "r40_dual_uv_desired_glb_base1_roundtrip_keeps_slot_coordinate_ids": "glb-base1",
    "r40_dual_uv_desired_alternate_view_shares_bytes_not_identity_or_budget": "view-budget",
    "r40_dual_uv_desired_perspective_clipped_alternate_matches_single_uv_reference": "perspective",
}
NAMES = set(POS) | set(RED)
SUMMARY_OK = "test result: ok. 14 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;"
SUMMARY_RED = "test result: FAILED. 6 passed; 8 failed; 0 ignored; 0 measured; 0 filtered out;"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def exact_names(rows, expected):
    names = [r[0] for r in rows]
    return len(names) == len(set(names)) and set(names) == set(expected)

def fields(marker, keys):
    parsed = {}
    for segment in marker.split("; "):
        key, value = segment.split("=", 1)
        require(key not in parsed, "duplicate marker field")
        parsed[key] = json.loads(value)
    require(set(parsed) == set(keys), "exact marker field names")
    return parsed

def same(value, expected):
    # Python bool compares equal to int: preserve exact JSON field types too.
    if isinstance(expected, list):
        return isinstance(value, list) and len(value) == len(expected) and all(
            same(x, y) for x, y in zip(value, expected)
        )
    return type(value) is type(expected) and value == expected

def valid_count_list(value, minimum, maximum, length=3):
    return isinstance(value,list) and len(value)==length and all(
        type(x) is int and minimum <= x <= maximum for x in value
    )

def observe(route, marker):
    if route.startswith("retain-base"):
        f = fields(marker, ("maps","emission","old_warnings","views"))
        require(same(f["maps"], [True,False,False]), route+" exact prior dropped secondary slots")
        require(same(f["emission"], [0.0,0.0,0.0]), route+" exact prior zero emission")
        require(same(f["old_warnings"], True) and same(f["views"],1), route+" exact two warnings and one logical view")
    elif route.startswith("cpu-base"):
        f = fields(marker,("old_equal","baked_equal","differing","center_diff","coverage","actual_centers","reference_centers"))
        require(same(f["old_equal"],[True,True,True]), route+" same-backend entire old no-map oracle")
        require(same(f["baked_equal"],[False,False,False]) and same(f["center_diff"],[True,True,True]), route+" all three independently visible missing-slot effects")
        require(valid_count_list(f["coverage"],501,81*63), route+" nontrivial rendered geometry")
        require(valid_count_list(f["differing"],1,81*63), route+" real differing CPU pixels")
        require(all(d<=n for d,n in zip(f["differing"],f["coverage"])), route+" only covered pixels differ")
        for frames in (f["actual_centers"],f["reference_centers"]):
            require(isinstance(frames,list) and len(frames)==3,route+" three sets of interior witnesses")
            require(all(isinstance(pair,list) and len(pair)==2 and all(
                valid_count_list(px,0,255,4) and px[3]==255 for px in pair
            ) for pair in frames),route+" opaque RGBA8 center pairs")
        base=f["actual_centers"][0]
        require(all(same(pair,base) for pair in f["actual_centers"]),route+" old map-less pixels identical across three modes")
        left,right=base
        require(left[0]>0 and left[1:3]==[0,0] and right[0:2]==[0,0] and right[2]>0,route+" primary stripe pixels")
        ao,em,both=f["reference_centers"]
        require(same(ao[0],[0,0,0,255]) and same(ao[1],right),route+" baked AO left black, right preserved")
        require(em[0][0]>left[0] and em[0][1]>0 and em[0][2]==0 and em[1][0]==0 and em[1][1]>0 and em[1][2]==right[2],route+" baked emission directions")
        require(both[0][0]<em[0][0] and both[0][1]==em[0][1] and both[0][2]==0 and same(both[1],em[1]),route+" baked combined slot effects")
    elif route.startswith("glb-base"):
        f = fields(marker,("maps","coords","emission"))
        primary=int(route[-1])
        require(same(f["maps"],[True,False,False]), route+" exact prior GLB lost secondary maps")
        require(same(f["coords"],[primary,-1,-1]), route+" preserved base slot, omitted others")
        require(same(f["emission"],[0.0,0.0,0.0]), route+" zeroed emission")
    elif route=="view-budget":
        f=fields(marker,("ao_present","shared_bytes","distinct_views","tight_admitted","views","old_warnings"))
        require(same(f["ao_present"],False) and same(f["shared_bytes"],False) and same(f["distinct_views"],False), route+" AO absent from shared view")
        require(same(f["tight_admitted"],True) and same(f["views"],2) and same(f["old_warnings"],True), route+" old two views admit 23-byte limit")
    elif route=="perspective":
        f=fields(marker,("old_equal","differing","reference_effect","coverage"))
        require(same(f["old_equal"],True),route+" exact old no-map frame")
        require(type(f["coverage"]) is int and 501<=f["coverage"]<=81*63,route+" nontrivial clipped geometry")
        require(type(f["reference_effect"]) is int and 10<f["reference_effect"]<=f["coverage"],route+" visible varied alternate reference")
        require(type(f["differing"]) is int and f["differing"]==f["reference_effect"],route+" same missing-map effect")
    else:
        raise ValueError("unknown target route")
    return {"route":route,"observation":f}

def classify_native(log, rc):
    try:
        require(rc in (0,101),"exact Cargo test exit")
        require(len(re.findall(r"(?m)^\s*Running tests/"+TARGET+r"\.rs \([^\n]+\)\s*$",log))==1,"exact fixture harness")
        require(len(re.findall(r"(?m)^running 14 tests\s*$",log))==1,"14 actual tests")
        rows=re.findall(r"(?m)^test (\w+) \.\.\. (ok|FAILED|ignored)\s*$",log)
        require(exact_names(rows,NAMES),"exact 14 distinct actual names")
        state=dict(rows)
        require(all(state[n]=="ok" for n in POS),"all six independent positives")
        require("could not compile" not in log and not re.search(r"(?m)^error(?:\[E\d+\])?: (?!test failed, to rerun pass `-p tria --test "+TARGET+r"`\s*$)",log),"no compile/setup failure")
        require(log.count("test result: ")==1,"only one test summary")
        if rc==0:
            require(all(v=="ok" for v in state.values()) and log.count(SUMMARY_OK)==1 and "panicked at " not in log,"strict all-fourteen no-gap")
            return {"status":"observed_no_gap","exit":rc,"rows":rows}
        require(all(state[n]=="FAILED" for n in RED),"all eight exact desired target failures")
        require(log.count(SUMMARY_RED)==1 and log.count("panicked at ")==8,"exact guarded red summary and panics")
        blocks=re.findall(r"(?ms)^---- (r40_dual_uv_desired_\w+) stdout ----\s*\n(.*?)(?=^---- r40_dual_uv_desired_\w+ stdout ----|^failures:\s*$|\Z)",log)
        require(exact_names(blocks,RED),"exact eight desired panic blocks")
        obs=[]
        for name,block in blocks:
            route=RED[name]
            require(len(re.findall(r"(?m)^thread '"+re.escape(name)+r"'[^\r\n]* panicked at crates/tria/tests/"+TARGET+r"\.rs:\d+:\d+:\s*$",block))==1,name+" exact fixture panic")
            marker=re.findall(r"(?m)^R40_DUAL_UV/"+re.escape(route)+r": ([^\n]+)\s*$",block)
            require(len(marker)==1 and block.count("R40_DUAL_UV/")==1,name+" exact semantic marker")
            obs.append({"test":name,**observe(route,marker[0])})
        failures=re.findall(r"(?m)^ {4}(r40_dual_uv_desired_\w+)\s*$",log)
        require(len(failures)==8 and set(failures)==set(RED),"exact target failure list")
        require(log.count("error: test failed, to rerun pass `-p tria --test "+TARGET+"`")==1,"exact Cargo test footer")
        return {"status":"confirmed_documented_compatibility_gap","exit":rc,"rows":rows,"observations":obs}
    except Exception as error:
        return {"status":"inconclusive","exit":rc,"reason":str(error)}

def self_test():
    header=f"    Running tests/{TARGET}.rs (target/debug/deps/{TARGET}-fixture)\n\nrunning 14 tests\n"
    all_ok=header+"".join(f"test {n} ... ok\n" for n in POS+list(RED))+"\n"+SUMMARY_OK+" finished in 0.01s\n"
    red=header+"".join(f"test {n} ... ok\n" for n in POS)+"".join(f"test {n} ... FAILED\n" for n in RED)+"\nfailures:\n\n"
    def marker(route):
        if route.startswith("retain-base"):
            return "maps=[true, false, false]; emission=[0.0, 0.0, 0.0]; old_warnings=true; views=1"
        if route.startswith("cpu-base"):
            return "old_equal=[true, true, true]; baked_equal=[false, false, false]; differing=[1024, 2048, 2048]; center_diff=[true, true, true]; coverage=[2304, 2304, 2304]; actual_centers=[[[137,0,0,255],[0,0,137,255]],[[137,0,0,255],[0,0,137,255]],[[137,0,0,255],[0,0,137,255]]]; reference_centers=[[[0,0,0,255],[0,0,137,255]],[[188,137,0,255],[0,137,137,255]],[[137,137,0,255],[0,137,137,255]]]"
        if route.startswith("glb-base"):
            return f"maps=[true, false, false]; coords=[{route[-1]}, -1, -1]; emission=[0.0, 0.0, 0.0]"
        if route=="view-budget":
            return "ao_present=false; shared_bytes=false; distinct_views=false; tight_admitted=true; views=2; old_warnings=true"
        if route=="perspective":
            return "old_equal=true; differing=1600; reference_effect=1600; coverage=2400"
        raise AssertionError(route)
    for name,route in RED.items():
        red+=f"---- {name} stdout ----\nR40_DUAL_UV/{route}: {marker(route)}\n\nthread '{name}' (1) panicked at crates/tria/tests/{TARGET}.rs:100:5:\nassertion failed\n"
    red+="\nfailures:\n"+"".join(f"    {n}\n" for n in RED)+"\n"+SUMMARY_RED+" finished in 0.01s\nerror: test failed, to rerun pass `-p tria --test "+TARGET+"`\n"
    cases=[
        ("exact prior documented gap",red,101,"confirmed_documented_compatibility_gap"),
        ("all new and old passes",all_ok,0,"observed_no_gap"),
        ("wrong exit",red,1,"inconclusive"),
        ("failed positive",red.replace("test "+POS[0]+" ... ok","test "+POS[0]+" ... FAILED"),101,"inconclusive"),
        ("failed positive no-gap",all_ok.replace("test "+POS[0]+" ... ok","test "+POS[0]+" ... FAILED"),0,"inconclusive"),
        ("wrong old slot",red.replace("maps=[true, false, false]","maps=[true, true, false]",1),101,"inconclusive"),
        ("wrong warnings",red.replace("old_warnings=true","old_warnings=false",1),101,"inconclusive"),
        ("wrong old pixels",red.replace("old_equal=[true, true, true]","old_equal=[false, true, true]",1),101,"inconclusive"),
        ("false reference",red.replace("differing=[1024, 2048, 2048]","differing=[0, 2048, 2048]",1),101,"inconclusive"),
        ("hidden coverage",red.replace("coverage=[2304, 2304, 2304]","coverage=[400, 2304, 2304]",1),101,"inconclusive"),
        ("wrong baked color witness",red.replace("[188,137,0,255]","[137,0,0,255]",1),101,"inconclusive"),
        ("wrong exported coord",red.replace("coords=[0, -1, -1]","coords=[1, -1, -1]",1),101,"inconclusive"),
        ("wrong budget",red.replace("tight_admitted=true","tight_admitted=false",1),101,"inconclusive"),
        ("wrong perspective",red.replace("reference_effect=1600","reference_effect=1601",1),101,"inconclusive"),
        ("duplicate marker",red.replace("R40_DUAL_UV/retain-base0:", "R40_DUAL_UV/other: x=1\nR40_DUAL_UV/retain-base0:",1),101,"inconclusive"),
        ("wrong panic path",red.replace(f"crates/tria/tests/{TARGET}.rs","crates/tria/src/import.rs",1),101,"inconclusive"),
        ("compile failure",f"error[E0308]: mismatched types\nerror: could not compile `tria` (test \"{TARGET}\")",101,"inconclusive"),
    ]
    for name,log,rc,want in cases:
        result=classify_native(log,rc)
        assert result["status"]==want,(name,result,want)
    return {"scope":"pure synthetic classifier controls; no native rendering or asset runtime", "passed":len(cases),"cases":[c[0]for c in cases]}

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        print(json.dumps(self_test(),indent=2))
    else:
        log=Path(sys.argv[1]).read_text()
        rc=int(Path(sys.argv[2]).read_text())
        result=classify_native(log,rc)
        print(json.dumps(result,indent=2))
        sys.exit(0 if result["status"] in ("confirmed_documented_compatibility_gap","observed_no_gap") else 1)
