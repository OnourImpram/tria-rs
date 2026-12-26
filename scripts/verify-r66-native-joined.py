#!/usr/bin/env python3
"""Join genuine R66 native full runs, immutable qualified slices and all owner evidence."""
import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
SPLITTER_SHA="8a35776cda6b15d2aff9a0ae5a2ef5958a78adfbcbaf850a87d2c974891fbcf5"
R66=r"R66[_ /][^\r\n]+"
R57=r"R57[_ /][^\r\n]+"
TEST=r"(?m)^test ([A-Za-z0-9_]+) \.\.\. "
LUT_OLD={"debug":"852f6c4da0d5fc9959da09585e05b83de1e42af9b9248a2ffca279481cc41fd7",
         "release":"4ce4ec1a7847d7b3641313514b4c9a4de07007c43dcca4ce49c0e69622203e3a"}
PLY_OLD={"geometry-debug":"c5fe36ccc45e6670cc5b4d580a88111ba9336a559fe67b2a6c67a68ec4c97a5a",
         "geometry-release":"9de0c880ebb5b1d900489e6f88efae73f7eb5f45674b05e6fcb9054f07241b89",
         "facade-debug":"37d4471735ce97f0d70a6da4ee22c1a20bc371c3f80376de5fe2fa2ffdafe01a",
         "facade-release":"e9d7d552bbdf8e1b8c26b94536905769b32b90ac8ca4d99fe08fe570f00a65d3"}


def require(condition,detail):
    if not condition:
        raise AssertionError(detail)


def bind_bytes(actual,block,record):
    offset=record["raw_byte_offset"]
    require(type(offset) is int and 0<=offset<=len(actual)-len(block),"exact actual byte offset")
    require(len(block)==record["raw_bytes"] and H(block)==record["raw_sha"],"exact actual block digest")
    require(actual.count(block)==1 and actual[offset:offset+len(block)]==block,"unique full actual block")
    return offset,offset+len(block)


def remove_intervals(actual,intervals):
    pieces=[]
    end=0
    for start,stop in sorted(intervals):
        require(end<=start<stop<=len(actual),"nonoverlapping actual block intervals")
        pieces.append(actual[end:start])
        end=stop
    pieces.append(actual[end:])
    return b"".join(pieces)


