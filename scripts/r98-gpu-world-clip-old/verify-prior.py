#!/usr/bin/env python3
"""Prior actual R97 independent receipt replay and one current same-host R97 retained run."""
import argparse,base64,gzip,hashlib,json,re
from pathlib import Path
BASE=Path(__file__).resolve().parent
ORIGIN=json.loads("{\"schema\":\"tria-r98-gpu-world-clip-old-retained-origin-v1\",\"priorOld\":{\"run\":52651776346,\"job\":162938918683,\"artifact\":18199199613,\"conclusion\":\"success\",\"archive\":{\"bytes\":550680,\"sha256\":\"015f2c2536388846d83ea37443113d6f7ff773bace3259aef798f612e06cbb3c\"},\"log\":{\"bytes\":728032,\"sha256\":\"fc4d4eb6208e56e458884d77e8cfe29fa3d8b6ea0979fc0e0937de8e159d3071\"},\"crc\":527,\"manifestRows\":526,\"independent\":{\"bytes\":175726,\"sha256\":\"62c03b7522abd14f631d3bbc1874f02b99ef4671e0e4e64c29de548e0bb2feff\"},\"gzip\":{\"bytes\":21222,\"sha256\":\"5b71cb2465821b55556e8b1fb1f3085a63322daae1ce57beb82f9f8f037fedf3\"},\"transport\":{\"bytes\":28296,\"sha256\":\"aed0a5903c3116bd90b81e3abdead0dce5790a05fc9da9a12ff0bda626c49f6f\"},\"primary\":{\"bytes\":94695,\"sha256\":\"c5f06458a3f4a3d8fc44817ebf99f6ba5f3700b17b5b916c2a69e15bc3e459b1\"},\"raw\":332,\"noCall\":109,\"markers\":157,\"canonical\":\"88ace41b801359808e66e1edaa4e25cb85cf5848\",\"helper\":\"fdb2253c1f7cd261e865985c56a2cdf737f4a3bc\",\"helperTree\":\"f833a50fee93eec2bcf4474f76c8895723b43ff9\"},\"priorCorrected\":{\"run\":52657915662,\"job\":162958962849,\"artifact\":18203355253,\"conclusion\":\"success\",\"archive\":{\"bytes\":629407,\"sha256\":\"f82ae9642bd38106ef7c5649dcc4ab38f14a068088566a3d2529a6054dad4cc9\"},\"log\":{\"bytes\":773325,\"sha256\":\"d4d24d423aff7442a655a98263827af094a258c8691bc7595eec1de01b7c5f15\"},\"crc\":627,\"manifestRows\":626,\"independent\":{\"bytes\":256439,\"sha256\":\"9006c60e32ee926299c37149bc23df7a0de15af5ec7a4883a0873f688f1353d8\"},\"gzip\":{\"bytes\":27947,\"sha256\":\"e4d7205b971dcac540bce646bc228c9770a8dd30fdede1aa4c96b45dff247b8a\"},\"transport\":{\"bytes\":37264,\"sha256\":\"7edbc5373852afc32f0d92e6a1573b01dae4624bb5e70b7ac74ccf556c5c0c5e\"},\"primary\":{\"bytes\":104360,\"sha256\":\"8ea921f971376e91c6f49049b98b01806e45e52ec5e93b38b7a22732dca988f6\"},\"raw\":407,\"typed\":109,\"markers\":157,\"normalized\":\"f447f072e4205781967159376e2f8c1a2da1924d\",\"normalizedTree\":\"1a5bed471fcd28d43770f49044103bb993b0f2b7\",\"helper\":\"e572a186d3a8c88f6d804f8b448c4b9e2800e6d5\",\"helperTree\":\"35eb85b094e30f932aa916135ee92622cb93c264\",\"private\":[\"flat_shading::tests::r97_flat_shading_private_shader_binding_selection\",\"flat_shading::tests::r97_flat_shading_private_admission_witness\"]},\"official\":{\"priorRun\":52657915662,\"priorProducerJob\":162958748690,\"priorArtifact\":18203045582,\"priorConclusion\":\"success\",\"priorOuter\":{\"bytes\":4489862,\"sha256\":\"a90a1a9718ed1ba5b6225738a10dd24c0d34c27342619f12ac546a1f7010037e\"},\"priorInner\":{\"bytes\":4490394,\"sha256\":\"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9\"},\"currentSharedArtifact\":\"r98-official-three-188\",\"currentSharedProducer\":\"r188-shared-source\"},\"sourceCarry\":{\"acceptedMain\":\"461e4883af1b18bb211d16abf94818899ffabd11\",\"acceptedTree\":\"c61b7de3ba830896114483296b9b1de8b1bd1b1b\",\"candidate\":\"625189850d364b0853a671a27b2bd8ef8a6f7da4\",\"priorNormalizedSourceMap\":{\"bytes\":263452,\"sha256\":\"6e7796ef2774deeba1c997bdae89ebcf3cbbd8e810478cb3edc3f66cc65f6c15\"},\"priorNormalizedGzip\":{\"bytes\":88947,\"sha256\":\"c6c29f3ba04974b5a9581f4e16d4ffbebb2535689c5a1909d3ac1e5a1fe55a44\"},\"priorNormalizedTransport\":{\"bytes\":118596,\"sha256\":\"b8769ef9c6092a2c9ab7300f6c6871225eafb413d751858ffabf2946a0c18a1f\"},\"ordinaryCarryReceipt\":{\"bytes\":37978,\"sha256\":\"290cf33024d6d5facbe2f713f9e9e2405b09cec49bc969a8f7e5ea8eee6b0253\"}},\"historicalPolicy\":\"Exact previously independent full old and corrected receipts with all member and raw rows, not a new physical archive reread. R96 original whole failure (14 scoped radial changes) and separate same-host/archive supplement preserved; only R97 selected same-host adjacent actual, no older runtime, no causal or general tolerance.\"}")
def need(b,m):
    if not b:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def serialize(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def historical(read):
    p=strict(read("prior-origin.json"));need(p==ORIGIN,"literal previously admitted origin, not a new provider lookup")
    reports=[]
    for name,key in [("r97-old-independent.gzip64","priorOld"),("r97-corrected-independent.gzip64","priorCorrected")]:
        e=read(name);o=p[key];need(rec(e)==o["transport"],"literal archived receipt transport "+name)
        z=base64.b64decode(e,validate=True);b=gzip.decompress(z);need(rec(z)==o["gzip"]and rec(b)==o["independent"],"literal independent prior receipt "+name)
        q=strict(b);need(all(q[k]==o[k]for k in ("run","job","artifact","conclusion","archive","log")),"original successful prior provider identity")
        m=q["members"];need(len(m)==q["crcMembers"]==o["crc"]and q["manifestRows"]==o["manifestRows"]==len(m)-1 and m["SHA256SUMS"]==q["manifest"],"exact independently read full prior CRC and manifest inventory")
        need(q["historicalOriginalFailureNotRelabeled"] and q["historicalNoGeneralTolerance"] and q["historical"]["priorFailurePreserved"] and q["historical"]["priorArchiveOnlySupplementPreserved"] and q["historical"]["noTolerance"] and q["historical"]["noCausalClaim"],"earlier actual failure and archive-only separate supplement preserved")
        need(q["source"]["helper"]==o["helper"] and q["source"]["tree"]==o["helperTree"] and q["source"]["fullSource"]["trackedClean"] is True,"literal prior source closure")
        a=q["primary"];raw=a["raw"];ar=serialize(a)
        need(rec(ar)==o["primary"]==q["primaryReceipt"]==m["primary-receipt.json"]==m["primary-guard.log"],"exact primary original bytes reconstructed from independent receipt")
        need(len(raw)==a["completeRawMembers"]==o["raw"] and len(a["orderedMarkers"])==o["markers"] and a["runtime"]["exit"]==0 and a["schema"]=="tria-r97-native-gpu-flat-shading-actual-v1","complete previous actual primary")
        need(set("raw/"+n for n in raw)=={n for n in m if n.startswith("raw/")} and all(m["raw/"+n]==v for n,v in raw.items()),"all prior original raw digest rows literally joined")
        need(all(s["tee"]==0 and s["process"]==(101 if key=="priorOld" and n=="compile"else 0)for n,s in q["statuses"].items()),"all prior observed process and tee exits")
        need(q["retained"]["rawCount"]==73 and q["retained"]["actualTyped"]==7 and len(q["retained"]["markers"])==33 and len(q["retained"]["actualPrivate"])==2,"old R96 selective only retained as historical")
        reports.append((q,a,ar))
    old,a,ar=reports[0];cur,c,cr=reports[1];po=p["priorOld"];pc=p["priorCorrected"]
    need(a["phase"]=="old" and a["compile"]["exit"]==101 and a["actualTypedDenials"]==0 and a["oldNoCallPairs"]==po["noCall"]==109 and a["prior"] is None,"genuine old missing API and no-call sentinels")
    need(c["phase"]=="corrected" and c["compile"]["exit"]==0 and c["actualTypedDenials"]==pc["typed"]==109 and c["oldNoCallPairs"]==0 and c["prior"]["receipt"]==rec(ar),"actual current typed vs old no-call distinguished")
    need(c["adapter"]==a["adapter"] and c["official"]==a["official"] and c["summary"]==a["summary"] and c["deviceLimits"]==a["deviceLimits"],"literal prior actual independent comparison scope")
    need(cur["literalOldRaw"]==a["raw"] and all(c["raw"].get(n)==v for n,v in a["raw"].items()) and cur["newActualRaw"]=={n:v for n,v in c["raw"].items()if n not in a["raw"]} and len(cur["newActualRaw"])==75,"literal 332 old +75 actual new, complete407")
    need(cur["source"]["normalized"]==pc["normalized"] and cur["source"]["normalizedTree"]==pc["normalizedTree"]and cur["source"]["fullSource"]["sourceMap"]==p["sourceCarry"]["priorNormalizedSourceMap"],"source identity of genuine retained R97 actual")
    need(cur["official"]["run"]==p["official"]["priorRun"]and cur["official"]["job"]==p["official"]["priorProducerJob"]and cur["official"]["artifact"]==p["official"]["priorArtifact"] and cur["official"]["archive"]==p["official"]["priorOuter"]and cur["official"]["inner"]==p["official"]["priorInner"],"single actual prior official pinned")
    need(cur["statuses"]["current-private-shader"]["process"]==cur["statuses"]["current-private-witness"]["process"]==0,"prior private actual gates")
    return {"oldRaw":332,"currentRaw":407,"newRaw":75,"typed":109,"markers":157,"historicalR96Raw73":True,"historicalR96FailurePreserved":True,"historicalR96SeparateArchiveSupplement":True,"priorOriginalArchivesPhysicallyRereadHere":False,"oldPrimary":rec(ar),"currentPrimary":rec(cr),"oldIndependent":po["independent"],"currentIndependent":pc["independent"],"priorOfficial":p["official"]["priorInner"]},ar,c
def selected(log,test):
    b=log.read_bytes();t=b.decode();need(re.findall(r"(?m)^running (\d+) tests?\s*$",t)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",t)==[test]and t.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"one actual named private native test "+test)
    return {"test":test,"log":rec(b),"actualExit":0}
def main():
    p=argparse.ArgumentParser();p.add_argument("--owner",type=Path,required=True);p.add_argument("--proof",type=Path,required=True);p.add_argument("--prepare",action="store_true");a=p.parse_args()
    h,ar,c=historical(lambda n:(a.owner/n).read_bytes())
    proof=a.proof
    if a.prepare:
        fp=proof/"r97-old-primary.json";need(not fp.exists(),"fresh exact old primary reconstruction");fp.write_bytes(ar)
        print(json.dumps(h,sort_keys=True,indent=2));return
    need((proof/"r97-old-primary.json").read_bytes()==ar,"literal previous old primary input")
    raw=(proof/"r97-current-receipt.json").read_bytes();q=strict(raw)
    need(q["phase"]=="corrected" and q["compile"]["exit"]==q["runtime"]["exit"]==0 and q["completeRawMembers"]==len(q["raw"])==407 and q["actualTypedDenials"]==109 and q["oldNoCallPairs"]==0 and q["prior"]["receipt"]==rec(ar),"genuine current R97 selected full actual")
    for k in ("raw","orderedMarkers","summary","official","deviceLimits","adapter","independentPureIdeal","completeRawBytes"):need(q[k]==c[k],"literal previously admitted full current R97 field "+k)
    files={p.relative_to(proof/"retained-r97").as_posix():p for p in (proof/"retained-r97").rglob("*")if p.is_file()}
    need(set(files)==set(q["raw"]) and all(not f.is_symlink()and f.resolve()==f.absolute() and rec(f.read_bytes())==q["raw"][n]for n,f in files.items()),"all407 genuinely observed retained raw files direct exact")
    for stage in ("r97-compile","r97-runtime","r97-private-shader","r97-private-witness","r97-guard","primary-host","retained-before-host","retained-after-host"):
        need((proof/(stage+".exit")).read_bytes()==(proof/(stage+"-tee.exit")).read_bytes()==b"0\n","actual retained process/tee "+stage)
    host=(proof/"primary-host.json").read_bytes()
    need(host==(proof/"retained-before-host.json").read_bytes()==(proof/"retained-after-host.json").read_bytes(),"same actual host boot, ICD, CPU and toolchain")
    ps=[selected(proof/(n+".log"),test)for n,test in zip(("r97-private-shader","r97-private-witness"),ORIGIN["priorCorrected"]["private"],strict=True)]
    print(json.dumps({"schema":"tria-r98-gpu-retained-r97-actual-v1","prior":h,"raw":q["raw"],"currentReceipt":rec(raw),"actualRetainedRaw":len(files),"actualRetainedTyped":109,"actualRetainedMarkers":len(q["orderedMarkers"]),"private":ps,"sameHost":strict(host),"actualSoftwareVulkanOnly":True,"noOlderRuntime":True,"noGeneralTolerance":True},sort_keys=True,indent=2))
if __name__=="__main__":main()
