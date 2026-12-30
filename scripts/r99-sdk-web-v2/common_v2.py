#!/usr/bin/env python3
"""R99 Web V2 source and actual V1 carry; original old-scope verifier reused unchanged."""
import sys,runpy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"scripts/r99-sdk-hierarchy-corrected"))
from common import *
V1="cc209b00adf96bc1c4e0b9d8a8f8db138bfc0e2d";V1TREE="dacc864d9077902f1788f778b2bea8fd0eff9219"
N="916587ac3300eec4c49d3545fce81a18abf43c7e";NT="60ae356d5767b4daca8448a2b410e373cda1d6ad"
E="7d5ea823dae4e9b13504e534f7d733b9bc513a86";ET="9a46840a755479ec376ce44d00d0ef32a0ea6b10"
DIR="scripts/r99-sdk-web-v2"
ENGINE="packages/tria-web/src/engine.ts";SUP="packages/tria-web/test/r99-hierarchy-translation-consistency.test.mjs"
V1MAP="scripts/r99-fresh-web-v2-host/original-v1.json"
V1RAW="dist/r99-combined-fresh-web/"
def source(r,pre=False):
    p=rd(r/DIR/"source-pins.json");original=rd(r/ROOTDIR/"source-pins.json")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(p["bound"]and p["chain"]==[[E,ET],[N,NT],*original["chain"][1:]]and p["originalCorrectedHelper"]==[V1,V1TREE]and parents(r,head)==[E]and parents(r,V1)==[N]and git(r,"rev-parse",V1+"^{tree}").decode().strip()==V1TREE,"exact current effective sole-parent and original corrected helper sibling")
    for i,(c,t)in enumerate(p["chain"]):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact effective ancestry tree")
        if i+1<len(p["chain"]):need(parents(r,c)==[p["chain"][i+1][0]],"exact effective source parents")
    delta=git(r,"diff","--name-status","--no-renames",N,E).decode().splitlines()
    need(set(delta)=={"M\t"+ENGINE,"A\t"+SUP},"sole exact TS repair and supplemental new test")
    need(M(direct(r,N,ENGINE))==dict(bytes=184605,sha256="608eaf15a572713d2f9e095aec100373c4a5e84b9d7be5cf03d9605ee8d2fbba")and M(direct(r,E,ENGINE))==dict(bytes=186650,sha256="93d9615c49a93b7bfb0a447bef07c335438ba3e79c16d5431dd37be77a20f868")and M(direct(r,E,SUP))==dict(bytes=8527,sha256="5412721d062684de5278388556b0005ef0279bc36266b3ada98e630955a075bf"),"literal exact effective repair and supplemental")
    need(p["retainedCurrent"]=={**original["retainedCurrent"],ENGINE:M(direct(r,E,ENGINE)),SUP:M(direct(r,E,SUP))}and len(p["retainedCurrent"])==714 and p["generated"]==original["generated"],"all713 prior current retained except exact engine plus one supplemental, inherited ten")
    for n,v in p["retainedCurrent"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,E,n)==direct(r,head,n),"exact effective source "+n)
    for n,v in p["literalV1HelperFiles"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,V1,n)==direct(r,head,n),"literal historical corrected V1 proof source "+n)
    for n,v in p["rootEvidence"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,head,n),"exact current root source evidence "+n)
    ledger=rd(r/"scripts/r99-corrected-web-v2-root/original-successful-scopes.json");native=ledger["scopes"]["sdkNative"]
    need(ledger["schema"]=="tria-r99-corrected-successful-scopes-v1"and ledger["effective"]==dict(commit=E,tree=ET,parent=N)and ledger["original"]==dict(run=52731904390,commit=V1,tree=V1TREE,conclusion="failure",successJobs=6,failedJobs=2)and native["job"]==163203487746 and native["artifact"]==dict(id=18234140023,bytes=122252,sha256="d5bb83fc6527959db80b9ca007f36c825be156abf8774f5d713914e7577dac55")and native["log"]==dict(bytes=100494,sha256="e1bb148cc67fe754d078ee995344216a8da29275eaf5e4dcd1443704dd1a57bf")and native["independent"]==dict(bytes=34709,sha256="d9a283a1ec420d6d8b98181494d281d203d89c743286f9909b06ea2c54fdd6dd"),"exact independent admitted original current R99 SDK native success; do not repeat")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean helper before current prior-generated adoption")
    else:need(set(git(r,"diff","--name-only","HEAD").decode().splitlines())<=set(p["generated"])and not git(r,"ls-files","--others","--exclude-standard"),"only bounded exact generated adoption may modify tracked source")
    return p,dict(head=head,tree=tree,effective=E,effectiveTree=ET,normalized=N,normalizedTree=NT,sourcePins=M((r/DIR/"source-pins.json").read_bytes()),rootEvidence=p["rootEvidence"],retainedCurrent=p["retainedCurrent"],originalCorrectedHelper=p["originalCorrectedHelper"])
