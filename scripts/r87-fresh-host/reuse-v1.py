#!/usr/bin/env python3
"""Adopt only exact retained V1 producer bytes; never rebuild, repack or rerun SDK/Studio."""
from pathlib import Path,PurePosixPath
import argparse,ast,hashlib,io,json,os,re,subprocess,tarfile,sys
import strict
R=Path.cwd().resolve();E=R/"dist/r87-combined-fresh-web";P=R/"packages/tria-web"
HERE=R/"scripts/r87-fresh-host";PIN=HERE/"prior-web-v1.json"
V1="85d7cbb6821404794a3f620432152b51565bde78";V1TREE="8246c81a500fe2e724f0a57baf31c35c9db0ffcf"
N="b47e94abbf371909fa4b31fbca0af4d77284ee20";NT="e139be0191c3f5f675a4f04228cb0d5d604c436a"
PREFIX="dist/r87-combined-fresh-web/";WP="packages/tria-web/wasm/"
H=strict.H;M=strict.M;load=strict.load;need=strict.need
def git(*a):return subprocess.check_output(["git",*a],cwd=R)
def direct(c,n):return git("show",c+":"+n)
def tree(c):return git("rev-parse",c+"^{tree}").decode().strip()
def parent(c):return re.findall(rb"(?m)^parent ([0-9a-f]{40})$",git("cat-file","commit",c))
def status():return git("diff","--name-only").decode().splitlines()
def readfiles(p):
    need(p.is_dir() and not p.is_symlink()and p.resolve()==p,"exact regular external original directory")
    a={}
    for f in sorted(p.rglob("*")):
        need(not f.is_symlink()and f.resolve()==f,"safe original path")
        if f.is_file():
            n=f.relative_to(p).as_posix();strict.safe(n);a[n]=f.read_bytes()
        else:need(f.is_dir(),"regular original member")
    need(len(a)==len(set(n.casefold()for n in a)),"unique original casefold names")
    return a
def rows(a):return {n:M(b)for n,b in a.items()}
def dump(p,d):
    need(not p.exists(),"never overwrite actual output "+str(p))
    p.write_text(json.dumps(d,sort_keys=True,indent=2)+"\n")
def lineage():
    head=git("rev-parse","HEAD").decode().strip()
    need(head!=V1 and os.environ["GITHUB_SHA"]==head and os.environ["GITHUB_JOB"]=="fresh-web" and int(os.environ["GITHUB_RUN_ID"])!=52336749458,"new genuine isolated V2 helper job")
    need(parent(head)==parent(V1)==[N.encode()]and tree(N)==NT and tree(V1)==V1TREE,"exact V1/V2 sibling normalized source")
    a=set(git("diff","--name-only","--no-renames",V1,head).decode().splitlines())
    want={".github/workflows/ci.yml","scripts/r87-corrected-root/helper-pins.sha256","scripts/r87-corrected-root/helper-paths.txt","scripts/r87-sdk-model-actions-corrected/run-web.py","scripts/r87-fresh-host/reuse-v1.py","scripts/r87-fresh-host/prior-web-v1.json","scripts/r87-fresh-host/strict-reuse-v2.py","scripts/r87-studio-v1-reuse/verify.py","scripts/r87-studio-v1-reuse/prior-pins.json"}
    need(a==want,"exact helper-only V2 delta "+str(sorted(a^want)))
    old=direct(V1,"scripts/r87-sdk-model-actions-corrected/run-web.py")
    new=direct(head,"scripts/r87-sdk-model-actions-corrected/run-web.py")
    x=[(b"        source=dict(witnesses=",b"        source_receipt=dict(witnesses="),(b'dump(out/"source.receipt.json",source)',b'dump(out/"source.receipt.json",source_receipt)'),(b"allEightCases=True,source=source,installed=",b"allEightCases=True,source=source_receipt,installed=")]
    inv=new
    for before,after in reversed(x):
        need(inv.count(after)==1,"exact singular rename consumer");inv=inv.replace(after,before,1)
    need(inv==old and M(old)==dict(bytes=9307,sha256="500b46f7f6d353257992445b8e37e89a39e97da41fe1a63b948e5b3bf39f8290")and M(new)==dict(bytes=9331,sha256="8a8c0cc07fab0d69da6323afbe6674a0e79fb45092d1f5965af05287d53884ad"),"literal inverse of all three helper-only source local alias edits")
    f=next(x for x in ast.parse(new).body if isinstance(x,ast.FunctionDef)and x.name=="main")
    need([(x.lineno,type(x.ctx).__name__)for x in ast.walk(f)if isinstance(x,ast.Name)and x.id=="source"]==[(12,"Load")],"no local shadow of imported source(r)")
    need((R/"scripts/r87-fresh-host/strict.py").read_bytes()==direct(head,"scripts/r87-fresh-host/strict.py")==direct(V1,"scripts/r87-fresh-host/strict.py"),"original V1 strict historical script unchanged")
    return dict(checkout=head,tree=tree(head),normalized=N,normalizedTree=NT,priorHelper=V1,priorHelperTree=V1TREE,onlyExactHelperDelta=sorted(a))
