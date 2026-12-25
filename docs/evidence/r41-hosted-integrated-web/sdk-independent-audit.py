#!/usr/bin/env python3
"""Independent parser-only R41 integrated fresh Web SDK artifact verification.
Usage: script ACTUAL_FRESH.zip PRIOR_R40_FRESH.zip EXACT_SOURCE_REPO PROVIDER.json
Provider must pin the successful actual helper, source commit/tree, run/job,
artifact ID, bytes, digest and attempt. No source changes, network, package
install, browser, compiler, Node or WASM execution.
"""
import base64,hashlib,io,json,re,stat,subprocess,sys,tarfile,tempfile,types,zipfile
from pathlib import Path,PurePosixPath
R40="f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9"
R40_ZIP="c94cb25ed6bee875bfe6ee76c4e839df98a48c1877785d8dedbe299be990097a"
R40_REPORT="0cbbeba174c06bb76796952fa8bed9a0204e7ddd70d2b644ca0c3329e4c7b365"
FIX="c43dece92ee56d9ff65f3d7456203fdc7f103ec5efeb8c07a8bf5112e5e50f1a"
GUARD="09d7068240e41043b22c96a81c63e9f8320d7f09286c0ecc11c94cb424085048"
ADAPTED="2739e8a04ab68a04c73a647b888a2e54e2cf5049ae435833b495eccd2cde990a"
MANUAL=[("18e07fb0e3449214a8aeeeb38ad762a128e21ca66fb358484517d9fc171af6cd",448,3648),
("2163c7f195ad5354f966b275d426eb6c28e6f45f76e763f774662068cc19da72",561,3535),
("2bd565009aecaf1427cf44cceb9fc5ee23450ccf248cc708182657302043e60e",784,3312)]
INSTALLED={"installed-transport":14,"installed-r32-disposed":2,"installed-r32-glb":7,"installed-r32-glb-abi":2,
"installed-r33-texture":14,"installed-r34-canvas":2,"installed-r34-orbit":2,"installed-r35-gl2-late":3,
"installed-r35-nearest":3,"installed-r36-css":2,"installed-r36-gpu":2,"installed-r37-animation":7,
"installed-r37-sun-shadow":10,"installed-r38-default-material":4,"installed-r38-legacy-owner":8,
"installed-r38-reentrant-loss-resize":2,"installed-r39-resolver-buffer":4,"installed-r41-geometry-edges":4}
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,why):
    if not v:raise AssertionError(why)
def load(b):return json.loads(b,parse_constant=lambda v:(_ for _ in()).throw(ValueError(v)))
def safe(n):return n==PurePosixPath(n).as_posix()and not n.startswith("/")and ".."not in n.split("/")and "\\"not in n
def exactzip(raw):
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=z.namelist();need(len(names)==len(set(names))and all(safe(n)for n in names),"unique safe ZIP paths")
        need(all(not x.is_dir()and not stat.S_ISLNK(x.external_attr>>16)for x in z.infolist())and z.testzip()is None,"regular files and full CRC")
        files={n:z.read(n)for n in names}
    rows={}
    for line in files["SHA256SUMS"].decode().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  (?:\./)?(.+)",line)
        need(m is not None and safe(m[2])and m[2]not in rows,"unique complete ZIP manifest rows")
        rows[m[2]]=m[1]
    need(set(rows)==set(files)-{"SHA256SUMS"}and all(sha(files[n])==h for n,h in rows.items()),"every full SHA256SUMS row verified")
    return files,{"files":len(files),"manifestRows":len(rows),"manifestSha256":sha(files["SHA256SUMS"]),"bytes":len(raw),"sha256":sha(raw)}
def npm(files):
    report_raw=files["npm/web-package-report.json"];r=load(report_raw)
    tar=files["npm/tria-rs-web-1.0.0.tgz"];need(r["name"]=="@tria-rs/web" and r["version"]=="1.0.0"and r["archiveBytes"]==len(tar)and r["archiveSha256"]==sha(tar),"actual exact npm archive declaration")
    member={}
    with tarfile.open(fileobj=io.BytesIO(tar),mode="r:gz")as t:
        for x in t.getmembers():
            p=x.name.removeprefix("package/");need(x.name=="package/"+p and safe(p),"exact safe npm path")
            if x.isdir():continue
            need(x.isfile()and p not in member,"regular unique npm member");member[p]=t.extractfile(x).read()
    rows={x["path"]:x for x in r["files"]}
    need(len(member)==len(rows)==len(r["files"])==65 and set(member)==set(rows),"actual exact 65 package members")
    need(all(rows[n]=={"path":n,"bytes":len(b),"sha256":sha(b)}for n,b in member.items()),"all npm raw bytes/reported hashes")
    need(sum(map(len,member.values()))==r["unpackedBytes"],"exact unpacked bytes")
    return member,r,report_raw,{"tarBytes":len(tar),"tarSha256":sha(tar),"reportSha256":sha(report_raw),"members":65,"unpackedBytes":r["unpackedBytes"],"toolchain":r["toolchain"]}
