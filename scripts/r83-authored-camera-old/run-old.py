#!/usr/bin/env python3
"""R83 isolated authored-camera old proofs; no downloads, one shared prior package/compiler."""
import argparse,hashlib,json,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path(__file__).resolve().parent
NATIVE=["crates/tria-wasm/src/models.rs","crates/tria-wasm/src/models/r83_authored_cameras_controls.rs","crates/tria-wasm/src/models/r83_authored_cameras_tests.rs"]
FIXTURE="packages/tria-web/test/r83-authored-cameras.test.mjs"
TYPES="packages/tria-web/test/r83-authored-cameras.types.ts"
GUARD="scripts/verify-r83-authored-cameras.py"
OFFICIAL="scripts/r83-authored-cameras-official.mjs"
ANCHOR=b"#[cfg(test)]\nmod r74_obj_sidecars_tests;\n"
ADDED=b"\n#[cfg(test)]\nmod r83_authored_cameras_controls;\n#[cfg(test)]\nmod r83_authored_cameras_tests;\n"
DECL=b"#[cfg(test)]\nmod r83_authored_cameras_tests;\n"
PRIOR_PREFIX="dist/r82-combined-fresh-web"
PRIOR={
 "npm/tria-rs-web-1.0.0.tgz":(3082546,"92fc3d579af79e7590cc69f72ad98db0b8dc0e6ea2197e783727292a669d2447"),
 "npm/web-package-report.json":(438342,"d3b5abca06a50bdd75f1e220a2fac91bdf57d62fc29758539e63eb8908702ff0"),
 "sdk-emission.json":(3846,"3378947230414e59ce683fd72485654017a878946b8fdcbc3296d53d2ce7121d"),
 "strict-receipt.json":(6243,"a68eb5b08ad54f88e9349891b51577e90f17ad569b4e01edabd24346271f020e")}
