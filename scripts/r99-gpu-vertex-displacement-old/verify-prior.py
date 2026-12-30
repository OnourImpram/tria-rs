#!/usr/bin/env python3
"""Verify archived R98 original scopes, and one actual same-host retained R98 run."""
import argparse,base64,gzip,hashlib,json,re
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
def pin(b):return {"bytes":len(b),"sha256":H(b)}
def need(c,m):
    if not c:raise AssertionError(m)
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
ADAPTER='AdapterInfo { name: "llvmpipe (LLVM 20.1.2, 256 bits)", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa 25.2.8-0ubuntu0.24.04.5 (LLVM 20.1.2)", backend: Vulkan }'
ORIGINS={
 "old":{"run":52680421024,"job":163033389598,"artifact":18212355372,"zip":{"bytes":734819,"sha256":"5f77ed61914b967794893886dfda7b0d6baf50602592f9bab925c441de4db95e"},"log":{"bytes":1121082,"sha256":"17b81c3241cee9ecedee01e7842231b5a27e722426386b0509bcf2d2e24ab545"},"independent":{"bytes":381339,"sha256":"ffa3b1357fb8107f68938d5a38fb0851531b9b14f6e51d11138285793c06de92"},"primary":{"bytes":119846,"sha256":"689f1e391f5e0eb1e2b11edbc0096250cbc16b8ebfe6e29958884197d4084dcd"},"crc":948,"manifest":947,"helper":"b1ad7322931e9406515616c0775e513cdc41e2f2"},
 "corrected":{"run":52686842094,"job":163054155929,"artifact":18215011112,"zip":{"bytes":889415,"sha256":"64c2fb3ac63da83f11720e6d6408a20d428d3dd5095f1a1fe01f20ac1e7eda93"},"log":{"bytes":1555620,"sha256":"13970069fc5c9d4e6d3827f1e33d72278726d5ca22decf23224179bfa6c744be"},"independent":{"bytes":978592,"sha256":"27b1ec72f1082bbbbfb0be83b423ef7c915cd510ff0d2516c88bf68e2179d919"},"primary":{"bytes":141748,"sha256":"34c4039a7d3819b861e810ad017ad87bef9f294d4a3083e7f0f5aec6ed134006"},"crc":1129,"manifest":1128,"helper":"c494914baf779bc9f510e21901bc61f802ff46aa"}}
# The original public hosted logs contain these exact three absolute-path
# observations. No other rooted/opaque locator belongs in the sealed compact.
PUBLIC_HOSTED_PATHS={
 ("corrected","exact","current-private-shader.log"):[
  "/home/runner/work/tria-rs/tria-rs/crates/tria-wgpu",
  "/home/runner/work/_temp/r98-gpu-world-clip-corrected-target/debug/build/tria-wgpu/b48a2af8811573ba/out/tria_wgpu-b48a2af8811573ba"],
 ("corrected","exact","current-private-witness.log"):[
  "/home/runner/work/_temp/r98-gpu-world-clip-corrected-target/debug/build/tria-wgpu/b48a2af8811573ba/out/tria_wgpu-b48a2af8811573ba"]}
ROOTED_LOCATOR=re.compile(r"""(?<![\w./-])/(?!/)[^\s"'()<>\[\]{},;]+|(?<![\w])(?:[A-Za-z]:[\\/]+|[\\/]{2})[^\s"'()<>\[\]{},;]+""")
OPAQUE_LOCATOR=re.compile(r"\b[A-Za-z][A-Za-z0-9_-]*_b64_[A-Za-z0-9_-]*\b")
def no_other_locators(data):
    observations={}
    def visit(v,where):
        if isinstance(v,dict):
            for k,item in v.items():
                visit(k,where+(None,))
                visit(item,where+(k,))
        elif isinstance(v,list):
            for i,item in enumerate(v):visit(item,where+(i,))
        elif isinstance(v,str):
            need(not OPAQUE_LOCATOR.search(v),"opaque locator forbidden in transported prior compact")
            found=ROOTED_LOCATOR.findall(v)
            if found:
                need(where in PUBLIC_HOSTED_PATHS,"unexpected rooted locator in transported prior compact")
                observations[where]=found
    visit(data,())
    need(observations==PUBLIC_HOSTED_PATHS,"only exact public hosted log path inventory permitted")
