#!/usr/bin/env python3
"""Fail-closed R78 raw-point pixel old/corrected source, installed and native evidence."""
import argparse, hashlib, json, re
from pathlib import Path

MARKER="# R78_RAW_POINT_PIXEL "
SENTINEL="R78_RAW_POINT_PIXEL_REQUIRED"
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
TITLES=tuple((entry,title,case,positive) for entry in ("CPU","GPU-capable CPU") for title,case,positive in (
    ("existing raw raster ray triangle and styled controls","control",True),
    ("exact raw pixel source identity clipping and resize","identity",False),
    ("retained draw ties masks and legacy geometric exclusions","ordering",False),
    ("strict integer coordinates owned packet and disposal denials","denials",False)))
NATIVE_NAMES=("r78_raw_point_pixel_native_existing_reference","r78_raw_point_pixel_native_identity_and_resize","r78_raw_point_pixel_native_order_masks_pose_and_legacy","r78_raw_point_pixel_native_invalid_viewport_and_outside")
CONTROL="R78_RAW_POINT_PIXEL_NATIVE old_reference=true analytic_full_rgba=true repeated_index=true tie_draw=true clip_edges=true near_far=true resize=true layer_masks=true legacy_triangle_styled_ray=true morph_skin_pose=true no_render_query=true"
DESIRED=(
    "R78_RAW_POINT_PIXEL_NATIVE exact_packet=true source_occurrence=true finite_depth=true clipped_misses=true resize=true both_projections=true complete_rgba=true no_render=true glb_unchanged=true",
    "R78_RAW_POINT_PIXEL_NATIVE stable_tie=true repeated_source=true hidden=true layer_masks=true occlusion_independent=true legacy_queries=true posed_point=true rgba_retained=true no_render=true",
    "R78_RAW_POINT_PIXEL_NATIVE invalid_viewports=3 outside_valid=true invalid_before_outside=true atomic=true restored=true complete_rgba=true")
GOLD={
    "rgba":{"bytes":27648,"sha256":"5198ea144ced0c27f211a10d6442da44c2909a8345a4d1d18f8f710e8b02e601","redPixels":3},
    "resized":{"bytes":36864,"sha256":"f26c05854407eb3fd8c64189702b15fb5b06c65fdf59fe3ee002538766bd6c4e","redPixels":3},
    "mask":{"bytes":27648,"sha256":"72e0a4afd9e72bb8f66de8149da181bca3f27a9ce51d2f4d20a44feaf03a1e8f","greenPixels":1},
    "center":[255,0,0,255],"mixedCenter":[0,255,0,255],"storedIndices":[1,2,2,0,3,4,5,6]}
sha=lambda b:hashlib.sha256(b).hexdigest()
def need(condition,message):
    if not condition:raise ValueError(message)
def unique(xs):
    out={}
    for k,v in xs:
        need(k not in out,"duplicate key "+k)
        out[k]=v
    return out
def exact(a,b):return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))
def literal(w,coords,color):
    b=bytearray(bytes([0,0,0,255])*(w*72))
    for x,y in coords:b[(y*w+x)*4:(y*w+x)*4+4]=bytes(color)
    return bytes(b)
