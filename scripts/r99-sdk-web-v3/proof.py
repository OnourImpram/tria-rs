#!/usr/bin/env python3
"""R99 Web V3 SDK: carry genuine V2 tests, run only two missing source strict modes."""
import argparse,io,runpy,sys,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"scripts"))
sys.path.insert(0,str(ROOT/"scripts/r99-sdk-hierarchy-corrected"))
from common import *
V2="d6205a077d1d6d554e95f022eb1c94cebb3f0fea"
V2T="2d46839422a85daba25809d6090639ae76651d60"
E="7d5ea823dae4e9b13504e534f7d733b9bc513a86"
ET="9a46840a755479ec376ce44d00d0ef32a0ea6b10"
D="scripts/r99-sdk-web-v3"
RA="scripts/r99-corrected-web-v3-root"
COMMON="scripts/r99-fresh-web-v3-host"
T="r99-hierarchy-snapshot.types.ts"
F="r99-hierarchy-snapshot.test.mjs"
SUP="r99-hierarchy-translation-consistency.test.mjs"
PIN=dict(bytes=7663,sha256="bb3d12324ac78f22e4137cb14fd7c17199c5fb582a72a95a59936f85e5031415")
ROOTPINS={"verify.sh":dict(bytes=5423,sha256="4f7795a36b4dcf0adef8f3e0043a6b836e48416dbc1250bc0d0ff37d3dc7f46c"),"v2-actual-ledger.json":dict(bytes=1860,sha256="292d2a23663b32efff057fd34e2391988679de7e151de4247866d4ddfcad32d3")}
RAW_PIN=dict(bytes=15675,sha256="00cb400c1b6980f32612be70cbc38a62d3bdeef5047daf888b81977620e6f0f7")
def source(r):
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(parents(r,head)==[V2] and parents(r,V2)==[E] and
         git(r,"rev-parse",V2+"^{tree}",E+"^{tree}").decode().splitlines()==[V2T,ET],
         "exact sole original V2 helper parent and effective source")
    prior=r/D/"prior-v2-sdk.json";p=rd(prior)
    need(M(prior.read_bytes())==PIN and p["allExact"] and (p["run"],p["job"],p["artifact"],p["helper"],p["tree"],p["effective"])==(52737205249,163221177479,18235716898,V2,V2T,E) and p["v2NpmProcessExit"]==1 and p["v2SourceProcessExit"]==0 and p["v2OriginalStandardReportAbsent"],"exact independently audited actual V2 historical partial")
    need(all(M((r/RA/n).read_bytes())==v for n,v in ROOTPINS.items()) and M((r/COMMON/"prior-v2-pins.json").read_bytes())==RAW_PIN,"exact V3 root and original independent raw map")
    ledger=rd(r/RA/"v2-actual-ledger.json");origin=ledger["original"]
    need(origin==dict(run=p["run"],job=p["job"],artifact=dict(id=p["artifact"],**p["archive"]),log=p["providerLog"],helper=V2,tree=V2T,conclusion="failure") and ledger["independent"]["sdk"]==p["fullIndependentReceipt"] and ledger["source"]==dict(tests=983,passed=983) and ledger["installed"]==dict(tapBlocks=81,tests=615,passed=615,overallConsumerExit=1) and ledger["missingTailActualCommands"]==14 and ledger["missingFocusedSourceTypeCommands"]==4 and ledger["originalReportPresent"] is False,"exact root admission of completed original V2 partial scopes")
    v=rd(r/"scripts/r99-sdk-web-v2/source-pins.json")
    need(v["bound"] and v["chain"][0]==[E,ET] and len(v["retainedCurrent"])==714 and v["chain"][1][0]=="916587ac3300eec4c49d3545fce81a18abf43c7e","all original V2 source exact promises")
    for n,x in v["retainedCurrent"].items():
        b=(r/n).read_bytes();need(M(b)==x and b==direct(r,E,n)==direct(r,V2,n)==direct(r,head,n),"exact effective/current source "+n)
    for n,x in {**v["literalV1HelperFiles"],**v["rootEvidence"]}.items():
        b=(r/n).read_bytes();need(M(b)==x and b==direct(r,V2,n)==direct(r,head,n),"literal historical helper evidence")
    m=r/"scripts/r99-corrected-web-v2-root/helper-pins.sha256";need(m.read_bytes()==direct(r,V2,m.relative_to(r).as_posix()),"literal complete original V2 helper manifest")
    rows=m.read_text().splitlines();need(len(rows)==39,"39 historic helper pins")
    for l in rows:
        h,n=l.split("  ",1);need(H((r/n).read_bytes())==h==H(direct(r,V2,n)) and (r/n).read_bytes()==direct(r,head,n),"literal archived V2 helper "+n)
    for n,x in p["generated"].items():need(M((r/n).read_bytes())==x,"exact adopted actual generated "+n)
    need(len(p["generated"])==10 and set(git(r,"diff","--name-only","HEAD").decode().splitlines())==set(p["generated"]) and not git(r,"ls-files","--others","--exclude-standard"),"only adopted ten generated tracked mutations")
    h=historical(r);need(h["independent"]==dict(bytes=62193,sha256="28cbc94a047e2a135447d29a88a28b2b35383f87075fd2fef7ca3c4f34c50a2c") and h["compact"]["allOldJobsSucceeded"] and h["compact"]["sharedNodeWholeSuccess"],"exact prior genuine independently admitted old SDK; no raw download or runtime repeated")
    sp=dict(head=head,tree=tree,parent=V2,parentTree=V2T,effective=E,effectiveTree=ET,originalV2Prior=PIN,originalV2Root=ROOTPINS,originalV2RawMap=RAW_PIN,retainedEffective=v["retainedCurrent"],generated=p["generated"],oldActual=h["independent"],historicalOldRawNotReread=True)
    return p,h,sp
