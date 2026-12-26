#!/usr/bin/env python3
"""Exact R73 test-only old/desired classifiers; no host build or execution."""
import argparse, hashlib, json, re
from pathlib import Path
TITLES=("R73 base ordinary CPU and no asset Model methods",
        "R73 existing model rest, clip, baked pose and GLB controls",
        "R73 manual Model morph edit ownership, peer and playback",
        "R73 Model morph boundary rejects atomic incompatible edits",
        "R73 Model morph caller arrays are checked once and disposal is guarded")
MARKER="# R73_MANUAL_MORPH "
SENTINEL="R73_MANUAL_MORPH_REQUIRED"
NATIVE=((5,"model_morph_weights"),(8,"set_model_morph_weights"))
TYPES=((3,37,"getMorphWeights"),(4,27,"setMorphWeights"))
NAMES=("r73_manual_morph_native_existing_controls","r73_manual_morph_native_edit_and_playback_handoff","r73_manual_morph_native_denials")
MARKS=("R73_MANUAL_MORPH native_existing=true shared_geometry=true node_rest=true original_clip=true full_baked_rgba=true",
       "R73_MANUAL_MORPH native_edit=true owned=true peer=true no_render=true playback_handoff=true glb_current=true full_baked_rgba=true",
       "R73_MANUAL_MORPH native_denials=true invalid_weights=7 invalid_owner=4 active_and_fading=true normal_mismatch_overflow_skin=true replaced=true no_partial_commit=true")
BASE_NAME="r54_base_module_explicit_imported_animation_capability_is_rejected"
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
GOLD={"restA":[.25,.75],"restB":[.75,.25],"half":[.5,.5],
      "restBounds":[[-1.25,.125,0,-.5,.75,0],[1,-.125,0,1.75,.5,0]],
      "halfBounds":[[-1.125,0,0,-.375,.625,0],[1,-.125,0,1.75,.5,0]],"bytes":27648}
def need(p,m):
 if not p:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def unique(rows):
 d={}
 for k,v in rows:need(k not in d,"duplicate JSON key");d[k]=v
 return d
def same(a,b):return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))
def hexsha(s):return isinstance(s,str) and re.fullmatch("[a-f0-9]{64}",s) is not None
def gold(g):
 need(set(g)==set(GOLD)|{"restRgba","halfRgba"} and same({k:v for k,v in g.items() if k in GOLD},GOLD),"exact independent authored weights and analytic bounds")
 need(hexsha(g["restRgba"]) and hexsha(g["halfRgba"]) and g["restRgba"]!=g["halfRgba"],"distinct exact whole frame digest")
def expected(g,mode,edit=None):
 base={"case":"base","rgba":g["restRgba"],"bytes":27648,"assetOnly":True}
 ctrl={"case":"control","gold":g,"shared":True,"clips":True,"baked":True}
 if mode=="red":
  return [base,ctrl,*[{"case":k+"-absent","gold":g,"types":["undefined"]*4,"unchanged":True} for k in ("edit","denials","boundary")]]
 need(hexsha(edit) and edit not in (g["restRgba"],g["halfRgba"]),"distinct manual edited full frame")
 return [base,ctrl,{"case":"edit","gold":g,"editedRgba":edit,"owned":True,"peer":True,"noRender":True,"glb":True,"handoff":True},
         {"case":"denials","gold":g,"invalidWeights":7,"invalidOwner":3,"activeAndFading":True,"replaced":True,"noPartialCommit":True},
         {"case":"boundary","gold":g,"invalidJs":6,"invalidRawCalls":0,"readOnce":True,"iteratorRead":0,"reentrantDisposeRawCalls":0}]
