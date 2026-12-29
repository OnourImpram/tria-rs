#!/usr/bin/env python3
"""Independently bind immutable genuine R95 old actual and current corrected software Vulkan."""
import argparse,json,re,runpy
from pathlib import Path
EXPECTED_ORIGIN={
  "schema": "tria-r95-gpu-prior-r95-old-genuine-actual-origin-v1",
  "run": 52577234163,
  "job": 162685129570,
  "artifact": 18168461872,
  "conclusion": "success",
  "helper": "13d5c0e9ad16fde2a9d873ceeb3236c366701212",
  "helperTree": "6079cd90dd5b9ccda58c9077bca73fd6e39859f9",
  "oldCanonical": "e0ac98b310f71cc1a9965a564c9c57d208a52043",
  "oldCanonicalTree": "fbc1d1b15370dd1ee43030f994654a14009f5b40",
  "canonical": "d1d0e15deef285e73ecb1634e075e166db0b77f2",
  "canonicalTree": "b51b12e7bb92079ed8352d8c01a7ec896a3c7f57",
  "archive": {
    "bytes": 704406,
    "sha256": "1d8e1bfebc266508d737e65a2769bc8dc1daa20f5f78b439c77b0e34bc29e0bf"
  },
  "manifest": {
    "bytes": 106823,
    "sha256": "622a0a315d81087fe543d1314783d3cff3f13bcb602bb2cda59f285ddf7023b2"
  },
  "crc": 976,
  "manifestRows": 975,
  "log": {
    "bytes": 1448890,
    "sha256": "9a4330fba87d135674718c6e24ec0aba0463521fee95af5818b655f28933dfc3"
  },
  "independent": {
    "bytes": 407040,
    "sha256": "d567280ac50a7d6cedcfd1254270666091b43ed7e00a73cef570ebb2771eb059"
  },
  "independentGzip": {
    "bytes": 31543,
    "sha256": "84db39156b745fbcc1dd276514fa646078be35d76cadc078d8c473a7a2d85507"
  },
  "independentEncoded": {
    "bytes": 42060,
    "sha256": "3b6016250646830eaddfb7a237b48f43c9c29b9a8b392152f62071d6f4d0b542"
  },
  "memberPins": {
    "r95-old-primary": {
      "raw": {
        "bytes": 188174,
        "sha256": "9f35fcced07a3fc611239530ab78361b83dec3951d4dfe1a35786f91c4a18575"
      },
      "gzip": {
        "bytes": 10698,
        "sha256": "f3b01a68eabb624678622348b1475a1626acea7fbe9c43d969f2988990d08d97"
      },
      "encoded": {
        "bytes": 14264,
        "sha256": "34f6716055d1be83f3f91bd50ad804296d5116aebfba83e05c296bcef63f0977"
      },
      "archiveMember": "primary-receipt.json"
    },
    "r95-old-source": {
      "raw": {
        "bytes": 869,
        "sha256": "605d4aa685d191458de544de0ab1b7109c90371dcb4c9de9aed717cc445593ac"
      },
      "gzip": {
        "bytes": 531,
        "sha256": "5c1745b427f0f0940a7b50e456c2c861516744d91209fd6c2bac914cfe6fef82"
      },
      "encoded": {
        "bytes": 708,
        "sha256": "930ac42d9f3f010e1e99da9780e6715c94c21937d57365fed27ad686ef046352"
      },
      "archiveMember": "source-before.json"
    },
    "r95-old-retained": {
      "raw": {
        "bytes": 78646,
        "sha256": "5cf11bf74653d647b6ae393c9096a9a0f793f1678a51009edf5d8795a5c4d889"
      },
      "gzip": {
        "bytes": 5940,
        "sha256": "a5bf0f0a89a967c7d740107aff5e3d790cb20fdf7d6976dafe547d7404fc5dce"
      },
      "encoded": {
        "bytes": 7920,
        "sha256": "1fc07fdae38446a802226872c03ff87f9a72cdeaf4beb3bcfe27094800c1af92"
      },
      "archiveMember": "retained-receipt.json"
    },
    "r95-old-r94-current": {
      "raw": {
        "bytes": 141280,
        "sha256": "e1b43656e7c66beca2eed2b1e2a20aa844f19ec8d127a786b9b39e46f3122bf7"
      },
      "gzip": {
        "bytes": 9816,
        "sha256": "d20efd5ca4085fbcc0697ff25388675217cd3d47eed7c3cd7756dfc447a03681"
      },
      "encoded": {
        "bytes": 13088,
        "sha256": "e66bbb2785286d33bde9d90094da01d1f0aea1a6e74533b9ebdb2dc9ee68f0b3"
      },
      "archiveMember": "r94-current-receipt.json"
    }
  },
  "oldCarryforward": {
    "bytes": 7204,
    "sha256": "408951e6823245486f1b92c31a60e0a83b780b8e9839123b555cde854c2e11ae"
  },
  "official": {
    "priorRun": 52577234163,
    "priorProducerJob": 162684529110,
    "priorArtifact": 18168776113,
    "priorConclusion": "success",
    "priorOuter": {
      "bytes": 4489862,
      "sha256": "33e7f1ed19f41af85ec2a6c451673b020600a09600a29b79b6616cc52ea7b0cb"
    },
    "priorLog": {
      "bytes": 105939,
      "sha256": "c9f9a072d4f2f8817a67af40c52fa996ea745b2ad15970999f4829d87ec9a1ba"
    },
    "priorInner": {
      "bytes": 4490394,
      "sha256": "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
    },
    "currentSharedArtifact": "r95-official-three-188-corrected",
    "currentSharedProducer": "r188-shared-source"
  },
  "scope": "Exact admitted V1 actual GPU old success, 404 raw and 115 no-call distinct from actual typed; V1 to V3 native source literal. R94 genuine historical archive and same-host old helper retained 472 raw; new helper reruns retained R94 desired only."
}
CURRENT_PRIVATE=[("r95-private-shader","anisotropy_maps::tests::r95_anisotropy_shader_private_binding_scope"),("r95-private-admission","anisotropy_maps::tests::r95_anisotropy_admission_basis_and_limits")]
def history(owner,ret):
    need,rec,strict,packed=[ret[x]for x in ("need","rec","strict","packed")]
    origin_raw=(owner/"r95-old-origin.json").read_bytes();o=strict(origin_raw)
    need(o==EXPECTED_ORIGIN,"exact previously admitted genuine R95 old provenance")
    h,_=packed(owner/"r95-old-independent.gzip64",o["independentEncoded"],o["independentGzip"],o["independent"])
    hp=h["provider"];arc=h["archiveAllMembers"]
    need(h["schema"]=="tria-r95-gpu-anisotropy-maps-independent-old-actual-v1" and (hp["run"],hp["job"],hp["artifact"],hp["helper"],hp["helperTree"],hp["original"],hp["manifest"],hp["log"],hp["conclusion"])==(o["run"],o["job"],o["artifact"],o["helper"],o["helperTree"],o["archive"],o["manifest"],o["log"],"success per root actual terminal"),"independent prior actual origin")
    need(len(arc)==hp["archiveCRC"]==o["crc"]==976 and hp["manifestRows"]==o["manifestRows"]==975 and arc["SHA256SUMS"]==o["manifest"],"exact prior all original member digest inventory")
    statuses=h["processAndTee50"]
    need(len(statuses)==50 and set(n.removesuffix(".exit") for n in statuses if not n.endswith("-tee.exit"))==set(n.removesuffix("-tee.exit")for n in statuses if n.endswith("-tee.exit")) and all(v==("101\n"if n=="compile.exit"else"0\n")and arc[n]==rec(v.encode()) for n,v in statuses.items()),"all 50 old process/tee statuses, genuine API red only")
    v={};payloads={}
    for k,pin in o["memberPins"].items():
        v[k],payloads[k]=packed(owner/(k+".gzip64"),pin["encoded"],pin["gzip"],pin["raw"])
        need(arc[pin["archiveMember"]]==pin["raw"],"literal genuine old actual archive member "+k)
    p=v["r95-old-primary"];s=v["r95-old-source"];r=v["r95-old-retained"];c=v["r95-old-r94-current"];ind=h["primary"];ir=h["retainedR94"]
    need(p["schema"]=="tria-r95-native-gpu-anisotropy-maps-actual-v1"and p["phase"]=="old"and p["prior"] is None and p["adapter"]==ind["adapter"]==ret["ADAPTER"],"actual prior old scope and adapter")
    need(p["compile"]==ind["actualCompile"] and p["runtime"]==ind["actualNamedNativeRuntime"] and p["compile"]["exit"]==101 and sorted(x["code"]for x in p["compile"]["errors"])==["E0432","E0599"]and p["runtime"]["exit"]==0,"actual old genuine desired API absence and healthy named native")
    need((p["completeRawMembers"],len(p["raw"]),p["completeRawBytes"],p["oldGapCharts"],p["healthyCharts"],p["oldNoCallPairs"],p["actualTypedDenials"],len(p["orderedMarkers"]))==(404,404,73745936,38,6,115,0,183),"actual prior old complete native counts")
    need(p["raw"]==ind["completeRaw"]=={n.removeprefix("raw/"):q for n,q in arc.items()if n.startswith("raw/")} and p["orderedMarkers"]==ind["ordered183"] and p["summary"]==ind["summary"] and p["deviceLimits"]==ind["actualDeviceLimits"] and ind["frozenPureReplayLiteral"] is True and ind["formalReceipt"]==o["memberPins"]["r95-old-primary"]["raw"],"actual old all native raw map, geometry and chronology")
    need(s==h["source"]["currentActualSourceReceipt"] and h["source"]["allSourceBeforeAfterExactPureReplay"] is True and s["helper"]==o["helper"] and s["helperTree"]==o["helperTree"] and s["canonical"]==o["oldCanonical"] and s["canonicalTree"]==o["oldCanonicalTree"] and s["paths"]==1063 and s["allLiteral"] and s["trackedClean"] and arc["source-after.json"]==o["memberPins"]["r95-old-source"]["raw"],"actual prior old complete source guard")
    need(r["schema"]=="tria-r95-gpu-selective-retained-actual-v1"and r["actualSoftwareVulkanOnly"] is True and ir["sameHostFrozenReplayLiteral"] is True and ir["retainedReceipt"]==o["memberPins"]["r95-old-retained"]["raw"] and ir["sameHostFormalCurrentReceipt"]==o["memberPins"]["r95-old-r94-current"]["raw"],"actual prior R94 adjacent and frozen replay")
    need(c["raw"]==r["r94"]["allRaw"]==ir["allPriorCurrent472RawActualLiteral"]=={n.removeprefix("retained-r94/"):q for n,q in arc.items()if n.startswith("retained-r94/")} and c["orderedMarkers"]==ir["actualCurrent161Marks"] and c["actualTypedDenials"]==ir["actualCurrent91Typed"]==91 and c["compile"]["exit"]==c["runtime"]["exit"]==0 and len(c["raw"])==472 and c["adapter"]==p["adapter"],"all previous old proof same-host actual prior R94 raw and chronology")
    need(r["r94"]["private"]==ir["actualTwoNamedPrivate"]==[name for _,name in ret["PRIVATE"]] and r["historical"]==ir["historyIndependentR93OlderNotRerun"],"prior genuine named tests and distinct historical scopes")
    rh,ri,rc,ro,rr,rj,_,rp=ret["history"](owner)
    need(rc["raw"]==c["raw"] and rc["summary"]==c["summary"] and rc["orderedMarkers"]==c["orderedMarkers"] and rc["deviceLimits"]==c["deviceLimits"]and rc["official"]==c["official"] and ro["raw"]==ir["allPriorOld354LiteralSubset"] and r["origin"]==rp,"actual previous same-host R94 exact independent prior corrected and original old")
    carry=(owner/"r95-old-v1-v2-v3-carryforward.json").read_bytes();need(rec(carry)==o["oldCarryforward"],"exact prior V1 to V3 source-only carryforward")
    cf=strict(carry);g=cf["gpu"]
    need(cf["V1"]==o["oldCanonical"] and cf["V3"]==o["canonical"] and cf["V3Tree"]==o["canonicalTree"] and g["originalActualReceipt"]==o["independent"] and g["originalActualArchive"]==o["archive"]and g["sourceMap"]==s["sourceMap"] and g["incoming1063"]==1063 and g["literalNativeAndOtherSourceRows"]==1062 and g["noGPUFixtureOrProductChanged"] and g["nativeRaw404Retained472AndOldNoCall115Carry"],"admitted original old source carried without rerun")
    of=o["official"];ho=hp["official"]
    need((ho["run"],ho["job"],ho["artifact"],ho["outer"],ho["log"],ho["inner"],ho["conclusion"])==(of["priorRun"],of["priorProducerJob"],of["priorArtifact"],of["priorOuter"],of["priorLog"],of["priorInner"],"success per root actual terminal")and p["official"]["tar"]==c["official"]["tar"]==of["priorInner"]==ret["INNER"]and of["currentSharedArtifact"]=="r95-official-three-188-corrected"and of["currentSharedProducer"]=="r188-shared-source","one exact shared official and immutable prior actual")
    return o,h,p,s,r,c,payloads,rec(origin_raw)
