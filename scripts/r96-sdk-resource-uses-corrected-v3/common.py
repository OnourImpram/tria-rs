#!/usr/bin/env python3
"""R96 corrected SDK current owner and exact admitted original native, Node, setup and official."""
import argparse,base64,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
P="scripts/r96-sdk-resource-uses-corrected-v3/"
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*args):return subprocess.check_output(["git","-C",str(r),*args])
def direct(r,c,n):return git(r,"show",c+":"+n)
def parents(b):return [x[7:].decode()for x in b.split(b"\n\n",1)[0].splitlines()if x.startswith(b"parent ")]
def files(root):
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe raw member "+str(p))
        if p.is_file():d[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d}),"distinct raw records")
    return d
def capture(o,n,argv,cwd):
    argv=list(map(str,argv));q=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for x,b in ((".stdout",q.stdout),(".stderr",q.stderr),(".exit",(str(q.returncode)+"\n").encode())):(o/(n+x)).write_bytes(b)
    dump(o/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=q.returncode));return q.stdout,q.stderr,q.returncode
def finalize(o,lane):dump(o/"manifest.json",dict(scope="R96 corrected actual authored reverse resource uses "+lane+" complete or partial",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def guard(r):
    p=r/"scripts/verify-r96-resource-uses.py";b=p.read_bytes();need(H(b)=="cc4323e1bcc1ba23a25e6db17074ab1f592f7c50cf5704ce67ee4a1b7c7f3a0c","exact frozen R96 guard")
    g={"__name__":"r96_corrected_guard"};exec(compile(b,str(p),"exec"),g);return g

BASE=["d7da43f150bd43a88bb3b0325ce34152840814c6","db55b58e6f302ae1adfcb36ed650deeb72778d31"]
V1=["7b95a74b82483605d5a48d68efc9426ca6cbc601","2d93a058a61005eedf65e9984d922b32a26387ca"]
V3=["16052fdee92c183db97ee680232a52a4716eabbf","7cce0fec5f1d722b681f9193cdd1e35ce343dfdc"]
CANON=["bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79","a2e96d9635c45e06477097aca02c879badaf15ec"]
OLD_HELPER=["9493710f6c0c87c9ad4273486def7e5ae64c3e49","3ccb25f3a29cb3d59e25d6f665285d917742f564"]
OLD_ORIGIN=dict(bytes=892618,sha256="16b91deb93a913aae5b44b993890d3dffdda659a6830c5f1346a6f2d3ddda7f7")
OLD_MAP=dict(bytes=29770,sha256="54ff130c71869580da6b1de1effaf76fcb8da828a8be5f4694804654f6fd8b00")
OLD_SOURCE=dict(bytes=74407,sha256="2325ccbae2b450913badc50d94813b62f4874ab3f030c3e7bd70db285798f256")
OLD_OFFICIAL=dict(bytes=114894,sha256="ec4d802069e500a3e3ae3844c5215f71958b9692a0faeaa9715d3c55e9fad266")
T="r96-resource-uses.types.ts"
PROFILES=[(f,q)for f in ("base","assets")for q in ("debug","release")]
def historical(r,p):
    b=(r/P/"old-actual.json").read_bytes();need(M(b)==p["historicalMap"]==OLD_MAP,"exact all admitted original SDK scope identities")
    h=load(b)
    need(h["allExact"]and h["independent"]==OLD_ORIGIN and h["originalSharedOfficialWholeFailureRetained"] and h["actualV1SdkNativeNodeAndOfficialPeakJoins"] and h["sourcePin"]==OLD_SOURCE,"independent old V1 evidence, preserve shared official failure")
    keys=("native","node","setup","official")
    need([h[k]["count"]for k in keys]==[56,58,21,18] and [h[k]["origin"]["wholeConclusion"]for k in keys]==["success","success","success","failure"] and [h[k]["origin"]["run"]for k in keys]==[52610350970]*4 and [h[k]["origin"]["actualOwnHardJoins"]for k in keys]==[["native"],["setup","node"],["setup","node"],["official"]],"actual original SDK success per scope, later VTK failure retained")
    need([h[k]["artifactId"]for k in keys]==[18182501884,18181884698,18183640294,18180534489] and h["tar"]["artifactId"]==18182251868 and h["vtkFailedOfficialOriginal"]["count"]==15,"exact archived originals")
    return h
def source(r,pre=False):
    p=load((r/P/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==6 and chain[-2:]==[CANON,BASE],"exact effective/normalized/preformat/V4/accepted main chain")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(parents(git(r,"cat-file","commit",head))==[chain[0][0]],"helper sole normalized parent")
    for i,(c,t)in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact direct ancestor tree")
        if i+1<len(chain):need(parents(git(r,"cat-file","commit",c))==[chain[i+1][0]],"exact direct current ancestry")
    for c,t in (V1,V3):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t and parents(git(r,"cat-file","commit",c))==[BASE[0]],"exact historical sibling, no false ancestry")
        need(git(r,"diff","--name-only",V1[0],CANON[0]).decode().splitlines()==["crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs","scripts/r96-gpu-view-depth-fog/verify.py"],"only unrelated historical GPU fixture deltas")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"clean normalized native")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"exact normalized SDK source "+n)
    sys.path.insert(0,str(r/"scripts/r96-fresh-host-v3"))
    from v1_web import source_gate
    source_gate(r,p)
    h=historical(r,p)
    need(git(r,"rev-parse",OLD_HELPER[0]+"^{tree}").decode().strip()==OLD_HELPER[1] and parents(git(r,"cat-file","commit",OLD_HELPER[0]))==[V1[0]],"exact actual original V1 independent helper commit")
    for n,v in p["rootEvidence"].items():
        b0=(r/n).read_bytes();need(M(b0)==v and b0==direct(r,head,n),"exact current full root admission/formatter evidence "+n)
    need(OLD_ORIGIN["sha256"].encode()in (r/"scripts/r96-corrected-root/old-scoped-admission.json").read_bytes(),"root admitted exact own independent original receipt")
    b=(r/P/"old-v1-source-pins.json").read_bytes();need(M(b)==p["oldSourceMap"]==OLD_SOURCE,"exact original V1 source pin bytes")
    need(b==direct(r,OLD_HELPER[0],"scripts/r96-sdk-resource-uses-old/source-pins.json"),"literal original V1 helper source map")
    old=load(b);need(old["canonical"]==V1[0]and old["canonicalTree"]==V1[1]and len(old["retained"])==430 and len(old["fixtures"])==10 and not(set(old["retained"])&set(old["fixtures"])),"all440 scoped originals")
    for n,v in {**old["retained"],**old["fixtures"]}.items():
        need(all(M(direct(r,c,n))==v for c in (V1[0],V3[0],CANON[0])),"original SDK exact440 source carry to V4 "+n)
    # The old siblings may be directly hydrated as git objects rather than ancestors.
    # Current formatter and product source are separately exact pinned; this is not
    # a claim that V1 or V4 produced a new runtime observation.
    return p,dict(head=head,tree=tree,chain=chain,historicalSiblings=[V1,V3],files=p["files"],canonicalFixtures=old["fixtures"],historicalMap=p["historicalMap"],oldSourceMap=p["oldSourceMap"],rootEvidence=p["rootEvidence"],all440V1V3V4SourceLiteral=True,formatter=p["formatter"],effectiveFixtureOnly=p["effectiveFixtureOnly"],v3FixtureOnly=p["v3FixtureOnly"],priorCorrectedNativeV1ScopedCarry=True,newNativeRuntime=False)
