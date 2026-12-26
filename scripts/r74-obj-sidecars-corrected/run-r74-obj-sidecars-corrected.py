#!/usr/bin/env python3
"""R74 exact scoped corrected native and shared fresh Web witness. No package rebuild."""
import argparse,hashlib,importlib.util,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
BASE="5e122ade9efb7abe5ef9bd2a938e724250654223";BT="8d645586dd5270f3a0ac2424be136fc445060fb7"
TEST="e07e609f5d0769758332790dd75338ede0c32d44";TT="32a0ee4ea8d6f250cf54d039f27f6b65032ab0e5"
SOURCE="a1af536bb0e7460c4c549290f3ada5e76ba1eecd";ST="fd0145f132777c4c2d24d4f420025b2bc54166bb"
PRE="6f15e4dea7ad8d608b6935cd8d6244b173b7b95a";PT="f6c869cf549e49465d91a753e2f86c92b12b9f1f"
FIX="packages/tria-web/test/r74-obj-sidecars.test.mjs";TYPE="packages/tria-web/test/r74-obj-sidecars.types.ts"
SCOPE=("crates/tria-wasm/src/models.rs","crates/tria-wasm/src/models/r74_obj_sidecars_controls.rs","crates/tria-wasm/src/models/r74_obj_sidecars_tests.rs",FIX,TYPE,"packages/tria-web/src/models.ts","packages/tria-web/src/types.ts","packages/tria-web/README.md","docs/ASSETS.md","docs/THREEJS_REFERENCE.md","scripts/npm_consumer.py","crates/tria-wasm/Cargo.toml","crates/tria-wasm/Cargo.lock","Cargo.toml","Cargo.lock")
def need(x,m):
 if not x:raise ValueError(m)
def H(b):return hashlib.sha256(b).hexdigest()
def rec(b):return dict(bytes=len(b),sha256=H(b))
def unique(rows):
 d={}
 for k,v in rows:need(k not in d,"duplicate JSON key");d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True)+"\n")
def canon(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x])
def capture(out,n,args,cwd):
 argv=list(map(str,args))
 try:p=subprocess.run(argv,cwd=cwd,capture_output=True,check=False);rc,b,e=p.returncode,p.stdout,p.stderr
 except OSError as x:rc,b,e=127,b"",str(x).encode()
 (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(f"{rc}\n")
 dump(out/(n+".command.json"),dict(argv=argv,cwd=str(cwd),exit=rc));return rc,b,e
def guard_module(h):
 spec=importlib.util.spec_from_file_location("r74_guard",h/"verify-r74-obj-sidecars.py");g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g);return g
def old_data(h,out):
 raw=(h/"old-receipts.json").read_bytes();old=load(raw);need(set(old)=={"native","node"},"old independent lanes")
 for lane,artifact,sha in (("native",17937071155,"b7e5e88ffc3e1c96e0442b7e7b8bca029cc6c88c45fdc160910a961330081f65"),("node",17936761315,"e0842619cdbccdd10baa3651ccfd02b8791ebbec32cf18c63a7431d26ee314b9")):
  q=old[lane];need(q["run"]==52011036886 and q["artifact"]==artifact and q["archive"]["sha256"]==sha,"immutable actual old original pin")
  need(q["source"]["helper"]=="f2ffb3f7de4f346a55b5d91455f78d2bad6cf678" and q["source"]["test"]==TEST and q["source"]["accepted"]==BASE,"actual old source")
  need(q["summary"]==dict(classification="confirmed_guarded_red",lane=lane,expectedOnly=True,failedGuards=[]),"strict admitted old wrapper")
  need(q["receiptFiles"]=={n+".receipt.json":rec((json.dumps(v,indent=2,sort_keys=True)+"\n").encode()) for n,v in q["receipts"].items()},"exact original receipt content")
 need(old["native"]["source"]==old["node"]["source"],"same exact old provenance")
 (out/"old-receipts.json").write_bytes(raw);return old