def gold_check():
    for w,key in ((96,"rgba"),(128,"resized")):
        b=literal(w,[(0,0),(w//2,36),(3*w//4,48)],[255,0,0,255])
        need(GOLD[key]=={"bytes":len(b),"sha256":sha(b),"redPixels":3},"independent literal sparse RGBA")
    b=literal(96,[(48,36)],[0,255,0,255]);need(GOLD["mask"]=={"bytes":len(b),"sha256":sha(b),"greenPixels":1},"independent mask RGBA")
def cases(mode):
    gold_check()
    rows=[]
    for entry,_,case,positive in TITLES:
        common={"entry":entry,"case":case,"gold":GOLD}
        if positive:row={**common,"analyticFullRgba":True,"legacyRayTriangleStyled":True,"layerMask":True,"noRenderQuery":True}
        elif mode=="red":row={**common,"case":case+"-absent","types":["undefined"]*2,"unchanged":True,"errorClass":"TypeError"}
        elif case=="identity":row={**common,"sourceOccurrence":True,"ownPointPosition":True,"depthAndUv":True,"clipEdges":True,"nearFar":True,"resize":True,"bothProjections":True,"owned":True,"completeRgba":True,"noRenderQuery":True}
        elif case=="ordering":row={**common,"stableTie":True,"repeatedSource":True,"hidden":True,"activeMask":True,"legacyTriangleStyledRay":True,"occlusionIndependent":True,"liveTransform":True,"completeRgba":True,"noRenderQuery":True}
        elif case=="denials":row={**common,"malformedCoords":11,"malformedPackets":14,"invalidJsRawCalls":0,"poisonCoercions":0,"disposedRawCalls":0,"rawPacket":True,"outsideU32":True,"atomic":True,"completeRgba":True}
        else:raise ValueError("unknown case")
        rows.append(row)
    return rows
def node(raw,rc,mode,prior=None):
    text=raw.decode();lines=text.splitlines();passed=2 if mode=="red" else 8
    need(rc==(1 if mode=="red" else 0) and lines and lines[0]=="TAP version 13" and lines.count("1..8")==1,"actual TAP8 exit")
    for k,n in (("tests",8),("suites",0),("pass",passed),("fail",8-passed),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"exact TAP "+k)
    want=[("ok" if mode=="green" or positive else "not ok",str(i+1),entry+": R78 "+title) for i,(entry,title,_,positive) in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"exact ordered outcomes")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    need(len(blocks)==8-passed,"exact failure blocks")
    for block in blocks:
        ls=block.splitlines()
        need(ls.count("  failureType: 'testCodeFailure'")==1 and ls.count("  code: 'ERR_ASSERTION'")==1 and ls.count("  name: 'AssertionError'")==1 and [x for x in ls if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"unrelated setup/runtime failure")
    rows=[json.loads(x[len(MARKER):],object_pairs_hook=unique) for x in lines if x.startswith(MARKER)]
    need(len(rows)==8 and exact(rows,cases(mode)),"exact all8 source/installed raw cohort and analytic RGBA")
    controls=[rows[i] for i in (0,4)]
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and prior["tests"]==8 and prior["positive"]==2 and prior["guardedRed"]==6 and exact(controls,prior["controls"]) and exact(prior["witnesses"],cases("red")),"actual admitted old exact controls required")
    return {"classification":STATUS[mode],"rc":rc,"tests":8,"positive":passed,"guardedRed":8-passed,"controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
TS_EXPECTED=[(5,22),(6,24)]
def types(raw,rc,mode):
    if mode=="green":
        need(rc==0 and raw==b"","strict source/packed TSC failed")
        rows=[]
    else:
        need(rc==2,"ordinary pinned TSC diagnostics")
        pat=re.compile(r"(?:.*[/\\])?r78-raw-point-pixel\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'pickRawPointPixel' does not exist on type 'TriaEngine'\.")
        matches=[pat.fullmatch(l) for l in raw.decode().splitlines()]
        need(len(matches)==2 and all(matches),"only exact missing public method on both entry types")
        found=[(int(m.group(1)),int(m.group(2))) for m in matches]
        need(found==TS_EXPECTED,"exact old strict fixture spans")
        rows=[{"line":l,"column":c,"method":"pickRawPointPixel","code":"TS2339"} for l,c in found]
    return {"classification":STATUS[mode],"rc":rc,"diagnostics":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
def native_compile(raw,err,rc):
    need(rc==101,"ordinary missing raw API compile denial")
    rows=[json.loads(x,object_pairs_hook=unique) for x in raw.decode().splitlines()]
    need(rows and rows[-1]=={"reason":"build-finished","success":False},"actual Cargo terminal failure")
    errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    coded=[m for m in errors if m.get("code") is not None]
    extra=[m for m in errors if m.get("code") is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599","sole exact missing raw method")
    need(not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 1 previous error","unrelated native compile error")
    m=coded[0];spans=[s for s in m["spans"] if s["is_primary"]]
    need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/graph/r78_raw_point_pixel_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"]==6 and re.search(r"no method named `pick_raw_point_pixel`",m["message"]) and "TriaEngine" in m["message"],"exact frozen native missing selector span")
    e=err.decode();need("could not compile `tria-wasm`" in e and not re.search(r"^error(?!: could not compile)",e,re.M),"ordinary old compiler error only")
    return {"classification":STATUS["red"],"rc":rc,"diagnostics":[{"code":"E0599","file":spans[0]["file_name"],"line":6,"method":"pick_raw_point_pixel","message":m["message"]}],"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def native_host(raw,err,rc,mode):
    need(rc==0,"actual native host failed")
    text=raw.decode();ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(ns))],"exact native test pass count")
    for n in ns:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native test")
    marks=sorted(re.findall(r"^R78_RAW_POINT_PIXEL_NATIVE[^\n]+$",text,re.M))
    need(marks==sorted([CONTROL]+([] if mode=="red" else list(DESIRED))) and not re.search(r"^error",err.decode(),re.M),"exact all native desired and old control markers")
    return {"classification":"old_healthy_control" if mode=="red" else STATUS["green"],"rc":rc,"passed":len(ns),"namedTests":list(ns),"markers":marks,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def self_test():
    def tap(mode):
        out=["TAP version 13"];rs=cases(mode)
        for i,(entry,title,_,positive) in enumerate(TITLES):
            good=mode=="green" or positive
            out.extend([MARKER+json.dumps(rs[i],separators=(",",":")),("ok" if good else "not ok")+f" {i+1} - {entry}: R78 {title}"])
            if not good:out.extend(["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."])
        n=2 if mode=="red" else 8
        out.extend(["1..8","# tests 8","# suites 0",f"# pass {n}",f"# fail {8-n}","# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"])
        return ("\n".join(out)+"\n").encode()
    old,new=tap("red"),tap("green");prior=node(old,1,"red");node(new,0,"green",prior)
    ts="".join(f"r78-raw-point-pixel.types.ts({l},{c}): error TS2339: Property 'pickRawPointPixel' does not exist on type 'TriaEngine'.\n" for l,c in TS_EXPECTED).encode()
    types(ts,2,"red");types(b"",0,"green")
    msg={"reason":"compiler-message","message":{"code":{"code":"E0599"},"level":"error","message":"no method named `pick_raw_point_pixel` found for reference TriaEngine in the current scope","spans":[{"file_name":"src/graph/r78_raw_point_pixel_tests.rs","is_primary":True,"line_start":6,"line_end":6}]}}
    cr=("".join(json.dumps(x)+"\n" for x in [msg,{"reason":"build-finished","success":False}])).encode();ce=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n"
    native_compile(cr,ce,101)
    def host(mode):
        ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        return ("\n".join([f"test graph::fixture::{n} ... ok" for n in ns]+[CONTROL]+([] if mode=="red" else list(DESIRED))+[f"test result: ok. {len(ns)} passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s"])+"\n").encode()
    h0,h1=host("red"),host("green");native_host(h0,b"",0,"red");native_host(h1,b"",0,"green")
    probes=[lambda:node(old,0,"red"),lambda:node(old.replace(SENTINEL.encode(),b"wrong"),1,"red"),lambda:node(old.replace(b"analyticFullRgba",b"wrong"),1,"red"),lambda:node(old.replace(b"# pass 2",b"# pass 1"),1,"red"),
        lambda:node(old.replace(GOLD["rgba"]["sha256"].encode(),b"x"*64),1,"red"),lambda:node(new,0,"green"),lambda:node(new,0,"green",{**prior,"positive":1}),lambda:node(new.replace(b'"malformedPackets":14',b'"malformedPackets":15'),0,"green",prior),
        lambda:node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),lambda:types(ts.replace(b"TS2339",b"TS2345"),2,"red"),lambda:types(ts+ts,2,"red"),lambda:types(b"warning",0,"green"),lambda:native_compile(cr.replace(b"E0599",b"E0609"),ce,101),lambda:native_compile(cr.replace(b'"line_start": 6',b'"line_start": 7'),ce,101),lambda:native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),lambda:native_host(h1.replace(b"posed_point=true",b"posed_point=false"),b"",0,"green")]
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
    need(not a.receipt.exists(),"new actual receipt only")
    a.receipt.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")
    print(d["classification"])
if __name__=="__main__":main()