def node(raw,rc,mode,prior=None):
 t=raw.decode();lines=t.splitlines();passed=2 if mode=="red" else 5
 need(rc==(1 if mode=="red" else 0) and lines[0]=="TAP version 13" and lines.count("1..5")==1,"exact TAP5 terminal scope")
 for k,n in (("tests",5),("suites",0),("pass",passed),("fail",5-passed),("cancelled",0),("skipped",0),("todo",0)):
  need(re.findall(r"^# "+k+r" (\d+)$",t,re.M)==[str(n)],"exact TAP summary "+k)
 want=[("ok" if mode=="green" or i<2 else "not ok",str(i+1),n) for i,n in enumerate(TITLES)]
 need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",t,re.M)==want,"exact ordered named tests")
 blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",t,re.M|re.S)
 need(len(blocks)==5-passed,"exact old failure blocks")
 for block in blocks:
  ls=block.splitlines()
  need(ls.count("  failureType: 'testCodeFailure'")==1 and ls.count("  code: 'ERR_ASSERTION'")==1 and ls.count("  name: 'AssertionError'")==1 and [x for x in ls if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"unrelated test/setup failure")
 rows=[json.loads(x[len(MARKER):],object_pairs_hook=unique) for x in lines if x.startswith(MARKER)]
 need(len(rows)==5,"exact five actual marker rows");g=rows[1]["gold"];gold(g)
 need(same(rows,expected(g,mode,rows[2].get("editedRgba"))),"exact source/installed current marker fields")
 if mode=="green":
  need(type(prior) is dict and prior["classification"]==STATUS["red"] and prior["tests"]==5 and prior["positive"]==2 and prior["guardedRed"]==3 and same(prior["witnesses"],expected(g,"red")),"actual admitted old complete gold/markers required")
 return {"classification":STATUS[mode],"rc":rc,"tests":5,"positive":passed,"guardedRed":5-passed,"controls":rows[:2],"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
def types(raw,rc,mode):
 if mode=="green":need(rc==0 and raw==b"","actual strict source/packed typecheck");d=[]
 else:
  need(rc in (1,2),"actual old TS failure")
  p=re.compile(r"(?:.*[/\\])?r73-manual-morph\.types\.ts\((\d+),(\d+)\): error TS2339: Property '([A-Za-z]+)' does not exist on type 'Model'\.")
  rows=[p.fullmatch(l) for l in raw.decode().splitlines()]
  need(len(rows)==2 and all(rows),"only exact missing method diagnostics")
  got=tuple((int(x[1]),int(x[2]),x[3]) for x in rows);need(got==TYPES,"exact old method spans")
  d=[{"line":l,"column":c,"method":m,"code":"TS2339"} for l,c,m in got]
 return {"classification":STATUS[mode],"rc":rc,"diagnostics":d,"rawBytes":len(raw),"rawSha256":sha(raw)}
def native_compile(raw,err,rc):
 need(rc==101,"ordinary old native missing API failure")
 rows=[json.loads(x,object_pairs_hook=unique) for x in raw.decode().splitlines()]
 need(rows and rows[-1]=={"reason":"build-finished","success":False},"Cargo terminal build failure")
 msgs=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
 coded=[m for m in msgs if m.get("code") is not None];extra=[m for m in msgs if m.get("code") is None]
 need(len(coded)==2 and all(m["code"]["code"]=="E0599" for m in coded),"exact two absent asset raw methods")
 need(not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 2 previous errors","unrelated uncoded compiler error")
 out=[]
 for m in coded:
  spans=[x for x in m["spans"] if x["is_primary"]]
  need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/models/r73_manual_morph_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"] and "TriaEngine" in m["message"],"exact frozen Rust owner/span")
  x=re.search(r"no method named `([a-z_]+)`",m["message"]);need(x is not None,"method name")
  out.append({"code":"E0599","line":spans[0]["line_start"],"method":x[1],"message":m["message"],"file":spans[0]["file_name"]})
 out.sort(key=lambda x:x["line"]);need(tuple((x["line"],x["method"]) for x in out)==NATIVE,"exact required native spans")
 need("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"ordinary cargo compile denial only")
 return {"classification":STATUS["red"],"rc":rc,"diagnostics":out,"rawBytes":len(raw),"rawSha256":sha(raw)}
def native_host(raw,err,rc,mode):
 need(rc==0,"ordinary native host success")
 t=raw.decode();names=(BASE_NAME,) if mode=="base" else NAMES[:1] if mode=="red" else NAMES
 marks=() if mode=="base" else MARKS[:1] if mode=="red" else MARKS
 need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",t,re.M)==[str(len(names))],"exact native total")
 for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",t,re.M))==1,"exact named native test "+n)
 need(sorted(re.findall(r"^R73_MANUAL_MORPH[^\n]+$",t,re.M))==sorted(marks) and not re.search(r"^error",err.decode(),re.M),"exact native marker inventory")
 return {"classification":"old_healthy_control" if mode!="green" else STATUS["green"],"rc":rc,"passed":len(names),"namedTests":list(names),"markers":list(marks),"rawBytes":len(raw),"rawSha256":sha(raw)}
def test():
 g={**GOLD,"restRgba":"1"*64,"halfRgba":"2"*64}
 def tap(mode):
  rows=expected(g,mode,"3"*64);out=["TAP version 13"]
  for i,n in enumerate(TITLES):
   ok=mode=="green" or i<2;out.append(("# "+MARKER[2:])+json.dumps(rows[i],separators=(",",":")))
   out += [("ok" if ok else "not ok")+f" {i+1} - {n}"]
   if not ok:out += ["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."]
  passed=2 if mode=="red" else 5
  out+=["1..5","# tests 5","# suites 0",f"# pass {passed}",f"# fail {5-passed}","# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"]
  return ("\n".join(out)+"\n").encode()
 old=node(tap("red"),1,"red");node(tap("green"),0,"green",old)
 bugs=[(tap("red").replace(SENTINEL.encode(),b"setup"),1,"red",None),(tap("green").replace(b'"assetOnly":true',b'"assetOnly":false'),0,"green",old),(tap("green"),0,"green",None),(tap("red").replace(b"# tests 5",b"# tests 4"),1,"red",None),(tap("red"),0,"red",None)]
 for raw,rc,mode,prior in bugs:
  try:node(raw,rc,mode,prior)
  except ValueError:pass
  else:raise AssertionError("malformed proof admitted")
 ts=("\n".join(f"r73-manual-morph.types.ts({l},{c}): error TS2339: Property '{m}' does not exist on type 'Model'." for l,c,m in TYPES)+"\n").encode()
 types(ts,2,"red");types(b"",0,"green")
 print("R73 pure synthetic old/green guard and five negative controls passed; no runtime claim")
def main():
 p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--kind",choices=("node","types","native-compile","native-host"));p.add_argument("--expect",choices=("red","green","base"));p.add_argument("--stdout",type=Path);p.add_argument("--stderr",type=Path);p.add_argument("--exit",type=Path);p.add_argument("--prior",type=Path)
 a=p.parse_args()
 if a.self_test:test();return
 need(a.kind and a.expect and a.stdout and a.exit,"exact input paths required")
 raw=a.stdout.read_bytes();err=a.stderr.read_bytes() if a.stderr else b"";rc=int(a.exit.read_text())
 if a.kind=="node":
  need(not err,"unexpected Node stderr");d=node(raw,rc,a.expect,json.loads(a.prior.read_bytes(),object_pairs_hook=unique) if a.prior else None)
 elif a.kind=="types":need(not err,"unexpected TS stderr");d=types(raw,rc,a.expect)
 elif a.kind=="native-compile":need(a.expect=="red","old compile only");d=native_compile(raw,err,rc)
 else:d=native_host(raw,err,rc,a.expect)
 print(json.dumps(d,indent=2,sort_keys=True))
if __name__=="__main__":main()
