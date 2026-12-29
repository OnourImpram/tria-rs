#!/usr/bin/env python3
"""R91 V2 pure replay of the exact actual V1 shared Web producer; no build, npm, tsc, browser, Rust, or runtime."""
import argparse,hashlib,io,json,os,re,subprocess,tarfile
from pathlib import Path,PurePosixPath
ROOT=Path.cwd().resolve();E=ROOT/"dist/r91-combined-fresh-web";PKG=ROOT/"packages/tria-web";H=ROOT/"scripts/r91-fresh-host"
V1="a08378e2006dfbb3b147e4ddc645007933033d90";VT="363d32f0a10709af367ae8f54f0d2458b703f845"
NORM="0fcb0f198f3a6fd2eff02341a44e7ed19f1e5ebb";NT="7d0d16e693e654b9d43104a35dd1425d287dbabe"
PIN=dict(bytes=278312,sha256="dd0add58c5fec5390e9034ebae5b6c3987cc0fdc3049b50f86d6019605770c8a")
PLY_PIN=dict(bytes=179416,sha256="b88887cd4d7d0c6111961b901b94cd347a56abdb84eceaf6b8c81a46525ca2bc")
PLY_INDEPENDENT=dict(bytes=237447,sha256="10602c0219353f2b45fa71e8895ce716d320309fe08e2dd9745909c44549cfec")
ORIGIN=dict(run=52457578184,job=162278416217,artifact=18117663158,artifactName="r91-combined-fresh-web",archive=dict(bytes=6536402,sha256="9a58b7912f860f821c264328bd8a82547b3c0620014a6e52038d871e3443ba90"),log=dict(bytes=3030415,sha256="cd4935209f5b39e462fa22247373e74e1f7e8500236326a2ba555012f1a58381"),helper=V1,helperTree=VT,conclusion="failure")
C=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
D=lambda v:(json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
S=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=S(b))
def need(v,m):
    if not v:raise ValueError(m)
def unique(rows):
    d={}
    for k,v in rows:need(k not in d,"duplicate key "+k);d[k]=v
    return d
def L(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(*x):return subprocess.check_output(["git",*x],cwd=ROOT)
def direct(c,n):return git("show",c+":"+n)
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"unsafe member "+n)
def files(root):
    need(root.is_dir() and not root.is_symlink(),"prior expanded root")
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe member "+str(p))
        if p.is_file():
            k=p.relative_to(root).as_posix();safe(k);d[k]=p.read_bytes()
        else:need(p.is_dir(),"only regular files and directories")
    need(len(d)==len({n.casefold()for n in d}),"all unique original members")
    return d
def actual():
    raw=(H/"prior-r91-fresh-v1-independent.json").read_bytes()
    need(M(raw)==PIN,"exact independent scoped actual V1 receipt")
    q=L(raw)
    need(q["origin"]==ORIGIN and q["crc"]==len(q["members"])==99 and q["allExact"]and q["wholeProviderFailureRetained"]and q["wholeProviderSuccessNotClaimed"] and q["actualSdkScopedSuccess"]and q["actualSdkOwnerHardSuccess"]and q["allCurrentActualProducerRawExact"]and q["actualSource851"]and q["actualInstalled483"]and q["actualNewWebCompile"]and q["actualNewPack"]and q["actualPlyCanonicalRaw84"]and not q["actualGlobalStrictPostExecuted"]and not q["actualPlyOwnerHardSuccess"]and q["strict"]is None and q["strictReceipt"]is None,"original provider whole failure, actual producer/SDK successes and missing PLY/global actual hard retained")
    need(q["actualSdkOwnerHardJoin"]["rawMembers"]==34 and q["actualSdkOwnerHardJoin"]["allExact"] and q["actualSdkOwnerHardJoin"]["lane"]=="web","actual exact original SDK hard receipt")
    return q
