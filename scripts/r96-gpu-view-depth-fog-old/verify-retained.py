#!/usr/bin/env python3
"""Join exact admitted R95 archived native actual and new one same-host retained route."""
import argparse,base64,gzip,hashlib,json,re
from pathlib import Path
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
INNER={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
PRIVATE=[("r95-private-shader","anisotropy_maps::tests::r95_anisotropy_shader_private_binding_scope"),("r95-private-admission","anisotropy_maps::tests::r95_anisotropy_admission_basis_and_limits")]
EXPECTED_ORIGIN={
  "schema": "tria-r96-gpu-prior-r95-actual-origin-v1",
  "run": 52590797854,
  "job": 162731800190,
  "artifact": 18172629427,
  "conclusion": "success",
  "helper": "a86d457707efead56cd057b21d0b69aea4713b07",
  "helperTree": "9aee07d7f21a3da89a9106624467afc4aca76c4e",
  "normalized": "bfae96e64d42de842e57aca5f409b1b2f1ca1697",
  "normalizedTree": "395df1fc5e709a960ad18cbec401bad2360fab70",
  "merged": "d7da43f150bd43a88bb3b0325ce34152840814c6",
  "mergedTree": "db55b58e6f302ae1adfcb36ed650deeb72778d31",
  "archive": {
    "bytes": 832762,
    "sha256": "ed5813e041930fc708cfbcb7a8867ed5ea8971dc117b662653dc71a0e3d1aa54"
  },
  "manifest": {
    "bytes": 121309,
    "sha256": "4b0088ca1497aa14e9312081b711ffc1e00a8f146b9b8bf54bfce44565869811"
  },
  "crc": 1115,
  "manifestRows": 1114,
  "log": {
    "bytes": 1502759,
    "sha256": "81c86c6d4ea9ccc7b7f052a47109fd44b78470b8701b06c9a427ccfcd2577f00"
  },
  "independent": {
    "bytes": 502565,
    "sha256": "71a9ca2f5c2f4c5893287dbe0c950925470b8e88148cea68bb198b439fa02cf1"
  },
  "independentGzip": {
    "bytes": 40526,
    "sha256": "af4dbe8090f3a8652b6ad7b47188178a5918d1611d284a1c899f377aac7dda76"
  },
  "independentEncoded": {
    "bytes": 54036,
    "sha256": "8e31a9b6320454c8c5924f4c8d968d669ecd724b4628c560a09804aa75c9def3"
  },
  "memberPins": {
    "r95-current-primary": {
      "archiveMember": "primary-receipt.json",
      "raw": {
        "bytes": 204339,
        "sha256": "3245631cbb94172fa533a07722c281e56d63accd2001c479635d1b0347a989c3"
      },
      "gzip": {
        "bytes": 12094,
        "sha256": "dc410a39a49220f4e1e8fbdbe7fa80df9c19a2eb5d93261eed96e759c4ab8986"
      },
      "encoded": {
        "bytes": 16128,
        "sha256": "3e5d8b3c748afaf1eff7467fc8e8ac7ec42d8eb87bce435ba006581f9bbfeb8d"
      }
    },
    "r95-old-primary": {
      "archiveMember": "r95-old-primary.json",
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
      }
    },
    "r95-retained": {
      "archiveMember": "retained-receipt.json",
      "raw": {
        "bytes": 78646,
        "sha256": "4d1e791bd841afacbc01b28c4d4ac82147a4dbc25973c5b49a9f0b99718ace8a"
      },
      "gzip": {
        "bytes": 5940,
        "sha256": "d1a36cbad22c8b02737ff2c08c92b28056e5ba6108c3b5bb6cc5d8106a07928a"
      },
      "encoded": {
        "bytes": 7920,
        "sha256": "c259e075e38bd0f388e8321fb77dd4dfc48649f26d25da98edf74bb61392791a"
      }
    },
    "r95-current-source": {
      "archiveMember": "source-before.json",
      "raw": {
        "bytes": 1466,
        "sha256": "7273478bda469db131718f2c04c38f2792571446f9a9d974be75c31ae5f50fbc"
      },
      "gzip": {
        "bytes": 815,
        "sha256": "3555f36f84a7d6355b868de973c891fda5177d6524931678968c92ef10f24d28"
      },
      "encoded": {
        "bytes": 1088,
        "sha256": "3b2beb028828c74a7f34230380336acf10d6d30913cac68cdb5260011da2dad6"
      }
    },
    "r95-current-join": {
      "archiveMember": "current-join-receipt.json",
      "raw": {
        "bytes": 1389,
        "sha256": "41296b97c70dfbcd3d9e738674fbd33bc22b05428677b5df8a0da5c2c122f04e"
      },
      "gzip": {
        "bytes": 712,
        "sha256": "430ba21207ab223128a0a695923d0141ad114a1579478d6484c85266147c1a81"
      },
      "encoded": {
        "bytes": 952,
        "sha256": "e830d70f74964d156b8bf4fdf126adb62701fb448bf924bd4d1ffef8194e2f42"
      }
    },
    "r95-current-r94": {
      "archiveMember": "r94-current-receipt.json",
      "raw": {
        "bytes": 141280,
        "sha256": "23a58f31d912fd238d84334623ab34a0aa1f3cf317d3c22ee008dc9f5206716b"
      },
      "gzip": {
        "bytes": 9812,
        "sha256": "2dbfbbf96af22cfeb9be253a55bcf19fae8181076ca977406665b294f318700a"
      },
      "encoded": {
        "bytes": 13084,
        "sha256": "0d3294fa1e72dbb2e56469aa2375203adf0b4bdd35dabfbfe9a6f46faca7835a"
      }
    }
  },
  "olderR95V1": {
    "run": 52577234163,
    "job": 162685129570,
    "artifact": 18168461872,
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
    "primary": {
      "bytes": 188174,
      "sha256": "9f35fcced07a3fc611239530ab78361b83dec3951d4dfe1a35786f91c4a18575"
    }
  },
  "official": {
    "priorRun": 52590797854,
    "priorProducerJob": 162731472351,
    "priorArtifact": 18174990589,
    "priorOuter": {
      "bytes": 4489862,
      "sha256": "491432568162f61cc4132897e2bb6e15587f7cad732f601621ba181fe6d9e0e9"
    },
    "priorLog": {
      "bytes": 96914,
      "sha256": "23a3fcd0285df53865f0182937364e8ce3b8b5dabeea2d47bc528b7d4030873e"
    },
    "priorConclusion": "success",
    "priorInner": {
      "bytes": 4490394,
      "sha256": "6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
    },
    "currentSharedArtifact": "r96-official-three-188",
    "currentSharedProducer": "r188-shared-source"
  },
  "scope": "Both exact previous actual corrected ZIP1115/1114 and original genuine old ZIP976/975 physically reread, all native raw519/404 direct literal and prior R94 actual472 direct current archive literal. No prior old native runtime rerun; previous adjacent R94 and earlier are historical-only in R96, exact R95 selected same-host actual controls required. Merged R95 source candidate verified direct; release admission remains root pending before actual helper bind/dispatch."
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
    h,_=packed(owner/"r95-current-independent.gzip64",o["independentEncoded"],o["independentGzip"],o["independent"])
    hp=h["provider"]
    need(h["schema"]=="tria-r95-gpu-anisotropy-maps-independent-corrected-actual-v1" and h["primary"]["adapter"]==ADAPTER,"independent actual current GPU origin/software adapter")
    need((hp["run"],hp["job"],hp["artifact"],hp["conclusion"],hp["helper"],hp["helperTree"],hp["original"],hp["manifest"],hp["log"],hp["archiveCRC"],hp["manifestRows"])==(o["run"],o["job"],o["artifact"],"success per root actual terminal",o["helper"],o["helperTree"],o["archive"],o["manifest"],o["log"],1115,1114),"literal actual independently admitted provider and manifest")
    arc=h["archiveAllMembers"];need(len(arc)==1115 and arc["SHA256SUMS"]==o["manifest"],"complete current actual original raw members")
    statuses=h["processAndTee58"];need(len(statuses)==58 and set(statuses.values())=={"0\n"}and all(arc[n]==rec(b"0\n")for n in statuses),"all actual 29 previous process and tee pairs zero")
    values={};payloads={}
    for k,pin in o["memberPins"].items():
        obj,b=packed(owner/(k+".gzip64"),pin["encoded"],pin["gzip"],pin["raw"])
        need(arc[pin["archiveMember"]]==pin["raw"],"literal previous actual archive member "+k)
        values[k]=obj;payloads[k]=b
    p=values["r95-current-primary"];old=values["r95-old-primary"];c=h["primary"]
    need(p["schema"]==old["schema"]=="tria-r95-native-gpu-anisotropy-maps-actual-v1" and p["phase"]=="corrected" and old["phase"]=="old" and p["adapter"]==old["adapter"]==ADAPTER and p["official"]==old["official"] and p["official"]["tar"]==INNER,"exact older formal current and genuine old scope")
    need((p["compile"]["exit"],p["runtime"]["exit"],old["compile"]["exit"],old["runtime"]["exit"])==(0,0,101,0)and sorted(x["code"]for x in old["compile"]["errors"])==["E0432","E0599"],"previous corrected API green and genuine old missing API")
    need((p["completeRawMembers"],len(p["raw"]),p["completeRawBytes"],p["oldGapCharts"],p["healthyCharts"],p["actualTypedDenials"],p["oldNoCallPairs"],len(p["orderedMarkers"]))==(519,519,75614488,38,6,115,0,183),"complete prior current raw and actual markers/denials")
    need((old["completeRawMembers"],len(old["raw"]),old["completeRawBytes"],old["oldNoCallPairs"],old["actualTypedDenials"],len(old["orderedMarkers"]))==(404,404,73745936,115,0,183),"complete genuine prior old raw/no-call/chronology")
    need(p["summary"]==old["summary"] and p["deviceLimits"]==old["deviceLimits"] and all(p["raw"].get(k)==v for k,v in old["raw"].items()) and len(set(p["raw"])-set(old["raw"]))==115,"all404 old raw retained plus115 new")
    need(p["prior"]=={"receipt":o["memberPins"]["r95-old-primary"]["raw"],"literalOldRaw":404,"newActualRaw":115},"formal corrected literal old origin")
    po=h["priorR95Original"];need(po["archive"]==o["olderR95V1"]["archive"] and po["manifest"]==o["olderR95V1"]["manifest"] and po["primary"]==o["olderR95V1"]["primary"] and po["noOldRuntimeRerun"] and po["allOld404RawLiteral"]==old["raw"] and po["newActualRaw115"]==115 and po["oldNoCall115NotTyped"],"exact original genuine old distinct admitted")
    need(c["formalReceipt"]==o["memberPins"]["r95-current-primary"]["raw"] and c["completeRaw"]==p["raw"] and c["ordered183"]==p["orderedMarkers"] and c["actualTyped"]==115 and c["oldNoCall"]==0 and c["frozenPureReplayLiteral"] and c["actualTwoNamedPrivate"]==[name for _,name in PRIVATE],"independent admitted original native current whole proof")
    need({n.removeprefix("raw/"):v for n,v in arc.items()if n.startswith("raw/")}==p["raw"] and sum(v["bytes"]for v in p["raw"].values())==75614488,"actual current original raw inventory")
    r=values["r95-retained"];r94=values["r95-current-r94"];rr=h["retainedR94"];hist=r["historical"]
    need(r["schema"]=="tria-r95-gpu-selective-retained-actual-v1" and r["actualSoftwareVulkanOnly"] is True and r["r94"]["allRaw"]==r94["raw"]==rr["allPriorCurrent472RawActualLiteral"] and len(r94["raw"])==472 and (r["r94"]["currentRawDigestJoin"],r["r94"]["actualTyped"],r["r94"]["markerCount"],r["r94"]["oldLiteral"])==(472,91,161,354) and rr["sameHostFrozenReplayLiteral"] is True and rr["actualCurrent161Marks"]==r94["orderedMarkers"] and rr["actualCurrent91Typed"]==91,"R94 previously actual adjacent, historical only now")
    need(rr["retainedReceipt"]==o["memberPins"]["r95-retained"]["raw"] and rr["sameHostFormalCurrentReceipt"]==o["memberPins"]["r95-current-r94"]["raw"] and {n.removeprefix("retained-r94/"):v for n,v in arc.items() if n.startswith("retained-r94/")}==r94["raw"],"R94 prior actual retained raw original and guard")
    need(hist==rr["historyIndependentR93OlderNotRerun"] and (hist["r93Raw"],hist["r93Typed"],hist["r93Markers"],hist["r92Raw"],hist["r90Raw"],hist["r91Raw"],hist["r55Raw"],hist["r55Private"])==(461,67,130,409,350,272,72,3),"older archived distinct historical evidence")
    s=values["r95-current-source"];need(s==h["source"]["currentActualSourceReceipt"] and s["helper"]==o["helper"]and s["helperTree"]==o["helperTree"] and s["normalized"]==o["normalized"]and s["normalizedTree"]==o["normalizedTree"] and s["paths"]==1067 and s["allLiteral"] and s["trackedClean"] and h["source"]["allSourceBeforeAfterExactPureReplay"],"actual normalized prior whole tracked source")
    need(s["main"]=="0731e1a952ef822f22d5fb06f9b22034133d00d1" and s["oldActualCanonical"]=="e0ac98b310f71cc1a9965a564c9c57d208a52043" and s["oldV2"]=="7d15aded588f780d98c9562ab13826fd7a444203"and s["canonical"]=="d1d0e15deef285e73ecb1634e075e166db0b77f2","previous V1/V2/V3 source origins explicit")
    j=values["r95-current-join"];need(j==po["currentJoinContent"] and po["currentJoin"]==o["memberPins"]["r95-current-join"]["raw"] and po["literalPureReplay"] is True and j["currentPrimary"]==o["memberPins"]["r95-current-primary"]["raw"] and j["oldPrimary"]==o["memberPins"]["r95-old-primary"]["raw"] and j["actualPrivate"]==[name for _,name in PRIVATE]+["sheen_maps::tests::r94_sheen_shader_private_binding_scope","sheen_maps::tests::r94_sheen_admission_limits_and_uv"] and j["oldRerun"]is False,"prior actual control and same-host private joins")
    of=o["official"];ho=hp["official"]
    need((ho["run"],ho["job"],ho["artifact"],ho["outer"],ho["log"],ho["conclusion"],ho["inner"])==(of["priorRun"],of["priorProducerJob"],of["priorArtifact"],of["priorOuter"],of["priorLog"],"success per root actual terminal",of["priorInner"]) and of["priorInner"]==INNER and ho["primaryAndRetainedTarLiteralPrior"] and of["currentSharedArtifact"]=="r96-official-three-188"and of["currentSharedProducer"]=="r188-shared-source","immutable prior official actual tar and one shared current")
    return o,p,old,r,payloads,rec(o_raw)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--owner",type=Path,required=True);ap.add_argument("--proof",type=Path);ap.add_argument("--prepare",action="store_true")
    a=ap.parse_args();o,p,old,r,payloads,origin=history(a.owner)
    if a.prepare:
        need(a.proof is not None,"actual proof output required")
        for k,b in payloads.items():(a.proof/(k+".json")).write_bytes(b)
        print("R96_R95_ARCHIVED_HISTORY_PASS primary=519 old=404 r94=472 independent=true no_old_runtime=true")
        return
    need(a.proof is not None,"actual current adjacent same-host proof required")
    f=a.proof
    for n in ("r95-compile","r95-runtime","r95-guard",*[name for name,_ in PRIVATE]):
        need((f/(n+".exit")).read_bytes()==(f/(n+"-tee.exit")).read_bytes()==b"0\n","actual same-host process and tee both zero "+n)
    new_raw=(f/"r95-current-receipt.json").read_bytes();c=strict(new_raw)
    need(c["schema"]==p["schema"] and c["phase"]=="corrected"and c["adapter"]==p["adapter"]==ADAPTER and c["official"]==p["official"] and c["deviceLimits"]==p["deviceLimits"],"actual same-host exact prior profile and official")
    need(c["compile"]["exit"]==c["runtime"]["exit"]==0 and (c["completeRawMembers"],c["completeRawBytes"],c["actualTypedDenials"],c["oldNoCallPairs"],len(c["orderedMarkers"]))==(519,75614488,115,0,183),"actual retained complete current counts")
    need(c["raw"]==p["raw"] and c["summary"]==p["summary"] and c["orderedMarkers"]==p["orderedMarkers"] and c["prior"]==p["prior"],"current actual literal previous full image digests, chronology and old subset")
    for n,v in c["raw"].items():
        path=f/"retained-r95"/n;need(path.is_file()and not path.is_symlink()and rec(path.read_bytes())==v,"actual complete retained raw "+n)
    need(set(c["raw"])=={x.relative_to(f/"retained-r95").as_posix()for x in (f/"retained-r95").rglob("*")if x.is_file()},"no omitted or extra actual raw")
    for n,name in PRIVATE:named(f/(n+".log"),name)
    result={"schema":"tria-r96-gpu-selective-retained-actual-v1","actualSoftwareVulkanOnly":True,"origin":origin,"r95":{"current":rec(new_raw),"previous":o["memberPins"]["r95-current-primary"]["raw"],"currentRawDigestJoin":519,"allRaw":c["raw"],"actualTyped":115,"markerCount":183,"private":[name for _,name in PRIVATE],"oldLiteral":404},"historical":{"r94Raw":472,"r94Typed":91,"r94Markers":161,"r93Raw":461,"r93Typed":67,"r93Markers":130,"r92Raw":409,"r90Raw":350,"r91Raw":272,"r55Raw":72,"r55Private":3,"scope":"all earlier admitted historical only; no fresh prior native runtime"}}
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":main()