def git(repo,*args):return subprocess.check_output(["git","-C",str(repo),*args])
def source_file(repo,commit,path):return git(repo,"show",f"{commit}:{path}")
def binding(files,pkg,repo,source):
    raw=files["wasm/BUILD_BINDING.json"];b=load(raw)
    need(raw==pkg["wasm/BUILD_BINDING.json"]and b["schema"]=="tria-build-input-binding-v1"and b["kind"]=="web"and b["mode"]=="fresh_build","exact actual fresh bound package")
    ins=b["inputs"];outs=b["outputs"]
    need(len(ins["files"])==209 and len(outs)==11,"actual Web209/11 closure")
    need(ins["sha256"]==sha(json.dumps(dict(sorted(ins["files"].items())),separators=(",",":")).encode()),"canonical input digest")
    for path,h in ins["files"].items():need(sha(source_file(repo,source,path))==h,"exact normalized source input "+path)
    for path,h in outs.items():
        need(path.startswith("packages/tria-web/"),"canonical output path");n=path.removeprefix("packages/tria-web/")
        need(sha(files[n])==h and files[n]==pkg[n],"actual exact generated producer/package output "+n)
    stamp=files["wasm/SOURCES.sha256"];need(stamp==pkg["wasm/SOURCES.sha256"],"exact producer/package stamp")
    rows={}
    for line in stamp.decode().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  (.+)",line);need(m and m[2]not in rows,"unique stamp row");rows[m[2]]=m[1]
    need(rows=={**ins["files"],**outs},"combined 209+11 exact checksum stamp")
    inv=load(files["evidence/web-binding-inventory.json"])
    need(inv["mode"]=="fresh_build"and inv["verified_exact_source"]==source and inv["bound_input_sha256"]==ins["sha256"]and inv["inputs"]==209 and inv["outputs"]==11,"actual source-bound inventory")
    # Every non-generated published source/example/metadata path must match
    # normalized source, not a stale compiled package or worktree.
    for n,v in pkg.items():
        if n.startswith("dist/")or n.startswith("wasm/")or "packages/tria-web/"+n in outs:continue
        need(v==source_file(repo,source,"packages/tria-web/"+n),"exact non-generated package source "+n)
    return {"inputFiles":209,"outputFiles":11,"bindingSha256":sha(raw),"inputSha256":ins["sha256"],"stampSha256":sha(stamp),"allSourceInputsActualExact":True}
def uleb(b,i,end):
    value=0;shift=0
    for _ in range(5):
        need(i<end,"truncated Wasm LEB");v=b[i];i+=1;value|=(v&127)<<shift
        if not v&128:need(value<=0xffffffff,"u32 Wasm");return value,i
        shift+=7
    raise AssertionError("overflow Wasm LEB")
def wasm_exports(b):
    need(b[:8]==b"\0asm\x01\0\0\0","actual Wasm module signature")
    i=8;exports={}
    while i<len(b):
        sec=b[i];i+=1;n,i=uleb(b,i,len(b));end=i+n;need(end<=len(b),"complete Wasm section")
        if sec==7:
            count,j=uleb(b,i,end)
            for _ in range(count):
                k,j=uleb(b,j,end);need(j+k+1<=end,"complete Wasm export")
                name=b[j:j+k].decode();j+=k;kind=b[j];j+=1;idx,j=uleb(b,j,end)
                need(name not in exports,"unique export");exports[name]=(kind,idx)
            need(j==end,"complete export section")
        i=end
    return exports
