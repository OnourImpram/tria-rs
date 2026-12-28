#!/usr/bin/env python3
"""R86 helper-only: exact accepted prior package and independent old SDK missing API."""
import argparse,hashlib,io,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
PINS={'crates/tria-wasm/src/geometry.rs': (45628, '98acd0fc24e524c75c368d6de20c2fe2a8ac1e56ae99dcfc8a1ac26e32e75a49'), 'crates/tria-wasm/src/geometry/r86_closest_surface_controls.rs': (8449, '92c03bdf6f64b7cef15061a48d5568b8a894ad61e1203010804ff15aa96058ed'), 'crates/tria-wasm/src/geometry/r86_closest_surface_tests.rs': (4548, '345c562f5e443041c1121b8a4e8dc5a14cf2efab7f1adcc7699b589a855dfc4b'), 'packages/tria-web/test/r86-closest-surface.test.mjs': (14634, 'c541dada8507d8f4ead992f5ed110016ef522212a39db2dda2017a349f072866'), 'packages/tria-web/test/r86-closest-surface.types.ts': (1096, '0a36302a3a450880b209965eaa02e735b0b398c7eb7c8c09f330b3420ff85e43'), 'scripts/r86-closest-surface-official.mjs': (2901, 'a136145aa59fb48e2a48d41e1fda52e4db074fb09fe87090392e05cbdb7a24da'), 'scripts/verify-r86-closest-surface.py': (13311, '71281dab3b56f92306cc3f6a599cd0c97da20f1084e3a66a1d6eaa15e342b3bf')}
BASE_TREE='e3b972e1166dc280f12ffde8afb1cb370a3fd9de'
BASE_GRAPH=(45535, '23437a7e477e623af8c5168a5d5a836bdac0e7906e84949a1e02f87085261c8f')
PRIOR_PREFIX='dist/r85-combined-fresh-web'
PRIOR={'npm/tria-rs-web-1.0.0.tgz': (3143100, '6faa55630d1c82e110a4bab973923d0bc41fbb9a22c39d68de2ea0271fc7ea30'), 'npm/web-package-report.json': (627626, '4a6ee893b9e2ca6d6d7e87603a7141f93db59912123c908bb06fe56092a9e8a5'), 'sdk-emission.json': (3846, 'a222c66d2d14fc6e381603fa26a574c854e92a70abcab0d111514187559da765'), 'strict-receipt.json': (6514, '36fc9338baec7f5d14059b365e955688648ba9a10ee666b992b855acd05e8e3e')}
PRIOR_ORIGIN={'run': 52274251819, 'job': 161658476092, 'artifact': 18042885744, 'artifactName': 'r85-combined-fresh-web', 'originalBytes': 6294623, 'originalSha256': '92768d820ffc379932cb152c5bc427364f47e6143117c70ce10dcb1a446a431c', 'wholeProviderConclusion': 'failure', 'scopedProducerConclusion': 'success', 'actualPriorWasmCompile': True, 'separateStudioRecoveryRun': 52276922499, 'separateStudioRecoveryConclusion': 'success', 'separateStudioRecoveryJob': 161667353278, 'separateStudioRecoveryArtifact': 18043136314, 'separateStudioRecoveryOriginal': {'bytes': 3201340, 'sha256': '20babf9c935634eb402fc164420bb6022a70aad62149f3d534fdab52b31eafea'}, 'separateStudioRecoveryIndependentReceipt': {'bytes': 128514, 'sha256': '06439b90415157e5f143dd37b07a975c438237bfdfe55e88166ea1013c6b2961'}, 'acceptedMainQualityRun': '52285089901', 'acceptedMainSource': '3f928c115d7b200ce60cceada805025ab216a18b', 'acceptedMainTree': 'e3b972e1166dc280f12ffde8afb1cb370a3fd9de', 'acceptedMainIndependentReceiptSha256': '1ae3079d465a110c4b05547a0bcbe5c21b54422493a613201486a56b3eecd4d2', 'acceptedMainCrossOwnerReceiptSha256': 'bbbfaac107e1f01c863c5394fd7c01e9b5fb17f8084bcf9f5fdfcd733559bc92', 'acceptedOrdinaryPrQualityRun': 52278945998, 'acceptedOrdinaryPrIndependentReceiptSha256': '55698d193ff250740b5712b4826e2799bb9f08787e32f8cb03d00f391ba7695f', 'strictHostedReceiptSha256': '36fc9338baec7f5d14059b365e955688648ba9a10ee666b992b855acd05e8e3e'}
WEB_INPUTS=344
WEB_OUTPUTS=11
WEB_SHA='d266c78e02fd6ff5f965b132080ef231f98dad0f5253193cef1e53419fec855f'
COMPILER={'package.json': (1455, 'ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840'), 'package-lock.json': (745, 'c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037')}
FIXTURE='packages/tria-web/test/r86-closest-surface.test.mjs'
TYPES='packages/tria-web/test/r86-closest-surface.types.ts'
GUARD='scripts/verify-r86-closest-surface.py'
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
 need(re.fullmatch("[0-9]{1,20}",PRIOR_ORIGIN["acceptedMainQualityRun"]) and re.fullmatch("[a-f0-9]{64}",PRIOR_ORIGIN["acceptedMainIndependentReceiptSha256"]),"bound admitted R85 main quality and independent original receipt")
 r=a.repo;head,ht,parent,pt,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}").decode().splitlines()
 need((parent,pt,base,bt)==(a.test,a.test_tree,a.base,a.base_tree) and base=='3f928c115d7b200ce60cceada805025ab216a18b' and parent=="fcd97a0697c7ab134dd668456ab0715a26687915" and pt=="32c810e002afdd05c056697ace9c76b45eb68275" and bt==BASE_TREE,"exact integrated test-only parent and accepted source tree")
 need([x.split()[1] for x in git(r,"cat-file","commit",head).decode().split("\n\n",1)[0].splitlines() if x.startswith("parent ")]==[parent] and [x.split()[1] for x in git(r,"cat-file","commit",parent).decode().split("\n\n",1)[0].splitlines() if x.startswith("parent ")]==[base],"exact actual ordered sole helper/canonical parents")
 need(all(re.fullmatch("[a-f0-9]{40}",x) for x in (head,ht,parent,pt,base,bt)) and not git(r,"status","--porcelain","--untracked-files=all"),"clean exact helper")
 for n,p in PINS.items():
  b=(r/n).read_bytes();need(exact(b,p) and b==direct(r,a.test,n)==direct(r,head,n),"exact frozen R86 test-only bytes "+n)
 need(exact(direct(r,a.base,"crates/tria-wasm/src/geometry.rs"),BASE_GRAPH),"exact accepted controls owner source")
 dump(out/"source-pin.json",{"head":head,"tree":ht,"test":parent,"testTree":pt,"base":base,"baseTree":bt,"fixtures":{n:pair((r/n).read_bytes()) for n in PINS}})
