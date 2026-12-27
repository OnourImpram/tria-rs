#!/usr/bin/env python3
"""R83 V2 helper-only Node recovery: exact accepted prior package, original V1 inconclusive preserved; no native/official rerun."""
import argparse,hashlib,io,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
PINS={"crates/tria-wasm/src/graph.rs": (45061, "77ee1d0e189404a5880e9bcaaa23a6057af2a5d6c2fbc077027222c20ad5c21a"), "crates/tria-wasm/src/graph/r83_part_layer_controls.rs": (8640, "90bcb873e0e010228a66021779e760b303f6bc772823855c773d779bb3f0f923"), "crates/tria-wasm/src/graph/r83_part_layer_tests.rs": (8136, "6893d29f7f7a60c3878905bf5bc21ad76e7a79761146d1788113d2ac680af204"), "packages/tria-web/test/r83-part-layer-mask.test.mjs": (14632, "6d485bf14ab28c3368a0cb3015726415913d80f31f46127c3206c15e6eec0410"), "packages/tria-web/test/r83-part-layer-mask.types.ts": (740, "ec114fdadb77b9b60f6cce7313a64971206d1fd85dcb8b96de034ca8677c18cb"), "scripts/verify-r83-part-layer-mask.py": (15593, "0dd45853e0bee026262bb4e726f09b13e2f666e6edc008f9d6e3e070bc899030")}
# Test-only canonical IDs remain explicitly unbound until root supplies immutable Git identity.
RECOVERY={"originalCanonical":{"commit":"16c5be4bb5ec6ef36ccb8675ccd9a4e5926bec9c","tree":"f4c2fd6d9562c9ee51864cf72d5561f8472cb006"},"originalRun":52172146735,"originalNodeJob":161329508443,"originalNodeArtifact":18001560765,"originalNodeZip":{"bytes":20542,"sha256":"810868b1d37ef6188d8ae592cd28afe1122bada9da8cc85f6db8ac3db6764dfd","members":28,"manifestRows":27},"originalNodeStatus":"inconclusive - actual old orthographic camera.get fixture failure before sentinel","originalPartialIndependentReceipt":{"bytes":16941,"sha256":"68d6e256331e05572335378b36379db7cabd4814a8495907c0eab6d40b4a2b7d"},"nativeOriginalIndependentReceipt":{"bytes":16880,"sha256":"1f411cbf7286a021cf1b0a31cf210a1908808f6d409422bddde2f6cccef4313f"},"officialOriginalScopedSuccess":True,"fixturePatch":{"bytes":1352,"sha256":"5f5877f121e75dacedfddd9ba8812730d2d122cb6cf990837817801cfd970f52"},"fixtureNew":{"bytes":14632,"sha256":"6d485bf14ab28c3368a0cb3015726415913d80f31f46127c3206c15e6eec0410","gitBlob":"2e70a11b47420dc11b7ee1abe358789df4b28c36"},"installedNew":{"bytes":14667,"sha256":"b28bce5d63418491160ddbab81a5b25e25500510cfdca1b4f4f8d8ed31ba3456"},"onlyNodeRecovery":True,"newNativeOrOfficialRuntime":False}
BASE_TREE="29486d0027e82ad7bc3ec615d67f7d008941165d"
BASE_CONTROLS=(44979, "185a01691098aabc0080e8c09009096885d9880d60b4d1217ae52f62c06f583a")
PRIOR_PREFIX='dist/r82-combined-fresh-web'
PRIOR={"npm/tria-rs-web-1.0.0.tgz": (3082546, "92fc3d579af79e7590cc69f72ad98db0b8dc0e6ea2197e783727292a669d2447"), "npm/web-package-report.json": (438342, "d3b5abca06a50bdd75f1e220a2fac91bdf57d62fc29758539e63eb8908702ff0"), "sdk-emission.json": (3846, "3378947230414e59ce683fd72485654017a878946b8fdcbc3296d53d2ce7121d"), "strict-receipt.json": (6243, "a68eb5b08ad54f88e9349891b51577e90f17ad569b4e01edabd24346271f020e")}
PRIOR_ORIGIN={"run":52156228436,"job":161278459471,"artifact":17995276637,"artifactName":"r82-combined-fresh-web","originalBytes":6136892,"originalSha256":"d055672abefbbaa5498734d47ad2c5ed648e956849c7a9e2f22e3f63356600d6","acceptedMainQualityRun":"52165849767","acceptedMainIndependentReceiptSha256":"2df7ed37e21315134cc6f80a000f65cab18846b1b2434e6449c5ccde536288ae","acceptedOrdinaryPrQualityRun":52160021238,"acceptedOrdinaryPrIndependentReceiptSha256":"407c89a1e52f6d38f792b727a79d786cef70f637f28f9c2d89f2f20f44e22e1c","strictWebScopedReceipt":"success","wholeProducerHostedConclusion":"success","compiledWasmOrigin":"R82 normalized actual single CPU/GPU WASM and canonical package; V2 Studio keyboard-only repair did not change Web compiler/SDK closure","strictHostedReceiptSha256":"a68eb5b08ad54f88e9349891b51577e90f17ad569b4e01edabd24346271f020e"}
WEB_INPUTS=323
WEB_OUTPUTS=11
WEB_SHA="4a91c4160049ff59c5b66423e3196c9e6bde9671a9a55e33c143b28327a7e29f"
COMPILER={'package.json': (1455, 'ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840'), 'package-lock.json': (745, 'c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037')}
FIXTURE="packages/tria-web/test/r83-part-layer-mask.test.mjs"
TYPES="packages/tria-web/test/r83-part-layer-mask.types.ts"
GUARD="scripts/verify-r83-part-layer-mask.py"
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
 need(re.fullmatch("[0-9]{1,20}",PRIOR_ORIGIN["acceptedMainQualityRun"]) and re.fullmatch("[a-f0-9]{64}",PRIOR_ORIGIN["acceptedMainIndependentReceiptSha256"]),"bound admitted R82 main quality and independent original receipt")
 r=a.repo;head,ht,parent,pt,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}").decode().splitlines()
 need((parent,pt,base,bt)==(a.test,a.test_tree,a.base,a.base_tree) and base=="db331d60c9483d7e58698197f5a393886e9b0063" and parent=="058af78723d7b598d5ed876f7de982ce379d6c7d" and pt=="564061d55ce91c1477032f71eb716df5b9a01478" and bt==BASE_TREE,"exact integrated test-only parent and accepted source tree")
 need(all(re.fullmatch("[a-f0-9]{40}",x) for x in (head,ht,parent,pt,base,bt)) and not git(r,"status","--porcelain","--untracked-files=all"),"clean exact helper")
 for n,p in PINS.items():
  b=(r/n).read_bytes();need(exact(b,p) and b==direct(r,a.test,n)==direct(r,head,n),"exact frozen R83 test-only bytes "+n)
 need(exact(direct(r,a.base,"crates/tria-wasm/src/graph.rs"),BASE_CONTROLS),"exact accepted controls owner source")
 need(git(r,"show","-s","--format=%P",head).decode().split()==[a.test] and git(r,"show","-s","--format=%P",a.test).decode().split()==[a.base],"exact V2 canonical sibling direct sole parent")
 need(exact((r/"scripts/r83-studio-authored-roughness/roughness-browser.cjs").read_bytes(),(35918,"783b4626b2d8ffc5d1acbf9a6d2ddffb42be145f098d4e39a7a02b0e9c0c816c")),"exact independent Studio fixture-only sibling correction; no Studio runtime in SDK job")
 dump(out/"source-pin.json",{"head":head,"tree":ht,"test":parent,"testTree":pt,"base":base,"baseTree":bt,"fixtures":{n:pair((r/n).read_bytes()) for n in PINS},"recovery":RECOVERY})
