#!/usr/bin/env python3
"""R84 isolated OBJ export old proofs; no downloads, one shared prior package/compiler."""
import argparse,hashlib,json,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path(__file__).resolve().parent
NATIVE=["crates/tria-wasm/src/geometry.rs","crates/tria-wasm/src/geometry/r84_obj_export_controls.rs","crates/tria-wasm/src/geometry/r84_obj_export_tests.rs"]
FIXTURE="packages/tria-web/test/r84-obj-export.test.mjs"
TYPES="packages/tria-web/test/r84-obj-export.types.ts"
GUARD="scripts/verify-r84-obj-export.py"
OFFICIAL="scripts/r84-obj-export-official.mjs"
ADDED=b"\n#[cfg(test)]\nmod r84_obj_export_controls;\n#[cfg(test)]\nmod r84_obj_export_tests;\n"
DECL=b"#[cfg(test)]\nmod r84_obj_export_tests;\n"
PRIOR_PREFIX="dist/r83-combined-fresh-web"
PRIOR={
 "npm/tria-rs-web-1.0.0.tgz":(3099299,"cffba2564993cad65daedecf7c6b5837525f084fc0f5d3dff679cba72544a206"),
 "npm/web-package-report.json":(457948,"2a942ec7dfb585fbc034c7092d46a7e5fff5a17aef5e99c702a206e6e4ce2293"),
 "sdk-emission.json":(3846,"7cd678b9c3b9fc7ad484ec65b825e92b34da25cedc49972a8338cc946cf4a791"),
 "strict-receipt.json":(7044,"0b9683e71e36fddc2631016ac15a823bb784bcfbe579b78d74ae3c4a08f9e643")}
