#!/usr/bin/env python3
"""Revalidate the exact admitted R87 V1 Studio artifact on its identical source. No new producer."""
import argparse,base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,"duplicate key "+k);d[k]=v
    return d
def J(b):return json.loads(b,object_pairs_hook=unique)
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def parent(r,c):
    return [x.removeprefix("parent ") for x in git(r,"cat-file","commit",c).decode().split("\n\n",1)[0].splitlines()if x.startswith("parent ")]
def inventory(root):
    out={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe prior member "+str(p))
        if not p.is_file():need(p.is_dir(),"not regular prior member "+str(p));continue
        n=p.relative_to(root).as_posix()
        need(PurePosixPath(n).as_posix()==n and all(x not in ("",".","..") for x in n.split("/")) and "\\" not in n,"unsafe member "+n)
        need(n.casefold() not in {k.casefold()for k in out},"duplicate prior member "+n)
        out[n]=p.read_bytes()
    return out
N="b47e94abbf371909fa4b31fbca0af4d77284ee20";NT="e139be0191c3f5f675a4f04228cb0d5d604c436a"
V1="85d7cbb6821404794a3f620432152b51565bde78";V1T="8246c81a500fe2e724f0a57baf31c35c9db0ffcf"
CHAIN=[[V1,V1T],[N,NT],["5cdc3cf1ace39147ec1f59d4e9f1fa9665a170c6","9b163aee1fb1d7e9a5399af7c0ddde6c9c80f68f"],["29de6b10a490806515af308d08c1f45a199c6707","b8ec40f58e573b6f1b6355322b6727271290923e"],["92d12cbbfe4c77533b3a1467ae7dcac908418f69","713be7e1139f384a3cbd9c2cfbd5a901301d721b"]]
def verify(r,prior,phase,pins):
    need(pins["schema"]=="tria-r87-studio-v1-reuse-pins" and pins["chain"]==CHAIN,"exact prior normalized ancestry")
    need(pins["independentActualReceipt"]==dict(bytes=343273,sha256="55d17898617acae4b722f8dfeca7095d4af22e771cc7ae38e9e41c635391367b") and pins["independentPriorWholeTerminalPending"] is True,"immutable independent scoped actual; original receipt was pre-terminal")
    need((pins["run"],pins["job"],pins["artifact"])==(52336749458,161869410383,18067801568) and pins["original"]==dict(bytes=7017951,sha256="7b8605b3f8d1c921707821290be1ccd96f598503667331bd04ca84431e8ed26f"),"exact actual original Studio archive pin")
    need(pins["priorWholeProviderConclusion"]=="failure" and pins["priorStudioScopeActualSuccess"] is True and pins["completeTerminalLog"]==dict(bytes=2224447,sha256="6beea85c456dd6778f1266e1870d4c2ebdf19881c496eac196537ee4f5f59dc5"),"whole failed Web producer explicitly retained; separate scoped actual Studio success")
    t=pins["terminalJoin"]
    need(t["actualFourWholeJobErrorMarkers"] and t["bothStudioStepOutcomesSuccess"] and t["noStudioHardJoinErrors"] and t["all430ManifestLineRowsSha256"]=="da192f9895c6074e2af5ed0c3ddfb17d812465269050d48566701b78746cd8f6" and (t["manifestFirstLine"],t["manifestLastLine"])==(11178,11607),"exact actual prior decoded terminal hard join proof, not whole job green")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(head==os.environ["GITHUB_SHA"] and head!=V1 and parent(r,head)==[N] and os.environ["GITHUB_JOB"]=="fresh-web","current helper sibling sole exact normalized source and actual job")
    for i,(c,t0) in enumerate(CHAIN):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t0,"exact prior source tree "+c)
        if i+1<len(CHAIN):need(parent(r,c)==[CHAIN[i+1][0]],"exact prior sole parent "+c)
    for n,want in [("scripts/r87-studio-local-visibility-corrected-host/run.sh","5ab5940363fdb4cc1621c0440a10713a2b09c0389f6fec62652e492a89e33ed0"),("scripts/r87-studio-local-visibility-corrected-host/old-controls.json","4f9d0a83129d30fc03a48cf3f247a835f5d6b5b79bdccffc2c1b76f041b67f40")]:
        need(H(direct(r,V1,n))==want,"exact actual former Studio owner helper "+n)
    status=git(r,"status","--porcelain","--untracked-files=all").decode().splitlines()
    allowed=lambda n:n.startswith("packages/tria-web/wasm/")or n=="packages/tria-web/THIRD_PARTY.txt"
    if phase=="pre":need(not status,"exact clean current helper before Web adoption")
    else:need(all(x[:3] in (" M ","M  ","MM ")and allowed(x[3:]) for x in status),"only intended generated Web files differ; no unrelated changes")
    d=inventory(prior);allraw={n:M(b)for n,b in d.items()}
    need(len(d)==431 and allraw==pins["all431Members"],"all431 prior independently admitted raw artifact member bytes literal")
    manifest={}
    for line in d["SHA256SUMS"].decode().splitlines():
        h,p=line.split("  ",1);need(p.startswith("./") and re.fullmatch("[a-f0-9]{64}",h) and p[2:] not in manifest,"safe unique prior verified SHA manifest")
        manifest[p[2:]]=h
    need(len(manifest)==430 and manifest=={n:H(b)for n,b in d.items()if n!="SHA256SUMS"},"all430 actual prior manifest exact")
    for n in ("native","actual","guard","pages.build"):need(d[n+".exit"]==b"0\n","prior actual "+n+" exit0")
    need(not d["actual.stderr"]and not d["guard.stderr"],"prior actual browser and guard stdout proof, no stderr")
    src=J(d["source-preflight.json"]);need(src==pins["sourcePreflight"]and d["source-preflight.json"]==d["source-postflight.json"],"literal prior source pre/post")
    need(src["normalized"]==dict(commit=N,tree=NT) and src["host"]==J(d["expected-host.json"]) and src["host"]==dict(commit=V1,tree=V1T,buildCommit=V1,buildTree=V1T,runId=52336749458,attempt=1,job="fresh-web"),"prior actual scoped source identity")
    names=set(git(r,"ls-files","-z").decode().rstrip("\0").split("\0"))
    sys.path.insert(0,str(r/"scripts"))
    from artifact_inputs import input_snapshot
    from build_pages import collect_pages_static
    inputs=input_snapshot(r,names,"studio")
    need(inputs==src["studioInputs"] and len(inputs["files"])==272 and inputs["sha256"]=="2bd0b636a97f31fd1e608c6a61bd6bd7004c20ac25fd576e1a5cfd061c5d4b72","all272 exact prior/current compiler input closure")
    for n,h in inputs["files"].items():
        p=r/n;need(p.is_file()and not p.is_symlink() and p.resolve()==p and H(p.read_bytes())==H(direct(r,"HEAD",n))==H(direct(r,N,n))==H(direct(r,V1,n))==h,"all exact prior/current direct compiler input "+n)
    for n,h in src["frozenAndProductPins"].items():need(H((r/n).read_bytes())==H(direct(r,"HEAD",n))==H(direct(r,N,n))==H(direct(r,V1,n))==h,"exact all Studio product and frozen test pins "+n)
    for n in ("scripts/r87-studio-local-visibility/visibility-browser.cjs","scripts/r87-studio-local-visibility/verify-visibility.py"):need(direct(r,CHAIN[3][0],n)==(r/n).read_bytes(),"unchanged original frozen browser guard "+n)
    b=J(d["studio-pages.build.json"]);html=d["studio-index.html"]
    need(b["mode"]=="fresh_build" and b["kind"]=="studio"and b["schema"]=="tria-build-input-binding-v1" and b["inputs"]==inputs and b["outputs"]=={"dist/Tria-Studio.html":H(html)},"exact actual prior compiled binding")
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);need(m is not None,"actual prior embedded wasm")
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True))) as f:wasm=f.read(64*1024*1024+1)
    need(len(wasm)<=64*1024*1024 and wasm[:8]==b"\0asm\1\0\0\0"and H(wasm)==b["embedded_wasm_sha256"]=="09dabbc5706e7a0d4785cd61711a8b4921f882aabca1ec2c21f62e8fa2769361","actual prior complete embedded wasm bytes")
    built=dict(**M(html),bindingBytes=len(d["studio-pages.build.json"]),bindingSha256=H(d["studio-pages.build.json"]),embeddedWasmSha256=H(wasm),inputCount=len(inputs["files"]),inputSha256=inputs["sha256"])
    origin=J(d["origin.json"])
    need(origin["schema"]=="tria-r87-studio-build-origin-v1"and origin["mode"]=="fresh_for_observation"and origin["freshBuildExit"]==0 and origin["source"]==dict(commit=V1,tree=V1T)and origin["compileOrigin"]==dict(runId=52336749458,attempt=1,job="fresh-web")and origin["studio"]==built,"actual prior single fresh compile origin")
    st=collect_pages_static(r,names)
    need(len(st)==35 and origin["all37Pages"]==pins["all37Pages"]=={**{n:M(v)for n,v in st.items()},".nojekyll":M(b""),"studio/index.html":M(html)},"actual prior full37 Page inventory and direct unchanged35 static source; not a new Pages build")
    old=J(d["old-controls.json"]);comp=J(d["old-comparison.json"]);guard=J(d["receipt.json"]);j=J(d["corrected-joined.json"])
    need(M(d["old-controls.json"])==src["oldControls"] and old["actualOld"]["independentActualReceipt"]==pins["oldIndependentActualReceipt"]==dict(bytes=45879,sha256="f199d5b7c64143d1c67aec5686a95965e6c59392b9af4d5880ae716deccee20d"),"prior genuine old independent proof")
    need(old["actualOld"]["original"]==pins["oldZip"]==dict(bytes=2697288,sha256="05f13f9e9c8dc43b6f7426e3a00842737df43edcdf7b8fa6e03a717e62f944ad")and (old["actualOld"]["run"],old["actualOld"]["job"],old["actualOld"]["artifact"])==(52329903512,161845984752,18064367932),"exact prior old artifact identity")
    raw={n:v for n,v in allraw.items()if n.startswith(("native/","raw/"))}
    same=pins["all172OldRaw"];new=pins["all230NewRaw"]
    need(len(raw)==402 and sum(n.startswith("native/")for n in raw)==92 and sum(n.startswith("raw/")for n in raw)==310 and len(same)==172 and len(new)==230 and not set(same)&set(new) and raw==same|new and same==old["all172OldRaw"],"all402 actual prior corrected raw and literal172 retained old/230 new")
    need(comp["allCurrent402Raw"]==raw and comp["oldAll172SamePathLiteral"]and comp["oldNative92Exact"]and comp["oldBrowser80Exact"]and not comp["differences"]and comp["newOnly230ActualRaw"]==new and comp["currentGuard"]==M(d["receipt.json"]),"all exact prior original comparison")
    need(guard==pins["guardReceipt"] and guard["classification"]=="observed_non_destructive_reversible_local_visibility"and guard["allExact"]and guard["native"]["files"]==92 and guard["browserEvidenceFiles"]==310 and guard["actualTargetLanes"]==2 and guard["noJs"]==2 and all(v["actualTypedDenials"]==13 and v["trustedPointerGuard"]and v["downloads"]==4 for v in guard["views"]),"actual prior native/browser strict receipt")
    need(j==pins["joined"]and j["schema"]=="tria-r87-studio-corrected-joined-v1"and j["newStudioBuild"]and j["allExact"]and j["rawFiles"]==402 and j["actualDesiredLanes"]==2 and j["oldAll172SamePathLiteral"]and j["newOnly230ExactInventory"]and j["receipt"]==M(d["receipt.json"])and j["oldComparison"]==M(d["old-comparison.json"])and j["studio"]==built and j["host"]==src["host"],"exact prior original observed success and mandatory scoped join payload")
    return dict(schema="tria-r87-studio-reused-v1",allExact=True,priorWholeProviderFailureRetained=True,priorStudioScopeActualSuccess=True,newStudioCompileExecuted=False,newStudioObservationExecuted=False,newNativeOracleExecuted=False,all431PriorMembersExact=True,manifest430Exact=True,rawFiles=402,nativeRaw=92,browserRaw=310,oldAll172SamePathLiteral=True,newOnly230ExactInventory=True,actualTypedDenialsEach=13,actualDesiredLanes=2,studioInputs=dict(count=len(inputs["files"]),sha256=inputs["sha256"]),source=dict(helper=head,tree=tree,normalized=N,normalizedTree=NT,priorHelper=V1,priorTree=V1T),currentVerificationHost=dict(runId=int(os.environ["GITHUB_RUN_ID"]),attempt=int(os.environ["GITHUB_RUN_ATTEMPT"]),job=os.environ["GITHUB_JOB"]),priorOrigin=dict(run=pins["run"],job=pins["job"],artifact=pins["artifact"],original=pins["original"],wholeProviderConclusion="failure",actualStudioHardJoin=True,decodedCompleteLog=pins["completeTerminalLog"],independentActualReceipt=pins["independentActualReceipt"]),priorGuard=M(d["receipt.json"]),priorJoin=M(d["corrected-joined.json"]),priorBuild=built,priorManifest=M(d["SHA256SUMS"]))
def main():
    parser=argparse.ArgumentParser();parser.add_argument("phase",choices=["pre","post"]);parser.add_argument("--prior",type=Path,required=True);parser.add_argument("--receipt",type=Path,required=True);a=parser.parse_args();r=Path.cwd().resolve()
    p=r/"scripts/r87-studio-v1-reuse/prior-pins.json";raw=p.read_bytes()
    need(M(raw)==dict(bytes=171761,sha256="fa1d27c4dc0b589142de26bc5dbd463f60779c621da846ea82d3fcdaa151118e"),"exact immutable prior actual member map and independent/terminal pins")
    result=verify(r,a.prior.resolve(),a.phase,J(raw));need(result["currentVerificationHost"]["runId"]>0 and result["currentVerificationHost"]["attempt"]>0,"current actual verifier origin")
    out=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    if a.phase=="pre":
        need(not a.receipt.exists(),"never replace prior exact reuse receipt");a.receipt.parent.mkdir(parents=True,exist_ok=True);a.receipt.write_bytes(out)
    else:need(a.receipt.is_file()and not a.receipt.is_symlink()and a.receipt.read_bytes()==out,"exact immutable pre receipt after Web adoption")
    print(out.decode(),end="")
if __name__=="__main__":main()