def lineage(a,out,h):
 r=a.repo
 need(git(r,"show","-s","--format=%H %T %P","HEAD").decode().strip()==f"{a.helper} {a.helper_tree} {a.source}" and a.helper==os.environ.get("GITHUB_SHA"),"exact direct helper checkout")
 need((a.source,a.source_tree)==(SOURCE,ST),"exact bound normalized pin")
 need(git(r,"show","-s","--format=%H %T %P",SOURCE).decode().strip()==f"{SOURCE} {ST} {PRE}","exact formatter-normalized direct parent")
 need(git(r,"show","-s","--format=%H %T %P",PRE).decode().strip()==f"{PRE} {PT} {TEST}","exact preformat product canonical parent")
 need(git(r,"show","-s","--format=%H %T %P",TEST).decode().strip()==f"{TEST} {TT} {BASE}" and git(r,"rev-parse",BASE+"^{tree}").decode().strip()==BT,"direct immutable accepted/test lineage")
 need(not git(r,"diff","--name-only",a.source,a.helper,"--","crates","packages","docs"),"helper-only scope")
 pins={}
 for l in (h/"source-pins.sha256").read_text().splitlines():
  d,n=l.split("  ");need(n not in pins and n in SCOPE,"exact source pin path");b=(r/n).read_bytes();need(H(b)==d and b==git(r,"show",a.source+":"+n)==git(r,"show",a.helper+":"+n),"exact normalized scope "+n);pins[n]=rec(b)
 need(set(pins)==set(SCOPE),"all15 exact normalized owner source pins")
 for n in (FIX,TYPE):need((r/n).read_bytes()==git(r,"show",TEST+":"+n),"unchanged frozen Web fixture")
 dump(out/"source-pin.json",dict(source=a.source,sourceTree=a.source_tree,helper=a.helper,helperTree=a.helper_tree,preformat=PRE,preformatTree=PT,test=TEST,testTree=TT,base=BASE,baseTree=BT,fixtures=pins))
def proof(g,oracle,out,n,mode,prior=None):
 raw=(out/(n+".stdout")).read_bytes();stderr=(out/(n+".stderr")).read_bytes();ex=(out/(n+".exit")).read_bytes();rc=int(ex)
 need(ex==f"{rc}\n".encode(),"exact actual exit")
 if mode in ("native","base"):v=g.native_host(raw,stderr,rc,"corrected" if mode=="native" else "base")
 elif mode=="node":v=g.node(raw,stderr,rc,"corrected",load(oracle),prior)
 else:v=g.types(raw,stderr,rc,"corrected")
 v.update(stderrBytes=len(stderr),stderrSha256=H(stderr),exitSha256=H(ex),oracleSha256=H(oracle))
 dump(out/(n+".receipt.json"),v);return v
def native(a,out,h,old,g,oracle):
 r=a.repo;rows={}
 for n,cmd,prefix in (("rustc",["rustc","-Vv"],b"rustc 1.101.0 "),("cargo",["cargo","-V"],b"cargo 1.101.0 ")):
  rc,b,e=capture(out,n,cmd,r);need(rc==0 and not e and b.startswith(prefix),"actual pinned native compiler")
 for profile in ("debug","release"):
  args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--release"] if profile=="release" else [])
  n=f"native-assets-{profile}-corrected";capture(out,n,args+["--features","assets","r74_obj_native_","--","--show-output","--test-threads=1"],r);v=proof(g,oracle,out,n,"native");rows[n]=v
  prior=old["native"]["receipts"][f"native-assets-{profile}-healthy"];need(v["passed"]==5 and [m for m in v["markers"] if " control=" in m]==prior["markers"],"exact retained old direct/literal markers")
  n=f"native-base-{profile}-healthy";capture(out,n,args+[g.BASE_NAME,"--","--show-output","--test-threads=1"],r);v=proof(g,oracle,out,n,"base");rows[n]=v
  need(v["namedTests"]==old["native"]["receipts"][n]["namedTests"] and v["passed"]==1,"same retained base named control")
 need(rows["native-assets-debug-corrected"]["markers"]==rows["native-assets-release-corrected"]["markers"],"exact both corrected profiles")
 dump(out/"native-join.json",dict(allExact=True,source=a.source,oldOriginal=old["native"]["archive"],correctedAssetsTests=10,retainedBaseTests=2,markers=rows["native-assets-debug-corrected"]["markers"],oldOfficialReference=old["native"]["officialReference"]))
