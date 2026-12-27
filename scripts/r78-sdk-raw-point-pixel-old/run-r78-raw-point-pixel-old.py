#!/usr/bin/env python3
"""R78 helper-only: exact accepted prior package and independent old SDK missing API."""
import argparse,hashlib,io,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
PINS={'crates/tria-wasm/src/graph.rs': (38453, '8395cd49dbd06ea74821ef2aee66c91614befe1d6e9961be1323cbde7a12092f'), 'crates/tria-wasm/src/graph/r78_raw_point_pixel_controls.rs': (8653, 'd9e1846c599f3b3460a9980753b4f124108f2699f1eb15f192fd61ad8a9f7559'), 'crates/tria-wasm/src/graph/r78_raw_point_pixel_tests.rs': (4626, '567b3a702a4d61eff3894431340a0705f7326bebcd8144615c9f20a823464c4b'), 'packages/tria-web/test/r78-raw-point-pixel.test.mjs': (11269, 'dc2e7d30835b5898b89e48b2a668ef38e1407b20ad7797084eb4df6cf6699d48'), 'packages/tria-web/test/r78-raw-point-pixel.types.ts': (842, '217fb15a962c96b5672c35776294da1a9c41a8b287db8d6ccfc2ed5c9b8e0784'), 'scripts/verify-r78-raw-point-pixel.py': (14100, '03d388c868f967cb6def185691f722b01816b8b1ce4187bd08573d255801c871')}
# Remaining __PIN_*__ placeholders must be replaced from exact accepted R77 main.
BASE_TREE="fd949c44a2362553485cae86de718d832626a163"
BASE_CONTROLS=(38361, 'f258a609e31a9efe46075e6c2dc5e65c422a19723f318ccef9b77e477d5a01fd')
PRIOR_PREFIX="dist/r77-combined-fresh-web"
PRIOR={'npm/tria-rs-web-1.0.0.tgz': (3005588, 'c4896dec94bbd3948f82d36bde59c0033401ef3d9a868cd3d0c837bc5a3f0612'), 'npm/web-package-report.json': (370600, '55f06b6263e1a4453e6ae477e586a81c4d790074a1ef90deb3a1887fef59825e'), 'sdk-emission.json': (3846, '5a1ee270c817f7e7525dd945be19de795a87dc848aff8e52a5043bd72bc4ab40'), 'strict-receipt.json': (6648, '0d7a00c4b1c6d7cf98e3993454eab5a68c5c23b5952c0d7802430ae15e363f88')}
PRIOR_ORIGIN={'run': 52057971884, 'artifact': 17955732177, 'artifactName': 'r77-combined-fresh-web-v2', 'originalBytes': 6007767, 'originalSha256': '652e34dc16b12c2ea0eee589bb5d2769bafbb7326d3dfa307c072a20a2ff71cc', 'acceptedMainQualityRun': 52063367614, 'strictHostedJoin': 'success', 'compiledWasmOrigin': 'R77 V2 exact single fresh CPU and GPU WASM build, actual corrected source', 'strictHostedReceiptSha256': '0d7a00c4b1c6d7cf98e3993454eab5a68c5c23b5952c0d7802430ae15e363f88'}
WEB_INPUTS=297
WEB_OUTPUTS=11
WEB_SHA="07e671ee3ffa5b278c44a10c529727932212d5fbebd8fe229b6eb7956dfbb1e4"
COMPILER={"package.json":(1455,"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),"package-lock.json":(745,"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037")}
FIXTURE="packages/tria-web/test/r78-raw-point-pixel.test.mjs"
TYPES="packages/tria-web/test/r78-raw-point-pixel.types.ts"
GUARD="scripts/verify-r78-raw-point-pixel.py"
REPLACE={'"../src/index.ts"': '"@tria-rs/web"', '"../src/gpu.ts"': '"@tria-rs/web/gpu"', 'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)': 'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))', 'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)': 'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))', '"../wasm/tria_wasm.js"': '"@tria-rs/web/wasm"', '"../wasm/tria_wasm_gpu.js"': '"@tria-rs/web/wasm/tria_wasm_gpu.js"'}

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
 r=a.repo;head,ht,parent,pt,v2,v2t,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}","HEAD~3","HEAD~3^{tree}").decode().splitlines()
 need((parent,pt,base,bt)==(a.test,a.test_tree,a.base,a.base_tree) and base=="860977d59977eb43b973dde5b2b6e5995aa0b95c" and parent=="b7d348a21d9c8b365ecb098ec521f386bc06b5ae" and pt=="1d7eb61c87d0ab39e5d31f7469d35c19473c648b" and bt==BASE_TREE and (v2,v2t)==("23be97ba7bf73a95b1c237712fbca968f81b9129","3fcac4697ad0be97afe9bbaa6ceca51f7786c8fa"),"exact V3 fixture-only child, V2 canonical and accepted source lineage")
 need(all(re.fullmatch("[a-f0-9]{40}",x) for x in (head,ht,parent,pt,base,bt)) and not git(r,"status","--porcelain","--untracked-files=all"),"clean exact helper")
 for n,p in PINS.items():
  b=(r/n).read_bytes();need(exact(b,p) and b==direct(r,a.test,n)==direct(r,head,n),"exact frozen R78 test-only bytes "+n)
 need(exact(direct(r,a.base,"crates/tria-wasm/src/graph.rs"),BASE_CONTROLS),"exact accepted controls owner source")
 need(git(r,"diff","--name-only",v2,parent).decode().splitlines()==[FIXTURE],"V3 exactly one test fixture path")
 current=direct(r,parent,FIXTURE)
 prior=direct(r,v2,FIXTURE)
 need(pair(prior)=={'bytes': 11201, 'sha256': '83cd4a50fa1640475d0713af8418d470fbcb76e078d7e64b98ed65a76102b1d2'} and pair(current)=={'bytes': 11269, 'sha256': 'dc2e7d30835b5898b89e48b2a668ef38e1407b20ad7797084eb4df6cf6699d48'},"exact canonical V2/V3 JS fixture pins")
 subs=[('return {...f,b,gold};', 'return {...f,baselineRgba:b,gold};', 1), ('const {e,b,gold}=f,types=', 'const {e,baselineRgba,gold}=f,types=', 1), ('assert.deepEqual(state(e),before);assert.deepEqual(buffer(e),b);', 'assert.deepEqual(state(e),before);assert.deepEqual(buffer(e),baselineRgba);', 1), ('assert.deepEqual(buffer(e),f.b);', 'assert.deepEqual(buffer(e),f.baselineRgba);', 3)]
 restored=current
 for x,y,n in reversed(subs):
  need(restored.count(y.encode())==n,"exact test-only corrected RGBA baseline references");restored=restored.replace(y.encode(),x.encode())
 need(restored==prior,"V3 literal inverse restores original fixture exactly")
 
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
  need(native==["crates/tria-wasm/src/graph.rs","crates/tria-wasm/src/graph/r78_raw_point_pixel_controls.rs","crates/tria-wasm/src/graph/r78_raw_point_pixel_tests.rs"],"only three owner native test paths")
  need(exact((work/native[0]).read_bytes(),BASE_CONTROLS) and not git(work,"status","--porcelain","--untracked-files=all"),"exact accepted isolated preprojection")
  for n in native:
   p=work/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(direct(a.repo,a.test,n))
  need(all(exact((work/n).read_bytes(),PINS[n]) for n in native),"exact isolated native projection")
  controls=work/native[0];original=controls.read_bytes()
  decl=b"\n#[cfg(test)]\nmod r78_raw_point_pixel_tests;"
  need(original.count(decl)==1,"exact one desired test-module declaration")
  off=original.index(decl)
  healthy=original.replace(decl,b"",1)
  need(healthy[:off]+decl+healthy[off:]==original,"exact byte inverse of desired declaration removal")
  need(original==direct(a.repo,a.base,native[0])+b'\n#[cfg(test)]\nmod r78_raw_point_pixel_controls;\n#[cfg(test)]\nmod r78_raw_point_pixel_tests;\n',"test-only module declarations byte-exact appended to accepted source")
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
    rc,b,e=capture(out,n,args+["r78_raw_point_pixel_native_existing_reference","--","--show-output","--test-threads=1"],work)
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
 need(all(exact((R/n).read_bytes(),p) for n,p in PRIOR.items()),"one exact independently accepted prior R77 actual fresh archive/report/emission/strict hosted receipt")
 report=load((R/"npm/web-package-report.json").read_bytes());em=load((R/"sdk-emission.json").read_bytes());archive=R/"npm/tria-rs-web-1.0.0.tgz"
 strict=load((R/"strict-receipt.json").read_bytes());need(all(strict[k]==v for k,v in {'allExact': True, 'checkout': 'bd7ddec12a007d585fa6d7c014f9241ce5d2e298', 'inputCount': 297, 'outputCount': 11, 'sdkTests': 689, 'installedTests': 321, 'installedTapBlocks': 43, 'installedTypeFixtures': 36, 'packageMembers': 70, 'retainedWitnesses': 43}.items()) and strict["reportSha256"]==H((R/"npm/web-package-report.json").read_bytes()),"exact successful R77 V2 prior hosted strict receipt")
 need(report["archiveSha256"]==H(archive.read_bytes()) and report["archiveBytes"]==archive.stat().st_size,
      "actual prior canonical package report matches immutable archive")
 need(len([k for k in report if k.endswith("Witness")])==45 and
      len([v for k,v in report.items() if k.endswith("Witness") and "types" in v])==36,"exact R77 canonical 45 witnesses, 36 types")
 files={}
 with tarfile.open(archive,"r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe exact prior package file")
   b=tar.extractfile(m).read();need(len(b)==m.size,"complete member");files[n]=b
 need(len(files)==len(set(n.casefold() for n in files))==70 and report["files"]==[{"path":n,**pair(b)} for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values()))==9245564 and H(canon([[n,H(b)] for n,b in sorted(files.items())]))=="23b52d47710f515c66affa3ab1f9c73788e2aefbca3afff619418c5216051d32","all70 immutable prior report")
 tracked={n:b for n,b in files.items() if not n.startswith("dist/")};emit={n:b for n,b in files.items() if n.startswith("dist/")}
 need(len(tracked)==40 and len(emit)==30 and set(emit)==set(em["outputHashes"]),"exact prior canonical source/emission inventory")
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
 need(pair(adapted.encode())=={'bytes': 11306, 'sha256': '8bea424d1cd2a5af9ec6a79ddc09459bcb36f87b01c25ce218dec2a56ae580d9'},"exact immutable hosted installed-route adaptation")
 p=a.work/Path(FIXTURE).name;p.write_text(adapted)
 (out/"installed-fixture.mjs").write_text(adapted)
 dump(out/"fixture-adaptation.json",{"original":pair(original.encode()),"installed":pair(adapted.encode()),"replacements":REPLACE,"inverseExact":True})
 records={}
 for n,fixture,cwd in (("source",a.repo/FIXTURE,a.repo),("installed",p,a.work)):
  rc,b,e=capture(out,n,["node","--test","--test-reporter=tap",fixture],cwd)
  records[n]=receipt(out,n,g,"node","red",rc,b,e)
 need(records["source"]["controls"]==records["installed"]["controls"] and records["source"]["witnesses"]==records["installed"]["witnesses"],"source and installed independently actual exact gold and absence")
 need(records["source"]["tests"]==records["installed"]["tests"]==8 and records["source"]["positive"]==records["installed"]["positive"]==2 and records["source"]["guardedRed"]==records["installed"]["guardedRed"]==6,"exact R78 old controls")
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
 dump(out/"manifest.json",{"scope":"R78 SDK old actual complete or inconclusive native and Web proof","files":rows})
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
  lineage(a,a.out);g={"__name__":"r77_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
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
