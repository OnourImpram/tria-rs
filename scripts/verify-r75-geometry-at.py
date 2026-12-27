#!/usr/bin/env python3
"""R75 strict prospective static attachment rebind oracle; self-test is synthetic only."""
import argparse,hashlib,json,re
from pathlib import Path

MARKER="# R75_GEOMETRY_AT "
SENTINEL="R75_GEOMETRY_AT_REQUIRED"
TITLES=(
    ("CPU","existing single geometry reference and whole-node setter","single-control",True),
    ("CPU","static geometry rebind and independent resource retirement","single-rebind",False),
    ("CPU","atomic geometry admission and disposed boundary","single-denials",False),
    ("GPU-capable CPU","existing single geometry reference and whole-node setter","single-control",True),
    ("GPU-capable CPU","static geometry rebind and independent resource retirement","single-rebind",False),
    ("GPU-capable CPU","atomic geometry admission and disposed boundary","single-denials",False),
    ("GPU-capable CPU","existing shared multipart geometry and independent reference","multipart-control",True),
    ("GPU-capable CPU","independent imported multipart attachment geometry","multipart-rebind",False),
    ("GPU-capable CPU","imported morph rest and active manual pose denied atomically","morph-denials",False),
)
NATIVE_NAMES=("r75_geometry_at_native_existing_controls","r75_geometry_at_native_exact_rebind","r75_geometry_at_native_atomic_denials")
CONTROL="R75_GEOMETRY_AT native_control=true independent_stage=true full_rgba=true exact_picks_bounds=true legacy_whole_mesh=true legacy_material_at=true peer_resource=true complementary_uv_validator=true"
DESIRED=(
 "R75_GEOMETRY_AT native_rebind=true full_reference=true exact_picks_bounds=true single_binding=true material_layer_hierarchy=true selected_shadows=true shared_resources=true old_rebind=true no_render=true",
 "R75_GEOMETRY_AT native_denials=true invalid=13 atomic=true static_only=true sibling_deformation=true hidden_complementary_uv=true ids_unconsumed=true full_rgba_unchanged=true",
)
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
# Independently authored analytic pixel/reference tests executed on the exact
# provisional R74 fresh package before this fixture was frozen. The accepted
# old source and installed runs must reproduce these full controls, and every
# corrected row must also match the admitted old raw receipt.
SINGLE={"bytes":27648,"before":"01b2f86b8c9157b6d3c1a73710c7b365ffcf5dc0046047655e2293e8567ab9b3",
 "after":"6c6edef08b6b9148237175932575d374c4e450eabe7f6b87e8d5fce26fb2b6e0",
 "oldProbe":[255,0,0,255],"newProbe":[0,0,0,255],"movedProbe":[255,0,0,255],"peerProbe":[255,0,0,255]}
MULTI={"bytes":27648,"before":"6c531fd6f877073d89743313b58edd5e9af8fa79d657bd5cbf91a4129ee098f8",
 "after":"ebd294028c394b4807b02fe6b2b54325e6d6dee80753da2ec703e27981608a2e",
 "oldProbe":[0,255,0,255],"newProbe":[0,0,0,255],"movedProbe":[0,255,0,255],"peerProbe":[0,255,0,255]}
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
    for i,(entry,_,case,positive) in enumerate(TITLES):
        common={"entry":entry,"case":case,"gold":SINGLE if i<6 else MULTI}
        if case=="single-control":
            row={**common,"existingWholeReset":True,"existingPartMaterial":True,"sharedPeer":True}
        elif case=="multipart-control":
            row={**common,"legacyWholeCollapse":True,"legacyPartMaterial":True,"sharedMultipartPeer":True}
        elif mode=="red":
            row={**common,"case":case+"-absent","types":["undefined","undefined"],"unchanged":True}
        elif case=="single-rebind":
            row={**common,"exactReference":True,"materialMasksHierarchy":True,"independentPeer":True,"ownedResources":True,"noRender":True,"returnScene":True}
        elif case=="single-denials":
            row={**common,"invalidJs":10,"invalidJsRawCalls":0,"invalidNative":7,"disposedRawCalls":0,"idsUnconsumed":True,"unchanged":True}
        elif case=="multipart-rebind":
            row={**common,"exactReference":True,"onlySelectedPart":True,"peerUnchanged":True,"materialLayersHierarchy":True,"callerOwnedSurvivesModel":True,"noRender":True}
        elif case=="morph-denials":
            row={**common,"restDenied":True,"manualPoseDenied":True,"weightsAndRgbaUnchanged":True}
        else:raise ValueError("unknown case")
        rows.append(row)
    return rows
