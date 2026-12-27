#!/usr/bin/env python3
"""R82 corrected PCD scoped native and canonical shared fresh-Web join; no rebuild/pack/install in Web lane."""
import argparse,hashlib,io,json,re,runpy,subprocess,tarfile
from pathlib import Path,PurePosixPath
HERE=Path(__file__).resolve().parent
GUARD="scripts/verify-r82-pcd-geometry.py"
FIXTURE="packages/tria-web/test/r82-pcd-geometry.test.mjs"
TYPES="packages/tria-web/test/r82-pcd-geometry.types.ts"
WITNESS="pcdGeometryWitness"
def need(ok,why):
    if not ok:raise ValueError(why)
def pair(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def unique(rows):
    d={}
    for k,v in rows:need(k not in d,"duplicate JSON key "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,obj):
    need(not p.exists(),"never overwrite evidence "+str(p));p.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
def git(r,*args):return subprocess.check_output(["git","-C",str(r),*args])
def direct(r,v,n):return git(r,"show",v+":"+n)
def source(a,e):
    p=load((HERE/"source-pins.json").read_bytes());old=load((HERE/"old-map.json").read_bytes());r=a.repo
    need(pair((HERE/"old-map.json").read_bytes())==p["oldMap"],"exact old admitted evidence map")
    names=("HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}","HEAD~3","HEAD~3^{tree}","HEAD~4","HEAD~4^{tree}")
    head,ht,norm,nt,pre,pt,test,tt,base,bt=git(r,"rev-parse",*names).decode().splitlines()
    need((norm,nt,pre,pt,test,tt,base,bt)==(p["normalized"],p["normalizedTree"],p["preformat"],p["preformatTree"],p["test"],p["testTree"],p["base"],p["baseTree"]),"exact direct normalized/preformat/canonical/main ancestry")
    for v,parent in ((head,norm),(norm,pre),(pre,test),(test,base)):need(git(r,"show","-s","--format=%P",v).decode().split()==[parent],"exact sole parent "+v)
    for n,v in p["files"].items():
        b=(r/n).read_bytes()
        need(pair(b)=={k:v[k]for k in ("bytes","sha256")} and b==direct(r,norm,n)==direct(r,head,n) and git(r,"rev-parse",norm+":"+n).decode().strip()==v["gitBlob"],"exact normalized owner closure "+n)
    for n,v in p["oldFixtures"].items():
        b=direct(r,test,n);need(pair(b)=={k:v[k]for k in ("bytes","sha256")} and git(r,"rev-parse",test+":"+n).decode().strip()==v["gitBlob"],"exact frozen old fixture "+n)
    for n in p["unchangedParserAndReferencePaths"]:need(direct(r,norm,n)==direct(r,base,n),"retained native parser/reference source "+n)
    if a.lane=="native":need(not git(r,"status","--porcelain","--untracked-files=all"),"native exact clean helper checkout")
    dump(e/"source-pin.json",dict(helper=head,helperTree=ht,normalized=norm,normalizedTree=nt,preformat=pre,preformatTree=pt,test=test,testTree=tt,base=base,baseTree=bt,pins=pair((HERE/"source-pins.json").read_bytes()),oldMap=p["oldMap"],files=p["files"]))
    return p,old
def capture(e,n,cmd,cwd):
    cmd=[str(x)for x in cmd]
    p=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for q,b in (("stdout",p.stdout),("stderr",p.stderr),("exit",f"{p.returncode}\n".encode())):(e/(n+"."+q)).write_bytes(b)
    dump(e/(n+".command.json"),dict(argv=cmd,cwd=str(cwd),exit=p.returncode))
    return p.stdout,p.stderr,p.returncode
def native(a,e,g,old):
    for n,cmd,pre in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
        b,s,rc=capture(e,n,cmd,a.repo);need(rc==0 and not s and b.startswith(pre),"actual pinned native tools")
    observed={}
    def audit(n,cmd,target):
        v=capture(e,n,cmd,a.repo);r=g["native_host"](*v,"corrected",target);r["exitFile"]=pair((e/(n+".exit")).read_bytes());dump(e/(n+".receipt.json"),r)
        semantic={k:r[k]for k in ("passed","namedTests","markers")}
        if target=="r82":
            previous=old["nativeSemantics"]["r82"]
            need(semantic["passed"]==4 and set(previous["namedTests"]).issubset(semantic["namedTests"]) and [x for x in semantic["markers"]if "case=legacy "in x or "case=prior_denials "in x]==previous["markers"],"exact two retained native old markers and new two passes")
        else:need(semantic==old["nativeSemantics"][target],"exact retained independent native actual "+target)
        if target in observed:need(semantic==observed[target],"exact across all actual profiles "+target)
        else:observed[target]=semantic
    for feature in ("base","assets"):
        for profile in ("debug","release"):
            cmd=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
            if feature=="assets":cmd+=["--features","assets"]
            if profile=="release":cmd+=["--release"]
            audit("native-"+feature+"-"+profile,cmd+["r82_pcd_native_","--","--show-output","--test-threads=1"],"r82")
            if feature=="assets":
                for target,which in (("r78-legacy","r78_pcd_legacy"),("r78-desired","r78_pcd_desired"),("r80","r80_pcd_lzf")):
                    cmd2=["cargo","test","--locked","-p","tria","--all-features","--test",which]
                    if profile=="release":cmd2+=["--release"]
                    audit("facade-"+profile+"-"+target,cmd2+["--","--show-output","--test-threads=1"],target)
    need(not git(a.repo,"status","--porcelain","--untracked-files=all"),"scope left source clean")
    dump(e/"native-join.json",dict(allExact=True,profiles=4,correctedPerProfile=4,retainedOldHealthyPerProfile=2,retainedFacadeProfiles=2,priorR78PerProfile=3,priorR80PerProfile=7,semantics=observed,priorNativeReceipt=old["nativeReceipt"],priorNodeOfficialReceipt=old["nodeOfficialReceipt"],priorOfficialRows=old["officialRows"]))
def web(a,e,g,p,old):
    f=a.fresh_dir;need(f and f.is_dir(),"same existing shared canonical fresh directory")
    sdk=f/"sdk.log";cons=f/"npm-consumer.log";arc=f/"npm/tria-rs-web-1.0.0.tgz";rep=f/"npm/web-package-report.json";emit=f/"sdk-emission.json"
    for n in ("sdk.exit","sdk-tee.exit","npm-consumer.exit","npm-consumer-tee.exit"):
        need((f/n).read_bytes()==b"0\n","actual shared green exit "+n)
    sdkraw=sdk.read_bytes();consraw=cons.read_bytes();s=sdkraw.decode();c=consraw.decode()
    need(not "\x1b" in s and not "\x1b" in c,"exact uncolored raw logs")
    # The canonical SDK has actual spec-reporter tests; the actual packed
    # consumer printed TAP blocks. Never synthesize TAP from the source log.
    markers=[load(l.removeprefix(g["WEB"]))for l in s.splitlines()if l.startswith(g["WEB"])]
    expected_titles=[entry+": R82 "+title for entry in g["ENTRIES"]for title in g["CASES"].values()]
    passed=re.findall(r"(?m)^\s*✔ (.+?)(?: \([\d.]+ms\))?$",s)
    need(len(markers)==8 and all(passed.count(t)==1 for t in expected_titles),"eight actual named source spec passes")
    need(not any(t.startswith(("✖ ","not ok ")) and "R82 "in t for t in s.splitlines()),"no source PCD red")
    blocks=[]
    for m in re.finditer(r"(?ms)^TAP version 13\n.*?^# duration_ms [\d.]+\n",c):
        t=m.group()
        if "# "+g["WEB"] in t:blocks.append(t)
    need(len(blocks)==1,"one exact actual packed PCD TAP block")
    tap=blocks[0].encode();(e/"installed.tap").write_bytes(tap);r=g["node_host"](tap,b"",0,"corrected");dump(e/"installed.receipt.json",r)
    need(markers==r["markers"],"actual source/installed exact corrected markers")
    for row in markers:
        need(row["gold"]==old["gold"] and row["control"]==old["control"],"all independent old literal wire and original full frame/GLB")
    old_controls=[m for m in old["webOldMarkers"]if m["case"]=="control"];need([m for m in markers if m["case"]=="control"]==old_controls,"two exact old healthy controls")
    (e/"source.markers.json").write_text(json.dumps(markers,indent=2,sort_keys=True)+"\n")
    (e/"source.passes.txt").write_text("\n".join(expected_titles)+"\n")
    report=load(rep.read_bytes());w=report[WITNESS];expected=dict(sourceFixtureSha256=pair((a.repo/FIXTURE).read_bytes())["sha256"],installedFixtureSha256=old["installedFixtureSha"],literalReplacements=6,inverseExact=True,tests=8,cases=markers,ordinaryPcdGeometry=True,sourceCap=8388608,headerCap=16384,pointCap=250000,decodedCompressedCap=7000000,orderedIdentityPointList=True,noImplicitNodeMaterial=True,invalidViewAndDisposedRawCalls=0,retainedOldReferenceExact=True,types=dict(fixtureSha256=pair((a.repo/TYPES).read_bytes())["sha256"],resolutions=["Bundler","NodeNext"]))
    need(w==expected,"canonical packed witness exact; no separate package")
    need(c.count("Packed strict declarations passed: Bundler")==c.count("Packed strict declarations passed: NodeNext")==1,"both actual canonical installed strict modes")
    need(len([k for k in report if k.endswith("Witness")])==52 and len([k for k,v in report.items()if k.endswith("Witness")and "types"in v])==43,"all current canonical 52/43")
    archive=arc.read_bytes();emission=emit.read_bytes();need(report["archiveSha256"]==pair(archive)["sha256"] and report["archiveBytes"]==len(archive),"canonical report actual archive join")
    files={}
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz")as t:
        for m in t:
            n=m.name.removeprefix("package/");need(m.isfile()and m.name.startswith("package/")and n not in files and not PurePosixPath(n).is_absolute() and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"safe canonical archive member")
            files[n]=t.extractfile(m).read()
    need(len(files)==len({n.casefold()for n in files})==70 and report["files"]==[dict(path=n,**pair(b))for n,b in sorted(files.items())],"all canonical70 member bytes")
    for n,b in files.items():
        if not n.startswith("dist/"):need(b==(a.repo/"packages/tria-web"/n).read_bytes(),"canonical actual package source/output "+n)
        else:need(pair(b)["sha256"]==load(emission)["outputHashes"][n],"same canonical emission "+n)
    for n in ("tria_wasm.d.ts","tria_wasm_gpu.d.ts"):need(re.search(rb"(?m)^\s*import_pcd\(bytes: Uint8Array\): number;",files["wasm/"+n])is not None,"canonical actual additive raw declaration "+n)
    # The same already installed compiler validates the focused current source
    # declaration fixture in both strict resolver modes; no extra install.
    compiler=a.compiler_dir/"node_modules/typescript/bin/tsc";need(compiler.is_file(),"same shared compiler")
    b,t,rc=capture(e,"typescript-version",["node",compiler,"--version"],a.repo);need(rc==0 and not t and b==b"Version 6.0.2\n","pinned actual source compiler")
    for mode,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
        cfg=dict(compilerOptions=dict(target="ES2022",module=mode,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(a.repo/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(a.repo/"packages/tria-web/src/gpu.ts")]}),files=[str(a.repo/TYPES)])
        q=e/("source-type-"+res+".json");dump(q,cfg);capture_result=capture(e,"source-type-"+res,["node",compiler,"--project",q,"--pretty","false"],a.repo)
        r=g["types_host"](*capture_result,"corrected");dump(e/("source-type-"+res+".receipt.json"),r)
    dump(e/"pcd-geometry-join.json",dict(allExact=True,allEightCases=True,priorExactControls=True,sourceMarkers=markers,installedMarkers=markers,canonicalWitness=w,strictModes=["Bundler","NodeNext"],sourceStrictModes=["Bundler","NodeNext"],installedStrictModes=["Bundler","NodeNext"],sdkLog=pair(sdkraw),consumerLog=pair(consraw),archive=pair(archive),report=pair(rep.read_bytes()),emission=pair(emission),priorNativeReceipt=old["nativeReceipt"],priorNodeOfficialReceipt=old["nodeOfficialReceipt"],priorOfficialRows=old["officialRows"]))