def source():
    head,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(head!=V1 and git("show","-s","--format=%P",head).decode().strip()==NORM and git("show","-s","--format=%P",V1).decode().strip()==NORM,"new helper sibling of actual V1, sole same unchanged normalized")
    need(git("rev-parse",V1+"^{tree}").decode().strip()==VT and git("rev-parse",NORM+"^{tree}").decode().strip()==NT,"direct prior helper and same normalized tree")
    need(os.environ.get("GITHUB_SHA")==head and os.environ.get("GITHUB_JOB")=="fresh-web" and os.environ.get("GITHUB_RUN_ID","").isdigit()and int(os.environ["GITHUB_RUN_ID"])>52457578184 and os.environ.get("GITHUB_RUN_ATTEMPT","").isdigit()and int(os.environ["GITHUB_RUN_ATTEMPT"])>0,"exact hosted current pure lane identity")
    for n in ("strict.py","source-pins.json","prior-r90-scoped-pins.json","prior-r90-supplement.json","prior-r90-main-sdk-independent.json"):
        p="scripts/r91-fresh-host/"+n;need((ROOT/p).read_bytes()==direct(V1,p)==direct(head,p),"all original global V1 helper bytes literal "+n)
    for n in ("common.py","source-pins.json","run-web.py","verify-result.py","old-actual.json","official-old-raw.json"):
        p="scripts/r91-sdk-part-bindings-corrected/"+n;need((ROOT/p).read_bytes()==direct(V1,p)==direct(head,p),"all original SDK V1 helper bytes literal "+n)
    return dict(helper=head,helperTree=tree,normalized=NORM,normalizedTree=NT,run=int(os.environ["GITHUB_RUN_ID"]),attempt=int(os.environ["GITHUB_RUN_ATTEMPT"]),job="fresh-web")
def strict_code():
    v=(H/"strict.py").read_bytes();need(M(v)==dict(bytes=28850,sha256="d95535d380ea0d642a0763abbc4d6263e40b2b150e5325552f09547e398c9c77"),"exact actual V1 global strict source; no change")
    return v
def prior_raw(prior,q):
    f=files(prior);need(len(f)==99 and {n:M(b)for n,b in f.items()}==q["members"],"all99 literal extracted original provider members, external previous compressed receipt pinned")
    p="dist/r91-combined-fresh-web/"
    need(p+"strict-receipt.json" not in f and p+"ply-connectivity/ply-connectivity-join.json" not in f,"original prior global/PLY hard never completed")
    need(L(f[p+"ply-connectivity/failure.json"])==dict(classification="inconclusive",error="all6 current spec reporter names",type="ValueError"),"exact original PLY failed partial")
    need(M(f[p+"npm/tria-rs-web-1.0.0.tgz"])==q["archive"] and M(f[p+"npm/web-package-report.json"])==q["report"]and M(f[p+"sdk-emission.json"])==q["emission"],"one genuine prior current package, report and emission")
    return f
