#!/usr/bin/env python3
"""R76 fail-closed prospective bounded stored static geometry range proof."""
import argparse,hashlib,json,re
from pathlib import Path

MARKER="# R76_POSITION_RANGE "
SENTINEL="R76_POSITION_RANGE_REQUIRED"
TITLES=tuple((entry,title,case,positive) for entry in ("CPU","GPU-capable CPU") for title,case,positive in (
 ("existing whole-stream update and independent static reference","whole-control",True),
 ("same-ID range exact static frame and stored streams","range",False),
 ("auto normals, line/point and primitive range policy","policy",False),
 ("range admission, atomic failures and reentrant disposal","denials",False)))
NATIVE_NAMES=("r76_position_range_native_existing_whole_update_reference","r76_position_range_native_same_identity_and_streams","r76_position_range_native_auto_normals_and_primitive_policy","r76_position_range_native_atomic_denials")
CONTROL="R76_POSITION_RANGE_NATIVE old_whole=true independent_full_rgba=true analytic_picks_bounds=true same_id=true hidden_uv0=true shared_users=true independent_clone=true no_render=true"
DESIRED=(
 "R76_POSITION_RANGE_NATIVE same_id=true literal_range=true complete_other_streams=true hidden_uv0=true full_rgba=true analytic_picks_bounds=true all_users=true clone_unchanged=true exact_noop=true no_render=true",
 "R76_POSITION_RANGE_NATIVE auto_normal_policy=true independent_whole_reference=true line_point=true signed_zero_exact=true primitive_noop=true real_edit_cache_eviction=true",
 "R76_POSITION_RANGE_NATIVE denials=15 zero_partial_mutation=true range_and_cap=true no_deformation=true stale=true ids_unconsumed=true actual_arcs_preserved=true",
)
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
# Authored literal pixels and current independent whole-update/GLB references verified on actual R75 CPU and GPU-capable CPU WASM.
GOLD={"bytes":27648,"before":"f92760614708121b0ee1b34963082f96d1eabe4f2e7f46defe9cfb2dd4d059d1",
      "after":"1dc89315480f36af2d701d9eab350aa5a72c9bc00a2cc9756114a07bf5ec396f",
      "beforeGlb":"cf74c14249656ffd2ea1e4fa036d1d7e9d50d5f196ce404d0fa5866729cb2eb4",
      "afterGlb":"733605d61401802a72846a5ca66bfa25b44f51af1fd3b3fc255b5348463f6a41",
      "probes":[[255,0,0,255],[0,255,0,255],[0,0,255,255],[0,0,0,255]]}
AUTO="214799086c075d1fd75ad152b9851858ec4af31f5e18de56f4893e303d717db0"
def need(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def unique(rows):
    out={}
    for k,v in rows:
        need(k not in out,"duplicate JSON key "+k);out[k]=v
    return out
def exact(a,b):return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))
def cases(mode):
    rows=[]
    for entry,_,case,positive in TITLES:
        common={"entry":entry,"case":case,"gold":GOLD}
        if positive:row={**common,"autoGlb":AUTO,"wholeUpdateExact":True,"sharedUsers":True,"cloneIndependent":True,"existingNormalsReference":True,"noRender":True}
        elif mode=="red":row={**common,"case":case+"-absent","types":["undefined","undefined"],"unchanged":True}
        elif case=="range":row={**common,"exactReference":True,"sameId":True,"allUsers":True,"cloneIndependent":True,"ownedView":True,"readOnce":True,"exactNoop":True,"noRender":True}
        elif case=="policy":row={**common,"autoGlb":AUTO,"existingNormalsReference":True,"linePoint":True,"primitiveNoop":True,"primitiveRealEditEvicts":True}
        elif case=="denials":row={**common,"invalidJs":16,"invalidJsRawCalls":0,"invalidNative":5,"reentrantReads":1,"disposedRawCalls":0,"unchanged":True}
        else:raise ValueError("unknown case")
        rows.append(row)
    return rows