def tap(log,count,plan=None):
    lines=log.decode().splitlines();plan=count if plan is None else plan
    need(lines.count("TAP version 13")==1 and lines.count(f"1..{plan}")==1,"exact TAP top-level plan")
    summary={"tests":count,"suites":0,"pass":count,"fail":0,"cancelled":0,"skipped":0,"todo":0}
    for k,n in summary.items():need([l for l in lines if l.startswith("# "+k+" ")]==[f"# {k} {n}"],"exact TAP summary "+k)
    need(not any(re.match(r"^not ok \d+ - ",l)for l in lines),"no failed TAP test")
    return summary
def adapt(src):
    pairs=[(b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
    need(len(src)==11464 and sha(src)==FIX,"exact original fixture");a=src
    for old,new in pairs:need(a.count(old)==1 and a.count(new)==0,"unique four imports/URLs");a=a.replace(old,new)
    inv=a
    for old,new in reversed(pairs):need(inv.count(new)==1,"unique inverse");inv=inv.replace(new,old)
    need(inv==src and len(a)==11492 and sha(a)==ADAPTED,"exact inverse adapted bytes");return a
def main(argv):
    current,prior,repo,provider=map(Path,argv);meta=load(provider.read_bytes())
    need(meta["conclusion"]=="success"and meta["artifactName"].startswith("tria-r41-clippy-first-fresh-web")and meta["attempt"]>=1,"actual successful exact producer provider")
    source=meta["source"];tree=meta["sourceTree"];helper=meta["head"]
    need((source,tree,helper,meta["helperTree"],meta["artifactName"])==("695afb75262afed5602b714bb01743a6a91108cf","5ba9ce3fabbf25716f429e272d101bc98dfa3422","7a2d91c00746c7471f858328d9e3854d829cbd0f","6080cfdb6ce30d2eac663e0e4fa9d68346ff3606","tria-r41-clippy-first-fresh-web-v3"),"exact authorized v3 producer/guard-only source and helper rather than earlier attempts")
    need(git(repo,"rev-parse",source+"^{tree}").decode().strip()==tree and subprocess.run(["git","-C",str(repo),"merge-base","--is-ancestor",R40,source]).returncode==0,"accepted R40 ancestry, exact normalized source")
    raw=current.read_bytes();need(len(raw)==meta["bytes"]and sha(raw)==meta["sha256"],"single provider artifact outer digest")
    files,zipinv=exactzip(raw);old_raw=prior.read_bytes();need(sha(old_raw)==R40_ZIP and len(old_raw)==5001634,"exact prior actual producer")
    old,old_inv=exactzip(old_raw);old_pkg,old_report,old_rb,prior_npm=npm(old)
    need(sha(old_rb)==R40_REPORT,"actual prior accepted report")
    pkg,report,rb,npm_inv=npm(files)
    need(files["source-commit.txt"].decode().strip()==source,"actual fresh source identity")
    lines=files["evidence/source.txt"].decode().splitlines();need(lines[:4]==[helper,meta["helperTree"],source,tree],"actual helper/producer receipt")
    need(set(files["evidence/helper-paths.txt"].decode().splitlines())=={".github/workflows/ci.yml",meta["workflow"]},"temporary helper-only paths")
    bi=binding(files,pkg,repo,source)
    dist_delta=sorted(n for n in pkg if n.startswith("dist/")and pkg[n]!=old_pkg[n])
    need(set(pkg)==set(old_pkg)and dist_delta==["dist/engine.d.ts","dist/engine.js","dist/engine.js.map","dist/types.d.ts"],"exact R41 emitted SDK delta only")
    need(pkg["dist/images.js"]==old_pkg["dist/images.js"]and pkg["dist/images.js.map"]==old_pkg["dist/images.js.map"]and pkg["dist/asset-transport.js"]==old_pkg["dist/asset-transport.js"],"prior R39/R40 exact unchanged runtime emission")
    need(b"edges(id: GeometryId, angleRadians?: number): GeometryId;"in pkg["dist/engine.d.ts"]and b" | HTMLVideoElement | VideoFrame;"in pkg["dist/types.d.ts"],"actual public installed declaration, retained VideoFrame")
    e=lambda n:files["evidence/"+n];j=lambda n:load(e(n))
    raw_receipt=j("r41-edges-raw-exports.json")["rows"];need(len(raw_receipt)==2,"two actual fresh raw module smoke rows")
    raw_rows=[]
    for i,suffix in enumerate(("","_gpu")):
        m="tria_wasm"+suffix
        full=pkg[f"wasm/{m}_bg.wasm"];exports=wasm_exports(full)
        need(exports.get("triaengine_geometry_edges",(None,))[0]==0 and b"geometry_edges(id: number, angle_radians: number): number;"in pkg[f"wasm/{m}.d.ts"]and b"geometry_edges("in pkg[f"wasm/{m}.js"],"actual raw module export/declaration/glue")
        row=raw_receipt[i]
        need(row["entry"]==("base"if i==0 else"asset-module")and row["module"]==f"./wasm/{m}_bg.wasm"and row["wasmBytes"]==len(full)and row["wasmSha256"]==sha(full),"actual raw module bytes same packed binding")
        need(row["rawExport"]=="triaengine_geometry_edges"and row["sourceInfo"]==[4,6,-1,-1,0,1,1,0]and row["lineInfo"]==[8,8,-1,-1,0,1,1,0]and row["ids"]==list(range(row["ids"][0],row["ids"][0]+3))and row["exactF64Rejections"]==5 and all(row[k]is True for k in ("nonTriangleRejected","retiredRejected","snapshotSurvivesSourceRemoval","priorStateUnchanged")),"actual direct raw f64/outline/ownership controls")
        raw_rows.append({"entry":row["entry"],"bytes":len(full),"sha256":sha(full),"exportIndex":exports["triaengine_geometry_edges"][1]})
    host=e("r41-host-raw-geometry-edges.log").decode()
    expected_names={"geometry::tests::r41_edges_are_independent_local_border_and_crease_geometry","geometry::tests::r41_edges_reject_before_geometry_allocation_or_scene_mutation"}
    need(set(re.findall(r"(?m)^test (geometry::tests::r41_edges_\w+) \.\.\. ok\s*$",host))==expected_names and len(re.findall(r"(?m)^test geometry::tests::r41_edges_\w+ \.\.\. ok\s*$",host))==2,"actual two native raw tests")
    need(re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",host)==[("2","0","0","0","70")],"exact native actual count")
    for name in ("r35-host-raw-nearest.log","r40-host-raw-secondary-uv.log"):
        need(re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",e(name).decode())==[("1","0","0","0","71")],"retained exact host fixture "+name)
    aggregate=tap(e("sdk.log"),358,342);installed_counts={n:tap(e(n+".log"),c)for n,c in INSTALLED.items()};need(sum(INSTALLED.values())==92,"92 actual installed tests")
    src=source_file(repo,source,"packages/tria-web/test/r41-geometry-edges.test.mjs")
    g=source_file(repo,source,"scripts/verify-r41-geometry-edges.py");need(sha(g)==GUARD,"exact corrected guard")
    module=types.ModuleType("guard");exec(compile(g,"r41-geometry-edges-guard.py","exec"),module.__dict__)
    a=adapt(src);need(a==e("installed-r41-geometry-edges.test.mjs"),"exact actual installed fixture adaptation")
    ar=j("installed-r41-geometry-edges-adaptation.json");need(ar["archiveSha256"]==report["archiveSha256"] and ar["sourceSha256"]==sha(src)and ar["adaptedSha256"]==sha(a) and ar["inverseExact"]is True and ar["literalReplacements"]==4 and ar["installedMembers"]==65,"actual installed adaptation receipt")
    res=j("installed-r41-geometry-edges-resolution.json")["rows"]
    expected={"@tria-rs/web":"dist/index.js","@tria-rs/web/gpu":"dist/gpu.js","@tria-rs/web/wasm/tria_wasm_bg.wasm":"wasm/tria_wasm_bg.wasm","@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm":"wasm/tria_wasm_gpu_bg.wasm"}
    need(len(res)==4 and {r["specifier"]:r["member"]for r in res}==expected and all(r["bytes"]==len(pkg[r["member"]])and r["sha256"]==sha(pkg[r["member"]])for r in res),"actual package resolution exact four members")
    runtime=[]
    for label in ("focused-r41-geometry-edges","installed-r41-geometry-edges"):
        log=e(label+".log");rc=int(e(label+".exit"))
        result=module.runtime(log.decode(),rc)
        receipt={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False};receipt.update(result,logSha256=sha(log))
        need(module.jsonbytes(receipt)==e(label+"-receipt.json")and receipt["classification"]=="no_gap_observed"and receipt["targetPass"]is True and rc==0 and receipt["fullRgbaBuffers"]==14,"actual strict independent corrected runtime receipt "+label)
        for i in (0,2):
            manual,target=result["witnesses"][i:i+2]
            need([(manual[k]["sha256"],manual[k]["red"],manual[k]["black"])for k in ("manual","diagonal","filled")]==MANUAL,"retained exact original actual manual RGBA controls")
            need(all(target[k]["sha256"]==MANUAL[0][0]for k in ("before","actual","unchanged","snapshot")),"actual exact new derived line vs independent reference")
        runtime.append(receipt)
    need(runtime[0]["witnesses"]==runtime[1]["witnesses"],"source and installed entire actual witness equality")
    pref="evidence/installed-r41-geometry-edges-types/"
    compiler={n.removeprefix(pref):v for n,v in files.items()if n.startswith(pref)}
    need(len(compiler)==29,"complete actual strict compiler files")
    with tempfile.TemporaryDirectory()as tmp:
        dst=Path(tmp)
        for n,b in compiler.items():need(safe(n)and "/"not in n,"safe compiler receipt");(dst/n).write_bytes(b)
        tr=module.types(dst);trc=int(e("installed-r41-geometry-edges-types.exit"))
        need(tr["classification"]=="no_gap_observed"and trc==0 and [r["exit"]for r in tr["cases"]]==[0,0,2,0,0,2],"actual independent installed strict declaration result")
    runner={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False}; runner.update(tr)
    need(module.jsonbytes(runner)==compiler["run-summary.json"]==e("installed-r41-geometry-edges-types.log"),"actual original type runner byte identical")
    type_receipt={**runner,"originalExit":trc}
    need(module.jsonbytes(type_receipt)==e("installed-r41-geometry-edges-types-receipt.json"),"actual independent type receipt byte identical")
    # Retained historical R39 ownership check independently, not just counts.
    rg=source_file(repo,source,"scripts/verify-r39-custom-resolver-buffer-ownership.py");rmod=types.ModuleType("r39guard");exec(compile(rg,"r39-guard.py","exec"),rmod.__dict__)
    old_rows=[]
    for label in ("focused-r39-resolver-buffer","installed-r39-resolver-buffer"):
        log=e(label+".log");rc=int(e(label+".exit"));r=rmod.classify(log.decode(),rc);old_rows.append(r)
        wanted={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False};wanted.update(r,logSha256=sha(log))
        need(load(e(label+"-receipt.json"))==wanted and r["classification"]=="no_gap_observed"and r["returnedBytesTotal"]==72 and r["witnesses"][3]["rawAttempts"]==0,"retained actual prior R39 resolver")
    need(old_rows[0]["witnesses"]==old_rows[1]["witnesses"],"retained exact source/installed prior ownership")
    prior_post=j("installed-r39-post-inventory.json")
    post=j("installed-r41-post-inventory.json")
    need(prior_post["installedMembers"]==65 and prior_post["sameAllBytesAfterAll88NodeCasesAndSixTypeCompilerCases"]is True,"retained prior checkpoint")
    need(post["installedMembers"]==65 and post["sameAllBytesAfterAll92NodeCasesAndTwelveNamedTypeCompilerCases"]is True and post["sourceAndInstalledR41WitnessesExact"]is True and post["newR41NodeCases"]==4 and post["newR41NamedTypeCases"]==6 and post["newR41PublicDeclarationResolutionRows"]==12 and post["archiveSha256"]==report["archiveSha256"],"actual package65 post all owner controls")
    return dict(schema=1,scope="Independent original fresh package/archive parser-only verification of actual hosted SDK and native raw edges, both CPU module entries; no browser or hardware GPU claim, no runtime rerun",
        provider=meta,archive=zipinv,priorArchive=old_inv,npm=npm_inv,priorNpm=prior_npm,binding=bi,exactTsDistDelta=dist_delta,rawAbi=raw_rows,
        nativeTests=sorted(expected_names),sourceSdk=aggregate,installedTests=sum(INSTALLED.values()),installedPerTest=installed_counts,
        priorR39ResolverReplayed=True,priorR40ImageEmissionExact=True,actualFocusedSource=runtime[0],actualInstalled=runtime[1],
        actualStrictInstalledTypes=type_receipt,packagePost=post,allExact=True)
if __name__=="__main__":
    try:print(json.dumps(main(sys.argv[1:]),indent=2))
    except Exception as ex:print(json.dumps({"allExact":False,"error":str(ex)or type(ex).__name__},indent=2));raise