def current(owner,proof,ret,old):
    need,rec,strict=[ret[x]for x in ("need","rec","strict")]
    o,h,p,s,r,c,payloads,origin=old
    for k,b in payloads.items():need((proof/(k+".json")).read_bytes()==b,"exact prepared immutable prior member "+k)
    for n in ("compile","runtime","primary-guard","r94-compile","r94-runtime","r94-guard","retained-guard",*[n for n,_ in ret["PRIVATE"]],*[n for n,_ in CURRENT_PRIVATE]):
        need((proof/(n+".exit")).read_bytes()==(proof/(n+"-tee.exit")).read_bytes()==b"0\n","explicit actual process/tee zero "+n)
    raw=(proof/"primary-receipt.json").read_bytes();a=strict(raw)
    need(a["schema"]==p["schema"] and a["phase"]=="corrected" and a["adapter"]==p["adapter"]==ret["ADAPTER"]and a["official"]==p["official"]and a["deviceLimits"]==p["deviceLimits"],"same actual software profile and official source")
    need(a["compile"]["exit"]==a["runtime"]["exit"]==0 and not a["compile"]["errors"] and (a["completeRawMembers"],len(a["raw"]),a["completeRawBytes"],a["oldGapCharts"],a["healthyCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],len(a["orderedMarkers"]))==(519,519,75614488,38,6,0,115,183),"all actual current typed, whole images and API green")
    need(a["summary"]==p["summary"] and all(a["raw"].get(k)==v for k,v in p["raw"].items())and len(set(a["raw"])-set(p["raw"]))==115 and a["prior"]=={"receipt":o["memberPins"]["r95-old-primary"]["raw"],"literalOldRaw":404,"newActualRaw":115},"literal complete original old raw and 115 new")
    marks=[]
    for line in p["orderedMarkers"]:
        x=line.replace("actual_mapped=false","actual_mapped=true").replace("actual_empty=false","actual_empty=true").replace("uploads=not-called","uploads=1,0,0")
        if " observed=not-called "in x:
            typ=re.search(r" expected=(\S+) ",x);need(typ is not None,"literal old expected error type")
            x=x.replace(" observed=not-called "," observed="+typ.group(1)+" ")
        marks.append(x)
    need(marks==a["orderedMarkers"] and sum(" observed=not-called "in x for x in p["orderedMarkers"])==115 and not any("not-called"in x for x in a["orderedMarkers"]),"exact prior→current marker projection and typed no-call distinction")
    for n,v in a["raw"].items():
        q=proof/"raw"/n;need(q.is_file()and not q.is_symlink()and q.resolve()==q and rec(q.read_bytes())==v,"all actual current raw direct "+n)
    need(set(a["raw"])=={x.relative_to(proof/"raw").as_posix()for x in (proof/"raw").rglob("*")if x.is_file()},"no omitted or extra actual raw")
    cr=(proof/"r94-current-receipt.json").read_bytes();cc=strict(cr);rr=strict((proof/"retained-receipt.json").read_bytes())
    need(cc["raw"]==c["raw"]and cc["summary"]==c["summary"]and cc["orderedMarkers"]==c["orderedMarkers"]and cc["official"]==c["official"]and cc["adapter"]==c["adapter"]and cc["deviceLimits"]==c["deviceLimits"]and cc["actualTypedDenials"]==91 and cc["compile"]["exit"]==cc["runtime"]["exit"]==0,"genuine current same-host R94 all raw and actual chronology relative R95 old proof")
    need(rr["r94"]["allRaw"]==r["r94"]["allRaw"]==cc["raw"] and rr["r94"]["current"]==rec(cr) and rr["r94"]["private"]==r["r94"]["private"] and rr["historical"]==r["historical"]and rr["actualSoftwareVulkanOnly"] is True,"strict actual adjacent verifier exact")
    for n,name in CURRENT_PRIVATE:ret["named"](proof/(n+".log"),name)
    return {"schema":"tria-r95-gpu-corrected-old-current-actual-join-v1","oldOrigin":origin,"oldIndependent":o["independent"],"oldPrimary":o["memberPins"]["r95-old-primary"]["raw"],"currentPrimary":rec(raw),"oldRawLiteral":404,"newActualRaw":115,"fullCurrentRaw":519,"currentRawBytes":75614488,"oldNoCall":115,"actualTyped":115,"currentNoCall":0,"markers":183,"exactMarkerProjection":True,"retainedR94Raw":472,"retainedR94Typed":91,"retainedR94Markers":161,"actualPrivate":[name for _,name in CURRENT_PRIVATE+ret["PRIVATE"]],"oldRerun":False,"actualSoftwareVulkanOnly":True,"scope":"Actual same-host named software Vulkan controls, distinct genuine archived old and older historical; no physical performance or complete r188 claim."}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--owner",type=Path,required=True);ap.add_argument("--proof",type=Path);ap.add_argument("--prepare",action="store_true")
    a=ap.parse_args();ret=runpy.run_path(str(a.owner/"verify-retained.py"));old=history(a.owner,ret)
    if a.prepare:
        ret["need"](a.proof is not None,"actual output required")
        for k,b in old[6].items():(a.proof/(k+".json")).write_bytes(b)
        print("R95_GPU_ARCHIVED_OLD_PASS primary=404 old_no_call=115 retained_r94=472 independent=true no_old_runtime=true");return
    if a.proof is None:
        print("R95_GPU_ARCHIVED_OLD_PASS primary=404 old_no_call=115 retained_r94=472 independent=true no_old_runtime=true");return
    print(json.dumps(current(a.owner,a.proof,ret,old),sort_keys=True,indent=2))
if __name__=="__main__":main()