COMPILER={"package.json":(1455,"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),"package-lock.json":(745,"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037")}
REPLACE={
 '"../src/index.ts"':'"@tria-rs/web"',
 '"../src/gpu.ts"':'"@tria-rs/web/gpu"',
 '"../wasm/tria_wasm.js"':'"@tria-rs/web/wasm"',
 '"../wasm/tria_wasm_gpu.js"':'"@tria-rs/web/wasm/tria_wasm_gpu.js"',
 'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)':'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))',
 'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)':'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'}
WEB_SHA="066dd6cc156fc622486f6d3922abb99009c0105a20d3e265a470c028c4b10467"
INVENTORY_SHA="f27f0ebf27623924e5c2809a2f110df0271e01c2af266f5cf5d761df93fc0734"
RET={'r76_position_range_native_': {'names': ['geometry::r76_position_range_controls::r76_position_range_native_existing_whole_update_reference', 'geometry::r76_position_range_tests::r76_position_range_native_atomic_denials', 'geometry::r76_position_range_tests::r76_position_range_native_auto_normals_and_primitive_policy', 'geometry::r76_position_range_tests::r76_position_range_native_same_identity_and_streams'], 'marker': 'R76_POSITION_RANGE_NATIVE '}, 'r77_ply_export_native_': {'names': ['geometry::r77_ply_export_controls::r77_ply_export_native_legacy_exact_and_edit_control', 'geometry::r77_ply_export_tests::r77_ply_export_native_bounded_record_counts_precede_output', 'geometry::r77_ply_export_tests::r77_ply_export_native_loss_and_domain_denials_are_atomic', 'geometry::r77_ply_export_tests::r77_ply_export_native_owned_exact_local_and_range'], 'marker': 'R77_PLY_EXPORT_NATIVE '}, 'r81_stl_export_native_': {'names': ['geometry::r81_stl_export_controls::r81_stl_export_native_legacy_wire_reader_and_range_control', 'geometry::r81_stl_export_tests::r81_stl_export_native_bounded_exact_records_and_output', 'geometry::r81_stl_export_tests::r81_stl_export_native_loss_and_domain_denials_are_atomic', 'geometry::r81_stl_export_tests::r81_stl_export_native_owned_exact_local_and_range'], 'marker': 'R81_STL_EXPORT_NATIVE '}}
OFFICIAL_MEMBERS={
 "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
 "package/LICENSE":(1081,"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc"),
 "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
 "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
 "package/examples/jsm/exporters/OBJExporter.js":(6896,"07ff71681b4aaba69561a6a272f20fd3e16c49ded3329fa361d1c93aa9fcc769")}
def need(v,msg):
 if not v:raise ValueError(msg)
def H(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":H(b)}
def exact(b,p):return (len(b),H(b))==tuple(p)
def canonical(o):return json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def unique(row):
 d={}
 for k,v in row:
  need(k not in d,"duplicate JSON "+k);d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,v):
 need(not p.exists(),"never overwrite evidence "+str(p));p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def capture(e,n,cmd,cwd):
 cmd=[str(v) for v in cmd]
 try:
  p=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);rc,b,s=p.returncode,p.stdout,p.stderr
 except OSError as x:rc,b,s=127,b"",str(x).encode()
 for ext,raw in (("stdout",b),("stderr",s),("exit",(str(rc)+"\n").encode())):(e/(n+"."+ext)).write_bytes(raw)
 dump(e/(n+".command.json"),dict(argv=cmd,cwd=str(cwd),exit=rc))
 return rc,b,s
def lineage(a,e):
 p=load((HERE/"fixture-pins.json").read_bytes());r=a.repo
 need((p["base"],p["baseTree"],p["test"],p["testTree"])==(a.base,a.base_tree,a.test,a.test_tree),"bound exact owner ancestry")
 need(all(re.fullmatch(r"[0-9a-f]{40}",v) for v in (p["base"],p["baseTree"],p["test"],p["testTree"])) and re.fullmatch(r"\d+",p["acceptedMainQualityRun"]),"bound accepted main identity/gate")
 need(p["baseTree"]=="3275c691c041c48e3860846cf98175831ffd4ded" and p["acceptedMainQualityRun"]=="52228767930" and p["acceptedMainSdkReceiptSha256"]=="f94d50e7bf6176c1fabd52bf49170c88fae232c853ce29482ff8f283447e1b24","accepted R83 content tree and main gate")
 head,ht,parent,pt,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}").decode().splitlines()
 need((parent,pt,base,bt)==(a.test,a.test_tree,a.base,a.base_tree) and git(r,"show","-s","--format=%P","HEAD").decode().split()==[a.test] and git(r,"show","-s","--format=%P",a.test).decode().split()==[a.base],"two direct single-parent edges")
 need(not git(r,"status","--porcelain","--untracked-files=all"),"clean exact helper checkout")
 need(set(p["files"])==set(NATIVE+[FIXTURE,TYPES,GUARD,OFFICIAL]),"seven exact owner test-only paths")
 for n,v in p["files"].items():
  b=(r/n).read_bytes()
  need(pair(b)=={k:v[k] for k in ("bytes","sha256")} and git(r,"rev-parse",a.test+":"+n).decode().strip()==v["gitBlob"] and b==direct(r,a.test,n)==direct(r,head,n),"exact canonical frozen path "+n)
 old=direct(r,a.base,NATIVE[0])
 need(H(old)==p["files"][NATIVE[0]]["priorSha256"] and old+ADDED==(r/NATIVE[0]).read_bytes(),"exact existing geometry.rs plus two owner cfg declarations")
 for n in NATIVE[1:]+[FIXTURE,TYPES,GUARD,OFFICIAL]:
  need(n not in git(r,"ls-tree","-r","--name-only",a.base).decode().splitlines(),"test-only new source path "+n)
 dump(e/"source-pin.json",dict(head=head,tree=ht,base=base,baseTree=bt,test=parent,testTree=pt,fixturePins=pair((HERE/"fixture-pins.json").read_bytes()),files=p["files"],acceptedMainQualityRun=p["acceptedMainQualityRun"],acceptedMainSdkReceiptSha256=p["acceptedMainSdkReceiptSha256"],patch=p["patch"]))
 return p
def classify(e,n,fn,z,*args):
 rc,b,st=z
 row=fn(b.decode(),st.decode(),rc,*args)
 row.update(stdout=pair(b),stderr=pair(st),exitFile=pair((e/(n+".exit")).read_bytes()))
 dump(e/(n+".receipt.json"),row)
 return row
