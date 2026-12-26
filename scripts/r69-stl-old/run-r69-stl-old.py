#!/usr/bin/env python3
"""R69 frozen STL old baseline runner; root alone launches after accepted R68.
Use exact native lane projection to isolate other owners' missing ABI tests.
No placeholder source/provider pins accepted. No product changes.
"""
import argparse,hashlib,io,json,os,re,runpy,stat,subprocess,sys,tarfile,tempfile
from pathlib import Path,PurePosixPath
G=runpy.run_path(str(Path(__file__).with_name("verify-r69-stl-old.py")))
H=G["H"];need=G["need"];load=G["load"];meta=G["meta"]
PACKAGE="packages/tria-web/"
NATIVE="crates/tria-wasm/src/geometry.rs"
RUNTIME=PACKAGE+"test/r69-stl-geometry.test.mjs"
TYPES=PACKAGE+"test/r69-stl-geometry.types.ts"
NATIVE_PINS={
 NATIVE:(34025,"bae59f0df7782ee09234d9338e0199e24280ee928af12a5fd8d1a76788a4d415","d9fca0c3823b0e1053d8074fd5e81339c18d7eda"),
 "crates/tria-wasm/src/geometry/r69_stl_controls.rs":(8491,"57b98d74ff33f50e8314acd6c7d9668e8e78e459cde9a634fba1e3099f8b7160","5c993825711921e89ac6b9830bb40c0639cee286"),
 "crates/tria-wasm/src/geometry/r69_stl_import_tests.rs":(3898,"a1fddcfcca3df68dea112cc92e03d09cf1a8d4f1b4eff21f55b2720fc106367e","dc44d1131a4689984984910994fa83c4e013a23c"),
}
PINS={**NATIVE_PINS,
 RUNTIME:(12256,"b0fd8ecef55b318aae16c3d3fa05a4ff05f4690248df1e9fbb871f3d3e8fa31c","fc7441bbf89212e4b9e31bcd28d9f71b2034b422"),
 TYPES:(832,"50fb6e4503f5d475dc754af0c53a43cfe5f297acc6aec872fbfe750f469290ce","8ca44a9c2dd29d6c5ade8fd52887040c425437b4"),
}
OLD=(33949,"17e308ee1cb54eee9952acbdbe47a857153e7d5c832cb334deac2850a933936f","adb65b893757be309d47b8447c31dcfc80030e1d")
INSERT=b"#[cfg(test)]\nmod r69_stl_controls;\n\n#[cfg(test)]\nmod r69_stl_import_tests;\n\n"
REMOVAL=b"#[cfg(test)]\nmod r69_stl_import_tests;\n\n"
ADAPT=(
 (b'"../src/index.ts"',b'"@tria-rs/web"'),
 (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
 (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
 (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
 (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),
 (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
)
INSTALLED=(12291,"c401009fd70d3ff54063e10cc25c298947d2b6c0e9c8f581eb9cdd9b8f55e219")
HEX40=re.compile("[0-9a-f]{40}");HEX64=re.compile("[0-9a-f]{64}")
def dump(path,i):path.write_text(json.dumps(i,indent=2,sort_keys=True)+"\n")
def git(repo,*args):return subprocess.check_output(["git","-C",str(repo),*args])
def clean(repo):return git(repo,"status","--porcelain","--untracked-files=all")==b""
def direct(repo,rev,path):return git(repo,"show",rev+":"+path)
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def pin(b,p):need((len(b),H(b),blob(b))==p,"exact source bytes")
def capture(out,name,args,cwd):
 cmd=list(map(str,args));r=subprocess.run(cmd,cwd=cwd,capture_output=True)
 for ending,b in ((".stdout",r.stdout),(".stderr",r.stderr),(".exit",(str(r.returncode)+"\n").encode())):
  p=out/(name+ending);need(not p.exists(),"refuse overwrite");p.write_bytes(b)
 dump(out/(name+".command.json"),{"argv":cmd,"cwd":str(cwd),"exit":r.returncode})
 return r.stdout,r.stderr,r.returncode
def classify(out,name,func,args):
 try:
  receipt=func(*args);dump(out/(name+".receipt.json"),receipt);return receipt
 except Exception as e:
  dump(out/(name+".guard-failure.json"),{"classification":"inconclusive","message":str(e),"type":type(e).__name__})
  raise
def source_pins(repo,out,a):
 for k in (a.accepted,a.accepted_tree,a.test,a.test_tree):need(HEX40.fullmatch(k),"exact immutable source pins")
 head,tree,parent,base=git(repo,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~2").decode().splitlines()
 need(parent==a.test and base==a.accepted and git(repo,"rev-parse",base+"^{tree}",parent+"^{tree}").decode().splitlines()==[a.accepted_tree,a.test_tree],"exact helper→test→accepted")
 need(clean(repo),"clean observed source")
 delta=git(repo,"diff","--name-status",base,parent).decode().splitlines()
 for p,v in PINS.items():
  data=(repo/p).read_bytes();pin(data,v)
  need(data==direct(repo,parent,p)==direct(repo,head,p),"frozen test and helper bytes")
  need(("M\t" if p==NATIVE else "A\t")+p in delta,"exact own test-only delta")
 old=direct(repo,base,NATIVE);pin(old,OLD)
 b=direct(repo,parent,NATIVE)
 need(b.count(INSERT)==1 and b.replace(INSERT,b"",1)==old,"exact own native test-only registration, no product mutation")
 base_paths=set(git(repo,"ls-tree","-r","--name-only",base).decode().splitlines())
 need(all(p not in base_paths for p in set(PINS)-{NATIVE}),"no old fixture collision")
 dump(out/"source-pins.json",{"helper":head,"helperTree":tree,"test":parent,"testTree":a.test_tree,"accepted":base,"acceptedTree":a.accepted_tree,"files":{p:{"bytes":v[0],"sha256":v[1],"blob":v[2]} for p,v in PINS.items()}})
 (out/"test-delta.txt").write_bytes(git(repo,"diff","--name-status",base,parent))
 (out/"helper-delta.txt").write_bytes(git(repo,"diff","--name-status",parent,head))
 return head
def native(repo,out,a):
 rr,ee,rc=capture(out,"rustc",["rustc","-vV"],repo);need(rc==0 and rr.startswith(b"rustc 1.101.0 ") and b"host: x86_64-unknown-linux-gnu\n" in rr,"pinned native rustc")
 rr,ee,rc=capture(out,"cargo",["cargo","--version"],repo);need(rc==0 and rr.startswith(b"cargo 1.101.0 "),"pinned Cargo")
 with tempfile.TemporaryDirectory(prefix="r69-stl-projection-") as tmp:
  work=Path(tmp)/"accepted"
  git(repo,"worktree","add","--detach",str(work),a.accepted)
  try:
   need(clean(work) and git(work,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[a.accepted,a.accepted_tree],"exact clean accepted projection")
   for p,v in NATIVE_PINS.items():
    b=direct(repo,a.test,p);pin(b,v);f=work/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b)
   changes=set(git(work,"status","--porcelain","--untracked-files=all").decode().splitlines())
   need(changes=={(" M " if p==NATIVE else "?? ")+p for p in NATIVE_PINS},"only own native changes; no SDK camera desired module in projection")
   (out/"native-projection-status.txt").write_bytes(git(work,"status","--porcelain","--untracked-files=all"))
   path=work/NATIVE;original=path.read_bytes();need(original.count(REMOVAL)==1,"one own desired declaration")
   pos=original.index(REMOVAL);control=original[:pos]+original[pos+len(REMOVAL):]
   need(control[:pos]+REMOVAL+control[pos:]==original,"exact healthy projection inverse")
   dump(out/"native-projection.json",{"base":a.accepted,"baseTree":a.accepted_tree,"original":meta(original),"control":meta(control),"removedLiteral":REMOVAL.decode(),"inverseExact":True,"nativePaths":sorted(NATIVE_PINS)})
   receipts={}
   for feature in ("base","assets"):
    for profile in ("debug","release"):
     label="native-"+feature+"-"+profile
     args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
     if feature=="assets":args+=["--features","assets"]
     if profile=="release":args+=["--release"]
     # Healthy controls run BEFORE missing-method witness; exact source restored even on error.
     try:
      path.write_bytes(control)
      receipts[label+"-healthy"]=classify(out,label+"-healthy",G["healthy"],capture(out,label+"-healthy",args+["geometry::r69_stl_controls::","--","--nocapture","--test-threads=1"],work))
     finally:path.write_bytes(original)
     need(path.read_bytes()==original,"original desired registration restored")
     receipts[label+"-compile"]=classify(out,label+"-compile",G["compile_old"],capture(out,label+"-compile",args+["--no-run","--message-format=json"],work))
     need(path.read_bytes()==original and set(git(work,"status","--porcelain","--untracked-files=all").decode().splitlines())==changes,"exact own projection restored")
   healthy=[r for n,r in receipts.items() if n.endswith("-healthy")]
   need(len(healthy)==4 and len({r["markerDigest"] for r in healthy})==1,"all four healthy marker digests exact")
   dump(out/"native-joined.json",{"classification":G["STATUS"],"healthyTests":8,"compileGuardedRed":4,"profiles":receipts})
  finally:git(repo,"worktree","remove","--force",str(work))
def adapt(b):
 orig=b
 for before,after in ADAPT:
  need(b.count(before)==1 and b.count(after)==0,"unique literal adaptation")
  b=b.replace(before,after)
 inverse=b
 for before,after in reversed(ADAPT):
  need(inverse.count(after)==1,"unique literal inverse");inverse=inverse.replace(after,before)
 need(inverse==orig and (len(b),H(b))==INSTALLED,"exact six adaptations and inverse")
 return b
def inventory(root):
 need(root.is_dir() and not root.is_symlink(),"actual installed package")
 rows=[]
 for p in sorted(root.rglob("*")):
  need(not p.is_symlink(),"installed symlink")
  if p.is_dir():continue
  need(p.is_file(),"nonregular installed member")
  rows.append({"path":p.relative_to(root).as_posix(),**meta(p.read_bytes())})
 return sorted(rows,key=lambda x:x["path"])
def prior_package(repo,out,a):
 cfg_bytes=a.prior_config.read_bytes()
 need(HEX64.fullmatch(a.prior_config_sha) and H(cfg_bytes)==a.prior_config_sha,"immutable accepted prior config required")
 cfg=load(cfg_bytes)
 need(cfg["classification"]=="actual_accepted_r68_prior_sdk" and cfg["accepted_commit"]==a.accepted and cfg["accepted_tree"]==a.accepted_tree,"config bound exact accepted R68")
 need(type(cfg["producer_run"]) is int and cfg["producer_run"]>0 and type(cfg["producer_artifact"]) is int and cfg["producer_artifact"]>0 and cfg["artifact_bytes"]>0 and HEX64.fullmatch(cfg["artifact_sha256"]),"actual prior provider identifiers")
 need(set(cfg["members"])=={"tar","report","emission"} and cfg["member_count"]==70 and cfg["binding_outputs"]==11,"complete exact prior pins")
 members={}
 for k,p in cfg["members"].items():
  rel=PurePosixPath(p["path"]);need(not rel.is_absolute() and ".." not in rel.parts and "\\" not in p["path"],"safe prior artifact relative name")
  f=a.prior_dir/str(rel);b=f.read_bytes();need(meta(b)=={"bytes":p["bytes"],"sha256":p["sha256"]},"immutable exact prior member "+k);members[k]=(f,b)
 tar,raw=members["tar"];report=load(members["report"][1]);em=load(members["emission"][1])
 need((report["archiveSha256"],report["archiveBytes"],report["unpackedBytes"])==(H(raw),len(raw),cfg["unpacked_bytes"]),"actual prior tar and report exact")
 files={}
 with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as t:
  for m in t:
   q=PurePosixPath(m.name);need(m.isfile() and m.name.startswith("package/") and not q.is_absolute() and "\\" not in m.name,"safe regular tar member")
   n=m.name.removeprefix("package/");need(n and all(x not in ("",".","..") for x in n.split("/")) and n not in files,"safe unique npm member")
   b=t.extractfile(m).read();need(len(b)==m.size,"exact archive member length");files[n]=b
 rows=[{"path":n,**meta(b)} for n,b in sorted(files.items())]
 need(len(rows)==len(set(n.casefold() for n in files))==70 and rows==report["files"] and sum(len(b) for b in files.values())==cfg["unpacked_bytes"],"actual all70 full inventory")
 compact=json.dumps([[r["path"],r["sha256"]] for r in rows],separators=(",",":"),ensure_ascii=False).encode()
 need(H(compact)==cfg["inventory_sha256"],"immutable audited all70 member digest")
 source={n:b for n,b in files.items() if not n.startswith("dist/")};emitted={n:b for n,b in files.items() if n.startswith("dist/")}
 need(len(source)==40 and len(emitted)==30,"exact tracked and emitted files")
 for n,b in source.items():
  p=PACKAGE+n;need(b==direct(repo,a.accepted,p)==direct(repo,a.test,p)==(repo/p).read_bytes(),"old source exact accepted and test-only "+p)
 need(em=={"scope":"Actual pinned TypeScript source emission before isolated canonical npm pack","compiler":"Version 6.0.2","sourceHashes":{n:H(b) for n,b in sorted(source.items()) if n.startswith("src/") and n.endswith(".ts")},"outputHashes":{n:H(b) for n,b in sorted(emitted.items())}},"exact actual source and30 emission outputs")
 old=load(files["wasm/BUILD_BINDING.json"]);bound={**old["inputs"]["files"],**old["outputs"]}
 need(old["mode"]=="fresh_build" and len(old["inputs"]["files"])==cfg["binding_inputs"] and len(old["outputs"])==11 and all(H(direct(repo,a.accepted,p))==d for p,d in bound.items()),"fresh package source/output binding exact accepted")
 need(files["wasm/SOURCES.sha256"]=="".join(f"{d}  {p}\n" for p,d in sorted(bound.items())).encode(),"exact source manifest")
 (out/"prior-config.json").write_bytes(cfg_bytes)
 (out/"prior-package-report.json").write_bytes(members["report"][1]);(out/"prior-emission.json").write_bytes(members["emission"][1])
 return tar,files,rows
def node(repo,out,a):
 tar,files,rows=prior_package(repo,out,a)
 original=(repo/RUNTIME).read_bytes();installed=adapt(original);types=(repo/TYPES).read_bytes()
 (out/"source-fixture.mjs").write_bytes(original);(out/"installed-fixture.mjs").write_bytes(installed);(out/"r69-stl-geometry.types.ts").write_bytes(types)
 dump(out/"adaptation.json",{"source":meta(original),"installed":meta(installed),"literalReplacements":6,"inverseExact":True})
 rr,ee,rc=capture(out,"node-version",["node","--version"],repo);need(rc==0 and rr==b"v24.22.3\n" and not ee,"pinned Node")
 rr,ee,rc=capture(out,"npm-version",["npm","--version"],repo);need(rc==0 and rr==b"11.19.1\n" and not ee,"pinned npm")
 compiler=a.compiler_dir.resolve()
 need(compiler.is_dir(),"one shared already installed pinned TypeScript compiler")
 for n in ("package.json","package-lock.json"):
  b=direct(repo,a.accepted,PACKAGE+n)
  need(b==(repo/(PACKAGE+n)).read_bytes()==(compiler/n).read_bytes(),"shared compiler source and lock byte exact")
 tsc=compiler/"node_modules/typescript/bin/tsc"
 need(tsc.is_file(),"shared installed TypeScript compiler")
 dump(out/"shared-compiler.json",{"package":meta((compiler/"package.json").read_bytes()),"lock":meta((compiler/"package-lock.json").read_bytes()),"compilerPath":str(tsc),"noOwnerInstall":True})
 with tempfile.TemporaryDirectory(prefix="r69-stl-node-") as tmp:
  consumer=Path(tmp)/"consumer";consumer.mkdir()
  rr,ee,rc=capture(out,"typescript-version",["node",tsc,"--version"],compiler);need(rc==0 and rr==b"Version 6.0.2\n" and not ee,"exact TS compiler")
  (consumer/"package.json").write_text('{"private":true,"type":"module"}\n')
  rr,ee,rc=capture(out,"npm-offline",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",tar.resolve()],consumer);need(rc==0 and not ee and re.search(rb"added 1 package",rr),"offline canonical one-package install")
  package=consumer/"node_modules/@tria-rs/web";before=inventory(package);need(before==rows and all((package/n).read_bytes()==b for n,b in files.items()),"actual all70 before")
  dump(out/"installed-before.json",before)
  fixture=consumer/"r69-stl-geometry.test.mjs";fixture.write_bytes(installed);type_name="r69-stl-geometry.types.ts";(consumer/type_name).write_bytes(types)
  result={}
  result["source"]=classify(out,"source",G["node_old"],capture(out,"source",["node","--test","--test-reporter=tap",repo/RUNTIME],repo))
  result["installed"]=classify(out,"installed",G["node_old"],capture(out,"installed",["node","--test","--test-reporter=tap",fixture.name],consumer))
  need(result["source"]["controls"]==result["installed"]["controls"] and result["source"]["witnesses"]==result["installed"]["witnesses"],"exact source/installed actual references")
  for scope in ("source","installed"):
   for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
    name=scope+"-type-"+res
    opts={"target":"ES2022","module":module,"moduleResolution":res,"lib":["ES2022","DOM"],"strict":True,"skipLibCheck":False,"noEmit":True,"types":[]}
    if scope=="source":
     opts["allowImportingTsExtensions"]=True
     opts["paths"]={"@tria-rs/web":[str(repo/PACKAGE/"src/index.ts")],"@tria-rs/web/gpu":[str(repo/PACKAGE/"src/gpu.ts")]}
    cfg={"compilerOptions":opts,"files":[str(repo/TYPES) if scope=="source" else type_name]}
    p=consumer/(name+".json");dump(p,cfg);(out/p.name).write_bytes(p.read_bytes())
    result[name]=classify(out,name,G["types_old"],capture(out,name,["node",tsc,"--project",p,"--pretty","false"],consumer))
  after=inventory(package);need(before==after==rows and all((package/n).read_bytes()==b for n,b in files.items()),"actual all70 after exact")
  dump(out/"installed-after.json",after)
  need((out/"installed-before.json").read_bytes()==(out/"installed-after.json").read_bytes(),"actual before/after inventory byte exact")
  dump(out/"node-joined.json",{"classification":G["STATUS"],"actualHealthy":4,"actualGuardedRed":4,"exactTypeDiagnostics":8,"rawSourceInstalledExact":True,"installedImmutable":True,"receipts":result})
def main():
 p=argparse.ArgumentParser();p.add_argument("--repo",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--lane",choices=("native","node"),required=True)
 for k in ("accepted","accepted-tree","test","test-tree"):p.add_argument("--"+k,required=True)
 p.add_argument("--prior-config",type=Path);p.add_argument("--prior-config-sha");p.add_argument("--prior-dir",type=Path);p.add_argument("--compiler-dir",type=Path)
 a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve()
 need(not out.is_relative_to(repo) and not out.exists(),"new evidence outside source");out.mkdir(parents=True)
 rc=1
 try:
  source_pins(repo,out,a)
  if a.lane=="native":native(repo,out,a)
  else:
   need(a.prior_config and a.prior_config_sha and a.prior_dir and a.compiler_dir,"exact prior SDK actual artifact and shared locked compiler required")
   node(repo,out,a)
  need(clean(repo),"original checkout immutable");dump(out/"summary.json",{"classification":G["STATUS"],"lane":a.lane});rc=0
 except Exception as e:dump(out/"summary.json",{"classification":"inconclusive","lane":a.lane,"errorType":type(e).__name__,"reason":str(e)})
 finally:
  (out/"checkout-after.txt").write_bytes(git(repo,"status","--porcelain","--untracked-files=all"))
  rows={}
  for f in sorted(out.rglob("*")):
   need(not f.is_symlink() and f.is_file(),"regular evidence file")
   rows[f.relative_to(out).as_posix()]=meta(f.read_bytes())
  dump(out/"manifest.json",{"files":rows,"scope":"actual or partial R69 old STL isolated evidence"})
 print((out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()