def bins(r,s,p):
    old=s/"original-v2-shared";prefix="dist/r99-combined-fresh-web-v2/"
    raw=rd(r/COMMON/"prior-v2-pins.json")
    fm={prefix+n:M(b)for n,b in files(old).items()}
    fm.update({n:M((r/n).read_bytes())for n in p["generated"]})
    need(len(fm)==73 and fm==raw["archiveMembers"] and H(C(fm))==p["maps"]["archiveMembers"]["sha256"],"all73 genuine V2 archived expanded rows and adopted generated exact")
    man=rd(old/"artifact-manifest.json");need(M((old/"artifact-manifest.json").read_bytes())==p["manifest"] and man["files"]=={n:x for n,x in fm.items()if n!=prefix+"artifact-manifest.json"} and man["helper"]==V2 and man["tree"]==V2T,"original V2 manifest literal")
    for n,b in (("sdk.exit",b"0\n"),("sdk-tee.exit",b"0\n"),("npm-consumer.exit",b"1\n"),("npm-consumer-tee.exit",b"0\n"),("tsc.exit",b"0\n"),("tsc-tee.exit",b"0\n"),("verify-only.exit",b"0\n"),("verify-only-tee.exit",b"0\n")):
        need((old/n).read_bytes()==b,"original actual V2 exact process and tee outcomes "+n)
    need(not (old/"npm/web-package-report.json").exists() and not (s/"npm/web-package-report.json").exists(),"original failed standard report absent, no fabricated current standard report")
    ar=old/"npm/tria-rs-web-1.0.0.tgz";ee=rd(old/"sdk-emission.json")
    need(M(ar.read_bytes())==p["canonicalArchive"] and M((old/"sdk-emission.json").read_bytes())==p["sdkEmission"],"exact original actual V2 archive and TSC emissions")
    packed={}
    with tarfile.open(ar,"r:gz")as z:
        for x in z:
            n=x.name.removeprefix("package/")
            need(x.isfile()and x.name.startswith("package/")and n.casefold()not in {k.casefold()for k in packed}and all(k not in ("",".","..")for k in n.split("/"))and chr(92)not in n,"regular safe distinct canonical file")
            b=z.extractfile(x).read();need(len(b)==x.size,"exact regular member size");packed[n]=M(b)
            if not n.startswith("dist/"):need(b==(r/"packages/tria-web"/n).read_bytes(),"exact source or adopted module "+n)
    need(len(packed)==70 and H(C(packed))==p["packageMapSha256"] and len(ee["sourceHashes"])==10 and len(ee["outputHashes"])==30 and all(packed[n]["sha256"]==v for n,v in {**ee["sourceHashes"],**ee["outputHashes"]}.items()),"literal all70 canonical members and original 10/30 TS")
    a=rd(s/"archived-witnesses.json");rep=rd(s/"supplemental-package-report.json");join=rd(s/"common-join.json")
    need(a["allExact"] and a["originalV2WholeFailureRetained"] and a["originalStandardReportAbsent"] and a["sourceNamedSha256"]==p["sourceNamedSha256"] and a["originalSource"]==p["source"] and a["originalNpm"]==p["npm"] and a["packageArchive"]==p["canonicalArchive"] and a["packageFiles"]==packed and a["transportProjection"]["inverseExact"] and a["transportProjection"]["originalLog"]==p["npm"] and a["transportProjection"]["projectedLog"]==p["transportProjection"]["projectedLog"],"exact one original completed V2 scoped archived source, installed and package")
    for key,f in (("installedTap","installedTap"),("retainedRawGroups","oldRawGroups"),("strictTypes","strictTypeFixtures")):
        need(len(a[key])==p["maps"][f]["count"] and H(C(a[key]))==p["maps"][f]["sha256"],"exact independently audited actual "+key)
    ws=a["witnesses"];need(len(ws)==81 and a["originalActualSourceTests"]==983 and a["originalActualInstalledTests"]==615 and a["originalActualInstalledBlocks"]==81 and a["originalActualStrictBothModes"] and a["replayedArchivedWitnesses"]==81 and a["noNewRuntime"] and a["priorV2Artifact"]==dict(id=p["artifact"],**p["archive"]) and H(C({k:H(C(v)) for k,v in ws.items()}))==p["maps"]["executedWitnessDigests"]["sha256"],"exact original 81 executed actual witness pure replays")
    wr={k:v for k,v in rep.items()if k.endswith("Witness")}
    need(set(wr)==set(ws)|{"firstCpuWitness","ribbonWitness"} and all(wr[k]==v for k,v in ws.items()) and len(wr)==83 and "evidenceProvenance" in rep,"distinct supplemental report joins pure executed witnesses plus two missing actual tail witnesses")
    need(rep["archiveSha256"]==p["canonicalArchive"]["sha256"] and rep["archiveBytes"]==p["canonicalArchive"]["bytes"] and rep["name"]=="@tria-rs/web" and {v["path"]:dict(bytes=v["bytes"],sha256=v["sha256"])for v in rep["files"]}==packed and len(rep["files"])==70,"exact supplemental report canonical member provenance")
    need(join["allExact"] and join["source"]==E and join["tree"]==ET and join["originalV2WholeFailureRetained"] and join["originalV2StandardReportAbsent"] and join["sourceTests"]==983 and join["installedTests"]==615 and join["installedTapBlocks"]==81 and join["installedTypeFixtures"]==70 and join["archivedWitnesses"]==81 and join["supplementalWitnesses"]==83 and join["canonicalMembers"]==70 and join["actualTailCommands"]==14 and join["oneOfflineCanonicalInstall"] and not any(join[k]for k in ("newPack","newSourceRuntime","newTypeScriptEmission","newWasmBuild","newInstalledRuntime")),"current common actual missing-tail and original completed scopes distinct")
    need(join["originalArchive"]==dict(id=p["artifact"],**p["archive"]) and join["canonicalArchive"]==p["canonicalArchive"] and join["archivedWitnessReceipt"]==M((s/"archived-witnesses.json").read_bytes()) and join["supplementalReport"]==M((s/"supplemental-package-report.json").read_bytes()) and join["adoption"]==M((s/"adoption.json").read_bytes()) and join["helper"]==git(r,"rev-parse","HEAD").decode().strip()and join["helperTree"]==git(r,"rev-parse","HEAD^{tree}").decode().strip(),"common producer exact one archive, current tail and archived receipt binding")
    return old,packed,a,rep,join
