#!/usr/bin/env python3
"""R85 exact isolated OLD OBJ runtime proof. One shared prior Web/TS and r188; no downloads."""
import argparse,hashlib,json,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath

HERE=Path(__file__).resolve().parent
MODELS="crates/tria-wasm/src/models.rs"
RAW="crates/tria-wasm/src/models/r85_obj_crossing_tests.rs"
ROOTTEST="crates/tria/tests/r85_obj_proper_crossing.rs"
PROJECTION=(MODELS,RAW,ROOTTEST)
WEB="packages/tria-web/test/r85-obj-crossing.test.mjs"
RETAINED_WEB="packages/tria-web/test/r74-obj-sidecars.test.mjs"
GUARD="scripts/verify-r85-obj-crossing.py"
OFFICIAL="scripts/r85-obj-crossing-official.mjs"
DECL=b"\n#[cfg(test)]\nmod r85_obj_crossing_tests;\n"
BASE="457442ffcc8a72b912d4af3f8e7e06dae65bce15"
BASE_TREE="1655d5948d62fb8326de259f311009637efb0588"
PRIOR_PREFIX="dist/r84-combined-fresh-web"
PRIOR={
 "npm/tria-rs-web-1.0.0.tgz":(3126387,"abdc471be120ae8a519fa5040b8896e8e68d6b35c394d59fc2b75c5c61747bf9"),
 "npm/web-package-report.json":(480178,"ba90c80b203f24371e5ecf6b70b4a41dc6b4ef8bfe008905daa13afd87d2a1d0"),
 "sdk-emission.json":(3846,"05f64f88fdd9815f8b302db271a272b4393ef2b4b6afe37e0d43605d65646b93"),
 "strict-receipt.json":(6426,"855232858cb4634d259dc17d58eec20edfc3b59fd44935052e47f16a434f7eaf")}
COMPILER={"package.json":(1455,"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840"),"package-lock.json":(745,"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037")}
WEB_SHA="5068374a97374c2fb6fa096444780d454ac68ce522ea4f34698e9df79caa16ef"
INVENTORY_SHA="f924b0b20300d6bad507e54994d95e77a91e8bdc888601f9c937512918649f6b"
OFFICIAL_MEMBERS={
 "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
 "package/LICENSE":(1081,"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc"),
 "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
 "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
 "package/examples/jsm/loaders/OBJLoader.js":(23300,"355484026ac163fdeceececaa943b0473a2e169444015cd2209cc7d27b5b894d")}

def need(v,msg):
 if not v:raise ValueError(msg)
def H(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":H(b)}
def literal(b,p):return pair(b)=={k:p[k] for k in ("bytes","sha256")}
def exact(b,p):return (len(b),H(b))==tuple(p)
def canon(o):return json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def unique(rows):
 d={}
 for k,v in rows:
  need(k not in d,"duplicate JSON "+k);d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,v):
 need(not p.exists(),"never overwrite evidence "+str(p));p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def inventory_git(r,rev):return set(git(r,"ls-tree","-r","--name-only",rev).decode().splitlines())
def capture(e,n,cmd,cwd):
 cmd=[str(v)for v in cmd]
 try:p=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);rc,b,s=p.returncode,p.stdout,p.stderr
 except OSError as x:rc,b,s=127,b"",str(x).encode()
 for ext,data in (("stdout",b),("stderr",s),("exit",(str(rc)+"\n").encode())):
  f=e/(n+"."+ext);need(not f.exists(),"immutable raw output");f.write_bytes(data)
 dump(e/(n+".command.json"),dict(argv=cmd,cwd=str(cwd),exit=rc))
 return rc,b,s
def classify(e,n,fn,z,*args):
 rc,b,s=z
 row=fn(b.decode(),s.decode(),rc,*args)
 dump(e/(n+".receipt.json"),{"semantic":row,"stdout":pair(b),"stderr":pair(s),"exitFile":pair((e/(n+".exit")).read_bytes())})
 return row