def node(raw,rc,mode,prior=None):
    text=raw.decode();lines=text.splitlines();passed=2 if mode=="red" else 8
    need(rc==(1 if mode=="red" else 0) and lines[0]=="TAP version 13" and lines.count("1..8")==1,"actual TAP8 exit")
    for k,n in (("tests",8),("suites",0),("pass",passed),("fail",8-passed),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"exact TAP "+k)
    want=[("ok" if mode=="green" or positive else "not ok",str(i+1),entry+": R76 "+title)
          for i,(entry,title,_,positive) in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"exact ordered outcomes")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    need(len(blocks)==8-passed,"exact failure blocks")
    for block in blocks:
        ls=block.splitlines()
        need(ls.count("  failureType: 'testCodeFailure'")==1 and ls.count("  code: 'ERR_ASSERTION'")==1 and
             ls.count("  name: 'AssertionError'")==1 and [x for x in ls if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],
             "unrelated setup/runtime failure")
    rows=[json.loads(x[len(MARKER):],object_pairs_hook=unique) for x in lines if x.startswith(MARKER)]
    need(len(rows)==8 and exact(rows,cases(mode)),"exact all eight raw scope/analytic/reference markers")
    controls=[rows[i] for i in (0,4)]
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and prior["tests"]==8 and
             prior["positive"]==2 and prior["guardedRed"]==6 and exact(controls,prior["controls"]) and
             exact(prior["witnesses"],cases("red")),"actual admitted old exact controls required")
    return {"classification":STATUS[mode],"rc":rc,"tests":8,"positive":passed,"guardedRed":8-passed,
            "controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
def types(raw,rc,mode):
    if mode=="green":
        need(rc==0 and raw==b"","strict source/packed TSC failed");rows=[]
    else:
        need(rc in (1,2),"ordinary TSC diagnostics")
        pat=re.compile(r"(?:.*[/\\])?r76-position-range\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'updatePositionsRange' does not exist on type 'Geometries'\.")
        matches=[pat.fullmatch(l) for l in raw.decode().splitlines()]
        need(len(matches)==2 and all(matches),"only exact missing public method diagnostics")
        found=[(int(m.group(1)),int(m.group(2))) for m in matches]
        need(found==[(4,39),(5,40)],"exact old TS fixture positions")
        rows=[{"line":l,"column":c,"method":"updatePositionsRange","code":"TS2339"} for l,c in found]
    return {"classification":STATUS[mode],"rc":rc,"diagnostics":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
def native_compile(raw,err,rc):
    need(rc==101,"ordinary missing API compile denial")
    rows=[json.loads(x,object_pairs_hook=unique) for x in raw.decode().splitlines()]
    need(rows and rows[-1]=={"reason":"build-finished","success":False},"actual Cargo terminal error")
    errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    coded=[m for m in errors if m.get("code") is not None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599","exact one missing raw method diagnostic")
    extra=[m for m in errors if m.get("code") is None]
    need(not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 1 previous error","unrelated compiler error")
    m=coded[0];spans=[s for s in m["spans"] if s["is_primary"]]
    need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/geometry/r76_position_range_tests.rs") and
         spans[0]["line_start"]==spans[0]["line_end"]==7 and re.search(r"no method named `update_geometry_positions_range`",m["message"]) and "TriaEngine" in m["message"],
         "exact native missing API/span")
    need("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"ordinary cargo error only")
    return {"classification":STATUS["red"],"rc":rc,"diagnostics":[{"code":"E0599","file":spans[0]["file_name"],"line":7,"method":"update_geometry_positions_range","message":m["message"]}],
        "stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def native_host(raw,err,rc,mode):
    need(rc==0,"actual native host failed")
    text=raw.decode();ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(ns))],"exact native pass count")
    for n in ns:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native test")
    marks=sorted(re.findall(r"^R76_POSITION_RANGE_NATIVE[^\n]+$",text,re.M))
    need(marks==sorted([CONTROL]+([] if mode=="red" else list(DESIRED))) and not re.search(r"^error",err.decode(),re.M),"exact native controls/desired markers")
    return {"classification":"old_healthy_control" if mode=="red" else STATUS["green"],"rc":rc,"passed":len(ns),"namedTests":list(ns),
            "markers":marks,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def self_test():
    def tap(mode):
        rows=cases(mode);out=["TAP version 13"]
        for i,(entry,title,_,positive) in enumerate(TITLES):
            good=mode=="green" or positive
            out.extend([MARKER+json.dumps(rows[i],separators=(",",":")),("ok" if good else "not ok")+f" {i+1} - {entry}: R76 {title}"])
            if not good:out.extend(["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."])
        passed=2 if mode=="red" else 8
        out.extend(["1..8","# tests 8","# suites 0",f"# pass {passed}",f"# fail {8-passed}","# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"])
        return ("\n".join(out)+"\n").encode()
    old,new=tap("red"),tap("green")
    prior=node(old,1,"red");node(new,0,"green",prior)
    ts=("r76-position-range.types.ts(4,39): error TS2339: Property 'updatePositionsRange' does not exist on type 'Geometries'.\n"
        "r76-position-range.types.ts(5,40): error TS2339: Property 'updatePositionsRange' does not exist on type 'Geometries'.\n").encode()
    types(ts,2,"red");types(b"",0,"green")
    compiler={"reason":"compiler-message","message":{"level":"error","code":{"code":"E0599"},"message":"no method named `update_geometry_positions_range` found for mutable reference `&mut TriaEngine` in the current scope",
        "spans":[{"file_name":"src/geometry/r76_position_range_tests.rs","is_primary":True,"line_start":7,"line_end":7}]}}
    cr=(json.dumps(compiler)+"\n"+json.dumps({"reason":"build-finished","success":False})+"\n").encode()
    ce=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n"
    native_compile(cr,ce,101)
    def host(mode):
        ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        return ("\n".join([f"test graph::fixture::{n} ... ok" for n in ns]+[CONTROL]+([] if mode=="red" else list(DESIRED))+[f"test result: ok. {len(ns)} passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s"])+"\n").encode()
    h0,h1=host("red"),host("green");native_host(h0,b"",0,"red");native_host(h1,b"",0,"green")
    probes=[lambda:node(old,0,"red"),lambda:node(old.replace(SENTINEL.encode(),b"wrong"),1,"red"),
        lambda:node(old.replace(b"wholeUpdateExact",b"wrong"),1,"red"),lambda:node(old.replace(b"# pass 2",b"# pass 1"),1,"red"),
        lambda:node(old.replace(GOLD["before"].encode(),b"x"*64),1,"red"),lambda:node(new,0,"green"),lambda:node(new,0,"green",{**prior,"positive":1}),
        lambda:node(new.replace(b'"invalidNative":5',b'"invalidNative":6'),0,"green",prior),
        lambda:node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),lambda:types(ts.replace(b"TS2339",b"TS2345"),2,"red"),
        lambda:types(ts+ts,2,"red"),lambda:types(b"warning",0,"green"),lambda:native_compile(cr.replace(b"E0599",b"E0609"),ce,101),
        lambda:native_compile(cr.replace(b'"line_start": 7',b'"line_start": 8'),ce,101),
        lambda:native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),
        lambda:native_host(h1.replace(b"literal_range=true",b"literal_range=false"),b"",0,"green")]
    for f in probes:
        try:f()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError("invalid synthetic guard accepted")
    print(f"SYNTHETIC ONLY: 7 positive / {len(probes)} negative parser controls")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true");p.add_argument("--kind",choices=("node","types","native-compile","native-host"))
    p.add_argument("--mode",choices=tuple(STATUS));p.add_argument("--log",type=Path);p.add_argument("--stderr",type=Path)
    p.add_argument("--exit",dest="exit_path",type=Path);p.add_argument("--receipt",type=Path);p.add_argument("--prior",type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(all((a.kind,a.mode,a.log,a.stderr,a.exit_path,a.receipt)),"actual raw and new receipt required")
    raw=a.log.read_bytes();err=a.stderr.read_bytes();ex=a.exit_path.read_bytes();need(re.fullmatch(rb"(?:0|1|2|101)\n",ex) is not None,"exact exit file")
    rc=int(ex);prior=json.loads(a.prior.read_bytes(),object_pairs_hook=unique) if a.prior else None
    if a.kind=="native-compile":need(a.mode=="red","native compile old only");d=native_compile(raw,err,rc)
    elif a.kind=="native-host":d=native_host(raw,err,rc,a.mode)
    else:
        need(not err,"unexpected separate stderr");d=node(raw,rc,a.mode,prior) if a.kind=="node" else types(raw,rc,a.mode)
    d.update(exitSha256=sha(ex),stderrBytes=len(err),stderrSha256=sha(err))
    need(not a.receipt.exists(),"new actual receipt only");a.receipt.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n");print(d["classification"])
if __name__=="__main__":main()