def verify_native(a,meta):
    need(len(a)==33 and rows(a)==meta["all33Members"],"all33 current native V1 raw")
    need(load(a["manifest.json"])["files"]==rows({n:b for n,b in a.items()if n!="manifest.json"}),"native exact raw manifest")
    need(load(a["summary.json"])==dict(classification="no_gap_observed",lane="native",failedGuards=[]),"prior native actual terminal scope")
    j=load(a["native-join.json"]);pin=load(a["source-pin.json"])
    need(M(a["native-join.json"])==meta["nativeJoin"] and j["allExact"] and j["actualPassed"]==8 and j["assetActualBoth"]and j["baseRetainedBoth"]and j["allOldNativeRawExact"]and j["oldControlExact"]and j["sourceRestored"]and j["assetOnly"],"prior actual four native profiles and prior raw")
    need(j["source"]==pin and pin["head"]==V1 and pin["tree"]==V1TREE and pin["chain"][0]==[N,NT],"exact native producer source lineage")
    for n,p in pin["files"].items():need(M(direct(V1,n))==M(direct(N,n))==M(direct("HEAD",n))==M((R/n).read_bytes())==p,"same exact native owner input "+n)
    origin=load(a["old-native-origin.json"]);need(j["oldOrigin"]==origin and origin["all46OldExact"] and origin["assetMissingBoth"]and origin["baseHealthyBoth"]and origin["assetHealthyBoth"]and origin["oldProjectionRestored"],"exact historical old native actual retained")
    def guard(path):
        d={"__name__":"r87_native_reuse_guard"};exec(compile((R/path).read_bytes(),str(R/path),"exec"),d);return d
    g=guard("scripts/verify-r87-model-actions.py");b=guard("scripts/verify-r86-closest-surface.py")
    results={}
    for feat in ("assets","base"):
        for profile in ("debug","release"):
            n=feat+"-"+profile
            need(a[n+".exit"]==b"0\n","actual prior native exit")
            v=(g if feat=="assets" else b)["native_host"](a[n+".stdout"],a[n+".stderr"],0,"green"if feat=="assets"else"red")
            v["exitSha256"]=H(a[n+".exit"])
            need(v==load(a[n+".receipt.json"]) and v["passed"]==(3 if feat=="assets"else 1),"exact native raw four profile replay "+n)
            results[n]=v
    need(results==j["actualFourProfiles"] and sum(v["passed"]for v in results.values())==8,"exact prior all8 native tests")
    for n in ("cargo","rustc"):need(a[n+".exit"]==b"0\n"and not a[n+".stderr"],"prior pinned compiler versions")
    return dict(priorNativeActualSuccess=True,actualPassed=8,all33MembersExact=True,allFourProfilesExact=True,actualNativeReceipt=meta["independentReceipt"],nativeJoin=meta["nativeJoin"],producer={k:meta[k]for k in ("run","job","artifact","conclusion","archive","decodedCompleteLog")},newNativeTestExecuted=False)