def tarfiles(raw,q):
    d={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
        for x in t:
            safe(x.name);need(x.isfile()and x.name.startswith("package/"),"regular canonical package")
            n=x.name[8:];safe(n);need(n.casefold()not in {k.casefold()for k in d},"canonical unique file")
            b=t.extractfile(x).read();need(len(b)==x.size,"literal canonical extent");d[n]=b
    need(len(d)==70 and {n:M(b)for n,b in d.items()}==q["packageFiles"]==q["packageMemberMap"],"all70 literal original actual canonical package bytes")
    return d
def place(n):
    p="dist/r91-combined-fresh-web/"
    if n.startswith(p+"ply-connectivity/"):return E/"prior-v1-ply-failure"/n.removeprefix(p+"ply-connectivity/")
    if n.startswith(p):return E/n.removeprefix(p)
    if n.startswith("packages/tria-web/wasm/"):return ROOT/n
    raise ValueError("unexpected original source path "+n)
def verify_copies(f,q,pack):
    for n,b in f.items():
        path=place(n);need(path.is_file()and not path.is_symlink()and path.read_bytes()==b,"literal exact original hydrated member "+n)
    need(len(q["generated"])==10 and all(M((ROOT/n).read_bytes())==m for n,m in q["generated"].items()),"all ten actual generated prior bytes unchanged")
    emit={n:b for n,b in pack.items()if n.startswith("dist/")};need(len(emit)==30 and files(PKG/"dist")=={n.removeprefix("dist/"):b for n,b in emit.items()},"literal 30 actual prior emissions, no new compilation")
    for n,b in pack.items():
        need((PKG/n).read_bytes()==b,"all70 literal original current package bytes hydrated or direct "+n)
    original_prefix="dist/r91-combined-fresh-web/part-bindings/"
    part={n.removeprefix(original_prefix):b for n,b in f.items()if n.startswith(original_prefix)}
    need(len(part)==34 and L(part["manifest.json"])["files"]=={n:M(b)for n,b in part.items()if n!="manifest.json"}and L(part["summary.json"])==dict(classification="no_gap_observed",lane="web",failedGuards=[])and M(part["part-bindings-join.json"])==q["actualSdkOwner"]and M(part["manifest.json"])==q["actualSdkOwnerHardJoin"]["manifest"],"actual original SDK owner full raw and exact provider hard join reused")
    d=L(part["source-pin.json"]);need(d["head"]==V1 and d["tree"]==VT and d["chain"][0]==[NORM,NT],"actual original SDK owner source binds V1 same normalized")
    for n,m in d["files"].items():need(M(direct(V1,n))==m==M(direct(NORM,n))==M(direct("HEAD",n)),"literal same normalized SDK owner source "+n)
def hydrate_receipt(q,f,pack,current):
    return dict(schema="tria-r91-web-v2-prior-v1-hydration-v1",allExact=True,priorOrigin=ORIGIN,priorScopedIndependent=PIN,currentSource=current,priorWholeProviderFailureRetained=True,priorSdkActualHardSuccess=True,priorPlyHardFailed=True,priorGlobalStrictNeverExecuted=True,priorCompressedOriginalVerifiedByIndependentNotRereadHere=True,priorMembers={n:M(b)for n,b in f.items()},priorMembersCount=99,priorPackageMembers=70,priorCanonicalArchive=q["archive"],priorCanonicalReport=q["report"],priorSdkEmission=q["emission"],priorGenerated=q["generated"],actualPriorStudioStrictLiteral=True,currentGeneratedHydrated=True,currentEmitted30Hydrated=True,currentProducerRawReused=True,priorPlyPartialLiteralThree=True,newWebBuild=False,newPack=False,newSdkRuntime=False,newTscEmission=False,newStrictRun=False)
def archived_emission(q,pack,pins):
    raw=(E/"sdk-emission.json").read_bytes();need(M(raw)==q["emission"]and (E/"tsc.exit").read_bytes()==(E/"tsc-tee.exit").read_bytes()==b"0\n"and (E/"part-bindings/typescript-version.stdout").read_bytes()==b"Version 6.0.2\n"and not (E/"part-bindings/typescript-version.stderr").read_bytes(),"actual pinned prior V1 compiler and successful actual emission")
    em=L(raw);need(em["compiler"]=="Version 6.0.2"and len(em["sourceHashes"])==10 and len(em["outputHashes"])==30,"actual prior V1 emission inventory")
    source={p.relative_to(PKG).as_posix():S(p.read_bytes())for p in sorted((PKG/"src").rglob("*.ts"))};need(source==em["sourceHashes"] and all((PKG/n).read_bytes()==direct(NORM,"packages/tria-web/"+n)==direct(V1,"packages/tria-web/"+n)==direct("HEAD","packages/tria-web/"+n)for n in source),"all prior actual TS sources literal same current normalized")
    expected={"dist/"+n.removeprefix("src/").removesuffix(".ts")+suffix for n in source for suffix in (".js",".js.map",".d.ts")}
    need(set(em["outputHashes"])==expected and all(S((PKG/n).read_bytes())==h==S(pack[n])for n,h in em["outputHashes"].items()),"all30 prior actual emitted bytes exact and current hydrated")
    for n in source:
        stem=n.removeprefix("src/").removesuffix(".ts");v=L(pack["dist/"+stem+".js.map"])
        need(v["file"]==Path(stem).name+".js"and v["sources"]==["../"+n]and (v["mappings"]==""if stem=="types"else bool(v["mappings"])),"literal exact original emitted source maps")
    need(all(S((PKG/n).read_bytes())==h for n,h in pins["sdkPackage"].items()),"exact current package source bytes")
    return em
def transform(q,pack):
    original=strict_code();v=original.decode()
    changes=[
        ('scope="R91 actual single fresh CPU/GPU Web build, full source and installed SDK, both owners and exact prior retained package/witness/lessons"','scope="R91 V2 pure archived supplement: exact prior V1 actual CPU/GPU Web build, source and installed SDK, prior SDK hard and supplemental PLY only; no new build/pack/runtime"'),
        ('newGpuStrictRunExecuted=True,newStandaloneStrictRunExecuted=True,newStudioStrictRunExecuted=True','newGpuStrictRunExecuted=False,newStandaloneStrictRunExecuted=False,newStudioStrictRunExecuted=False'),
        ('newFreshWebCompile=True,newCanonicalPack=True,newSdkRuntime=True','newFreshWebCompile=False,newCanonicalPack=False,newSdkRuntime=False'),
        ('    dest=OUT/"strict-receipt.json";need(not dest.exists(),"never replace actual strict receipt");dest.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\\n")\n    print(json.dumps(receipt,sort_keys=True))','    return receipt')]
    for a,b in changes:need(v.count(a)==1,"literal approved strict replay projection target");v=v.replace(a,b,1)
    inv=v
    for a,b in reversed(changes):need(inv.count(b)==1,"literal strict replay inverse target");inv=inv.replace(b,a,1)
    need(inv.encode()==original,"exact strict code projection inverse")
    g={"__name__":"r91_v2_pure_global_replay"};exec(compile(v,"strict.py-pure-projection","exec"),g)
    # Only the version command/real-time source emission helper is replaced.
    # This equivalent verifier reads the immutable prior actual emission and
    # compares all 10 input hashes and all 30 output hashes with canonical
    # actual package bytes, exact source maps and current direct source.
    g["current_emission"]=lambda pins:archived_emission(q,pack,pins)
    return g,dict(original=M(original),projected=M(v.encode()),inverseExact=True,codeReplacements=4,emissionVerifier="exact archived V1 emitted 10/30 and pinned compiler actual, no local compiler invocation")
def supplemental(q,f,pack,current):
    verify_copies(f,q,pack)
    orig_ply=(E/"prior-v1-ply-failure/manifest.json").read_bytes();need(M(orig_ply)==q["actualPlyOwnerPartial"]["manifest.json"],"literal original PLY partial preserved, no overwrite")
    ply=(E/"ply-connectivity/ply-connectivity-join.json").read_bytes();need(M(ply)==PLY_PIN,"exact independently replayed PLY supplemental receipt")
    pm=files(E/"ply-connectivity");need(set(pm)=={"source-pin.json","ply-connectivity-join.json","supplemental-origin.json","manifest.json"}and L(pm["manifest.json"])==dict(lane="web-v2-supplemental",files={n:M(b)for n,b in pm.items()if n!="manifest.json"}),"exact four pure PLY derived members")
    px=L(pm["supplemental-origin.json"]);need(px["v1IndependentActual"]==PLY_INDEPENDENT and px["v1OriginalMembers"]==99 and px["v1ObserverFailed"]and px["v1GlobalStrictNotRun"]and px["v1MandatoryOwnerJoinFailed"]and px["originalExactFailureReproduced"]and px["actualV1SourceSDKRuntimeReused"]and px["actualV1CanonicalInstalledRuntimeReused"]and px["actualV1GeneratedBytesReused"]and px["derivedOwnerJoin"]==PLY_PIN and px["allExact"]and not any(px[k]for k in ("newSourceSdkRuntime","newCompiler","newWasmBuild","newPack","newInstall","newBrowserRuntime","newNativeRuntime")),"exact supplemental PLY provenance; no original hosted success claim")
    v=L(ply);need(v["allExact"]and v["sourceSpecProjection"]["all851Named"]and v["sourceSpecProjection"]["rawOriginalUnmodified"]and v["sourceSpecProjection"]["original"]==v["sourceSpecProjection"]["inverse"]==M(f["dist/r91-combined-fresh-web/sdk.log"])and len(v["sourceSpecProjection"]["removedOnlyExactOtherOwnerSuccessLines"])==8 and len(v["sourceSpecProjection"]["ordered14Names"])==14 and v["rawRowsSha256"]=="914794927b75d7cd09b64f98e610972bf382779132572e27af626403dc6fc1aa","exact PLY only in-memory source-name projection, fully reversible original")
    so=(E/"studio-reused-v1.json").read_bytes();s=L(so)
    need(s["schema"]=="tria-r91-studio-v2-source-only-reuse-v1"and s["priorOrigin"]["wholeConclusion"]=="failure"and s["priorOrigin"]["actualStudioHardJoin"]=="success"and s["priorOrigin"]["artifact"]==18119455008 and s["priorOrigin"]["independentReceipt"]==dict(bytes=206167,sha256="14795ae240f6410be1372eb32a00e72a307c4cd37a97f77ede54eed721a4d0db"),"exact prior Studio actual reused; no V1 whole success")
    need(s["studioInputCount"]==284 and s["studioInputSha256"]=="83ae5c3ef0ca230b1009e2c60be9617c2a92f130d33be6dc31f5eab03ce3b607"and [s[k]for k in ("archiveMembers","manifestRows","rawFiles","retainedRaw","newBrowserRaw")]==[531,530,501,219,282]and all(s[k]for k in ("allPriorArchiveMembersLiteral","allCurrentStudioSourceLiteral","allPriorStudioStrictFilesLiteral"))and not any(s[k]for k in ("newStudioBuild","newNativeObservation","newBrowserObservation","newStudioStrictRun")),"literal prior Studio source and actual retained raw, no new observations")
    need(s["currentSource"]==current and len(s["strictFiles"])==10 and all(M((E/n).read_bytes())==m==q["members"]["dist/r91-combined-fresh-web/"+n]for n,m in s["strictFiles"].items()),"same current pure host/normalized and all ten prior Studio strict evidence bytes")
    g,projection=transform(q,pack);out=g["post"]()
    need(out["allExact"]and out["all66Witnesses"]and out["all52RawMarkerGroups"]and [out[k]for k in ("sdkTests","installedTests","installedTapBlocks","installedTypeFixtures","packageMembers","inputCount","outputCount")]==[851,483,64,55,70,371,11]and not any(out[k]for k in ("newGpuStrictRunExecuted","newStandaloneStrictRunExecuted","newStudioStrictRunExecuted","newFreshWebCompile","newCanonicalPack","newSdkRuntime")),"all original global strict current raw checks passed in pure replay only")
    out.update(schema="tria-r91-web-v2-pure-supplement-v1",currentSource=current,priorV1Origin=ORIGIN,priorV1ScopedIndependent=PIN,priorV1WholeFailureRetained=True,priorV1GlobalStrictNeverExecuted=True,priorV1ActualSdkHardSuccess=True,priorV1ActualWebCompileReused=True,priorV1ActualPackReused=True,priorV1ActualSdkRuntimeReused=True,priorV1ActualTsEmissionReused=True,priorV1ActualGpuStrictReused=True,priorV1ActualStandaloneStrictReused=True,priorV1ActualStudioStrictReused=True,priorV1ActualStudioScopeReused=True,priorV1PlyOwnerHardFailed=True,plySupplementalIndependent=PLY_INDEPENDENT,plyPureSupplementalJoin=PLY_PIN,studioPureReuseReceipt=M(so),priorV1Hydration=M((E/"prior-v1-hydration.json").read_bytes()),pureStrictProjection=projection,newPureGlobalReplay=True,newPlyPureSupplement=True,newStudioPureReuse=True,noOriginalV1GlobalStrictReceiptFabricated=True,newTscEmission=False,newStudioBuild=False,newNativeObservation=False,newBrowserObservation=False)
    return out
def main():
    a=argparse.ArgumentParser();a.add_argument("mode",choices=("hydrate","supplement","hard"));a.add_argument("--prior",type=Path,required=True);a=a.parse_args()
    q=actual();current=source();f=prior_raw(a.prior.resolve(),q);p="dist/r91-combined-fresh-web/";pack=tarfiles(f[p+"npm/tria-rs-web-1.0.0.tgz"],q);hr=hydrate_receipt(q,f,pack,current);hp=E/"prior-v1-hydration.json"
    if a.mode=="hydrate":
        need(not E.exists()and not (PKG/"dist").exists(),"fresh isolated current evidence, no old emission reuse from runner disk")
        g={"__name__":"r91_v2_pre"};exec(compile(strict_code(),"strict.py","exec"),g);g["source"](True)
        for n,b in f.items():
            t=place(n);t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes(b)
        for n,b in pack.items():
            if n.startswith("dist/"):
                t=PKG/n;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes(b)
        verify_copies(f,q,pack);hp.write_bytes(D(hr));print(json.dumps(dict(allExact=True,priorMembers=99,packageMembers=70,generated=10,emitted=30,newProducer=False),sort_keys=True));return
    need(hp.read_bytes()==D(hr),"exact current prior hydration receipt")
    output=supplemental(q,f,pack,current);dst=E/"strict-supplement.json"
    need(not (E/"strict-receipt.json").exists(),"never simulate missing original global strict receipt")
    if a.mode=="supplement":
        need(not dst.exists(),"new pure supplemental receipt only");dst.write_bytes(D(output))
    else:need(dst.read_bytes()==D(output),"exact final supplemental pure recomputation")
    print(json.dumps(output,sort_keys=True))
if __name__=="__main__":main()
