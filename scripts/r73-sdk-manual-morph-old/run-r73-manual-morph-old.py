#!/usr/bin/env python3
"""R73 helper-only: exact accepted prior package and independent old SDK missing API."""
import argparse,hashlib,io,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
PINS={
"crates/tria-wasm/src/models.rs":(51407,"20c142cfa842e279582deab873bd6727591ec5e2c5809c971bdf8e074706e0f8"),
"crates/tria-wasm/src/models/r73_manual_morph_controls.rs":(5678,"c974ff5ebe56f9b1d75f7732d2e5bc0acb52d63ecbf77b57b64dd8c6c7a5b3b2"),
"crates/tria-wasm/src/models/r73_manual_morph_tests.rs":(5508,"210b06fa565d4986d97108805512539f325dff6b99e88f40a026d647e1106efe"),
"packages/tria-web/test/r73-manual-morph.test.mjs":(10988,"5db1c27f8e5f0149d1caa87ebe8ba72bcb6db8e46b85c1e8979f78401aebdb37"),
"packages/tria-web/test/r73-manual-morph.types.ts":(377,"37f4de5273534ff10034c064a69ebd00834e2967e19a864f98fc426329d85aaf"),
"scripts/verify-r73-manual-morph.py":(10638,"a6fbf3926aadda361e7d7c0f9261bb1bed1ecdbb93a2db36bc048490c88afac0")}
BASE_TREE="d7e97a46b1fe3a4027ec49dd830ad59256a9b29a"
BASE_MODELS=(51321,"a92bcae9cab25e38b227509bf50f7c386785a051aa779847595d6b94500a8abf")
PRIOR_PREFIX="dist/r72-combined-fresh-web"
PRIOR={
 "npm/tria-rs-web-1.0.0.tgz":(2806629,"3ecac009784a347830025b3671b0056199fbd7a91353cf2ffc1d34cc1e4f3d9c"),
 "npm/web-package-report.json":(294773,"ac95bcad55b68eb0c4264509d0057805ada38259dd89e72ebabd943f96c50b3d"),
 "sdk-emission.json":(3846,"30bc6c88959ee299f7a53cf427dce1f0730fc223ef02cd12b228be1f3ad8c189"),
 "strict-receipt.json":(5630,"75ecdec3c710222ef6d305b972d3c7974bae310ef65ea7f54efcdee502888ccb")}