def history(owner):
    origin=strict((owner/"prior-origin.json").read_bytes())
    need(origin["schema"]=="tria-r99-gpu-r98-origin-v1"and origin["originals"]==ORIGINS and origin["originalHistoricalPhysicalRereadAtPreparation"] is True,"exact previous two admitted distinct original run identities")
    enc=(owner/"r98-actual-compact.gzip64").read_bytes();need(pin(enc)==origin["compact"]["transport"],"exact archived compact transport")
    z=base64.b64decode(enc,validate=True);raw=gzip.decompress(z)
    need(pin(z)==origin["compact"]["gzip"] and pin(raw)==origin["compact"]["raw"],"exact compact bytes")
    data=strict(raw);need(set(data)=={"old","corrected"},"exact two original prior archives")
    prim={}
    for phase,q in data.items():
        e=ORIGINS[phase];members=q["members"];manifest=q["manifest"].encode()
        need(len(members)==e["crc"]and len({n.casefold()for n in members})==e["crc"] and q["archive"]==e["zip"] and q["providerLog"]==e["log"] and q["physicalOriginalCrc"] is True,"complete prior original evidence "+phase)
        need(pin(manifest)==members["SHA256SUMS"],"literal original checksum manifest")
        rows={}
        for line in manifest.decode().splitlines():
            m=re.fullmatch(r"([0-9a-f]{64})  (\./.+)",line);need(m is not None,"strict original manifest grammar")
            n=m[2][2:];p=PurePosixPath(n);need(not p.is_absolute()and ".."not in p.parts and p.as_posix()==n and n not in rows,"original safe relative row")
            need(n in members and members[n]["sha256"]==m[1],"exact original manifest row "+n);rows[n]=m[1]
        need(len(rows)==e["manifest"]and set(rows)==set(members)-{"SHA256SUMS"},"complete original checksum closure")
        for n,b in q["exact"].items():need(n in members and pin(b.encode())==members[n],"literal previous actual member "+n)
        statuses={n:b for n,b in q["exact"].items()if n.endswith(".exit")}
        need(set(statuses)=={n for n in members if n.endswith(".exit")} and statuses["compile.exit"]==("101\n"if phase=="old"else"0\n") and all(v==("101\n"if n=="compile.exit"and phase=="old"else"0\n")for n,v in statuses.items()),"complete actual status and tee pairs prior")
        need(all(n[:-5]+"-tee.exit"in statuses or n.endswith("-tee.exit")for n in statuses),"complete old process/tee pairing")
        source=strict(q["exact"]["source-before.json"])
        need(q["exact"]["source-before.json"]==q["exact"]["source-after.json"]and source["helper"]==e["helper"]and source["allLiteral"]and source["trackedClean"],"exact prior source before/after")
        need(q["exact"]["primary-host.json"]==q["exact"]["retained-before-host.json"]==q["exact"]["retained-after-host.json"],"exact original same-host primary and adjacent")
        p=q["exact"]["primary-receipt.json"].encode();need(pin(p)==e["primary"],"literal prior actual primary guard receipt")
        j=strict(p);need(j["adapter"]==ADAPTER and j["phase"]==phase and j["runtime"]["exit"]==0 and j["compile"]["exit"]==(101 if phase=="old"else 0),"actual old red vs corrected real software")
        n=436 if phase=="old"else 597
        need(j["completeRawMembers"]==len(j["raw"])==n and len(j["orderedMarkers"])==199 and j["actualTypedDenials"]==(0 if phase=="old"else 129) and j["oldNoCallPairs"]==(129 if phase=="old"else 0),"exact actual prior primary inventory")
        need({"raw/"+k:v for k,v in j["raw"].items()}=={k:v for k,v in members.items()if k.startswith("raw/")},"complete literal prior original primary raw map")
        need(sum(v["bytes"]for v in j["raw"].values())==j["completeRawBytes"],"exact complete prior primary byte count")
        need(q["exact"]["hard-join.txt"].startswith("R98_GPU_"+("OLD"if phase=="old"else"CORRECTED")+"_PROOF_PASS "),"distinct actual prior terminal hard join")
        prim[phase]=(p,j)
    ob,o=prim["old"];cb,c=prim["corrected"]
    need(c["prior"]["receipt"]==pin(ob)and (c["prior"]["literalOldRaw"],c["prior"]["newActualRaw"])==(436,161)and set(o["raw"])<=set(c["raw"]) and len(set(c["raw"])-set(o["raw"]))==161 and all(c["raw"][k]==v for k,v in o["raw"].items()),"actual previous old raw exact subset, 161 genuinely new")
    need(o["official"]==c["official"]and o["deviceLimits"]==c["deviceLimits"]and o["summary"]==c["summary"],"same prior exact bounded comparator")
    corr=data["corrected"]
    need(corr["exact"]["r98-old-primary.json"].encode()==ob,"literal archived previous old input")
    join=strict(corr["exact"]["current-join.json"].encode())
    need(join["literalOldRaw"]==o["raw"] and join["newActualRaw"]=={k:v for k,v in c["raw"].items()if k not in o["raw"]} and join["allCorrectedRaw"]==c["raw"] and len(join["literalOldRaw"])==436 and len(join["newActualRaw"])==161 and join["actualTypedDenials"]==129 and join["actualAdjacentRaw"]==407 and join["actualAdjacentTyped"]==109 and join["actualAdjacentMarkers"]==157 and join["historicalR96FailurePreserved"]and join["historicalR96ArchiveSupplementPreserved"] and not join["oldNativeRuntimeRepeated"],"original previous corrected distinct adjacent and historical R96 failures/supplement")
    need(pin(corr["exact"]["current-join.json"].encode())=={"bytes":215812,"sha256":"abfdad249f922824a59e35899cd2635e32f88f0b4ff141012d9a7f5421c27123"},"exact prior current join from admitted original")
    for tag,test in (("shader","world_clip::tests::r98_world_clip_private_shader_binding_scope"),("witness","world_clip::tests::r98_world_clip_private_admission_witness")):
        log=corr["exact"]["current-private-"+tag+".log"]
        need(re.findall(r"(?m)^running (\d+) tests?\s*$",log)==["1"] and re.findall(r"(?m)^test (.+) \.\.\. ok$",log)==[test] and log.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"exact original corrected R98 private "+tag)
    no_other_locators(data)
    prior={"oldRaw":436,"currentRaw":597,"newRaw":161,"typed":129,"markers":199,"previousOld":pin(ob),"previousCurrent":pin(cb),"priorOriginals":ORIGINS,"originalHistoricalPhysicalRereadAtPreparation":True,"priorOriginalArchiveNotRereadInCurrentHostedRunner":True,"historicalR96FailureAndSeparateSupplementPreserved":True,"olderR97ActualHistoricallyAdmittedNotRepeated":True}
    return prior,ob,c