def original_v1(r,s):
    v=rd(r/V1MAP);ad=rd(s/"adoption.json")
    need((v["run"],v["job"],v["artifact"])==(52731904390,163203269108,18232404320)and v["archive"]==dict(bytes=6954315,sha256="8a0f020e62dbf5a805baeda8daf68e598e67bacdc9fee184a33048de6e3c7a62")and v["log"]==dict(bytes=6937314,sha256="98cc5ebecb791e834da98e2ed253b4833b8f709bdd0e828ec9586f959b8d0e31")and v["historicalOnly"]and len(v["originalMembers"])==51,"exact genuine original V1 whole failure admitted only for completed partial scopes")
    want={k.removeprefix(V1RAW):x for k,x in v["originalMembers"].items()if k.startswith(V1RAW)}
    need(len(want)==41 and {k:M(b)for k,b in files(s/"original-v1-shared").items()}==want,"all41 copied actual original shared raw bytes")
    need(ad["allExact"]and ad["originalWholeFailureRetained"]and ad["originalOuterZipNotReadOnHost"]and ad["priorActualR99WebBuildCarried"]and not ad["newWebBuildExecuted"]and [ad[k]for k in ("originalRun","originalJob","originalArtifact")]==[v[k]for k in ("run","job","artifact")]and ad["originalArchive"]==v["archive"]and ad["originalLog"]==v["log"]and ad["originalMembers"]==v["originalMembers"]and ad["originalGenerated"]==v["originalGenerated"]and ad["originalCompilerOutputs"]==v["originalCompilerOutputs"]and ad["originalExitPairs"]==v["originalExitPairs"]and ad["originalMap"]==M((r/V1MAP).read_bytes())and ad["originalExpandedMembersVerified"]==51 and ad["originalRawMembersCopied"]==41 and ad["source"]==E and ad["tree"]==ET and ad["compilerInputCount"]==438 and ad["compilerInputSha256"]==v["freshWebCompiler"]["sha256"],"exact shared source-bound original actual adoption")
    need(len(v["originalGenerated"])==10 and all(M((r/n).read_bytes())==x for n,x in v["originalGenerated"].items()),"all10 original actual fresh generated bytes carried literal")
    for n,x in v["originalExitPairs"].items():
        need((s/"original-v1-shared"/(n+".exit")).read_bytes()==(str(x["process"])+"\n").encode()and (s/"original-v1-shared"/(n+"-tee.exit")).read_bytes()==(str(x["tee"])+"\n").encode(),"exact literal original process and tee outcomes")
    need(all(x==dict(process=1 if n in ("sdk","npm-consumer")else 0,tee=0)for n,x in v["originalExitPairs"].items()),"original failed source/consumer and only actual succeeded prerequisite scopes carried")
    return v,ad