def original(a,meta,snap):
    need(len(a)==61 and rows(a)==meta["all61Members"],"all61 exact actual V1 original Web files")
    q=lambda n:a[PREFIX+n]
    need(load(q("model-actions/summary.json"))==meta["rawFailure"]==dict(classification="inconclusive",lane="web",type="UnboundLocalError",error="cannot access local variable 'source' where it is not associated with a value"),"exact preserved V1 Python failure")
    need(load(q("model-actions/manifest.json"))["files"]=={"summary.json":M(q("model-actions/summary.json"))} and {n for n in a if n.startswith(PREFIX+"model-actions/")}=={PREFIX+"model-actions/summary.json",PREFIX+"model-actions/manifest.json"} and PREFIX+"strict-receipt.json" not in a,"original V1 partial owner only and no global strict receipt")
    gates=("build","verify","tsc","sdk","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","standalone-fmt","standalone-clippy","studio-fmt","studio-clippy","studio-wasm-clippy")
    for n in gates:need(q(n+".exit")==q(n+"-tee.exit")==b"0\n","exact already actual successful producer/strict gate "+n)
    generation={n:b for n,b in a.items()if n.startswith(WP)}
    need(len(generation)==10 and rows(generation)==meta["generated"],"all10 exact V1 generated")
    bind=load(generation[WP+"BUILD_BINDING.json"])
    need(bind["inputs"]==snap and len(bind["outputs"])==11 and len(snap["files"])==353 and snap["sha256"]==meta["inputSha256"] and bind["mode"]=="fresh_build","exact already fresh source binding and current unchanged inputs")
    need(all(H(generation[n] if n in generation else direct(N,n))==h for n,h in bind["outputs"].items()),"all11 exact bound outputs")
    need(generation[WP+"SOURCES.sha256"]=="".join(f"{h}  {n}\n"for n,h in sorted({**snap["files"],**bind["outputs"]}.items())).encode(),"complete exact364 binding stamp")
    need(q("changed.txt").decode().splitlines()==meta["changedGenerated"] and len(meta["changedGenerated"])==7,"exact V1 seven generated changes")
    package=q("npm/tria-rs-web-1.0.0.tgz");report=load(q("npm/web-package-report.json"));em=load(q("sdk-emission.json"))
    need(M(package)==meta["archivePackage"]and M(q("npm/web-package-report.json"))==meta["report"]and M(q("sdk-emission.json"))==meta["emission"],"exact canonical tar/report/emission prior actual")
    packed={}
    with tarfile.open(fileobj=io.BytesIO(package),mode="r:gz")as t:
        for m in t:
            strict.safe(m.name);need(m.isfile() and m.name.startswith("package/"),"regular canonical tar")
            n=m.name.removeprefix("package/");need(n.casefold()not in {x.casefold()for x in packed},"unique canonical tar names")
            b=t.extractfile(m).read();need(len(b)==m.size,"exact tar size");packed[n]=b
    need(len(packed)==70 and rows(packed)==meta["all70PackageMembers"]and report["files"]==[dict(path=n,**M(b))for n,b in sorted(packed.items())],"all70 exact canonical tar actual")
    need(all(b==(generation["packages/tria-web/"+n] if "packages/tria-web/"+n in generation else direct(N,"packages/tria-web/"+n))for n,b in packed.items()if not n.startswith("dist/")),"all40 exact tracked source/actual generated package members")
    emission={n:b for n,b in packed.items()if n.startswith("dist/")}
    need(len(emission)==30 and rows(emission)==meta["emissionMembers"]and em["compiler"]=="Version 6.0.2"and len(em["sourceHashes"])==10 and len(em["outputHashes"])==30 and all(H(packed[n])==h for n,h in {**em["sourceHashes"],**em["outputHashes"]}.items()),"exact actual historical emitted30 archive bytes")
    need(meta["wholeConclusion"]=="failure"and meta["webBuildOutcome"]==meta["sourceSdkOutcome"]==meta["canonicalPackOutcome"]==meta["studioScopeOutcome"]=="success"and meta["modelActionsOutcome"]==meta["globalStrictOutcome"]=="failure","honest preserved whole V1 failure with verified producer scope success")
    return generation,emission
