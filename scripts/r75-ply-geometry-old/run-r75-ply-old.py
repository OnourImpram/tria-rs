#!/usr/bin/env python3
"""R75 old owner-only native projection and exact prior canonical Web proof."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
BASE="a36f07a7518b4dc631627225895ff6f54f23f13c";BT="7b8f113a5c4f366cd998b1acbb37eab0e4617496"
TEST="828ec12e9111a02294f862fdd2b588690f340864";TEST_TREE="720f9fafdea06aac35d14022f833a8549c42addb"
GEOMETRY="crates/tria-wasm/src/geometry.rs"
RAW=[GEOMETRY,"crates/tria-wasm/src/geometry/r75_ply_controls.rs","crates/tria-wasm/src/geometry/r75_ply_import_tests.rs"]
BUDGET="crates/tria-geometry/tests/r75_ply_bounded.rs"
NATIVE=RAW+[BUDGET]
FIXTURE="packages/tria-web/test/r75-ply-geometry.test.mjs";TYPES="packages/tria-web/test/r75-ply-geometry.types.ts"
PINS={GEOMETRY:(34750,"acf438538565a49fcb895128b13b6d8e93243c4ba3b7928d495537b3cf9dcba8"),RAW[1]:(8881,"d1243cd0e9bfcf32d4d7eb230010fe68d94e34cd3a66a6672b86b7d8b58a3384"),RAW[2]:(5016,"6d9c42a90219f44046bfc9119e3f81bab00f9a2ae97573128d62d8126385815e"),BUDGET:(4646,"0d442dbd883ca0e6cfd47bddc6757a08388d87373cb915626593486b63b95a36"),FIXTURE:(16107,"8d267f8d2d7a9944d89ad9e28592b83193e86d2db849b2d8da611a6840add2c6"),TYPES:(773,"ea134fbd42b7a258de6c17271757112601986ddd3a1cb12c74a99c0988b7577b")}
BASE_GEOMETRY=(34674,"235981729de49b8e75e59b1625627bfe66cfcd4cb07e66d59c2408678af83ddd")
# Exact admitted R74 V1 canonical producer and accepted main/mandatory proof; historical hosted strict wrapper is not claimed green.
PRIOR_ROOT="dist/r74-combined-fresh-web"
PRIOR={"npm/tria-rs-web-1.0.0.tgz":(2854459,"fa1f2109f38ad989c15933a800baa8e8da45c33b6e80d276c22ff1812cca6de2"),"npm/web-package-report.json":(312088,"0d506e5cc00d4a01c99f7ff4f7336f4d1a08f02fbd97c4cb5b37ed235e3eb556"),"sdk-emission.json":(3846,"7414277e1f2d66a6a6fd76d186ceb21a982a94163f857e3e3f270f3de3f70d34")}
INPUTS=280;OUTPUTS=11;UNPACKED=8826214;BINDING_SHA="7f0b297c4d8af12f68167f5344f0421a99692899e32aa20d84253a57bb28e82d"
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
 need(a.test==TEST and a.test_tree==TEST_TREE and os.environ.get("R75_TEST")==TEST and os.environ.get("R75_TEST_TREE")==TEST_TREE,"exact canonical test source/expected environment")
 need(os.environ.get("R75_BASE")==BASE and os.environ.get("R75_BASE_TREE")==BT,"exact accepted base environment")
 head=git(R,"rev-parse","HEAD").decode().strip();need(head==os.environ.get("GITHUB_SHA") and head==a.helper,"direct hosted helper SHA")
 need(git(R,"show","-s","--format=%H %T %P",head).decode().strip()==f"{a.helper} {a.helper_tree} {a.test}","exact direct helper tree/parent")
 need(git(R,"show","-s","--format=%H %T %P",a.test).decode().strip()==f"{a.test} {a.test_tree} {BASE}","exact direct test parent")
 need(git(R,"show","-s","--format=%H %T",BASE).decode().strip()==f"{BASE} {BT}" and not git(R,"status","--porcelain"),"exact accepted tree and clean helper")
 for n,p in PINS.items():need(exact((R/n).read_bytes(),p) and (R/n).read_bytes()==direct(R,a.test,n)==direct(R,head,n),"exact owner fixture "+n)
 need(exact(direct(R,BASE,GEOMETRY),BASE_GEOMETRY),"exact accepted base raw source")
 owner_scope=git(R,"diff","--name-status",BASE,a.test,"--",GEOMETRY,"crates/tria-wasm/src/geometry",BUDGET,FIXTURE,TYPES).decode().splitlines()
 want=sorted(["M\t"+GEOMETRY,*["A\t"+n for n in PINS if n!=GEOMETRY]])
 need(sorted(owner_scope)==want,"exact six owner test-only path changes")
 need(not git(R,"diff","--name-only",a.test,head,"--","crates","packages"),"helper does not change product or fixture source")
 dump(out/"source.json",dict(helper=head,helperTree=a.helper_tree,test=a.test,testTree=a.test_tree,accepted=BASE,acceptedTree=BT,fixtures={n:rec((R/n).read_bytes()) for n in PINS},scope=owner_scope))
def native(a,out,HLP):
 guard=HLP/"verify-r75-ply-geometry.py";oracle=HLP/"wire-oracle.json";R=a.repo;W=a.work
 for n,argv,txt in (("rustc",["rustc","-Vv"],b"rustc 1.101.0 "),("cargo",["cargo","-V"],b"cargo 1.101.0 "),("node",["node","-v"],b"v24.22.3\n")):
  rc,b,e=capture(out,n,argv,R);need(rc==0 and not e and b.startswith(txt),"actual pinned tool "+n)
 need(a.official_tar and a.reference and not a.reference.exists(),"fresh official extraction from root-provided tar")
 rc,_,_=capture(out,"reference-extract",[sys.executable,"-B",HLP/"extract-r75-r188.py","--tar",a.official_tar,"--out",a.reference,"--receipt",out/"reference-source.json"],R);need(rc==0,"exact upstream source")
 rc,_,e=capture(out,"official-reference",["node",HLP/"verify-r75-r188-ply.mjs",a.reference,oracle,out/"official-reference.json"],R);need(rc==0 and not e,"actual genuine upstream valid streams")
 # This exact owner reference comes from the actual Node command's output file, not stdout filler.
 p=subprocess.run([sys.executable,"-B",str(guard),"--kind","r188","--mode","old","--oracle",str(oracle),"--stdout",str(out/"official-reference.json"),"--stderr",str(out/"official-reference.stderr"),"--exit",str(out/"official-reference.exit"),"--out",str(out/"official-reference.receipt.json")],capture_output=True)
 (out/"official-reference.guard.stdout").write_bytes(p.stdout);(out/"official-reference.guard.stderr").write_bytes(p.stderr);(out/"official-reference.guard.exit").write_text(f"{p.returncode}\n");need(p.returncode==0,"actual independent official stream classifier")
 need(not W.exists(),"new exclusive native projection")
 subprocess.run(["git","-C",str(R),"worktree","add","--detach",str(W),BASE],capture_output=True,check=True)
 try:
  for n in NATIVE:
   f=W/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(direct(R,a.test,n));need(exact(f.read_bytes(),PINS[n]),"exact projected owner "+n)
  desired=(W/GEOMETRY).read_bytes();decl=b"#[cfg(test)]\nmod r75_ply_import_tests;\n\n"
  need(desired.count(decl)==1,"one exact desired module declaration")
  offset=desired.index(decl);healthy=desired.replace(decl,b"",1);need(healthy[:offset]+decl+healthy[offset:]==desired,"byte inverse of desired declaration")
  both=b"#[cfg(test)]\nmod r75_ply_controls;\n\n"+decl
  need(desired.count(both)==1 and desired.replace(both,b"",1)==direct(R,BASE,GEOMETRY),"only two test declarations")
  dump(out/"projection.json",dict(base=BASE,tree=BT,paths={n:rec((W/n).read_bytes()) for n in NATIVE},healthyGeometry=rec(healthy),removedDeclarationSha256=H(decl),inverseExact=True))
  checks=[]
  for profile in ("debug","release"):
   release=["--release"] if profile=="release" else []
   args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+release
   for label,features in (("base",[]),("assets",["--features","assets"])):
    (W/GEOMETRY).write_bytes(desired);n=f"native-{label}-{profile}-compile";capture(out,n,args+features+["--no-run","--message-format=json"],W);checks.append((n,"raw-compile"))
    (W/GEOMETRY).write_bytes(healthy);n=f"native-{label}-{profile}-healthy";capture(out,n,args+features+["r75_ply_native_existing_","--","--show-output","--test-threads=1"],W);checks.append((n,"raw-host"))
   (W/GEOMETRY).write_bytes(desired)
   n=f"bounded-{profile}-compile";capture(out,n,["cargo","test","--locked","-p","tria-geometry","--test","r75_ply_bounded"]+release+["--no-run","--message-format=json"],W);checks.append((n,"budget-compile"))
  records={n:check(out,n,k,"old",guard,oracle) for n,k in checks}
  controls=[v["markers"] for v in records.values() if v["classification"]=="old_healthy_control"]
  need(len(controls)==4 and all(c==controls[0] for c in controls),"all four exact native controls across features/profiles")
  (W/GEOMETRY).write_bytes(direct(R,BASE,GEOMETRY));[(W/n).unlink() for n in NATIVE if n!=GEOMETRY]
  need(not git(W,"status","--porcelain"),"exact restored accepted projection")
  dump(out/"projection-restored.json",dict(base=BASE,tree=BT,geometry=rec((W/GEOMETRY).read_bytes()),removed=[n for n in NATIVE if n!=GEOMETRY],clean=True))
 finally:subprocess.run(["git","-C",str(R),"worktree","remove","--force",str(W)],capture_output=True,check=True)
def prior(a,out):
 R=a.prior_dir/PRIOR_ROOT
 for n,p in PRIOR.items():need(exact((R/n).read_bytes(),p),"exact prior V1 immutable producer "+n)
 report=load((R/"npm/web-package-report.json").read_bytes());em=load((R/"sdk-emission.json").read_bytes());archive=R/"npm/tria-rs-web-1.0.0.tgz"
 need(sum(k.endswith("Witness") for k in report)==39 and H(canon(report["objSidecarsWitness"]))=="d02130167afecf0267ebaa23c4135c62b538eb8b8199368fbd2cc582067c70bd","exact admitted R74 report witness inventory and OBJ proof")
 need(em["compiler"]=="Version 6.0.2" and len(em["sourceHashes"])==10 and len(em["outputHashes"])==30,"exact actual pinned emission inventory")
 files={}
 with tarfile.open(archive,"r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe prior canonical member")
   f=tar.extractfile(m);need(f is not None,"read prior member")
   with f:b=f.read()
   need(len(b)==m.size,"complete prior member");files[n]=b
 need(len(files)==len(set(n.casefold() for n in files))==70 and report["files"]==[dict(path=n,**rec(b)) for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values()))==UNPACKED,"all70 actual prior member receipts")
 tracked={n:b for n,b in files.items() if not n.startswith("dist/")};emit={n:b for n,b in files.items() if n.startswith("dist/")}
 need(len(tracked)==40 and len(emit)==30 and set(emit)==set(em["outputHashes"]),"exact package source/emissions")
 for n,b in tracked.items():need(b==direct(a.repo,BASE,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"accepted main prior package source "+n)
 for n,b in emit.items():need(H(b)==em["outputHashes"][n],"exact prior emitted "+n)
 need({n:H(b) for n,b in tracked.items() if n.startswith("src/")}==em["sourceHashes"],"exact prior ten emitted source TS inputs")
 binding=load(files["wasm/BUILD_BINDING.json"]);inputs=binding["inputs"]["files"];outputs=binding["outputs"]
 need(len(inputs)==INPUTS and len(outputs)==OUTPUTS and binding["inputs"]["sha256"]==BINDING_SHA and H(canon(inputs))==binding["inputs"]["sha256"],"exact accepted prior binding")
 need(all(H(direct(a.repo,BASE,n))==d for n,d in {**inputs,**outputs}.items()),"all exact prior direct bound source/output")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{d}  {n}\n" for n,d in sorted({**inputs,**outputs}.items())).encode(),"exact prior binding stamp")
 dump(out/"prior-package.json",dict(archive=rec(archive.read_bytes()),report=rec((R/"npm/web-package-report.json").read_bytes()),emission=rec((R/"sdk-emission.json").read_bytes()),admission=dict(producerRun=52014249778,producerArtifact=17937809189,producerOuterBytes=5666946,producerOuterSha256="6037ca741fbfa6bb38d02bb1a79627e52a2f847467856882c6e88915d670bf72",acceptedMain=BASE,finalPushRun=52017512046,finalPushDiagnostics=17940011302,finalPushDiagnosticsSha256="ff60b5e55423df3fadf9953d4fe431c1d5d8459a40038e298255fa59ffed38c3",scope="V1 actual canonical tar/report and emission, exact accepted mandatory report replay; no hosted V1 final strict wrapper success claim"),members=report["files"],webInputs=INPUTS,webOutputs=OUTPUTS))
 return archive.resolve(),files
def node(a,out,HLP):
 W=a.work;R=a.repo;guard=HLP/"verify-r75-ply-geometry.py";oracle=HLP/"wire-oracle.json"
 need(a.prior_dir and a.compiler_dir and not W.exists(),"shared prior sources, compiler and new independent consumer")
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
 for n in ("repo","out","work","official-tar","reference","prior-dir","compiler-dir"):p.add_argument("--"+n,type=Path,required=n in ("repo","out","work"))
 for n in ("test","test-tree","helper","helper-tree"):p.add_argument("--"+n,required=True)
 p.add_argument("--lane",choices=("native","node"),required=True);a=p.parse_args()
 for n in ("repo","out","work","official_tar","reference","prior_dir","compiler_dir"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 HLP=a.repo/"scripts/r75-ply-geometry-old";out=a.out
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
  dump(out/"manifest.json",dict(scope="R75 exact owner old proof complete or inconclusive",files={p.relative_to(out).as_posix():rec(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file() and not p.is_symlink()}))
 print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
