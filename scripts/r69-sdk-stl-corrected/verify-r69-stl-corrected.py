#!/usr/bin/env python3
"""R69 corrected STL strict evidence; old immutable actual receipts are mandatory.
No compiler install, no WASM rebuild, no second package install.
"""
import argparse,hashlib,json,re,subprocess,sys,tempfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
P="geometry::r69_stl_controls::"
Q="geometry::r69_stl_import_tests::"
NATIVE={
 P+"r69_stl_legacy_parser_literal_formats":"R69_STL_NATIVE_PRIOR formats=5 colored_vertices=10 plain_vertices=8 indices=12 hard_normal=true colors_linear=true alpha=true malformed=5",
 P+"r69_stl_legacy_independent_geometry_and_cpu":"R69_STL_NATIVE_PRIOR route=manual_native geometry_only=true literal_reference=true rgba_depth_exact=true no_auto_node_material=true clone_and_in_use=true",
 Q+"r69_stl_raw_literal_streams_resource_ownership":"R69_STL_NATIVE_DESIRED case=streams forms=4 literal=true parser_exact=true geometry_only=true rgba_depth_exact=true independent_update=true fixed_normals=true release=true",
 Q+"r69_stl_raw_limits_and_atomic_denials":"R69_STL_NATIVE_DESIRED case=limits malformed=5 bytes_exact=8388608 one_over=true error_exact=true atomic=true no_id_consumed=true",
}
OLD_NATIVE="760b2c99c2bba1d35396d1bde178587683c88f4de5de0474efb85ce37d46adff"
OLD_NODE="0c51ffa077b3fe2e593c75792f74128000efb9f2c4d6638549c30147ff2bc46b"
OLD_MARKERS="94e595cffb3927ab655bbb27d9163c9e21d73c11d0a4b11c1246c79c08d03e00"
FIXTURE="b0fd8ecef55b318aae16c3d3fa05a4ff05f4690248df1e9fbb871f3d3e8fa31c"
INSTALLED="c401009fd70d3ff54063e10cc25c298947d2b6c0e9c8f581eb9cdd9b8f55e219"
TYPE="50fb6e4503f5d475dc754af0c53a43cfe5f297acc6aec872fbfe750f469290ce"
ENTRIES=("CPU","GPU-capable CPU")
TITLES=("R69 legacy independent authored STL geometry controls","R69 explicit native STL geometry adoption")
def need(ok,why):
 if not ok:raise ValueError(why)
def exact(a,b):return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))
def meta(b):return {"bytes":len(b),"sha256":H(b)}
def dump(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True)+"\n")
def unique(pairs):
 d={}
 for k,v in pairs:
  need(k not in d,"duplicate JSON key");d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def old(path,want,size):
 b=path.read_bytes();need(H(b)==want and len(b)==size,"immutable actual old receipt")
 r=load(b);need(r["classification"]=="confirmed_guarded_old_web_stl_gap","actual old witness required");return r
def capture(out,name,args,cwd):
 argv=list(map(str,args));r=subprocess.run(argv,cwd=cwd,capture_output=True)
 for k,b in (("stdout",r.stdout),("stderr",r.stderr),("exit",(str(r.returncode)+"\n").encode())):(out/(name+"."+k)).write_bytes(b)
 dump(out/(name+".command.json"),{"argv":argv,"cwd":str(cwd),"rc":r.returncode})
 return r.stdout,r.stderr,r.returncode
def native_green(raw,err,rc):
 t=raw.decode()
 need(rc==0 and re.findall(r"(?m)^running (\d+) tests$",t)==["4"],"actual native four corrected tests")
 got=re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$",t)
 need(len(got)==1 and got[0][:5]==("ok","4","0","0","0"),"all four exact native pass")
 heads=list(re.finditer(r"(?m)^test ([A-Za-z0-9_:]+) \.\.\. ",t));need(len(heads)==4 and {x[1] for x in heads}==set(NATIVE),"exact test names")
 rows={}
 for i,x in enumerate(heads):
  e=heads[i+1].start() if i+1<len(heads) else t.index("test result:",x.end())
  body=t[x.end():e];want=NATIVE[x[1]]
  need(re.findall(r"R69_STL_NATIVE_(?:PRIOR|DESIRED)[^\r\n]*",body)==[want] and re.findall(r"(?m)^ok$",body)==["ok"],"exact per-test markers/status")
  rows[x[1]]=want
 need(sorted(re.findall(r"R69_STL_NATIVE_(?:PRIOR|DESIRED)[^\r\n]*",t))==sorted(NATIVE.values()) and not re.search(r"(?m)^error(?:\[|:)|panicked at",t+"\n"+err.decode()),"no unrelated failures")
 prior={n:v for n,v in rows.items() if n.startswith(P)}
 need(D(prior.values())==OLD_MARKERS,"actual old healthy digest changed")
 return {"classification":"r69_stl_native_green","tests":4,"prior":prior,"priorDigest":D(prior.values()),"markers":rows,"markerDigest":D(rows.values()),"stdout":meta(raw),"stderr":meta(err),"rc":rc}
