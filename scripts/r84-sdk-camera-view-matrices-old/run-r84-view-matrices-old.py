#!/usr/bin/env python3
"""R84 helper-only: exact accepted prior package and independent old SDK missing API."""
import argparse,hashlib,io,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
PINS={'crates/tria-wasm/src/controls.rs': (15662, '1621d6eeab54021a77bc35000ab347e3b74354ea2abbfd1458495eeddb6c6a8c'), 'crates/tria-wasm/src/controls/r84_view_matrix_controls.rs': (8223, '14e2bc1d2ee69ba4205f38493841c07e581873762453f3f2e3cb9b31e4241c3c'), 'crates/tria-wasm/src/controls/r84_view_matrix_tests.rs': (3841, '9a13eb5af9729a87a6f1959d65e09e665ab2f105f448884cc0c4b26ab9a392ce'), 'packages/tria-web/test/r84-camera-view-matrices.test.mjs': (14430, 'c20db875332d0927b4ffaffe3675ba6920d0165511863f5abf8339e4bef85c6f'), 'packages/tria-web/test/r84-camera-view-matrices.types.ts': (854, 'd828174711d4f209450248cdcfea2346e02cfb829e51282d1c1f685569ad62cf'), 'scripts/verify-r84-camera-view-matrices.py': (16866, '77e09576f645051749488dabcd74beb978dde22c119ebd16add52d3fcd7b4b39')}
BASE_TREE="3275c691c041c48e3860846cf98175831ffd4ded"
BASE_CONTROLS=(15579, 'f6d35715b6edbe471be1c3f032e9ea6232e65c9a9ef6bf8940a987e01bc29ca0')
PRIOR_PREFIX="dist/r83-combined-fresh-web"
PRIOR={'npm/tria-rs-web-1.0.0.tgz': (3099299, 'cffba2564993cad65daedecf7c6b5837525f084fc0f5d3dff679cba72544a206'), 'npm/web-package-report.json': (457948, '2a942ec7dfb585fbc034c7092d46a7e5fff5a17aef5e99c702a206e6e4ce2293'), 'sdk-emission.json': (3846, '7cd678b9c3b9fc7ad484ec65b825e92b34da25cedc49972a8338cc946cf4a791'), 'strict-receipt.json': (7044, '0b9683e71e36fddc2631016ac15a823bb784bcfbe579b78d74ae3c4a08f9e643')}
PRIOR_ORIGIN={'run': 52179638493, 'job': 161353756426, 'artifact': 18004735103, 'artifactName': 'r83-combined-fresh-web-v2-recovery', 'originalBytes': 6174165, 'originalSha256': '478eb10169b800826d47a4e7554b047c23495283b69f7b6dc63feffe6b984c5b', 'acceptedMainQualityRun': '52228767930', 'acceptedMainIndependentReceiptSha256': 'f94d50e7bf6176c1fabd52bf49170c88fae232c853ce29482ff8f283447e1b24', 'acceptedOrdinaryPrQualityRun': 52180584959, 'acceptedOrdinaryPrIndependentReceiptSha256': 'ab4e850860e41270ba30fd72ed30b6b7f0debb4aa52a5158ac31f685880ff347', 'strictWebScopedReceipt': 'success', 'wholeProducerHostedConclusion': 'success', 'compiledWasmOrigin': 'Actual R83 V1 CPU/GPU compilation succeeded; shared V1 failed README source suite; exact source-identical V2 recovery reused all ten without new Wasm compilation and passed complete current SDK/package/strict; accepted main ordinary canonical package byte-identical', 'originalV1Run': 52176388837, 'originalV1Job': 161343301691, 'originalV1Conclusion': 'failure', 'newWasmCompileInPriorV2': False, 'strictHostedReceiptSha256': '0b9683e71e36fddc2631016ac15a823bb784bcfbe579b78d74ae3c4a08f9e643'}
WEB_INPUTS=330
WEB_OUTPUTS=11
WEB_SHA="066dd6cc156fc622486f6d3922abb99009c0105a20d3e265a470c028c4b10467"
COMPILER={'package.json': (1455, 'ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840'), 'package-lock.json': (745, 'c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037')}
FIXTURE="packages/tria-web/test/r84-camera-view-matrices.test.mjs"
TYPES="packages/tria-web/test/r84-camera-view-matrices.types.ts"
GUARD="scripts/verify-r84-camera-view-matrices.py"
REPLACE={"\"../src/index.ts\"":"\"@tria-rs/web\"","\"../src/gpu.ts\"":"\"@tria-rs/web/gpu\"","new URL(\"../wasm/tria_wasm_bg.wasm\", import.meta.url)":"new URL(import.meta.resolve(\"@tria-rs/web/wasm/tria_wasm_bg.wasm\"))","new URL(\"../wasm/tria_wasm_gpu_bg.wasm\", import.meta.url)":"new URL(import.meta.resolve(\"@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm\"))","\"../wasm/tria_wasm.js\"":"\"@tria-rs/web/wasm\"","\"../wasm/tria_wasm_gpu.js\"":"\"@tria-rs/web/wasm/tria_wasm_gpu.js\""}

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
 need(re.fullmatch("[0-9]{1,20}",PRIOR_ORIGIN["acceptedMainQualityRun"]) and re.fullmatch("[a-f0-9]{64}",PRIOR_ORIGIN["acceptedMainIndependentReceiptSha256"]),"bound admitted R83 main quality and independent original receipt")
 r=a.repo;head,ht,parent,pt,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}").decode().splitlines()
 need((parent,pt,base,bt)==(a.test,a.test_tree,a.base,a.base_tree) and base=="d47f6d9bacf63c297c522d0e72d538dd67d7a82f" and parent=="57328d9d104373bf53cea3f48830eca9db2cde8d" and pt=="ae159b9e72c07061b1be49dc5975a87134db42ee" and bt==BASE_TREE,"exact integrated test-only parent and accepted source tree")
 need([x.split()[1] for x in git(r,"cat-file","commit",head).decode().split("\n\n",1)[0].splitlines() if x.startswith("parent ")]==[parent] and [x.split()[1] for x in git(r,"cat-file","commit",parent).decode().split("\n\n",1)[0].splitlines() if x.startswith("parent ")]==[base],"exact actual ordered sole helper/canonical parents")
 need(all(re.fullmatch("[a-f0-9]{40}",x) for x in (head,ht,parent,pt,base,bt)) and not git(r,"status","--porcelain","--untracked-files=all"),"clean exact helper")
 for n,p in PINS.items():
  b=(r/n).read_bytes();need(exact(b,p) and b==direct(r,a.test,n)==direct(r,head,n),"exact frozen R84 test-only bytes "+n)
 need(exact(direct(r,a.base,"crates/tria-wasm/src/controls.rs"),BASE_CONTROLS),"exact accepted controls owner source")
 dump(out/"source-pin.json",{"head":head,"tree":ht,"test":parent,"testTree":pt,"base":base,"baseTree":bt,"fixtures":{n:pair((r/n).read_bytes()) for n in PINS}})