def rows(r,s,p,h):
    old,packed,a,rep,join=bins(r,s,p)
    sdk=(old/"sdk.log").read_text();npm=(old/"npm-consumer.log").read_text()
    need(M(sdk.encode())==p["source"] and M(npm.encode())==p["npm"],"exact original V2 source and installed raw logs; original consumer still exit1")
    g=guard(r);prefix=g["MARK"];texts=[l.removeprefix(prefix)for l in sdk.splitlines()if l.startswith(prefix)]
    w=a["witnesses"]["hierarchySnapshotWitness"];sw=a["witnesses"]["hierarchyTranslationConsistencyWitness"]
    controls=[g["L"](t)for t in texts if g["L"](t)["case"]=="control"]
    oldrows=[]
    for c in controls:
        oldrows.append(c)
        for n in ("owned","denials","transport"):oldrows.append(dict(entry=c["entry"],goldDigest=g["gd"](c["gold"]),case=n+"-absent",types=["undefined","undefined"],unchanged=True,errorClass="TypeError",rawErrorClass="TypeError"))
    need(H(C(controls))==h["compact"]["actualOldWebTwoControlsSha256"]==w["oldControlsSha256"] and H(C(oldrows))==h["compact"]["actualOldWebEightMarkerRowsSha256"]==w["oldMarkerRowsSha256"],"old raw identities from independently admitted old digest only, not reread or new execution")
    prior=dict(classification="confirmed_guarded_red",tests=8,positive=2,guardedRed=6,controls=controls,witnesses=oldrows)
    src=g["node_spec"](sdk.encode(),0,prior)
    blocks=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",npm)
    bs=[b for b in blocks if "# "+prefix in b];sp=[b for b in blocks if "# R99_HIERARCHY_TRANSLATION "in b]
    need(len(blocks)==81 and len(bs)==len(sp)==1 and bs[0]==blocks[-3] and sp[0]==blocks[-2],"exact actual SDK two archived TAP blocks (not branch transport)")
    ins=g["node"](bs[0].encode(),0,"green",prior)
    it=[l.removeprefix("# "+prefix)for l in bs[0].splitlines()if l.startswith("# "+prefix)]
    q=runpy.run_path(str(r/"scripts/npm_consumer.py"),run_name="pure_actual_v2_hierarchy_guard")
    ao=q["hierarchy_snapshot_observation"](sdk,"spec");bo=q["hierarchy_snapshot_observation"](bs[0],"tap")
    need(src["witnesses"]==ins["witnesses"]==w["markers"] and src["positive"]==ins["positive"]==8 and it==texts and len(texts)==8 and ao==bo and all(w[k]==v for k,v in ao.items()) and H(C(w["markers"]))==p["hierarchyMarkerRowsSha256"] and H("\n".join(texts).encode())==p["hierarchyRawSha256"],"all eight exact genuinely observed V2 source and installed raw, no new runtime")
    sf=r/"scripts/r99-sdk-web-v2/supplemental-witness.py.txt";need(M(sf.read_bytes())==dict(bytes=3282,sha256="1403d1096b76fe49a99a1d3e2cd53b2d32d4dea1c136348ff06ae0eaa00b13c9"),"literal frozen supplemental guard")
    ns=dict(hashlib=hashlib,json=json,re=re);exec(compile(sf.read_bytes(),str(sf),"exec"),ns)
    sr=ns["hierarchy_translation_consistency_observation"](sdk,"spec");ir=ns["hierarchy_translation_consistency_observation"](sp[0],"tap")
    need(sr==ir and all(sw[k]==v for k,v in sr.items())and sr["rawMarkerSha256"]==p["supplementalRawSha256"] and sr["markerRowsSha256"]==p["supplementalMarkerRowsSha256"] and len(sr["markers"])==4,"all four actual represented translation source/installed archived raw exact")
    # Preserve original V1 six rows and exact failed run, no new old proof execution.
    v1old=old/"original-v1-shared";v1map=rd(r/"scripts/r99-fresh-web-v2-host/original-v1.json")
    vsrc=(v1old/"sdk.log").read_text();vnpm=(v1old/"npm-consumer.log").read_text();vb=re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",vnpm)
    aa=[l.removeprefix(prefix)for l in vsrc.splitlines()if l.startswith(prefix)]
    bb=[l.removeprefix("# "+prefix)for l in vb[-1].splitlines()if l.startswith("# "+prefix)]
    need(len(vb)==79 and "# fail 2\n"in vb[-1] and "# pass 6\n"in vb[-1] and (v1old/"sdk.exit").read_bytes()==(v1old/"npm-consumer.exit").read_bytes()==b"1\n"and len(aa)==len(bb)==6 and aa==bb==[t for t in texts if g["L"](t)["case"]!="transport"] and H("\n".join(aa).encode())==p["oldV1SixRowsSha256"] and vsrc.count("Missing expected exception (Error).")==vb[-1].count("Missing expected exception (Error).")==2,"exact original V1 six same rows, two actual failed source and installed")
    prior6=dict(allExact=True,originalWholeWebV1FailureRetained=True,originalSixRowsRetainedExact=True,originalRawMarkerSha256=p["oldV1SixRowsSha256"],originalSource=M(vsrc.encode()),originalNpm=M(vnpm.encode()),originalArchive=v1map["archive"],originalLog=v1map["log"])
    pkg=r/"packages/tria-web";tt=H((pkg/"test"/T).read_bytes());need(tt=="b9a63137449c846b676f6d59d49c225abcad4410b6d0d5bdbed4eb3ccb9b1007"and w["types"]==a["strictTypes"][T]==dict(fixtureSha256=tt,resolutions=["Bundler","NodeNext"]),"exact V2 actual installed both strict modes carried, no new installed strict")
    need(w["sourceFixtureSha256"]==H((pkg/"test"/F).read_bytes())=="174c8af72cc4a23fff12aaee2ef86fd9325306b40e0dde5840b4c90472e1646a" and w["installedFixtureSha256"]=="34b3f86d07ac642981852f677e8c87fe4c0fb80bdb26c75632b944ebf396addf" and sw["sourceFixtureSha256"]==H((pkg/"test"/SUP).read_bytes())=="5412721d062684de5278388556b0005ef0279bc36266b3ada98e630955a075bf" and sw["installedFixtureSha256"]=="7bb4c3d77c4fdb570356d1e544d5cb1c9187562d97ac3514fccde8208af0270a" and w["literalReplacements"]==sw["literalReplacements"]==6 and w["inverseExact"] and sw["inverseExact"],"same exact archived actual source and six-route installed fixtures")
    producer={k:M(v.read_bytes())for k,v in {"originalSourceSdkLog":old/"sdk.log","originalSourceSdkExit":old/"sdk.exit","originalInstalledNpmLog":old/"npm-consumer.log","originalInstalledNpmExit":old/"npm-consumer.exit","canonicalArchive":old/"npm/tria-rs-web-1.0.0.tgz","sdkEmission":old/"sdk-emission.json","supplementalReport":s/"supplemental-package-report.json","archivedWitnessReceipt":s/"archived-witnesses.json","commonJoin":s/"common-join.json","sharedAdoption":s/"adoption.json"}.items()}
    saved={"source.receipt.json":receipt_bytes(src),"installed.receipt.json":receipt_bytes(ins),"installed-canonical.stdout":bs[0].encode(),"supplemental-source.receipt.json":receipt_bytes(sr),"supplemental-installed.receipt.json":receipt_bytes(ir),"supplemental-installed.stdout":sp[0].encode(),"original-v1-six-join.json":receipt_bytes(prior6)}
    result=dict(allExact=True,sourceTests=8,installedTests=8,supplementalSourceTests=4,supplementalInstalledTests=4,packageMembers=70,sourceAndInstalledAllEightExact=True,allFourSupplementalExact=True,oldScopedActualSuccess=True,oldSharedNodeWholeSuccess=True,allFourOldStrictMissingOnly=True,priorOldDigestCarryOnly=True,originalV1WholeFailureRetained=True,originalV2WholeFailureRetained=True,originalV2StandardReportAbsent=True,sourceActualRunV2=True,installedActualRunV2=True,originalV2InstalledBothStrictModesCarriedExact=True,noNewInstalledStrictRuntime=True,noNewFocusedSourceRuntime=True,noNewOwnerBuild=True,noNewOwnerPack=True,noNewOwnerCompilerInstall=True,source=src,installed=ins,supplementalSource=sr,supplementalInstalled=ir,originalV1SixRows=prior6,currentCanonicalWitness=w,supplementalCanonicalWitness=sw,installedStrict=w["types"],**producer)
    return saved,result