def lineage(a,e):
 p=load((HERE/"fixture-pins.json").read_bytes());r=a.repo
 want=(BASE,BASE_TREE,a.test,a.test_tree)
 need((p["base"],p["baseTree"],p["test"],p["testTree"])==want==(a.base,a.base_tree,a.test,a.test_tree),"bound exact owner ancestry")
 need(all(re.fullmatch(r"[0-9a-f]{40}",v)for v in want)and p["acceptedMainQualityRun"]=="52258403371" and re.fullmatch(r"[0-9a-f]{64}",p["acceptedMainSdkReceiptSha256"])and re.fullmatch(r"[0-9a-f]{64}",p["sharedPriorVerifierSha256"]),"bound immutable main gates and shared verifier")
 head,ht,parent,pt,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}").decode().splitlines()
 need((base,bt,parent,pt)==want and git(r,"show","-s","--format=%P",head).decode().split()==[a.test]and git(r,"show","-s","--format=%P",a.test).decode().split()==[BASE],"exact two single-parent edges")
 need(git(r,"show","-s","--format=%P",BASE).decode().split()==["d47f6d9bacf63c297c522d0e72d538dd67d7a82f","aba61f1f56c8ffeb65a89cac0c5e45213e8f90fd"],"accepted exact main ordered parents")
 need(not git(r,"status","--porcelain","--untracked-files=all"),"clean exact helper checkout")
 before=inventory_git(r,BASE)
 need(set(p["files"])==set(PROJECTION+(WEB,GUARD,OFFICIAL)),"six exact test-only owner paths")
 for n,row in p["files"].items():
  b=direct(r,a.test,n);v=row["after"]
  need(literal(b,v) and git(r,"rev-parse",a.test+":"+n).decode().strip()==v["blob"] and b==direct(r,head,n)==(r/n).read_bytes(),"current exact canonical frozen path "+n)
  if row["before"]is None:need(n not in before,"new test-only path "+n)
  else:need(n==MODELS and n in before and literal(direct(r,BASE,n),row["before"]),"old exact declaration file")
 orig=direct(r,a.test,MODELS)
 need(orig.count(DECL)==1 and orig.replace(DECL,b"")==direct(r,BASE,MODELS),"exact added cfg(test) module and inverse")
 for n,v in p["sourcePins"].items():
  b=direct(r,BASE,n)
  need(literal(b,v)and b==direct(r,a.test,n)==direct(r,head,n)==(r/n).read_bytes(),"unchanged old source "+n)
 for name,ret in p["retainedNative"].items():
  for n,v in (ret.get("paths") or {ret["path"]:ret["file"]}).items():
   b=direct(r,BASE,n);need(literal(b,v)and b==direct(r,a.test,n)==(r/n).read_bytes(),"exact retained native fixture "+name+"/"+n)
 dump(e/"source-pin.json",dict(head=head,tree=ht,base=base,baseTree=bt,test=parent,testTree=pt,fixturePins=pair((HERE/"fixture-pins.json").read_bytes()),files=p["files"],retainedSource=p["sourcePins"],retainedNative=p["retainedNative"],acceptedMainQualityRun=p["acceptedMainQualityRun"],acceptedMainSdkReceiptSha256=p["acceptedMainSdkReceiptSha256"],patch=p["patch"]))
 return p

