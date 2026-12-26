#!/usr/bin/env python3
"""R74 helper-only: exact accepted prior package and independent old SDK missing API."""
import argparse,hashlib,io,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
PINS={'crates/tria-wasm/src/graph.rs': (32111, '3d15fd6ae32496dff18e450235ed10e2f9ebbe657280b472f43e998e09bb0855'), 'crates/tria-wasm/src/graph/r74_draw_hits_controls.rs': (8380, '95f8fa94a2c1a6b4d3fb90ed4445d3fe2cae006c2d54be1da2cb9ebe0e770be2'), 'crates/tria-wasm/src/graph/r74_draw_hits_tests.rs': (4168, 'bec8072ab02d72ed8ac7b0993355ae93e0095e74a79d40610dbb0073ce734580'), 'packages/tria-web/test/r74-draw-hits.test.mjs': (11707, '07bdfab084b9f983a04e7f5e3c8de35e4ae23a7e6335ef3e6988f0b58feeb3b9'), 'packages/tria-web/test/r74-draw-hits.types.ts': (939, '86090c112ede61437c20d66d76a9ede44d13dd9cf6c2a11aa04206085c405837'), 'scripts/verify-r74-draw-hits.py': (13992, '053824623d94fa27661c03eee991c44f8d811dce0c1c55d9edeafddb4fbf440b')}
BASE_TREE="8d645586dd5270f3a0ac2424be136fc445060fb7"
BASE_GRAPH=(32031,"a0a20e094b4b188980e83fab8558b95fbc0d6fe14590f5949f324d5357b7c139")
PRIOR_PREFIX="dist/r73-combined-fresh-web"
RECOVERY_PREFIX="r73-combined-fresh-web/strict-receipt.json"
RECOVERY=(5534,"a6fa336b5ed34cf37fe07f3fed3432e83fe155e1c1bb465d8b35a4d68e4b2707")
PRIOR={'npm/tria-rs-web-1.0.0.tgz': (2812962, '8f0a4acdef4549c01640067f044129ff07dbf65a92427ac62de0c3056d124063'), 'npm/web-package-report.json': (300700, '000d58765f665c4fed392b304cd0e0d527f111aaf89bd9aba93e35e613913570'), 'sdk-emission.json': (3846, 'ff46f01c892b94df9264225d5fd13766e8512b03e90c932f7e8242a9d7b17278')}
COMPILER={"package.json":(1455,"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),"package-lock.json":(745,"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037")}
FIXTURE="packages/tria-web/test/r74-draw-hits.test.mjs"
TYPES="packages/tria-web/test/r74-draw-hits.types.ts"
GUARD="scripts/verify-r74-draw-hits.py"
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
  b=(r/n).read_bytes();need(exact(b,p) and b==direct(r,a.test,n)==direct(r,head,n),"exact frozen R74 test-only bytes "+n)
 need(exact(direct(r,a.base,"crates/tria-wasm/src/graph.rs"),BASE_GRAPH),"exact accepted graph owner source")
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
  decl=b"\n#[cfg(test)]\nmod r74_draw_hits_tests;"
  need(original.count(decl)==1,"exact one desired test-module declaration")
  off=original.index(decl)
  healthy=original.replace(decl,b"",1)
  need(healthy[:off]+decl+healthy[off:]==original,"exact byte inverse of desired declaration removal")
  dump(out/"native-projection.json",{"base":a.base,"tree":a.base_tree,"desired":{n:pair((work/n).read_bytes()) for n in native},"healthyGraph":pair(healthy),"removedDeclarationSha256":H(decl),"inverseExact":True})
  for feature in ("base","assets"):
   for profile in ("debug","release"):
    args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
    if feature=="assets":args+=["--features","assets"]
    if profile=="release":args+=["--release"]
    model.write_bytes(original)
    n="native-"+feature+"-"+profile+"-compile"
    rc,b,e=capture(out,n,args+["--no-run","--message-format=json"],work)
    receipt(out,n,g,"native-compile","red",rc,b,e)
    model.write_bytes(healthy)
    n="native-"+feature+"-"+profile+"-healthy"
    rc,b,e=capture(out,n,args+["r74_draw_hits_native_existing_controls","--","--show-output","--test-threads=1"],work)
    receipt(out,n,g,"native-host","red",rc,b,e)
  for n in native:
   p=work/n
   if n.endswith("/graph.rs"):p.write_bytes(direct(a.repo,a.base,n))
   else:p.unlink()
  restored=git(work,"status","--porcelain","--untracked-files=all")
  (out/"native-projection-restored-status.txt").write_bytes(restored)
  need(not restored,"isolated native projection restored exact accepted source")
  restored_graph=(work/native[0]).read_bytes()
  need(restored_graph==direct(a.repo,a.base,native[0]) and exact(restored_graph,BASE_GRAPH) and all(not (work/n).exists() for n in native[1:]),"exact native projection bytes restored, new fixtures absent")
  need(git(work,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[a.base,a.base_tree],"isolated accepted projection identity preserved")
  dump(out/"native-projection-restored.json",{"source":a.base,"tree":a.base_tree,"graph":pair(restored_graph),"removedFixturePaths":native[1:],"status":pair(restored),"exact":True})
 finally:
  subprocess.run(["git","-C",str(a.repo),"worktree","remove","--force",str(work)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 need(not git(a.repo,"status","--porcelain","--untracked-files=all"),"helper source never modified")
def old_package(a,out):
 R=a.prior_dir/PRIOR_PREFIX;S=a.recovery_dir/RECOVERY_PREFIX
 need(all(exact((R/n).read_bytes(),p) for n,p in PRIOR.items()) and exact(S.read_bytes(),RECOVERY),"exact prior original V1 archive/report/emission plus independent V2 held actual strict receipt")
 report=load((R/"npm/web-package-report.json").read_bytes());em=load((R/"sdk-emission.json").read_bytes());strict=load(S.read_bytes());archive=R/"npm/tria-rs-web-1.0.0.tgz"
 need(strict["allExact"] is True and strict["checkout"]=="b294df364e6cdccbf8155f82085172091abbf65e" and strict["archiveSha256"]==H(archive.read_bytes()) and strict["reportSha256"]==H((R/"npm/web-package-report.json").read_bytes()) and strict["emissionSha256"]==H((R/"sdk-emission.json").read_bytes()) and strict["inputCount"]==273 and strict["outputCount"]==11 and strict["packageMembers"]==70 and strict["sdkTests"]==629 and strict["installedTests"]==261 and strict["installedTapBlocks"]==35 and strict["installedTypeFixtures"]==28 and len(strict["lessons"])==9,"prior exact actual V2 hosted recovery join, not fabricated V1 strict green")
 files={}
 with tarfile.open(archive,"r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe exact prior package file")
   b=tar.extractfile(m).read();need(len(b)==m.size,"complete member");files[n]=b
 need(len(files)==len(set(n.casefold() for n in files))==70 and report["files"]==[{"path":n,**pair(b)} for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values())),"all70 immutable prior report")
 need(sum(map(len,files.values()))==8693726 and H(canon([[n,H(b)] for n,b in sorted(files.items())]))=="4465086f50568742b87f3f2845f0b20ffa398030cd507ba90850f02be9433e01","accepted prior complete70 inventory digest")
 tracked={n:b for n,b in files.items() if not n.startswith("dist/")};emit={n:b for n,b in files.items() if n.startswith("dist/")}
 need(len(tracked)==40 and len(emit)==30 and set(emit)==set(em["outputHashes"]),"exact prior canonical source/emission inventory")
 for n,b in tracked.items():need(b==direct(a.repo,a.base,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"prior tracked package direct "+n)
 for n,b in emit.items():need(H(b)==em["outputHashes"][n],"actual prior emitted "+n)
 binding=load(files["wasm/BUILD_BINDING.json"]);inputs=binding["inputs"]["files"];outputs=binding["outputs"]
 need(len(inputs)==273 and len(outputs)==11 and binding["inputs"]["sha256"]=="888ab5f5acb54ed451e0c90da7158ce9a73a617679ec0ee39d6ceadc30c99b11" and H(canon(inputs))==binding["inputs"]["sha256"] and H(files["wasm/BUILD_BINDING.json"])==strict["bindingSha256"],"exact accepted source-bound prior")
 need(all(H(direct(a.repo,a.base,n))==v for n,v in {**inputs,**outputs}.items()),"all direct accepted bound inputs/outputs")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{d}  {n}\n" for n,d in sorted({**inputs,**outputs}.items())).encode(),"exact284 prior stamp")
 dump(out/"prior-package.json",{"archive":pair(archive.read_bytes()),"report":pair((R/"npm/web-package-report.json").read_bytes()),"emission":pair((R/"sdk-emission.json").read_bytes()),"strict":pair(S.read_bytes()),"producerRun":52001480408,"producerArtifact":17933505377,"recoveryRun":52003784617,"recoveryArtifact":17933409154,"members":report["files"],"webInputCount":273,"webOutputCount":11})
 return archive.resolve(),files
def node(a,out,g):
 need(a.prior_dir and a.recovery_dir and a.compiler_dir and not a.work.exists(),"shared prior artifact/compiler and absent isolated installed directory")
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
 dump(out/"manifest.json",{"scope":"R74 SDK old actual complete or inconclusive native and Web proof","files":rows})
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ("repo","out","work","prior-dir","recovery-dir","compiler-dir"):p.add_argument("--"+n,required=n in ("repo","out","work"),type=Path)
 for n in ("base","base-tree","test","test-tree"):p.add_argument("--"+n,required=True)
 p.add_argument("--lane",choices=("native","node"),required=True);a=p.parse_args()
 for n in ("repo","out","work","prior_dir","recovery_dir","compiler_dir"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 need(not a.out.exists() and not a.out.is_relative_to(a.repo) and not a.work.is_relative_to(a.repo),"new external work/evidence path")
 a.out.mkdir(parents=True);rc=1
 try:
  lineage(a,a.out);g={"__name__":"r74_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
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