def receipt(out,n,g,kind,mode,rc,b,e):
 if kind=="native-compile":
  v=g["native_compile"](b,e,rc)
  rows=[load(x) for x in b.splitlines()]
  messages=[x["message"] for x in rows if x.get("reason")=="compiler-message" and x["message"].get("code") and x["message"]["code"]["code"]=="E0599"]
  need(len(messages)==1,"single intended primary Rust diagnostic")
  span=[s for s in messages[0]["spans"] if s["is_primary"]]
  need(len(span)==1 and span[0]["line_start"]==span[0]["line_end"]==7 and span[0]["column_start"]==7 and span[0]["column_end"]==37,"exact frozen primary method span 7:7-37")
  v["primaryColumns"]=[7,37]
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
  need(native==["crates/tria-wasm/src/geometry.rs","crates/tria-wasm/src/geometry/r86_closest_surface_controls.rs","crates/tria-wasm/src/geometry/r86_closest_surface_tests.rs"],"only three owner native test paths")
  need(exact((work/native[0]).read_bytes(),BASE_GRAPH) and not git(work,"status","--porcelain","--untracked-files=all"),"exact accepted isolated preprojection")
  for n in native:
   p=work/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(direct(a.repo,a.test,n))
  need(all(exact((work/n).read_bytes(),PINS[n]) for n in native),"exact isolated native projection")
  controls=work/native[0];original=controls.read_bytes()
  decl=b"\n#[cfg(test)]\nmod r86_closest_surface_tests;"
  need(original.count(decl)==1,"exact one desired test-module declaration")
  off=original.index(decl)
  healthy=original.replace(decl,b"",1)
  need(healthy[:off]+decl+healthy[off:]==original,"exact byte inverse of desired declaration removal")
  need(original==direct(a.repo,a.base,native[0])+b'\n#[cfg(test)]\nmod r86_closest_surface_controls;\n\n#[cfg(test)]\nmod r86_closest_surface_tests;\n',"test-only module declarations byte-exact appended to accepted source")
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
    rc,b,e=capture(out,n,args+["r86_closest_surface_native_existing_controls","--","--show-output","--test-threads=1"],work)
    receipt(out,n,g,"native-host","red",rc,b,e)
  for n in native:
   p=work/n
   if n.endswith("/geometry.rs"):p.write_bytes(direct(a.repo,a.base,n))
   else:p.unlink()
  restored=git(work,"status","--porcelain","--untracked-files=all")
  (out/"native-projection-restored-status.txt").write_bytes(restored)
  need(not restored,"isolated native projection restored exact accepted source")
  restored_controls=(work/native[0]).read_bytes()
  need(restored_controls==direct(a.repo,a.base,native[0]) and exact(restored_controls,BASE_GRAPH) and all(not (work/n).exists() for n in native[1:]),"exact native projection bytes restored, new fixtures absent")
  need(git(work,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[a.base,a.base_tree],"isolated accepted projection identity preserved")
  dump(out/"native-projection-restored.json",{"source":a.base,"tree":a.base_tree,"controls":pair(restored_controls),"removedFixturePaths":native[1:],"status":pair(restored),"exact":True})
 finally:
  if work.exists(): (out/"native-projection-final-status.txt").write_bytes(git(work,"status","--porcelain","--untracked-files=all"))
  subprocess.run(["git","-C",str(a.repo),"worktree","remove","--force",str(work)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 need(not git(a.repo,"status","--porcelain","--untracked-files=all"),"helper source never modified")
def old_package(a,out):
 R=a.prior_dir/PRIOR_PREFIX
 need((a.repo/"scripts/r86-sdk-closest-surface-old/verify-prior-fresh.py").is_file(),"exact shared verify helper")
 q={"__name__":"prior_shared_replay"};exec(compile((a.repo/"scripts/r86-sdk-closest-surface-old/verify-prior-fresh.py").read_bytes(),"verify-prior-fresh.py","exec"),q)
 scope=q["verify"](a.repo,a.prior_dir);need(scope["allExact"] and scope["acceptedMainCanonicalIdentityExact"] and scope["acceptedMainPhysicalRepackExact"] and scope["priorOriginalSharedFailureRetained"] and scope["separateStudioRecoverySuccess"],"exact prior full archive and main canonical join")
 dump(out/"prior-full-origin.json",scope)
 need(all(exact((R/n).read_bytes(),p) for n,p in PRIOR.items()),"one exact independently admitted R85 fresh actual archive/report/emission/strict; prior original whole failure, scoped Web success and historical failure retained")
 report=load((R/"npm/web-package-report.json").read_bytes());em=load((R/"sdk-emission.json").read_bytes());archive=R/"npm/tria-rs-web-1.0.0.tgz"
 strict=load((R/"strict-receipt.json").read_bytes());need(all(strict[k]==v for k,v in {'allExact':True,'checkout':'9878a8997279cee9593f4663e9783f78e168c03b','inputCount':344,'outputCount':11,'sdkTests':789,'installedTests':421,'installedTapBlocks':56,'installedTypeFixtures':48,'packageMembers':70,'retainedWitnesses':56,'retainedRawMarkerGroups':42,'all58Witnesses':True,'allNinePriorLessonSemanticsExact':True,'priorR83V1FailedRetained':True,'priorHistoricalWholeProviderFailureRetained':True,'originalR85V1NativeFailureRetained':True}.items()) and strict["reportSha256"]==H((R/"npm/web-package-report.json").read_bytes()) and strict["archiveSha256"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][1],"exact R85 actual complete strict receipt")
 need(report["archiveSha256"]==H(archive.read_bytes()) and report["archiveBytes"]==archive.stat().st_size,"actual prior canonical report/archive")
 need(len([k for k in report if k.endswith("Witness")])==58 and len([v for k,v in report.items() if k.endswith("Witness") and "types" in v])==48,"exact R85 canonical58 witnesses,48 typed fixtures")
 files={}
 with tarfile.open(archive,"r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe exact prior package file")
   b=tar.extractfile(m).read();need(len(b)==m.size,"complete member");files[n]=b
 need(len(files)==len(set(n.casefold() for n in files))==70 and report["files"]==[{"path":n,**pair(b)} for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values()))==9710782 and H(canon([[n,H(b)] for n,b in sorted(files.items())]))=="909080ad9ded240fa35b0c761af9dd403bffea74be51b8b377b17fc6dcc400fe","all70 immutable prior report")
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
 need(pair(adapted.encode())=={'bytes': 14669, 'sha256': '707d3b6fcf251ef450c2479461ed259589d9b8e27b1ec5c3b28be7a9ebf3b1d7'},"exact immutable hosted installed-route adaptation")
 p=a.work/Path(FIXTURE).name;p.write_text(adapted)
 (out/"installed-fixture.mjs").write_text(adapted)
 dump(out/"fixture-adaptation.json",{"original":pair(original.encode()),"installed":pair(adapted.encode()),"replacements":REPLACE,"inverseExact":True})
 records={}
 for n,fixture,cwd in (("source",a.repo/FIXTURE,a.repo),("installed",p,a.work)):
  rc,b,e=capture(out,n,["node","--test","--test-reporter=tap",fixture],cwd)
  records[n]=receipt(out,n,g,"node","red",rc,b,e)
 need(records["source"]["controls"]==records["installed"]["controls"] and records["source"]["witnesses"]==records["installed"]["witnesses"],"source and installed independently actual exact gold and absence")
 need(records["source"]["tests"]==records["installed"]["tests"]==8 and records["source"]["positive"]==records["installed"]["positive"]==2 and records["source"]["guardedRed"]==records["installed"]["guardedRed"]==6,"exact R86 old controls")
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
 dump(out/"manifest.json",{"scope":"R86 SDK old actual complete or inconclusive native and Web proof","files":rows})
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
  lineage(a,a.out);g={"__name__":"r85_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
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