def joined(root):
    read=lambda n:(root/n).read_bytes()
    obj=lambda n:json.loads(read(n))
    zero=lambda n:require(read(n)==b"0\n",f"zero exit {n}")
    splitter=Path(__file__).with_name("verify-r66-native-full.py")
    require(H(splitter.read_bytes())==SPLITTER_SHA,"exact inventory source")
    frozen=runpy.run_path(str(splitter),run_name="pinned_r66_full")
    profiles=frozen["PROFILES"];specs=frozen["TARGETS"];retained=frozen["R57_TARGETS"]
    data={}; target_files=set(); ply_files=set()
    source_summary={}
    for mode,profile,stem,prior in (
        ("debug","debug-full","r66-actual","r65-actual"),
        ("release","release-six","r66-release-six","r65-release-six"),
    ):
        cfg=profiles[profile]
        actual=read(stem+".log")
        for n in (stem+".exit",f"r66-{mode}-inventory.exit",f"prior-r65/{prior}.exit",
                  f"prior-r65/r65-{mode}-inventory.exit"):
            zero(n)
        inv=obj(f"r66-{mode}-inventory.json")
        require(inv["schema"]=="tria-r66-native-full-exact-prior-view-v1"
            and inv["classification"]=="exact_r65_prior_and_r66_named_inventory"
            and inv["profile"]==profile and inv["actual_exit"]==0
            and inv["actual_raw_sha256"]==H(actual) and inv["actual_raw_bytes"]==len(actual)
            and inv["actual_exit_sha256"]==H(read(stem+".exit")),f"{mode} actual inventory identity")
        for field,name in (("full_counts","full"),("full_groups","full_groups"),("full_named","full_named"),
                           ("new_markers","new_markers"),("new_passed","new_passed"),
                           ("prior_counts","prior"),("prior_groups","prior_groups"),("prior_named","prior_named"),
                           ("prior_all_marker_count","prior_markers"),("prior_r65_marker_count","r65_markers"),
                           ("prior_r65_marker_sha","r65_digest")):
            require(inv[field]==cfg[name],f"{mode} exact inventory {field}")
        require(inv["retained_r63_guard_sha256"]==frozen["R63_GUARD_SHA"]
            and inv["retained_r65_guard_sha256"]==frozen["R65_GUARD_SHA"]
            and inv["ply_owner_guard_sha256"]==frozen["PLY_GUARD_SHA"],"exact inventory parser inputs")
        wanted={v["label"]:(k,v) for k,v in specs.items() if not cfg["release"] or v["release"]}
        require(set(wanted)==set(inv["new_targets"]),f"{mode} exact current targets")
        saved={}
        intervals=[]
        marker_rows=[]
        for label,(key,spec) in wanted.items():
            rec=inv["new_targets"][label]
            require((rec["package"],rec["target"])==key and rec["passed"]==spec["passed"]
                    and rec["markers"]==spec["markers"] and rec["test_names"]==sorted(spec["names"]),
                    f"{mode} exact target identity {label}")
            name=f"{mode}-{label}.log"
            require(rec["file"]==name,"exact target filename")
            block=read("r66-targets/"+name)
            target_files.add(name)
            intervals.append(bind_bytes(actual,block,rec))
            rows=re.findall(R66,block.decode())
            require(D(rows)==rec["marker_sha"] and len(rows)==spec["markers"],
                    f"{mode} exact current block markers {label}")
            require(spec["digest"] is None or D(rows)==spec["digest"],f"{mode} expected marker digest {label}")
            require(sorted(re.findall(TEST,block.decode()))==sorted(spec["names"]),f"{mode} exact names {label}")
            marker_rows.extend(rows);saved[label]=(rec,block,rows)
            if spec["ply"]:
                slice_name=f'{spec["ply"]}-{mode}'
                require(rec["ply_slice"]==slice_name+".log","exact new PLY slice label")
                require(read(f"r66-ply-slices/{slice_name}.log")==block,"exact new PLY slice bytes")
                zero(f"r66-ply-slices/{slice_name}.exit")
                ply_files.update({slice_name+".log",slice_name+".exit"})
        require(D(marker_rows)==inv["new_marker_sha"]
                and sorted(marker_rows)==sorted(re.findall(R66,actual.decode())),f"{mode} full R66 markers")
        old_view=read("prior-r65/"+prior+".log")
        require(old_view==remove_intervals(actual,intervals)
                and H(old_view)==inv["prior_view_sha256"] and len(old_view)==inv["prior_view_bytes"]
                and not re.findall(R66,old_view.decode()),f"{mode} exact derived R65 full view")
        prior_inv=obj(f"prior-r65/r65-{mode}-inventory-receipt.json")
        require(prior_inv["classification"]=="exact_r64_prior_and_r65_named_inventory"
                and prior_inv["actual_raw_sha256"]==H(old_view)
                and prior_inv["actual_raw_bytes"]==len(old_view)
                and prior_inv["full_counts"]==cfg["prior"]
                and prior_inv["full_groups"]==cfg["prior_groups"]
                and prior_inv["full_named"]==cfg["prior_named"]
                and prior_inv["new_markers"]==cfg["r65_markers"]
                and prior_inv["new_marker_sha"]==cfg["r65_digest"],"exact R65 prior inventory")
        rv={v["label"]:(k,v) for k,v in retained.items() if not cfg["release"] or v["release"]}
        require(set(rv)==set(inv["retained_r57_targets"]),f"{mode} exact prior R57 targets")
        for label,(key,spec) in rv.items():
            rec=inv["retained_r57_targets"][label]
            require((rec["package"],rec["target"])==key and rec["marker_sha"]==spec["digest"]
                and rec["passed"]==spec["passed"] and rec["markers"]==spec["markers"] and
                rec["test_names"]==sorted(spec["names"]),f"{mode} prior R57 identity {label}")
            name=f"{label}-{mode}"
            require(rec["ply_slice"]==name+".log","exact prior PLY slice label")
            block=read("r66-ply-slices/"+name+".log")
            start,stop=bind_bytes(actual,block,rec)
            require(all(stop<=a or b<=start for a,b in intervals) and old_view.count(block)==1,
                "prior R57 bytes retained exactly once")
            require(D(re.findall(R57,block.decode()))==spec["digest"],"prior R57 marker digest")
            zero("r66-ply-slices/"+name+".exit")
            ply_files.update({name+".log",name+".exit"})
        require(inv["ply_slice_count"]==(4 if mode=="debug" else 2),"exact PLY slice count")
        data[mode]=(inv,actual,saved)
        source_summary[mode]={"actual_sha256":H(actual),"actual_bytes":len(actual),
             "prior_r65_view_sha256":H(old_view),"full_counts":cfg["full"],"groups":cfg["full_groups"],
             "new_markers":cfg["new_markers"],"new_marker_sha256":inv["new_marker_sha"]}
    require({p.name for p in (root/"r66-targets").iterdir()}==target_files and len(target_files)==11,
            "exact full extracted target set")
    require({p.name for p in (root/"r66-ply-slices").iterdir()}==ply_files and len(ply_files)==12,
            "exact six PLY slice log/exit pairs")
    zero("prior-r65/r65-joined-guard.exit")
    old=obj("prior-r65/r65-joined-guard.json")
    require(old["classification"]=="all_r65_native_exact_scoped_controls_pass"
        and old["debug_passed"]==1470 and old["release_six_passed"]==849
        and old["all_exit_files_zero"]==217,"unmodified R65 exact cumulative joined guard")
    old_exits=list((root/"prior-r65").rglob("*.exit"))
    require(len(old_exits)==218 and all(p.read_bytes()==b"0\n" for p in old_exits),
            "isolated exact retained R65 exit inventory")

    # Native LUT: four actual scoped runs, exact full raw and historical branch
    # split. Bind every focused receipt and marker back to the full current log.
    zero("r66-lut-corrected.exit");zero("lut/joined.exit")
    ljoined=obj("lut/joined.log")
    require(ljoined["classification"]=="native_cpu_display_lut_both_profiles_exact","LUT owner join")
    lut={};lut_raw={}
    for mode,(_,actual,saved) in data.items():
        for phase,n,markers,changed,unchanged in (("legacy",44,23,0,44),("desired",62,42,12,32)):
            stem=f"lut/{mode}-{phase}"
            zero(stem+".exit");zero(stem+"-guard.exit")
            rawlog=read(stem+".log")
            receipt=obj(stem+".receipt.json")
            require(read(stem+".receipt.json")==read(stem+"-guard.log"),"exact LUT guard receipt/stdout")
            record,block,rows=saved["r66-lut-"+phase]
            require(receipt["phase"]==phase and receipt["actual_exit"]==0 and
                    receipt["classification"]==("confirmed_legacy_capability_gap" if phase=="legacy" else "confirmed_scoped_capability")
                    and receipt["log_sha256"]==H(rawlog) and
                    receipt["markers"]==sorted(rows)
                    and receipt["marker_sha256"]==record["marker_sha"]
                    and sorted(receipt["tests"])==record["test_names"] and
                    sorted(re.findall(R66,rawlog.decode()))==sorted(rows)
                    and sorted(re.findall(TEST,rawlog.decode()))==record["test_names"],
                    f"{mode} {phase} exact focused-to-full LUT binding")
            folder=root/(stem+"-raw")
            files={p.name:p.read_bytes() for p in folder.iterdir()}
            require(len(files)==receipt["buffer_count"]==n and set(files)==set(receipt["raw"])
                    and len(rows)==markers,"exact LUT complete buffers")
            require(all(receipt["raw"][name]=={"size":len(b),"sha256":H(b)}
                        for name,b in files.items()),"exact LUT raw member SHA")
            h=receipt["historical_baseline"]
            require(h["receipt_sha256"]==LUT_OLD[mode] and len(h["changed"])==changed
                    and len(h["unchanged"])==unchanged and not set(h["changed"])&set(h["unchanged"]),
                    "exact historical LUT scope")
            require(set(h["changed"])==(set(receipt["target_color_files"]) if phase=="desired" else set()),
                    "only intended historical LUT color changes")
            require(ljoined["profiles"][phase]=={"actual_buffers_each":n,"debug_release_full_raw_exact":True,
                    "actual_markers_each":markers,"historical_common_changed":changed,
                    "historical_common_unchanged":unchanged},"exact LUT owner join summary")
            lut[mode+"-"+phase]={"full_sha256":H(block),"focused_sha256":H(rawlog),
                                 "receipt_sha256":H(read(stem+".receipt.json")),"buffers":n,
                                 "markers":markers,"historical_changed":changed,"historical_unchanged":unchanged}
            lut_raw[mode,phase]=files
    for phase in ("legacy","desired"):
        require(lut_raw["debug",phase]==lut_raw["release",phase],"LUT debug-release full bytes exact")

    # Clip: actual qualified full slices (no duplicate runtime), exact old map
    # replay and owner binding to current complete raw logs.
    zero("r66-clip-corrected.exit");zero("clip/guard.exit");zero("clip/binding.exit")
    clip=obj("clip/binding.json");cg=obj("clip/guard.json")
    require(clip["classification"]=="all_r66_clip_corrected_and_exact_old_controls"
        and cg["classification"]=="immutable_authored_retime_controls_pass"
        and clip["corrected_guard_replayed_sha256"]==H(read("clip/guard.json"))
        and clip["old_original_provenance"]["artifact"]==17901770199
        and clip["old_map_sha256"]=="f45d4e39c095de6ddd2c0ff4d3d4841d0dac06081a84c5823b12ecf18f43d2e8",
        "exact clip owner binding")
    for mode,(_,actual,saved) in data.items():
        p=clip["actual_profiles"][mode]
        require(p["whole_actual_sha256"]==H(actual) and p["whole_actual_bytes"]==len(actual)
                and p["actual_exit"]==0 and p["tests"]==5 and p["markers"]==22 and
                p["combined_marker_sha256"]=="4f3f4205a391500d08bc7eb1721dbd43ac96dd3a35d7cea2debfe84edfe4c162"
                and p["full_unique_target_slices"] and clip["retained_legacy_exact"][mode]["legacy_named_rows_and_markers_exact"],
                "clip current actual source and old legacy exact")
        for phase,n,count in (("legacy",2,8),("desired",3,14)):
            rec,block,rows=saved["r66-clip-"+phase]
            name=f"clip/{phase}-{mode}"
            zero(name+".exit")
            require(read(name+".log")==block,"clip complete current full target reuse")
            owner=clip["corrected_profiles"][mode][phase]
            require(owner==cg["profiles"][mode][phase] and owner["actual_log_sha256"]==H(block)
                    and owner["tests"]==n and owner["markers"]==count and owner["marker_sha256"]==rec["marker_sha"],
                    "clip exact owner current control identity")

    # PLY: six complete current slices reused; facade release (both current
    # and R57) runs focused, as do the two retained Gaussian filter selectors.
    zero("r66-ply-corrected.exit");zero("ply/joined.exit")
    pl=obj("ply/joined.json")
    require(pl["classification"]=="all_r66_ply_corrected_green_and_retained_controls" and
            pl["old_provider_artifact"]==17901770199 and
            pl["old_archive_sha256"]=="9b34a5c4bed09610668b89bac93e822ef5d5ea52a64e6cf123cdd5fe2c7ad2f7" and
            pl["official_sha256"]==H(read("ply/official-reference.log"))=="74222f1e643c8bbad075b935ba9a27f7e948968bc4da0b7c7977fa29d2372333",
            "exact PLY owner join + single official r188 receipt")
    expected_reuse={n[:-4] for n in ply_files if n.endswith(".log")}
    actual_sources=dict(line.split("\t") for line in read("ply/test-inputs.tsv").decode().splitlines())
    require(len(actual_sources)==len(read("ply/test-inputs.tsv").decode().splitlines())==8
            and set(actual_sources)==expected_reuse|{"facade-release","prior-facade-release"}
            and all(actual_sources[n]=="verified-full-target-slice" for n in expected_reuse)
            and actual_sources["facade-release"]==actual_sources["prior-facade-release"]=="focused-command",
            "exact six PLY reused slices plus two genuine focused facade releases")
    for name in expected_reuse:
        require(read("ply/"+name+".log")==read("r66-ply-slices/"+name+".log"),"exact PLY runner copied actual slice")
        require(read("ply/"+name+".exit")==read("r66-ply-slices/"+name+".exit")==b"0\n","exact PLY slice RC")
    for mode,(inv,_,saved) in data.items():
        for lane,n,count in (("geometry",9,32),("facade",2,4)):
            label=f"{lane}-{mode}"
            for name in (label,label+"-guard","prior-"+label):zero("ply/"+name+".exit")
            receipt=obj("ply/"+label+"-guard.json")
            actual=read("ply/"+label+".log")
            require(receipt==pl["profiles"][label] and receipt["classification"]=="confirmed_no_gap"
                    and receipt["baseline_prior_rows_exact"] and receipt["baseline_receipt_sha256"]==PLY_OLD[label]
                    and (receipt["tests"],receipt["passed"],receipt["failed"],receipt["markers"],receipt["exit"])==(n,n,0,count,0)
                    and receipt["raw_sha256"]==H(actual) and receipt["raw_bytes"]==len(actual)
                    and receipt["marker_sha_no_lf"]==D(re.findall(R66,actual.decode())),"exact PLY actual owner receipt")
            if mode=="debug" or lane=="geometry":
                rec,block,_=saved["r66-ply-"+lane]
                require(actual==block and rec["marker_sha"]==receipt["marker_sha_no_lf"],"exact PLY full actual marker reuse")
                before=inv["retained_r57_targets"]["prior-"+lane]
                oldrows=re.findall(R57,read("ply/prior-"+label+".log").decode())
                require(D(oldrows)==before["marker_sha"]==pl["retained"][label]["marker_sha"],"exact retained R57 current slice")
        zero("ply/gaussian-"+mode+".exit")
        require(pl["retained"]["gaussian-"+mode]["passed"]==2,"exact retained Gaussian selected tests")

    # The R65 subtree is isolated; its exact historical exit count does not
    # include new current owners. The top-level joined process itself has not
    # yet written its own capture exit.
    expected_top={"r66-actual.exit","r66-release-six.exit","r66-debug-inventory.exit","r66-release-inventory.exit",
                  "r66-lut-corrected.exit","r66-clip-corrected.exit","r66-ply-corrected.exit"}
    require({p.name for p in root.glob("*.exit")}==expected_top,"exact top-level actual exit set")
    for folder,n in (("lut",9),("clip",6),("ply",17),("r66-ply-slices",6)):
        require(len(list((root/folder).rglob("*.exit")))==n,f"exact {folder} exit count")
    exits=list(root.rglob("*.exit"))
    require(len(exits)==263 and all(p.read_bytes()==b"0\n" for p in exits),"all exact current native exits zero")
    return {"schema":"tria-r66-native-combined-actual-joined-v1",
          "classification":"all_r66_native_exact_scoped_controls_pass",
          "actual_profiles":source_summary,"debug_passed":1490,"release_six_passed":867,
          "retained_r65_joined_sha256":H(read("prior-r65/r65-joined-guard.json")),
          "retained_r65_exit_files":218,"all_exit_files_zero_before_joined_exit":len(exits),
          "lut":{"focused":lut,"debug_release_full_raw_exact":{"legacy":44,"desired":62},"total_raw_buffers":212,
                 "owner_joined_sha256":H(read("lut/joined.log"))},
          "clip":{"owner_binding_sha256":H(read("clip/binding.json")),"both_full_profiles_unique":True},
          "ply":{"owner_joined_sha256":H(read("ply/joined.json")),"official_r188_sha256":pl["official_sha256"],
                 "actual_reused_target_slices":6,"focused_facade_releases":2,"gaussian_selected_profiles":2},
          "scope":"Current genuine native full and separate focused CPU LUT runs, retained qualified prior views and independent owner controls; not physical GPU, Web LUT, or universal performance proof."}


