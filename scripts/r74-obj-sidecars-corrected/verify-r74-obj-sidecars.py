#!/usr/bin/env python3
"""Exact R74 old/desired native, Node and strict TS classifiers; no runtime here."""
import argparse,hashlib,json,re
from pathlib import Path
TITLES=("R74 base entry remains model-free and ordinary CPU geometry",
        "R74 retained asset glTF local caller bytes and ownership control",
        "R74 caller-owned OBJ model, literal sidecars and actual CPU/GLB",
        "R74 caller input boundary and native invalid rows are atomic",
        "R74 exact byte views, caller Map overrides, placement and model retirement")
SENTINEL="R74_OBJ_SIDECARS_REQUIRED"
NAMES=("r74_obj_native_existing_reference","r74_obj_native_existing_literal_and_budget_controls",
       "r74_obj_native_adopt_matches_direct_cpu_geometry_and_glb","r74_obj_native_transport_rejects_atomically","r74_obj_native_model_retirement_preserves_external_references")
BASE_NAME="r54_base_module_explicit_imported_animation_capability_is_rejected"
def need(b,m):
 if not b:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def unique(items):
 d={}
 for k,v in items:need(k not in d,"duplicate JSON field");d[k]=v
 return d
def hexsha(x):return isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) is not None
def result(raw,rc,mode,**extras):return dict(classification=mode,rc=rc,rawBytes=len(raw),rawSha256=sha(raw),**extras)
def node(raw,err,rc,mode,oracle,prior=None):
 need(not err,"no unexpected Node stderr")
 t=raw.decode();ls=t.splitlines();red=mode=="old";passed=2 if red else 5
 need(rc==(1 if red else 0) and ls[0]=="TAP version 13" and ls.count("1..5")==1,"exact five actual TAP tests")
 for k,n in (("tests",5),("suites",0),("pass",passed),("fail",5-passed),("cancelled",0),("skipped",0),("todo",0)):
  need(re.findall(r"^# "+k+r" (\d+)$",t,re.M)==[str(n)],"exact TAP "+k)
 want=[("not ok" if red and i>=2 else "ok",str(i+1),n) for i,n in enumerate(TITLES)]
 need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",t,re.M)==want,"exact official named case ordering")
 blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",t,re.M|re.S)
 need(len(blocks)==5-passed,"exact failure inventory")
 for b in blocks:
  l=b.splitlines();need(l.count("  failureType: 'testCodeFailure'")==l.count("  code: 'ERR_ASSERTION'")==l.count("  name: 'AssertionError'")==1 and [x for x in l if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"only deliberate absent API sentinel")
 rows=[json.loads(x.removeprefix("# R74_OBJ_WEB "),object_pairs_hook=unique) for x in ls if x.startswith("# R74_OBJ_WEB ")]
 need(len(rows)==5,"all five marker records")
 base,ctrl=rows[:2]
 need(set(base)=={"case","wire","rgba","assetOnly"} and base["case"]=="base" and base["assetOnly"] is True and base["wire"]==oracle["wireMarker"] and hexsha(base["rgba"]),"exact original wire and base CPU positive")
 need(set(ctrl)=={"case","reads","rgba","retired"} and ctrl["case"]=="gltf-control" and ctrl["reads"]==1 and ctrl["retired"] is True and hexsha(ctrl["rgba"]),"retained existing actual glTF positive")
 if red:
  for r,k in zip(rows[2:],("adopt","denials","lifetime")):
   need(r==dict(case=k+"-absent",types=["undefined","undefined"],atomic=True,wire=oracle["obj"]["sha256"]),"exact absent raw/public and unchanged state "+k)
 else:
  adopt,denial,lifetime=rows[2:]
  need(set(adopt)=={"case","wire","rgba","glb","bytes","geometry","textures","owned","rawExact","fetches"} and adopt["case"]=="adopt" and adopt["wire"]==oracle["wireMarker"] and hexsha(adopt["rgba"]) and hexsha(adopt["glb"]) and adopt["bytes"]>500 and (adopt["geometry"],adopt["textures"],adopt["owned"],adopt["rawExact"],adopt["fetches"])==(3,3,True,True,0),"actual exact adoption render and GLB")
  need(denial==dict(case="denials",invalidMap=9,invalidSource=5,invalidCaps=1,invalidOptions=2,stale=True,rawDenials=3,atomic=True,afterValid=True),"exact malformed domain")
  need(lifetime==dict(case="lifetime",view=True,mapOverrides=0,placement=True,external=True,retired=True,disposedRawCalls=0),"exact caller/ownership controls")
  need(prior and prior["classification"]=="confirmed_guarded_red" and prior["controls"]==rows[:2],"admitted actual old controls unchanged")
 return result(raw,rc,"confirmed_guarded_red" if red else "no_gap_observed",tests=5,positive=passed,guardedRed=5-passed,controls=rows[:2],witnesses=rows)
def types(raw,err,rc,mode):
 need(not err,"no unrelated TSC stderr")
 if mode=="corrected":
  need(rc==0 and raw==b"","strict actual corrected declarations");return result(raw,rc,"no_gap_observed",diagnostics=[])
 need(rc in (1,2),"old TS missing API exit")
 pattern=re.compile(r"(?:.*[/\\])?r74-obj-sidecars\.types\.ts\((\d+),(\d+)\): error TS(\d+): (.+)")
 rows=[pattern.fullmatch(x) for x in raw.decode().splitlines()]
 need(len(rows)==2 and all(rows),"only exact two old diagnostics")
 got=sorted((int(x[1]),int(x[2]),x[3],x[4]) for x in rows)
 need(got[0][:3] in ((2,42,"2305"),(2,42,"2724")) and got[0][3] in ('Module \'"@tria-rs/web/gpu"\' has no exported member \'ObjModelOptions\'.','\'"@tria-rs/web/gpu"\' has no exported member named \'ObjModelOptions\'. Did you mean \'ModelOptions\'?'),"exact old type absence")
 need(got[1]==(7,35,"2339","Property 'loadObj' does not exist on type 'Models'."),"exact old public method absence")
 return result(raw,rc,"confirmed_guarded_red",diagnostics=[dict(line=l,column=c,code="TS"+n,message=m) for l,c,n,m in got])
def native_compile(raw,err,rc):
 need(rc==101,"actual old raw compile failure")
 rows=[json.loads(x,object_pairs_hook=unique) for x in raw.decode().splitlines()]
 need(rows and rows[-1]=={"reason":"build-finished","success":False},"exact Cargo failure terminal")
 errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
 coded=[m for m in errors if m["code"] is not None];extra=[m for m in errors if m["code"] is None]
 need(len(coded)==1 and coded[0]["code"]["code"]=="E0599","only one intended missing raw method")
 need(not extra or len(extra)==1 and extra[0]["message"] in ("aborting due to 1 previous error","aborting due to previous error"),"no unrelated uncoded error")
 m=coded[0];spans=[q for q in m["spans"] if q["is_primary"]]
 need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/models/r74_obj_sidecars_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"]==18,"exact missing method frozen source span")
 need("no method named `load_obj`" in m["message"] and "TriaEngine" in m["message"],"exact required missing method")
 need("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no unrelated cargo diagnostic")
 return result(raw,rc,"confirmed_guarded_red",diagnostics=[dict(code="E0599",line=18,method="load_obj",file=spans[0]["file_name"],message=m["message"])])
def native_host(raw,err,rc,mode):
 need(rc==0 and not re.search(r"(?m)^error(?:\[|:)",err.decode()),"actual positive native terminal")
 t=raw.decode();names=(BASE_NAME,) if mode=="base" else NAMES[:2] if mode=="old" else NAMES
 need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",t,re.M)==[str(len(names))],"exact native test total")
 for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",t,re.M))==1,"exact native test "+n)
 marks=re.findall(r"^R74_OBJ_NATIVE [^\n]+$",t,re.M)
 if mode=="base":need(not marks,"base has no asset witness")
 else:
  expected=set(marks)
  control=next((m for m in marks if "control=direct " in m),"")
  d=re.fullmatch(r"R74_OBJ_NATIVE control=direct rgba=([0-9a-f]{16}) depth_count=(\d+) glb_bytes=(\d+) requests=6 textures=3 geometry=3",control)
  need(d and int(d[2])>400 and int(d[3])>500,"nonvacuous exact native CPU/depth and GLB")
  literal="R74_OBJ_NATIVE control=literal alias_not_substituted=true view_budget_47_48=true source_preflight=true invalid_mtl=true empty_distinct=true"
  want={control,literal}
  if mode=="corrected":
   adopt=next((m for m in marks if "corrected=adopt " in m),"")
   need(adopt==f"R74_OBJ_NATIVE corrected=adopt rgba={d[1]} depth_count={d[2]} textures=3 geometry=3 full_cpu=true glb=true owned=true","corrected exact direct native CPU/depth")
   want|={adopt,"R74_OBJ_NATIVE corrected=denials packed=15 source=3 byte_caps=2 atomic=true empty_distinct=true after_valid=true","R74_OBJ_NATIVE corrected=lifetime external=true retired=true old_model_stale=true new_independent=true"}
  need(len(marks)==len(want) and expected==want,"complete exact native marker inventory")
 return result(raw,rc,"old_healthy_control" if mode!="corrected" else "no_gap_observed",namedTests=list(names),passed=len(names),markers=sorted(marks))
def self_test(oracle):
 rows=[dict(case="base",wire=oracle["wireMarker"],rgba="1"*64,assetOnly=True),dict(case="gltf-control",reads=1,rgba="2"*64,retired=True)]+[dict(case=k+"-absent",types=["undefined","undefined"],atomic=True,wire=oracle["obj"]["sha256"]) for k in ("adopt","denials","lifetime")]
 lines=["TAP version 13"]
 for i,(title,r) in enumerate(zip(TITLES,rows)):
  lines+=["# R74_OBJ_WEB "+json.dumps(r),("ok" if i<2 else "not ok")+f" {i+1} - {title}"]
  if i>=2:lines+=["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."]
 lines+=["1..5","# tests 5","# suites 0","# pass 2","# fail 3","# cancelled 0","# skipped 0","# todo 0"]
 raw=("\n".join(lines)+"\n").encode();node(raw,b"",1,"old",oracle)
 for bad,rc in [(raw.replace(SENTINEL.encode(),b"setup failure"),1),(raw.replace(b'"atomic": true',b'"atomic": false'),1),(raw,0),(raw.replace(b"# tests 5",b"# tests 4"),1)]:
  try:node(bad,b"",rc,"old",oracle)
  except ValueError:pass
  else:raise AssertionError("bad raw evidence admitted")
 ts=b'r74-obj-sidecars.types.ts(2,42): error TS2305: Module \'"@tria-rs/web/gpu"\' has no exported member \'ObjModelOptions\'.\nr74-obj-sidecars.types.ts(7,35): error TS2339: Property \'loadObj\' does not exist on type \'Models\'.\n'
 types(ts,b"",2,"old")
 try:types(ts.replace(b"TS2339",b"TS2307"),b"",2,"old")
 except ValueError:pass
 else:raise AssertionError("unrelated TS diagnostic admitted")
 print("R74 pure synthetic capability classifiers passed; 5 malformed controls rejected. No actual runtime.")
def main():
 p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--kind",choices=("node","types","native-compile","native-host"));p.add_argument("--mode",choices=("old","corrected","base"));p.add_argument("--oracle",type=Path,required=True);p.add_argument("--stdout",type=Path);p.add_argument("--stderr",type=Path);p.add_argument("--exit",type=Path);p.add_argument("--prior",type=Path);p.add_argument("--out",type=Path);a=p.parse_args()
 o=json.loads(a.oracle.read_bytes());need(o["classification"]=="pure_original_R74_OBJ_MTL_wire_and_analytic_reference","exact oracle")
 if a.self_test:self_test(o);return
 raw=a.stdout.read_bytes();err=a.stderr.read_bytes();rc=int(a.exit.read_text());need(a.exit.read_bytes()==f"{rc}\n".encode(),"exact exit wire")
 if a.kind=="node":r=node(raw,err,rc,a.mode,o,json.loads(a.prior.read_bytes()) if a.prior else None)
 elif a.kind=="types":r=types(raw,err,rc,a.mode)
 elif a.kind=="native-compile":r=native_compile(raw,err,rc)
 else:r=native_host(raw,err,rc,a.mode)
 r.update(stderrBytes=len(err),stderrSha256=sha(err),exitSha256=sha(a.exit.read_bytes()),oracleSha256=sha(a.oracle.read_bytes()))
 a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