def receipt(out,n,g,kind,mode,rc,b,e):
 if kind=="native-compile":
  v=g["native_compile"](b,e,rc)
  rows=[load(x) for x in b.splitlines()]
  messages=[x["message"] for x in rows if x.get("reason")=="compiler-message" and x["message"].get("code") and x["message"]["code"]["code"]=="E0599"]
  need(len(messages)==1,"single intended primary Rust diagnostic")
  span=[s for s in messages[0]["spans"] if s["is_primary"]]
  need(len(span)==1 and span[0]["line_start"]==span[0]["line_end"]==5 and span[0]["column_start"]==7 and span[0]["column_end"]==34,"exact frozen primary method span 5:7-34")
  v["primaryColumns"]=[7,34]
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
  need(native==["crates/tria-wasm/src/graph.rs","crates/tria-wasm/src/graph/r83_part_layer_controls.rs","crates/tria-wasm/src/graph/r83_part_layer_tests.rs"],"only three owner native test paths")
  need(exact((work/native[0]).read_bytes(),BASE_CONTROLS) and not git(work,"status","--porcelain","--untracked-files=all"),"exact accepted isolated preprojection")
  for n in native:
   p=work/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(direct(a.repo,a.test,n))
  need(all(exact((work/n).read_bytes(),PINS[n]) for n in native),"exact isolated native projection")
  controls=work/native[0];original=controls.read_bytes()
  decl=b"\n#[cfg(test)]\nmod r83_part_layer_tests;"
  need(original.count(decl)==1,"exact one desired test-module declaration")
  off=original.index(decl)
  healthy=original.replace(decl,b"",1)
  need(healthy[:off]+decl+healthy[off:]==original,"exact byte inverse of desired declaration removal")
  need(original==direct(a.repo,a.base,native[0])+b'\n#[cfg(test)]\nmod r83_part_layer_controls;\n#[cfg(test)]\nmod r83_part_layer_tests;\n',"test-only module declarations byte-exact appended to accepted source")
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
    rc,b,e=capture(out,n,args+["r83_part_layer_native_existing_controls","--","--show-output","--test-threads=1"],work)
    receipt(out,n,g,"native-host","red",rc,b,e)
  for n in native:
   p=work/n
   if n.endswith("/graph.rs"):p.write_bytes(direct(a.repo,a.base,n))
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
 need(all(exact((R/n).read_bytes(),p) for n,p in PRIOR.items()),"one exact independently accepted prior R82 actual fresh archive/report/emission/strict receipt; whole hosted producer successful")
 report=load((R/"npm/web-package-report.json").read_bytes());em=load((R/"sdk-emission.json").read_bytes());archive=R/"npm/tria-rs-web-1.0.0.tgz"
 strict=load((R/"strict-receipt.json").read_bytes());need(all(strict[k]==v for k,v in {"allExact":True,"checkout":"f6778dce6a4d25df8c2e97c5cf4af5181e184fbe","inputCount":323,"outputCount":11,"sdkTests":745,"installedTests":377,"installedTapBlocks":50,"installedTypeFixtures":43,"packageMembers":70,"retainedWitnesses":50,"retainedRawMarkerGroups":35,"all52Witnesses":True,"allNinePriorLessonSemanticsExact":True}.items()) and strict["reportSha256"]==H((R/"npm/web-package-report.json").read_bytes()) and strict["archiveSha256"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][1],"exact R82 Web hosted actual strict receipt")
 need(report["archiveSha256"]==H(archive.read_bytes()) and report["archiveBytes"]==archive.stat().st_size,
      "actual prior canonical package report matches immutable archive")
 need(len([k for k in report if k.endswith("Witness")])==52 and
      len([v for k,v in report.items() if k.endswith("Witness") and "types" in v ])==43,"exact R82 canonical 52 witnesses, 43 types")
 files={}
 with tarfile.open(archive,"r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe exact prior package file")
   b=tar.extractfile(m).read();need(len(b)==m.size,"complete member");files[n]=b
 need(len(files)==len(set(n.casefold() for n in files))==70 and report["files"]==[{"path":n,**pair(b)} for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values()))==9488803 and H(canon([[n,H(b)] for n,b in sorted(files.items())]))=="6b98386128f33896cf74853b0fe0f91bd2b4f6508a2b0342e3104b9270c09c32","all70 immutable prior report")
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
 need(pair(adapted.encode())=={"bytes":14667,"sha256":"b28bce5d63418491160ddbab81a5b25e25500510cfdca1b4f4f8d8ed31ba3456"},"exact immutable hosted installed-route adaptation")
 p=a.work/Path(FIXTURE).name;p.write_text(adapted)
 (out/"installed-fixture.mjs").write_text(adapted)
 dump(out/"fixture-adaptation.json",{"original":pair(original.encode()),"installed":pair(adapted.encode()),"replacements":REPLACE,"inverseExact":True})
 records={}
 for n,fixture,cwd in (("source",a.repo/FIXTURE,a.repo),("installed",p,a.work)):
  rc,b,e=capture(out,n,["node","--test","--test-reporter=tap",fixture],cwd)
  records[n]=receipt(out,n,g,"node","red",rc,b,e)
 need(records["source"]["controls"]==records["installed"]["controls"] and records["source"]["witnesses"]==records["installed"]["witnesses"],"source and installed independently actual exact gold and absence")
 need(records["source"]["tests"]==records["installed"]["tests"]==8 and records["source"]["positive"]==records["installed"]["positive"]==3 and records["source"]["guardedRed"]==records["installed"]["guardedRed"]==5,"exact R83 old controls")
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
 dump(out/"manifest.json",{"scope":"R83 SDK old actual complete or inconclusive native and Web proof","files":rows})
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ("repo","out","work","prior-dir","compiler-dir"):p.add_argument("--"+n,required=n in ("repo","out","work"),type=Path)
 for n in ("base","base-tree","test","test-tree"):p.add_argument("--"+n,required=True)
 p.add_argument("--lane",choices=("node",),required=True);a=p.parse_args()
 for n in ("repo","out","work","prior_dir","compiler_dir"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 need(not a.out.exists() and not a.out.is_relative_to(a.repo) and not a.work.is_relative_to(a.repo),"new external work/evidence path")
 a.out.mkdir(parents=True);rc=1
 try:
  lineage(a,a.out);g={"__name__":"r83_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
  node(a,a.out,g)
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
