#!/usr/bin/env python3
"""Fail-closed R77 fixed-eye orthographic bounds old/corrected source and installed proof."""
import argparse,hashlib,json,re
from pathlib import Path

MARKER="# R77_ORTHO_BOUNDS "
SENTINEL="R77_ORTHO_BOUNDS_REQUIRED"
TITLES=tuple((entry,title,case,positive) for entry in ("CPU","GPU-capable CPU") for title,case,positive in (
 ("existing symmetric and shifted-eye full reference","control",True),
 ("fixed-eye asymmetry exact snapshot ray pick and resize","active",False),
 ("strict admission atomic denials and read-once disposal","denials",False),
 ("perspective splat projection boundary remains atomic","splat",False)))
NATIVE_NAMES=("r77_ortho_bounds_native_old_symmetric_shift_and_direct_reference","r77_ortho_bounds_native_active_fixed_eye_and_resize","r77_ortho_bounds_native_denials_are_atomic","r77_ortho_bounds_native_projected_splat_boundary")
CONTROL="R77_ORTHO_BOUNDS_NATIVE direct_asymmetric=true analytic_full_rgba=true symmetric_counts=144,36,72 shifted_counts=144,144,0 resized_counts=192,192,0 old_shift_pose_distinct=true parallel_rays=true legacy_glb=true perspective_restored=true"
DESIRED=(
 "R77_ORTHO_BOUNDS_NATIVE fixed_eye=true full_rgba=true parallel_rays=true project_pick=true resize_fixed=true owned=true legacy_packet=true camera_false_exact=true camera_true_denied=true symmetric_restored=true perspective_restored=true no_render=true",
 "R77_ORTHO_BOUNDS_NATIVE invalid_native=13 atomic=true orbit_active_denied=true fit_denied=true json_denied=true invalid_import_retained=true camera_true_denied=true scene_restore=true",
 "R77_ORTHO_BOUNDS_NATIVE projected_adoption_denied=true empty_control=true loaded_projection_denied=true atomic=true perspective_restored=true",
)
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
# Pure independently authored pixel-center reference. Local old source against
# exact accepted R76 WASM matched these; pinned hosted source/installed remains mandatory.
GOLD={"symmetric":{"bytes":27648,"sha256":"03511637ea2499c5b563d4d8f81dad54eb717247cae627524f41e99477ac656e","counts":[144,36,72]},
      "asymmetric":{"bytes":27648,"sha256":"fbc127d1205c3e25a46e2de0a97444df03308ca8f974da06c0112a11c7ba0f98","counts":[144,144,0]},
      "resized":{"bytes":36864,"sha256":"7c152b36802eae14e883ecb382e55e83ae30cc309952fcb02438ec1e87b55798","counts":[192,192,0]}}
def need(ok,msg):
    if not ok:raise ValueError(msg)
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
        if positive:row={**common,"oldSymmetric":True,"shiftedPoseDistinct":True,"analyticFullRgba":True,"legacyGlb":True,"perspectiveRestored":True}
        elif mode=="red":row={**common,"case":case+"-absent","types":["undefined"]*4,"unchanged":True,"errorClass":"TypeError"}
        elif case=="active":row={**common,"fixedEye":True,"ownedSnapshot":True,"parallelRays":True,"projectPick":True,"resizeFixed":True,"oldGetterDenied":True,"cameraFalseExact":True,"cameraTrueDenied":True,"symmetricRestored":True,"perspectiveRestored":True,"noRender":True}
        elif case=="denials":row={**common,"malformed":9,"invalidJsRawCalls":0,"invalidGeometry":6,"readOnce":12,"reentrantDisposedRawCalls":0,"disposedRawCalls":0,"atomic":True,"orbitAtomic":True,"fitDenied":True,"jsonDenied":True,"cameraTrueDenied":True,"rawPacket":True,"sceneRestore":True}
        elif case=="splat":row={**common,"projectedAdoptionDenied":True,"emptyControl":True,"loadedProjectionDenied":True,"atomic":True,"perspectiveRestored":True}
        else:raise ValueError("unknown case")
        rows.append(row)
    return rows