def actual(owner,proof,prepare):
    prior,old,current=history(owner)
    if proof is None:need(not prepare,"prepare requires proof path");return prior
    if prepare:
        p=proof/"r98-old-primary.json";need(not p.exists(),"fresh previous old receipt")
        p.write_bytes(old)
        return prior
    need((proof/"r98-old-primary.json").read_bytes()==old,"exact prepared archived old")
    for n in ("r98-compile","r98-runtime","r98-private-shader","r98-private-witness","r98-guard","primary-host","retained-before-host","retained-after-host"):
        need((proof/(n+".exit")).read_bytes()==(proof/(n+"-tee.exit")).read_bytes()==b"0\n","actual retained process and tee "+n)
    b=(proof/"r98-current-receipt.json").read_bytes();j=strict(b)
    # Runtime/compile logs are new actual, not cloned earlier outputs.
    for k in ("schema","phase","adapter","deviceLimits","official","raw","completeRawMembers","completeRawBytes","oldGapCharts","healthyCharts","actualTypedDenials","oldNoCallPairs","orderedMarkers","summary","prior"):
        need(j[k]==current[k],"exact actual selected retained R98 field "+k)
    need(j["compile"]["exit"]==0 and j["runtime"]["exit"]==0 and j["compile"]["log"]==pin((proof/"r98-compile.log").read_bytes()) and j["runtime"]["log"]==pin((proof/"r98-runtime.log").read_bytes()),"genuine new retained compile and runtime")
    root=proof/"retained-r98";allraw={}
    for k,v in j["raw"].items():
        p=root/k;need(p.is_file()and not p.is_symlink()and p.resolve()==p,"actual retained raw regular "+k)
        b0=p.read_bytes();need(pin(b0)==v,"complete literal retained raw "+k);allraw[k]=v
    need(len(allraw)==597 and set(allraw)=={p.relative_to(root).as_posix()for p in root.rglob("*")if p.is_file()},"actual retained complete 597 files")
    private={}
    for tag,test in (("shader","world_clip::tests::r98_world_clip_private_shader_binding_scope"),("witness","world_clip::tests::r98_world_clip_private_admission_witness")):
        b0=(proof/("r98-private-"+tag+".log")).read_bytes();s=b0.decode()
        need(re.findall(r"(?m)^running (\d+) tests?\s*$",s)==["1"]and re.findall(r"(?m)^test (.+) \.\.\. ok$",s)==[test] and s.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"actual exact retained private "+tag)
        private[tag]={"test":test,"log":pin(b0),"exit":0}
    hosts=[(proof/n).read_bytes()for n in("primary-host.json","retained-before-host.json","retained-after-host.json")]
    need(hosts[0]==hosts[1]==hosts[2],"same host primary and adjacent actual")
    return {"schema":"tria-r99-gpu-retained-r98-actual-v1","prior":prior,"actualRetainedRaw":597,"actualRetainedTyped":129,"actualRetainedMarkers":199,"actualSoftwareVulkanOnly":True,"noOlderRuntime":True,"private":private,"raw":allraw,"currentReceipt":pin(b),"sameHost":pin(hosts[0]),"noGeneralTolerance":True}
def main():
    p=argparse.ArgumentParser();p.add_argument("--owner",type=Path,required=True);p.add_argument("--proof",type=Path);p.add_argument("--prepare",action="store_true")
    a=p.parse_args();owner=a.owner.resolve();proof=a.proof.resolve()if a.proof else None
    print(json.dumps(actual(owner,proof,a.prepare),sort_keys=True,indent=2))
if __name__=="__main__":main()