def receipt(out,n,g,kind,mode,rc,b,e):
 if kind=="native-compile":
  v=g["native_compile"](b,e,rc)
  rows=[load(x) for x in b.splitlines()]
  messages=[x["message"] for x in rows if x.get("reason")=="compiler-message" and x["message"].get("code") and x["message"]["code"]["code"]=="E0599"]
  need(len(messages)==1,"single intended primary Rust diagnostic")
  span=[s for s in messages[0]["spans"] if s["is_primary"]]
  need(len(span)==1 and span[0]["line_start"]==span[0]["line_end"]==5 and span[0]["column_start"]==61 and span[0]["column_end"]==81,"exact frozen primary method span 5:61-81")
  v["primaryColumns"]=[61,81]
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
  need(native==["crates/tria-wasm/src/controls.rs","crates/tria-wasm/src/controls/r84_view_matrix_controls.rs","crates/tria-wasm/src/controls/r84_view_matrix_tests.rs"],"only three owner native test paths")
  need(exact((work/native[0]).read_bytes(),BASE_CONTROLS) and not git(work,"status","--porcelain","--untracked-files=all"),"exact accepted isolated preprojection")
  for n in native:
   p=work/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(direct(a.repo,a.test,n))
  need(all(exact((work/n).read_bytes(),PINS[n]) for n in native),"exact isolated native projection")
  controls=work/native[0];original=controls.read_bytes()
  decl=b"\n#[cfg(test)]\nmod r84_view_matrix_tests;"
  need(original.count(decl)==1,"exact one desired test-module declaration")
  off=original.index(decl)
  healthy=original.replace(decl,b"",1)
  need(healthy[:off]+decl+healthy[off:]==original,"exact byte inverse of desired declaration removal")
  need(original==direct(a.repo,a.base,native[0])+b'#[cfg(test)]\nmod r84_view_matrix_controls;\n#[cfg(test)]\nmod r84_view_matrix_tests;\n',"test-only module declarations byte-exact appended to accepted source")
  dump(out/"native-projection.json",{"base":a.base,"tree":a.base_tree,"desired":{n:pair((work/n).read_bytes()) for n in native},"healthyControls":pair(healthy),"removedDeclarationSha256":H(decl),"inverseExact":True})
  for features in ("base","assets"):
   for profile in ("debug","release"):
    args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
    if features=="assets":args+=["--features","assets"]
    if profile=="release":args+=["--release"]
    controls.write_bytes(original)
    n="native-"+features+"-"+profile+"-compile"
    rc,b,e=capture(out,n,args+["--no-run","--message-format=json"],work)
    receipt(out,n,g,"native-compile","red",rc,b,e)
    controls.write_bytes(healthy)
    n="native-"+features+"-"+profile+"-healthy"
    rc,b,e=capture(out,n,args+["r84_view_matrix_native_existing_camera_controls","--","--show-output","--test-threads=1"],work)
    receipt(out,n,g,"native-host","red",rc,b,e)
  for n in native:
   p=work/n
   if n.endswith("/controls.rs"):p.write_bytes(direct(a.repo,a.base,n))
   else:p.unlink()
  restored=git(work,"status","--porcelain","--untracked-files=all")
  (out/"native-projection-restored-status.txt").write_bytes(restored)
  need(not restored,"isolated native projection restored exact accepted source")
  restored_controls=(work/native[0]).read_bytes()
  need(restored_controls==direct(a.repo,a.base,native[0]) and exact(restored_controls,BASE_CONTROLS) and all(not (work/n).exists() for n in native[1:]),"exact native projection bytes restored, new fixtures absent")
  need(git(work,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[a.base,a.base_tree],"isolated accepted projection identity preserved")
  dump(out/"native-projection-restored.json",{"source":a.base,"tree":a.base_tree,"controls":pair(restored_controls),"removedFixturePaths":native[1:],"status":pair(restored),"exact":True})
 finally:
  if work.exists(): (out/"native-projection-final-status.txt").write_bytes(git(work,"status","--porcelain","--untracked-files=all"))
  subprocess.run(["git","-C",str(a.repo),"worktree","remove","--force",str(work)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 need(not git(a.repo,"status","--porcelain","--untracked-files=all"),"helper source never modified")
def old_package(a,out):
 R=a.prior_dir/PRIOR_PREFIX
 need((a.repo/"scripts/r84-sdk-camera-view-matrices-old/verify-prior-recovery.py").is_file(),"exact shared verify helper")
 q={"__name__":"prior_shared_replay"};exec(compile((a.repo/"scripts/r84-sdk-camera-view-matrices-old/verify-prior-recovery.py").read_bytes(),"verify-prior-recovery.py","exec"),q)
 scope=q["verify"](a.repo,a.prior_dir);need(scope["allExact"] and scope["acceptedMainCanonicalIdentityExact"],"exact prior full archive and main canonical join")
 dump(out/"prior-full-origin.json",scope)
 need(all(exact((R/n).read_bytes(),p) for n,p in PRIOR.items()),"one exact independently admitted R83 V2 recovery archive/report/emission/strict; source-identical V1 actual compile and its whole failure retained")
 report=load((R/"npm/web-package-report.json").read_bytes());em=load((R/"sdk-emission.json").read_bytes());archive=R/"npm/tria-rs-web-1.0.0.tgz"
 strict=load((R/"strict-receipt.json").read_bytes());need(all(strict[k]==v for k,v in {'allExact': True, 'checkout': '1ed89dbb49a6cedbe4f18877f3c1629b58765d2d', 'inputCount': 330, 'outputCount': 11, 'sdkTests': 761, 'installedTests': 393, 'installedTapBlocks': 52, 'installedTypeFixtures': 45, 'packageMembers': 70, 'retainedWitnesses': 52, 'retainedRawMarkerGroups': 37, 'all54Witnesses': True, 'allNinePriorLessonSemanticsExact': True, 'newWasmCompile': False, 'priorR83V1FailedRetained': True, 'priorR83V1StrictNotRun': True, 'priorR83V1OwnerFocusedNotRun': True, 'allCurrentPackageExceptReadmeExactV1': True}.items()) and strict["reportSha256"]==H((R/"npm/web-package-report.json").read_bytes()) and strict["archiveSha256"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][1],"exact R83 V2 hosted actual complete strict receipt")
 need(report["archiveSha256"]==H(archive.read_bytes()) and report["archiveBytes"]==archive.stat().st_size,
      "actual prior canonical package report matches immutable archive")
 need(len([k for k in report if k.endswith("Witness")])==54 and
      len([v for k,v in report.items() if k.endswith("Witness") and "types" in v ])==45,"exact R83 canonical 54 witnesses, 45 types")
 files={}
 with tarfile.open(archive,"r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe exact prior package file")
   b=tar.extractfile(m).read();need(len(b)==m.size,"complete member");files[n]=b
 need(len(files)==len(set(n.casefold() for n in files))==70 and report["files"]==[{"path":n,**pair(b)} for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values()))==9551968 and H(canon([[n,H(b)] for n,b in sorted(files.items())]))=="f27f0ebf27623924e5c2809a2f110df0271e01c2af266f5cf5d761df93fc0734","all70 immutable prior report")
 tracked={n:b for n,b in files.items() if not n.startswith("dist/")};emit={n:b for n,b in files.items() if n.startswith("dist/")}
 need(len(tracked)==40 and len(emit)==30 and set(emit)==set(em["outputHashes"]) and len(em["sourceHashes"])==10 and all(n in tracked and H(tracked[n])==h for n,h in em["sourceHashes"].items()),"exact prior canonical source/emission inventory")
 for n,b in tracked.items():need(b==direct(a.repo,a.base,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"prior tracked package direct "+n)
 for n,b in emit.items():need(H(b)==em["outputHashes"][n],"actual prior emitted "+n)
 binding=load(files["wasm/BUILD_BINDING.json"]);inputs=binding["inputs"]["files"];outputs=binding["outputs"]
 need(binding["mode"]=="fresh_build" and len(inputs)==WEB_INPUTS and len(outputs)==WEB_OUTPUTS and
      binding["inputs"]["sha256"]==WEB_SHA and H(canon(inputs))==WEB_SHA,"exact accepted source-bound prior")
 need(all(H(direct(a.repo,a.base,n))==v for n,v in {**inputs,**outputs}.items()),"all direct accepted bound inputs/outputs")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{d}  {n}\n" for n,d in sorted({**inputs,**outputs}.items())).encode(),"exact prior source and output stamp")
 dump(out/"prior-package.json",{"archive":pair(archive.read_bytes()),"report":pair((R/"npm/web-package-report.json").read_bytes()),"emission":pair((R/"sdk-emission.json").read_bytes()),"strictReceipt":pair((R/"strict-receipt.json").read_bytes()),"origin":PRIOR_ORIGIN,"members":report["files"],"webInputCount":WEB_INPUTS,"webOutputCount":WEB_OUTPUTS,"webInputSha256":WEB_SHA,"directAcceptedSource":a.base,"directAcceptedTree":a.base_tree,"inventorySha256":H(canon([[n,H(b)] for n,b in sorted(files.items())]))})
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
  need(adapted.count(x)==1 and adapted.count(y)==0,"exact one installed fixture literal "+x);adapted=adapted.replace(x,y)
 inverse=adapted
 for x,y in reversed(list(REPLACE.items())):
  need(inverse.count(y)==1,"literal inverse count");inverse=inverse.replace(y,x)
 need(inverse==original,"exact six import/raw route replacements")
 need(pair(adapted.encode())=={'bytes': 14465, 'sha256': 'cc3c86eecc9afcd47f3849c99bacd7e3a4c333380e11cce663f2fa2b273e196f'},"exact immutable hosted installed-route adaptation")
 p=a.work/Path(FIXTURE).name;p.write_text(adapted)
 (out/"installed-fixture.mjs").write_text(adapted)
 dump(out/"fixture-adaptation.json",{"original":pair(original.encode()),"installed":pair(adapted.encode()),"replacements":REPLACE,"inverseExact":True})
 records={}
 for n,fixture,cwd in (("source",a.repo/FIXTURE,a.repo),("installed",p,a.work)):
  rc,b,e=capture(out,n,["node","--test","--test-reporter=tap",fixture],cwd)
  records[n]=receipt(out,n,g,"node","red",rc,b,e)
 need(records["source"]["controls"]==records["installed"]["controls"] and records["source"]["witnesses"]==records["installed"]["witnesses"],"source and installed independently actual exact gold and absence")
 need(records["source"]["tests"]==records["installed"]["tests"]==8 and records["source"]["positive"]==records["installed"]["positive"]==2 and records["source"]["guardedRed"]==records["installed"]["guardedRed"]==6,"exact R84 old controls")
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
 dump(out/"manifest.json",{"scope":"R84 SDK old actual complete or inconclusive native and Web proof","files":rows})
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
  lineage(a,a.out);g={"__name__":"r84_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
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
