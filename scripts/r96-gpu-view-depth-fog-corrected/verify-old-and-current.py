#!/usr/bin/env python3
"""Immutable R96 V4 genuine old actual and exact current desired same-host join."""
import argparse,json,re,runpy
from pathlib import Path
EXPECTED_ORIGIN={
  "schema": "tria-r96-gpu-prior-r96-old-genuine-actual-origin-v1",
  "run": 52620047010,
  "job": 162831958204,
  "artifact": 18186144354,
  "conclusion": "success",
  "helper": "82d880b1b12de4fae1a02308aae3f831bd9cb5e1",
  "helperTree": "002167ea33f3d5378f9d3400e17a95fe50757bc2",
  "canonical": "bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79",
  "canonicalTree": "a2e96d9635c45e06477097aca02c879badaf15ec",
  "archive": {
    "bytes": 727024,
    "sha256": "80b448e4aa555e4d5cc287ce79c7001eb32a54f9c3657ddb1240c445f3512924"
  },
  "manifest": {
    "bytes": 108388,
    "sha256": "57561e5423100a97314acb5e0fe66c3dc240edf428c57ede2894ed312f106186"
  },
  "crc": 990,
  "manifestRows": 989,
  "log": {
    "bytes": 1477347,
    "sha256": "b6e9f08c6b73cb8244416c12499ea22ea7a51e78090489e602f395a96f88f965"
  },
  "independent": {
    "bytes": 508499,
    "sha256": "7c3d802a32f0008df076fa2fa4d0fa7d51f397a80062af691b2b518c74c0ba74"
  },
  "independentGzip": {
    "bytes": 34325,
    "sha256": "1df4e78cfc504bc0b35108ff544713772a427efa9441343315bbc2ff4c8fedcb"
  },
  "independentEncoded": {
    "bytes": 45768,
    "sha256": "ad211f851090a143a0ade1285b770f572e5540fe67fb6da6f2ae644fa9f4aae1"
  },
  "memberPins": {
    "r96-old-primary": {
      "archiveMember": "primary-receipt.json",
      "encoded": {
        "bytes": 13548,
        "sha256": "19f3e32ed4f4513a08313746f09af4b0ec75cdf4e1ac132dccdc8b7fcecb1b7d"
      },
      "gzip": {
        "bytes": 10161,
        "sha256": "3bf325d2195d35269804ef877f910dc0dc4beaf7845946fe50e7da109fb083cb"
      },
      "raw": {
        "bytes": 137830,
        "sha256": "86c8d9764c5e4d8bc6374e39449d11e9f4452f48b42498ba929b46d4e161ece7"
      }
    },
    "r96-old-r95-current": {
      "archiveMember": "r95-current-receipt.json",
      "encoded": {
        "bytes": 16124,
        "sha256": "a41c02cb262ddb47a42befb9455fbe033df77f31be1e444c8e3ae30f849b6c6c"
      },
      "gzip": {
        "bytes": 12091,
        "sha256": "b04d3337def3101d0fff01d3dcaa30ad7e29fa05789e42a3d18202afa9cf9e2c"
      },
      "raw": {
        "bytes": 204339,
        "sha256": "b315754b6abf6ed6589d28bd0324b880f14db89768b30ce96f6a87543724c05c"
      }
    },
    "r96-old-retained": {
      "archiveMember": "retained-receipt.json",
      "encoded": {
        "bytes": 7536,
        "sha256": "0937ed77e0bdc9e22e61d3fe03baed1bf3472c5e6534a259cdac299d5114ca7e"
      },
      "gzip": {
        "bytes": 5650,
        "sha256": "fae02367d00a0c0289daf261b452211ff6689ec3c4259c677425a33ab03d6cb6"
      },
      "raw": {
        "bytes": 86324,
        "sha256": "4a8bdce5c4c5acdf3ba3e74e75aa19010cac65c195dc84e552b5804178515c37"
      }
    },
    "r96-old-source": {
      "archiveMember": "source-before.json",
      "encoded": {
        "bytes": 820,
        "sha256": "6a89007208efc10eaa919ac3e2b175700e954518449f84305a5867b11be5b505"
      },
      "gzip": {
        "bytes": 613,
        "sha256": "85ca4fd68cb3e7c099801a0e006c035b1212947e6759598713202cee7154f92c"
      },
      "raw": {
        "bytes": 1032,
        "sha256": "8741f6f49ddc9e3e0aadad8b2e634670ab0eefb3536945224d67eb4452ea291a"
      }
    }
  },
  "v4Origin": {
    "bytes": 3347,
    "sha256": "017e910fdbbfdcac4a62528bb9eb83e3f4394465665c3c09a52772171983cb88"
  },
  "priorV2": {
    "run": 52613423679,
    "job": 162809243425,
    "artifact": 18183003462,
    "conclusion": "failure",
    "archive": {
      "bytes": 537080,
      "sha256": "64b395c6bd04197a9fa859b82ef6f727709c4f88df06b2465a13840ffe89ae5e"
    },
    "log": {
      "bytes": 1077751,
      "sha256": "7f08af75fd75985cc907acb72cf0a3e0bf6beeb50376cec83f28d3484fd22f2d"
    },
    "independent": {
      "bytes": 231366,
      "sha256": "97f46b75a66ee9ae85d1e8b7a2191a99e1234f3dbd37f8ac587dd56cb5bc527f"
    }
  },
  "priorV3": {
    "run": 52616900762,
    "job": 162821152492,
    "artifact": 18185381356,
    "conclusion": "failure",
    "archive": {
      "bytes": 547961,
      "sha256": "574b8c5fd731a4b66a24ffb4d9ea2dd84ea2a3c3e77082c6a536abce2d6f51a5"
    },
    "log": {
      "bytes": 1079372,
      "sha256": "419092d078c4ba007beb9394664a4959df4c4e427131d34585fcf51b689d4db7"
    },
    "independent": {
      "bytes": 262434,
      "sha256": "28d5d452ecf4578d9d8ee1cf7e4add789ca9ad8b951f5cc737ec3881c99ec77e"
    }
  },
  "official": {
    "priorRun": 52610350970,
    "priorProducerJob": 162798662635,
    "priorArtifact": 18182251868,
    "priorConclusion": "failure",
    "sourceUploadSucceededBeforeVtkFailure": True,
    "priorGpuSkippedJob": 162799063840,
    "priorOuter": {
      "bytes": 4489862,
      "sha256": "37461a0c74d76f3b80afd818219e406b97d2f650fc2ac0c86633e6ffd436d650"
    },
    "priorLog": {
      "bytes": 105317,
      "sha256": "e7eba0d28616ff66e25ad7a964f87e434860b142cd3afc18344e8c56c8fb0e6b"
    },
    "priorInner": {
      "bytes": 4490394,
      "sha256": "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
    },
    "currentSharedArtifact": "r96-official-three-188-corrected",
    "currentSharedProducer": "r188-shared-source"
  },
  "scope": "V4 independently admitted actual old native GPU supplied by root, original V1 skip and V2/V3 failures exact; no earlier primary runtime rerun. R95 same-host corrected actual adjacent control required once now; older actual evidence historical only."
}
CURRENT_PRIVATE=[("r96-private-shader","view_depth_fog::tests::r96_view_depth_fog_shader_private_binding_scope"),("r96-private-admission","view_depth_fog::tests::r96_view_depth_fog_admission_limits_and_profiles")]
def history(owner,ret):
    need,rec,strict,packed=[ret[x]for x in("need","rec","strict","packed")]
    origin_raw=(owner/"r96-old-origin.json").read_bytes();o=strict(origin_raw)
    need(o==EXPECTED_ORIGIN,"exact admitted V4 genuine old provenance")
    h,_=packed(owner/"r96-old-independent.gzip64",o["independentEncoded"],o["independentGzip"],o["independent"])
    hp=h["provider"];arc=h["archiveAllMembers"]
    need(h["classification"]=="R96 GPU V4 genuine scoped old actual PASS; V1 skipped/V2/V3 hosted failures immutable. Root overall admission separate. Software Vulkan CPU only." and h["noNativeRuntimeProviderByAuditor"] is True,"independent genuine old scoped success")
    need((hp["run"],hp["job"],hp["artifact"],hp["actualCheckout"],hp["tree"],hp["zip"],hp["log"],hp["conclusion"])==(o["run"],o["job"],o["artifact"],o["helper"],o["helperTree"],o["archive"],o["log"],"SUCCESS per root terminal and full log")and hp["terminalFourSuccess"]is True and hp["fatalSteps"]==[],"independent original actual terminal provenance")
    need(len(arc)==o["crc"]==990 and o["manifestRows"]==989 and arc["SHA256SUMS"]==h["manifest"]==o["manifest"],"complete real old archive member map")
    statuses=h["processStatuses"]
    need(len(statuses)==50 and set(n.removesuffix(".exit")for n in statuses if not n.endswith("-tee.exit"))==set(n.removesuffix("-tee.exit")for n in statuses if n.endswith("-tee.exit"))and all(v==("101\n"if n=="compile.exit"else"0\n")and arc[n]==rec(v.encode())for n,v in statuses.items()),"all actual old process/tee statuses; genuine missing API only")
    values={};payloads={}
    for k,pin in o["memberPins"].items():
        values[k],payloads[k]=packed(owner/(k+".gzip64"),pin["encoded"],pin["gzip"],pin["raw"])
        need(arc[pin["archiveMember"]]==pin["raw"],"literal original archive member "+k)
    p,s,r,c=[values[n]for n in("r96-old-primary","r96-old-source","r96-old-retained","r96-old-r95-current")]
    i=h["primary"];ir=h["adjacentR95"]
    need(i["frozenPureReplayLiteral"]and i["formal"]==o["memberPins"]["r96-old-primary"]["raw"]and i["actual"]==p and i["noReferenceMismatch"]is True,"exact independent old whole raw replay")
    need(p["schema"]=="tria-r96-native-gpu-view-depth-fog-actual-v1"and p["phase"]=="old"and p["prior"]is None and p["adapter"]==ret["ADAPTER"],"actual old native software profile")
    need(p["compile"]["exit"]==101 and sorted(x["code"]for x in p["compile"]["errors"])==["E0432","E0599"]and p["runtime"]["exit"]==0,"genuine old missing API and actual healthy runtime")
    need((p["completeRawMembers"],len(p["raw"]),p["completeRawBytes"],p["oldGapCharts"],p["healthyCharts"],p["oldNoCallPairs"],p["actualTypedDenials"],len(p["orderedMarkers"]))==(370,370,73188880,26,6,113,0,171)and i["allDirectChartGroups"]==p["summary"],"complete actual old positive/negative counts and raw")
    need(p["raw"]=={n.removeprefix("raw/"):q for n,q in arc.items()if n.startswith("raw/")} and sum(q["bytes"]for q in p["raw"].values())==73188880,"full original actual raw")
    denials=i["oldNoCallPairsNotTyped"]
    need(len(denials)==113 and all(q["observed"]=="not-called"and p["raw"][n+"-deny-before.rgba"]==p["raw"][n+"-deny-after.rgba"]==q["raw"]for n,q in denials.items()) and sum(" observed=not-called "in l for l in p["orderedMarkers"])==113,"all original sentinel no-call pairs distinct from typed")
    need(s==h["sourceReceipt"]and h["sourceBeforeAfterLiteralPure"]is True and arc["source-before.json"]==arc["source-after.json"]==o["memberPins"]["r96-old-source"]["raw"]and s["helper"]==o["helper"]and s["helperTree"]==o["helperTree"]and s["canonical"]==o["canonical"]and s["canonicalTree"]==o["canonicalTree"]and s["paths"]==1084 and s["sourceBytes"]==14947019 and s["sourceMap"]=={"bytes":257494,"sha256":"dd43a8565f320d6fdbb2666092c3ede63103f6f501b1c7fb64573d6c53192be8"}and s["allLiteral"]and s["trackedClean"],"whole actual V4 source identity")
    need(r["schema"]=="tria-r96-gpu-selective-retained-actual-v1"and r["actualSoftwareVulkanOnly"]is True and ir["currentFrozenReplayLiteral"]and ir["retainedGuardLiteralPureReplay"]==o["memberPins"]["r96-old-retained"]["raw"]and ir["currentFormal"]==o["memberPins"]["r96-old-r95-current"]["raw"],"old V4 actual same-host retained R95")
    need(c["raw"]==r["r95"]["allRaw"]==ir["allRaw519"]=={n.removeprefix("retained-r95/"):q for n,q in arc.items()if n.startswith("retained-r95/")} and c["orderedMarkers"]==ir["markers"] and c["actualTypedDenials"]==ir["typed115"]==115 and c["compile"]["exit"]==c["runtime"]["exit"]==0 and len(c["raw"])==519 and len(c["orderedMarkers"])==183 and c["adapter"]==p["adapter"],"all old V4 same-host R95 raw and chronology")
    need(r["r95"]["private"]==ir["private"]==[name for _,name in ret["PRIVATE"]] and ir["oldLiteral404"] and ir["priorV2V3SameHostAll519Literal"],"two real prior private and literal old404")
    previous,pc,po,pr,_,rp=ret["history"](owner)
    need(pc["raw"]==c["raw"]and pc["summary"]==c["summary"]and pc["orderedMarkers"]==c["orderedMarkers"]and pc["deviceLimits"]==c["deviceLimits"]and pc["official"]==c["official"]and len(po["raw"])==404 and r["origin"]==rp,"prior R95 original corrected/old exact joins, R94 earlier history only")
    v4raw=(owner/"r96-old-v4-origin.json").read_bytes();need(rec(v4raw)==o["v4Origin"],"literal original V4 origin")
    v4=strict(v4raw);need(v4["originalV1"]["gpuConclusion"]=="skipped"and v4["originalV1"]["sharedConclusion"]=="failure"and v4["newCanonical"]["commit"]==o["canonical"],"original V1 skipped and V4 canonical")
    past=h["priorV2V3"]
    for tag,n in(("V2",14),("V3",53)):
        saved=o["prior"+tag];v=v4["original"+tag];g=past["comparisons"][tag]
        need((v["run"],v["job"],v["artifact"],v["conclusion"],v["runtimeExit"])==(saved["run"],saved["job"],saved["artifact"],"failure",101)and past[tag.lower()+"Zip"]==saved["archive"]and past[tag.lower()+"Log"]==saved["log"]and g["primaryCommon"]==n and g["primaryLiteral"]==n-1 and g["originalFailed"]and g["adjacentR95RawLiteral519"],"immutable original "+tag+" failure and common raw")
        need((g["changedRgbBytes"],g["soleChanged"])==((768,"raw/full1/exp2-depths-baked.rgba")if tag=="V2"else(1152,"raw/full1/original-ordinals-baked.rgba")),"specific old reference deltas only")
    need(v4["v3"]["observedFull1FirstBakedCell"]==[96,96,96,255]and v4["v4"]["independentExpected"]==[78,107,128,255],"prior V3 partial and V4 frozen positive actual")
    of=o["official"];ho=h["officialOriginal"]
    need((ho["run"],ho["job"],ho["artifact"],ho["sourceArchive"],ho["sourceLog"],ho["wholeSourceJob"])==(of["priorRun"],of["priorProducerJob"],of["priorArtifact"],of["priorOuter"],of["priorLog"],"FAILURE")and ho["uploadedBeforeLaterVtkFailure"]and of["sourceUploadSucceededBeforeVtkFailure"]and p["official"]==ho["officialReplay"]and p["official"]["tar"]==c["official"]["tar"]==of["priorInner"]==ret["INNER"]and of["currentSharedArtifact"]=="r96-official-three-188-corrected"and of["currentSharedProducer"]=="r188-shared-source","one exact shared official prior tar from original source steps, not relabeling whole failure")
    return o,h,p,s,r,c,payloads,rec(origin_raw)