def main():
    p=argparse.ArgumentParser();p.add_argument("--lane",choices=("native","web"),required=True)
    for n in ("repo","out","fresh-dir","compiler-dir"):p.add_argument("--"+n,type=Path,required=n in ("repo","out"))
    a=p.parse_args()
    for n in ("repo","out","fresh_dir","compiler_dir"):
        v=getattr(a,n)
        if v is not None:setattr(a,n,v.resolve())
    need(not a.out.exists(),"new owner evidence directory");a.out.mkdir(parents=True);rc=1
    try:
        pins,old=source(a,a.out);g=runpy.run_path(str(a.repo/GUARD))
        if a.lane=="native":native(a,a.out,g,old)
        else:web(a,a.out,g,pins,old)
        dump(a.out/"summary.json",dict(classification="no_gap_observed",lane=a.lane,failedGuards=[]));rc=0
    except Exception as x:dump(a.out/"summary.json",dict(classification="inconclusive",lane=a.lane,errorType=type(x).__name__,error=str(x)))
    finally:dump(a.out/"manifest.json",dict(files={q.relative_to(a.out).as_posix():pair(q.read_bytes())for q in sorted(a.out.rglob("*"))if q.is_file() and q.name!="manifest.json"}))
    print((a.out/"summary.json").read_text(),end="");raise SystemExit(rc)
if __name__=="__main__":main()
