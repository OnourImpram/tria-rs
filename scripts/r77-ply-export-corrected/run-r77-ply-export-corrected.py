#!/usr/bin/env python3
"""R77 corrected bounded local PLY export: immutable old receipts, actual native and one canonical Web producer."""
import argparse, hashlib, json, os, re, subprocess, sys, tarfile
from pathlib import Path
import runpy
def req(v,m):
    if not v: raise ValueError(m)
def sha(b): return hashlib.sha256(b).hexdigest()
def meta(b): return dict(bytes=len(b),sha256=sha(b))
def uniq(pairs):
    d={}
    for k,v in pairs:
        req(k not in d,"duplicate JSON key");d[k]=v
    return d
def parse(b): return json.loads(b,object_pairs_hook=uniq)
def rawjson(v): return (json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
def dump(p,v): p.write_bytes(rawjson(v))
def canon(v): return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def git(r,*a): return subprocess.check_output(["git","-C",str(r),*a])
def show(r,c,n): return git(r,"show",c+":"+n)
def capture(out,n,argv,cwd):
    argv=[str(x) for x in argv]
    try:p=subprocess.run(argv,cwd=cwd,capture_output=True,check=False);rc,b,e=p.returncode,p.stdout,p.stderr
    except OSError as x:rc,b,e=127,b"",str(x).encode()
    (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(f"{rc}\n");dump(out/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=rc));return rc,b,e
def replay(out,n,k,H,prior=None):
    argv=[sys.executable,"-B",H/"verify-r77-ply-export.py","--kind",k,"--mode","corrected","--oracle",H/"wire-oracle.json","--stdout",out/(n+".stdout"),"--stderr",out/(n+".stderr"),"--exit",out/(n+".exit"),"--out",out/(n+".receipt.json")]
    if prior is not None:argv += ["--prior",prior]
    rc,_,err=capture(out,n+".guard",argv,out)
    req(rc==0,"actual corrected guard failed "+n+": "+err.decode(errors="replace"))
    return parse((out/(n+".receipt.json")).read_bytes())
def lineage(r,out,H,pin,mode):
    req(pin["base"]=="e49421299acf045a49c0c4cb439e5ef04e20bbf7" and pin["baseTree"]=="6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6" and pin["canonical"]=="2e391e6c66dba52570a9d27afa7ab7ee95acef8a" and pin["canonicalTree"]=="b22202b6c3970cd533a9db6e6d639b03d819b934","admitted old canonical origin")
    head=git(r,"rev-parse","HEAD").decode().strip();ht=git(r,"rev-parse","HEAD^{tree}").decode().strip()
    chain=pin["chain"];req(chain and head==os.environ.get("GITHUB_SHA") and git(r,"show","-s","--format=%H %T %P",head).decode().strip()==f"{head} {ht} {chain[0]['commit']}","actual direct helper parent")
    for i,row in enumerate(chain):
        req(git(r,"show","-s","--format=%H %T %P",row["commit"]).decode().strip()==f"{row['commit']} {row['tree']} {row['parent']}","exact bound source chain")
        req(row["parent"]==(chain[i+1]["commit"] if i+1<len(chain) else pin["base"]),"exact linked chain")
    req(chain[-1]==dict(commit=pin["canonical"],tree=pin["canonicalTree"],parent=pin["base"]) and git(r,"rev-parse",pin["base"]+"^{tree}").decode().strip()==pin["baseTree"],"exact accepted parent")
    source=chain[0]["commit"]
    req(not git(r,"diff","--name-only",source,head,"--","crates","packages","docs","Cargo.toml","Cargo.lock"),"helper-only delta")
    for n,m in pin["files"].items():req(meta((r/n).read_bytes())==m and show(r,source,n)==show(r,head,n)==(r/n).read_bytes(),"exact normalized source "+n)
    for n,m in pin["oldFixtures"].items():req(meta(show(r,pin["canonical"],n))==m,"exact frozen old fixture "+n)
    for n,m in pin["unchanged"].items():req(meta(show(r,pin["base"],n))==m==meta((r/n).read_bytes()),"exact retained native mesh/color/id source "+n)
    if mode=="native":req(not git(r,"status","--porcelain"),"clean native checkout")
    else:
        # The single producer has replaced only its generated Web output files.
        changes=git(r,"status","--porcelain","--untracked-files=all").decode().splitlines()
        req(all(v.startswith(" M packages/tria-web/wasm/") or v.startswith(" M packages/tria-web/THIRD_PARTY_NOTICES.md") for v in changes),"only fresh generated Web output changes")
    dump(out/"source-pin.json",dict(helper=head,helperTree=ht,chain=chain,base=pin["base"],baseTree=pin["baseTree"],files=pin["files"],oldFixtures=pin["oldFixtures"],unchanged=pin["unchanged"]))
    return source
def old_inputs(out,H):
    old=parse((H/"old-map.json").read_bytes())
    req(old["run"]==52054842275 and old["helper"]=="e33b3aaf6629009d1972cb625ea733d8fd686f14" and old["helperTree"]=="b7a0dd340f7bd67fb8fc0a8f5587007ff6bf9a5b" and old["canonical"]=="2e391e6c66dba52570a9d27afa7ab7ee95acef8a" and old["canonicalTree"]=="b22202b6c3970cd533a9db6e6d639b03d819b934","exact admitted actual old origin")
    req(old["native"]["artifact"]==17953869176 and old["native"]["outer"]==dict(bytes=72079,sha256="bba7be276a4a3dafba90c4915772ff96665e44e723bfa2f2e8845464c0fda581") and old["web"]["artifact"]==17953918076 and old["web"]["outer"]==dict(bytes=40314,sha256="3b592863f0e2373aedcea966927ff26f50f85f03a787fe908f3937f9860bac33"),"exact immutable old artifact origins")
    req(old["native"]["independentReceipt"]=="57051e07535a3631d6cb89015fdbe67178a2a7ed27e21ce5597927f7cb761e0d" and old["web"]["independentReceipt"]=="673270b7c30e93afff275c72fd7eac88f064824c3e310c8be661c9511ebd1143" and old["native"]["ownerHardJoin"]==old["web"]["ownerHardJoin"]=="success" and old["web"]["overallSharedJob"]=="failure_sdk_only","exact scoped independent admissions; do not claim old shared job success")
    recs={}
    for lane in ("native","web"):
        for name,row in old[lane]["receipts"].items():
            data=rawjson(row["data"]);req(meta(data)==row["file"],"exact preserved old actual receipt "+name)
            n="old-"+name+".receipt.json";(out/n).write_bytes(data);recs[name]=out/n
    req(len(recs)==15,"all four old native compile + four native healthy + official + two Web + four strict actual")
    for n in recs:
        data=parse(recs[n].read_bytes())
        if n.endswith("-compile"):req(data["classification"]=="confirmed_guarded_red" and data["rc"]==101 and data["diagnostics"]==[dict(code="E0599",file="src/geometry/r77_ply_export_tests.rs",line=8,message="no method named `export_geometry_ply` found for reference `&TriaEngine` in the current scope")],"old sole native E0599")
        elif n.endswith("-healthy"):req(data["classification"]=="old_healthy_control" and data["rc"]==0 and data["passed"]==1,"old healthy prior legacy writer/local geometry")
        elif n=="official-reference":req(data["classification"]=="official_reference_exact" and data["rc"]==0 and data["rows"]==4,"genuine admitted old official valid wire")
        elif "types-" in n:req(data["classification"]=="confirmed_guarded_red" and data["diagnostics"]==[[4,39,"2339","Property 'exportPly' does not exist on type 'Geometries'."],[5,40,"2339","Property 'exportPly' does not exist on type 'Geometries'."]],"sole old missing declaration")
        else:req(data["classification"]=="confirmed_guarded_red" and data["positive"]==2 and data["guardedRed"]==6,"old source/installed exact control + absent API")
    req(parse(recs["source"].read_bytes())["witnesses"]==parse(recs["installed"].read_bytes())["witnesses"],"prior source/installed witness identity")
    (out/"old-map.json").write_bytes((H/"old-map.json").read_bytes())
    return recs
def native(a,out,H,recs):
    r=a.repo
    for n,args,v in (("rustc",["rustc","-Vv"],b"rustc 1.101.0 "),("cargo",["cargo","-V"],b"cargo 1.101.0 ")):
        rc,b,e=capture(out,n,args,r);req(rc==0 and not e and b.startswith(v),"exact native compiler")
    results={}
    for profile in ("debug","release"):
        for label,features in (("base",[]),("assets",["--features","assets"])):
            n=f"native-{label}-{profile}";args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--release"] if profile=="release" else [])+features+["r77_ply_export_native_","--","--show-output","--test-threads=1"]
            capture(out,n,args,r)
            results[n]=replay(out,n,"native",H,recs[n+"-healthy"])
    markers=[v["markers"] for v in results.values()]
    req(len(markers)==4 and all(v==markers[0] for v in markers),"complete corrected four native profile marker identity")
    req(not git(r,"status","--porcelain"),"exact unchanged native checkout")
    dump(out/"ply-export-native-join.json",dict(allExact=True,profiles=results,priorExactControls=True,priorOfficialRows=4,retainedLegacyWriter=True,markers=markers[0]))
def witness_rows(raw,prefix):
    return [parse(v.removeprefix(prefix)) for v in raw.decode().splitlines() if v.startswith(prefix)]
def installed_slice(raw):
    text=raw.decode();mar="# R77_PLY_EXPORT_WEB "; blocks=[]
    # Each canonical child is printed whole by check_packed_node_fixture;
    # it joins child's stdout and stderr and the parent checks rc==0.
    for b in re.findall(r"(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n",text):
        if mar in b: blocks.append(b.encode())
    req(len(blocks)==1 and len(witness_rows(blocks[0],mar))==8,"unique complete canonical installed PLY export TAP block")
    return blocks[0]
def current_package(a,out,H,pin):
    r=a.repo;arc=a.archive.read_bytes();report=parse(a.report.read_bytes());em=parse(a.emission.read_bytes())
    req(report["archiveBytes"]==len(arc) and report["archiveSha256"]==sha(arc),"actual canonical archive/report")
    files={}
    with tarfile.open(a.archive,"r:gz") as t:
        for m in t:
            n=m.name.removeprefix("package/")
            req(m.isfile() and m.name.startswith("package/") and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe canonical package member")
            b=t.extractfile(m).read();req(len(b)==m.size,"exact actual member");files[n]=b
    req(len(files)==len({n.casefold() for n in files})==70 and report["files"]==[dict(path=n,**meta(b)) for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values())),"actual all70 exact archive")
    tracked={n:b for n,b in files.items() if not n.startswith("dist/")};emit={n:b for n,b in files.items() if n.startswith("dist/")}
    req(len(tracked)==40 and len(emit)==30 and em["compiler"]=="Version 6.0.2" and {n:sha(b) for n,b in emit.items()}==em["outputHashes"] and {n:sha(b) for n,b in tracked.items() if n.startswith("src/")}==em["sourceHashes"],"all actual emitted source/declaration files")
    for n,b in tracked.items():req(b==(r/"packages/tria-web"/n).read_bytes(),"exact current tracked package "+n)
    binding=parse(files["wasm/BUILD_BINDING.json"]);ins=binding["inputs"]["files"];outs=binding["outputs"]
    req(binding["mode"]=="fresh_build" and len(outs)==11 and len(ins)==pin["webInputCount"] and sha(canon(ins))==binding["inputs"]["sha256"]==pin["webInputSha256"],"exact current fresh binding")
    req(all(sha((r/n).read_bytes())==v for n,v in {**ins,**outs}.items()) and files["wasm/SOURCES.sha256"]=="".join(f"{v}  {n}\n" for n,v in sorted({**ins,**outs}.items())).encode(),"all current input/output stamp bytes")
    for n in ("wasm/tria_wasm.d.ts","wasm/tria_wasm_gpu.d.ts"):
        req(re.search(rb"export_geometry_ply\(id: number, max_bytes: number\): Uint8Array;",files[n]) is not None,"exact new raw declaration "+n)
    req(b"exportPly(id: GeometryId, maxBytes?: number): Uint8Array;" in files["dist/engine.d.ts"],"exact new typed facade declarations")
    dump(out/"package-pin.json",dict(archive=meta(arc),report=meta(a.report.read_bytes()),emission=meta(a.emission.read_bytes()),members=70,inputs=len(ins),outputs=len(outs),inputSha256=binding["inputs"]["sha256"],alreadyCanonical=True))
    return report
def web(a,out,H,pin,recs):
    r=a.repo;report=current_package(a,out,H,pin);fixture=r/"packages/tria-web/test/r77-ply-export.test.mjs";types=r/"packages/tria-web/test/r77-ply-export.types.ts"
    req(a.sdk_exit.read_bytes()==a.consumer_exit.read_bytes()==b"0\n","actual complete canonical source and installed exits")
    sdk=a.sdk_log.read_bytes();consumer=a.consumer_log.read_bytes();(out/"canonical-consumer.exit").write_bytes(a.consumer_exit.read_bytes())
    srcrows=witness_rows(sdk,"R77_PLY_EXPORT_WEB ");req(len(srcrows)==8,"complete actual source-suite markers")
    actualinstalled=installed_slice(consumer);(out/"installed.stdout").write_bytes(actualinstalled)
    guard=runpy.run_path(str(H/"verify-r77-ply-export.py"));oracle=parse((H/"wire-oracle.json").read_bytes())
    inst=guard["node"](actualinstalled,b"",0,"corrected",oracle,parse(recs["installed"].read_bytes()))
    # No separate child stderr or exit was emitted; this is the exact merged
    # canonical child TAP with derived child success from actual parent RC0.
    inst.update(separateChildStderr=False,childExitDerivedFromCanonicalCheck=0,oracleSha256=sha((H/"wire-oracle.json").read_bytes()))
    dump(out/"installed.receipt.json",inst)
    dump(out/"installed-origin.json",dict(kind="exact merged TAP stdout slice from successful canonical installed consumer",consumerLog=meta(consumer),consumerExit=meta(a.consumer_exit.read_bytes()),raw=meta(actualinstalled),separateChildStderr=False,childExitDerivedFromCanonicalCheck=0))
    rc,b,e=capture(out,"node-version",["node","--version"],r);req(rc==0 and b==b"v24.22.3\n" and not e,"actual pinned Node")
    tsc=a.compiler_dir/"node_modules/typescript/bin/tsc";rc,b,e=capture(out,"typescript-version",["node",tsc,"--version"],r);req(rc==0 and b==b"Version 6.0.2\n" and not e,"actual single pinned compiler")
    capture(out,"source",["node","--test","--test-reporter=tap",fixture],r)
    source=replay(out,"source","node",H,recs["source"]);req(source["witnesses"]==inst["witnesses"]==srcrows,"exact focused source/canonical source/canonical installed markers")
    dump(out/"source-suite-origin.json",dict(sdkLog=meta(sdk),sdkExit=meta(a.sdk_exit.read_bytes()),markers=8))
    strict={}
    for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        n="source-types-"+res
        cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")],"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")]}),files=[str(types)])
        c=out/(n+".json");dump(c,cfg);capture(out,n,["node",tsc,"--project",c,"--pretty","false"],r);strict[res]=replay(out,n,"types",H)
        req(consumer.decode().splitlines().count("Packed strict declarations passed: "+res)==1,"actual canonical installed strict "+res)
    w=report["plyExportWitness"]
    original=fixture.read_bytes();adapted=original
    replacements=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),(b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),(b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),(b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'))
    for x,y in replacements:req(adapted.count(x)==1 and adapted.count(y)==0,"literal package route");adapted=adapted.replace(x,y)
    inverse=adapted
    for x,y in reversed(replacements):req(inverse.count(y)==1,"literal package inverse");inverse=inverse.replace(y,x)
    req(inverse==original,"exact six packed route substitutions")
    req(w==dict(sourceFixtureSha256=sha(original),installedFixtureSha256=sha(adapted),literalReplacements=6,inverseExact=True,tests=8,cases=srcrows,ownedLocalBinaryPly=True,completeFileCap=8388608,storedVertexCap=250000,indexItemCap=750000,noMutation=True,invalidJsAndDisposedRawCalls=0,retainedOldReferenceExact=True,types=dict(fixtureSha256=sha(types.read_bytes()),resolutions=["Bundler","NodeNext"])),"exact canonical package witness, installed strict and actual rows")
    dump(out/"ply-export-join.json",dict(allExact=True,allEightCases=True,priorExactControls=True,source=source,installed=inst,currentCanonicalWitness=w,strictModes=["Bundler","NodeNext"],strictSource=strict,sourceOrigin=parse((out/"source-suite-origin.json").read_bytes()),installedOrigin=parse((out/"installed-origin.json").read_bytes())))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","out","sdk-log","sdk-exit","consumer-log","consumer-exit","archive","report","emission","compiler-dir"):p.add_argument("--"+n,type=Path,required=n in ("repo","out"))
    p.add_argument("--lane",choices=("native","web"),required=True);a=p.parse_args()
    for n in ("repo","out","sdk_log","sdk_exit","consumer_log","consumer_exit","archive","report","emission","compiler_dir"):
        v=getattr(a,n)
        if v is not None:setattr(a,n,v.resolve())
    H=a.repo/"scripts/r77-ply-export-corrected";out=a.out
    req(not out.exists(),"fresh isolated evidence");out.mkdir(parents=True)
    rc=1
    try:
        pin=parse((H/"source-pins.json").read_bytes());lineage(a.repo,out,H,pin,a.lane)
        recs=old_inputs(out,H)
        c,b,e=capture(out,"pure-wire",[sys.executable,"-B",H/"wire-oracle.py","--out",out/"wire-samples"],a.repo)
        req(c==0 and not e and b==b"exact original triangle383, point315, edited383\n" and (out/"wire-samples/wire-oracle.json").read_bytes()==(H/"wire-oracle.json").read_bytes(),"exact independent original wire oracle")
        if a.lane=="native":native(a,out,H,recs)
        else:web(a,out,H,pin,recs)
        dump(out/"summary.json",dict(classification="no_gap_observed",lane=a.lane));rc=0
    except Exception as e:dump(out/"summary.json",dict(classification="inconclusive",lane=a.lane,type=type(e).__name__,error=str(e)))
    finally:dump(out/"manifest.json",dict(scope="R77 corrected exact owner PLY export proof complete or inconclusive",files={p.relative_to(out).as_posix():meta(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file() and not p.is_symlink()}))
    print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