def main():
    ap=argparse.ArgumentParser();ap.add_argument("mode",choices=["pre","post"]);ap.add_argument("--prior-web",type=Path,required=True);ap.add_argument("--prior-native",type=Path,required=True);a=ap.parse_args()
    h=lineage();pin=load(PIN.read_bytes())
    need(pin["schema"]=="tria-r87-prior-web-v1-reuse-pin-v1","exact V1 history pin")
    m=pin["priorWeb"];n=pin["priorNative"]
    need(m["helper"]==V1 and m["helperTree"]==V1TREE and m["normalized"]==N and m["normalizedTree"]==NT and m["run"]==52336749458 and m["job"]==161869410383 and m["artifact"]==18069045238,"exact prior V1 actual provider identity")
    need(m["archive"]==dict(bytes=6336243,sha256="a32ce6734997a8e09d7cc4648595cd828f206bb1f0d05da6f7fa296a4dcebfbf")and m["decodedCompleteLog"]==dict(bytes=2224447,sha256="6beea85c456dd6778f1266e1870d4c2ebdf19881c496eac196537ee4f5f59dc5")and m["independentProducerReceipt"]==dict(bytes=39216,sha256="8287650cdc65faacc02e1cd267c36b488478364f8c4e4925c2d2b2b774b480e4") and m["independentRawReplayReceipt"]==dict(bytes=170603,sha256="89cca3e0cf07fe09ef9a70ae95f7689e9aaa69c18cb382d22389d398b9a3016a"),"two exact independent historical actual receipts")
    need(n["run"]==52336749458 and n["job"]==161869410867 and n["artifact"]==18066708370 and n["conclusion"]=="success"and n["archive"]==dict(bytes=23610,sha256="8415dd7ac402fcf988597249b734dfc187f52d0328c91d676f1d465102f98cf2")and n["independentReceipt"]==dict(bytes=79739,sha256="8c9ae916da85977910dfd27a072412bcbdd631619501c8a9c34a94a1c34e527e"),"exact prior actual native provider and independent peer")
    # Original immutable V1 strict source validation, not the actual post producer.
    _,_,_,snap=strict.source(a.mode=="pre")
    need(all(H(direct(V1,k))==H(direct(N,k))==H(direct("HEAD",k))==v for k,v in snap["files"].items()),"all353 V1/normalized/current input bytes")
    studio=load((E/"studio-reused-v1.json").read_bytes());need(studio["schema"]=="tria-r87-studio-reused-v1"and studio["allExact"]and studio["priorWholeProviderFailureRetained"]and studio["priorStudioScopeActualSuccess"]and studio["all431PriorMembersExact"]and studio["rawFiles"]==402 and studio["oldAll172SamePathLiteral"]and studio["newOnly230ExactInventory"] and not studio["newStudioCompileExecuted"]and not studio["newStudioObservationExecuted"]and not studio["newNativeOracleExecuted"],"separate exact previous Studio scope reuse")
    so=studio["priorOrigin"];sm=pin["priorStudio"]
    need((so["run"],so["job"],so["artifact"],so["original"],so["independentActualReceipt"])==(sm["run"],sm["job"],sm["artifact"],sm["archive"],sm["independentReceipt"]) and so["wholeProviderConclusion"]=="failure" and so["actualStudioHardJoin"] and studio["studioInputs"]==dict(count=sm["inputCount"],sha256=sm["inputSha256"]),"exact current reuse of independently admitted prior Studio provider scope")
    web=readfiles(a.prior_web.resolve());native=readfiles(a.prior_native.resolve())
    nat=verify_native(native,n);gen,em=original(web,m,snap)
    expected={k.removeprefix(PREFIX):v for k,v in web.items()if k.startswith(PREFIX)and not k.startswith(PREFIX+"model-actions/")}
    expected.update({"prior-web-v1-failure/"+k.removeprefix(PREFIX+"model-actions/"):v for k,v in web.items()if k.startswith(PREFIX+"model-actions/")})
    receipt=dict(schema="tria-r87-web-v1-reused-v2",allExact=True,source=h,originalArchive=m["archive"],actualPriorProducer={k:m[k]for k in("run","job","artifact","helper","helperTree","wholeConclusion","webBuildOutcome","sourceSdkOutcome","canonicalPackOutcome","modelActionsOutcome","globalStrictOutcome","studioScopeOutcome","decodedCompleteLog","independentProducerReceipt","independentRawReplayReceipt")},
        actualV1WholeFailureRetained=True,oldV1PartialOwnerFailure= m["rawFailure"],all61PriorMembersExact=True,all353InputBytesIdentical=True,inputCount=353,inputSha256=snap["sha256"],outputCount=11,allTenGeneratedExact=True,allThirtyArchivedEmissionExact=True,all70CanonicalPackageExact=True,archivedProducerEvidence=rows(expected),allGenerated=rows(gen),emissionMembers=rows(em),canonicalArchive=m["archivePackage"],canonicalReport=m["report"],canonicalEmission=m["emission"],priorNativeReuse=nat,studioReuse=M((E/"studio-reused-v1.json").read_bytes()),newWebBuildExecuted=False,newTypeScriptEmissionExecuted=False,newCanonicalPackExecuted=False,newSdkRuntimeExecuted=False,newStudioBuildExecuted=False,newStudioBrowserExecuted=False,newNativeTestExecuted=False,onlyMissingTwoFocusedSourceStrictPlanned=True)
    if a.mode=="pre":
        need(E.is_dir()and set(x.name for x in E.iterdir())=={"studio-reused-v1.json"} and not (P/"dist").exists(),"new recovery output with only verified Studio receipt")
        for rel,b in expected.items():
            p=E/rel;need(not p.exists(),"no overwritten prior evidence");p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        for rel,b in gen.items():
            p=R/rel;need(p.is_file()and not p.is_symlink()and p.read_bytes()==direct(N,rel),"only replace exact prior generated tracked byte")
            p.write_bytes(b)
        for rel,b in em.items():
            p=P/rel;need(not p.exists(),"no new TS emission or preexisting dst");p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        dump(E/"web-reused-v1.json",receipt)
    else:
        need(load((E/"web-reused-v1.json").read_bytes())==receipt,"immutable pre proof replay from actual V1 originals")
    need(set(status())==set(m["changedGenerated"])and not git("ls-files","--others","--exclude-standard"),"only seven actual V1 tracked generated modifications")
    need(all((E/k).read_bytes()==v for k,v in expected.items())and all((R/k).read_bytes()==v for k,v in gen.items())and readfiles(P/"dist")=={k.removeprefix("dist/"):b for k,b in em.items()},"all original current exact copied producer evidence and emitted members")
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":main()
