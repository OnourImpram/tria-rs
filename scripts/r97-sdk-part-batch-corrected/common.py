#!/usr/bin/env python3
"""R97 corrected SDK current owner and exact admitted original native, Node, setup and official."""
import argparse,base64,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
P="scripts/r97-sdk-part-batch-corrected/"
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
def finalize(o,lane):dump(o/"manifest.json",dict(scope="R97 corrected actual authored multipart replacement "+lane+" complete or partial",files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
def guard(r):
    p=r/"scripts/verify-r97-part-batch.py";b=p.read_bytes();need(H(b)=="41ee131c494360fc8aa74c07bb19eb5b77625b6678287717cbeed074a6ecf5d4","exact frozen R97 guard")
    g={"__name__":"r97_corrected_guard"};exec(compile(b,str(p),"exec"),g);return g

BASE=["a6b6d623b1d6700176c7f730949b08021e738544","914acafaaec49b6c2f5b623f2e097f2ee1517e95"]
CANON=["88ace41b801359808e66e1edaa4e25cb85cf5848","8f6e742a0816cb60a2cbcce993dddfeabd2cd237"]
OLD_HELPER=["fdb2253c1f7cd261e865985c56a2cdf737f4a3bc","f833a50fee93eec2bcf4474f76c8895723b43ff9"]
OLD_ORIGIN=dict(bytes=956721,sha256="10d53dd88dabca26d56a0e6e7c1b1a7eb636040882235936fb7e22eb8e3437f5")
OLD_MAP=dict(bytes=31419,sha256="51de3b94bb88e1063541295f114ae1a3d70a1612372b1a7260082fcbb952e1b1")
OLD_SOURCE=dict(bytes=75877,sha256="68fc7c279a4629abce9f9cee892528dd84adf6e2a4190aaad604257c1b4119d1")
OLD_OFFICIAL=dict(bytes=116318,sha256="109dcc56cc14ab092e7921124f5ccaa1fd5bf61feb907512ef52648855c29818")
T="r97-part-batch.types.ts"
PROFILES=[(f,q)for f in ("base","assets")for q in ("debug","release")]
def historical(r,p):
    b=(r/P/"old-actual.json").read_bytes();need(M(b)==p["historicalMap"]==OLD_MAP,"exact all admitted original SDK scope identities")
    h=load(b)
    need(h["allExact"]and h["independent"]==OLD_ORIGIN and h["originalSharedNodeWholeFailureRetained"] and h["actualV1SdkNativeNodeAndOfficialScopedJoins"] and h["sourcePin"]==OLD_SOURCE,"independent old V1 evidence, preserve shared Node later VOX failure")
    keys=("native","node","setup","official")
    need([h[k]["count"]for k in keys]==[56,58,21,18] and [h[k]["origin"]["wholeConclusion"]for k in keys]==["success","failure","failure","success"] and [h[k]["origin"]["run"]for k in keys]==[52651776346]*4 and [h[k]["origin"]["actualOwnHardJoins"]for k in keys]==[["native"],["setup","node"],["setup","node"],["official"]],"actual original SDK success per scope, later VOX Node failure retained")
    need([h[k]["artifactId"]for k in keys]==[18200410879,18199911145,18200210602,18199527212] and h["tar"]["artifactId"]==18199931091 and h["voxFailedNodeOriginal"]["count"]==26,"exact archived originals")
    return h
def source(r,pre=False):
    p=load((r/P/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==4 and chain[-2:]==[CANON,BASE],"exact normalized/preformat/canonical/accepted main chain")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(parents(git(r,"cat-file","commit",head))==[chain[0][0]],"helper sole normalized parent")
    for i,(c,t)in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact direct ancestor tree")
        if i+1<len(chain):need(parents(git(r,"cat-file","commit",c))==[chain[i+1][0]],"exact direct current ancestry")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"clean normalized native")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"exact normalized SDK source "+n)
    h=historical(r,p)
    need(git(r,"rev-parse",OLD_HELPER[0]+"^{tree}").decode().strip()==OLD_HELPER[1] and parents(git(r,"cat-file","commit",OLD_HELPER[0]))==[CANON[0]],"exact actual original V1 independent helper commit")
    for n,v in p["rootEvidence"].items():
        b0=(r/n).read_bytes();need(M(b0)==v and b0==direct(r,head,n),"exact current full root admission/formatter evidence "+n)
    need(OLD_ORIGIN["sha256"].encode()in (r/"scripts/r97-corrected-root/old-scoped-admission.json").read_bytes(),"root admitted exact own independent original receipt")
    b=(r/P/"old-v1-source-pins.json").read_bytes();need(M(b)==p["oldSourceMap"]==OLD_SOURCE,"exact original V1 source pin bytes")
    need(b==direct(r,OLD_HELPER[0],"scripts/r97-sdk-part-batch-old/source-pins.json"),"literal original V1 helper source map")
    old=load(b);need(old["canonical"]==CANON[0]and old["canonicalTree"]==CANON[1]and len(old["retained"])==438 and len(old["fixtures"])==10 and not(set(old["retained"])&set(old["fixtures"])),"all448 scoped originals")
    for n,v in {**old["retained"],**old["fixtures"]}.items():
        need(M(direct(r,CANON[0],n))==v and direct(r,CANON[0],n)==direct(r,OLD_HELPER[0],n),"old SDK exact448 source in admitted canonical and actual V1 helper "+n)
    return p,dict(head=head,tree=tree,chain=chain,oldActualHelper=OLD_HELPER,files=p["files"],canonicalFixtures=old["fixtures"],historicalMap=p["historicalMap"],oldSourceMap=p["oldSourceMap"],rootEvidence=p["rootEvidence"],all448OldCanonicalSourceLiteral=True,formatter=p["formatter"])
def checked_old_members(f,a,lane):
    need(len(f)==a["count"]and {n:M(b)for n,b in f.items()}==a["members"],"all admitted original expanded members "+lane)
    need(load(f["manifest.json"])["files"]=={n:M(b)for n,b in f.items()if n!="manifest.json"}and load(f["summary.json"])==a["summary"],"exact original archive manifest and summary "+lane)
    old=load(f["source-pin.json"]);need(old["head"]==OLD_HELPER[0]and old["tree"]==OLD_HELPER[1]and old["canonical"]==CANON[0]and old["canonicalTree"]==CANON[1],"actual original V1 checkout identity "+lane)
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
    need(len(q["reference"]["rows"])==3 and q["reference"]["noAtomicMultipartBudgetParityClaim"] is True and t["archive"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact actual r188 authored comparisons and immutable tar")
    need(load(f["oracle.command.json"])==dict(argv=["node","/home/runner/work/tria-rs/tria-rs/scripts/r97-part-batch-official.mjs","/home/runner/work/_temp/r97-sdk-part-batch-three/package"],cwd="/home/runner/work/tria-rs/tria-rs",exit=0),"exact hosted old official command")
    if current_tar is not None:need(g["verify_tar"](current_tar.read_bytes())==t,"same current shared immutable r188 source, no official rerun")
    return dict(allExact=True,priorSdkOfficialScopedSuccess=True,originalSharedNodeWholeFailureRetained=True,actualReference=q,actualTar=t,priorOrigin=a["origin"],priorArtifact=a["original"],currentSharedSourceExact=current_tar is not None,noNewOfficialRuntime=True)
def native_argv(feature,profile):
    return ["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--features","assets"]if feature=="assets"else[])+(["--release"]if profile=="release"else[])
def old_native(f,h,g):
    a=h["native"];j=load(f["native-join.json"])
    need(j["allExact"]and j["sourceRestored"]and j["allFourProfiles"]and j["soleExpectedMissingMethod"] and j["actualCompileFailures"]==j["actualHealthy"]==4 and not f["final-status.txt"],"exact original actual four missing and four healthy restored")
    x=load(f["source-pin.json"])["nativeProjection"];geo="crates/tria-wasm/src/geometry.rs";graph="crates/tria-wasm/src/graph.rs"
    need(load(f["native-projection.json"])==dict(paths=x,compileModified=[geo],healthyModified=[geo,graph],inverseExact=True,otherDesiredOnly=True)and f["compile-projection-status.txt"]==(" M "+geo+"\n").encode()and f["healthy-projection-status.txt"]==(" M "+geo+"\n M "+graph+"\n").encode(),"old reciprocal projections exact")
    controls=j["results"]["base-debug-healthy"]["controls"];need(H(C(controls))==a["healthyControlsSha256"]=="4c397c84afc5741dfa0d447c1518b4c1d425f69988d5f38b82a545580de347ea","literal full old native control packet")
    for feature,profile in PROFILES:
        for phase in ("compile","healthy"):
            n=feature+"-"+profile+"-"+phase;b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"])
            q=g["native_compile"](b,e,c)if phase=="compile"else g["native_host"](b,e,c,"red");q["exitSha256"]=H(f[n+".exit"])
            argv=native_argv(feature,profile)+(["--no-run","--message-format=json"]if phase=="compile"else["graph::r97_part_batch_controls::r97_part_batch_native_existing_partial","--","--show-output","--test-threads=1"])
            need(load(f[n+".command.json"])==dict(argv=argv,cwd="/home/runner/work/tria-rs/tria-rs",exit=c)and q==load(f[n+".receipt.json"])==j["results"][n],"exact archived actual native command/receipt "+n)
            if phase=="healthy":need(q["controls"]==controls,"all four old complete native healthy literal")
    return controls
def old_node(r,p,g,node,setup):
    f,h=admitted_old(r,node,p,"node");s,_=admitted_old(r,setup,p,"setup")
    q=load(s["prior-fresh-verified.json"])
    need(load(s["setup-join.json"])==dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False)and f["prior-package.json"]==s["prior-fresh-verified.json"] and q["priorRawMembers"]==109 and len(q["priorPackageFiles"])==70 and q["acceptedMainCanonicalIdentityExact"],"one exact old shared setup and exact installed prior canonical")
    j=load(f["node-join.json"])
    need(j["allExact"]and j["installedBeforeAfterExact"]and j["allFourStrictMissingOnly"]and j["sourceAndInstalledHealthy"]==2 and j["sourceAndInstalledIntentionalRed"]==6 and j["actualNamedCases"]==8 and j["strictModes"]==["Bundler","NodeNext"]and not j["newWebBuild"]and not j["newPack"],"old actual Node source/installed and all four strict")
    oldroot="/home/runner/work/tria-rs/tria-rs";stage="/home/runner/work/_temp/r97-part-batch-installed";consumer=stage+"/consumer";compiler="/home/runner/work/_temp/r97-old-ts/node_modules/typescript/bin/tsc"
    prior=None
    for n in ("source","installed","source-type-Bundler","source-type-NodeNext","type-Bundler","type-NodeNext"):
        b,e,c=f[n+".stdout"],f[n+".stderr"],int(f[n+".exit"]);need(not e,"exact old Node/TS stderr")
        if n in ("source","installed"):
            v=g["node"](b,c,"red");path=oldroot+"/packages/tria-web/test/r97-part-batch.test.mjs"if n=="source"else"r97-part-batch.test.mjs";cwd=oldroot if n=="source"else consumer;argv=["node","--test","--test-reporter=tap",path]
            if prior is None:prior=v
            else:need(v["witnesses"]==prior["witnesses"] and v["controls"]==prior["controls"],"complete both old actual Node marker rows")
        else:
            v=g["types"](b,c,"red");cwd=stage if n.startswith("source-")else consumer;argv=["node",compiler,"--project",cwd+"/"+n+".json","--pretty","false"]
            display="../../tria-rs/tria-rs/packages/tria-web/test/"+T if n.startswith("source-")else T
            want="".join(f"{display}({line},{col}): error TS2551: Property 'replaceParts' does not exist on type 'Scene'. Did you mean 'replacePart'?\n"for line,col in ((4,36),(5,40))).encode()
            need(b==want,"exact archived TS2551 literal display/spans")
            cfg=load(f[n+".json"])["compilerOptions"];need(cfg["strict"]and cfg["noEmit"]and not cfg["skipLibCheck"]and cfg["moduleResolution"]==n.split("-")[-1],"exact old strict mode")
        need(load(f[n+".command.json"])==dict(argv=argv,cwd=cwd,exit=c)and v==load(f[n+".receipt.json"])==j["results"][n],"exact actual original Node/strict command/receipt "+n)
    need(H(C(prior["controls"]))==h["node"]["healthyControlsSha256"]=="09b07be808a4f4f7a17bd8b41eed5e0f41e6cf79f81743cf8b0db53132892da1" and H(C(prior["witnesses"]))==h["node"]["logicalOldRowsSha256"]=="8febb1119e6f5f359d2042ff3065ba7d5778504f7a9e485dfd618191a3209255","exact admitted old both Node routes")
    need(load(f["installed-before.json"])==load(f["installed-after.json"])==q["priorPackageFiles"]and s["typescript-version.stdout"]==f["typescript-version.stdout"]==b"Version 6.0.2\n","exact old installed70 before/after and locked compiler")
    return prior,h,f,dict(allExact=True,all58OldNodeMembersExact=True,all21OldSetupMembersExact=True,allEightOldMarkersLiteral=True,allTwoHealthyLiteral=True,allFourOldStrictModes=True,oldInstalledBeforeAfterExact=True,oldSourceAndInstalledArchivedNotRerun=True,oldIndependent=h["independent"],oldNodeOrigin=h["node"]["origin"],oldSharedSetupOrigin=h["setup"]["origin"],oldCanonicalPackage=q["priorCanonicalArchive"],oldSharedNodeWholeFailureRetained=True)
