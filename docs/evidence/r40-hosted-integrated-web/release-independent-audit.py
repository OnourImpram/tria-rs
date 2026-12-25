#!/usr/bin/env python3
"""Independent offline archive/source/packing audit of the actual R40 fresh producer.

This reads the immutable provider archive and exact already-run helper; it
does not run Cargo, TypeScript, npm, browsers or renderers. Existing pure
native guard replay uses archived actual cargo logs only.
"""
import hashlib,io,json,re,stat,subprocess,sys,tarfile,zipfile,tomllib
from pathlib import Path,PurePosixPath
import yaml
SOURCE="42b72ee86f9f196d18907980d4de66056026e03c"
TREE="f959b0595333e811af9968dfc07052afda35e2da"
BASE="1f5a977e8ba2483683a30eb0477fcaf36140da16"
HELPER="aed21f77f92d67c2e9e47584dc682fc06a76712a"
HELPER_TREE="8c845df3790170a823d1227aebff2e7b050c8550"
HELPER_SHA="ae597f41d6d4ec07431385f6a8f59afe4832b194228281c63a067151610d1b4f"
HELPER_BLOB="1a6dba9b4479f5d8be7d85061ee1e2b009161b27"
OUTER_SHA="c94cb25ed6bee875bfe6ee76c4e839df98a48c1877785d8dedbe299be990097a"
MANIFEST_SHA="07442de0e1337165e29080005368db4e3af42483f6b95fbb10af6fa5eebb43c6"
NPM_SHA="e743e641a575b38215aba157d3c839aae2cd02f7ff0be4ac03a9d827f9bc7727"
NPM_REPORT_SHA="0cbbeba174c06bb76796952fa8bed9a0204e7ddd70d2b644ca0c3329e4c7b365"
GUARD="docs/evidence/r40-native-render-assets-baselines/assets/asset-guard.py"
GUARD_SHA="ec3a789e7d8bee38b1184128ee95d0cbb142a81e8bb687e46211ac6dbd71b972"
SOURCE_CLOSURES={"source_snapshot":(208,"c29567d1746da38da5e914ddbe5d3b65a2e1049768c15f15dfab1077d077fd63"),
 "studio_inputs":(188,"3e037f07ee550b5adfe557c208962f780ec9138000a3a5559054db62f67cda5b"),
 "crate_inputs":(419,"57474a4523b55a176590c466716f069abcc74c6ce1255ecc5f7c188fead25e39")}
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(("blob %d\0"%len(b)).encode()+b).hexdigest()
def canon(o):return json.dumps(o,sort_keys=True,separators=(",",":")).encode()
def safe(n):
 p=PurePosixPath(n);return p.as_posix()==n and not p.is_absolute() and ".." not in p.parts and not any(x in n for x in ("\n","\r","\\","\0"))
def manifest(raw):
 rows=[(n.removeprefix("./"),h)for h,n in (l.split("  ",1)for l in raw.decode().splitlines())]
 assert len(rows)==len(dict(rows))and all(safe(n)and re.fullmatch(r"[a-f0-9]{64}",h)for n,h in rows)
 return dict(rows)
