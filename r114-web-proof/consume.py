#!/usr/bin/env python3
"""One R114 fresh canonical Web targeted consumer; never the ordinary aggregate."""
import hashlib,json,os,re,runpy,shutil,subprocess,sys,tempfile
from pathlib import Path
BASE="216041ab156f258a369b1abb935aad893f6b170b"
BASE_TREE="74d0b1ee4c965c1f42ec7ac8c30ef1fec443cee1"
SDK="r114-orthographic-fit.test.mjs"
SDK_SOURCE="4f5faeb7cb47ccf28238a3df9952616ca59156b32ae169620b2aa45508fa803b"
SDK_INSTALLED="abc419d1f569823f35bba21c555f1131a3814714b2a52bcacd4095fd9f73fdcd"
SDK_GUARD="02187117d9b5d0e7495131fb81b37edfa9b93f71055a2ff7cf83fe9758566a59"
SDK_OLD_RAW="94723bcbd0bf2ceb5e2c613db95b504699abfb1c044402d2c47a207ab7bac1f1"
SDK_OLD_MARKERS="96171c0703400f7ffe8ca2aa67be3276fbac50cb7e323156b5b5671e9fea8f30"
SDK_HEALTHY="1a120d28a3b4950f22ed977af34d8e6abf7c348b830071651bffb3b37eae5da1"
SDK_ENGINE="f3982020999d142010d18ed65e73418527566a9205be783bba3f29894538349c"
SDK_NATIVE="03eb2b741acbccd0cd52ab0b562db8fe64e52d599bca7a646b5534da2f1724c0"
ASSET="r114-mtl-mapd.test.mjs"
ASSET_SOURCE="182a0d2d7059a7f4d6bb9b6427d2938997aa89605246e0f8a197ecc75bf1e0fa"
ASSET_INSTALLED="f126484060d9b943e9181ffb6b265bea7ebcef94cc65dbe69b803d5243a46bee"
ASSET_GUARD="aeac2528c9541fac29cb1afe1a1a8ea866c62357fcb4d4b4c76fd867d966812a"
ASSET_PAIR="a7a6b01ff29731d86ce971cccbe08199168f985986f65d13bda03f3c3f3cc3f2"
ASSET_OLD="00a58c58571b23dbd4214e1977277873a795b1beaad7be46af2c1faebbc2eac2"
CORPUS="crates/tria/tests/r114-mtl-mapd.tsv"
CORPUS_SHA="31fc2448caf6d6d9cf68c67c526ad2977ed862ff7a4f16466c4be8053f4346db"
REPLACE=(
 (b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
 (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm/tria_wasm.js"'),
 (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
 (b'"../wasm/tria_wasm_bg.wasm"',b'"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),
 (b'"../wasm/tria_wasm_gpu_bg.wasm"',b'"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"'),
)
def sha(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":sha(b)}
def read(p):
 assert p.is_file() and not p.is_symlink(),p
 return p.read_bytes()
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b)
def emit(p,v):write(p,(json.dumps(v,sort_keys=True,indent=2)+"\n").encode())
def sdk_transform(source):
 assert sha(source)==SDK_SOURCE
 result=source
 for old,new in REPLACE:
  assert result.count(old)==1 and new not in result
  result=result.replace(old,new,1)
 assert sha(result)==SDK_INSTALLED
 inverse=result
 for old,new in reversed(REPLACE):
  assert inverse.count(new)==1 and old not in inverse
  inverse=inverse.replace(new,old,1)
 assert inverse==source
 return result
def main():
 root,host,out,pins_path=(Path(x).resolve() for x in sys.argv[1:])
 assert root.is_dir() and host.is_dir() and out.is_dir() and pins_path.is_file()
 pins=json.loads(read(pins_path))
 assert pins["base"]==BASE and pins["baseTree"]==BASE_TREE
 tree=pins["aggregateTree"];compiler=pins["webCompiler"]
 assert tree=="857e3cd45db0778dac20be1571ffc60d6bca1e75"
 assert compiler=={"count":479,"sha256":"e36380f38f5b85696a59230b33c65df93f44748ff07c5530589cc90d4ff14b44"}
 def git(*args):return subprocess.check_output(["git","-C",str(root),*args])
 assert git("rev-parse","HEAD^{tree}").decode().strip()==tree
 assert git("rev-parse","HEAD^").decode().strip()==BASE
 assert git("rev-parse",BASE+"^{tree}").decode().strip()==BASE_TREE
 sys.path.insert(0,str(root/"scripts"))
 from package import project
 from web_sources import verify_current
 from artifact_inputs import WEB_REBUILD_FILES,input_snapshot
 from npm_package_inventory import expected_members,verify_tarball
 from r110_orbit_ordinary import archive_inventory
 assert len(WEB_REBUILD_FILES)==13
 def generated_only():
  dirty={n.decode() for n in git("diff","--name-only","-z","HEAD").split(b"\0") if n}
  assert dirty<=WEB_REBUILD_FILES,dirty-WEB_REBUILD_FILES
  return dirty
 dirty=generated_only();assert dirty
 sources=dict(project(root));binding=verify_current(root,set(sources),require_tracked=True)
 assert binding["mode"]=="fresh_build" and len(binding["inputs"]["files"])==compiler["count"]
 assert binding["inputs"]["sha256"]==compiler["sha256"] and len(binding["outputs"])==11
 assert input_snapshot(root,set(sources),"web")==binding["inputs"]
 pack=root/"packages/tria-web"
 for n,expected in [("src/engine.ts",SDK_ENGINE),("test/"+SDK,SDK_SOURCE),("test/"+ASSET,ASSET_SOURCE)]:assert sha(read(pack/n))==expected,n
 assert sha(read(root/"crates/tria-wasm/src/controls.rs"))==SDK_NATIVE
 for stem in ("tria_wasm","tria_wasm_gpu"):
  n="packages/tria-web/wasm/"+stem+"_bg.wasm";current=read(root/n)
  assert current[:8]==b"\0asm\1\0\0\0" and sha(current)!=sha(git("show","HEAD:"+n))
  assert b"fit_orthographic_camera(id: number | null | undefined, margin: number): boolean;" in read(pack/"wasm"/(stem+".d.ts"))
  assert b"fit_orthographic_camera(id, margin)" in read(pack/"wasm"/(stem+".js"))
 generated={n:pair(read(root/n)) for n in sorted(WEB_REBUILD_FILES)}
 for n in sorted(WEB_REBUILD_FILES):write(out/"generated"/n,read(root/n))
 emit(out/"fresh-origin.json",{"sourceCommit":git("rev-parse","HEAD").decode().strip(),"sourceTree":tree,"base":BASE,
  "compilerInputs":compiler,"generated":generated,"dirtyGenerated":sorted(dirty),"binding":pair(read(pack/"wasm/BUILD_BINDING.json")),
  "actualBuildMode":binding["mode"],"scope":"targeted all-six aggregate, generated proof not ordinary candidate"})
 assert sha(read(host/"verify-sdk.py"))==SDK_GUARD
 assert sha(read(root/"scripts/verify-r114-mtl-mapd.py"))==ASSET_GUARD
 assert sha(read(host/"verify-web-new-pair.py"))==ASSET_PAIR
 assert sha(read(host/"actual-web-old-controls.json"))==ASSET_OLD and sha(read(root/CORPUS))==CORPUS_SHA
 sdk=runpy.run_path(str(host/"verify-sdk.py"),run_name="r114_sdk_guard")
 asset=runpy.run_path(str(root/"scripts/verify-r114-mtl-mapd.py"),run_name="r114_asset_guard")
 oldraw=read(host/"sdk-old.stdout");assert sha(oldraw)==SDK_OLD_RAW
 past=sdk["verify"](oldraw,read(host/"sdk-old.stderr"),int(read(host/"sdk-old.exit")),"old")
 assert past==json.loads(read(host/"sdk-old.receipt.json"))
 assert past["markerSha256"]==SDK_OLD_MARKERS and past["healthyMarkerSha256"]==SDK_HEALTHY
 for n in ("sdk-old.stdout","sdk-old.stderr","sdk-old.exit","sdk-old.receipt.json","actual-web-old-controls.json"):write(out/"historical"/n,read(host/n))
 env=dict(os.environ)
 for name in list(env):
  if name.startswith("TRIA_R114_EXPECT_"):env.pop(name)
 commands=out/"commands";commands.mkdir(exist_ok=True)
 def capture(tag,argv,cwd,timeout=120,expected=0):
  argv=[str(x) for x in argv];emit(commands/(tag+".json"),{"argv":argv,"cwd":str(cwd),"timeoutSeconds":timeout,"expectedExit":expected})
  with (out/(tag+".stdout")).open("xb") as so,(out/(tag+".stderr")).open("xb") as se:
   try:rc=subprocess.run(argv,cwd=cwd,env=env,stdout=so,stderr=se,timeout=timeout).returncode
   except subprocess.TimeoutExpired:rc=124
  write(out/(tag+".exit"),f"{rc}\n".encode());print(tag,rc,flush=True)
  if expected is not None:assert rc==expected,(tag,rc,expected)
  return rc
 prefix="packages/tria-web/"
 package_sources={n.removeprefix(prefix):p for n,p in sources.items() if n.startswith(prefix)}
 assert pack/"package.json" in package_sources.values()
 npm=shutil.which("npm");assert npm
 with tempfile.TemporaryDirectory(prefix="r114-web-") as temp:
  work=Path(temp);stage=work/"package";consumer=work/"consumer"
  for n,p in package_sources.items():write(stage/n,read(p))
  assert not (stage/"dist").exists()
  meta=json.loads(read(stage/"package.json"));membership=expected_members(package_sources,meta)
  assert len(membership)==70 and len([n for n in membership if n.startswith("dist/")])==30
  capture("npm-ci",[npm,"ci","--ignore-scripts","--no-audit","--no-fund"],stage,240)
  capture("npm-pack",[npm,"pack","--pack-destination",out,"--silent"],stage,180)
  archive=out/"tria-rs-web-1.0.0.tgz";report=verify_tarball(archive,stage,membership)
  report["name"]=meta["name"];report["version"]=meta["version"]
  capture("node-version",["node","--version"],stage)
  capture("npm-version",[npm,"--version"],stage)
  capture("tsc-version",["node",stage/"node_modules/typescript/bin/tsc","--version"],stage)
  report["toolchain"]={k:read(out/(n+".stdout")).decode().strip() for k,n in [("node","node-version"),("npm","npm-version"),("typescript","tsc-version")]}
  assert re.fullmatch(r"v24\.\d+\.\d+",report["toolchain"]["node"]) and report["toolchain"]["typescript"]=="Version 6.0.2"
  emit(out/"web-package-report.json",report);members=archive_inventory(archive,report)
  assert all(members[n]==read(pack/n) for n in members if not n.startswith("dist/"))
  assert meta["name"]=="@tria-rs/web" and meta["version"]=="1.0.0"
  assert meta["exports"]["."]["import"]=="./dist/index.js" and meta["exports"]["./gpu"]["import"]=="./dist/gpu.js"
  assert meta["exports"]["./wasm/*"]=="./wasm/*"
  assert len([n for n in members if not n.startswith("dist/")])==40
  assert b"fitOrthographic(nodeId?: NodeId, margin?: number): boolean;" in members["dist/engine.d.ts"]
  assert b"fit_orthographic_camera" in members["dist/engine.js"]
  consumer.mkdir();write(consumer/"package.json",b'{"name":"tria-r114-web-targeted-consumer","private":true,"type":"module"}')
  capture("npm-install",[npm,"install","--offline","--ignore-scripts","--no-audit","--no-fund",archive],consumer,180)
  installed=consumer/"node_modules/@tria-rs/web"
  def exact_installed():
   assert installed.is_dir() and installed.resolve()==installed
   assert all(not p.is_symlink() for p in installed.rglob("*"))
   assert {p.relative_to(installed).as_posix() for p in installed.rglob("*") if p.is_file()}==set(members)
   assert all(read(installed/n)==b for n,b in members.items())
  exact_installed()
  emit(out/"canonical-origin.json",{"archive":pair(read(archive)),"members":len(members),"all70InstalledBefore":True,
    "sourceMembers":40,"compiledMembers":30,"inventorySha256":sha(json.dumps({n:pair(b) for n,b in members.items()},sort_keys=True,separators=(",",":")).encode()),
    "sourceTree":tree,"compilerInputs":compiler,"binding":pair(read(pack/"wasm/BUILD_BINDING.json"))})
  a=read(pack/"test"/SDK);b=read(pack/"test"/ASSET);ai=sdk_transform(a);bi=asset["transform"](b)
  assert sha(bi)==ASSET_INSTALLED
  write(consumer/SDK,ai);write(consumer/ASSET,bi);write(consumer/"r114-mtl-mapd.tsv",read(root/CORPUS))
  for n,v in [("source-"+SDK,a),("installed-"+SDK,ai),("source-"+ASSET,b),("installed-"+ASSET,bi),("r114-mtl-mapd.tsv",read(root/CORPUS))]:write(out/"fixtures"/n,v)
  # Exactly one run per source/installed fixture; preserve all four actuals even when one fails.
  routes=[("sdk-source",pack/"test"/SDK,root),("asset-source",pack/"test"/ASSET,root),("sdk-installed",consumer/SDK,consumer),("asset-installed",consumer/ASSET,consumer)]
  results={tag:capture(tag,["node","--test","--test-reporter=tap",fixture],cwd,120,expected=None) for tag,fixture,cwd in routes}
  exact_installed()
  assert generated_only()==dirty and all(pair(read(root/n))==v for n,v in generated.items())
  assert verify_current(root,set(sources),require_tracked=True)==binding
  emit(out/"installed-after.json",{"all70InstalledAfter":True,"archive":pair(read(archive)),"fixtureExits":results,"noGeneratedOrSourceChangeDuringRuntime":True})
  assert all(rc==0 for rc in results.values()),results
  for route in ("source","installed"):
   tag="sdk-"+route
   capture(tag+"-receipt",[sys.executable,"-B",host/"verify-sdk.py","new",out/(tag+".stdout"),out/(tag+".stderr"),out/(tag+".exit")],root)
   tag="asset-"+route;fixture=pack/"test"/ASSET if route=="source" else consumer/ASSET
   capture(tag+"-receipt",[sys.executable,"-B",root/"scripts/verify-r114-mtl-mapd.py","--root",root,"--mode","new","--route",route,"--stdout",out/(tag+".stdout"),"--stderr",out/(tag+".stderr"),"--exit",out/(tag+".exit"),"--executed-fixture",fixture],root)
  sr=[json.loads(read(out/(f"sdk-{route}-receipt.stdout"))) for route in ("source","installed")]
  assert sr[0]["literalRows"]==sr[1]["literalRows"]
  for r in sr:
   assert r["tests"]==r["pass"]==6 and r["fail"]==0 and r["healthy"]==2 and r["target"]==4
   assert r["healthyMarkerSha256"]==past["healthyMarkerSha256"]==SDK_HEALTHY
   assert r["oldExpectedMarkerSha256"]==past["markerSha256"]==SDK_OLD_MARKERS
  emit(out/"sdk-pair.json",{"old":past,"currentSource":sr[0],"currentInstalled":sr[1],"actualLiteralRowsEqual":True,
   "correctedCapabilityRows":4,"retainedHealthyRows":2,"sourceFixtureSha256":SDK_SOURCE,"installedFixtureSha256":SDK_INSTALLED,"literalReplacements":6})
  command=[sys.executable,"-B",host/"verify-web-new-pair.py","--root",root,"--old-controls",host/"actual-web-old-controls.json"]
  for route in ("source","installed"):
   tag="asset-"+route;fixture=pack/"test"/ASSET if route=="source" else consumer/ASSET
   for kind,path in [("stdout",out/(tag+".stdout")),("stderr",out/(tag+".stderr")),("exit",out/(tag+".exit")),("fixture",fixture),("receipt",out/(tag+"-receipt.stdout"))]:command.extend([f"--{route}-{kind}",path])
  capture("asset-pair",command,root)
 print("R114_WEB_NEW_HARD_PASS sdk_source=6 sdk_installed=6 asset_source=4 asset_installed=4 canonical=70 dual_build=1 consumer=1 physical=0",flush=True)
if __name__=="__main__":main()