def retained_native(e,n,z,ret):
 rc,b,s=z;text=b.decode();names=sorted(re.findall(r"(?m)^test (.+) \.\.\. ok$",text))
 need(rc==0 and not re.search(r"(?m)^error",s.decode())and names==ret["names"]and re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",text)==[str(len(names))],"all exact named retained native "+n)
 markers=sorted(line for line in text.splitlines()if ret["marker"]and line.startswith(ret["marker"]))
 need(not ret["marker"]or len(markers)>0,"actual retained raw markers "+n)
 # R65 and R68 used underscore-delimited source markers, never "R65 "/"R68 ".
 # The V1 raw R65 case actually passed but its incorrect marker prefix aborted
 # before R68 and release. Require all exact R65 V1 rows, and exact source-
 # defined R68 role/case cardinality, before accepting either retained lane.
 if ret["marker"]=="R65_MTL_CPU_":
  need(markers==['R65_MTL_CPU_EXACT glb_bytes=5584 four_emissive_slots=true transform_exact=true workers_exact=true rgba_depth_exact=true', 'R65_MTL_CPU_PRIOR coverage=2400 white_diff=2400 endpoints_exact=true workers_exact=true glb_exact=true', 'R65_MTL_CPU_TARGET old=false selected=true coverage=2400 baked_diff=0 plain_diff=2400 depth_exact=true', 'R65_MTL_CPU_ZERO coverage=2400 no_factor_promotion=true rgba_depth_exact=true glb_exact=true'],"all four literal actual retained R65 native markers "+n)
 if ret["marker"]=="R68_NORM_":
  roles=[x.split()[0]for x in markers]
  need(len(markers)==7 and {k:roles.count(k)for k in set(roles)}=={"R68_NORM_AXIS":2,"R68_NORM_CPU_PRIOR":1,"R68_NORM_CPU":3,"R68_NORM_STAGE_LIMIT":1},"exact seven source-defined retained R68 native marker roles "+n)
  need({x.split()[1]for x in markers if x.startswith("R68_NORM_AXIS ")}=={"case=identity","case=reflected"} and all("linear=true analytic_center=true depth_exact=true rgba=" in x for x in markers if x.startswith("R68_NORM_AXIS ")),"both retained R68 analytic axes "+n)
  need({x.split()[1]for x in markers if x.startswith("R68_NORM_CPU ")}=={"case=plain","case=triplet","case=reflected"} and all("old=false selected=true" in x and "desired_diff=0" in x and x.endswith("workers_exact=true glb_exact=true") for x in markers if x.startswith("R68_NORM_CPU ")),"all three retained selected R68 CPU cases "+n)
  need(any(re.fullmatch(r"R68_NORM_CPU_PRIOR coverage=[1-9][0-9]* plain_exact=true glb_exact=true",x)for x in markers) and "R68_NORM_STAGE_LIMIT old=false selected=true byte_boundary=true missing_boundary=true" in markers,"retained R68 plain and exact stage limits "+n)
 if ret["package"]=="tria-wasm":need(len(markers)==5,"all 5 retained R74 raw native markers")
 row=dict(passed=len(names),names=names,markers=markers)
 dump(e/(n+".receipt.json"),dict(semantic=row,stdout=pair(b),stderr=pair(s),exitFile=pair((e/(n+".exit")).read_bytes())))
 return row

def native(a,e,g,pins):
 for n,cmd,v in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
  rc,b,s=capture(e,n,cmd,a.repo);need(rc==0 and not s and b.startswith(v),"actual pinned native Rust")
 w=a.work;need(not w.exists(),"new isolated old native projection")
 subprocess.run(["git","-C",str(a.repo),"worktree","add","--detach",str(w),BASE],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  need(git(w,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[BASE,BASE_TREE]and not git(w,"status","--porcelain","--untracked-files=all"),"exact accepted native worktree")
  for n in PROJECTION:
   q=w/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(direct(a.repo,a.test,n))
   need(q.read_bytes()==direct(a.repo,a.test,n),"exact own test-only source "+n)
  need(set(git(w,"status","--porcelain","--untracked-files=all").decode().splitlines())=={" M "+MODELS,"?? "+RAW,"?? "+ROOTTEST},"only three own native paths; no other absent SDK API compiled")
  dump(e/"native-projection.json",dict(base=BASE,baseTree=BASE_TREE,files={n:pair((w/n).read_bytes())for n in PROJECTION},onlyOwnNativePaths=True,unrelatedOtherOwnerCfgExcluded=True,exactModelsInverse=True))
  profiles={}
  for profile in ("debug","release"):
   flags=[]if profile=="debug"else["--release"]
   observed_args=["--","--nocapture","--test-threads=1"]
   retained_args=["--","--show-output","--test-threads=1"]
   root_cmd=["cargo","test","--locked","-p","tria","--test","r85_obj_proper_crossing",*flags]
   wasm_cmd=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features","--features","assets",*flags]
   main_row=classify(e,"native-"+profile+"-crossing",g["native"],capture(e,"native-"+profile+"-crossing",root_cmd+observed_args,w),"old")
   raw_row=classify(e,"raw-"+profile+"-crossing",g["raw"],capture(e,"raw-"+profile+"-crossing",wasm_cmd+["r85_obj_raw_"]+observed_args,w),"old")
   need(main_row["passed"]==3 and main_row["failed"]==3 and raw_row["passed"]==1 and raw_row["failed"]==1,"genuine runtime old accepted malformed, not compiler red")
   ret={}
   for name,row in pins["retainedNative"].items():
    rc_cmd=wasm_cmd+[name]if row["package"]=="tria-wasm"else["cargo","test","--locked","-p",row["package"],"--test",name,*flags]
    n=profile+"-retained-"+name.rstrip("_");ret[name]=retained_native(e,n,capture(e,n,rc_cmd+retained_args,w),row)
   need(sum(v["passed"]for v in ret.values())==44,"all 44 retained native tests")
   profiles[profile]={"native":main_row,"raw":raw_row,"retained":ret}
  # Preserve raw byte rows completely. Rust libtest block ordering may differ:
  # compare sorted marker content and exact test/healthy classifications.
  def stable(row):
   if isinstance(row,list):return sorted(row)if all(isinstance(x,str)for x in row)else row
   if isinstance(row,dict):return {k:stable(v)for k,v in row.items()}
   return row
  need(stable(profiles["debug"])==stable(profiles["release"]),"exact old complete semantic raw/native profiles")
  (w/MODELS).write_bytes(direct(a.repo,BASE,MODELS))
  (w/RAW).unlink();(w/ROOTTEST).unlink()
  need(not git(w,"status","--porcelain","--untracked-files=all")and (w/MODELS).read_bytes()==direct(a.repo,BASE,MODELS),"exact isolated three-path projection inverse")
  dump(e/"native-projection-restored.json",dict(allExact=True,base=BASE,baseTree=BASE_TREE,clean=True))
  dump(e/"native-join.json",dict(allExact=True,nativeProfiles=2,rootHealthyEach=3,rootGuardedRuntimeRedEach=3,rawHealthyEach=1,rawGuardedRuntimeRedEach=1,priorNativeEach=44,profiles=profiles))
 finally:
  if w.exists():
   (e/"native-final-status.txt").write_bytes(git(w,"status","--porcelain","--untracked-files=all"))
   subprocess.run(["git","-C",str(a.repo),"worktree","remove","--force",str(w)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)

def prior(a,e,pins):
 r=a.prior_dir/PRIOR_PREFIX
 shared=a.repo/"scripts/r85-sdk-draw-surface-old/verify-prior-fresh.py"
 need(shared.is_file()and H(shared.read_bytes())==pins["sharedPriorVerifierSha256"],"exact shared accepted prior verifier, no download")
 q={"__name__":"prior_shared_replay"};exec(compile(shared.read_bytes(),str(shared),"exec"),q)
 scope=q["verify"](a.repo,a.prior_dir);need(scope["allExact"]and scope["acceptedMainCanonicalIdentityExact"]and scope["priorRawMembers"]==121,"full exact origin/canonical main join")
 dump(e/"prior-full-origin.json",scope)
 need(all(exact((r/n).read_bytes(),v)for n,v in PRIOR.items()),"exact R84 admitted prior archive/report/emission/strict")
 archive=r/"npm/tria-rs-web-1.0.0.tgz";report=load((r/"npm/web-package-report.json").read_bytes());em=load((r/"sdk-emission.json").read_bytes());strict=load((r/"strict-receipt.json").read_bytes())
 need(strict["allExact"]is True and strict["all56Witnesses"]is True and strict["checkout"]=="e5bec7c513a3902d3ecabe4c21dc0f1f93d247de"and strict["archiveSha256"]==PRIOR["npm/tria-rs-web-1.0.0.tgz"][1]and strict["reportSha256"]==PRIOR["npm/web-package-report.json"][1],"genuine successful R84 scoped prior actual strict")
 need(all(strict[k]==v for k,v in {"inputCount":336,"outputCount":11,"sdkTests":777,"installedTests":409,"installedTapBlocks":54,"installedTypeFixtures":47,"packageMembers":70,"retainedWitnesses":54,"retainedRawMarkerGroups":40}.items()),"prior exact 336+11/777/409/54/47 and retained groups")
 need(strict["allNinePriorLessonSemanticsExact"]is True and strict["priorHistoricalWholeProviderFailureRetained"]is True and strict["priorR83V1FailedRetained"]is True,"prior actual retained historical failure and lesson semantics")
 need(report["archiveSha256"]==H(archive.read_bytes())and report["archiveBytes"]==archive.stat().st_size,"complete actual archive and report")
 need(len([k for k in report if k.endswith("Witness")])==56 and len([k for k,v in report.items()if k.endswith("Witness")and "types"in v])==47,"56 witness/47 strict fixture current accepted prior")
 files={};folded=set()
 with tarfile.open(archive,"r:gz")as z:
  for m in z:
   n=m.name.removeprefix("package/")
   need(m.isfile()and m.name.startswith("package/")and not PurePosixPath(n).is_absolute()and "\\" not in n and all(x not in ("",".","..")for x in n.split("/"))and n.casefold()not in folded,"safe unique actual package member")
   b=z.extractfile(m).read();need(len(b)==m.size,"complete actual member")
   files[n]=b;folded.add(n.casefold())
 need(len(files)==70 and report["files"]==[{"path":n,**pair(b)}for n,b in sorted(files.items())],"all70 actual canonical package exact")
 need(report["unpackedBytes"]==sum(map(len,files.values())) and H(canon([[n,H(b)]for n,b in sorted(files.items())]))==INVENTORY_SHA,"exact prior inventory")
 ordinary={n:b for n,b in files.items()if not n.startswith("dist/")};emitted={n:b for n,b in files.items()if n.startswith("dist/")}
 need(len(ordinary)==40 and len(emitted)==30 and set(emitted)==set(em["outputHashes"])and len(em["sourceHashes"])==10 and all(n in ordinary and H(ordinary[n])==h for n,h in em["sourceHashes"].items()),"all prior emitted and tracked inventory")
 for n,b in ordinary.items():need(b==direct(a.repo,BASE,"packages/tria-web/"+n)==(a.repo/"packages/tria-web"/n).read_bytes(),"literal accepted direct package bytes "+n)
 for n,b in emitted.items():need(H(b)==em["outputHashes"][n],"literal actual prior emission "+n)
 bind=load(files["wasm/BUILD_BINDING.json"]);ins,outs=bind["inputs"]["files"],bind["outputs"]
 need(bind["mode"]=="fresh_build"and len(ins)==336 and len(outs)==11 and bind["inputs"]["sha256"]==H(canon(ins))==WEB_SHA,"accepted exact prior binding")
 need(all(H(direct(a.repo,BASE,n))==h for n,h in {**ins,**outs}.items()),"all336+11 accepted direct bytes")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{h}  {n}\n"for n,h in sorted({**ins,**outs}.items())).encode(),"exact accepted source/output stamp")
 cases=report["objSidecarsWitness"]["cases"];need(len(cases)==5,"exact prior R74 five canonical marker rows")
 dump(e/"prior-package.json",dict(origin={"run":52250456216,"job":161580292585,"artifact":18030239516,"artifactName":"r84-combined-fresh-web","originalBytes":6232606,"originalSha256":"2cfe0b681d1ea136f647bd16e559c75b621c26b9fdcdaa4ce9c8d6c849f26905","wholeHostedConclusion":"success","acceptedMainQualityRun":pins["acceptedMainQualityRun"],"acceptedMainSdkReceiptSha256":pins["acceptedMainSdkReceiptSha256"]},prior={n:pair((r/n).read_bytes())for n in PRIOR},packageMembers=report["files"],inventorySha256=INVENTORY_SHA,webInputs=336,webOutputs=11,webSha=WEB_SHA,directAcceptedSource=BASE,directAcceptedTree=BASE_TREE,retainedR74Cases=cases))
 return archive.resolve(),files,cases

def adapt(a,e,source,plan):
 original=(a.repo/source).read_text();name=Path(source).name;expected=plan["fixtures"][name]
 need(pair(original.encode())==expected["source"],"exact source fixture "+name)
 adapted=original
 for x,y in plan["replacements"].items():
  need(adapted.count(x)==1 and adapted.count(y)==0,"exact route literal "+name);adapted=adapted.replace(x,y)
 undo=adapted
 for x,y in reversed(list(plan["replacements"].items())):
  need(undo.count(y)==1,"exact inverse route "+name);undo=undo.replace(y,x)
 need(undo==original and pair(adapted.encode())==expected["installed"],"exact frozen installed fixture derivation "+name)
 q=a.work/name;q.write_text(adapted);(e/("installed-"+name)).write_text(adapted)
 return q,dict(original=pair(original.encode()),installed=pair(adapted.encode()),replacements=plan["replacements"],inverseExact=True)

def retained_web(e,n,z,cases):
 rc,b,s=z;text=b.decode()
 titles=["R74 base entry remains model-free and ordinary CPU geometry","R74 retained asset glTF local caller bytes and ownership control","R74 caller-owned OBJ model, literal sidecars and actual CPU/GLB","R74 caller input boundary and native invalid rows are atomic","R74 exact byte views, caller Map overrides, placement and model retirement"]
 need(rc==0 and not s and re.findall(r"(?m)^ok (\d+) - (.+)$",text)==[(str(i+1),title)for i,title in enumerate(titles)]and not re.search(r"(?m)^not ok",text),"exact five retained old R74 actual source/installed names")
 for key,v in (("tests",5),("suites",0),("pass",5),("fail",0),("cancelled",0),("skipped",0),("todo",0)):need(re.findall(r"(?m)^# "+key+r" (\d+)$",text)==[str(v)],"exact retained R74 TAP "+key)
 need(re.findall(r"(?m)^1\.\.(\d+)$",text)==["5"],"complete retained R74 TAP plan")
 rows=[load(line.removeprefix("# R74_OBJ_WEB "))for line in text.splitlines()if line.startswith("# R74_OBJ_WEB ")]
 need(rows==cases,"exact prior all five already admitted canonical sidecar witnesses")
 row=dict(passed=5,names=titles,markers=rows)
 dump(e/(n+".receipt.json"),dict(semantic=row,stdout=pair(b),stderr=pair(s),exitFile=pair((e/(n+".exit")).read_bytes())))
 return row

def node(a,e,g,pins):
 need(a.prior_dir and a.compiler_dir and not a.work.exists(),"shared one prior/compiler and separate owner work")
 archive,files,kept=prior(a,e,pins)
 for n,v in COMPILER.items():need(exact((a.compiler_dir/n).read_bytes(),v)and (a.compiler_dir/n).read_bytes()==direct(a.repo,BASE,"packages/tria-web/"+n),"exact shared compiler config "+n)
 tsc=a.compiler_dir/"node_modules/typescript/bin/tsc"
 for n,cmd,v in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",tsc,"--version"],b"Version 6.0.2\n")):
  rc,b,s=capture(e,n,cmd,a.repo);need(rc==0 and b==v and not s,"actual pinned shared tool "+n)
 a.work.mkdir();(a.work/"package.json").write_text('{"private":true,"type":"module"}\n')
 rc,_,_=capture(e,"install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",archive],a.work);need(rc==0,"offline isolated actual owner install")
 installed=a.work/"node_modules/@tria-rs/web"
 def inventory():
  observed={}
  for p in sorted(installed.rglob("*")):
   need(not p.is_symlink(),"installed package symlink")
   if p.is_file():observed[p.relative_to(installed).as_posix()]=p.read_bytes()
  need(observed==files,"all70 actual installed canonical bytes")
  return {n:pair(b)for n,b in observed.items()}
 before=inventory();dump(e/"installed-before.json",before)
 plan=load((HERE/"installed-pins.json").read_bytes());q,delta=adapt(a,e,WEB,plan);ret,old_delta=adapt(a,e,RETAINED_WEB,plan)
 dump(e/"fixture-adaptation.json",dict(current=delta,retained=old_delta))
 results={};retained={}
 for n,path,cwd in (("source",a.repo/WEB,a.repo),("installed",q,a.work)):
  results[n]=classify(e,n,g["web"],capture(e,n,["node","--test","--test-reporter=tap",path],cwd),"old")
 for n,path,cwd in (("retained-source",a.repo/RETAINED_WEB,a.repo),("retained-installed",ret,a.work)):
  retained[n]=retained_web(e,n,capture(e,n,["node","--test","--test-reporter=tap",path],cwd),kept)
 need(results["source"]==results["installed"]and len(results["source"]["markers"])==6 and len(results["source"]["healthy"])==2,"complete actual old source and real installed markers")
 need(retained["retained-source"]==retained["retained-installed"],"exact prior R74 source/installed raw witnesses")
 after=inventory();need(before==after,"all70 prior installed bytes immutable");dump(e/"installed-after.json",after)
 dump(e/"node-join.json",dict(allExact=True,allActualPriorCanonical70=True,actualSourceInstalledFourEach=True,healthyEach=2,guardedRuntimeRedEach=2,retainedR74Each=5,retainedR74CanonicalExact=True,noNewAbiOrTypeFixture=True,markers=results["source"]["markers"],retainedMarkers=kept))

def official(a,e,g,pins):
 need(a.tar and not a.work.exists(),"one actual shared official tar, isolated extraction")
 tar=pair(a.tar.read_bytes());need(tar==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"genuine pinned official r188 tar")
 a.work.mkdir();w=a.work/"node_modules/three";rows={}
 with tarfile.open(a.tar,"r:gz")as z:
  allmembers=z.getmembers()
  for n,(size,h)in OFFICIAL_MEMBERS.items():
   ms=[m for m in allmembers if m.name==n];need(len(ms)==1 and ms[0].isfile()and ms[0].size==size,"exact official member "+n)
   b=z.extractfile(ms[0]).read();need(exact(b,(size,h)),"exact official member bytes")
   p=w/n.removeprefix("package/");p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);rows[n]=pair(b)
 need(load((w/"package.json").read_bytes())["version"]=="0.188.0"and (w/"LICENSE").read_bytes().startswith(b"The MIT License"),"actual r188 version/license")
 dump(e/"reference-source.json",dict(tar=tar,members=rows,version="0.188.0",sameSharedTar=True,scope="positive authored triangle and convex planar quad only; no malformed-rejection comparison"))
 rc,b,s=capture(e,"node-version",["node","--version"],a.repo);need(rc==0 and b==b"v24.22.3\n"and not s,"actual Node pin")
 observed=classify(e,"official",g["official"],capture(e,"official",["node",a.repo/OFFICIAL,w],a.repo))
 need(len(observed["results"])==2,"two actual official positives")
 dump(e/"official-join.json",dict(allExact=True,referenceRows=2,positiveOnly=True,noMalformedRejectionClaim=True,pinnedOfficial5=True))

def manifest(e):
 rows={}
 for p in sorted(e.rglob("*")):
  need(not p.is_symlink(),"no raw evidence symlink")
  if p.is_file():rows[p.relative_to(e).as_posix()]=pair(p.read_bytes())
 dump(e/"manifest.json",dict(scope="R85 isolated old OBJ proper crossing actual native/Web/official evidence",files=rows))

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ("repo","out","work","prior-dir","compiler-dir","tar"):p.add_argument("--"+n,type=Path,required=n in ("repo","out","work"))
 for n in ("base","base-tree","test","test-tree"):p.add_argument("--"+n,required=True)
 p.add_argument("--lane",choices=("native","node","official"),required=True);a=p.parse_args()
 for n in ("repo","out","work","prior_dir","compiler_dir","tar"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 need(not a.out.exists()and not a.work.exists()and not a.out.is_relative_to(a.repo)and not a.work.is_relative_to(a.repo),"new isolated owner evidence and work outside checkout")
 a.out.mkdir(parents=True);rc=1
 try:
  pins=lineage(a,a.out);g={"__name__":"r85_obj_owner_guard"};exec(compile((a.repo/GUARD).read_bytes(),GUARD,"exec"),g)
  oracle=g["analytic"]();need(oracle==pins["analytic"],"exact independent integer/authored wire/cap oracle")
  dump(a.out/"analytic-oracle.json",oracle);globals()[a.lane](a,a.out,g,pins)
  status=git(a.repo,"status","--porcelain","--untracked-files=all");(a.out/"checkout-status-after.txt").write_bytes(status);need(not status,"exact original helper checkout unchanged")
  dump(a.out/"summary.json",dict(classification="confirmed_guarded_runtime_red"if a.lane!="official"else"official_r188_actual_obj_positive_subset",lane=a.lane,failedGuards=[]));rc=0
 except Exception as x:
  dump(a.out/"summary.json",dict(classification="inconclusive",lane=a.lane,errorType=type(x).__name__,error=str(x)))
 finally:manifest(a.out)
 print((a.out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