def package(a,out):
 r=a.repo;E=a.suite;rep=E/"npm/web-package-report.json";arc=E/"npm/tria-rs-web-1.0.0.tgz";report=load(rep.read_bytes());b=arc.read_bytes()
 need(report["archiveSha256"]==H(b) and report["archiveBytes"]==len(b),"exact actual canonical package/report")
 files={}
 with tarfile.open(arc,"r:gz") as t:
  for m in t:
   n=m.name.removeprefix("package/");q=PurePosixPath(m.name)
   need(m.isfile() and m.name.startswith("package/") and not q.is_absolute() and all(x not in ("",".","..") for x in n.split("/")) and "\\" not in n and n not in files,"safe unique actual package")
   f=t.extractfile(m);need(f is not None,"read package member")
   with f:data=f.read()
   need(len(data)==m.size,"complete package member");files[n]=data
 need(len(files)==len(set(n.casefold() for n in files))==70 and report["files"]==[dict(path=n,**rec(b)) for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values())),"exact all70 actual package members")
 for n,b in files.items():
  if not n.startswith("dist/"):need((r/"packages/tria-web"/n).read_bytes()==b,"exact actual checkout/package source "+n)
 need(b"load_obj(" in files["wasm/tria_wasm_gpu.d.ts"] and b"load_obj(" not in files["wasm/tria_wasm.d.ts"] and b"loadObj(" in files["dist/models.d.ts"],"actual generated raw module and public declarations")
 dump(out/"package-pin.json",dict(archive=rec(arc.read_bytes()),report=rec(rep.read_bytes()),members=report["files"],boundRawAssetOnly=True))
 return report
def extract_installed(raw,g):
 # Exact canonical consumer's merged TAP child, not a second install/run.
 lines=raw.splitlines(keepends=True);hits=[i for i,l in enumerate(lines) if l.startswith(b"# R74_OBJ_WEB ")];need(len(hits)==5,"exact five installed marker rows")
 start=next((i for i in range(hits[0],-1,-1) if lines[i].strip()==b"TAP version 13"),None)
 end=next((i for i in range(hits[-1],len(lines)) if lines[i].startswith(b"# duration_ms ")),None)
 need(start is not None and end is not None and lines[start+1:hits[0]]==[],"unique complete installed TAP bounds")
 need(sum(l.strip()==b"TAP version 13" for l in lines[start:end+1])==1,"no other child inside installed raw")
 return b"".join(lines[start:end+1]),start,end
