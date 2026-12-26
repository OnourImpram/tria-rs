#!/usr/bin/env python3
"""R74 strict prospective per-retained-draw triangle query oracle; parser self-tests synthetic only."""
import argparse,hashlib,json,re,sys
from pathlib import Path

ENTRIES=("CPU","GPU-capable CPU")
MARKER="# R74_DRAW_HITS "
SENTINEL="R74_DRAW_HITS_REQUIRED"
TITLES=("existing nearest triangle, styled pixel, raw and layer controls",
        "occluded ordered retained draw hits and ownership",
        "explicit budget, strict packet and reentrant disposal denials")
NATIVE_NAMES=("r74_draw_hits_native_existing_controls",
              "r74_draw_hits_native_order_identity_pose",
              "r74_draw_hits_native_denials")
CONTROL='R74_DRAW_HITS native_control=true per_draw=true same_node=true tie=true off_camera=true active_layers=true zero_distance=true morph_pose=true invalid_full_snapshot=true legacy_triangle_pixel_raw=true raw_center_styled_adjacent=true no_render_query=true'
DESIRED=('R74_DRAW_HITS native_order=true exact_packet=true same_node=true both_projections=true active_layers=true posed=true complete_rgba_retained=true scene_telemetry_unchanged=true', 'R74_DRAW_HITS native_denials=true malformed=7 retained_budget=2 inclusive_max=true invalid_full_snapshot=true no_partial_hits=true legacy_unchanged=true complete_rgba_retained=true')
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
GOLD={"bytes":27648,"centerPixel":[255,0,0,255],"styledPixel":[0,255,0,255],"maskedPixel":[255,0,0,255],
      "nearestTriangle":1,"nearestZ":2,"sourceIndices":[0,1,2,3,4,5]}
def gold(g):
    need(type(g) is dict and set(g)==set(GOLD)|{"rgba","layerRgba"},"exact old independent reference keys")
    need(exact({k:v for k,v in g.items() if k in GOLD},GOLD),"analytic legacy nearest, source order and actual probe pixels")
    need(all(type(g[n]) is str and re.fullmatch(r"[0-9a-f]{64}",g[n]) for n in ("rgba","layerRgba")) and g["rgba"]!=g["layerRgba"],
         "distinct actual complete RGBA controls")
def cases(entry,g,mode):
    c={"entry":entry,"gold":g}
    control={**c,"case":"control","legacyTrianglePixelRaw":True,"activeLayers":True,"noRenderQuery":True}
    if mode=="red":
        return [control,*[{**c,"case":kind+"-absent","types":["undefined"]*2,"unchanged":True} for kind in ("order","denials")]]
    return [control,
        {**c,"case":"order","nearestPerDraw":True,"occluded":True,"tieDrawOrder":True,
         "sourceTriangleUv":True,"offCamera":True,"zeroDistance":True,"alphaIndependent":True,
         "bothProjections":True,"activeLayers":True,"owned":True,"completeRgbaRetained":True,"noSceneFrameMutation":True},
        {**c,"case":"denials","invalidJs":12,"invalidJsRawCalls":0,"readOnce":True,"iteratorReads":0,
         "nativeDenials":3,"reentrantDisposeRawCalls":0,"malformedPacket":10,"healthyAfterDenials":True,"completeRgbaRetained":True}]