def current(owner,proof,ret,old):
    need,rec,strict=[ret[x]for x in("need","rec","strict")]
    o,h,p,s,r,c,payloads,origin=old
    for k,b in payloads.items():need((proof/(k+".json")).read_bytes()==b,"literal prepared old archive member "+k)
    for n in("compile","runtime","primary-guard","r95-compile","r95-runtime","r95-guard","retained-guard",*[n for n,_ in ret["PRIVATE"]],*[n for n,_ in CURRENT_PRIVATE]):
        need((proof/(n+".exit")).read_bytes()==(proof/(n+"-tee.exit")).read_bytes()==b"0\n","actual current process/tee zero "+n)
    raw=(proof/"primary-receipt.json").read_bytes();a=strict(raw)
    need(a["schema"]==p["schema"]and a["phase"]=="corrected"and a["adapter"]==p["adapter"]==ret["ADAPTER"]and a["official"]==p["official"]and a["deviceLimits"]==p["deviceLimits"],"same actual native profile and official source")
    need(a["compile"]["exit"]==a["runtime"]["exit"]==0 and not a["compile"]["errors"]and (a["completeRawMembers"],len(a["raw"]),a["completeRawBytes"],a["oldGapCharts"],a["healthyCharts"],a["oldNoCallPairs"],a["actualTypedDenials"],len(a["orderedMarkers"]))==(467,467,74762520,26,6,0,113,171),"all true current typed/whole image/API green")
    need(a["summary"]==p["summary"]and all(a["raw"].get(k)==v for k,v in p["raw"].items())and len(set(a["raw"])-set(p["raw"]))==97 and a["prior"]=={"receipt":o["memberPins"]["r96-old-primary"]["raw"],"literalOldRaw":370,"newActualRaw":97},"370 old literal and 97 independently observed new current raw")
    marks=[]
    for l in p["orderedMarkers"]:
        x=l.replace("actual_mapped=false","actual_mapped=true").replace("actual_empty=false","actual_empty=true").replace("reversed_exact=false","reversed_exact=true")
        if " observed=not-called "in x:
            t=re.search(r" expected=(\S+) ",x);need(t is not None,"literal expected error variant")
            x=x.replace(" observed=not-called "," observed="+t.group(1)+" ")
        marks.append(x)
    need(marks==a["orderedMarkers"]and sum(" observed=not-called "in x for x in p["orderedMarkers"])==113 and not any("not-called"in x for x in a["orderedMarkers"]),"exact 171 prior→current marker transform and all real typed")
    need(b"R96_REFERENCE_MISMATCH"not in (proof/"runtime.log").read_bytes(),"no deferred reference failure in actual current runtime")
    for n,v in a["raw"].items():
        q=proof/"raw"/n;need(q.is_file()and not q.is_symlink()and q.resolve()==q and rec(q.read_bytes())==v,"every complete current raw "+n)
    need(set(a["raw"])=={q.relative_to(proof/"raw").as_posix()for q in(proof/"raw").rglob("*")if q.is_file()},"all actual current raw inventory")
    cr=(proof/"r95-current-receipt.json").read_bytes();cc=strict(cr);rr=strict((proof/"retained-receipt.json").read_bytes())
    need(cc["raw"]==c["raw"]and cc["summary"]==c["summary"]and cc["orderedMarkers"]==c["orderedMarkers"]and cc["official"]==c["official"]and cc["adapter"]==c["adapter"]and cc["deviceLimits"]==c["deviceLimits"]and cc["actualTypedDenials"]==115 and cc["compile"]["exit"]==cc["runtime"]["exit"]==0,"current actual same-host R95 raw and chronology relative V4 old")
    need(rr["r95"]["allRaw"]==r["r95"]["allRaw"]==cc["raw"]and rr["r95"]["current"]==rec(cr)and rr["r95"]["private"]==r["r95"]["private"]and rr["historical"]==r["historical"]and rr["actualSoftwareVulkanOnly"]is True,"strict current adjacent verifier")
    for n,name in CURRENT_PRIVATE:ret["named"](proof/(n+".log"),name)
    return {"schema":"tria-r96-gpu-corrected-old-current-actual-join-v1","oldOrigin":origin,"oldIndependent":o["independent"],"oldPrimary":o["memberPins"]["r96-old-primary"]["raw"],"currentPrimary":rec(raw),"oldRawLiteral":370,"newActualRaw":97,"fullCurrentRaw":467,"currentRawBytes":74762520,"oldNoCall":113,"actualTyped":113,"currentNoCall":0,"markers":171,"exactMarkerProjection":True,"retainedR95Raw":519,"retainedR95Typed":115,"retainedR95Markers":183,"actualPrivate":[name for _,name in CURRENT_PRIVATE+ret["PRIVATE"]],"oldRerun":False,"actualSoftwareVulkanOnly":True,"scope":"Actual same-host named software Vulkan controls, genuine old V4 and preserved V1 skip/V2/V3 failures, historical older lanes separate, no physical performance or complete r188 claim."}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--owner",type=Path,required=True);ap.add_argument("--proof",type=Path);ap.add_argument("--prepare",action="store_true")
    a=ap.parse_args();ret=runpy.run_path(str(a.owner/"verify-retained.py"));old=history(a.owner,ret)
    if a.prepare:
        ret["need"](a.proof is not None,"actual proof output required")
        for k,b in old[6].items():(a.proof/(k+".json")).write_bytes(b)
    if a.prepare or a.proof is None:
        print("R96_GPU_ARCHIVED_OLD_PASS primary=370 old_no_call=113 retained_r95=519 independent=true no_old_runtime=true");return
    print(json.dumps(current(a.owner,a.proof,ret,old),sort_keys=True,indent=2))
if __name__=="__main__":main()