def web(a,out,h,old,g,oracle):
 r=a.repo;E=a.suite
 for n in ("sdk","sdk-tee","npm-consumer","npm-consumer-tee"):
  need((E/(n+".exit")).read_bytes()==b"0\n","actual canonical "+n+" terminal")
 need(a.compiler and a.compiler.is_file(),"shared existing strict compiler, no new install")
 for n,cmd,text in (("node-version",["node","--version"],b"v24.22.3\n"),("typescript-version",["node",a.compiler,"--version"],b"Version 6.0.2\n")):
  rc,b,e=capture(out,n,cmd,r);need(rc==0 and b==text and not e,"actual pinned tools")
 report=package(a,out)
 capture(out,"source",["node","--test","--test-reporter=tap",r/FIX],r)
 source=proof(g,oracle,out,"source","node",old["node"]["receipts"]["source"])
 sdk=(E/"sdk.log").read_bytes();srows=[load(l.split(b"R74_OBJ_WEB ",1)[1]) for l in sdk.splitlines() if l.startswith((b"R74_OBJ_WEB ",b"# R74_OBJ_WEB "))]
 need(srows==source["witnesses"],"same five actual entire SDK suite witnesses")
 raw=(E/"npm-consumer.log").read_bytes();installed,start,end=extract_installed(raw,g)
 (out/"installed.stdout").write_bytes(installed)
 # The canonical check captures merged child stdout/stderr; label derived RC
 # rather than inventing a separately observed child exit or stderr.
 ip=g.node(installed,b"",0,"corrected",load(oracle),old["node"]["receipts"]["installed"])
 ip.update(stderrSeparatelyObserved=False,canonicalChildSuccess=True,oracleSha256=H(oracle))
 dump(out/"installed.receipt.json",ip);need(ip["witnesses"]==source["witnesses"],"exact actual source/installed corrected five markers")
 dump(out/"installed-origin.json",dict(kind="exact merged TAP slice from successful canonical installed consumer",consumerLog=rec(raw),consumerExit=rec((E/"npm-consumer.exit").read_bytes()),raw=rec(installed),firstLine=start+1,lastLine=end+1,separateChildStderr=False))
 original=(r/FIX).read_bytes();adapted=original
 replacements=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
  (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
  (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
  (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'))
 for src,dst in replacements:need(adapted.count(src)==1 and adapted.count(dst)==0,"exact canonical literal route");adapted=adapted.replace(src,dst)
 inverse=adapted
 for src,dst in reversed(replacements):need(inverse.count(dst)==1,"exact inverse route");inverse=inverse.replace(dst,src)
 need(inverse==original,"six exact installed route replacements")
 witness=report["objSidecarsWitness"];typepin=dict(fixtureSha256=H((r/TYPE).read_bytes()),resolutions=["Bundler","NodeNext"])
 need(witness==dict(sourceFixtureSha256=H(original),installedFixtureSha256=H(adapted),literalReplacements=6,inverseExact=True,tests=5,cases=source["witnesses"],assetOnly=True,callerOwned=True,literalMap=True,fetches=0,invalidAtomic=True,disposedRawCalls=0,types=typepin),"exact actual canonical installed witness and both strict type resolutions")
 types={}
 for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
  n="source-types-"+res
  cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web/gpu":[str(r/"packages/tria-web/src/gpu.ts")],"@tria-rs/web":[str(r/"packages/tria-web/src/index.ts")]}),files=[str(r/TYPE)])
  p=out/(n+".json");dump(p,cfg);capture(out,n,["node",a.compiler,"--project",p,"--pretty","false"],r);types[n]=proof(g,oracle,out,n,"types")
 dump(out/"obj-sidecars-join.json",dict(allExact=True,source=a.source,oldOriginal=old["node"]["archive"],sourceTests=5,installedTests=5,sourceStrict=["Bundler","NodeNext"],installedStrict=typepin,canonicalWitness=witness,sdkLog=rec(sdk),installedOrigin=load((out/"installed-origin.json").read_bytes()),markers=source["witnesses"]))
def main():
 p=argparse.ArgumentParser()
 for n in ("repo","out","suite","compiler"):p.add_argument("--"+n,type=Path,required=n in ("repo","out"))
 for n in ("source","source-tree","helper","helper-tree"):p.add_argument("--"+n,required=True)
 p.add_argument("--lane",choices=("native","web"),required=True);a=p.parse_args()
 for n in ("repo","out","suite","compiler"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 h=a.repo/"scripts/r74-obj-sidecars-corrected";out=a.out;need(not out.exists(),"fresh owner evidence")
 if a.lane=="native":need(not out.is_relative_to(a.repo),"native evidence outside checkout")
 else:need(a.suite and out.parent==a.suite,"one existing canonical fresh suite")
 out.mkdir(parents=True);rc=1
 try:
  lineage(a,out,h);old=old_data(h,out);g=guard_module(h);oracle=(h/"wire-oracle.json").read_bytes();need(H(oracle)=="de6406c00998d1f5bf1c9d97b5021bb47ba96ca8f5be40798b8dbb89e2d4c171","exact immutable authored oracle")
  if a.lane=="native":native(a,out,h,old,g,oracle)
  else:web(a,out,h,old,g,oracle)
  dump(out/"summary.json",dict(classification="actual_corrected",lane=a.lane,allExact=True));rc=0
 except Exception as e:dump(out/"summary.json",dict(classification="inconclusive",lane=a.lane,type=type(e).__name__,error=str(e)))
 finally:dump(out/"manifest.json",dict(files={p.relative_to(out).as_posix():rec(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file() and not p.is_symlink()}))
 print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