def checked_old_members(f,a,lane):
    need(len(f)==a["count"]and {n:M(b)for n,b in f.items()}==a["members"],"all admitted original expanded members "+lane)
    need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and load(f["summary.json"])==a["summary"],"exact original archive manifest and summary "+lane)
    old=load(f["source-pin.json"]);need(old["head"]==OLD_HELPER[0]and old["tree"]==OLD_HELPER[1]and old["canonical"]==V1[0]and old["canonicalTree"]==V1[1],"actual original V1 checkout identity "+lane)
    return old
def admitted_old(r,oldpath,p,lane):
    h=historical(r,p);f=files(oldpath)
    checked_old_members(f,h[lane],lane)
    return f,h
def official_old(r,p,g,h,current_tar=None):
    b=(r/P/"official-old-raw.json").read_bytes();need(M(b)==p["officialOldRaw"]==OLD_OFFICIAL,"exact archived official raw map")
    f={n:base64.b64decode(x,validate=True)for n,x in load(b)["membersBase64"].items()};a=h["official"]
    checked_old_members(f,a,"official")
    q=g["official"](f["oracle.stdout"],int(f["oracle.exit"]));t=load(f["official-tar.json"]);j=load(f["official-join.json"])
    need(not f["oracle.stderr"] and q==load(f["oracle.receipt.json"])==j["receipt"] and j==dict(allExact=True,genuinePositiveOnly=True,newDownload=False,receipt=q,sharedSource=True,tar=t),"literal own old scoped official hard success")
    need([len(q["reference"][n])for n in ("before","visible","after")]==[6,2,5] and t["archive"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact actual r188 authored comparisons and immutable tar")
    need(load(f["oracle.command.json"])==dict(argv=["node","/home/runner/work/tria-rs/tria-rs/scripts/r96-resource-uses-official.mjs","/home/runner/work/_temp/r96-sdk-resource-uses-three/package"],cwd="/home/runner/work/tria-rs/tria-rs",exit=0),"exact hosted old official command")
    if current_tar is not None:need(g["verify_tar"](current_tar.read_bytes())==t,"same current shared immutable r188 source, no official rerun")
    return dict(allExact=True,priorSdkOfficialScopedSuccess=True,originalSharedOfficialWholeFailureRetained=True,actualReference=q,actualTar=t,priorOrigin=a["origin"],priorArtifact=a["original"],currentSharedSourceExact=current_tar is not None,noNewOfficialRuntime=True)
def native_argv(feature,profile):
    return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if feature=="assets"else[])+(["--release"]if profile=="release"else[])
def old_native(f,h,g):
    a=h["native"];j=load(f["native-join.json"])
    need(j["allExact"]and j["sourceRestored"]and j["allFourProfiles"]and j["soleExpectedMissingMethod"] and j["actualCompileFailures"]==j["actualHealthy"]==4 and not f["final-status.txt"],"exact original actual four missing and four healthy restored")
    x=load(f["source-pin.json"])["nativeProjection"];geo="crates/tria-wasm/src/geometry.rs";graph="crates/tria-wasm/src/graph.rs"
    need(load(f["native-projection.json"])==dict(paths=x,compileModified=[geo],healthyModified=[geo,graph],inverseExact=True,otherDesiredOnly=True)and f["compile-projection-status.txt"]==(" M "+geo+"\n").encode()and f["healthy-projection-status.txt"]==(" M "+geo+"\n M "+graph+"\n").encode(),"old reciprocal projections exact")
    controls=j["results"]["base-debug-healthy"]["controls"];need(H(C(controls))==a["healthyControlsSha256"]=="53582398c4bf22a8964510e9d2c809f1f5800196b1cff745d48d3a0f52246c63","literal full old native control packet")
    for feature,profile in PROFILES:
        for phase in ("compile","healthy"):
            n=feature+"-"+profile+"-"+phase;b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"])
            q=g["native_compile"](b,e,c)if phase=="compile"else g["native_host"](b,e,c,"red");q["exitSha256"]=H(f[n+".exit"])
            argv=native_argv(feature,profile)+(["--no-run","--message-format=json"]if phase=="compile"else["graph::r96_resource_uses_controls::r96_resource_uses_native_existing_reference","--","--show-output","--test-threads=1"])
            need(load(f[n+".command.json"])==dict(argv=argv,cwd="/home/runner/work/tria-rs/tria-rs",exit=c)and q==load(f[n+".receipt.json"])==j["results"][n],"exact archived actual native command/receipt "+n)
            if phase=="healthy":need(q["controls"]==controls,"all four old complete native healthy literal")
    return controls
def old_node(r,p,g,node,setup):
    f,h=admitted_old(r,node,p,"node");s,_=admitted_old(r,setup,p,"setup")
    q=load(s["prior-fresh-verified.json"])
    need(load(s["setup-join.json"])==dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False)and f["prior-package.json"]==s["prior-fresh-verified.json"] and q["priorRawMembers"]==108 and len(q["priorPackageFiles"])==70 and q["acceptedMainCanonicalIdentityExact"],"one exact old shared setup and exact installed prior canonical")
    j=load(f["node-join.json"])
    need(j["allExact"]and j["installedBeforeAfterExact"]and j["allFourStrictMissingOnly"]and j["sourceAndInstalledHealthy"]==2 and j["sourceAndInstalledIntentionalRed"]==6 and j["actualNamedCases"]==8 and j["strictModes"]==["Bundler","NodeNext"]and not j["newWebBuild"]and not j["newPack"],"old actual Node source/installed and all four strict")
    oldroot="/home/runner/work/tria-rs/tria-rs";stage="/home/runner/work/_temp/r96-resource-uses-installed";consumer=stage+"/consumer";compiler="/home/runner/work/_temp/r96-old-ts/node_modules/typescript/bin/tsc"
    prior=None
    for n in ("source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"):
        b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"]);need(not e,"exact old Node/TS stderr")
        if n in ("source","installed"):
            v=g["node"](b,c,"red");path=oldroot+"/packages/tria-web/test/r96-resource-uses.test.mjs"if n=="source"else"r96-resource-uses.test.mjs";cwd=oldroot if n=="source"else consumer;argv=["node","--test","--test-reporter=tap",path]
            if prior is None:prior=v
            else:need(v["witnesses"]==prior["witnesses"] and v["controls"]==prior["controls"],"complete both old actual Node marker rows")
        else:
            v=g["types"](b,c,"red");cwd=stage if n.startswith("source-")else consumer;argv=["node",compiler,"--project",cwd+"/"+n+".json","--pretty","false"]
            display="../../tria-rs/tria-rs/packages/tria-web/test/"+T if n.startswith("source-")else T
            want="".join(f"{display}({line},{col}): error TS2339: Property 'resourceUses' does not exist on type 'Scene'.\n"for line,col in ((4,107),(5,109))).encode()
            need(b==want,"exact archived TS2339 literal display/spans")
            cfg=load(f[n+".json"])["compilerOptions"];need(cfg["strict"]and cfg["noEmit"]and not cfg["skipLibCheck"]and cfg["moduleResolution"]==n.split("-")[-1],"exact old strict mode")
        need(load(f[n+".command.json"])==dict(argv=argv,cwd=cwd,exit=c)and v==load(f[n+".receipt.json"])==j["results"][n],"exact actual original Node/strict command/receipt "+n)
    need(H(C(prior["controls"]))==h["node"]["healthyControlsSha256"]=="29102b7e5b90afdca7ea7075a8981708ec57dcd867b7bfbcee00db7bad4ca885" and H(C(prior["witnesses"]))==h["node"]["logicalOldRowsSha256"]=="369bb54ee112a100dfa40406c59893970773f36996ce84b53e5fcf0471ea2dff","exact admitted old both Node routes")
    need(load(f["installed-before.json"])==load(f["installed-after.json"])==q["priorPackageFiles"]and s["typescript-version.stdout"]==f["typescript-version.stdout"]==b"Version 6.0.2\n","exact old installed70 before/after and locked compiler")
    return prior,h,f,dict(allExact=True,all58OldNodeMembersExact=True,all21OldSetupMembersExact=True,allEightOldMarkersLiteral=True,allTwoHealthyLiteral=True,allFourOldStrictModes=True,oldInstalledBeforeAfterExact=True,oldSourceAndInstalledArchivedNotRerun=True,oldIndependent=h["independent"],oldNodeOrigin=h["node"]["origin"],oldSharedSetupOrigin=h["setup"]["origin"],oldCanonicalPackage=q["priorCanonicalArchive"],oldSharedOfficialWholeFailureRetained=True)