def cfg(r,mode):
    pkg=r/"packages/tria-web";return dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module="ESNext"if mode=="Bundler"else"NodeNext",moduleResolution=mode,target="ES2022",lib=["ES2022","DOM"],types=[],paths={"@tria-rs/web":[str(pkg/"src/index.ts")],"@tria-rs/web/gpu":[str(pkg/"src/gpu.ts")]}),files=[str(pkg/"test"/T)])
def types(r,o,work,run):
    g=guard(r);compiler=r/"packages/tria-web/node_modules/typescript/bin/tsc";ms={}
    for mode in ("Bundler","NodeNext"):
        n="source-type-"+mode;c=cfg(r,mode);argv=["node",str(compiler),"--project",str(work/(n+".json")),"--pretty","false"]
        if run:
            dump(work/(n+".json"),c);dump(o/(n+".json"),c)
            b,e,rc=capture(o,n,argv,work);need(not e and rc==0,"actual missing focused source strict succeeded");v=g["types"](b,rc,"green");dump(o/(n+".receipt.json"),v)
        else:
            f=files(o);need(load(f[n+".json"])==c and load(f[n+".command.json"])==dict(argv=argv,cwd=str(work),exit=0) and not f[n+".stderr"] and f[n+".exit"]==b"0\n","exact actual source command/config/exit")
            v=g["types"](f[n+".stdout"],0,"green");need(v==load(f[n+".receipt.json"]),"exact actual focused source result")
        ms[mode]=v
    return ms
