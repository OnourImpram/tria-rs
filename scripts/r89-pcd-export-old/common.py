#!/usr/bin/env python3
"""R89 native/Web PCD old proof; immutable source and complete actual evidence."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
SCOPE="scripts/r89-pcd-export-old"
BASE="6ed7ff8397fcfb49ac061867947e83d28545a8fa"
BASE_TREE="44542958b40ee8b7e568b28ce1d5b079bb2ef201"
CAN="d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8"
CAN_TREE="a138bd11f7e29c1367d6334f38cf85deaedae2f7"
SHARED_VERIFIER="scripts/r89-sdk-visibility-snapshot-old/verify-prior-fresh.py"
SHARED_VERIFIER_SHA="1302b1b25a363e0d33416c0aa59186e435e1cd4cdb71f2bd68ab95c986f329c6"
PRIOR_PREFIX="dist/r88-combined-fresh-web"
GEOM="crates/tria-wasm/src/geometry.rs"
GRAPH="crates/tria-wasm/src/graph.rs"
CONTROL=b"\n#[cfg(test)]\nmod r89_pcd_export_controls;\n"
DESIRED=b"\n#[cfg(test)]\nmod r89_pcd_export_tests;\n"
GRAPH_ADDED=b"\n#[cfg(test)]\nmod r89_visibility_snapshot_controls;\n#[cfg(test)]\nmod r89_visibility_snapshot_tests;\n"
GRAPH_DESIRED=b"#[cfg(test)]\nmod r89_visibility_snapshot_tests;\n"
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def status(r):return git(r,"status","--porcelain","--untracked-files=all")
def files(root):
    result={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe evidence member "+str(p))
        if p.is_file():result[p.relative_to(root).as_posix()]=p.read_bytes()
        else:need(p.is_dir(),"unsafe evidence file type")
    need(len(result)==len({n.casefold()for n in result}),"casefold distinct raw members")
    return result
def capture(out,n,argv,cwd):
    argv=list(map(str,argv));env={**os.environ,"CARGO_TERM_COLOR":"never","CARGO_INCREMENTAL":"0","PYTHONDONTWRITEBYTECODE":"1"}
    x=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,check=False)
    b,e,c=x.stdout,x.stderr,x.returncode
    (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(str(c)+"\n")
    dump(out/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=c))
    return b,e,c
def finalize(out,lane):
    dump(out/"manifest.json",dict(scope="R89 bounded ordinary binary PCD export old "+lane+" genuine or partial",files={n:M(b)for n,b in files(out).items()if n!="manifest.json"}))
def source(r):
    p=load((r/SCOPE/"source-pins.json").read_bytes())
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(p["canonical"]==CAN and p["canonicalTree"]==CAN_TREE and p["acceptedMain"]==BASE and p["acceptedMainTree"]==BASE_TREE,"exact bound R89 canonical and accepted R88 main")
    need(git(r,"show","-s","--format=%P",head).decode().strip()==CAN and git(r,"show","-s","--format=%P",CAN).decode().strip()==BASE and git(r,"rev-parse",CAN+"^{tree}").decode().strip()==CAN_TREE and git(r,"rev-parse",BASE+"^{tree}").decode().strip()==BASE_TREE,"exact sole helper/canonical/base ancestry")
    need(p["acceptedMainQuality"]==dict(run=52392274954,conclusion="success",independentSdkReceipt=dict(bytes=38326,sha256="989338c613ded341e31172cf9238565c134f6667777c2b11d308fb6b0d863fa3")),"exact accepted R88 main quality")
    need(not status(r),"clean immutable checkout before owner commands")
    need(len(p["fixtures"])==10 and all(M((r/n).read_bytes())==v and (r/n).read_bytes()==direct(r,CAN,n)==direct(r,head,n)for n,v in p["fixtures"].items()),"all ten immutable scoped test-only owner paths")
    geom=direct(r,BASE,GEOM);graph=direct(r,BASE,GRAPH);new_geom=direct(r,CAN,GEOM);new_graph=direct(r,CAN,GRAPH)
    need(new_geom==geom+CONTROL+DESIRED and M(geom)==p["baseGeometry"] and M(graph)==p["baseGraph"] and M(new_graph)==p["canonicalGraph"],"only exact owner fixture cfg and exact independent SDK graph registration")
    need(new_graph==graph+GRAPH_ADDED and M(GRAPH_ADDED)==p["canonicalGraphSuffix"],"sole exact independent fixture suffix projected; no product")
    need(all(M(direct(r,BASE,n))==v and (r/n).read_bytes()==direct(r,BASE,n)==direct(r,CAN,n)for n,v in p["retainedInputs"].items()),"literal retained source and prior file routes")
    proof=dict(head=head,tree=tree,canonical=CAN,canonicalTree=CAN_TREE,acceptedMain=BASE,acceptedMainTree=BASE_TREE,fixtures=p["fixtures"],retainedInputs=p["retainedInputs"],baseGeometry=p["baseGeometry"],baseGraph=p["baseGraph"],canonicalGraph=p["canonicalGraph"],canonicalGraphSuffix=p["canonicalGraphSuffix"],acceptedMainQuality=p["acceptedMainQuality"])
    return p,proof
def guard(r):
    p=r/"scripts/verify-r89-pcd-export.py";g={"__name__":"frozen_r89_pcd_guard"}
    exec(compile(p.read_bytes(),str(p),"exec"),g);return g
def missing_observation(b,e,c,lane):
    # The complete Cargo JSON stdout and Cargo stderr are always retained as
    # actual raw. The frozen text guard replays only the literal rendered
    # compiler diagnostic, joined to the actual Cargo stderr; this is not
    # relabeled raw executable stdout.
    need(c==101,"actual compiler failure")
    rs=[load(line)for line in b.splitlines()];need(rs and rs[-1]==dict(reason="build-finished",success=False),"actual failed compilation record")
    need(all(x.get("reason")in ("compiler-artifact","compiler-message","build-script-executed","build-finished")for x in rs),"only compiler/build evidence, no executed tests")
    es=[x["message"]for x in rs if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    coded=[x for x in es if x["code"]is not None];uncoded=[x for x in es if x["code"]is None]
    want="E0432"if lane=="core"else"E0599"
    need(len(coded)==1 and coded[0]["code"]["code"]==want and (not uncoded or len(uncoded)==1 and uncoded[0]["message"]=="aborting due to 1 previous error"),"sole expected actual numbered compiler error")
    m=coded[0];primary=[x for x in m["spans"]if x["is_primary"]]
    need(len(primary)==1 and isinstance(m["rendered"],str),"complete actual single primary diagnostic")
    diag=dict(lane=lane,cargoJson=M(b),cargoStderr=M(e),actualExit=c,compilerMessage=m,uncoded=uncoded,primary=primary)
    rendered=m["rendered"].encode()+e
    return diag,rendered
def shared_prior(r,prior):
    p=r/SHARED_VERIFIER;need(H(p.read_bytes())==SHARED_VERIFIER_SHA,"literal shared prior verifier")
    g={"__name__":"r89_pcd_shared_prior","__file__":str(p)};sys.path.insert(0,str(p.parent))
    try:exec(compile(p.read_bytes(),str(p),"exec"),g);v=g["verify"](r,prior)
    finally:sys.path.pop(0)
    need(v["allExact"] is True and v["acceptedMainCanonicalIdentityExact"] is True and v["priorRawMembers"]==94 and len(v["priorPackageFiles"])==70,"exact shared prior all94/70 and main")
    return v