def node(raw,rc,mode,prior=None):
    text=raw.decode();lines=text.splitlines();passed=3 if mode=="red" else 9
    need(rc==(1 if mode=="red" else 0) and lines[0]=="TAP version 13" and lines.count("1..9")==1,"actual TAP9 exit")
    for k,n in (("tests",9),("suites",0),("pass",passed),("fail",9-passed),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"exact TAP "+k)
    want=[("ok" if mode=="green" or positive else "not ok",str(i+1),entry+": R75 "+title)
          for i,(entry,title,_,positive) in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"exact ordered outcomes")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    need(len(blocks)==9-passed,"exact failure blocks")
    for block in blocks:
        ls=block.splitlines()
        need(ls.count("  failureType: 'testCodeFailure'")==1 and ls.count("  code: 'ERR_ASSERTION'")==1 and
             ls.count("  name: 'AssertionError'")==1 and [x for x in ls if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],
             "unrelated setup/runtime failure")
    rows=[json.loads(x[len(MARKER):],object_pairs_hook=unique) for x in lines if x.startswith(MARKER)]
    need(len(rows)==9 and exact(rows,cases(mode)),"exact all nine raw scope/analytic/reference markers")
    controls=[rows[i] for i in (0,3,6)]
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and prior["tests"]==9 and
             prior["positive"]==3 and prior["guardedRed"]==6 and exact(controls,prior["controls"]) and
             exact(prior["witnesses"],cases("red")),"actual admitted old exact controls required")
    return {"classification":STATUS[mode],"rc":rc,"tests":9,"positive":passed,"guardedRed":9-passed,
            "controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
def types(raw,rc,mode):
    if mode=="green":
        need(rc==0 and raw==b"","strict source/packed TSC failed");rows=[]
    else:
        need(rc in (1,2),"ordinary TSC diagnostics")
        pat=re.compile(r"(?:.*[/\\])?r75-geometry-at\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'setGeometryAt' does not exist on type 'Scene'\.")
        matches=[pat.fullmatch(l) for l in raw.decode().splitlines()]
        need(len(matches)==2 and all(matches),"only exact missing public method diagnostics")
        found=[(int(m.group(1)),int(m.group(2))) for m in matches]
        need(found==[(4,29),(5,30)],"exact old TS fixture positions")
        rows=[{"line":l,"column":c,"method":"setGeometryAt","code":"TS2339"} for l,c in found]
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
    need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/graph/r75_geometry_at_tests.rs") and
         spans[0]["line_start"]==spans[0]["line_end"]==6 and re.search(r"no method named `set_node_geometry_at`",m["message"]) and "TriaEngine" in m["message"],
         "exact native missing API/span")
    need("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"ordinary cargo error only")
    return {"classification":STATUS["red"],"rc":rc,"diagnostics":[{"code":"E0599","file":spans[0]["file_name"],"line":6,"method":"set_node_geometry_at","message":m["message"]}],
        "stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def native_host(raw,err,rc,mode):
    need(rc==0,"actual native host failed")
    text=raw.decode();ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(ns))],"exact native pass count")
    for n in ns:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native test")
    marks=sorted(re.findall(r"^R75_GEOMETRY_AT[^\n]+$",text,re.M))
    need(marks==sorted([CONTROL]+([] if mode=="red" else list(DESIRED))) and not re.search(r"^error",err.decode(),re.M),"exact native controls/desired markers")
    return {"classification":"old_healthy_control" if mode=="red" else STATUS["green"],"rc":rc,"passed":len(ns),"namedTests":list(ns),
            "markers":marks,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def self_test():
    def tap(mode):
        rows=cases(mode);out=["TAP version 13"]
        for i,(entry,title,_,positive) in enumerate(TITLES):
            good=mode=="green" or positive
            out.extend([MARKER+json.dumps(rows[i],separators=(",",":")),("ok" if good else "not ok")+f" {i+1} - {entry}: R75 {title}"])
            if not good:out.extend(["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."])
        passed=3 if mode=="red" else 9
        out.extend(["1..9","# tests 9","# suites 0",f"# pass {passed}",f"# fail {9-passed}","# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"])
        return ("\n".join(out)+"\n").encode()
    old,new=tap("red"),tap("green")
    prior=node(old,1,"red");node(new,0,"green",prior)
    ts=("r75-geometry-at.types.ts(4,29): error TS2339: Property 'setGeometryAt' does not exist on type 'Scene'.\n"
        "r75-geometry-at.types.ts(5,30): error TS2339: Property 'setGeometryAt' does not exist on type 'Scene'.\n").encode()
    types(ts,2,"red");types(b"",0,"green")
    compiler={"reason":"compiler-message","message":{"level":"error","code":{"code":"E0599"},"message":"no method named `set_node_geometry_at` found for mutable reference `&mut TriaEngine` in the current scope",
        "spans":[{"file_name":"src/graph/r75_geometry_at_tests.rs","is_primary":True,"line_start":6,"line_end":6}]}}
    cr=(json.dumps(compiler)+"\n"+json.dumps({"reason":"build-finished","success":False})+"\n").encode()
    ce=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n"
    native_compile(cr,ce,101)
    def host(mode):
        ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        return ("\n".join([f"test graph::fixture::{n} ... ok" for n in ns]+[CONTROL]+([] if mode=="red" else list(DESIRED))+[f"test result: ok. {len(ns)} passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s"])+"\n").encode()
    h0,h1=host("red"),host("green");native_host(h0,b"",0,"red");native_host(h1,b"",0,"green")
    probes=[lambda:node(old,0,"red"),lambda:node(old.replace(SENTINEL.encode(),b"wrong"),1,"red"),
        lambda:node(old.replace(b"existingWholeReset",b"wrong"),1,"red"),lambda:node(old.replace(b"# pass 3",b"# pass 2"),1,"red"),
        lambda:node(old.replace(SINGLE["before"].encode(),b"x"*64),1,"red"),lambda:node(new,0,"green"),lambda:node(new,0,"green",{**prior,"positive":2}),
        lambda:node(new.replace(b'"invalidNative":7',b'"invalidNative":8'),0,"green",prior),
        lambda:node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),lambda:types(ts.replace(b"TS2339",b"TS2345"),2,"red"),
        lambda:types(ts+ts,2,"red"),lambda:types(b"warning",0,"green"),lambda:native_compile(cr.replace(b"E0599",b"E0609"),ce,101),
        lambda:native_compile(cr.replace(b'"line_start": 6',b'"line_start": 7'),ce,101),
        lambda:native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),
        lambda:native_host(h1.replace(b"single_binding=true",b"single_binding=false"),b"",0,"green")]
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