def observe(r,s,o,work):
    need(not o.exists()and o.parent==s and not work.exists()and not work.is_relative_to(r),"new isolated owner and work")
    o.mkdir(parents=True);rc=1
    try:
        p,h,sp=source(r);dump(o/"source-pin.json",sp)
        saved,j=rows(r,s,p,h)
        for n,b in saved.items():(o/n).write_bytes(b)
        work.mkdir(parents=True);ms=types(r,o,work,True)
        need(source(r)[2]==sp,"exact source after only two new actual noEmit commands");dump(o/"source-after.json",sp)
        j.update(sourceStrictModes=ms,allFourCurrentStrictPassed=True)
        dump(o/"hierarchy-snapshot-join.json",j);summary(o,"web-v3");rc=0
    except Exception as e:summary(o,"web-v3",e)
    finally:finalize(o,"web-v3")
    print((o/"summary.json").read_text(),end="");return rc
def hard(r,s,o,work):
    p,h,sp=source(r);f=files(o);saved,j=rows(r,s,p,h);ms=types(r,o,work,False)
    j.update(sourceStrictModes=ms,allFourCurrentStrictPassed=True)
    for n,b in saved.items():need(f[n]==b,"reparse literal archived actual "+n)
    want=set(saved)|{"source-pin.json","source-after.json","hierarchy-snapshot-join.json","summary.json","manifest.json"}|{f"source-type-{mode}{sfx}"for mode in ("Bundler","NodeNext")for sfx in (".json",".command.json",".stdout",".stderr",".exit",".receipt.json")}
    need(set(f)==want and len(f)==24 and load(f["summary.json"])==dict(classification="no_gap_observed",lane="web-v3",failedGuards=[])and load(f["source-pin.json"])==load(f["source-after.json"])==sp and load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and load(f["hierarchy-snapshot-join.json"])==j,"literal SDK V3 raw archive hard join")
    return dict(allExact=True,rawMembers=len(f),manifest=M(f["manifest.json"]),join=M(f["hierarchy-snapshot-join.json"]))
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("observe","hard"))
    for n in ("repo","suite","out","work"):a.add_argument("--"+n,type=Path,required=True)
    a=a.parse_args();r=a.repo.resolve();s=a.suite.resolve();o=a.out.resolve();w=a.work.resolve()
    if a.mode=="observe":sys.exit(observe(r,s,o,w))
    print(json.dumps(hard(r,s,o,w),sort_keys=True))
if __name__=="__main__":main()
