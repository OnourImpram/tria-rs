#!/usr/bin/env python3
"""R77 exact owner-only test projection; genuine native and shared prior installed Web proof."""
import argparse,hashlib,json,os,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
BASE="e49421299acf045a49c0c4cb439e5ef04e20bbf7";BT="6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6"
TEST="2e391e6c66dba52570a9d27afa7ab7ee95acef8a";TT="b22202b6c3970cd533a9db6e6d639b03d819b934"
LIB='crates/tria-wasm/src/geometry.rs'
NATIVE=['crates/tria-wasm/src/geometry.rs', 'crates/tria-wasm/src/geometry/r77_ply_export_controls.rs', 'crates/tria-wasm/src/geometry/r77_ply_export_tests.rs']
FIXTURE='packages/tria-web/test/r77-ply-export.test.mjs';TYPES='packages/tria-web/test/r77-ply-export.types.ts'
PINS={'crates/tria-wasm/src/geometry.rs': (38556, '3fb1350f621bbb08986ee86fc3346e13dc94277339f9ab35fc0c9cbef22c742a'), 'crates/tria-wasm/src/geometry/r77_ply_export_controls.rs': (7525, '7c104c98f4a8ab68fea3bc650e0816db13c97ef5371ebdb69bbd262cd0562ae5'), 'crates/tria-wasm/src/geometry/r77_ply_export_tests.rs': (7529, '1483dbad51ab9600fdc4565f044e92360f7072cd7eb87127be064bfef214b416'), 'packages/tria-web/test/r77-ply-export.test.mjs': (10996, '091642c7fbf68b0d03161d07e6e84fb43200970a92231098a8ced4c1ba103dd3'), 'packages/tria-web/test/r77-ply-export.types.ts': (563, 'c2c495f39624d99f85c7b8e222257773a5c2b437a68dbe6f1113ccc4875bd8cd')}
BASE_LIB=(38474,"8106009004a798f15d081f1cfd5b38febbf2c9ce3bf6d6c658b39cf7f86da1c3")
PRIOR_ROOT="dist/r76-combined-fresh-web"
PRIOR={"npm/tria-rs-web-1.0.0.tgz":(2990155,"4c89aea0827e9d88497ed17c4a0d9e8355c9d09d5210557512f130c3b209466a"),"npm/web-package-report.json":(353204,"8f8d1bfa947bc895ea9652de322a954698690467752e59ee55b96af66aa7b8be"),"sdk-emission.json":(3846,"fb559f77e604cc68bfcab103891afeec978f5758d12ca894039713433e846f0b"),"strict-receipt.json":(6680,"badfa51f113b1433bfa72e51ea1dcf4045da96179a41a549cea0bc2de2bf5233")}
INPUTS=290;OUTPUTS=11;UNPACKED=9190862;BINDING_SHA="de2d90e5326d695413e9a051f3058ea31a3f32be670458ac942c8fbc264a810a"
COMPILER={"package.json":(1455,"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),"package-lock.json":(745,"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037")}
REPLACE=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),(b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),(b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),(b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'))
def req(v,m):
 if not v:raise ValueError(m)
def H(b):return hashlib.sha256(b).hexdigest()
def meta(b):return dict(bytes=len(b),sha256=H(b))
def exact(b,p):return (len(b),H(b))==p
def uniq(pairs):
 d={}
 for k,v in pairs:req(k not in d,"duplicate JSON key");d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=uniq)
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def canon(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def show(r,c,n):return git(r,"show",c+":"+n)
def capture(out,n,argv,cwd):
 args=[str(x) for x in argv]
 try:p=subprocess.run(args,cwd=cwd,capture_output=True,check=False);rc,b,e=p.returncode,p.stdout,p.stderr
 except OSError as x:rc,b,e=127,b"",str(x).encode()
 (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(f"{rc}\n");dump(out/(n+".command.json"),dict(argv=args,cwd=str(cwd),exit=rc));return rc,b,e
def check(out,n,k,guard,oracle):
 args=[sys.executable,"-B",str(guard),"--kind",k,"--mode","old","--oracle",str(oracle),"--stdout",str(out/(n+".stdout")),"--stderr",str(out/(n+".stderr")),"--exit",str(out/(n+".exit")),"--out",str(out/(n+".receipt.json"))]
 if k=="official":args+=["--samples",str(out/"wire-samples")]
 p=subprocess.run(args,capture_output=True)
 (out/(n+".guard.stdout")).write_bytes(p.stdout);(out/(n+".guard.stderr")).write_bytes(p.stderr);(out/(n+".guard.exit")).write_text(f"{p.returncode}\n")
 req(p.returncode==0,"actual guard failed "+n+": "+p.stderr.decode(errors="replace"));return load((out/(n+".receipt.json")).read_bytes())
def lineage(a,out):
 R=a.repo;req(a.test==TEST and a.test_tree==TT and os.environ.get("R77_TEST")==TEST and os.environ.get("R77_TEST_TREE")==TT and os.environ.get("R77_BASE")==BASE and os.environ.get("R77_BASE_TREE")==BT,"exact canonical source environment")
 head=git(R,"rev-parse","HEAD").decode().strip();req(head==os.environ.get("GITHUB_SHA")==a.helper,"actual direct hosted helper")
 req(git(R,"show","-s","--format=%H %T %P",head).decode().strip()==f"{head} {a.helper_tree} {TEST}","exact helper parent")
 req(git(R,"show","-s","--format=%H %T %P",TEST).decode().strip()==f"{TEST} {TT} {BASE}" and git(R,"rev-parse",BASE+"^{tree}").decode().strip()==BT,"exact canonical test direct accepted parent")
 req(not git(R,"status","--porcelain"),"exact clean hosted source")
 for n,p in PINS.items():req(exact((R/n).read_bytes(),p) and (R/n).read_bytes()==show(R,TEST,n)==show(R,head,n),"exact test-only fixture "+n)
 req(exact(show(R,BASE,LIB),BASE_LIB),"exact accepted raw source")
 scope=git(R,"diff","--name-status",BASE,TEST,"--",*PINS).decode().splitlines()
 req(sorted(scope)==sorted(["M\t"+LIB,*["A\t"+n for n in PINS if n!=LIB]]) and not git(R,"diff","--name-only",TEST,head,"--","crates","packages"),"only five selected owner test paths; helper source unchanged")
 dump(out/"source.json",dict(helper=head,helperTree=a.helper_tree,test=TEST,testTree=TT,accepted=BASE,acceptedTree=BT,fixtures={n:meta((R/n).read_bytes()) for n in PINS},scope=scope))
def native(a,out,HLP):
 R,W=a.repo,a.work;guard=HLP/"verify-r77-ply-export.py";oracle=HLP/"wire-oracle.json"
 for n,args,v in (("rustc",["rustc","-Vv"],b"rustc 1.101.0 "),("cargo",["cargo","-V"],b"cargo 1.101.0 "),("node",["node","-v"],b"v24.22.3\n")):
  rc,b,e=capture(out,n,args,R);req(rc==0 and not e and b.startswith(v),"pinned tool "+n)
 req(a.official_tar and a.reference and not a.reference.exists(),"new upstream root provided archive")
 rc,_,_=capture(out,"reference-extract",[sys.executable,"-B",HLP/"extract-r77-r188.py","--tar",a.official_tar,"--out",a.reference,"--receipt",out/"reference-source.json"],R);req(rc==0,"exact official archive extraction")
 capture(out,"official-reference",["node",HLP/"r77-official-ply.mjs",a.reference,out/"wire-samples"],R);check(out,"official-reference","official",guard,oracle)
 req(not W.exists(),"new isolated native projection");subprocess.run(["git","-C",str(R),"worktree","add","--detach",str(W),BASE],capture_output=True,check=True)
 try:
  for n in NATIVE:
   f=W/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(show(R,TEST,n));req(exact(f.read_bytes(),PINS[n]),"exact owner-only projected source "+n)
  d=(W/LIB).read_bytes();decl=b"#[cfg(test)]\nmod r77_ply_export_tests;\n";control=b"\n#[cfg(test)]\nmod r77_ply_export_controls;\n"
  req(d==show(R,BASE,LIB)+control+decl and d.count(decl)==d.count(control)==1,"only two exact appended test module declarations")
  healthy=d[:-len(decl)];req(healthy+decl==d and healthy==show(R,BASE,LIB)+control,"exact inverse of sole desired module removal")
  # Explicitly compare all tracked/untracked projection path names; other owners cannot leak from canonical source.
  names=git(W,"status","--porcelain","--untracked-files=all").decode().splitlines()
  req(sorted(v[3:] for v in names)==sorted(NATIVE),"exact isolated accepted base + three owner paths")
  dump(out/"projection.json",dict(base=BASE,tree=BT,paths={n:meta((W/n).read_bytes()) for n in NATIVE},healthyLib=meta(healthy),removedDeclarationSha256=H(decl),inverseExact=True))
  checks=[]
  for profile in ("debug","release"):
   rel=["--release"] if profile=="release" else []
   args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]+rel
   for label,features in (("base",[]),("assets",["--features","assets"])):
    (W/LIB).write_bytes(d);n=f"native-{label}-{profile}-compile";capture(out,n,args+features+["--no-run","--message-format=json"],W);checks.append((n,"native-compile"))
    (W/LIB).write_bytes(healthy);n=f"native-{label}-{profile}-healthy";capture(out,n,args+features+["r77_ply_export_native_legacy_","--","--show-output","--test-threads=1"],W);checks.append((n,"native"))
  records={n:check(out,n,k,guard,oracle) for n,k in checks};controls=[v["markers"] for v in records.values() if v["classification"]=="old_healthy_control"]
  req(len(controls)==4 and all(v==controls[0] for v in controls),"all four native actual controls exact")
  (W/LIB).write_bytes(show(R,BASE,LIB))
  for n in NATIVE[1:]:(W/n).unlink()
  req(not git(W,"status","--porcelain"),"exact accepted projection restored")
  dump(out/"projection-restored.json",dict(base=BASE,tree=BT,source=meta((W/LIB).read_bytes()),removed=NATIVE[1:],clean=True))
 finally:subprocess.run(["git","-C",str(R),"worktree","remove","--force",str(W)],capture_output=True,check=True)
def prior(a,out):
 R=a.prior_dir/PRIOR_ROOT
 for n,p in PRIOR.items():req(exact((R/n).read_bytes(),p),"exact admitted R76 V4 actual prior producer "+n)
 report=load((R/"npm/web-package-report.json").read_bytes());em=load((R/"sdk-emission.json").read_bytes());strict=load((R/"strict-receipt.json").read_bytes());archive=R/"npm/tria-rs-web-1.0.0.tgz"
 req(strict["allExact"] is True and strict["checkout"]=="36d42167d06358fe982406b87d322ca3fd44931f" and strict["archiveSha256"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][1] and strict["reportSha256"]==PRIOR["npm/web-package-report.json"][1] and strict["inputCount"]==INPUTS and strict["outputCount"]==OUTPUTS and strict["inputSha256"]==BINDING_SHA,"actual complete prior strict hosted proof")
 req(sum(k.endswith("Witness") for k in report)==43 and H(canon(report["plyGeometryWitness"]))=="d431a0dfbc7a6c12c1cbe22808556ce9ab00219f0e2ac54dc99e2e2beabecca3" and H(canon(report["positionRangeWitness"]))=="330da5fd86bbb879908a21ba5b93da0a21871e6e8f95501c7e4748e0b02132bd" and H(canon(report["spzV3Witness"]))=="10bbfd5794a60d54a0807b40974973a3dceb9b1eafab521e812e854ceab3dda8","exact accepted prior witness inventory")
 req(report["archiveBytes"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][0] and report["archiveSha256"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][1] and em["compiler"]=="Version 6.0.2" and len(em["sourceHashes"])==10 and len(em["outputHashes"])==30,"exact prior archive and emission")
 files={}
 with tarfile.open(archive,"r:gz") as tar:
  for m in tar:
   p=PurePosixPath(m.name);n=m.name.removeprefix("package/");req(m.isfile() and m.name.startswith("package/") and not p.is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe canonical tar member")
   b=tar.extractfile(m).read();req(len(b)==m.size,"complete actual prior member");files[n]=b
 req(len(files)==len({n.casefold() for n in files})==70 and report["files"]==[dict(path=n,**meta(b)) for n,b in sorted(files.items())] and report["unpackedBytes"]==sum(map(len,files.values()))==UNPACKED,"all70 exact actual prior package members")
 tracked={n:b for n,b in files.items() if not n.startswith("dist/")};emit={n:b for n,b in files.items() if n.startswith("dist/")};req(len(tracked)==40 and len(emit)==30 and {n:H(b) for n,b in emit.items()}==em["outputHashes"] and {n:H(b) for n,b in tracked.items() if n.startswith("src/")}==em["sourceHashes"],"all exact prior source/emissions")
 for n,b in tracked.items():req(b==show(a.repo,BASE,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"prior accepted package source "+n)
 binding=load(files["wasm/BUILD_BINDING.json"]);inputs=binding["inputs"]["files"];outputs=binding["outputs"]
 req(binding["mode"]=="fresh_build" and len(inputs)==INPUTS and len(outputs)==OUTPUTS and binding["inputs"]["sha256"]==BINDING_SHA==H(canon(inputs)),"exact admitted prior binding")
 req(all(H(show(a.repo,BASE,n))==d for n,d in {**inputs,**outputs}.items()) and files["wasm/SOURCES.sha256"]=="".join(f"{d}  {n}\n" for n,d in sorted({**inputs,**outputs}.items())).encode(),"301 exact prior direct source/output stamp")
 dump(out/"prior-package.json",dict(prior={n:meta((R/n).read_bytes()) for n in PRIOR},admission=dict(run=52043557467,artifact=17949920682,outerBytes=5987733,outerSha256="d917f5445905824ca39807bffcb4e4dffccfe9c5581fb16a6b0c3091d2c53a31",acceptedMain=BASE,acceptedTree=BT),members=report["files"],webInputs=INPUTS,webOutputs=OUTPUTS))
 return archive.resolve(),files
def node(a,out,HLP):
 W=a.work;R=a.repo;guard=HLP/"verify-r77-ply-export.py";oracle=HLP/"wire-oracle.json"
 req(a.prior_dir and a.compiler_dir and not W.exists(),"single shared prior and compiler")
 archive,files=prior(a,out)
 for n,p in COMPILER.items():req(exact((a.compiler_dir/n).read_bytes(),p) and (a.compiler_dir/n).read_bytes()==show(R,BASE,"packages/tria-web/"+n),"exact single shared compiler "+n)
 tsc=a.compiler_dir/"node_modules/typescript/bin/tsc"
 for n,args,v in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
  rc,b,e=capture(out,n,args,R);req(rc==0 and b==v and not e,"actual pinned tool "+n)
 W.mkdir();(W/"package.json").write_text('{"private":true,"type":"module"}\n')
 rc,_,_=capture(out,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",archive],W);req(rc==0,"actual independent offline install")
 installed=W/"node_modules/@tria-rs/web"
 def inventory():
  d={}
  for p in sorted(installed.rglob("*")):
   req(not p.is_symlink(),"no installed symlinks")
   if p.is_file():d[p.relative_to(installed).as_posix()]=p.read_bytes()
  req(d==files,"all70 immutable actual installed files");return {n:meta(b) for n,b in d.items()}
 before=inventory();dump(out/"installed-before.json",before)
 original=(R/FIXTURE).read_bytes();adapted=original
 for x,y in REPLACE:req(adapted.count(x)==1 and adapted.count(y)==0,"exact canonical packed route");adapted=adapted.replace(x,y)
 inverse=adapted
 for x,y in reversed(REPLACE):req(inverse.count(y)==1,"inverse exact unique route");inverse=inverse.replace(y,x)
 req(inverse==original,"exact six route-only substitutions inverse")
 f=W/Path(FIXTURE).name;f.write_bytes(adapted);(out/"installed-fixture.mjs").write_bytes(adapted);dump(out/"fixture-adaptation.json",dict(original=meta(original),installed=meta(adapted),replacements=[(x.decode(),y.decode()) for x,y in REPLACE],inverseExact=True))
 recs={}
 for n,path,cwd in (("source",R/FIXTURE,R),("installed",f,W)):
  capture(out,n,["node","--test","--test-reporter=tap",path],cwd);recs[n]=check(out,n,"node",guard,oracle)
 req(recs["source"]["witnesses"]==recs["installed"]["witnesses"],"exact old source and installed witnesses")
 tf=W/Path(TYPES).name;tf.write_bytes((R/TYPES).read_bytes())
 for scope in ("source","installed"):
  for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
   cfg=dict(compilerOptions=dict(target="ES2022",module=module,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"]),files=[str(R/TYPES if scope=="source" else tf)])
   if scope=="source":cfg["compilerOptions"].update(allowImportingTsExtensions=True,paths={"@tria-rs/web/gpu":[str(R/"packages/tria-web/src/gpu.ts")],"@tria-rs/web":[str(R/"packages/tria-web/src/index.ts")]})
   n=scope+"-types-"+res;c=W/(n+".json");dump(c,cfg);(out/(n+".json")).write_bytes(c.read_bytes());capture(out,n,["node",tsc,"--project",c,"--pretty","false"],W);check(out,n,"types",guard,oracle)
 req(before==inventory(),"all installed contents unchanged");dump(out/"installed-after.json",before)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ("repo","out","work","reference","official-tar","prior-dir","compiler-dir"):p.add_argument("--"+n,type=Path,required=n in ("repo","out","work"))
 for n in ("test","test-tree","helper","helper-tree"):p.add_argument("--"+n,required=True)
 p.add_argument("--lane",choices=("native","node"),required=True);a=p.parse_args()
 for n in ("repo","out","work","reference","official_tar","prior_dir","compiler_dir"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 HLP=a.repo/"scripts/r77-ply-export-old";out=a.out;req(not out.exists() and not out.is_relative_to(a.repo) and not a.work.is_relative_to(a.repo),"new isolated evidence/projection")
 out.mkdir(parents=True);rc=1
 try:
  lineage(a,out)
  c,b,e=capture(out,"pure-wire",[sys.executable,"-B",HLP/"wire-oracle.py","--out",out/"wire-samples"],a.repo)
  req(c==0 and not e and (out/"wire-samples/wire-oracle.json").read_bytes()==(HLP/"wire-oracle.json").read_bytes(),"exact independent original wire oracle")
  if a.lane=="native":native(a,out,HLP)
  else:node(a,out,HLP)
  req(not git(a.repo,"status","--porcelain"),"exact unchanged helper")
  dump(out/"summary.json",dict(classification="confirmed_guarded_red",lane=a.lane,expectedOnly=True,failedGuards=[]));rc=0
 except Exception as e:dump(out/"summary.json",dict(classification="inconclusive",lane=a.lane,type=type(e).__name__,error=str(e)))
 finally:dump(out/"manifest.json",dict(scope="R77 exact owner old PLY export proof complete or inconclusive",files={p.relative_to(out).as_posix():meta(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file() and not p.is_symlink()}))
 print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