def cargo(text):
 return [tuple(map(int,r))for r in re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",text)]
def tap(t,n):
 for key,count in (("tests",n),("pass",n),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
  assert re.findall(r"(?m)^# "+key+r" (\d+)$",t)==[str(count)],key
def main(args):
 assert len(args)==4,"usage: audit.py REPO EXACT_HELPER.yml ORIGINAL.zip"
 repo,helper,archive=map(Path,args[1:]);git=lambda *a:subprocess.check_output(["git","-C",str(repo),*a])
 assert git("rev-parse",SOURCE+"^{tree}").decode().strip()==TREE
 assert archive.stat().st_size==5001634 and sha(archive.read_bytes())==OUTER_SHA
 w=helper.read_bytes();assert len(w)==217027 and sha(w)==HELPER_SHA and blob(w)==HELPER_BLOB
 steps=yaml.safe_load(w)["jobs"]["fresh-web"]["steps"];assert len(steps)==22
 lineage=next(s["run"]for s in steps if s.get("name","").startswith("Verify helper-only lineage"))
 with zipfile.ZipFile(archive)as z:
  names=z.namelist();assert len(names)==len(set(names))==len({n.casefold()for n in names})==239 and z.testzip()is None
  assert all(safe(n)and not z.getinfo(n).is_dir()and stat.S_IFMT(z.getinfo(n).external_attr>>16)in(0,stat.S_IFREG)for n in names)
  data={n:z.read(n)for n in names}
 def get(n):return data[n]
 def read(n):return get(n).decode()
 def j(n):return json.loads(get(n))
 m=manifest(get("SHA256SUMS"));assert len(m)==238 and set(m)==set(names)-{"SHA256SUMS"} and sha(get("SHA256SUMS"))==MANIFEST_SHA
 assert all(sha(get(n))==h for n,h in m.items())
 assert read("source-commit.txt")==SOURCE+"\n"
 assert read("evidence/source.txt").splitlines()[:4]==[HELPER,HELPER_TREE,SOURCE,TREE]
 assert read("evidence/helper-paths.txt").splitlines()==[".github/workflows/ci.yml",".github/workflows/r40-clippy-first-web.yml"]
 for f in ("joined-source-tree-pins.tsv","joined-source-pins.sha256","joined-source-paths.txt"):assert lineage.count(read("evidence/"+f))==1
 pins=[row.split("\t")for row in read("evidence/joined-source-tree-pins.tsv").splitlines()]
 paths=git("diff","--name-only",BASE,SOURCE).decode().splitlines()
 assert len(pins)==167 and [r[4]for r in pins]==paths==read("evidence/joined-source-paths.txt").splitlines()
 assert manifest(get("evidence/joined-source-pins.sha256"))=={name:h for _,_,h,_,name in pins}
 for mode,oid,h,size,name in pins:
  b=git("show",SOURCE+":"+name);assert (len(b),sha(b),blob(b))==(int(size),h,oid)
  assert git("ls-tree",SOURCE,"--",name).decode().strip()==f"{mode} blob {oid}\t{name}"
 tracked=manifest(get("evidence/source-sha256.txt"));assert len(tracked)==199
 assert all(sha(git("show",SOURCE+":"+n))==h for n,h in tracked.items())
 assert set(read("evidence/source-after.log").splitlines())=={n+": OK"for n in tracked}
 before=j("evidence/web-inputs-before.json");assert before["inherited_binding_sha256"]=="acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c"
 for name,(count,h)in SOURCE_CLOSURES.items():
  snap=before[name]
  if name=="source_snapshot":
   assert len(snap["files"])==count and snap["sha256"]==h==sha(canon(snap["files"]))
   assert all(sha(git("show",SOURCE+":"+n))==digest for n,digest in snap["files"].items())
  else:assert snap=={"files":count,"sha256":h}
 binding=j("wasm/BUILD_BINDING.json");assert binding["mode"]=="fresh_build"and binding["inputs"]==before["source_snapshot"]and len(binding["outputs"])==11
 prefix="packages/tria-web/";assert all(sha(get(n.removeprefix(prefix)))==h for n,h in binding["outputs"].items())
 assert manifest(get("wasm/SOURCES.sha256"))=={**binding["inputs"]["files"],**binding["outputs"]}
 assert read("evidence/inherited-binding-rejection.exit")=="1\n"
 pre=j("evidence/preflight.json");stage=j("evidence/staging.json")
 assert (pre["local_literal_includes"],pre["external_literal_includes"],len(pre["shared_destinations"]),pre["bound_source_files"])==(30,26,13,419)
 assert (stage["staged_crate_inventories_passed"],stage["shared_destinations"],stage["sharedOccurrences"],stage["exactOrdinaryAndRewrittenStageRows"],stage["rewrittenConsumerFiles"],stage["expectedGeneratedMemberRows"])==(19,13,26,386,14,75)
 assert stage["checkout_unchanged"] is True and stage["exactSharedOccurrenceReceipt"] is True
 for dst,v in stage["canonical_bytes"].items():
  b=git("show",SOURCE+":"+v["source"]);assert (len(b),sha(b))==(v["bytes"],v["sha256"])and pre["shared_destinations"][dst]==v["source"]
 # Separate manifest parser and linewise exact version insertion direct from
 # immutable normalized Git. No product staging code used for this oracle.
 files=git("ls-tree","-r","--name-only",SOURCE).decode().splitlines();generated=[];ordinary=0;version=tomllib.loads(git("show",SOURCE+":Cargo.toml").decode())["workspace"]["package"]["version"]
 for p in files:
  if not(p.startswith("crates/")and p.count("/")==2 and p.endswith("/Cargo.toml")):continue
  original=git("show",SOURCE+":"+p);spec=tomllib.loads(original.decode())["package"];crate=p.split("/")[1];assert crate==spec["name"]
  ver=version if isinstance(spec["version"],dict)else spec["version"]
  archive_name=f"dist/crates/{crate}-{ver}.crate"
  staged=[];changes=0
  for line in original.decode().splitlines(keepends=True):
   hit=re.match(r"^(tria(?:-[a-z]+)?\s*=\s*\{\s*)path\s*=",line)
   if hit:line=line[:len(hit[1])]+"version = \"="+version+"\", path ="+line[hit.end():];changes+=1
   staged.append(line)
  members={n:git("show",SOURCE+":"+n)for n in ("LICENSE-MIT","LICENSE-APACHE")};members["Cargo.toml.orig"]="".join(staged).encode()
  crate_files={n.removeprefix("crates/"+crate+"/")for n in files if n.startswith("crates/"+crate+"/")}
  ordinary+=len(crate_files-{"Cargo.toml","Cargo.toml.orig","Cargo.lock","LICENSE-MIT","LICENSE-APACHE"})
  if "README.md" not in crate_files:members["README.md"]=(f"# {crate}\n\n{spec['description']}.\n\nPart of Tria.rs {version}. See the distribution for the API guide, tests and implementation limits.\n").encode()
  generated.extend({"archive":archive_name,"member":n,"bytes":len(b),"sha256":sha(b)}for n,b in members.items())
 generated.sort(key=lambda r:(r["archive"],r["member"]))
 assert ordinary==386 and len(generated)==75 and generated==stage["sourceDerivedGeneratedInventory"]
 assert sha(canon(generated))=="deb7da4f05092fb7a15edfaa5e5e056160aeaf56e759f4bfa1446fb58b59d8c6"
 g=git("show",SOURCE+":"+GUARD);assert sha(g)==GUARD_SHA;ns={"__name__":"pure_audit"};exec(compile(g,GUARD,"exec"),ns)
 assert (json.dumps(ns["self_test"](),indent=2)+"\n").encode()==get("evidence/r40-dual-uv-guard-self-test.json")
 facade=j("evidence/r35-facade-inventory.json");verified_facade={}
 for label,count in (("minimal",230),("default",239)):
  text=read("evidence/r34-facade-suite-"+label+".log");s=cargo(text);assert len(s)==37 and sum(r[0]for r in s)==count and sum(r[2]for r in s)==1 and all(r[1]==r[3]==r[4]==0 for r in s)
  v=facade["profiles"][label];assert v["suitePassCounts"]==[r[0]for r in s]and v["suiteIgnoredCounts"]==[r[2]for r in s]and v["namedPasses"]==len(set(v["namedCases"]))==60
  start=re.search(r"(?m)^\s*Running tests/r40_gltf_dual_uv_slots.rs .*\n",text);assert start
  end=re.search(r"(?m)^test result: ok\. 14 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;[^\n]*\n",text[start.start():]);assert end
  scoped=text[start.start():start.start()+end.end()]
  result=ns["classify_native"](scoped,0);assert canon(result)==canon(v["r40DualUvGuard"]) and result["status"]=="observed_no_gap"
  verified_facade[label]={"passed":count,"harnesses":37,"r40Guard":"observed_no_gap","guardSha256":sha(canon(result))}
 for n in ("r34-facade-no-assets","r35-facade-no-assets","r37-facade-no-assets","r38-facade-no-assets","r39-smoothing-no-assets","r39-unequal-area-no-assets","r40-dual-uv-no-assets"):assert cargo(read("evidence/"+n+".log"))==[(0,0,0,0,0)]
 for n,test in (("r35-host-raw-nearest","engine_tests::r35_exact_nearest_raw_model_adoption"),("r40-host-raw-secondary-uv","engine_tests::r40_secondary_uv_view_survives_raw_texture_and_geometry_updates")):
  text=read("evidence/"+n+".log");assert cargo(text)==[(1,0,0,0,69)] and text.count("test "+test+" ... ok")==1
 asset_counts={"default":103,"no-default":97,"all-features":112}
 for name,count in asset_counts.items():
  s=cargo(read("evidence/r33-assets-suite-"+name+".log"));assert len(s)==17 and sum(r[0]for r in s)==count and all(r[1:]==(0,0,0,0)for r in s)
 py={"release_quality":24,"package_inventory":22,"web_sources":9,"dependency_inventory":6,"native_readback_evidence":4,"offline_gate":1,"npm_package_inventory":4}
 assert j("evidence/python-counts.json")=={"suites":py,"total":70}
 for name,count in py.items():
  log=read("evidence/test-"+name+".log");assert re.findall(r"(?m)^Ran (\d+) tests? in ",log)==[str(count)] and re.search(r"(?m)^OK$",log) and read("evidence/test-"+name+".exit")=="0\n"
 assert "test_five_real_workspaces_and_missing_standalone_vendor_dependency (__main__.ColdCargoControl.test_five_real_workspaces_and_missing_standalone_vendor_dependency) ... ok" in read("evidence/test-offline_gate.log")
 tap(read("evidence/sdk.log"),354)
 installed={"r32-disposed":2,"r32-glb-abi":2,"r32-glb":7,"r33-texture":14,"r34-canvas":2,"r34-orbit":2,"r35-gl2-late":3,"r35-nearest":3,"r36-css":2,"r36-gpu":2,"r37-animation":7,"r37-sun-shadow":10,"r38-default-material":4,"r38-legacy-owner":8,"r38-reentrant-loss-resize":2,"r39-resolver-buffer":4,"transport":14}
 for name,count in installed.items():tap(read("evidence/installed-"+name+".log"),count)
 assert sum(installed.values())==88
 p=j("evidence/installed-r39-post-inventory.json");assert p["installedMembers"]==65 and p["sameAllBytesAfterAll88NodeCasesAndSixTypeCompilerCases"] and p["archiveSha256"]==NPM_SHA
 report=j("npm/web-package-report.json");tgz=get("npm/tria-rs-web-1.0.0.tgz");assert sha(tgz)==NPM_SHA and len(tgz)==2431698 and sha(get("npm/web-package-report.json"))==NPM_REPORT_SHA
 with tarfile.open(fileobj=io.BytesIO(tgz),mode="r:gz")as t:
  packed={}
  for member in t.getmembers():
   assert member.isfile()and safe(member.name)and member.name.startswith("package/")
   n=member.name.removeprefix("package/");assert n not in packed;packed[n]=t.extractfile(member).read()
 assert len(packed)==65 and report["archiveSha256"]==NPM_SHA and report["unpackedBytes"]==sum(map(len,packed.values()))==7535399
 assert {r["path"]:(r["bytes"],r["sha256"])for r in report["files"]}=={n:(len(x),sha(x))for n,x in packed.items()}
 oldraw=git("show",SOURCE+":docs/evidence/r39-hosted-integrated-web/web-package-report.json");assert sha(oldraw)=="b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655"
 old={r["path"]:(r["bytes"],r["sha256"])for r in json.loads(oldraw)["files"]};assert set(old)==set(packed)
 delta={n for n,b in packed.items()if n.startswith("dist/")and old[n]!=(len(b),sha(b))}
 assert delta=={"dist/images.js","dist/images.js.map","dist/types.d.ts"}
 for n,b in packed.items():
  if n.startswith("wasm/")or n in {"LICENSE-MIT","LICENSE-APACHE","THIRD_PARTY.txt"}:assert b==get(n)
  elif not n.startswith("dist/"):assert b==git("show",SOURCE+":"+prefix+n)
 for n in names:
  if n.endswith(".exit")and n!="evidence/inherited-binding-rejection.exit":assert get(n)==b"0\n"
 print(json.dumps({"scope":"Independent immutable actual archive, exact helper, direct Git inputs and pure guard replay; no new build or runtime.","source":SOURCE,"tree":TREE,"helper":HELPER,"helperSha256":HELPER_SHA,"providerArtifact":17820588441,"outerSha256":OUTER_SHA,"zipMembers":239,"manifestRows":238,"sourceTreePins":167,"postSourcePins":199,"closureInputs":{k:v[0]for k,v in SOURCE_CLOSURES.items()},"bindingOutputs":11,"nativeFacade":verified_facade,"assets":asset_counts,"hostRawEachFiltered":69,"pythonActual":70,"offlineActualTest":True,"stageOrdinaryRewrittenRows":386,"stageGeneratedRows":75,"stageGeneratedSha256":sha(canon(generated)),"sourceSDK":354,"installedSDK":88,"npmMembers":65,"npmSha256":NPM_SHA,"npmReportSha256":NPM_REPORT_SHA,"distDelta":sorted(delta),"allExact":True},indent=2))
if __name__=="__main__":main(sys.argv)