def self_test():
    a=b"prefix\nblock one\nold row\nblock two\nsuffix\n"
    b=b"block one\n";c=b"block two\n"
    def rec(x):
        return {"raw_byte_offset":a.index(x),"raw_bytes":len(x),"raw_sha":H(x)}
    one=bind_bytes(a,b,rec(b));two=bind_bytes(a,c,rec(c))
    require(remove_intervals(a,[two,one])==b"prefix\nold row\nsuffix\n","pure exact reconstruction")
    rejects=0
    for fn in (lambda:bind_bytes(a,b,{**rec(b),"raw_byte_offset":0}),
               lambda:bind_bytes(a,b,{**rec(b),"raw_sha":"0"*64}),
               lambda:bind_bytes(a+b,b,rec(b)),
               lambda:remove_intervals(a,[one,one]),
               lambda:remove_intervals(a,[(0,len(a)+1)])):
        try:fn()
        except AssertionError:rejects+=1
        else:raise AssertionError("synthetic joined mutation accepted")
    print(json.dumps({"classification":"synthetic_join_binding_only_no_runtime","positive":1,"rejected":rejects},sort_keys=True))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path)
    p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    if a.self_test:
        require(a.root is None,"self-test no actual root")
        self_test()
    else:
        require(a.root is not None,"actual root required")
        print(json.dumps(joined(a.root),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