COMPILER={"package.json":(1455,"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),"package-lock.json":(745,"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037")}
REPLACE={
 '"../src/index.ts"':'"@tria-rs/web"',
 '"../src/gpu.ts"':'"@tria-rs/web/gpu"',
 '"../wasm/tria_wasm.js"':'"@tria-rs/web/wasm"',
 '"../wasm/tria_wasm_gpu.js"':'"@tria-rs/web/wasm/tria_wasm_gpu.js"',
 'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)':'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))',
 'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)':'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'}
WEB_SHA="4a91c4160049ff59c5b66423e3196c9e6bde9671a9a55e33c143b28327a7e29f"
INVENTORY_SHA="6b98386128f33896cf74853b0fe0f91bd2b4f6508a2b0342e3104b9270c09c32"
RET={
 ("tria-assets","r44_gltf_cameras"):["json_and_glb_preserve_camera_resources_and_source_ordinals","selected_scene_keeps_exact_camera_node_mapping","camera_free_and_unbound_legacy_shapes_are_unchanged","semantic_camera_errors_precede_resource_resolution","typed_camera_fields_reject_malformed_and_overflow","signed_ortho_and_large_fov_metadata_are_not_silently_rewritten","camera_metadata_respects_existing_source_and_json_budgets","generated_mesh_instances_do_not_duplicate_camera_bindings"],
 ("tria","r44_gltf_camera_pose"):["nested_camera_omits_scale_but_keeps_world_position","rolled_orthographic_camera_has_authored_bounds_and_parallel_rays","implicit_aspect_and_unsupported_metadata_are_explicit","live_camera_pose_changes_and_removed_node_does_not_retarget","singular_sheared_pose_does_not_invent_a_camera_rotation","finite_authored_cameras_render_and_pick_exact_reference_geometry","animated_camera_only_node_samples_current_motion","existing_native_perspective_glb_export_round_trips_camera","invalid_native_view_has_typed_error_not_partial_state","large_translation_cannot_silently_rotate_camera_direction"],
 ("tria","r67_gltf_authored_camera_export_legacy"):["r67_legacy_authored_camera_metadata_and_plain_export","r67_legacy_explicit_snapshot_last_wins"],
 ("tria","r67_gltf_authored_camera_export_desired"):["r67_desired_authored_hierarchy_alias_and_animation","r67_desired_snapshot_coexistence_and_replacement","r67_desired_mapping_admission"]}
OFFICIAL_MEMBERS={
 "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
 "package/LICENSE":(1081,"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc"),
 "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
 "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
 "package/examples/jsm/loaders/GLTFLoader.js":(119952,"717f702725ebd3b22b5af22f89695b6389b4e0d9c8b5c30ac2a1031f1ed4a671"),
 "package/examples/jsm/utils/BufferGeometryUtils.js":(41512,"fd5a27dce7880979e264b79395d35f123a86835a9ef5b90dc5b4db697abc40c6"),
 "package/examples/jsm/utils/SkeletonUtils.js":(11535,"b1632a703206c3d830de9fcbe515696770d04b71a15ee6b50afa6d2c3298c86f")}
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
 need(p["baseTree"]=="29486d0027e82ad7bc3ec615d67f7d008941165d","accepted R82 V2 content tree")
 head,ht,parent,pt,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}").decode().splitlines()
 need((parent,pt,base,bt)==(a.test,a.test_tree,a.base,a.base_tree) and git(r,"show","-s","--format=%P","HEAD").decode().split()==[a.test] and git(r,"show","-s","--format=%P",a.test).decode().split()==[a.base],"two direct single-parent edges")
 need(not git(r,"status","--porcelain","--untracked-files=all"),"clean exact helper checkout")
 need(set(p["files"])==set(NATIVE+[FIXTURE,TYPES,GUARD,OFFICIAL]),"seven exact owner test-only paths")
 for n,v in p["files"].items():
  b=(r/n).read_bytes()
  need(pair(b)=={k:v[k] for k in ("bytes","sha256")} and git(r,"rev-parse",a.test+":"+n).decode().strip()==v["gitBlob"] and b==direct(r,a.test,n)==direct(r,head,n),"exact canonical frozen path "+n)
 old=direct(r,a.base,NATIVE[0])
 need(H(old)==p["files"][NATIVE[0]]["priorSha256"] and old.count(ANCHOR)==1 and old.replace(ANCHOR,ANCHOR+ADDED)==(r/NATIVE[0]).read_bytes(),"exact existing models.rs plus two owner cfg declarations")
 for n in NATIVE[1:]+[FIXTURE,TYPES,GUARD,OFFICIAL]:
  need(n not in git(r,"ls-tree","-r","--name-only",a.base).decode().splitlines(),"test-only new source path "+n)
 dump(e/"source-pin.json",dict(head=head,tree=ht,base=base,baseTree=bt,test=parent,testTree=pt,fixturePins=pair((HERE/"fixture-pins.json").read_bytes()),files=p["files"],acceptedMainQualityRun=p["acceptedMainQualityRun"],patch=p["patch"]))
 return p
def classify(e,n,fn,z,*args,stderr_empty=False,combined=False):
 rc,b,s=z
 if stderr_empty:need(not s,"actual stderr empty "+n)
 row=fn((b+s if combined else b).decode(),rc,*args)
 row.update(stdout=pair(b),stderr=pair(s),exitFile=pair((e/(n+".exit")).read_bytes()))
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
  need(base.replace(ANCHOR,ANCHOR+ADDED)==original and original.count(DECL)==1,"exact native added modules")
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
   classify(e,n,g["native_old_compile"],capture(e,n,cmd+["--no-run"],w),combined=True)
   (w/NATIVE[0]).write_bytes(healthy);n="native-"+profile+"-healthy"
   row=classify(e,n,g["native"],capture(e,n,cmd+["r83_camera_native_","--","--show-output","--test-threads=1"],w),"old")
   sem={k:row[k] for k in ("passed","markers","wire","packet")}
   if "healthy" in previous:need(sem==previous["healthy"],"exact healthy both profiles")
   else:previous["healthy"]=sem
   for (crate,target),names in RET.items():
    n=profile+"-"+target;cmd2=["cargo","test","--locked","-p",crate,"--all-features","--test",target]
    if profile=="release":cmd2+=["--release"]
    rc,b,s=capture(e,n,cmd2+["--","--show-output","--test-threads=1"],w)
    text=b.decode();got=re.findall(r"^test (.+) \.\.\. ok$",text,re.M)
    need(rc==0 and not re.search(r"^error",s.decode(),re.M) and sorted(got)==sorted(names) and re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",text,re.M)==[str(len(names))],"actual full retained native target "+target)
    marks=[line for line in text.splitlines() if line.startswith("R67_CAMERA_")]
    sem=dict(names=got,markers=marks,passed=len(got))
    if target in previous:need(sem==previous[target],"exact retained across profiles "+target)
    else:previous[target]=sem
    dump(e/(n+".receipt.json"),dict(semantic=sem,stdout=pair(b),stderr=pair(s),exit=rc))
  (w/NATIVE[0]).write_bytes(base)
  for n in NATIVE[1:]:(w/n).unlink()
  need(not git(w,"status","--porcelain","--untracked-files=all") and (w/NATIVE[0]).read_bytes()==base,"exact inverse restored")
  dump(e/"native-projection-restored.json",dict(allExact=True,base=a.base,baseTree=a.base_tree,clean=True))
  dump(e/"native-join.json",dict(allExact=True,assetProfiles=2,oldMissingOneEach=True,healthyEach=2,priorNativeEach=23,semantics=previous))
 finally:
  if w.exists():
   (e/"native-final-status.txt").write_bytes(git(w,"status","--porcelain","--untracked-files=all"))
   subprocess.run(["git","-C",str(a.repo),"worktree","remove","--force",str(w)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
def prior(a,e,pins):
 r=a.prior_dir/PRIOR_PREFIX
 need(all(exact((r/n).read_bytes(),v) for n,v in PRIOR.items()),"exact R82 prior archive/report/emission/strict")
 archive=r/"npm/tria-rs-web-1.0.0.tgz";report=load((r/"npm/web-package-report.json").read_bytes());em=load((r/"sdk-emission.json").read_bytes());strict=load((r/"strict-receipt.json").read_bytes())
 need(strict["allExact"] is True and strict["all52Witnesses"] is True and strict["checkout"]=="f6778dce6a4d25df8c2e97c5cf4af5181e184fbe" and strict["archiveSha256"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][1] and strict["reportSha256"]==PRIOR["npm/web-package-report.json"][1],"genuine admitted prior full strict")
 need(all(strict[k]==v for k,v in {"inputCount":323,"outputCount":11,"sdkTests":745,"installedTests":377,"installedTapBlocks":50,"installedTypeFixtures":43,"packageMembers":70,"retainedWitnesses":50,"retainedRawMarkerGroups":35}.items()),"prior exact strict counts")
 need(report["archiveSha256"]==H(archive.read_bytes()) and report["archiveBytes"]==archive.stat().st_size,"archive and report")
 need(len([k for k in report if k.endswith("Witness")])==52 and len([k for k,v in report.items() if k.endswith("Witness") and "types" in v])==43,"52 witnesses/43 strict declarations")
 files={}
 with tarfile.open(archive,"r:gz") as z:
  for m in z:
   n=m.name.removeprefix("package/")
   need(m.isfile() and m.name.startswith("package/") and not PurePosixPath(n).is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe package member")
   b=z.extractfile(m).read();need(len(b)==m.size,"complete member");files[n]=b
 need(len(files)==len({n.casefold() for n in files})==70 and report["files"]==[{"path":n,**pair(b)} for n,b in sorted(files.items())],"all70 actual canonical member bytes")
 need(report["unpackedBytes"]==sum(map(len,files.values()))==9488803 and H(canonical([[n,H(b)] for n,b in sorted(files.items())]))==INVENTORY_SHA,"exact prior inventory")
 ordinary={n:b for n,b in files.items() if not n.startswith("dist/")};emitted={n:b for n,b in files.items() if n.startswith("dist/")}
 need(len(ordinary)==40 and len(emitted)==30 and set(emitted)==set(em["outputHashes"]),"exact tracked/emitted inventory")
 for n,b in ordinary.items():need(b==direct(a.repo,a.base,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"exact accepted direct package "+n)
 for n,b in emitted.items():need(H(b)==em["outputHashes"][n],"actual prior emission "+n)
 bind=load(files["wasm/BUILD_BINDING.json"]);ins,outs=bind["inputs"]["files"],bind["outputs"]
 need(bind["mode"]=="fresh_build" and len(ins)==323 and len(outs)==11 and bind["inputs"]["sha256"]==H(canonical(ins))==WEB_SHA,"accepted prior binding")
 need(all(H(direct(a.repo,a.base,n))==h for n,h in {**ins,**outs}.items()),"all323+11 accepted direct bytes")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{h}  {n}\n" for n,h in sorted({**ins,**outs}.items())).encode(),"exact source/output stamp")
 dump(e/"prior-package.json",dict(origin={"run":52156228436,"job":161278459471,"artifact":17995276637,"artifactName":"r82-combined-fresh-web","originalBytes":6136892,"originalSha256":"d055672abefbbaa5498734d47ad2c5ed648e956849c7a9e2f22e3f63356600d6","wholeHostedConclusion":"success: admitted full shared Web actual","acceptedMainQualityRun":pins["acceptedMainQualityRun"]},prior={n:pair((r/n).read_bytes()) for n in PRIOR},packageMembers=report["files"],inventorySha256=INVENTORY_SHA,webInputs=323,webOutputs=11,webSha=WEB_SHA,directAcceptedSource=a.base,directAcceptedTree=a.base_tree))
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
  records[n]=classify(e,n,g["web"],capture(e,n,["node","--test","--test-reporter=tap",p],cwd),"old",stderr_empty=True)
 need(records["source"]["markers"]==records["installed"]["markers"] and all(x["cases"]==8 and x["healthy"]==2 and x["intentionalMissing"]==6 and x["packet"] is None for x in records.values()),"actual source and installed two healthy/six deliberate missing")
 tf=a.work/Path(TYPES).name;tf.write_bytes((a.repo/TYPES).read_bytes())
 for scope in ("source","installed"):
  for mode,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
   cfg={"compilerOptions":{"target":"ES2022","module":mode,"moduleResolution":res,"strict":True,"skipLibCheck":False,"noEmit":True,"types":[],"lib":["ES2022","DOM"]},"files":[str(a.repo/TYPES if scope=="source" else tf)]}
   if scope=="source":cfg["compilerOptions"].update(allowImportingTsExtensions=True,paths={"@tria-rs/web/gpu":[str(a.repo/"packages/tria-web/src/gpu.ts")],"@tria-rs/web":[str(a.repo/"packages/tria-web/src/index.ts")]})
   n=scope+"-type-"+res;f=a.work/(n+".json");dump(f,cfg);(e/(n+".json")).write_bytes(f.read_bytes())
   classify(e,n,g["types"],capture(e,n,["node",tsc,"--project",f,"--pretty","false"],a.work),"old",stderr_empty=True)
 need(inventory()==before,"installed bytes immutable after scopes");dump(e/"installed-after.json",inventory())
 dump(e/"node-join.json",dict(allExact=True,actualSourceInstalledEightEach=True,healthyEach=2,intendedAbsenceEach=6,allActualPriorCanonical70=True,strictOldFourModes=True,baseNotAssets=True,markers=records["source"]["markers"]))
def official(a,e,g,pins):
 import struct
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
 dump(e/"reference-source.json",dict(tar=tar,members=rows,version="0.188.0",sameSharedTar=True,scope="explicit finite positive projection and selected world translation only"))
 rc,b,s=capture(e,"node-version",["node","--version"],a.repo);need(rc==0 and b==b"v24.22.3\n" and not s,"actual Node pin")
 source=g["SOURCE"].encode();n=(len(source)+3)//4*4;glb=b"glTF"+struct.pack("<III",2,20+n,n)+b"JSON"+source.ljust(n,b" ")
 need(pair(source)==pins["oracle"]["source"] and pair(glb)==pins["oracle"]["glb"],"independent original wire")
 (e/"camera.gltf").write_bytes(source);(e/"camera.glb").write_bytes(glb)
 classify(e,"official",g["official"],capture(e,"official",["node",a.repo/OFFICIAL,w],a.repo),stderr_empty=True)
 dump(e/"official-join.json",dict(allExact=True,referenceRows=3,finiteScopeOnly=True,pinnedOfficial7=True))
def manifest(e):
 files={}
 for p in sorted(e.rglob("*")):
  need(not p.is_symlink(),"evidence symlink")
  if p.is_file():files[p.relative_to(e).as_posix()]=pair(p.read_bytes())
 dump(e/"manifest.json",dict(scope="R83 isolated native/Web/official authored-camera old actual",files=files))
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
  pins=lineage(a,a.out);g={"__name__":"r83_camera_owner_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
  globals()[a.lane](a,a.out,g,pins)
  status=git(a.repo,"status","--porcelain","--untracked-files=all");(a.out/"checkout-status-after.txt").write_bytes(status);need(not status,"source checkout unmodified")
  dump(a.out/"summary.json",dict(classification="confirmed_guarded_red" if a.lane!="official" else "official_r188_actual_finite_projection_pose",lane=a.lane,failedGuards=[]));rc=0
 except Exception as x:
  dump(a.out/"summary.json",dict(classification="inconclusive",lane=a.lane,errorType=type(x).__name__,error=str(x)))
 finally:manifest(a.out)
 print((a.out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
