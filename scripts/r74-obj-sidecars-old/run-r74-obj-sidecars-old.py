#!/usr/bin/env python3
"""R74 old owner-only native projection and exact prior canonical Web proof."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
BASE="5e122ade9efb7abe5ef9bd2a938e724250654223";BT="8d645586dd5270f3a0ac2424be136fc445060fb7"
MODEL="crates/tria-wasm/src/models.rs"
NATIVE=[MODEL,"crates/tria-wasm/src/models/r74_obj_sidecars_controls.rs","crates/tria-wasm/src/models/r74_obj_sidecars_tests.rs"]
FIXTURE="packages/tria-web/test/r74-obj-sidecars.test.mjs";TYPES="packages/tria-web/test/r74-obj-sidecars.types.ts"
PINS={MODEL:(55273,"4637965f70614099889b93fd9cfbb1963641e4837487bcae4f2cb969237367d9"),NATIVE[1]:(9767,"969545874ab8119263daab45ff7928512ba94a3d49beccb2744b7dbb91ab628f"),NATIVE[2]:(8324,"2d74a6d09f5c8b9b77aef6bd7807e97cccaedca188ee45b61cc0504f895d3ebc"),FIXTURE:(13985,"6664fcd6fbf2ae386be4c3da40ede0b69aeb7d023ee38952b6e0832d28e5dba4"),TYPES:(898,"d4d3e89e7efb2119ef5a02b6997b165278d577d7d0bf84b2a104f07b9ad9c81f")}
BASE_MODEL=(55187,"d83b7fc9399414213b2bbdc6d66a447445e7eb88ebe6996ba5fd6e9d4d7ccd41")
PRIOR={"npm/tria-rs-web-1.0.0.tgz":(2812962,"8f0a4acdef4549c01640067f044129ff07dbf65a92427ac62de0c3056d124063"),"npm/web-package-report.json":(300700,"000d58765f665c4fed392b304cd0e0d527f111aaf89bd9aba93e35e613913570"),"sdk-emission.json":(3846,"ff46f01c892b94df9264225d5fd13766e8512b03e90c932f7e8242a9d7b17278")}
RECOVERY=(5534,"a6fa336b5ed34cf37fe07f3fed3432e83fe155e1c1bb465d8b35a4d68e4b2707")
COMPILER={"package.json":(1455,"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),"package-lock.json":(745,"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037")}
REPLACE={"../src/index.ts":"@tria-rs/web","../src/gpu.ts":"@tria-rs/web/gpu","../wasm/tria_wasm.js":"./node_modules/@tria-rs/web/wasm/tria_wasm.js","../wasm/tria_wasm_gpu.js":"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu.js","../wasm/tria_wasm_bg.wasm":"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm","../wasm/tria_wasm_gpu_bg.wasm":"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"}
def need(b,m):
 if not b:raise ValueError(m)
def H(b):return hashlib.sha256(b).hexdigest()
def rec(b):return dict(bytes=len(b),sha256=H(b))
def exact(b,p):return (len(b),H(b))==p
def unique(rows):
 d={}
 for k,v in rows:need(k not in d,"duplicate JSON key");d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def canon(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def git(r,*x):return subprocess.check_output(["git","-C",str(r),*x])
def direct(r,c,n):return git(r,"show",c+":"+n)
def capture(out,n,argv,cwd):
 args=[str(x) for x in argv]
 try:p=subprocess.run(args,cwd=cwd,capture_output=True,check=False);rc,b,e=p.returncode,p.stdout,p.stderr
 except OSError as x:rc,b,e=127,b"",str(x).encode()
 (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(str(rc)+"\n")
 dump(out/(n+".command.json"),dict(argv=args,cwd=str(cwd),exit=rc))
 return rc,b,e
def check(out,n,kind,mode,guard,oracle):
 p=subprocess.run([sys.executable,"-B",str(guard),"--kind",kind,"--mode",mode,"--oracle",str(oracle),"--stdout",str(out/(n+".stdout")),"--stderr",str(out/(n+".stderr")),"--exit",str(out/(n+".exit")),"--out",str(out/(n+".receipt.json"))],capture_output=True)
 (out/(n+".guard.stdout")).write_bytes(p.stdout);(out/(n+".guard.stderr")).write_bytes(p.stderr);(out/(n+".guard.exit")).write_text(str(p.returncode)+"\n")
 need(p.returncode==0,"strict "+n+" actual guard failed: "+p.stderr.decode(errors="replace"))
 return load((out/(n+".receipt.json")).read_bytes())
def lineage(a,out):
 R=a.repo
 head=git(R,"rev-parse","HEAD").decode().strip();need(head==os.environ.get("GITHUB_SHA") and head==a.helper,"direct hosted helper SHA")
 need(git(R,"show","-s","--format=%H %T %P",head).decode().strip()==f"{a.helper} {a.helper_tree} {a.test}","exact direct helper tree/parent")
 need(git(R,"show","-s","--format=%H %T %P",a.test).decode().strip()==f"{a.test} {a.test_tree} {BASE}","exact direct test parent")
 need(git(R,"show","-s","--format=%H %T",BASE).decode().strip()==f"{BASE} {BT}" and not git(R,"status","--porcelain"),"exact accepted tree and clean helper")
 for n,p in PINS.items():need(exact((R/n).read_bytes(),p) and (R/n).read_bytes()==direct(R,a.test,n)==direct(R,head,n),"exact owner fixture "+n)
 need(exact(direct(R,BASE,MODEL),BASE_MODEL),"exact accepted base raw source")
 owner_scope=git(R,"diff","--name-status",BASE,a.test,"--",MODEL,"crates/tria-wasm/src/models",FIXTURE,TYPES).decode().splitlines()
 want=sorted(["M\t"+MODEL,*["A\t"+n for n in PINS if n!=MODEL]])
 need(sorted(owner_scope)==want,"exact five owner test-only path changes")
 need(not git(R,"diff","--name-only",a.test,head,"--","crates","packages"),"helper does not change product or fixture source")
 dump(out/"source.json",dict(helper=head,helperTree=a.helper_tree,test=a.test,testTree=a.test_tree,accepted=BASE,acceptedTree=BT,fixtures={n:rec((R/n).read_bytes()) for n in PINS},scope=owner_scope))
def native(a,out,HLP):
 guard=HLP/"verify-r74-obj-sidecars.py";oracle=HLP/"wire-oracle.json";R=a.repo;W=a.work
 for n,argv,txt in (("rustc",["rustc","-Vv"],b"rustc 1.101.0 "),("cargo",["cargo","-V"],b"cargo 1.101.0 "),("node",["node","-v"],b"v24.22.3\n")):
  rc,b,e=capture(out,n,argv,R);need(rc==0 and not e and b.startswith(txt),"actual pinned tool "+n)
 need(a.official_tar and a.reference and not a.reference.exists(),"fresh official extraction from root-provided tar")
 rc,_,_=capture(out,"reference-extract",[sys.executable,"-B",HLP/"extract-r74-r188.py","--tar",a.official_tar,"--out",a.reference,"--receipt",out/"reference-source.json"],R);need(rc==0,"exact upstream source")
 rc,_,e=capture(out,"official-reference",["node",HLP/"verify-r74-r188-obj-mtl.mjs",a.reference,oracle,out/"official-reference.json"],R);need(rc==0 and not e,"actual genuine upstream metadata/geometry")
 need(not W.exists(),"new exclusive native projection")
 subprocess.run(["git","-C",str(R),"worktree","add","--detach",str(W),BASE],capture_output=True,check=True)
 try:
  for n in NATIVE:
   p=W/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(direct(R,a.test,n));need(exact(p.read_bytes(),PINS[n]),"exact projected owner "+n)
  desired=(W/MODEL).read_bytes();decl=b"\n#[cfg(test)]\nmod r74_obj_sidecars_tests;"
  need(desired.count(decl)==1,"one exact desired module declaration")
  offset=desired.index(decl);healthy=desired.replace(decl,b"",1);need(healthy[:offset]+decl+healthy[offset:]==desired,"byte inverse of desired declaration")
  need(desired.replace(b"\n#[cfg(test)]\nmod r74_obj_sidecars_controls;"+decl+b"\n",b"",1)==direct(R,BASE,MODEL),"only two test declarations")
  dump(out/"projection.json",dict(base=BASE,tree=BT,paths={n:rec((W/n).read_bytes()) for n in NATIVE},healthyModels=rec(healthy),removedDeclarationSha256=H(decl),inverseExact=True))
  records={}
  for profile in ("debug","release"):
   args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+(["--release"] if profile=="release" else [])
   (W/MODEL).write_bytes(desired)
   n=f"native-assets-{profile}-compile";capture(out,n,args+["--features","assets","--no-run","--message-format=json"],W)
   (W/MODEL).write_bytes(healthy)
   n=f"native-assets-{profile}-healthy";capture(out,n,args+["--features","assets","r74_obj_native_existing_","--","--show-output","--test-threads=1"],W)
   n=f"native-base-{profile}-healthy";capture(out,n,args+["r54_base_module_explicit_imported_animation_capability_is_rejected","--","--show-output","--test-threads=1"],W)
  for profile in ("debug","release"):
   for n,k,mode in ((f"native-assets-{profile}-compile","native-compile","old"),(f"native-assets-{profile}-healthy","native-host","old"),(f"native-base-{profile}-healthy","native-host","base")):records[n]=check(out,n,k,mode,guard,oracle)
  need(records["native-assets-debug-healthy"]["markers"]==records["native-assets-release-healthy"]["markers"],"same exact actual native profile controls")
  (W/MODEL).write_bytes(direct(R,BASE,MODEL));[(W/n).unlink() for n in NATIVE[1:]]
  need(not git(W,"status","--porcelain"),"exact restored accepted projection")
  dump(out/"projection-restored.json",dict(base=BASE,tree=BT,models=rec((W/MODEL).read_bytes()),removed=NATIVE[1:],clean=True))
 finally:subprocess.run(["git","-C",str(R),"worktree","remove","--force",str(W)],capture_output=True,check=True)
def prior(a,out):
 R=a.prior_dir/"dist/r73-combined-fresh-web";S=a.recovery_dir/"r73-combined-fresh-web/strict-receipt.json"
 for n,p in PRIOR.items():need(exact((R/n).read_bytes(),p),"exact prior V1 immutable producer "+n)
 need(exact(S.read_bytes(),RECOVERY),"exact separately admitted prior V2 strict receipt")
 report=load((R/"npm/web-package-report.json").read_bytes());em=load((R/"sdk-emission.json").read_bytes());strict=load(S.read_bytes());archive=R/"npm/tria-rs-web-1.0.0.tgz"
 need(strict["allExact"] is True and strict["checkout"]=="b294df364e6cdccbf8155f82085172091abbf65e" and strict["inputCount"]==273 and strict["outputCount"]==11 and strict["packageMembers"]==70,"prior actual V2 scope")
 need(strict["archiveSha256"]==H(archive.read_bytes()) and strict["reportSha256"]==H((R/"npm/web-package-report.json").read_bytes()) and strict["emissionSha256"]==H((R/"sdk-emission.json").read_bytes()),"prior V2 receipt joins exact V1 package")
 files={}
 with tarfile.open(archive,"r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe prior canonical member")
   f=tar.extractfile(m);need(f is not None,"read prior member")
   with f:b=f.read()
   need(len(b)==m.size,"complete prior member");files[n]=b
 need(len(files)==len(set(n.casefold() for n in files))==70 and report["files"]==[dict(path=n,**rec(b)) for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values()))==8693726,"all70 actual prior member receipts")
 tracked={n:b for n,b in files.items() if not n.startswith("dist/")};emit={n:b for n,b in files.items() if n.startswith("dist/")}
 need(len(tracked)==40 and len(emit)==30 and set(emit)==set(em["outputHashes"]),"exact package source/emissions")
 for n,b in tracked.items():need(b==direct(a.repo,BASE,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"accepted main prior package source "+n)
 for n,b in emit.items():need(H(b)==em["outputHashes"][n],"exact prior emitted "+n)
 binding=load(files["wasm/BUILD_BINDING.json"]);inputs=binding["inputs"]["files"];outputs=binding["outputs"]
 need(len(inputs)==273 and len(outputs)==11 and binding["inputs"]["sha256"]=="888ab5f5acb54ed451e0c90da7158ce9a73a617679ec0ee39d6ceadc30c99b11" and H(canon(inputs))==binding["inputs"]["sha256"],"exact accepted prior binding")
 need(all(H(direct(a.repo,BASE,n))==d for n,d in {**inputs,**outputs}.items()),"all exact prior direct bound source/output")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{d}  {n}\n" for n,d in sorted({**inputs,**outputs}.items())).encode(),"exact284 prior binding stamp")
 dump(out/"prior-package.json",dict(archive=rec(archive.read_bytes()),report=rec((R/"npm/web-package-report.json").read_bytes()),emission=rec((R/"sdk-emission.json").read_bytes()),recoveryStrict=rec(S.read_bytes()),members=report["files"],webInputs=273,webOutputs=11))
 return archive.resolve(),files
def node(a,out,HLP):
 W=a.work;R=a.repo;guard=HLP/"verify-r74-obj-sidecars.py";oracle=HLP/"wire-oracle.json"
 need(a.prior_dir and a.recovery_dir and a.compiler_dir and not W.exists(),"shared prior sources, compiler and new independent consumer")
 archive,files=prior(a,out)
 for n,p in COMPILER.items():need(exact((a.compiler_dir/n).read_bytes(),p) and (a.compiler_dir/n).read_bytes()==direct(R,BASE,"packages/tria-web/"+n),"exact shared compiler input")
 tsc=a.compiler_dir/"node_modules/typescript/bin/tsc"
 for n,args,v in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
  rc,b,e=capture(out,n,args,R);need(rc==0 and b==v and not e,"actual exact tools "+n)
 W.mkdir();(W/"package.json").write_text('{"private":true,"type":"module"}\n')
 rc,_,_=capture(out,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",archive],W);need(rc==0,"actual independent offline install")
 installed=W/"node_modules/@tria-rs/web"
 def inventory():
  rows={}
  for p in sorted(installed.rglob("*")):
   need(not p.is_symlink(),"no installed symlink")
   if p.is_file():rows[p.relative_to(installed).as_posix()]=p.read_bytes()
  need(rows==files,"all70 exact installed prior bytes")
  return {n:rec(b) for n,b in rows.items()}
 before=inventory();dump(out/"installed-before.json",before)
 original=(R/FIXTURE).read_text();adapted=original
 for x,y in REPLACE.items():
  # Exact quoted path replacements, no broad source rewrites.
  need(adapted.count(x)==1 and adapted.count(y)==0,"exact source import/URL "+x);adapted=adapted.replace(x,y)
 inverse=adapted
 for x,y in reversed(list(REPLACE.items())):
  need(inverse.count(y)==1,"exact inverse each route");inverse=inverse.replace(y,x)
 need(inverse==original,"exact six route-only substitutions")
 fn=W/Path(FIXTURE).name;fn.write_text(adapted);(out/"installed-fixture.mjs").write_text(adapted);dump(out/"fixture-adaptation.json",dict(original=rec(original.encode()),installed=rec(adapted.encode()),replacements=REPLACE,inverseExact=True))
 recs={}
 for n,f,cwd in (("source",R/FIXTURE,R),("installed",fn,W)):
  capture(out,n,["node","--test","--test-reporter=tap",f],cwd);recs[n]=check(out,n,"node","old",guard,oracle)
 need(recs["source"]["witnesses"]==recs["installed"]["witnesses"],"exact actual source/installed old positive and intended-red witnesses")
 tf=W/Path(TYPES).name;tf.write_bytes((R/TYPES).read_bytes())
 for scope in ("source","installed"):
  for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
   cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"]),files=[str(R/TYPES if scope=="source" else tf)])
   if scope=="source":cfg["compilerOptions"].update(allowImportingTsExtensions=True,paths={"@tria-rs/web/gpu":[str(R/"packages/tria-web/src/gpu.ts")],"@tria-rs/web":[str(R/"packages/tria-web/src/index.ts")]})
   n=scope+"-types-"+res;c=W/(n+".json");dump(c,cfg);(out/(n+".json")).write_bytes(c.read_bytes())
   capture(out,n,["node",tsc,"--project",c,"--pretty","false"],W);check(out,n,"types","old",guard,oracle)
 after=inventory();need(before==after,"all70 prior installed bytes unchanged");dump(out/"installed-after.json",after)
def main():
 p=argparse.ArgumentParser()
 for n in ("repo","out","work","official-tar","reference","prior-dir","recovery-dir","compiler-dir"):p.add_argument("--"+n,type=Path,required=n in ("repo","out","work"))
 for n in ("test","test-tree","helper","helper-tree"):p.add_argument("--"+n,required=True)
 p.add_argument("--lane",choices=("native","node"),required=True);a=p.parse_args()
 for n in ("repo","out","work","official_tar","reference","prior_dir","recovery_dir","compiler_dir"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 HLP=a.repo/"scripts/r74-obj-sidecars-old";out=a.out
 need(not out.exists() and not out.is_relative_to(a.repo) and not a.work.is_relative_to(a.repo),"fresh owner evidence and isolated external worktree")
 out.mkdir(parents=True);rc=1
 try:
  lineage(a,out)
  c,b,e=capture(out,"pure-wire",[sys.executable,"-B",HLP/"wire-oracle.py","--repo",a.repo],a.repo)
  need(c==0 and not e and b==(HLP/"wire-oracle.json").read_bytes(),"exact independent authored fixture wire")
  if a.lane=="native":native(a,out,HLP)
  else:node(a,out,HLP)
  need(not git(a.repo,"status","--porcelain"),"helper source unchanged")
  dump(out/"summary.json",dict(classification="confirmed_guarded_red",lane=a.lane,expectedOnly=True,failedGuards=[]));rc=0
 except Exception as e:
  dump(out/"summary.json",dict(classification="inconclusive",lane=a.lane,type=type(e).__name__,error=str(e)))
 finally:
  dump(out/"manifest.json",dict(scope="R74 exact owner old proof complete or inconclusive",files={p.relative_to(out).as_posix():rec(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file() and not p.is_symlink()}))
 print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
