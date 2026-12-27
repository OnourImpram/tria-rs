"""R80 old actual: direct test/helper ancestry and reuse exact verified accepted-main Pages.
No Studio WASM build; actual selected native CPU oracle and browser run separately.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
import argparse,gzip,base64,json,re,subprocess,tarfile,sys,os
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
def fp(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    with p.open("rb") as q:return {"bytes":p.stat().st_size,"sha256":__import__("hashlib").file_digest(q,"sha256").hexdigest()}
def strict(b):
    def pairs(xs):
        o={}
        for k,v in xs:assert k not in o,k;o[k]=v
        return o
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def safe(n):
    p=PurePosixPath(n);assert n and not p.is_absolute() and ".." not in p.parts and p.as_posix()==n,n
    return p
def files(r):
    out={}
    assert r.is_dir() and r.resolve()==r
    for x in r.rglob("*"):
        assert not x.is_symlink() and x.resolve()==x,x
        if x.is_dir():continue
        n=x.relative_to(r).as_posix();safe(n);assert n not in out;out[n]=fp(x)
    return out
def proof(a):
    T,B,P,E,O,D,F=map(lambda p:p.resolve(),(a.test_source,a.build_source,a.pages,a.evidence,a.origin,a.deploy_download,a.browser_download))
    o=strict(O.read_bytes());assert o["schema"]=="tria-r80-studio-build-origin-v1" and o["mode"]=="reused_verified_main_pages"
    ct,tt=git(T,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines();bc,bt=git(B,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    assert all(re.fullmatch("[0-9a-f]{40}",x) for x in (ct,tt,bc,bt))
    assert ct==os.environ["GITHUB_SHA"]==git(T,"rev-parse","HEAD").decode().strip()
    assert not git(T,"status","--porcelain","--untracked-files=no") and not git(B,"status","--porcelain","--untracked-files=no")
    assert o["source"]=={"commit":bc,"tree":bt}
    # The accepted checkout is shallow; raw immutable commit headers retain ordered parents.
    parents=[x.split()[1] for x in git(B,"cat-file","-p","HEAD").decode().split("\n\n",1)[0].splitlines() if x.startswith("parent ")]
    assert parents==o["acceptedParents"]==["8fd6b8092151333c07eede2b0e9185e54edaaa2d","d356a2dccc2e3958cf548f953f3e53f3b37dd589"]
    test=o["canonicalTest"];tc,ttest=test["commit"],test["tree"]
    assert git(T,"rev-parse","HEAD^","HEAD^^","HEAD~2^{tree}").decode().splitlines()==[tc,bc,bt]
    assert git(T,"rev-parse",tc+"^{tree}").decode().strip()==ttest
    assert git(T,"show","-s","--format=%P",ct).decode().split()==[tc]
    assert git(T,"show","-s","--format=%P",tc).decode().split()==[bc]
    # Root pins this complete global helper manifest and verifies every listed
    # file before this independent owner gate. Derive the exact all-added delta
    # from those same manifest paths; no provisional path inventory is assumed.
    pins_path="scripts/r80-hosted/helper-pins.sha256";workflow_path=".github/workflows/r80-old-evidence.yml"
    assert o["helperPaths"]=={"manifest":pins_path,"workflow":workflow_path}
    pin_rows=(T/pins_path).read_text().splitlines();pin_names=[]
    for row in pin_rows:
        h,n=row.split("  ",1);assert re.fullmatch("[0-9a-f]{64}",h);safe(n);assert H((T/n).read_bytes())==h
        pin_names.append(n)
    assert pin_names and pin_names==sorted(set(pin_names)) and pins_path not in pin_names and workflow_path not in pin_names
    delta=git(T,"diff","--name-status","--no-renames",tc,ct).decode().splitlines()
    assert delta==["A\t"+n for n in sorted(pin_names+[pins_path,workflow_path])]
    for name,row in o["frozenTest"].items():
        safe(name);raw=(T/name).read_bytes();assert pair(raw)==row and raw==git(T,"show",tc+":"+name)==git(T,"show","HEAD:"+name),name
    for name,row in o["acceptedSource"].items():
        safe(name);raw=(B/name).read_bytes();assert pair(raw)==row and raw==git(B,"show","HEAD:"+name),name
    assert o["compileOrigin"]["job"]=="build" and o["compileOrigin"]["runId"]!=int(os.environ["GITHUB_RUN_ID"])
    assert type(o["compileOrigin"]["runId"]) is int and o["compileOrigin"]["runId"]>0 and type(o["compileOrigin"]["attempt"]) is int and o["compileOrigin"]["attempt"]>0
    provider=o["acceptedProvider"];assert provider["buildResult"]==provider["deployResult"]=="success" and provider["runId"]==o["compileOrigin"]["runId"] and provider["attempt"]==o["compileOrigin"]["attempt"]
    for key in ("buildJobId","deployJobId","deploymentArtifactId","browserArtifactId"):
        assert type(provider[key]) is int and provider[key]>0
    assert (provider["runId"],provider["buildJobId"],provider["deployJobId"],provider["deploymentArtifactId"],provider["browserArtifactId"])==(52096064224,161085835526,161090401048,17971306966,17971247175)
    assert provider["liveExactPaths"]==36 and provider["browserExactMembers"]==1031 and provider["deploymentExactMembers"]==37
    for key in ("deploymentOriginal","browserOriginal","liveReceipt","independentMainReceipt"):
        assert type(provider[key]["bytes"]) is int and provider[key]["bytes"]>0 and re.fullmatch("[0-9a-f]{64}",provider[key]["sha256"])
    assert files(D)=={"artifact.tar":o["deploymentTar"]},files(D)
    assert files(F)==o["browserMembers"] and len(o["browserMembers"])==1031
    bb=(F/"studio-pages.build.json").read_bytes();assert pair(bb)==o["browserMembers"]["studio-pages.build.json"]
    binding=strict(bb);assert binding["schema"]=="tria-build-input-binding-v1" and binding["kind"]=="studio" and binding["mode"]=="fresh_build"
    names=set(git(B,"ls-tree","-r","--name-only","HEAD").decode().splitlines());sys.path.insert(0,str(B/"scripts"))
    from artifact_inputs import input_snapshot,verify_binding
    from package import validate_studio,STUDIO
    from build_pages import collect_pages_static,validate_landing,verify_output
    snap=input_snapshot(B,names,"studio");assert len(snap["files"])==242 and snap==binding["inputs"] and snap["sha256"]==o["studio"]["inputSha256"]
    for name,h in snap["files"].items():assert H(git(B,"show","HEAD:"+name))==H((B/name).read_bytes())==h,name
    static=collect_pages_static(B,names);assert len(static)==35 and validate_landing(static)==set(o["deploymentMembers"]) and len(o["deploymentMembers"])==37
    # Extract exact authenticated prior inner TAR without following links or writing over existing files.
    if a.phase=="pre":assert not P.exists() and not a.binding.exists();P.mkdir()
    extracted={}
    with tarfile.open(D/"artifact.tar","r:") as tf:
        seen_dirs=set()
        for m in tf:
            name=m.name.removeprefix("./").rstrip("/")
            if not name:
                assert m.isdir() and m.name in (".","./");continue
            safe(name)
            if m.isdir():
                assert name not in seen_dirs;seen_dirs.add(name);continue
            assert m.isfile() and m.isreg() and name not in extracted and name in o["deploymentMembers"]
            assert m.size==o["deploymentMembers"][name]["bytes"]
            f=tf.extractfile(m);assert f is not None;raw=f.read();assert pair(raw)==o["deploymentMembers"][name];extracted[name]=pair(raw)
            p=P/name
            if a.phase=="pre":p.parent.mkdir(parents=True,exist_ok=True);assert not p.exists();p.write_bytes(raw)
            else:assert p.read_bytes()==raw
    assert extracted==o["deploymentMembers"] and files(P)==extracted
    verify_output(static,P,validate_landing(static))
    studio=P/"studio/index.html";embed=validate_studio(studio);verify_binding(B,names,"studio",binding,{STUDIO:studio})
    assert embed==binding["embedded_wasm_sha256"]
    built={**fp(studio),"bindingSha256":H(bb),"bindingBytes":len(bb),"embeddedWasmSha256":embed,"inputCount":len(snap["files"]),"inputSha256":snap["sha256"]}
    assert built==o["studio"],built
    if a.phase=="pre":a.binding.write_bytes(bb)
    else:assert a.binding.read_bytes()==bb
    host={"commit":ct,"tree":tt,"buildCommit":bc,"buildTree":bt,"runId":int(os.environ["GITHUB_RUN_ID"]),"attempt":int(os.environ["GITHUB_RUN_ATTEMPT"]),"job":os.environ["GITHUB_JOB"]}
    assert host["runId"]>0 and host["attempt"]>0 and host["job"]=="studio-old"
    expected=E/"expected-host.json"
    if a.phase=="pre":expected.write_text(json.dumps(host,sort_keys=True,indent=2)+"\n")
    else:assert strict(expected.read_bytes())==host
    return {"allExact":True,"source":host,"canonicalTest":test,"helperDelta":delta,"priorProvider":provider,"reusedStudio":built,"oldPagesMembers":37,"oldBrowserMembers":1031,"exactDirectStudioInputs":242,"newStudioWasmBuild":False,"origin":pair(O.read_bytes()),"observationPhase":a.phase}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase",choices=("pre","post"),required=True)
    for n in ("test-source","build-source","pages","evidence","origin","deploy-download","browser-download","binding"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(proof(a),sort_keys=True,indent=2))
