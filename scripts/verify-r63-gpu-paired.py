#!/usr/bin/env python3
"""Exact causal same-runner retained HDR/froxel and corrected R63 TAA."""
import argparse,hashlib,json,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
HISTORY_SHA="9916acc2895dfec9c59c54eecf581614446588169635a060d529776c98154ac0"
OLD="36eebf264ba67904b12113efe74f791cca8d6d77"
OLD_TREE="34d9507e38c164490ead9d058636d822997a3c43"
NEW="c68ffdb348b72229adec4704c311289ce072938b"
NEW_TREE="cf3a36becbc0ce3f5839aa2890982e8e289ef6a6"
COMMON={
"crates/tria-wgpu/Cargo.lock":"30ef49952d97e9de8e4d00e965ce1b7ba4752d10c17a3097150bf108498eb79d",
"crates/tria-wgpu/tests/r61_hdr_offaxis_gpu.rs":"285fdb434c8c546aa2f41866da1efd362da399a413b8c9c07c7507452989b610",
"crates/tria-wgpu/tests/r62_orthographic_froxel.rs":"8c532ef4d6f2676d802786b71566ba7862e5befb711a39466c6dcbf587c12ae6",
"scripts/verify-r62-orthographic-froxel.py":"89a73c219c29be32c59a4271a99442c0a4ea59f99053bb14eaa5d9512b2ab99e",
"scripts/verify-r63-taa-previous-clip.py":"7cc48bad0e4941f8ebb33ba216283bc5b78e3a0cc49a900766e177c6bcf44499",
"rustfmt.toml":"5194f8f32437b56faaa5184fe4f763590bcd8cce3019e5f6e21774ba650b799f"}
TAA_TEST="crates/tria-wgpu/tests/r63_taa_previous_clip.rs"
SHADER="crates/tria-wgpu/shaders/advanced_v6.wgsl"
PINS={"old":{**COMMON,TAA_TEST:"1fbc17ba7470431e9d3c8e0f60b2f5a10627149cca0762e4562cb7ff1f614fe3",SHADER:"95ff20565f9f1a62a91155d0d77e2fc9b797a2b6045e53273a4e6715fe440576"},
"new":{**COMMON,TAA_TEST:"46bf3d40306f31de99b52d56902e2945ec447b7cc59dd68710c05aebc61200a6",SHADER:"efc793ad263bd07f048c442d4b6c2fb066b877871dfe9ab6d44964e73d4d2608"}}
def need(v,m):
    if not v:raise ValueError(m)
def obj(f):return json.loads(f.read_bytes())
def read_raw(path,reference,count):
    fs=list(path.iterdir())
    need(all(f.is_file() and not f.is_symlink() and f.suffix==".rgba" for f in fs),"exact regular actual raw "+str(path))
    data={f.name:f.read_bytes() for f in fs}
    actual={n:{"bytes":len(b),"sha256":H(b)} for n,b in data.items()}
    need(len(actual)==count and actual.keys()==reference.keys() and all(actual[n]["bytes"]==reference[n]["bytes"] and len(data[n])%4==0 for n in actual),"exact full raw inventory/extent")
    return data,actual
def compare_maps(actual,maps):
    differences={k:sorted(n for n in actual if actual[n]!=m[n]) for k,m in maps.items()}
    return {"matchedWholeMaps":sorted(k for k,v in differences.items() if not v),"unmatchedNamesByMap":differences,"exactWholeMatch":any(not v for v in differences.values())}