def node(raw,rc,mode,prior=None):
    text=raw.decode();lines=text.splitlines()
    passed=2 if mode=="red" else 6
    need(rc==(1 if mode=="red" else 0) and lines[0]=="TAP version 13" and lines.count("1..6")==1,"actual TAP6 exit")
    for k,n in (("tests",6),("suites",0),("pass",passed),("fail",6-passed),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"exact TAP "+k)
    want=[("ok" if mode=="green" or i==0 else "not ok",str(3*j+i+1),e+": R74 "+t)
          for j,e in enumerate(ENTRIES) for i,t in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"exact ordered outcomes")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    need(len(blocks)==6-passed,"exact failure blocks")
    for block in blocks:
        ls=block.splitlines()
        need(ls.count("  failureType: 'testCodeFailure'")==1 and ls.count("  code: 'ERR_ASSERTION'")==1 and
             ls.count("  name: 'AssertionError'")==1 and [x for x in ls if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],
             "unrelated setup/runtime error")
    rows=[json.loads(x[len(MARKER):],object_pairs_hook=unique) for x in lines if x.startswith(MARKER)]
    need(len(rows)==6,"exact six actual markers")
    controls=[]
    for j,e in enumerate(ENTRIES):
        g=rows[3*j]["gold"];gold(g)
        need(exact(rows[3*j:3*j+3],cases(e,g,mode)),"exact current/old scope markers")
        controls.append(rows[3*j])
    need(exact(controls[0]["gold"],controls[1]["gold"]),"both actual CPU module reference pixels/order exact")
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and prior["tests"]==6 and
             prior["positive"]==2 and prior["guardedRed"]==4 and exact(controls,prior["controls"]),
             "actual admitted exact old source/installed reference required")
        need(exact(cases(ENTRIES[0],rows[0]["gold"],"red")+cases(ENTRIES[1],rows[3]["gold"],"red"),prior["witnesses"]),
             "old guarded rows differ")
    return {"classification":STATUS[mode],"rc":rc,"tests":6,"positive":passed,"guardedRed":6-passed,
            "controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
def types(raw,rc,mode):
    if mode=="green":
        need(rc==0 and raw==b"","strict source/packed TSC failed");rows=[]
    else:
        need(rc in (1,2),"ordinary TSC diagnostics")
        pattern=re.compile(r"(?:.*[/\\])?r74-draw-hits\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'pickDrawHits' does not exist on type 'TriaEngine'\.")
        matches=[pattern.fullmatch(l) for l in raw.decode().splitlines()]
        need(len(matches)==2 and all(matches),"only exact missing public method diagnostics")
        found=[(int(m.group(1)),int(m.group(2))) for m in matches]
        need(found==[(6,21),(7,21)],"exact old source fixture positions")
        rows=[{"line":l,"column":c,"method":"pickDrawHits","code":"TS2339"} for l,c in found]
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
    need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/graph/r74_draw_hits_tests.rs") and
         spans[0]["line_start"]==spans[0]["line_end"]==5 and re.search(r"no method named `pick_draw_hits`",m["message"]) and "TriaEngine" in m["message"],
         "exact raw owner missing API/span")
    need("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"ordinary cargo error only")
    return {"classification":STATUS["red"],"rc":rc,"diagnostics":[{"code":"E0599","file":spans[0]["file_name"],"line":5,"method":"pick_draw_hits","message":m["message"]}],
            "stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def native_host(raw,err,rc,mode):
    need(rc==0,"actual host failed")
    text=raw.decode();ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(ns))],"exact native pass count")
    for n in ns:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native result")
    marks=sorted(re.findall(r"^R74_DRAW_HITS[^\n]+$",text,re.M))
    need(marks==sorted([CONTROL]+([] if mode=="red" else list(DESIRED))) and not re.search(r"^error",err.decode(),re.M),"exact native controls/desired markers")
    return {"classification":"old_healthy_control" if mode=="red" else STATUS["green"],"rc":rc,"passed":len(ns),
            "namedTests":list(ns),"markers":marks,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def self_test():
    g={**GOLD,"rgba":"a"*64,"layerRgba":"b"*64}
    def tap(mode):
        rows=cases(ENTRIES[0],g,mode)+cases(ENTRIES[1],g,mode);out=["TAP version 13"]
        for j,e in enumerate(ENTRIES):
            for i,t in enumerate(TITLES):
                red=mode=="red" and i>0;k=3*j+i
                out += [MARKER+json.dumps(rows[k],separators=(",",":")),("not ok" if red else "ok")+f" {k+1} - {e}: R74 {t}","  ---","  duration_ms: 1"]
                if red:out += ["  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'"]
                out.append("  ...")
        passed=2 if mode=="red" else 6
        out+=["1..6","# tests 6","# suites 0","# pass "+str(passed),"# fail "+str(6-passed),"# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"]
        return ("\n".join(out)+"\n").encode()
    old,new=tap("red"),tap("green");prior=node(old,1,"red");need(node(new,0,"green",prior)["positive"]==6,"synthetic correct node")
    ts=("".join(f"r74-draw-hits.types.ts({l},21): error TS2339: Property 'pickDrawHits' does not exist on type 'TriaEngine'.\n" for l in (6,7))).encode()
    need(len(types(ts,2,"red")["diagnostics"])==2 and types(b"",0,"green")["diagnostics"]==[],"synthetic TSC")
    errmsg={"reason":"compiler-message","message":{"level":"error","code":{"code":"E0599"},"message":"no method named `pick_draw_hits` on `TriaEngine`","spans":[{"file_name":"src/graph/r74_draw_hits_tests.rs","is_primary":True,"line_start":5,"line_end":5}]}}
    cr=("\n".join(json.dumps(x) for x in [errmsg,{"reason":"build-finished","success":False}])+"\n").encode();ce=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n"
    need(len(native_compile(cr,ce,101)["diagnostics"])==1,"synthetic compiler")
    def host(mode):
        ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        return ("\n".join([CONTROL]+([] if mode=="red" else list(DESIRED))+["test graph::"+n+" ... ok" for n in ns]+[f"test result: ok. {len(ns)} passed; 0 failed; 0 ignored; 0 measured; 100 filtered out; finished in 0.01s"])+"\n").encode()
    h0,h1=host("red"),host("green")
    need(native_host(h0,b"",0,"red")["passed"]==1 and native_host(h1,b"",0,"green")["passed"]==3,"synthetic native")
    probes=[lambda:node(old,0,"red"),lambda:node(old.replace(SENTINEL.encode(),b"unrelated"),1,"red"),
        lambda:node(old.replace(b'"undefined","undefined"',b'"function","undefined"',1),1,"red"),lambda:node(new,0,"green"),
        lambda:node(new.replace(g["rgba"].encode(),b"d"*64),0,"green",prior),
        lambda:node(new.replace(b'"tieDrawOrder":true',b'"tieDrawOrder":false'),0,"green",prior),
        lambda:node(new.replace(b'"invalidJsRawCalls":0',b'"invalidJsRawCalls":1'),0,"green",prior),
        lambda:node(new.replace(b'"zeroDistance":true',b'"zeroDistance":1'),0,"green",prior),
        lambda:node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),
        lambda:types(ts.replace(b"TS2339",b"TS2345"),2,"red"),lambda:types(ts+ts,2,"red"),lambda:types(b"warning",0,"green"),
        lambda:native_compile(cr.replace(b"E0599",b"E0609"),ce,101),lambda:native_compile(cr.replace(b'"line_start": 5',b'"line_start": 6'),ce,101),
        lambda:native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),lambda:native_host(h1.replace(b"exact_packet=true",b"exact_packet=false"),b"",0,"green")]
    for fn in probes:
        try:fn()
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
    if a.kind=="native-compile":
        need(a.mode=="red","native compile old only");d=native_compile(raw,err,rc)
    elif a.kind=="native-host":d=native_host(raw,err,rc,a.mode)
    else:
        need(not err,"unexpected separate stderr")
        d=node(raw,rc,a.mode,prior) if a.kind=="node" else types(raw,rc,a.mode)
    d.update(exitSha256=sha(ex),stderrBytes=len(err),stderrSha256=sha(err))
    need(not a.receipt.exists(),"refuse overwrite")
    a.receipt.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(d["classification"])
if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError) as e:
        print("R74 inconclusive / rejected: "+str(e),file=sys.stderr);sys.exit(1)