def node(raw,rc,mode,prior=None):
    text=raw.decode();lines=text.splitlines();passed=2 if mode=="red" else 8
    need(rc==(1 if mode=="red" else 0) and lines[0]=="TAP version 13" and lines.count("1..8")==1,"actual TAP8 exit")
    for k,n in (("tests",8),("suites",0),("pass",passed),("fail",8-passed),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"exact TAP "+k)
    want=[("ok" if mode=="green" or positive else "not ok",str(i+1),entry+": R77 "+title) for i,(entry,title,_,positive) in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"exact ordered outcomes")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    need(len(blocks)==8-passed,"exact failure blocks")
    for block in blocks:
        ls=block.splitlines()
        need(ls.count("  failureType: 'testCodeFailure'")==1 and ls.count("  code: 'ERR_ASSERTION'")==1 and
             ls.count("  name: 'AssertionError'")==1 and [x for x in ls if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"unrelated setup/runtime failure")
    rows=[json.loads(x[len(MARKER):],object_pairs_hook=unique) for x in lines if x.startswith(MARKER)]
    need(len(rows)==8 and exact(rows,cases(mode)),"exact all8 analytic and raw cohort rows")
    controls=[rows[i] for i in (0,4)]
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and prior["tests"]==8 and
             prior["positive"]==2 and prior["guardedRed"]==6 and exact(controls,prior["controls"]) and exact(prior["witnesses"],cases("red")),"actual admitted old exact controls required")
    return {"classification":STATUS[mode],"rc":rc,"tests":8,"positive":passed,"guardedRed":8-passed,"controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
TS_EXPECTED=[(6,38,"setOrthographicBounds"),(7,34,"getOrthographicBounds"),(8,42,"setOrthographicBounds"),(9,36,"getOrthographicBounds")]
def types(raw,rc,mode):
    if mode=="green":
        need(rc==0 and raw==b"","strict source/packed TSC failed");rows=[]
    else:
        need(rc in (1,2),"ordinary TSC diagnostics")
        pat=re.compile(r"(?:.*[/\\])?r77-orthographic-bounds\.types\.ts\((\d+),(\d+)\): error TS2339: Property '(setOrthographicBounds|getOrthographicBounds)' does not exist on type 'Camera'\.")
        matches=[pat.fullmatch(l) for l in raw.decode().splitlines()]
        need(len(matches)==4 and all(matches),"only exact missing public pair diagnostics")
        found=[(int(m.group(1)),int(m.group(2)),m.group(3)) for m in matches]
        need(found==TS_EXPECTED,"exact old TS fixture positions")
        rows=[{"line":l,"column":c,"method":m,"code":"TS2339"} for l,c,m in found]
    return {"classification":STATUS[mode],"rc":rc,"diagnostics":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
NATIVE_EXPECTED={(8,"set_orthographic_camera_bounds"),(11,"orthographic_camera_bounds_values")}
def native_compile(raw,err,rc):
    need(rc==101,"ordinary missing raw API compile denial")
    rows=[json.loads(x,object_pairs_hook=unique) for x in raw.decode().splitlines()]
    need(rows and rows[-1]=={"reason":"build-finished","success":False},"actual Cargo terminal error")
    errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    coded=[m for m in errors if m.get("code") is not None]
    need(len(coded)==2 and all(m["code"]["code"]=="E0599" for m in coded),"exact two missing raw method diagnostics")
    extra=[m for m in errors if m.get("code") is None]
    need(not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 2 previous errors","unrelated compiler error")
    found=set();diags=[]
    for m in coded:
        spans=[s for s in m["spans"] if s["is_primary"]]
        method=re.search(r"no method named `(set_orthographic_camera_bounds|orthographic_camera_bounds_values)`",m["message"])
        need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/controls/r77_ortho_bounds_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"] and method and "TriaEngine" in m["message"],"exact missing raw API/spans")
        line=spans[0]["line_start"];found.add((line,method.group(1)))
        diags.append({"code":"E0599","file":spans[0]["file_name"],"line":line,"method":method.group(1),"message":m["message"]})
    need(found==NATIVE_EXPECTED,"exact two raw selectors, no duplicates or unrelated compile error")
    need("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"ordinary cargo error only")
    return {"classification":STATUS["red"],"rc":rc,"diagnostics":sorted(diags,key=lambda x:x["line"]),"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def native_host(raw,err,rc,mode):
    need(rc==0,"actual native host failed")
    text=raw.decode();ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(ns))],"exact named native pass count")
    for n in ns:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native test")
    marks=sorted(re.findall(r"^R77_ORTHO_BOUNDS_NATIVE[^\n]+$",text,re.M))
    need(marks==sorted([CONTROL]+([] if mode=="red" else list(DESIRED))) and not re.search(r"^error",err.decode(),re.M),"exact native controls/desired markers")
    return {"classification":"old_healthy_control" if mode=="red" else STATUS["green"],"rc":rc,"passed":len(ns),"namedTests":list(ns),"markers":marks,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def self_test():
    def tap(mode):
        out=["TAP version 13"];rs=cases(mode)
        for i,(entry,title,_,positive) in enumerate(TITLES):
            good=mode=="green" or positive
            out.extend([MARKER+json.dumps(rs[i],separators=(",",":")),("ok" if good else "not ok")+f" {i+1} - {entry}: R77 {title}"])
            if not good:out.extend(["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."])
        n=2 if mode=="red" else 8
        out.extend(["1..8","# tests 8","# suites 0",f"# pass {n}",f"# fail {8-n}","# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"])
        return ("\n".join(out)+"\n").encode()
    old,new=tap("red"),tap("green");prior=node(old,1,"red");node(new,0,"green",prior)
    ts="".join(f"r77-orthographic-bounds.types.ts({l},{c}): error TS2339: Property '{m}' does not exist on type 'Camera'.\n" for l,c,m in TS_EXPECTED).encode()
    types(ts,2,"red");types(b"",0,"green")
    messages=[{"reason":"compiler-message","message":{"code":{"code":"E0599"},"level":"error","message":f"no method named `{m}` found for reference TriaEngine in the current scope","spans":[{"file_name":"src/controls/r77_ortho_bounds_tests.rs","is_primary":True,"line_start":l,"line_end":l}]}} for l,m in sorted(NATIVE_EXPECTED)]
    cr="".join(json.dumps(x)+"\n" for x in [*messages,{"reason":"build-finished","success":False}]).encode();ce=b"error: could not compile `tria-wasm` (lib test) due to 2 previous errors\n";native_compile(cr,ce,101)
    def host(mode):
        ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        return ("\n".join([f"test controls::fixture::{n} ... ok" for n in ns]+[CONTROL]+([] if mode=="red" else list(DESIRED))+[f"test result: ok. {len(ns)} passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s"])+"\n").encode()
    h0,h1=host("red"),host("green");native_host(h0,b"",0,"red");native_host(h1,b"",0,"green")
    probes=[lambda:node(old,0,"red"),lambda:node(old.replace(SENTINEL.encode(),b"wrong"),1,"red"),lambda:node(old.replace(b"shiftedPoseDistinct",b"wrong"),1,"red"),lambda:node(old.replace(b"# pass 2",b"# pass 1"),1,"red"),
        lambda:node(old.replace(GOLD["symmetric"]["sha256"].encode(),b"x"*64),1,"red"),lambda:node(new,0,"green"),lambda:node(new,0,"green",{**prior,"positive":1}),lambda:node(new.replace(b'"malformed":9',b'"malformed":10'),0,"green",prior),
        lambda:node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),lambda:types(ts.replace(b"TS2339",b"TS2345"),2,"red"),lambda:types(ts+ts,2,"red"),lambda:types(b"warning",0,"green"),lambda:native_compile(cr.replace(b"E0599",b"E0609"),ce,101),lambda:native_compile(cr.replace(b'"line_start": 8',b'"line_start": 9'),ce,101),lambda:native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),lambda:native_host(h1.replace(b"fixed_eye=true",b"fixed_eye=false"),b"",0,"green")]
    for f in probes:
        try:f()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError("invalid synthetic guard accepted")
    print(f"SYNTHETIC ONLY: 7 positive / {len(probes)} negative parser controls")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true");p.add_argument("--kind",choices=("node","types","native-compile","native-host"));p.add_argument("--mode",choices=tuple(STATUS));p.add_argument("--log",type=Path);p.add_argument("--stderr",type=Path);p.add_argument("--exit",dest="exit_path",type=Path);p.add_argument("--receipt",type=Path);p.add_argument("--prior",type=Path)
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
