#!/usr/bin/env python3
"""Actual V3 independent same-source-semantic comparison against admitted V1 Web/native receipts."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
import strict as s
H,C,M,need=s.H,s.C,s.M,s.need
ROOT,OUT,HERE=s.ROOT,s.OUT,s.HERE
EXPECTED_PRIOR="95615f356a82fea0370a3309706b9b22d5483807a0008511f4cec06802d21011"
CONTROL="crates/tria-wasm/src/textures/r80_texture_region_controls.rs"
META={"packages/tria-web/wasm/BUILD_BINDING.json","packages/tria-web/wasm/SOURCES.sha256"}
def prior():
    p=HERE/"v1-actual.json";need(H(p.read_bytes())==EXPECTED_PRIOR,"immutable V1 actual comparison map")
    a=s.rd(p);need(a["schema"]=="r80-v1-actual-web-and-native-comparison-v1" and a["provider"]==dict(run=52106817825,job=161120408473,artifact=17975327925,terminalJobResult="failure",failedOnlySeparateStudioGuardAndHardJoin=True,webOwnedGateActualSuccess=True),"truthful actual V1 Web-only admission")
    need(a["original"]==dict(bytes=6029235,sha256="39588744e00ef92b2a138a5c22d914d4e9ce5187ecafec7ab4c2ae3a73b645ab") and a["independentReceipt"]==dict(bytes=112131,sha256="3d1b0cfa14da363a8dbfe1d5797f00007c06a2718fcdf8aebb6212cc5f3f20d3"),"admitted immutable V1 original and independent proof")
    return a
def emit(name,doc):
    p=OUT/name;need(not p.exists(),"never overwrite actual comparison receipt")
    p.write_text(json.dumps(doc,indent=2,sort_keys=True)+"\n");print(p.read_text(),end="")
def source(pre=False):
    a=prior();_,_,pins,current=s.source(pre);v=a["source"];old=v["all310Inputs"]
    need(v["commit"]==pins["chain"][2][0] and v["tree"]==pins["chain"][2][1] and v["helperCommit"]=="859e2b2ac799da2b59f128d0f4a7f8fcfe9823d9","V1 actual direct source")
    need(len(old["files"])==len(current["files"])==310 and set(old["files"])==set(current["files"]) and H(C(old["files"]))==old["sha256"]=="70ff86b32cb8ef7e6e1657da69b27b6671b55e42a207292217ca9d210310d66d","exact V1 observed Web input inventory")
    need(all(H(s.direct(v["commit"],n))==h for n,h in old["files"].items()),"all310 V1 direct Git input bytes")
    changed=sorted(n for n,h in current["files"].items() if old["files"][n]!=h)
    need(changed==[CONTROL] and current["sha256"]=="f0064b83fe32c0862347ce43c8e88c1cece3cda54e89d44d5044f183b973bba8","exact single changed bind input, fresh compilation mandatory")
    return a,pins,current
def native():
    a,pins,current=source(True);p=a["native"]
    need(p["provider"]["run"]==52106817825 and p["provider"]["job"]==161120408590 and p["provider"]["artifact"]==17974588849 and p["provider"]["conclusion"]=="success" and p["independentReceipt"]==dict(bytes=21928,sha256="a0261cdb82ca0a9ccebfccd01facb078fa2888c1d303d51ab71190edd9d250ff"),"exact admitted V1 native origin")
    guard=ROOT/"scripts/verify-r80-texture-region.py"
    need(M(guard.read_bytes())==p["guard"],"immutable native guard")
    g={"__name__":"r80_v3_native_guard"};exec(compile(guard.read_bytes(),str(guard),"exec"),g)
    b=(OUT/"native-control.stdout").read_bytes();e=(OUT/"native-control.stderr").read_bytes();x=(OUT/"native-control.exit").read_bytes()
    need(x==b"0\n","actual current targeted native exit")
    r=g["native_host"](b,e,0,"green");semantic={k:r[k] for k in ("classification","rc","passed","namedTests","markers")}
    profiles=p["allFourProfileSemantics"]
    need(set(profiles)=={"native-assets-debug","native-assets-release","native-base-debug","native-base-release"} and all(semantic==v for v in profiles.values()),"exact targeted current actual native vs all admitted V1 profile semantics")
    emit("native-control-receipt.json",dict(allExact=True,priorProvider=p["provider"],priorFourProfiles=4,currentNewProfiles=1,profile="native-assets-debug",allFourPriorMarkerSemanticsExact=True,currentActual=r,checkout=s.git("rev-parse","HEAD").decode().strip(),normalized=pins["chain"][0],scope="R80 V3 changed test control only; actual targeted native re-run; no claim of four new profiles"))
def pre():
    a,p,c=source(True);print(json.dumps(dict(allExact=True,priorV1InputSha256=a["source"]["all310Inputs"]["sha256"],currentV3InputSha256=c["sha256"],inputCount=310,onlyChangedInput=CONTROL,newCompileRequired=True)))
def post():
    a,p,c=source();receipt=s.rd(OUT/"strict-receipt.json");need(receipt["allExact"] and receipt["checkout"]==s.git("rev-parse","HEAD").decode().strip() and receipt["inputCount"]==310 and receipt["inputSha256"]==c["sha256"],"actual complete new V3 strict receipt")
    need(all(receipt[k]==v for k,v in a["strictCounts"].items()) and receipt["rawPublicExports"]==a["abi"],"all current V1 aggregate/ABI exact")
    for n in ("standalone-fmt","standalone-clippy"):
        need((OUT/(n+".exit")).read_bytes()==(OUT/(n+"-tee.exit")).read_bytes()==b"0\n" and (OUT/(n+".log")).is_file(),"actual standalone pinned strict gate "+n)
    need(re.search(r"(?m)^\s*Finished .*\btarget\(s\)",(OUT/"standalone-clippy.log").read_text()) is not None,"actual standalone strict Clippy completed")
    nr=s.rd(OUT/"native-control-receipt.json")
    need(nr["allExact"] and nr["currentNewProfiles"]==1 and nr["checkout"]==receipt["checkout"] and nr["normalized"]==p["chain"][0],"actual changed control validated after Clippy")
    generated={n:M((ROOT/n).read_bytes()) for n in a["actualGenerated"]}
    gd=sorted(n for n,h in generated.items() if h!=a["actualGenerated"][n])
    # Record differences first; a genuine byte variation needs explicit independent
    # analysis, never silently deleted from evidence. V3's release inputs differ.
    diagnostic=dict(prior=a["actualGenerated"],current=generated,differences=gd,expectedMetadataChanges=sorted(META))
    emit("v1-generated-byte-comparison.json",diagnostic)
    need(set(gd)==META,"V3 fresh actual output differences must be only binding/stamp; preserve actual variation for review")
    r=s.rd(OUT/"npm/web-package-report.json");files={x["path"]:dict(bytes=x["bytes"],sha256=x["sha256"]) for x in r["files"]}
    need(set(files)==set(a["packageFiles"]) and sorted(n for n,h in files.items() if h!=a["packageFiles"][n])==sorted(n.removeprefix("packages/tria-web/") for n in META),"all68 other canonical installed package files literal V1")
    need(M((OUT/"sdk-emission.json").read_bytes())==a["emission"] and r["wasm"]==a["wasmReport"],"all30 actual TS emitted bytes and compiled module sizes/gzip hashes exact V1")
    witnesses={k:H(C(v)) for k,v in r.items() if k.endswith("Witness")}
    need(witnesses==a["witnesses"] and len(witnesses)==48,"all48 exact V1 package witnesses")
    sdk=(OUT/"sdk.log").read_text().splitlines();npm_text=(OUT/"npm-consumer.log").read_text();npm=npm_text.splitlines()
    marks={}
    for name in a["markerGroups"]:
        x=[l[len(name)+1:] for l in sdk if l.startswith(name+" ")];y=[l[len(name)+3:] for l in npm if l.startswith("# "+name+" ")]
        need(x==y and x,"actual V3 source/installed marker rows "+name);marks[name]=dict(count=len(x),**M("\n".join(x).encode()))
    need(marks==a["markerGroups"] and len(marks)==33,"all33 exact V1 raw marker groups")
    lessons=s.parse_lessons(npm_text,a["lessons"]);rows=[]
    for x in lessons:
        need(x["archiveSha256"]==receipt["archiveSha256"] and x["inventoryBefore"]==x["inventoryAfter"]==receipt["installedInventorySha256"],"actual current lesson archive/inventory")
        for k in ("archiveSha256","inventoryBefore","inventoryAfter"):x[k]=None
        rows.append(dict(scope=x["scope"],semanticSha256=H(C(x))))
    need(rows==a["lessons"] and len(rows)==9,"all9 full V1 lesson semantics; only actual archive/inventory IDs recalculated")
    o=s.rd(OUT/"texture-region/texture-region-join.json");sem={k:o[k] for k in ("allExact","allEightCases","priorExactControls","currentCanonicalWitness","strictModes","strictSource")}
    for k in ("source","installed"):sem[k]={n:o[k][n] for n in ("classification","rc","tests","positive","guardedRed","controls","witnesses")}
    need(H(C(sem))==a["ownerSemanticSha256"],"actual current R80 source/installed/strict owner complete V1 semantics")
    emit("v1-current-comparison.json",dict(allExact=True,priorWebProvider=a["provider"],priorWebOriginal=a["original"],priorIndependentReceipt=a["independentReceipt"],priorNative=pins_native(a),newActualSource={"checkout":receipt["checkout"],"normalized":p["chain"][0],"runId":int(os.environ["GITHUB_RUN_ID"]),"attempt":int(os.environ["GITHUB_RUN_ATTEMPT"]),"job":os.environ["GITHUB_JOB"]},newWebCompile=True,newCanonicalPack=True,newStudioCompile=False,standaloneClippyActual=True,currentNativeProfiles=1,exactGeneratedEight=True,changedOnlyGeneratedMetadata=gd,packageExactOther68=True,exactAll48Witnesses=True,exactAll33RawMarkerGroups=True,exactAllNineLessonSemantics=True,exactOwnerSemantics=True,strictReceipt=M((OUT/"strict-receipt.json").read_bytes()),currentNativeReceipt=M((OUT/"native-control-receipt.json").read_bytes())))
def pins_native(a):return dict(provider=a["native"]["provider"],independentReceipt=a["native"]["independentReceipt"])
if __name__=="__main__":
    mode=sys.argv[1];{"pre":pre,"native":native,"post":post}[mode]()
