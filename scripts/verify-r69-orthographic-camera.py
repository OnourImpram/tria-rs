#!/usr/bin/env python3
"""R69 orthographic camera prospective exact old/green oracle; synthetic tests are parser-only."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ENTRIES=("CPU","GPU-capable CPU")
MARKER="# R69_ORTHOGRAPHIC "
SENTINEL="R69_ORTHOGRAPHIC_REQUIRED"
TITLES=("existing perspective and independently baked orthographic frame",
        "active orthographic snapshot ray pick resize and perspective restore",
        "invalid projection and unsupported operations preserve active state")
NATIVE_NAMES=("r69_orthographic_legacy_and_native_reference",
              "r69_orthographic_active_snapshot_and_switch_back",
              "r69_orthographic_denials_and_legacy_restore_atomic")
CONTROL="R69_RAW_ORTHOGRAPHIC_CONTROL perspective_retained=true native_orthographic=true analytic_full_rgba=true equal_pixels=144,144 resized_pixels=180,180 parallel_rays=true legacy_divergent=true symmetric_glb=true"
DESIRED=(
 "R69_RAW_ORTHOGRAPHIC active_snapshot=true exact_full_rgba=true parallel_rays=true project_pick=true behind_rejected=true unchanged_ids=true resize_fixed_bounds=true symmetric_glb=true perspective_restored=true",
 "R69_RAW_ORTHOGRAPHIC invalid_native=8 invalid_atomic=true orbit_rejected_atomic=true fit_rejected=true json_export_rejected=true malformed_import_retained=true invalid_perspective_retained=true valid_json_restores_perspective=true",
)
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}

def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def unique(rows):
    d={}
    for k,v in rows:
        need(k not in d,"duplicate JSON key "+k);d[k]=v
    return d
def exact(a,b):return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))
def digest(x):return type(x) is str and re.fullmatch(r"[0-9a-f]{64}",x) is not None

def literal(w,h):
    # Exact rational pixel-center checks, independent of floating camera code.
    b=bytearray()
    for y in range(h):
        for x in range(w):
            # x_world=(2x+1-w)*2/w, y_world=(h-2y-1)*3/(2h).
            a=(2*x+1-w)*8
            vert=abs((h-2*y-1)*6)<h
            if vert and abs(a+3*w)<w:p=(255,0,0,255)
            elif vert and abs(a-3*w)<w:p=(0,0,255,255)
            else:p=(0,0,0,255)
            b.extend(p)
    return bytes(b)

def expected_frame(w,h):
    b=literal(w,h)
    counts=[sum(1 for i in range(0,len(b),4) if b[i:i+4]==c) for c in (bytes([255,0,0,255]),bytes([0,0,255,255]))]
    probes=[[5*w//16,h//2],[11*w//16,h//2]]
    return {"sha256":sha(b),"counts":counts,"probes":probes}
def gold(x):
    need(type(x) is dict and set(x)=={"perspective","orthographic","resized"},"gold keys")
    p=x["perspective"]
    need(type(p) is dict and set(p)=={"sha256","counts"} and digest(p["sha256"]),"actual perspective gold")
    c=p["counts"]
    need(type(c) is list and len(c)==2 and all(type(n) is int for n in c) and 0<c[1]<c[0]<96*72,"distinct perspective near/far footprints")
    need(exact(x["orthographic"],expected_frame(96,72)) and exact(x["resized"],expected_frame(120,72)),"literal full raster and probes")
    need(len({p["sha256"],x["orthographic"]["sha256"],x["resized"]["sha256"]})==3,"nonvacuous different views")
def cases(entry,g,mode):
    common={"entry":entry,"gold":g}
    c={**common,"case":"control","perspectiveShape":True,"divergentRays":True,"bakedFullRgba":True,"legacyOrbit":True,"perspectiveGlb":True}
    if mode=="red":
        return [c,*[{**common,"case":k+"-absent","types":["undefined"]*4,"unchanged":True,"errorClass":"TypeError"} for k in ("active","denials")]]
    return [c,
        {**common,"case":"active","ownedSnapshot":True,"parallelRays":True,"projectionPick":True,"behindRejected":True,
         "stableIds":True,"resizeFixedBounds":True,"symmetricGlb":True,"fullRgbaExact":True,"perspectiveRestored":True},
        {**common,"case":"denials","invalidOptions":11,"atomic":True,"readOnce":True,"reentrantDisposedRawCalls":0,
         "disposedRawCalls":0,"unrelatedOwnerHealthy":True,"orbitAtomic":True,"fitRejected":True,
         "jsonExportRejected":True,"malformedImportRetained":True,"validJsonRestored":True,"rawPacket":True}]
def node(raw,rc,mode,prior=None):
    text=raw.decode();lines=text.splitlines()
    passed=2 if mode=="red" else 6
    need(rc==(1 if mode=="red" else 0) and lines[0]=="TAP version 13" and lines.count("1..6")==1,"actual TAP6 exit")
    for k,n in (("tests",6),("suites",0),("pass",passed),("fail",6-passed),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"exact TAP "+k)
    want=[("ok" if mode=="green" or i==0 else "not ok",str(3*j+i+1),e+": R69 "+t)
          for j,e in enumerate(ENTRIES) for i,t in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"exact ordered outcomes")
    failures=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    need(len(failures)==6-passed,"exact failure block count")
    for block in failures:
        rows=block.splitlines()
        need(rows.count("  failureType: 'testCodeFailure'")==1 and rows.count("  code: 'ERR_ASSERTION'")==1 and
             rows.count("  name: 'AssertionError'")==1 and [x for x in rows if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"unrelated setup/earlier error")
    rows=[json.loads(x[len(MARKER):],object_pairs_hook=unique) for x in lines if x.startswith(MARKER)]
    need(len(rows)==6,"one marker each")
    controls=[]
    for j,e in enumerate(ENTRIES):
        g=rows[3*j]["gold"];gold(g)
        need(exact(rows[3*j:3*j+3],cases(e,g,mode)),"exact scope marker inventory")
        controls.append(rows[3*j])
    need(exact(controls[0]["gold"],controls[1]["gold"]),"both actual CPU entries same authored references")
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and prior["tests"]==6 and prior["positive"]==2 and prior["guardedRed"]==4,"admitted actual old prior required")
        need(exact(controls,prior["controls"]),"old actual reference changed")
        need(exact(cases(ENTRIES[0],rows[0]["gold"],"red")+cases(ENTRIES[1],rows[3]["gold"],"red"),prior["witnesses"]),"old guard reference changed")
    return {"classification":STATUS[mode],"rc":rc,"tests":6,"positive":passed,"guardedRed":6-passed,"controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}

def types(raw,rc,mode):
    text=raw.decode()
    expected=[(6,38,"setOrthographic"),(7,34,"getOrthographic"),(8,42,"setOrthographic"),(9,36,"getOrthographic")]
    if mode=="green":
        need(rc==0 and raw==b"","strict declarations failed")
        rows=[]
    else:
        need(rc in (1,2),"ordinary TS error exit")
        pattern=re.compile(r"(?:.*[/\\])?r69-orthographic-camera\.types\.ts\((\d+),(\d+)\): error TS2339: Property '(setOrthographic|getOrthographic)' does not exist on type 'Camera'\.")
        matches=[pattern.fullmatch(line) for line in text.splitlines()]
        need(len(matches)==4 and all(matches),"only four exact missing-method diagnostics")
        found=[(int(m.group(1)),int(m.group(2)),m.group(3)) for m in matches]
        need(found==expected,"exact positive usage positions")
        rows=[{"line":l,"column":c,"method":n,"code":"TS2339"} for l,c,n in found]
    return {"classification":STATUS[mode],"rc":rc,"diagnostics":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}

def native_compile(raw,err,rc):
    need(rc==101,"ordinary compiler denial")
    rows=[json.loads(x,object_pairs_hook=unique) for x in raw.decode().splitlines()]
    need(rows and rows[-1]=={"reason":"build-finished","success":False},"actual terminal compile denial")
    errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    coded=[m for m in errors if m.get("code") is not None]
    need(len(coded)==2 and all(m["code"]["code"]=="E0599" for m in coded),"two exact missing-method errors")
    extra=[m for m in errors if m.get("code") is None]
    need(not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 2 previous errors","unrelated native error")
    actual=[]
    for m in coded:
        spans=[s for s in m["spans"] if s["is_primary"]]
        need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/controls/r69_orthographic_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"],"exact target fixture")
        method=re.search(r"no method named `(set_orthographic_camera|orthographic_camera_values)`",m["message"])
        need(method and "TriaEngine" in m["message"],"missing raw API")
        actual.append({"code":"E0599","file":spans[0]["file_name"],"line":spans[0]["line_start"],"method":method.group(1),"message":m["message"]})
    need([(m["line"],m["method"]) for m in actual]==[(7,"set_orthographic_camera"),(10,"orthographic_camera_values")],"exact diagnostic spans")
    e=err.decode();need("could not compile `tria-wasm`" in e and not re.search(r"^error(?!: could not compile)",e,re.M),"ordinary Cargo error")
    return {"classification":STATUS["red"],"rc":rc,"diagnostics":actual,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}

def native_host(raw,err,rc,mode):
    need(rc==0,"actual host runtime failed")
    text=raw.decode()
    names=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(names))],"exact native host count")
    for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact native named test")
    marks=sorted(re.findall(r"^R69_RAW_ORTHOGRAPHIC[^\n]+$",text,re.M))
    need(marks==sorted([CONTROL]+([] if mode=="red" else list(DESIRED))),"exact native markers")
    need(not re.search(r"^error",err.decode(),re.M),"native unrelated error")
    return {"classification":"old_healthy_control" if mode=="red" else STATUS["green"],"rc":rc,
            "passed":len(names),"namedTests":list(names),"markers":marks,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}

def self_test():
    g={"perspective":{"sha256":"a"*64,"counts":[100,64]},"orthographic":expected_frame(96,72),"resized":expected_frame(120,72)}
    need(g["orthographic"]["counts"]==[144,144] and g["resized"]["counts"]==[180,180],"literal pixel counts")
    def tap(mode):
        rows=cases(ENTRIES[0],g,mode)+cases(ENTRIES[1],g,mode);out=["TAP version 13"]
        for j,e in enumerate(ENTRIES):
            for i,t in enumerate(TITLES):
                red=mode=="red" and i>0;k=3*j+i
                out += [MARKER+json.dumps(rows[k],separators=(",",":")),("not ok" if red else "ok")+f" {k+1} - {e}: R69 {t}","  ---","  duration_ms: 1"]
                if red:out += ["  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'"]
                out.append("  ...")
        passed=2 if mode=="red" else 6
        out+=["1..6","# tests 6","# suites 0","# pass "+str(passed),"# fail "+str(6-passed),"# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"]
        return ("\n".join(out)+"\n").encode()
    old,new=tap("red"),tap("green");prior=node(old,1,"red")
    need(node(new,0,"green",prior)["positive"]==6,"synthetic node")
    ts=("\n".join(f"r69-orthographic-camera.types.ts({l},{c}): error TS2339: Property '{n}' does not exist on type 'Camera'." for l,c,n in [(6,38,"setOrthographic"),(7,34,"getOrthographic"),(8,42,"setOrthographic"),(9,36,"getOrthographic")])+"\n").encode()
    need(len(types(ts,2,"red")["diagnostics"])==4 and types(b"",0,"green")["diagnostics"]==[],"synthetic types")
    msgs=[]
    for l,n in [(7,"set_orthographic_camera"),(10,"orthographic_camera_values")]:
        msgs.append({"reason":"compiler-message","message":{"level":"error","code":{"code":"E0599"},"message":f"no method named `{n}` found for reference to TriaEngine","spans":[{"file_name":"src/controls/r69_orthographic_tests.rs","is_primary":True,"line_start":l,"line_end":l}]}})
    compile_raw=("\n".join(json.dumps(x) for x in msgs+[{"reason":"build-finished","success":False}])+"\n").encode();err=b"error: could not compile `tria-wasm` (lib test) due to 2 previous errors\n"
    need(len(native_compile(compile_raw,err,101)["diagnostics"])==2,"synthetic compile")
    def host(mode):
        ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        return ("\n".join([CONTROL]+([] if mode=="red" else list(DESIRED))+["test controls::"+n+" ... ok" for n in ns]+[f"test result: ok. {len(ns)} passed; 0 failed; 0 ignored; 0 measured; 100 filtered out; finished in 0.01s"])+"\n").encode()
    h0,h1=host("red"),host("green")
    need(native_host(h0,b"",0,"red")["passed"]==1 and native_host(h1,b"",0,"green")["passed"]==3,"synthetic host")
    bad=[lambda:node(old,0,"red"),lambda:node(old.replace(SENTINEL.encode(),b"setup failed"),1,"red"),
         lambda:node(old.replace(b'"undefined","undefined"',b'"function","undefined"',1),1,"red"),lambda:node(new,0,"green"),
         lambda:node(new.replace(g["orthographic"]["sha256"].encode(),b"b"*64),0,"green",prior),
         lambda:node(new.replace(b'"parallelRays":true',b'"parallelRays":1'),0,"green",prior),
         lambda:node(new.replace(b'"resizeFixedBounds":true',b'"resizeFixedBounds":false'),0,"green",prior),
         lambda:node(new.replace(b'"invalidOptions":11',b'"invalidOptions":10'),0,"green",prior),
         lambda:node(new.replace(b'"reentrantDisposedRawCalls":0',b'"reentrantDisposedRawCalls":1'),0,"green",prior),
         lambda:node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),
         lambda:types(ts.replace(b"TS2339",b"TS2345"),2,"red"),lambda:types(ts+ts,2,"red"),lambda:types(b"warning",0,"green"),
         lambda:native_compile(compile_raw.replace(b"E0599",b"E0609"),err,101),
         lambda:native_compile(compile_raw.replace(b'"line_start": 7',b'"line_start": 8'),err,101),
         lambda:native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),
         lambda:native_host(h1.replace(b"parallel_rays=true",b"parallel_rays=false"),b"",0,"green")]
    for probe in bad:
        try:probe()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError("invalid synthetic guard accepted")
    print(f"SYNTHETIC ONLY: 7 positive / {len(bad)} negative parser/analytic controls")
    print(json.dumps({"orthographic":expected_frame(96,72),"resized":expected_frame(120,72)},sort_keys=True))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true");p.add_argument("--kind",choices=("node","types","native-compile","native-host"))
    p.add_argument("--mode",choices=tuple(STATUS));p.add_argument("--log",type=Path);p.add_argument("--stderr",type=Path)
    p.add_argument("--exit",dest="exit_path",type=Path);p.add_argument("--receipt",type=Path);p.add_argument("--prior",type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(all((a.kind,a.mode,a.log,a.stderr,a.exit_path,a.receipt)),"raw inputs and output receipt required")
    raw=a.log.read_bytes();err=a.stderr.read_bytes();ex=a.exit_path.read_bytes();need(re.fullmatch(rb"(?:0|1|2|101)\n",ex) is not None,"exact exit file")
    rc=int(ex);prior=json.loads(a.prior.read_bytes(),object_pairs_hook=unique) if a.prior else None
    if a.kind=="native-compile":
        need(a.mode=="red","native compile old only");d=native_compile(raw,err,rc)
    elif a.kind=="native-host":d=native_host(raw,err,rc,a.mode)
    else:
        need(not err,"unexpected separate stderr");d=node(raw,rc,a.mode,prior) if a.kind=="node" else types(raw,rc,a.mode)
    d.update(exitSha256=sha(ex),stderrBytes=len(err),stderrSha256=sha(err))
    need(not a.receipt.exists(),"refuse overwrite receipt")
    a.receipt.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(d["classification"])

if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError) as e:
        print("R69 inconclusive / rejected: "+str(e),file=sys.stderr);sys.exit(1)