def actual_pair_changes(a,b):
    need(set(a)==set(b),"exact same-run raw names")
    result={}
    for n in sorted(a):
        old,new=a[n],b[n]
        need(len(old)==len(new),"same-run complete extent")
        if old==new:continue
        d=[(i,x,y) for i,(x,y) in enumerate(zip(old,new)) if x!=y]
        result[n]={"oldSha256":H(old),"newSha256":H(new),"changedPixels":len({i//4 for i,x,y in d}),"changedChannels":len(d),"maxAbs":max(abs(x-y) for i,x,y in d)}
    return result
def history_check(p):
    b=p.read_bytes();need(H(b)==HISTORY_SHA,"exact pinned actual historical map")
    m=json.loads(b);h=m["hdr"]
    need(m["schema"]=="tria-r63-paired-actual-history-map-v1" and m["failedCombined"]["verifiedScopedReplayWithObservedFailure"] and m["failedCombined"]["historicalHdrParityFailure"] and m["failedCombined"]["rawCount"]==1854 and m["failedCombined"]["independentReplays"]==16 and not m["failedCombined"]["r62OrR63Executed"],"exact independently audited preceding actual failure")
    need(set(h["acceptedRaw"])==set(h["failedCurrentRaw"]) and len(h["acceptedRaw"])==194,"exact historical 194 input names")
    changes={n for n in h["acceptedRaw"] if h["acceptedRaw"][n]!=h["failedCurrentRaw"][n]}
    need(changes==set(h["knownCrossOriginalDelta"]) and len(changes)==98 and h["unchangedBuffers"]==96 and h["changedChannels"]=={"R":492,"B":266} and h["signedDeltas"]=={"-1":130,"1":628} and h["maxAbs"]==1 and sum(x["changedPixels"] for x in h["knownCrossOriginalDelta"].values())==758,"exact observed archived cross-original one-code diff inventory, not a tolerance")
    for n,d in h["knownCrossOriginalDelta"].items():need(d["before"]==h["acceptedRaw"][n] and d["current"]==h["failedCurrentRaw"][n],"exact known cross-original delta hashes")
    f=m["froxel"];need(set(f["acceptedRawMaps"])=={"historical_combined_corrected","same_runner_corrected"} and len(f["acceptedRawMaps"]["same_runner_corrected"])==85 and f["priorWithinPairChanged"]==12 and f["priorWithinPairUnchanged"]==73 and f["priorCrossOriginalChanged"]==11,"exact accepted history provenance")
    need(m["taa"]["admittedRawCount"]==144 and m["taa"]["admittedRed"]==8 and len(m["taa"]["admittedOldRaw"])==144,"exact actual admitted TAA baseline map")
    return m
def arm(root,h,which):
    d=root/which
    expected={"hdr/actual.exit":"0","hdr/primary.exit":"0","froxel/pure.exit":"0","froxel/actual.exit":"0","froxel/primary.exit":"0","taa/pure.exit":"0","taa/actual.exit":"101" if which=="old" else "0","taa/primary.exit":"0"}
    actual={p.relative_to(d).as_posix():p.read_text().strip() for p in d.rglob("*.exit")}
    need(actual==expected,"exact actual arm exits "+which)
    need((d/"status-before.txt").read_bytes()==(d/"status-after.txt").read_bytes()==b"","both pristine literal source arms")
    hd=obj(d/"hdr/primary.json");fr=obj(d/"froxel/primary.json");ta=obj(d/"taa/primary.json")
    need(hd["schema"]=="tria-r61-native-offaxis-hdr-subviews-independent-v1" and hd["backend"]=="gpu" and hd["phase"]=="corrected" and hd["classification"]=="confirmed_offaxis_profile_applied" and hd["exit"]==0 and hd["raw_count"]==194 and set(hd["modes"])=={"full1","full4"} and all(x=={"desired":20,"controls":16,"gaps":0,"rgba_files":97,"depth_files":0} for x in hd["modes"].values()),"actual exact retained HDR primary "+which)
    need(fr["verified"] and fr["classification"]=="green" and fr["redTargets"]==0 and fr["actualExit"]==0 and fr["rawFiles"]==85 and [fr["modes"][str(m)]["rows"] for m in (0,1,2)]==[27,27,31] and fr["modes"]["2"]["fallbackDifferingPixels"]>0,"actual exact retained froxel primary "+which)
    need(all(fr["modes"][str(m)]["classification"]=="guarded_green" and len(fr["modes"][str(m)]["targets"])==3 and all(x["completeSameWorldExact"] and not x["old"] for x in fr["modes"][str(m)]["targets"]) for m in (0,1)),"all6 current same-world froxel targets "+which)
    need(ta["verified"] and ta["classification"]==("red" if which=="old" else "green") and ta["actualExit"]==(101 if which=="old" else 0) and ta["pureExit"]==0 and ta["redTargets"]==(8 if which=="old" else 0) and ta["rawFiles"]==144 and [(s["mode"],s["width"]) for s in ta["scopes"]]==[(m,w) for m in range(3) for w in (1,2)],"actual strict focused TAA primary "+which)
    need(sum(len(s["targets"]) for s in ta["scopes"])==8 and all(t["old"]==(which=="old") and t["completeColdExact"]==(which=="new") for s in ta["scopes"] for t in s["targets"]),"all8 actual target status "+which)
    data={};maps={}
    for name,receipt,ref,count in (("hdr",hd,h["hdr"]["acceptedRaw"],194),("froxel",fr,h["froxel"]["acceptedRawMaps"]["same_runner_corrected"],85),("taa",ta,h["taa"]["admittedOldRaw"],144)):
        data[name],maps[name]=read_raw(d/name/"raw",ref,count)
        if name=="hdr":need({n:r["sha256"] for n,r in maps[name].items()}==receipt["raw_sha256"],"exact actual primary raw hash HDR")
        else:need(maps[name]==receipt["raw"] and all(r["bytes"]==65536 for r in maps[name].values()),"exact actual primary full raw "+name)
    return {"data":data,"rawMaps":maps,"adapters":{"hdr":hd["adapters"],"froxel":fr["actualAdapters"],"taa":ta["actualAdapters"]},"primaryReceipts":{lane:H((d/lane/"primary.json").read_bytes()) for lane in ("hdr","froxel","taa")},"exits":actual}
def compare(root,history):
    h=history_check(history)
    pins=(root/"source-pins.txt").read_text().splitlines()
    need(len(pins)==6 and re.fullmatch(r"helper=[0-9a-f]{40}",pins[0]) and re.fullmatch(r"helper_tree=[0-9a-f]{40}",pins[1]) and pins[2:]==["old="+OLD,"old_tree="+OLD_TREE,"new="+NEW,"new_tree="+NEW_TREE],"exact immutable literal source ancestry")
    expected=[f"{sha}  {arm}/{n}" for arm,rows in PINS.items() for n,sha in sorted(rows.items())]
    need((root/"fixture-files.sha256").read_text().splitlines()==expected,"exact fixture/source/lock/guard SHA rows both arms")
    need(H((root/"old-taa-normalized.rs").read_bytes())==PINS["new"][TAA_TEST],"old frozen literal rustfmt preview equals exact normalized new fixture")
    need((root/"fetch.exit").read_text().strip()=="0" and b"rustc 1.101.0" in (root/"rustc.txt").read_bytes() and b"cargo 1.101.0" in (root/"cargo.txt").read_bytes(),"exact shared locked native toolchain and fetch")
    a=arm(root,h,"old");b=arm(root,h,"new")
    need(a["adapters"]==b["adapters"] and all(len(a["adapters"][n])==k for n,k in (("hdr",2),("froxel",3),("taa",3))),"exact same actual adapters and supported tier scopes")
    changes={k:actual_pair_changes(a["data"][k],b["data"][k]) for k in ("hdr","froxel","taa")}
    wanted={f"mode{m}-width{w}-{kind}-warm{suffix}.rgba" for m in (0,1) for w in (1,2) for kind in ("far","near") for suffix in ("","-repeat")}
    targetExact=True
    for n in wanted:
        cold="-".join(n.split("-")[:2])+"-cold.rgba";valid="-".join(n.split("-")[:2])+"-valid-warm.rgba"
        targetExact &= a["data"]["taa"][n]==a["data"]["taa"][valid]!=a["data"]["taa"][cold] and b["data"]["taa"][n]==b["data"]["taa"][cold]
    anchors={arm:{"hdr":compare_maps(raw["hdr"],{"accepted_r61_corrected":h["hdr"]["acceptedRaw"],"failed_r63_original_corrected":h["hdr"]["failedCurrentRaw"]}),"froxel":compare_maps(raw["froxel"],h["froxel"]["acceptedRawMaps"]),"taaVsHistoricalOld":compare_maps(raw["taa"],{"admitted_r63_old":h["taa"]["admittedOldRaw"]})} for arm,raw in (("old",a["rawMaps"]),("new",b["rawMaps"]))}
    paired=not changes["hdr"] and not changes["froxel"] and set(changes["taa"])==wanted and targetExact
    # The previous wrapper remains a failed historical comparison. Anchor
    # diagnostics cannot substitute for an exact same-run result.
    linked=all(anchors[arm][lane]["exactWholeMatch"] for arm in ("old","new") for lane in ("hdr","froxel")) and anchors["old"]["taaVsHistoricalOld"]["exactWholeMatch"]
    return {"verified":paired,"pairedScopeVerified":paired,"historicalAnchorLinked":linked,"historicalAnchorDiagnostics":anchors,"priorFailedWrapperUnchanged":True,"historicalMapSha256":HISTORY_SHA,"previousFailedCombined":h["failedCombined"],"previousHdrCrossOriginal":{k:h["hdr"][k] for k in ("changedBuffers","unchangedBuffers","changedChannels","signedDeltas","maxAbs","exactCoordinatesSha256")},"sourcePins":pins,"actualAdapters":a["adapters"],"primaryReceipts":{"old":a["primaryReceipts"],"new":b["primaryReceipts"]},"actualExits":{"old":a["exits"],"new":b["exits"]},"rawCountPerArm":423,"rawTotal":846,"pairedHdrExact":not changes["hdr"],"pairedFroxelExact":not changes["froxel"],"taaTargetWarmRepeatsExact":targetExact,"taaExpectedChanged":sorted(wanted),"taaActualChanged":len(changes["taa"]),"taaActualUnchanged":144-len(changes["taa"]),"actualSameRunnerChanges":changes,"rawMaps":{"old":a["rawMaps"],"new":b["rawMaps"]},"scope":"Exact same-runner corrected retained HDR194 and froxel85 plus TAA old red/new green with only16 target/repeat changes and128 exact controls. Historical anchors reported separately; no cross-host tolerance, prior-wrapper success or established external cause."}
def main():
    p=argparse.ArgumentParser()
    for n in ("root","history","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    try:r=compare(a.root,a.history)
    except Exception as e:r={"verified":False,"pairedScopeVerified":False,"error":str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k not in ("rawMaps","actualSameRunnerChanges","historicalAnchorDiagnostics")},sort_keys=True))
    raise SystemExit(0 if r["verified"] else 1)
if __name__=="__main__":main()