def native(a,e,g,pins):
 for n,cmd,v in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
  rc,b,s=capture(e,n,cmd,a.repo);need(rc==0 and not s and b.startswith(v),"actual pinned Rust tools")
 w=a.work;need(not w.exists(),"new isolated native projection")
 subprocess.run(["git","-C",str(a.repo),"worktree","add","--detach",str(w),a.base],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  need(git(w,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[a.base,a.base_tree] and not git(w,"status","--porcelain","--untracked-files=all"),"exact accepted native worktree")
  base=direct(a.repo,a.base,NATIVE[0]);original=direct(a.repo,a.test,NATIVE[0])
  need(base+ADDED==original and original.count(DECL)==1,"exact native added modules")
  i=original.index(DECL);healthy=original[:i]+original[i+len(DECL):]
  need(healthy[:i]+DECL+healthy[i:]==original,"exact only desired declaration inverse")
  for n in NATIVE:
   q=w/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(direct(a.repo,a.test,n));need(q.read_bytes()==direct(a.repo,a.test,n),"exact projection "+n)
  need(set(git(w,"status","--porcelain","--untracked-files=all").decode().splitlines())=={" M "+NATIVE[0],"?? "+NATIVE[1],"?? "+NATIVE[2]},"only own3 native projection")
  dump(e/"native-projection.json",dict(base=a.base,baseTree=a.base_tree,files={n:pair((w/n).read_bytes()) for n in NATIVE},healthy=pair(healthy),removed=pair(DECL),inverseExact=True))
  previous={}
  for profile in ("debug","release"):
   cmd=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features","--features","assets"]
   if profile=="release":cmd+=["--release"]
   (w/NATIVE[0]).write_bytes(original);n="native-"+profile+"-missing"
   classify(e,n,g["native_missing"],capture(e,n,cmd+["--no-run"],w))
   (w/NATIVE[0]).write_bytes(healthy);n="native-"+profile+"-healthy"
   row=classify(e,n,g["native"],capture(e,n,cmd+["r84_obj_export_native_","--","--show-output","--test-threads=1"],w),"old")
   sem={k:row[k] for k in ("passed","markers")}
   if "healthy" in previous:need(sem==previous["healthy"],"exact healthy both profiles")
   else:previous["healthy"]=sem
   for filt,expected in RET.items():
    n=profile+"-"+filt.rstrip("_");rc,b,st=capture(e,n,cmd+[filt,"--","--show-output","--test-threads=1"],w)
    text=b.decode();got=re.findall(r"^test (.+) \.\.\. ok$",text,re.M)
    need(rc==0 and not re.search(r"^error",st.decode(),re.M) and sorted(got)==expected["names"] and re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",text,re.M)==["4"],"actual full retained native target "+filt)
    marks=[line for line in text.splitlines() if line.startswith(expected["marker"])]
    need(len(marks)==4,"exact retained marker count "+filt)
    sem=dict(names=got,markers=marks,passed=len(got))
    if filt in previous:need(sem==previous[filt],"exact retained across profiles "+filt)
    else:previous[filt]=sem
    dump(e/(n+".receipt.json"),dict(semantic=sem,stdout=pair(b),stderr=pair(st),exit=rc))
   n=profile+"-r62_obj_raw_export";cmd2=["cargo","test","--locked","-p","tria-geometry","--all-features","--test","r62_obj_raw_export"]
   if profile=="release":cmd2+=["--release"]
   rc,b,st=capture(e,n,cmd2+["--","--show-output","--test-threads=1"],w)
   text=b.decode(); got=sorted(re.findall(r"^test (.+) \.\.\. ok$",text,re.M))
   names=["r62_desired_line_obj_complete_pairs_and_uv_bytes","r62_desired_point_obj_complete_ordered_bytes","r62_desired_raw_point_and_line_rgb_only_writer","r62_prior_empty_invalid_and_non_obj_formats_unchanged","r62_prior_triangle_obj_complete_bytes_empty_and_rgb_policy"]
   need(rc==0 and not re.search(r"^error",st.decode(),re.M) and got==names and re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",text,re.M)==["5"],"actual existing native R62 OBJ complete target")
   marks=[line for line in text.splitlines() if line.startswith("R62 ")]
   need(len(marks)==10,"all ten retained R62 actual OBJ markers")
   sem=dict(names=got,markers=marks,passed=5)
   if "r62" in previous:need(sem==previous["r62"],"exact retained R62 across profiles")
   else:previous["r62"]=sem
   dump(e/(n+".receipt.json"),dict(semantic=sem,stdout=pair(b),stderr=pair(st),exit=rc))
  (w/NATIVE[0]).write_bytes(base)
  for n in NATIVE[1:]:(w/n).unlink()
  need(not git(w,"status","--porcelain","--untracked-files=all") and (w/NATIVE[0]).read_bytes()==base,"exact inverse restored")
  dump(e/"native-projection-restored.json",dict(allExact=True,base=a.base,baseTree=a.base_tree,clean=True))
  dump(e/"native-join.json",dict(allExact=True,assetProfiles=2,oldMissingTwoEach=True,healthyEach=2,priorNativeEach=17,semantics=previous))
 finally:
  if w.exists():
   (e/"native-final-status.txt").write_bytes(git(w,"status","--porcelain","--untracked-files=all"))
   subprocess.run(["git","-C",str(a.repo),"worktree","remove","--force",str(w)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
def prior(a,e,pins):
 r=a.prior_dir/PRIOR_PREFIX
 shared=a.repo/"scripts/r84-sdk-camera-view-matrices-old/verify-prior-recovery.py"
 need(shared.is_file() and H(shared.read_bytes())=="4ccb096a6008b006a6cd721929aac9656ec2cc89b189bb5250d11ec50f648780","exact shared prior original verifier, no duplicate fetch")
 q={"__name__":"prior_shared_replay"};exec(compile(shared.read_bytes(),str(shared),"exec"),q)
 scope=q["verify"](a.repo,a.prior_dir);need(scope["allExact"] and scope["acceptedMainCanonicalIdentityExact"] and scope["priorRawMembers"]==110,"exact full prior source and main canonical join")
 dump(e/"prior-full-origin.json",scope)
 need(all(exact((r/n).read_bytes(),v) for n,v in PRIOR.items()),"exact R83 prior archive/report/emission/strict")
 archive=r/"npm/tria-rs-web-1.0.0.tgz";report=load((r/"npm/web-package-report.json").read_bytes());em=load((r/"sdk-emission.json").read_bytes());strict=load((r/"strict-receipt.json").read_bytes())
 need(strict["allExact"] is True and strict["all54Witnesses"] is True and strict["checkout"]=="1ed89dbb49a6cedbe4f18877f3c1629b58765d2d" and strict["archiveSha256"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][1] and strict["reportSha256"]==PRIOR["npm/web-package-report.json"][1],"genuine admitted prior full strict")
 need(all(strict[k]==v for k,v in {"inputCount":330,"outputCount":11,"sdkTests":761,"installedTests":393,"installedTapBlocks":52,"installedTypeFixtures":45,"packageMembers":70,"retainedWitnesses":52,"retainedRawMarkerGroups":37}.items()),"prior exact strict counts")
 need(all(strict[k] is v for k,v in {"allNinePriorLessonSemanticsExact":True,"newWasmCompile":False,"priorR83V1FailedRetained":True,"priorR83V1StrictNotRun":True,"priorR83V1OwnerFocusedNotRun":True,"allCurrentPackageExceptReadmeExactV1":True}.items()),"exact historical V1 failure retained, V2 no new compile")
 need(report["archiveSha256"]==H(archive.read_bytes()) and report["archiveBytes"]==archive.stat().st_size,"archive and report")
 need(len([k for k in report if k.endswith("Witness")])==54 and len([k for k,v in report.items() if k.endswith("Witness") and "types" in v])==45,"54 witnesses/45 strict declarations")
 files={}
 with tarfile.open(archive,"r:gz") as z:
  for m in z:
   n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not PurePosixPath(n).is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe package member")
   b=z.extractfile(m).read();need(len(b)==m.size,"complete member");files[n]=b
 need(len(files)==len({n.casefold() for n in files})==70 and report["files"]==[{"path":n,**pair(b)} for n,b in sorted(files.items())],"all70 actual canonical member bytes")
 need(report["unpackedBytes"]==sum(map(len,files.values()))==9551968 and H(canonical([[n,H(b)] for n,b in sorted(files.items())]))==INVENTORY_SHA,"exact prior inventory")
 ordinary={n:b for n,b in files.items() if not n.startswith("dist/")};emitted={n:b for n,b in files.items() if n.startswith("dist/")}
 need(len(ordinary)==40 and len(emitted)==30 and set(emitted)==set(em["outputHashes"]) and len(em["sourceHashes"])==10 and all(n in ordinary and H(ordinary[n])==h for n,h in em["sourceHashes"].items()),"exact tracked/emitted inventory")
 for n,b in ordinary.items():need(b==direct(a.repo,a.base,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"exact accepted direct package "+n)
 for n,b in emitted.items():need(H(b)==em["outputHashes"][n],"actual prior emission "+n)
 bind=load(files["wasm/BUILD_BINDING.json"]);ins,outs=bind["inputs"]["files"],bind["outputs"]
 need(bind["mode"]=="fresh_build" and len(ins)==330 and len(outs)==11 and bind["inputs"]["sha256"]==H(canonical(ins))==WEB_SHA,"accepted prior binding")
 need(all(H(direct(a.repo,a.base,n))==h for n,h in {**ins,**outs}.items()),"all330+11 accepted direct bytes")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{h}  {n}\n" for n,h in sorted({**ins,**outs}.items())).encode(),"exact source/output stamp")
 dump(e/"prior-package.json",dict(origin={"run":52179638493,"job":161353756426,"artifact":18004735103,"artifactName":"r83-combined-fresh-web-v2-recovery","originalBytes":6174165,"originalSha256":"478eb10169b800826d47a4e7554b047c23495283b69f7b6dc63feffe6b984c5b","wholeHostedConclusion":"success: admitted targeted doc-only V2 full shared Web; V1 actual failure retained","acceptedMainQualityRun":pins["acceptedMainQualityRun"],"acceptedMainSdkReceiptSha256":pins["acceptedMainSdkReceiptSha256"]},prior={n:pair((r/n).read_bytes()) for n in PRIOR},packageMembers=report["files"],inventorySha256=INVENTORY_SHA,webInputs=330,webOutputs=11,webSha=WEB_SHA,directAcceptedSource=a.base,directAcceptedTree=a.base_tree))
 return archive.resolve(),files
def node(a,e,g,pins):
 need(a.prior_dir and a.compiler_dir and not a.work.exists(),"single shared prior/compiler; separate owner install")
 archive,files=prior(a,e,pins)
 for n,v in COMPILER.items():need(exact((a.compiler_dir/n).read_bytes(),v) and (a.compiler_dir/n).read_bytes()==direct(a.repo,a.base,"packages/tria-web/"+n),"exact shared locked compiler "+n)
 tsc=a.compiler_dir/"node_modules/typescript/bin/tsc"
 for n,cmd,v in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
  rc,b,s=capture(e,n,cmd,a.repo);need(rc==0 and b==v and not s,"actual pinned tool "+n)
 a.work.mkdir();(a.work/"package.json").write_text('{"private":true,"type":"module"}\n')
 rc,_,_=capture(e,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",archive],a.work);need(rc==0,"local offline owner install")
 installed=a.work/"node_modules/@tria-rs/web"
 def inventory():
  observed={}
  for p in sorted(installed.rglob("*")):
   need(not p.is_symlink(),"installed symlink")
   if p.is_file():observed[p.relative_to(installed).as_posix()]=p.read_bytes()
  need(observed==files,"exact all70 installed canonical bytes")
  return {n:pair(b) for n,b in observed.items()}
 before=inventory();dump(e/"installed-before.json",before)
 original=(a.repo/FIXTURE).read_text();adapted=original
 for x,y in REPLACE.items():
  need(adapted.count(x)==1 and adapted.count(y)==0,"exact route literal");adapted=adapted.replace(x,y)
 inv=adapted
 for x,y in reversed(list(REPLACE.items())):
  need(inv.count(y)==1,"exact inverse route");inv=inv.replace(y,x)
 need(inv==original and pair(adapted.encode())==load((HERE/"installed-pin.json").read_bytes()),"six routes and frozen installed bytes")
 q=a.work/Path(FIXTURE).name;q.write_text(adapted);(e/"installed-fixture.mjs").write_text(adapted)
 dump(e/"fixture-adaptation.json",dict(original=pair(original.encode()),installed=pair(adapted.encode()),replacements=REPLACE,inverseExact=True))
 records={}
 for n,p,cwd in (("source",a.repo/FIXTURE,a.repo),("installed",q,a.work)):
  records[n]=classify(e,n,g["web"],capture(e,n,["node","--test","--test-reporter=tap",p],cwd),"old")
 need(records["source"]["markers"]==records["installed"]["markers"] and all(x["cases"]==8 and x["healthy"]==2 and x["intentionalMissing"]==6 for x in records.values()),"actual source and installed two healthy/six deliberate missing")
 tf=a.work/Path(TYPES).name;tf.write_bytes((a.repo/TYPES).read_bytes())
 for scope in ("source","installed"):
  for mode,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
   cfg={"compilerOptions":{"target":"ES2022","module":mode,"moduleResolution":res,"strict":True,"skipLibCheck":False,"noEmit":True,"types":[],"lib":["ES2022","DOM"]},"files":[str(a.repo/TYPES if scope=="source" else tf)]}
   if scope=="source":cfg["compilerOptions"].update(allowImportingTsExtensions=True,paths={"@tria-rs/web/gpu":[str(a.repo/"packages/tria-web/src/gpu.ts")],"@tria-rs/web":[str(a.repo/"packages/tria-web/src/index.ts")]})
   n=scope+"-type-"+res;f=a.work/(n+".json");dump(f,cfg);(e/(n+".json")).write_bytes(f.read_bytes())
   classify(e,n,g["types"],capture(e,n,["node",tsc,"--project",f,"--pretty","false"],a.work),"old")
 need(inventory()==before,"installed bytes immutable after scopes");dump(e/"installed-after.json",inventory())
 dump(e/"node-join.json",dict(allExact=True,actualSourceInstalledEightEach=True,healthyEach=2,intendedAbsenceEach=6,allActualPriorCanonical70=True,strictOldFourModes=True,bothCpuCapableEntries=True,markers=records["source"]["markers"]))
def official(a,e,g,pins):
 need(a.tar and not a.work.exists(),"one actual shared official tar and unique extraction")
 tar=pair(a.tar.read_bytes());need(tar==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"pinned genuine official r188 tar")
 a.work.mkdir();w=a.work/"node_modules/three";rows={}
 with tarfile.open(a.tar,"r:gz") as z:
  all_members=z.getmembers()
  for n,(size,h) in OFFICIAL_MEMBERS.items():
   ms=[m for m in all_members if m.name==n];need(len(ms)==1 and ms[0].isfile() and ms[0].size==size,"exact official member "+n)
   b=z.extractfile(ms[0]).read();need(exact(b,(size,h)),"official member hash "+n)
   q=w/n.removeprefix("package/");q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b);rows[n]=pair(b)
 need(load((w/"package.json").read_bytes())["version"]=="0.188.0" and (w/"LICENSE").read_bytes().startswith(b"The MIT License"),"actual r188 version and license")
 dump(e/"reference-source.json",dict(tar=tar,members=rows,version="0.188.0",sameSharedTar=True,scope="identity triangle wire, indexed line positions, and identity points only"))
 rc,b,s=capture(e,"node-version",["node","--version"],a.repo);need(rc==0 and b==b"v24.22.3\n" and not s,"actual Node pin")
 oracle=g["cap_oracle"]();need(oracle==pins["oracle"],"independent full exact OBJ byte cap oracle")
 dump(e/"wire-oracle.json",oracle)
 classify(e,"official",g["official"],capture(e,"official",["node",a.repo/OFFICIAL,w],a.repo))
 dump(e/"official-join.json",dict(allExact=True,referenceRows=3,identitySubsetOnly=True,pinnedOfficial5=True))
def manifest(e):
 files={}
 for p in sorted(e.rglob("*")):
  need(not p.is_symlink(),"evidence symlink")
  if p.is_file():files[p.relative_to(e).as_posix()]=pair(p.read_bytes())
 dump(e/"manifest.json",dict(scope="R84 isolated native/Web/official OBJ export old actual",files=files))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ("repo","out","work","prior-dir","compiler-dir","tar"):p.add_argument("--"+n,type=Path,required=n in ("repo","out","work"))
 for n in ("base","base-tree","test","test-tree"):p.add_argument("--"+n,required=True)
 p.add_argument("--lane",choices=("native","node","official"),required=True);a=p.parse_args()
 for n in ("repo","out","work","prior_dir","compiler_dir","tar"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 need(not a.out.exists() and not a.work.exists() and not a.out.is_relative_to(a.repo) and not a.work.is_relative_to(a.repo),"new external isolated owner evidence/work")
 a.out.mkdir(parents=True);rc=1
 try:
  pins=lineage(a,a.out);g={"__name__":"r84_obj_owner_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
  need(g["cap_oracle"]()==pins["oracle"],"complete independent authored OBJ byte/record cap oracle")
  if a.lane!="official":dump(a.out/"wire-oracle.json",pins["oracle"])
  globals()[a.lane](a,a.out,g,pins)
  status=git(a.repo,"status","--porcelain","--untracked-files=all");(a.out/"checkout-status-after.txt").write_bytes(status);need(not status,"source checkout unmodified")
  dump(a.out/"summary.json",dict(classification="confirmed_guarded_red" if a.lane!="official" else "official_r188_actual_obj_identity_subset",lane=a.lane,failedGuards=[]));rc=0
 except Exception as x:
  dump(a.out/"summary.json",dict(classification="inconclusive",lane=a.lane,errorType=type(x).__name__,error=str(x)))
 finally:manifest(a.out)
 print((a.out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