def partial_sdk(r,s,current_source,current_installed):
    v,ad=original_v1(r,s);base=s/"original-v1-shared"
    oldsrc=(base/"sdk.log").read_text();oldnpm=(base/"npm-consumer.log").read_text()
    for k,n in (("tests",979),("pass",977),("fail",2),("suites",0),("cancelled",0),("skipped",0),("todo",0)):
        need([l for l in oldsrc.splitlines()if l.startswith("ℹ "+k+" ")]==["ℹ "+k+" "+str(n)],"original actual whole source failed only two")
    oldblocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",oldnpm);need(len(oldblocks)==79 and "# R99_HIERARCHY_WEB "in oldblocks[-1] and "# fail 2\n"in oldblocks[-1] and "# pass 6\n"in oldblocks[-1]and "# tests 8\n"in oldblocks[-1],"actual original failed canonical partial block79")
    need(sum(int(re.search(r"(?m)^# tests (\d+)$",b)[1])for b in oldblocks)==603 and sum(int(re.search(r"(?m)^# pass (\d+)$",b)[1])for b in oldblocks)==601,"actual original installed603 and601 reached, no whole success")
    need([re.findall(r"(?m)^not ok \d+ - (.+)$",oldblocks[-1])]==[["CPU: R99 intrinsic packet validation and liveness boundaries","GPU-capable CPU: R99 intrinsic packet validation and liveness boundaries"]]and oldsrc.count("Missing expected exception (Error).")==2 and oldblocks[-1].count("Missing expected exception (Error).")==2 and oldsrc.count("r99-hierarchy-snapshot.test.mjs:219:81")==2 and oldblocks[-1].count("r99-hierarchy-snapshot.test.mjs:219:81")==2,"precise original actual source and packed failure same frozen line")
    def texts(s,p):return [l.removeprefix(p)for l in s.splitlines()if l.startswith(p)]
    a=texts(oldsrc,"R99_HIERARCHY_WEB ");b=texts(oldblocks[-1],"# R99_HIERARCHY_WEB ")
    x=texts(current_source,"R99_HIERARCHY_WEB ");y=texts(current_installed,"# R99_HIERARCHY_WEB ")
    cases=[(e,c)for e in ("CPU","GPU-capable CPU")for c in ("control","owned","denials")]
    need(len(a)==len(b)==6 and a==b and [(load(t)["entry"],load(t)["case"])for t in a]==cases and len(x)==len(y)==8 and x==y and [t for t in x if load(t)["case"]!="transport"]==a,"all six actual prior source and installed rows retained byte-literal; current eight actual")
    return dict(allExact=True,originalWholeWebV1FailureRetained=True,actualSourcePassed977=True,actualInstalledPassed601=True,originalSixRowsRetainedExact=True,originalRawMarkerSha256=H("\n".join(a).encode()),originalSource=M((base/"sdk.log").read_bytes()),originalNpm=M((base/"npm-consumer.log").read_bytes()),originalArchive=v["archive"],originalLog=v["log"],sharedAdoption=M((s/"adoption.json").read_bytes()))
def supplemental(r,s):
    q=(r/DIR/"supplemental-witness.py.txt").read_bytes();need(M(q)==dict(bytes=3282,sha256="1403d1096b76fe49a99a1d3e2cd53b2d32d4dea1c136348ff06ae0eaa00b13c9"),"exact supplement observation source")
    ns=dict(hashlib=hashlib,json=json,re=re);exec(compile(q,"pure supplemental observation","exec"),ns)
    sdk=(s/"sdk.log").read_text();npm=(s/"npm-consumer.log").read_text()
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm);bb=[b for b in blocks if "# R99_HIERARCHY_TRANSLATION "in b];need(len(blocks)==81 and len(bb)==1,"one exact actual supplemental installed TAP")
    a=ns["hierarchy_translation_consistency_observation"](sdk,"spec");b=ns["hierarchy_translation_consistency_observation"](bb[0],"tap")
    w=rd(s/"npm/web-package-report.json")["hierarchyTranslationConsistencyWitness"]
    prefix="R99_HIERARCHY_TRANSLATION ";x=[l.removeprefix(prefix)for l in sdk.splitlines()if l.startswith(prefix)];y=[l.removeprefix("# "+prefix)for l in bb[0].splitlines()if l.startswith("# "+prefix)]
    need(a==b and len(x)==len(y)==4 and x==y and all(w[k]==v for k,v in a.items())and w["tests"]==4 and w["literalReplacements"]==6 and w["inverseExact"]and w["sourceFixtureSha256"]=="5412721d062684de5278388556b0005ef0279bc36266b3ada98e630955a075bf"and w["installedFixtureSha256"]=="7bb4c3d77c4fdb570356d1e544d5cb1c9187562d97ac3514fccde8208af0270a","exact four supplemental actual source/installed raw and canonical proof")
    return a,b,bb[0].encode(),w