def expected_rows(prior):
 need(prior["actualHealthy"]==4 and prior["actualGuardedRed"]==4 and prior["exactTypeDiagnostics"]==8,"actual old source and installed receipt")
 s=prior["receipts"]["source"];i=prior["receipts"]["installed"]
 need(s["controls"]==i["controls"] and s["witnesses"]==i["witnesses"] and s["positive"]==i["positive"]==2 and s["guardedRed"]==i["guardedRed"]==2,"exact old references")
 rows=[]
 for control,entry in zip(s["controls"],ENTRIES):
  need(control["entry"]==entry and control["case"]=="prior","old prior entry")
  common={"entry":entry,"reference":control["reference"],"probes":control["probes"]}
  rows.extend([control,{**common,"case":"adopted","sourceViewExact":True,"crossRealm":True,"forms":4,
   "independentIds":True,"alphaExact":True,"ordinaryGlbExact":True,"reimport":entry=="GPU-capable CPU",
   "invalidViews":6,"invalidViewRawCalls":0,"malformed":5,"sourceCap":8388608,"oneOver":True,
   "staleOwnerNoRaw":True,"noIdConsumed":True,"fullCpuExact":True}])
 return rows
def node_green(raw,err,rc,want):
 t=raw.decode();lines=t.splitlines()
 need(rc==0 and not err and lines and lines[0]=="TAP version 13" and lines.count("1..4")==1,"actual corrected focused TAP4")
 for k,n in (("tests",4),("suites",0),("pass",4),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
  need(re.findall(r"(?m)^# "+k+r" (\d+)$",t)==[str(n)],"exact TAP "+k)
 names=[("ok",str(j*2+i+1),e+": "+title) for j,e in enumerate(ENTRIES) for i,title in enumerate(TITLES)]
 need(re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$",t)==names,"exact source and installed names")
 rows=[load(l.removeprefix("# R69_WEB_STL ")) for l in lines if l.startswith("# R69_WEB_STL ")]
 need(exact(rows,want),"exact old reference and corrected marker fields")
 return {"classification":"r69_stl_web_green","tests":4,"rows":rows,"stdout":meta(raw),"stderr":meta(err),"rc":rc}
def native_lane(repo,out,h):
 prior=old(h/"old-native-joined.json",OLD_NATIVE,6581)
 need(prior["compileGuardedRed"]==4 and prior["healthyTests"]==8,"four actual old profiles")
 original=prior["profiles"];records={}
 raw,err,rc=capture(out,"rustc",["rustc","-vV"],repo);need(rc==0 and raw.startswith(b"rustc 1.101.0 "),"exact Rust")
 for feature in ("base","assets"):
  for profile in ("debug","release"):
   name="native-"+feature+"-"+profile
   args=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features"]
   if feature=="assets":args+=["--features","assets"]
   if profile=="release":args+=["--release"]
   old_h=original[name+"-healthy"];old_c=original[name+"-compile"]
   need(old_h["rc"]==0 and old_h["tests"]==2 and old_h["markerDigest"]==OLD_MARKERS and old_c["rc"]==101 and old_c["diagnostic"]["code"]=="E0599","actual old per-profile control and compile red")
   record=native_green(*capture(out,name,args+["geometry::r69_stl","--","--nocapture","--test-threads=1"],repo))
   need(record["prior"]==old_h["markers"],"old healthy exact retained");records[name]=record;dump(out/(name+".receipt.json"),record)
 need(len({r["markerDigest"] for r in records.values()})==1,"all corrected profiles exact marker digest")
 dump(out/"native-joined.json",{"classification":"r69_stl_native_green","actualTests":16,"oldHealthyMarkersExact":True,"profiles":records,"oldReceiptSha256":OLD_NATIVE})
def tap_block(log):
 lines=log.splitlines(keepends=True);starts=[i for i,x in enumerate(lines) if x==b"TAP version 13\n"];found=[]
 for i,start in enumerate(starts):
  block=lines[start:starts[i+1] if i+1<len(starts) else len(lines)]
  if any(s.startswith(b"# R69_WEB_STL ") for s in block):
   ends=[j for j,s in enumerate(block) if re.fullmatch(rb"# duration_ms [0-9.]+\n",s)]
   need(len(ends)==1,"one exact installed TAP footer");found.append(b"".join(block[:ends[0]+1]))
 need(len(found)==1,"one actual installed canonical TAP block")
 return found[0]
def web_lane(repo,out,h,fresh,compiler):
 prior=old(h/"old-node-joined.json",OLD_NODE,8908);want=expected_rows(prior)
 package=repo/"packages/tria-web";runtime=package/"test/r69-stl-geometry.test.mjs";types=package/"test/r69-stl-geometry.types.ts"
 need(H(runtime.read_bytes())==FIXTURE and H(types.read_bytes())==TYPE,"exact frozen JS/TS fixtures")
 need((fresh/"sdk.exit").read_bytes()==b"0\n" and (fresh/"npm-consumer.exit").read_bytes()==b"0\n","actual full source and canonical package exits")
 sdk=(fresh/"sdk.log").read_text().splitlines()
 allrows=[load(l.strip().removeprefix("R69_WEB_STL ")) for l in sdk if l.strip().startswith("R69_WEB_STL ")]
 need(exact(allrows,want),"full actual source marker rows exact")
 src=node_green(*capture(out,"source",["node","--test","--test-reporter=tap",runtime],repo),want)
 installed_log=(fresh/"npm-consumer.log").read_bytes()
 installed=tap_block(installed_log);(out/"installed.tap").write_bytes(installed)
 ins=node_green(installed,b"",0,want)
 report=load((fresh/"npm/web-package-report.json").read_bytes())
 witness=report["stlGeometryWitness"]
 expect={"sourceFixtureSha256":FIXTURE,"installedFixtureSha256":INSTALLED,"literalReplacements":6,"inverseExact":True,"tests":4,
         "cases":want,"explicitStaticStlGeometry":True,"independentGeometryId":True,"sourceCap":8388608,
         "noAutomaticNodeMaterial":True,"invalidViewRawCalls":0,"retainedOldReferenceExact":True,
         "types":{"fixtureSha256":TYPE,"resolutions":["Bundler","NodeNext"]}}
 need(exact(witness,expect) and src["rows"]==ins["rows"]==allrows,"actual source+installed+canonical witness exact")
 need(all(installed_log.count(("Packed strict declarations passed: "+res+"\n").encode())==1 for res in ("Bundler","NodeNext")),"actual installed strict compiler proof")
 for name in ("tria_wasm","tria_wasm_gpu"):
  d=(package/"wasm"/(name+".d.ts")).read_bytes()
  need(d.count(b"  import_stl(bytes: Uint8Array): number;")==1,"additive actual raw declaration "+name)
 need(compiler.is_file(),"existing locked TypeScript compiler only")
 ver,ee,rc=capture(out,"typescript-version",["node",compiler,"--version"],repo);need(rc==0 and ver==b"Version 6.0.2\n" and not ee,"actual pinned TypeScript")
 types_receipts={}
 with tempfile.TemporaryDirectory(prefix="r69-stl-green-source-types-") as tmp:
  for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
   cfg={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":res,"strict":True,"skipLibCheck":False,"noEmit":True,"types":[],"lib":["ES2022","DOM"],"allowImportingTsExtensions":True,
    "paths":{"@tria-rs/web":[str(package/"src/index.ts")],"@tria-rs/web/gpu":[str(package/"src/gpu.ts")]}}, "files":[str(types)]}
   p=Path(tmp)/(res+".json");dump(p,cfg);(out/("source-types-"+res+".json")).write_bytes(p.read_bytes())
   ss,ee,rc=capture(out,"source-types-"+res,["node",compiler,"--project",p,"--pretty","false"],repo)
   need(rc==0 and not ss and not ee,"strict source types "+res);types_receipts[res]={"rc":0,"stdout":meta(ss),"stderr":meta(ee)}
 dump(out/"web-joined.json",{"classification":"r69_stl_web_green","oldReceiptSha256":OLD_NODE,"actualFocusedSource":src,"actualInstalled":ins,
  "fullSourceRows":allrows,"canonicalWitness":witness,"actualStrictSource":types_receipts,"actualStrictInstalled":expect["types"],
  "canonicalReportSha256":H((fresh/"npm/web-package-report.json").read_bytes()),"oldReferenceExact":True})
def main():
 p=argparse.ArgumentParser();p.add_argument("--repo",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--lane",choices=("native","web"),required=True)
 p.add_argument("--fresh-dir",type=Path);p.add_argument("--compiler",type=Path);a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();h=Path(__file__).resolve().parent
 need(not out.exists(),"fresh owner proof directory");out.mkdir(parents=True)
 try:
  # Root re-pins exactly normalized fixture hashes, not guard markers, after actual rustfmt.
  rr,ee,rc=capture(out,"fixture-pins",["sha256sum","-c",h/"fixture-pins.sha256"],repo);need(rc==0,"exact normalized fixture hashes")
  if a.lane=="native":native_lane(repo,out,h)
  else:
   need(a.fresh_dir and a.compiler,"actual fresh root evidence and existing compiler")
   web_lane(repo,out,h,a.fresh_dir.resolve(),a.compiler.resolve())
  dump(out/"summary.json",{"classification":"no_gap_observed","lane":a.lane})
 except Exception as e:
  dump(out/"summary.json",{"classification":"inconclusive","lane":a.lane,"errorType":type(e).__name__,"reason":str(e)});raise
 finally:
  files={p.relative_to(out).as_posix():meta(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}
  dump(out/"manifest.json",{"files":files})
if __name__=="__main__":main()