COMPILER={"package.json":(1455,"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),"package-lock.json":(745,"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037")}
FIXTURE="packages/tria-web/test/r73-manual-morph.test.mjs"
TYPES="packages/tria-web/test/r73-manual-morph.types.ts"
GUARD="scripts/verify-r73-manual-morph.py"
REPLACE={
 "../src/index.ts":"@tria-rs/web","../src/gpu.ts":"@tria-rs/web/gpu",
 "../wasm/tria_wasm.js":"./node_modules/@tria-rs/web/wasm/tria_wasm.js",
 "../wasm/tria_wasm_gpu.js":"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu.js",
 "../wasm/tria_wasm_bg.wasm":"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm",
 "../wasm/tria_wasm_gpu_bg.wasm":"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"}
def need(ok,msg):
 if not ok:raise ValueError(msg)
def H(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":H(b)}
def exact(b,p):return (len(b),H(b))==p
def unique(rows):
 d={}
 for k,v in rows:need(k not in d,"duplicate JSON key "+k);d[k]=v
 return d
load=lambda b:json.loads(b,object_pairs_hook=unique)
def dump(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def git(r,*args):return subprocess.check_output(["git","-C",str(r),*args])
def direct(r,rev,p):return git(r,"show",rev+":"+p)
def capture(out,name,argv,cwd):
 argv=[str(x) for x in argv]
 try:p=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);rc,b,e=p.returncode,p.stdout,p.stderr
 except OSError as x:rc,b,e=127,b"",str(x).encode()
 (out/(name+".stdout")).write_bytes(b);(out/(name+".stderr")).write_bytes(e);(out/(name+".exit")).write_text(str(rc)+"\n")
 dump(out/(name+".command.json"),{"argv":argv,"cwd":str(cwd),"exit":rc})
 return rc,b,e
def lineage(a,out):
 r=a.repo;head,ht,parent,pt,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}").decode().splitlines()
 need((parent,pt,base,bt)==(a.test,a.test_tree,a.base,a.base_tree) and bt==BASE_TREE,"exact integrated test-only parent and accepted source tree")
 need(all(re.fullmatch("[a-f0-9]{40}",x) for x in (head,ht,parent,pt,base,bt)) and not git(r,"status","--porcelain","--untracked-files=all"),"clean exact helper")
 for n,p in PINS.items():
  b=(r/n).read_bytes();need(exact(b,p) and b==direct(r,a.test,n)==direct(r,head,n),"exact frozen R73 test-only bytes "+n)
 need(exact(direct(r,a.base,"crates/tria-wasm/src/models.rs"),BASE_MODELS),"exact accepted model owner source")
 dump(out/"source-pin.json",{"head":head,"tree":ht,"test":parent,"testTree":pt,"base":base,"baseTree":bt,"fixtures":{n:pair((r/n).read_bytes()) for n in PINS}})
def receipt(out,n,g,kind,mode,rc,b,e):
 if kind=="native-compile":v=g["native_compile"](b,e,rc)
 elif kind=="native-host":v=g["native_host"](b,e,rc,mode)
 elif kind=="node":need(not e,"unexpected Node stderr");v=g["node"](b,rc,mode)
 else:need(not e,"unexpected strict TSC stderr");v=g["types"](b,rc,mode)
 v.update(exitSha256=H((out/(n+".exit")).read_bytes()),stderrBytes=len(e),stderrSha256=H(e))
 dump(out/(n+".receipt.json"),v);return v
def native(a,out,g):
 for n,cmd in (("rustc",["rustc","-vV"]),("cargo",["cargo","--version"])):
  rc,b,e=capture(out,n,cmd,a.repo);need(rc==0 and not e and b.startswith((n+" 1.101.0 ").encode()),"exact pinned native tools")
 work=a.work
 need(not work.exists(),"new native projection")
 # Never compile another owner's missing API from integrated test-only source.
 subprocess.run(["git","-C",str(a.repo),"worktree","add","--detach",str(work),a.base],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  native=[n for n in PINS if n.startswith("crates/")]
  for n in native:
   p=work/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(direct(a.repo,a.test,n))
  need(all(exact((work/n).read_bytes(),PINS[n]) for n in native),"exact isolated native projection")
  model=work/native[0];original=model.read_bytes()
  decl=b"\n#[cfg(test)]\nmod r73_manual_morph_tests;"
  need(original.count(decl)==1,"exact one desired test-module declaration")
  off=original.index(decl)
  healthy=original.replace(decl,b"",1)
  need(healthy[:off]+decl+healthy[off:]==original,"exact byte inverse of desired declaration removal")
  dump(out/"native-projection.json",{"base":a.base,"tree":a.base_tree,"desired":{n:pair((work/n).read_bytes()) for n in native},"healthyModels":pair(healthy),"removedDeclarationSha256":H(decl),"inverseExact":True})
  for profile in ("debug","release"):
   args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
   if profile=="release":args+=["--release"]
   model.write_bytes(original)
   n="native-assets-"+profile+"-compile"
   rc,b,e=capture(out,n,args+["--features","assets","--no-run","--message-format=json"],work)
   receipt(out,n,g,"native-compile","red",rc,b,e)
   model.write_bytes(healthy)
   n="native-assets-"+profile+"-healthy"
   rc,b,e=capture(out,n,args+["--features","assets","r73_manual_morph_native_existing_controls","--","--show-output","--test-threads=1"],work)
   receipt(out,n,g,"native-host","red",rc,b,e)
   # No asset APIs appear in the base engine. Preserve existing real native scope.
   n="native-base-"+profile+"-healthy"
   rc,b,e=capture(out,n,args+[g["BASE_NAME"],"--","--show-output","--test-threads=1"],work)
   receipt(out,n,g,"native-host","base",rc,b,e)
  for n in native:
   p=work/n
   if n.endswith("/models.rs"):p.write_bytes(direct(a.repo,a.base,n))
   else:p.unlink()
  restored=git(work,"status","--porcelain","--untracked-files=all")
  (out/"native-projection-restored-status.txt").write_bytes(restored)
  need(not restored,"isolated native projection restored exact accepted source")
  restored_models=(work/native[0]).read_bytes()
  need(restored_models==direct(a.repo,a.base,native[0]) and exact(restored_models,BASE_MODELS) and all(not (work/n).exists() for n in native[1:]),"exact native projection bytes restored, new fixtures absent")
  need(git(work,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[a.base,a.base_tree],"isolated accepted projection identity preserved")
  dump(out/"native-projection-restored.json",{"source":a.base,"tree":a.base_tree,"models":pair(restored_models),"removedFixturePaths":native[1:],"status":pair(restored),"exact":True})
 finally:
  subprocess.run(["git","-C",str(a.repo),"worktree","remove","--force",str(work)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 need(not git(a.repo,"status","--porcelain","--untracked-files=all"),"helper source never modified")
def old_package(a,out):
 R=a.prior_dir/PRIOR_PREFIX;need(all(exact((R/n).read_bytes(),p) for n,p in PRIOR.items()),"one exact previously admitted R72 V2 actual prior archive/report/emission/strict receipt")
 report=load((R/"npm/web-package-report.json").read_bytes());em=load((R/"sdk-emission.json").read_bytes());strict=load((R/"strict-receipt.json").read_bytes());archive=R/"npm/tria-rs-web-1.0.0.tgz"
 need(strict["allExact"] is True and strict["archiveSha256"]==H(archive.read_bytes()) and strict["reportSha256"]==H((R/"npm/web-package-report.json").read_bytes()),"prior exact actual hosted strict gate")
 files={}
 with tarfile.open(archive,"r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe exact prior package file")
   b=tar.extractfile(m).read();need(len(b)==m.size,"complete member");files[n]=b
 need(len(files)==len(set(n.casefold() for n in files))==70 and report["files"]==[{"path":n,**pair(b)} for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values())),"all70 immutable prior report")
 tracked={n:b for n,b in files.items() if not n.startswith("dist/")};emit={n:b for n,b in files.items() if n.startswith("dist/")}
 need(len(tracked)==40 and len(emit)==30 and set(emit)==set(em["outputHashes"]),"exact prior canonical source/emission inventory")
 for n,b in tracked.items():need(b==direct(a.repo,a.base,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"prior tracked package direct "+n)
 for n,b in emit.items():need(H(b)==em["outputHashes"][n],"actual prior emitted "+n)
 binding=load(files["wasm/BUILD_BINDING.json"]);inputs=binding["inputs"]["files"];outputs=binding["outputs"]
 need(len(inputs)==271 and len(outputs)==11 and binding["inputs"]["sha256"]=="05e4e658f68b7a0841fb61555aeb48a3b58ed5dedd30b5d47206bc3f21c1240b" and H(canon(inputs))==binding["inputs"]["sha256"],"exact accepted source-bound prior")
 need(all(H(direct(a.repo,a.base,n))==v for n,v in {**inputs,**outputs}.items()),"all direct accepted bound inputs/outputs")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{d}  {n}\n" for n,d in sorted({**inputs,**outputs}.items())).encode(),"exact282 prior stamp")
 dump(out/"prior-package.json",{"archive":pair(archive.read_bytes()),"report":pair((R/"npm/web-package-report.json").read_bytes()),"emission":pair((R/"sdk-emission.json").read_bytes()),"strict":pair((R/"strict-receipt.json").read_bytes()),"members":report["files"],"webInputCount":271,"webOutputCount":11})
 return archive.resolve(),files
def node(a,out,g):
 need(a.prior_dir and a.compiler_dir and not a.work.exists(),"shared prior artifact/compiler and absent isolated installed directory")
 archive,files=old_package(a,out)
 for n,p in COMPILER.items():need(exact((a.compiler_dir/n).read_bytes(),p) and (a.compiler_dir/n).read_bytes()==direct(a.repo,a.base,"packages/tria-web/"+n),"one shared exact pinned compiler input")
 tsc=a.compiler_dir/"node_modules/typescript/bin/tsc"
 for n,args,v in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
  rc,b,e=capture(out,n,args,a.repo);need(rc==0 and b==v and not e,"actual exact compiler/runtime "+n)
 a.work.mkdir();(a.work/"package.json").write_text('{"private":true,"type":"module"}\n')
 rc,_,_=capture(out,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",archive],a.work);need(rc==0,"ordinary prior package immutable offline install")
 installed=a.work/"node_modules/@tria-rs/web"
 def inventory():
  rows={}
  for p in sorted(installed.rglob("*")):
   need(not p.is_symlink(),"installed symlink")
   if p.is_file():rows[p.relative_to(installed).as_posix()]=p.read_bytes()
  need(rows==files,"all70 installed exact canonical package bytes")
  return {n:pair(b) for n,b in rows.items()}
 before=inventory();dump(out/"installed-before.json",before)
 original=(a.repo/FIXTURE).read_text();adapted=original
 for x,y in REPLACE.items():
  need(adapted.count(x)==1,"exact one installed fixture literal "+x);adapted=adapted.replace(x,y)
 inverse=adapted
 for x,y in reversed(list(REPLACE.items())):
  need(inverse.count(y)==1,"literal inverse count");inverse=inverse.replace(y,x)
 need(inverse==original,"exact six import/raw route replacements")
 p=a.work/Path(FIXTURE).name;p.write_text(adapted)
 (out/"installed-fixture.mjs").write_text(adapted)
 dump(out/"fixture-adaptation.json",{"original":pair(original.encode()),"installed":pair(adapted.encode()),"replacements":REPLACE,"inverseExact":True})
 records={}
 for n,fixture,cwd in (("source",a.repo/FIXTURE,a.repo),("installed",p,a.work)):
  rc,b,e=capture(out,n,["node","--test","--test-reporter=tap",fixture],cwd)
  records[n]=receipt(out,n,g,"node","red",rc,b,e)
 need(records["source"]["controls"]==records["installed"]["controls"] and records["source"]["witnesses"]==records["installed"]["witnesses"],"source and installed independently actual exact gold and absence")
 tf=a.work/Path(TYPES).name;tf.write_bytes((a.repo/TYPES).read_bytes())
 for scope in ("source","installed"):
  for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
   cfg={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":res,"strict":True,"skipLibCheck":False,"noEmit":True,"types":[],"lib":["ES2022","DOM"]},"files":[str(a.repo/TYPES if scope=="source" else tf)]}
   if scope=="source":cfg["compilerOptions"].update(allowImportingTsExtensions=True,paths={"@tria-rs/web/gpu":[str(a.repo/"packages/tria-web/src/gpu.ts")],"@tria-rs/web":[str(a.repo/"packages/tria-web/src/index.ts")]})
   n=("source-type-" if scope=="source" else "type-")+res
   cfgpath=a.work/(n+".json");dump(cfgpath,cfg);(out/(n+".json")).write_bytes(cfgpath.read_bytes())
   rc,b,e=capture(out,n,["node",tsc,"--project",cfgpath,"--pretty","false"],a.work)
   receipt(out,n,g,"types","red",rc,b,e)
 dump(out/"installed-after.json",inventory());need(before==inventory(),"exact installed bytes unchanged")
 need(not git(a.repo,"status","--porcelain","--untracked-files=all"),"helper checkout unchanged")
def manifest(out):
 rows={}
 for p in sorted(out.rglob("*")):
  need(not p.is_symlink(),"unsafe evidence path")
  if p.is_file():rows[p.relative_to(out).as_posix()]=pair(p.read_bytes())
 dump(out/"manifest.json",{"scope":"R73 SDK old actual complete or inconclusive native and Web proof","files":rows})
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ("repo","out","work","prior-dir","compiler-dir"):p.add_argument("--"+n,required=n in ("repo","out","work"),type=Path)
 for n in ("base","base-tree","test","test-tree"):p.add_argument("--"+n,required=True)
 p.add_argument("--lane",choices=("native","node"),required=True);a=p.parse_args()
 for n in ("repo","out","work","prior_dir","compiler_dir"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 need(not a.out.exists() and not a.out.is_relative_to(a.repo) and not a.work.is_relative_to(a.repo),"new external work/evidence path")
 a.out.mkdir(parents=True);rc=1
 try:
  lineage(a,a.out);g={"__name__":"r73_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
  if a.lane=="native":native(a,a.out,g)
  else:node(a,a.out,g)
  status=git(a.repo,"status","--porcelain","--untracked-files=all")
  (a.out/"checkout-status-after.txt").write_bytes(status)
  need(not status,"exact helper source clean after actual old lane")
  dump(a.out/"summary.json",{"classification":"confirmed_guarded_red","lane":a.lane,"failedGuards":[]});rc=0
 except Exception as e:
  try:
   if not (a.out/"checkout-status-after.txt").exists():(a.out/"checkout-status-after.txt").write_bytes(git(a.repo,"status","--porcelain","--untracked-files=all"))
  except (OSError,subprocess.SubprocessError):pass
  dump(a.out/"summary.json",{"classification":"inconclusive","lane":a.lane,"type":type(e).__name__,"error":str(e)})
 finally:manifest(a.out)
 print((a.out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
