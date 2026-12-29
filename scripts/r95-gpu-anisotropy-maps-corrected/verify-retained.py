#!/usr/bin/env python3
"""Join exact admitted R94 archived native actual and new one same-host retained route."""
import argparse,base64,gzip,hashlib,json,re
from pathlib import Path
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
INNER={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
PRIVATE=[("r94-private-shader","sheen_maps::tests::r94_sheen_shader_private_binding_scope"),("r94-private-admission","sheen_maps::tests::r94_sheen_admission_limits_and_uv")]
EXPECTED_ORIGIN={
  "schema": "tria-r95-gpu-prior-r94-actual-origin-v1",
  "run": 52544644691,
  "job": 162571322613,
  "artifact": 18154961965,
  "conclusion": "success",
  "helper": "8df185ea4204d18843762394486e2ca5784a3dd4",
  "helperTree": "f24696574c1403f57ccb4617ec4c9e389a0052d2",
  "normalized": "e00163c1a66841b53da345f77080dd4bcaa7f4b2",
  "normalizedTree": "11523de2f607d22a468859e495087d206b6a9c2e",
  "effective": "aa3764b2e4edfe97101aaeddc032ad12443b7c0e",
  "effectiveTree": "4ededecd8fa3e056465ec9056ee8e883754f4792",
  "merged": "0731e1a952ef822f22d5fb06f9b22034133d00d1",
  "mergedTree": "fba0c244d55cec7f75e333a726ad1a1f27dfd27b",
  "archive": {
    "bytes": 707557,
    "sha256": "31642690d8575aaee71bcc7ab639c413272f00327b7bb472ea8d2f5dfddd27ac"
  },
  "manifest": {
    "bytes": 114044,
    "sha256": "40d1c4bdd5ebf52eb811d4c3d1a883dacd82a9886239eb7b698ca98ca5fe1e4b"
  },
  "crc": 1041,
  "manifestRows": 1040,
  "log": {
    "bytes": 1047216,
    "sha256": "01827aea1ee1b7b50c83126caac343713cc87c4ea19d7fa91abad929a3284ab1"
  },
  "independent": {
    "bytes": 722445,
    "sha256": "d1a5a7172c55bdd66db1d1ba005b1ea52ad22fd91e51fff48b6d914655b4646e"
  },
  "independentGzip": {
    "bytes": 51438,
    "sha256": "a3823c7482e04828ee9e2b58484d1227902c91139bab10685b82f6928f01d745"
  },
  "independentEncoded": {
    "bytes": 68584,
    "sha256": "680263ae5e81ba88c91a3a32338803130cbaac9d293d95e6b2146b9395e149f6"
  },
  "memberPins": {
    "r94-current-join": {
      "archiveMember": "current-join-receipt.json",
      "encoded": {
        "bytes": 960,
        "sha256": "58b03c92aa0111c1d406dd7af2cb6700d71ea2e78b7cac039cad237b3368d107"
      },
      "gzip": {
        "bytes": 720,
        "sha256": "e8a6055ad4fb1a2d5965f8ca045e2032b4c2abdc35fa0ba10c39335183581cb7"
      },
      "raw": {
        "bytes": 1446,
        "sha256": "825eef16c490146583bd26f9387e062fa5edc48117975ad586954b3a55f4ff5b"
      }
    },
    "r94-current-primary": {
      "archiveMember": "primary-receipt.json",
      "encoded": {
        "bytes": 13096,
        "sha256": "5edcf17a7aba85bd5c309f1d46758364aea260d54c057f99c557feab42dd295a"
      },
      "gzip": {
        "bytes": 9820,
        "sha256": "c08e8cf96f63009a780cc5b839701abe9c185bd6bdb335bf30dfdf33440f99ef"
      },
      "raw": {
        "bytes": 141280,
        "sha256": "754232eaa819165641c734766295df1a2e722a68e73064deeaffd2201e4394c8"
      }
    },
    "r94-current-source": {
      "archiveMember": "source-before.json",
      "encoded": {
        "bytes": 1016,
        "sha256": "3a6aa6e420388334377fd9ccb5b3d74735acec89e7479fac2e7de1e5fb3366c9"
      },
      "gzip": {
        "bytes": 762,
        "sha256": "41f11b7026f1a772f206fd5835ecde956fda700e6b5f6c123831c293ac9cb15c"
      },
      "raw": {
        "bytes": 1350,
        "sha256": "e89b6d79f471ed1ad21ffa5c4cc544e8be910d42e2aaa6fb3379204b17f26a0e"
      }
    },
    "r94-old-primary": {
      "archiveMember": "r94-old-primary.json",
      "encoded": {
        "bytes": 10712,
        "sha256": "29863b2d51d9ba81c125fa4c9a9ddca60c120a512020ee306fd80ff55beb65e3"
      },
      "gzip": {
        "bytes": 8032,
        "sha256": "57e3d9f4f1849a0648c04803df3e07e1cf9796e7884e60963d68ca0708b55db3"
      },
      "raw": {
        "bytes": 125257,
        "sha256": "95e54cb4226ce839afd2eb87588f9701decd15fa9438790cba2a9512bc271c06"
      }
    },
    "r94-retained": {
      "archiveMember": "retained-receipt.json",
      "encoded": {
        "bytes": 9524,
        "sha256": "8be7bdfdfb6f58d93f658d5a5ab3ec1e7b0fa7d7f0be14ce5aafcb010882039b"
      },
      "gzip": {
        "bytes": 7141,
        "sha256": "5d9785d5013d478c097a638a54d78f7a3a219cafc7d89c3d8bc8806bab2dec56"
      },
      "raw": {
        "bytes": 77864,
        "sha256": "9a5afab0b67019a85108d10b22fca31bb58230e48e2a0a785a0ae83d15048e8b"
      }
    }
  },
  "olderR94V1": {
    "run": 52535583091,
    "job": 162540266883,
    "artifact": 18149129277,
    "archive": {
      "bytes": 604128,
      "sha256": "357a64599dee754abb86f7e6bf50fb9f4eedc7cfeda79629e97f5c601cb93510"
    },
    "manifest": {
      "bytes": 99609,
      "sha256": "0d5072be10ebe5a9e7245ef9052f1a62cb13b5d55840d2467e9d702cf728bf50"
    },
    "crc": 903,
    "manifestRows": 902,
    "primary": {
      "bytes": 125257,
      "sha256": "95e54cb4226ce839afd2eb87588f9701decd15fa9438790cba2a9512bc271c06"
    }
  },
  "oldCorrectedCarry": {
    "bytes": 11213,
    "sha256": "09c17e95e46b9d2aafe062d0903c8ad50832bc6d1c7c0e4e3210ee2d35033530"
  },
  "official": {
    "priorRun": 52544644691,
    "priorProducerJob": 162571056282,
    "priorArtifact": 18153243964,
    "priorOuter": {
      "bytes": 4489862,
      "sha256": "f08407d19e31cc0702a85ad6458e5f4716b1534ef88920e56ee65f3a74d54a59"
    },
    "priorLog": {
      "bytes": 95179,
      "sha256": "b3572809d7241324742730ab10b93eecd6d9e41fe3d099509bcc953f76125346"
    },
    "priorConclusion": "success",
    "priorInner": {
      "bytes": 4490394,
      "sha256": "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
    },
    "currentSharedArtifact": "r95-official-three-188",
    "currentSharedProducer": "r188-shared-source"
  },
  "scope": "Exact R94 corrected original1041/1040 and original old903/902 both physically reread in R95 helper preparation, all old/current primary raw maps literal to independent actual; no historical runtime/provider repeat. Native actual previous software only. Final R94 whole release acceptance to be verified root before binding."
}
def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def packed(path,encoded,gzip_pin,raw_pin):
    s=path.read_bytes();need(rec(s)==encoded,"exact historical encoded "+path.name)
    g=base64.b64decode(s,validate=True);need(base64.b64encode(g)==s and rec(g)==gzip_pin,"exact historical gzip transport")
    b=gzip.decompress(g);need(rec(b)==raw_pin,"exact historical raw prior member "+path.name)
    return strict(b),b
def named(path,name):
    s=path.read_text()
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",s)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==[name]and len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in [0-9.]+s$",s))==1,"exact actual private selector "+name)
def history(owner):
    o_raw=(owner/"prior-origin.json").read_bytes();o=strict(o_raw);need(o==EXPECTED_ORIGIN,"literal complete prior provenance")
    h,_=packed(owner/"r94-current-independent.gzip64",o["independentEncoded"],o["independentGzip"],o["independent"])
    need(h["schema"]=="tria-r94-gpu-sheen-maps-corrected-independent-actual-v1"and h["provider"]["run"]==o["run"]and h["software"]["adapter"]==ADAPTER,"independent exact previous actual native origin")
    hp=h["provider"]["gpu"];need((hp["job"],hp["artifact"],hp["conclusion"],hp["zip"],hp["log"],hp["actualCheckout"])==(o["job"],o["artifact"],o["conclusion"],o["archive"],o["log"],o["helper"]),"literal previously admitted actual provenance")
    arc=h["archive"];need(arc["crcCount"]==len(arc["allMembers"])==1041 and arc["manifestCount"]==1040 and arc["manifest"]==o["manifest"],"previous actual complete member inventory")
    need(len(h["actualProcesses"])==56 and set(h["actualProcesses"].values())=={"0"},"previous actual all28 process+tee zero")
    values={};payloads={}
    for k,pin in o["memberPins"].items():
        obj,b=packed(owner/(k+".gzip64"),pin["encoded"],pin["gzip"],pin["raw"])
        need(arc["allMembers"][pin["archiveMember"]]==pin["raw"],"literal actual prior archive member "+k)
        values[k]=obj;payloads[k]=b
    p=values["r94-current-primary"];old=values["r94-old-primary"];c=h["correctedPrimary"];ind=c["independent"]
    need(p["schema"]==old["schema"]=="tria-r94-native-gpu-sheen-maps-actual-v1"and p["phase"]=="corrected"and old["phase"]=="old"and p["adapter"]==old["adapter"]==ADAPTER and p["official"]==old["official"]==h["official"] and p["official"]["tar"]==INNER,"prior formal actual current/old scopes")
    need((p["compile"]["exit"],p["runtime"]["exit"],old["compile"]["exit"],old["runtime"]["exit"])==(0,0,101,0)and sorted(x["code"]for x in old["compile"]["errors"])==["E0432","E0599"],"previous actual green and genuine API absence")
    need((p["completeRawMembers"],len(p["raw"]),p["completeRawBytes"],p["oldGapCharts"],p["healthyCharts"],p["actualTypedDenials"],p["oldNoCallPairs"],len(p["orderedMarkers"]))==(472,472,74844440,38,10,91,0,161),"exact previous complete current raw and chronology")
    need((old["completeRawMembers"],len(old["raw"]),old["completeRawBytes"],old["oldNoCallPairs"],old["actualTypedDenials"],len(old["orderedMarkers"]))==(354,354,72926736,91,0,159),"exact previous genuine old raw/no-call")
    need(p["summary"]==old["summary"]and p["deviceLimits"]==old["deviceLimits"]and all(p["raw"].get(k)==v for k,v in old["raw"].items())and len(set(p["raw"])-set(old["raw"]))==118,"all previous original old raw literal plus exact118 new")
    need(p["prior"]=={"receipt":o["memberPins"]["r94-old-primary"]["raw"],"literalOldRaw":354,"newActualRaw":118}and h["priorR94Original"]["primary"]==p["prior"]["receipt"]and h["priorR94Original"]["archive"]==o["olderR94V1"]["archive"]and h["priorR94Original"]["noOldRuntimeRerun"],"prior old actual original and no rerun")
    need(c["receipt"]==o["memberPins"]["r94-current-primary"]["raw"]and c["actualMarkers"]==161 and c["actualTyped"]==91 and c["oldRawLiteral"]==354 and c["newActualRaw"]==118 and c["frozenPureReplayLiteral"],"independently admitted frozen current guard")
    need(ind["fullCurrentRaw"]==p["raw"] and ind["orderedMarkers"]==p["orderedMarkers"]and ind["actualTyped"]==91 and ind["oldNoCallPairs"]==0,"independent actual native whole raw/chronology literal")
    need({n.removeprefix("raw/"):v for n,v in arc["allMembers"].items()if n.startswith("raw/")}==p["raw"]and sum(v["bytes"]for v in p["raw"].values())==74844440,"prior actual all native archive raw literal")
    r=values["r94-retained"];rr=h["retainedR93"];hist=r["historical"]
    need(r["schema"]=="tria-r94-gpu-selective-retained-actual-v1"and r["actualSoftwareVulkanOnly"] is True and r["r93"]["allRaw"]==rr["actualSameHostRaw"]and len(r["r93"]["allRaw"])==461 and (r["r93"]["currentRawDigestJoin"],r["r93"]["actualTyped"],r["r93"]["markerCount"])==(461,67,130)and rr["frozenPureReplayLiteral"] is True,"R93 adjacent previously actual; historical only now")
    need((hist["r92Raw"],hist["r92Typed"],hist["r92Markers"],hist["r90Raw"],hist["r91Raw"],hist["r55Raw"],hist["r55Private"])==(409,59,114,350,272,72,3),"historical earlier admitted distinct retained scopes")
    s=values["r94-current-source"];need(s==h["source"]["sourceReceipt"]and s["helper"]==o["helper"]and s["helperTree"]==o["helperTree"]and s["normalized"]==o["normalized"]and s["normalizedTree"]==o["normalizedTree"]and s["paths"]==1046 and s["allLiteral"] and s["trackedClean"],"exact previous normalized native source provenance")
    j=values["r94-current-join"];need(j==h["actualCurrentJoin"]["content"]and h["actualCurrentJoin"]["archiveOldAndCurrentPureReplayLiteral"]and j["currentPrimary"]==o["memberPins"]["r94-current-primary"]["raw"]and j["oldPrimary"]==o["memberPins"]["r94-old-primary"]["raw"]and j["actualPrivate"]==[x[1]for x in PRIVATE]+["ibl_occlusion::tests::r93_ibl_occlusion_private_binding_endpoints_selection"]and j["oldRerun"]is False,"prior actual current/old/adjacent and named private join")
    carry_raw=(owner/"r94-v1-v2-carryforward.json").read_bytes();need(rec(carry_raw)==o["oldCorrectedCarry"],"exact accepted previous effective source carryforward")
    carry=strict(carry_raw);cg=carry["actualGpu"]
    need(carry["schema"]=="tria-r94-native-gpu-corrected-v1-v2-scoped-source-carryforward-v1"and cg["independentActualReceipt"]==o["independent"]and cg["archive"]==o["archive"]and cg["actualCheckout"]==o["helper"]and cg["wholeJob"]=="SUCCESS"and cg["newV2GpuRuntimeExecuted"]is False and carry["nativeLockedClosure"]["gpuCrate"]["count"]==217 and carry["nativeLockedClosure"]["allExactThreeDirectTrees"] and len(carry["productSix"])==6 and len(carry["frozenFive"])==5,"exact source carryforward, no previous rerun")
    of=o["official"];ho=h["provider"]["official"]
    need((ho["run"],ho["job"],ho["artifact"],ho["zip"],ho["log"],ho["conclusion"])==(of["priorRun"],of["priorProducerJob"],of["priorArtifact"],of["priorOuter"],of["priorLog"],of["priorConclusion"])and of["priorInner"]==INNER and of["currentSharedArtifact"]=="r95-official-three-188"and of["currentSharedProducer"]=="r188-shared-source","immutable official prior actual and one shared current")
    return o,h,p,old,r,j,payloads,rec(o_raw)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--owner",type=Path,required=True);ap.add_argument("--proof",type=Path);ap.add_argument("--prepare",action="store_true")
    a=ap.parse_args();o,h,p,old,r,j,payloads,origin=history(a.owner)
    if a.prepare:
        need(a.proof is not None,"actual proof output required")
        for k,b in payloads.items():(a.proof/(k+".json")).write_bytes(b)
        print("R95_R94_ARCHIVED_HISTORY_PASS primary=472 old=354 r93=461 independent=true no_old_runtime=true")
        return
    need(a.proof is not None,"actual runtime proof required")
    f=a.proof
    for n in ("r94-compile","r94-runtime","r94-guard",*[name for name,_ in PRIVATE]):
        need((f/(n+".exit")).read_bytes()==(f/(n+"-tee.exit")).read_bytes()==b"0\n","actual same-host process/tee zero "+n)
    new_raw=(f/"r94-current-receipt.json").read_bytes();c=strict(new_raw)
    need(c["schema"]==p["schema"] and c["phase"]=="corrected"and c["adapter"]==p["adapter"]==ADAPTER and c["official"]==p["official"] and c["deviceLimits"]==p["deviceLimits"],"actual same-host exact prior profile and official")
    need(c["compile"]["exit"]==c["runtime"]["exit"]==0 and (c["completeRawMembers"],c["completeRawBytes"],c["actualTypedDenials"],c["oldNoCallPairs"],len(c["orderedMarkers"]))==(472,74844440,91,0,161),"actual retained complete current counts")
    need(c["raw"]==p["raw"]and c["summary"]==p["summary"]and c["orderedMarkers"]==p["orderedMarkers"]and c["prior"]==p["prior"],"complete prior literal actual image digests, chronology and old subset")
    for n,v in c["raw"].items():
        path=f/"retained-r94"/n;need(path.is_file()and not path.is_symlink()and rec(path.read_bytes())==v,"actual current complete raw "+n)
    need(set(c["raw"])=={x.relative_to(f/"retained-r94").as_posix()for x in (f/"retained-r94").rglob("*")if x.is_file()},"no omitted or extra raw")
    for n,name in PRIVATE:named(f/(n+".log"),name)
    result={"schema":"tria-r95-gpu-selective-retained-actual-v1","actualSoftwareVulkanOnly":True,"origin":origin,"r94":{"current":rec(new_raw),"previous":o["memberPins"]["r94-current-primary"]["raw"],"currentRawDigestJoin":472,"allRaw":c["raw"],"actualTyped":91,"markerCount":161,"private":[name for _,name in PRIVATE],"oldLiteral":354},"historical":{"r93Raw":461,"r93Typed":67,"r93Markers":130,"r92Raw":409,"r90Raw":350,"r91Raw":272,"r55Raw":72,"r55Private":3,"scope":"all earlier admitted historical only, no fresh prior runtime"}}
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":main()
