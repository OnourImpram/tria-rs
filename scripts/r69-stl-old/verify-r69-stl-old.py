#!/usr/bin/env python3
"""Strict R69 STL old capability gates. Synthetic selftest is never product evidence."""
import hashlib,json,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
P="geometry::r69_stl_controls::"
NAMES=(P+"r69_stl_legacy_parser_literal_formats",P+"r69_stl_legacy_independent_geometry_and_cpu")
MARKERS=(
"R69_STL_NATIVE_PRIOR formats=5 colored_vertices=10 plain_vertices=8 indices=12 hard_normal=true colors_linear=true alpha=true malformed=5",
"R69_STL_NATIVE_PRIOR route=manual_native geometry_only=true literal_reference=true rgba_depth_exact=true no_auto_node_material=true clone_and_in_use=true")
ENTRIES=("CPU","GPU-capable CPU")
TITLES=("R69 legacy independent authored STL geometry controls","R69 explicit native STL geometry adoption")
STATUS="confirmed_guarded_old_web_stl_gap"
def need(ok,why):
 if not ok:raise ValueError(why)
def unique(pairs):
 d={}
 for k,v in pairs:
  need(k not in d,"duplicate JSON field")
  d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def meta(b):return {"bytes":len(b),"sha256":H(b)}
def same(a,b):return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))
def healthy(raw,err,rc):
 t=raw.decode();e=err.decode()
 need(rc==0,"actual old native healthy exit")
 need(re.findall(r"(?m)^running (\d+) tests$",t)==["2"],"exact healthy count")
 need(re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$",t)==[("ok","2","0","0","0",re.search(r"(?m)^test result: ok\. 2 passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;",t)[1])],"exact healthy summary")
 heads=list(re.finditer(r"(?m)^test ([A-Za-z0-9_:]+) \.\.\. ",t))
 need(len(heads)==2 and {x[1] for x in heads}==set(NAMES),"exact healthy test names")
 got={}
 for i,x in enumerate(heads):
  end=heads[i+1].start() if i+1<len(heads) else t.index("test result:",x.end())
  body=t[x.end():end]
  want=MARKERS[NAMES.index(x[1])]
  need(re.findall(r"R69_STL_NATIVE_PRIOR[^\r\n]*",body)==[want] and re.findall(r"(?m)^ok$",body)==["ok"],"exact named healthy marker/status")
  got[x[1]]=want
 need(sorted(re.findall(r"R69_STL_NATIVE_PRIOR[^\r\n]*",t))==sorted(MARKERS) and not re.search(r"(?m)^error(?:\[|:)|panicked at",t+"\n"+e),"no unrelated native error")
 return {"classification":"old_healthy_native_control","rc":rc,"tests":2,"markers":got,"markerDigest":D(MARKERS),"stdout":meta(raw),"stderr":meta(err)}
def compile_old(raw,err,rc):
 need(rc==101,"actual ordinary compiler exit")
 rows=[load(l) for l in raw.decode().splitlines()]
 need(rows and rows[-1]=={"reason":"build-finished","success":False},"actual terminal compile failure")
 msgs=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
 coded=[m for m in msgs if m.get("code") is not None]
 need(len(coded)==1 and coded[0]["code"]["code"]=="E0599","one missing raw API diagnostic")
 need(len(msgs)==1 or len(msgs)==2 and msgs[-1].get("code") is None and msgs[-1]["message"]=="aborting due to 1 previous error","no other compiler error")
 m=coded[0];need("no method named `import_stl`" in m["message"] and "TriaEngine" in m["message"],"missing import_stl only")
 spans=[s for s in m["spans"] if s.get("is_primary")]
 need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/geometry/r69_stl_import_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"]==9,"precise frozen primary span")
 e=err.decode();need("could not compile `tria-wasm`" in e and not re.search(r"(?m)^error(?!: could not compile)",e),"Cargo had no unrelated execution error")
 return {"classification":STATUS,"rc":rc,"diagnostic":{"code":"E0599","line":9,"file":"src/geometry/r69_stl_import_tests.rs","message":m["message"]},"stdout":meta(raw),"stderr":meta(err)}
def node_old(raw,err,rc):
 need(rc==1 and not err,"actual Node old rejection and clean stderr")
 t=raw.decode();lines=t.splitlines()
 need(lines and lines[0]=="TAP version 13" and lines.count("1..4")==1,"exact TAP 4 tests")
 for k,n in (("tests",4),("suites",0),("pass",2),("fail",2),("cancelled",0),("skipped",0),("todo",0)):
  need(re.findall(r"(?m)^# "+k+r" (\d+)$",t)==[str(n)],"exact TAP "+k)
 expected=[("ok" if i==0 else "not ok",str(j*2+i+1),entry+": "+title) for j,entry in enumerate(ENTRIES) for i,title in enumerate(TITLES)]
 need(re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$",t)==expected,"exact ordered target/positive names")
 failures=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",t,re.M|re.S)
 need(len(failures)==2,"exact sentinel blocks")
 for b in failures:
  ls=b.splitlines()
  need(ls.count("  failureType: 'testCodeFailure'")==1 and ls.count("  code: 'ERR_ASSERTION'")==1 and ls.count("  name: 'AssertionError'")==1 and [x for x in ls if x.startswith("  error:")]==["  error: 'R69_WEB_STL_REQUIRED'"],"not missing-method sentinel")
 mark=[l.removeprefix("# R69_WEB_STL ") for l in lines if l.startswith("# R69_WEB_STL ")]
 need(len(mark)==4,"one actual marker per target")
 rows=list(map(load,mark));controls=[]
 for i,entry in enumerate(ENTRIES):
  p,a=rows[i*2:i*2+2]
  need(type(p) is dict and set(p)=={"entry","case","reference","probes","geometry","glbAlpha","legacyClone","inUse"},"exact prior fields")
  need(p["entry"]==entry and p["case"]=="prior" and isinstance(p["reference"],str) and re.fullmatch("[0-9a-f]{64}",p["reference"]) and all(p[k] is True for k in ("geometry","legacyClone","inUse")),"actual healthy metadata")
  probes=p["probes"];need(type(probes) is list and len(probes)==2 and all(type(q) is list and len(q)==4 and all(type(x) is int and 0<=x<=255 for x in q) for q in probes),"complete RGBA probes")
  need(probes[0][:3]==[255,0,0] and probes[1][:3]==[0,255,0],"independent endpoint probe")
  need(type(p["glbAlpha"]) in (float,int) and abs(p["glbAlpha"]-0.4980392156862745)<1e-7,"literal 127/255 alpha")
  need(same(a,{"entry":entry,"case":"absent","publicType":"undefined","rawType":"undefined","unchanged":True,"reference":p["reference"]}),"same prior reference before absent API")
  controls.append(p)
 need(same({k:v for k,v in controls[0].items() if k!="entry"},{k:v for k,v in controls[1].items() if k!="entry"}),"actual old two module references byte digest/probe equality")
 return {"classification":STATUS,"rc":rc,"tests":4,"positive":2,"guardedRed":2,"controls":controls,"witnesses":rows,"stdout":meta(raw),"stderr":meta(err)}
def types_old(raw,err,rc):
 need(rc in (1,2) and not err,"ordinary strict TS denial")
 p=re.compile(r"(?:.*[/\\])?r69-stl-geometry\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'fromStl' does not exist on type 'Geometries'\.")
 msgs=[p.fullmatch(l) for l in raw.decode().splitlines()]
 need(len(msgs)==2 and all(msgs),"exact two missing method diagnostics")
 got=[(int(m[1]),int(m[2])) for m in msgs]
 need(got==[(5,38),(6,40)],"exact two positive call columns")
 return {"classification":STATUS,"rc":rc,"diagnostics":[{"line":l,"column":c,"code":"TS2339"} for l,c in got],"stdout":meta(raw),"stderr":meta(err)}
def selftest():
 # Strict synthetic guard unit tests, never actual runtime proof.
 h="running 2 tests\n"+ "".join("test "+n+" ... "+m+"\nok\n" for n,m in zip(NAMES,MARKERS))+"\ntest result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 99 filtered out; finished in 0.00s\n"
 c=(json.dumps({"reason":"compiler-message","message":{"level":"error","code":{"code":"E0599"},"message":"no method named `import_stl` found for &mut TriaEngine","spans":[{"is_primary":True,"file_name":"src/geometry/r69_stl_import_tests.rs","line_start":9,"line_end":9}]}})+"\n"+json.dumps({"reason":"build-finished","success":False})+"\n").encode()
 ce=b"error: could not compile `tria-wasm` (lib test)\n"
 s=["TAP version 13"]
 for i,entry in enumerate(ENTRIES):
  r={"entry":entry,"case":"prior","reference":"a"*64,"probes":[[255,0,0,255],[0,255,0,255]],"geometry":True,"glbAlpha":0.4980392156862745,"legacyClone":True,"inUse":True}
  a={"entry":entry,"case":"absent","publicType":"undefined","rawType":"undefined","unchanged":True,"reference":r["reference"]}
  s += ["# R69_WEB_STL "+json.dumps(r),"ok "+str(i*2+1)+" - "+entry+": "+TITLES[0],"# R69_WEB_STL "+json.dumps(a),"not ok "+str(i*2+2)+" - "+entry+": "+TITLES[1],"  ---","  failureType: 'testCodeFailure'","  error: 'R69_WEB_STL_REQUIRED'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."]
 s += ["1..4","# tests 4","# suites 0","# pass 2","# fail 2","# cancelled 0","# skipped 0","# todo 0"]
 n=("\n".join(s)+"\n").encode();t="\n".join(f"r69-stl-geometry.types.ts({l},{col}): error TS2339: Property 'fromStl' does not exist on type 'Geometries'." for l,col in ((5,38),(6,40))).encode()+b"\n"
 healthy(h.encode(),b"",0);compile_old(c,ce,101);node_old(n,b"",1);types_old(t,b"",2)
 probes=[lambda:healthy(h.replace("formats=5","formats=4").encode(),b"",0),lambda:healthy(h.encode(),b"",101),lambda:compile_old(c.replace(b"E0599",b"E0308"),ce,101),lambda:compile_old(c.replace(b'"line_start": 9',b'"line_start": 8'),ce,101),lambda:compile_old(c,ce,0),lambda:node_old(n.replace(b"R69_WEB_STL_REQUIRED",b"other"),b"",1),lambda:node_old(n.replace(b'"rawType": "undefined"',b'"rawType": "function"'),b"",1),lambda:node_old(n.replace(b'"reference": "'+b"a"*64,b'"reference": "'+b"b"*64,1),b"",1),lambda:node_old(n,b"",0),lambda:types_old(t.replace(b"TS2339",b"TS2345"),b"",2),lambda:types_old(t,b"x",2)]
 for f in probes:
  try:f()
  except (ValueError,TypeError,IndexError):continue
  raise ValueError("synthetic invalid evidence accepted")
 return {"classification":"synthetic_guard_only_not_actual","positiveShapes":4,"rejectedMutations":len(probes)}
if __name__=="__main__":print(json.dumps(selftest(),sort_keys=True))
