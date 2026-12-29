#!/usr/bin/env python3
"""Pure exact old failed Web replay and conditional GPU strict-only carry."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b));C=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
P="scripts/r96-corrected-web-v2-root/"
E="dist/r96-combined-fresh-web/"
GPU_NAMES=[E+"gpu-clippy.log",E+"gpu-clippy.exit",E+"gpu-clippy-tee.exit"]
BASE="d7da43f150bd43a88bb3b0325ce34152840814c6";NORM="b05e8f90a4636aa6d782eca81d97be64c9bf6cf1";NT="34b96b47441748cd727ce4971a61f3b81d351295";EFFECTIVE="dff4ae3c450fe720b00cd44704f75eb77713b121";ET="8620ec05226c11c6ca722bcf8af1b8a7c0b1b76a";V1="67e0e4b6fa0b278fb00df33acc692b84e36b669f";V1T="2c345ea2a3f81cf00e3609936fe30a008aed2d7a"
def need(v,msg):
    if not v:raise ValueError(msg)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:
            need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,c,n):return git(r,"show",c+":"+n)
def source_gate(r,p):
    e=p["effectiveFixtureOnly"]
    need(e["originalNormalized"]==[NORM,NT]and e["effective"]==[EFFECTIVE,ET]and e["originalCorrectedHelper"]==[V1,V1T],"exact prior and effective source identity")
    need(git(r,"show","-s","--format=%T %P",V1).decode().strip()==V1T+" "+NORM and git(r,"show","-s","--format=%T %P",EFFECTIVE).decode().strip()==ET+" "+NORM,"separate genuine V1 helper and exact effective fixture-only sibling")
    q=load((r/P/"fixture-only-map.json").read_bytes());need(q["base"]==NORM and q["baseTree"]==NT and q["files"]==e["files"]and q["patch"]==M((r/P/"fixture-only.patch").read_bytes())and q["independentNative"]==e["priorCorrectedNativeIndependent"],"exact four fixture lines and admitted native proof")
    need(e["priorV1IndependentPartial"]==M((r/P/"shared-v1.partial.actual.json").read_bytes())==dict(bytes=6932,sha256="9c0f965fad9593ed3211c7cac59d03f4439c99a11a2967de5e39a747b2e0f602"),"exact genuine failed V1 independent archive map")
    need(sorted(q["files"])==git(r,"diff","--name-only",NORM,EFFECTIVE).decode().splitlines() and len(q["files"])==4,"only four explicit test-only source changes")
    for n,v in q["files"].items():
        a=direct(r,NORM,n);b=direct(r,EFFECTIVE,n)
        old=v["old"].encode()+b"\n";new=v["new"].encode()+b"\n"
        need(M(a)==v["before"] and M(b)==v["after"] and a.count(old)==b.count(new)==1 and a.replace(old,new,1)==b and b.replace(new,old,1)==a and b==direct(r,"HEAD",n)==(r/n).read_bytes(),"exact one fixture line forward/inverse "+n)
    return q
def verify_origin(r,p):
    source_gate(r,p)
    q=load((r/P/"shared-v1.partial.actual.json").read_bytes())
    need(q["allPartialExact"]and [q[k]for k in ("run","job","artifact","wholeConclusion","archiveMembers","helper","helperTree","normalized")]==[52626547572,162854000096,18189607672,"failure",19,V1,V1T,NORM],"whole failure preserved and prior exact provider and source identity")
    need(q["original"]==dict(bytes=3031871,sha256="5ac1f5eb9f159caba01304ca35c4c10f96e2c38997e2a668fe647c2e26481c7b")and q["log"]==dict(bytes=162275,sha256="db74e93a99778ce8cf48fda0cfaf5dcb50a079cc48b6b5f5f033e19e21390085"),"exact independently captured compressed outer and full provider log pins")
    need([q[k]for k in ("actualGpuStrictExit","actualStandaloneFmtExit","actualStandaloneClippyExit")]==[0,0,101]and all(q[k]for k in ("actualPriorPreflightSuccess","actualOwnerSourceSkipped","actualOwnerInstalledSkipped","actualCanonicalPackSkipped","noFreshGeneratedBytes","noSourceSdkRun","noInstalledRun","noNewTsRun"))and set(q["actualProducerSkipped"])=={"BUILD","DEPENDENCY","PACK","RESOURCE","SDK","VTK","VTKOLD"},"only GPU strict complete; entire Web producer/owner skipped")
    prior=Path(os.environ["RUNNER_TEMP"])/"r96-web-v1-original"
    files={}
    for a in sorted(prior.rglob("*")):
        need(not a.is_symlink(),"no original expanded symlink")
        if a.is_file():files[a.relative_to(prior).as_posix()]=a.read_bytes()
    need(len(files)==19 and len({n.casefold()for n in files})==19 and {n:M(b)for n,b in files.items()}==q["rawMembers"],"all19 original expanded member bytes exact to independent raw ZIP map")
    need(files[E+"gpu-clippy.exit"]==files[E+"gpu-clippy-tee.exit"]==files[E+"standalone-fmt.exit"]==files[E+"standalone-fmt-tee.exit"]==files[E+"standalone-clippy-tee.exit"]==b"0\n" and not files[E+"standalone-fmt.log"] and files[E+"standalone-clippy.exit"]==b"101\n","exact actual old successes and standalone failure")
    lines=files[E+"standalone-clippy.log"].decode().splitlines()
    need([l for l in lines if l.startswith("error:")]==["error: using `chunks_exact` with a constant chunk size"]*2+["error: could not compile `tria-wasm` (lib test) due to 2 previous errors"],"exact original two observed lint failures only")
    need([x["path"]for x in q["actualStandaloneClippyDiagnostics"]]==["crates/tria-wasm/src/geometry/r96_vtk_import_controls.rs","crates/tria-wasm/src/graph/r96_resource_uses_controls.rs"],"actual two, not proactive pair")
    for n,v in q["priorGeneratedAllTenLiteral"].items():
        need(M(files[n])==v and files[n]==direct(r,BASE,n)==direct(r,NORM,n)==direct(r,EFFECTIVE,n)==direct(r,V1,n),"old prior generated NOT current compiler bytes "+n)
    need(len(q["priorGeneratedAllTenLiteral"])==10,"exact old tracked ten generated")
    gp=p["gpuAllTargetClosure"];need(gp["count"]==416 and len(gp["files"])==416 and gp["sha256"]==H(C(gp["files"]))=="04ec8219682719395f03e6c50e26e72e765b726df2e15b30a0eadd42c4546f45","exact independent conservative GPU all-target closure")
    sys.path.insert(0,str(r/"scripts"));from artifact_inputs import cargo_inputs
    names=set(git(r,"ls-tree","-r","--name-only",EFFECTIVE).decode().splitlines())
    req={n for n in names if n.startswith("crates/tria-wgpu/")or n.startswith(".cargo/") or n.endswith("/.cargo/config.toml")or n.endswith("/.cargo/config")}|set(gp["requiredRoot"])
    inputs=cargo_inputs(r,names,gp["entry"],req)
    need(set(gp["files"])==inputs and not inputs&set(p["effectiveFixtureOnly"]["files"]),"whole independent GPU all-target membership unchanged and no fixture overlap")
    for n,v in gp["files"].items():need(H(direct(r,NORM,n))==H(direct(r,EFFECTIVE,n))==H(direct(r,V1,n))==H(direct(r,"HEAD",n))==H((r/n).read_bytes())==v,"literal direct unchanged GPU input "+n)
    need(b"Finished "in files[E+"gpu-clippy.log"]and b"error:"not in files[E+"gpu-clippy.log"],"actual prior strict raw pass")
    return q,files
def expected_receipt(r,p,q):
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    return dict(schema="tria-r96-corrected-web-v2-gpu-strict-carry-v1",allExact=True,priorActual=dict(run=q["run"],job=q["job"],artifact=q["artifact"],wholeConclusion="failure",original=q["original"],log=q["log"],helper=V1,helperTree=V1T,independentPartial=p["effectiveFixtureOnly"]["priorV1IndependentPartial"],actualGpuStrictExit=0,actualStandaloneClippyExit=101),currentSource=dict(helper=head,helperTree=tree,effective=EFFECTIVE,effectiveTree=ET,originalNormalized=NORM,originalNormalizedTree=NT),gpuAllTargetClosure=dict(count=416,sha256=p["gpuAllTargetClosure"]["sha256"]),all19OriginalExpandedMembersExact=True,originalMemberMap=q["rawMembers"],allTenPriorGeneratedLiteralNotCurrent=True,carriedGpuFiles={Path(n).name:q["rawMembers"][n]for n in GPU_NAMES},explicitOriginalStandaloneFailurePreserved=True,priorV1NoFreshProducer=True,newGpuStrictRunExecuted=False,noPriorGeneratedPromoted=True,priorCompressedOuterNotReread=True)
def verify_carried(r,out,p):
    q,files=verify_origin(r,p);w=expected_receipt(r,p,q)
    need(load((out/"gpu-strict-carried-v1.json").read_bytes())==w,"literal prior scoped carry receipt")
    for n in GPU_NAMES:need((out/Path(n).name).read_bytes()==files[n],"exact copied actual GPU strict prior raw "+n)
    return w
def main():
    r=Path.cwd().resolve();out=r/E;p=load((r/"scripts/r96-fresh-host-v2/source-pins.json").read_bytes());mode=sys.argv[1]
    if mode=="hydrate":
        q,files=verify_origin(r,p);need(not out.exists(),"new isolated current output before strict hydration")
        out.mkdir(parents=True)
        for n in GPU_NAMES:(out/Path(n).name).write_bytes(files[n])
        w=expected_receipt(r,p,q);(out/"gpu-strict-carried-v1.json").write_text(json.dumps(w,sort_keys=True,indent=2)+"\n")
        print(json.dumps(verify_carried(r,out,p),sort_keys=True))
    elif mode=="source-only":
        source_gate(r,p);print("exact effective V2 four-fixture source only")
    else:raise ValueError("hydrate/source-only")
if __name__=="__main__":main()
