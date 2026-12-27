#!/usr/bin/env python3
"""Fail-closed R81 exact screen/depth inverse old/corrected evidence guard."""
import argparse,hashlib,json,math,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
MARK="# R81_SCREEN_WORLD "
SENTINEL="R81_SCREEN_WORLD_REQUIRED"
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
TITLES=tuple((entry,title,case,positive) for entry in ("CPU","GPU-capable CPU") for title,case,positive in (
 ("retained projection rays camera transitions and complete pixels","control",True),
 ("explicit perspective depth inverse roundtrip and owned points","perspective",False),
 ("asymmetric orthographic fixed bounds and offscreen inverse","ortho",False),
 ("strict scalar raw packet and disposed-owner denials","denials",False)))
NATIVE_NAMES=("r81_screen_world_native_existing_projection_controls","r81_screen_world_native_perspective_roundtrip","r81_screen_world_native_orthographic_and_offscreen","r81_screen_world_native_denials")
CONTROL="R81_SCREEN_WORLD_NATIVE legacy_projection_rows=10 existing_rays=true both_projections=true resize=true rolled=true complete_rgba=true glb_exact=true no_render_query=true"
DESIRED=(
 "R81_SCREEN_WORLD_NATIVE perspective_rows=5 near_far_closed=true actual_roundtrip=true resize=true rolled=true owned=true complete_rgba=true no_render_query=true",
 "R81_SCREEN_WORLD_NATIVE ortho_rows=5 asymmetric=true offscreen=true resize_fixed=true perspective_restored=true glb_exact=true complete_rgba=true no_render_query=true",
 "R81_SCREEN_WORLD_NATIVE nonfinite_depth_denials=7 zero_viewports=2 finite_overflow=true represented_far_failure=true near_valid=true atomic=true complete_rgba=true")
GOLD={"initial":dict(bytes=27648,sha256="f567ef966b721e38ad56298dbf38bab39d7344a50b8429ad31a5927257f63540"),
 "wide":dict(bytes=41472,sha256="817192ad0d78da0c1b3b609739904de16be184c05c50cb93be543a44123e8304"),"rows":10}
TS_EXPECTED=[(4,33),(5,35)]
REFERENCE=[
 ("perspective-near",[96,72],[48,36,0],[0,0,7]),
 ("perspective-quarter",[96,72],[24,18,.5],[-1,.75,6.5]),
 ("perspective-far",[96,72],[48,36,1],[0,0,5]),
 ("perspective-resized",[144,72],[36,18,.5],[-1.5,.75,6.5]),
 ("perspective-rolled",[96,72],[24,18,.5],[.75,1,6.5]),
 ("symmetric-center",[96,72],[48,36,.5],[0,0,-.5]),
 ("asymmetric-center",[96,72],[48,36,.5],[1,1,-.5]),
 ("asymmetric-offscreen",[96,72],[-24,36,.5],[-2,1,-.5]),
 ("asymmetric-resized-center",[144,72],[72,36,.5],[1,1,-.5]),
 ("asymmetric-resized-offscreen",[144,72],[-36,36,.5],[-2,1,-.5])]
def need(v,m):
    if not v:raise ValueError(m)
def uniq(xs):
    d={}
    for k,v in xs:need(k not in d,"duplicate JSON "+k);d[k]=v
    return d
def gold_check():
    for name,w in (("initial",96),("wide",144)):
        b=bytearray(bytes([0,0,0,255])*(w*72));i=4*(36*w+w//2);b[i:i+4]=bytes([255,0,0,255])
        need(M(b)==GOLD[name],"independent complete one-point RGBA oracle "+name)
def cases(mode):
    gold_check();rows=[]
    for entry,_,case,positive in TITLES:
        c=dict(entry=entry,case=case,gold=GOLD)
        if positive:v=dict(legacyProjectionRows=10,existingRays=True,bothProjections=True,resize=True,rolled=True,completeRgba=True,glbExact=True,noRenderQuery=True)
        elif mode=="red":v=dict(case=case+"-absent",types=["undefined"]*2,unchanged=True,errorClass="TypeError")
        elif case=="perspective":v=dict(rows=5,nearFarClosed=True,actualRoundtrip=True,resize=True,rolled=True,owned=True,completeRgba=True,noRenderQuery=True)
        elif case=="ortho":v=dict(rows=5,asymmetric=True,offscreen=True,resizeFixed=True,perspectiveRestored=True,glbExact=True,completeRgba=True,noRenderQuery=True)
        elif case=="denials":v=dict(invalidJs=23,invalidJsRawCalls=0,coercions=0,malformedPackets=10,metadataReads=0,disposedRawCalls=0,ownedRawOffset=True,finiteOverflow=True,representedFarFailure=True,nearValid=True,atomic=True,completeRgba=True)
        else:raise ValueError("unknown case")
        c.update(v);rows.append(c)
    return rows
def node(raw,rc,mode,prior=None):
    text=raw.decode();ls=text.splitlines();count=2 if mode=="red" else 8
    need(rc==(1 if mode=="red" else 0) and ls[0]=="TAP version 13" and ls.count("1..8")==1,"exact TAP8 actual exit")
    for k,n in (("tests",8),("suites",0),("pass",count),("fail",8-count),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"exact TAP "+k)
    want=[("ok" if mode=="green" or good else "not ok",str(i+1),entry+": R81 "+title) for i,(entry,title,_,good) in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"all ordered named test results")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S);need(len(blocks)==8-count,"exact sentinel failures")
    for block in blocks:
        lines=block.splitlines()
        need(lines.count("  failureType: 'testCodeFailure'")==lines.count("  code: 'ERR_ASSERTION'")==lines.count("  name: 'AssertionError'")==1,"expected assertion class only")
        errors=[x for x in lines if x.startswith("  error:")]
        if errors==["  error: |-"]:
            # Node 24.24 local reporter includes a literal strict-equality diff.
            # Retain only this exact actual spelling, not a broad multiline match.
            i=lines.index("  error: |-");need([x.rstrip() for x in lines[i+1:i+7]]==["    "+SENTINEL,"    + actual - expected","","    + 'undefined'","    - 'function'",""],"only exact missing API assertion diff")
        else:need(errors==["  error: '"+SENTINEL+"'"],"only exact missing API assertion")
        need(lines.count("  expected: 'function'")==lines.count("  actual: 'undefined'")==lines.count("  operator: 'strictEqual'")==1,"exact expected absent method")
    rows=[json.loads(x[len(MARK):],object_pairs_hook=uniq) for x in ls if x.startswith(MARK)]
    need(rows==cases(mode),"all8 literal raw markers")
    controls=[rows[0],rows[4]]
    if mode=="green":
        need(isinstance(prior,dict) and prior["classification"]==STATUS["red"] and prior["tests"]==8 and prior["positive"]==2 and prior["guardedRed"]==6 and prior["controls"]==controls and prior["witnesses"]==cases("red"),"must retain actual admitted old control markers")
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=count,guardedRed=8-count,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    if mode=="green":need(rc==0 and raw==b"","strict successful actual");d=[]
    else:
        need(rc==2,"ordinary pinned TSC diagnostics")
        # Require one of two exact missing-property spellings, with the sole
        # possible existing inverse-direction suggestion and the exact spans.
        p=re.compile(r"(?:.*[/\\])?r81-screen-world\.types\.ts\((\d+),(\d+)\): error (TS2339|TS2551): Property 'fromScreen' does not exist on type 'Camera'\.( Did you mean 'toScreen'\?)?")
        m=[p.fullmatch(l) for l in raw.decode().splitlines()];need(len(m)==2 and all(m),"only exact missing fromScreen diagnostic")
        need([(int(x.group(1)),int(x.group(2))) for x in m]==TS_EXPECTED and all((x.group(3)=="TS2551")==bool(x.group(4)) for x in m),"exact spans and sole exact existing suggested counterpart")
        need(len({x.group(3) for x in m})==1,"both entries same exact absent-method diagnostic form")
        d=[dict(line=int(x.group(1)),column=int(x.group(2)),method="fromScreen",code=x.group(3),**({"suggestion":"toScreen"} if x.group(4) else {})) for x in m]
    return dict(classification=STATUS[mode],rc=rc,diagnostics=d,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"ordinary missing raw method compile")
    rows=[json.loads(x,object_pairs_hook=uniq) for x in raw.decode().splitlines()];need(rows and rows[-1]=={"reason":"build-finished","success":False},"actual cargo failure")
    errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    coded=[m for m in errors if m.get("code") is not None];extra=[m for m in errors if m.get("code") is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599" and (not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 1 previous error"),"sole intended E0599")
    m=coded[0];spans=[s for s in m["spans"] if s["is_primary"]]
    need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/graph/r81_screen_world_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"]==7 and "no method named `unproject_point`" in m["message"] and "TriaEngine" in m["message"],"exact frozen missing method span")
    need("could not compile `tria-wasm`" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"ordinary compiler terminal error")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=spans[0]["file_name"],line=7,method="unproject_point",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def native_host(raw,err,rc,mode):
    need(rc==0,"actual native host must pass");text=raw.decode();names=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(names))],"actual native outcome")
    for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native test "+n)
    marks=sorted(re.findall(r"^R81_SCREEN_WORLD_NATIVE[^\n]+$",text,re.M));need(marks==sorted([CONTROL]+([] if mode=="red" else list(DESIRED))) and not re.search(r"^error",err.decode(),re.M),"exact healthy/corrected native markers")
    return dict(classification="old_healthy_control" if mode=="red" else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),markers=marks,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    gold_check();need(rc==0 and len(raw.decode().splitlines())==1,"actual official reference exit")
    v=json.loads(raw,object_pairs_hook=uniq)
    need(set(v)=={"scope","revision","coordinate","rows"} and v["revision"]=="188" and v["coordinate"]=="WebGPU [0,1]" and v["scope"]=="Official r188 Vector3.unproject/project mathematical reference only, no renderer" and len(v["rows"])==10,"exact official source reference scope")
    for row,(name,viewport,screen,world) in zip(v["rows"],REFERENCE,strict=True):
        need(set(row)=={"case","viewport","screen","world","roundTrip"} and (row["case"],row["viewport"],row["screen"])==(name,viewport,screen),"exact literal official case")
        for a,b in ((row["world"],world),(row["roundTrip"],screen)):
            need(len(a)==len(b)==3 and all(type(x) in (float,int) and math.isfinite(x) and abs(x-y)<=1e-12 for x,y in zip(a,b,strict=True)),"analytic world and continuous physical pixel/depth inverse")
    return dict(classification="official_screen_world_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),witness=v)
def self_test():
    def tap(mode):
        rs=cases(mode);out=["TAP version 13"]
        for i,(entry,title,_,good) in enumerate(TITLES):
            ok=mode=="green" or good;out.extend([MARK+json.dumps(rs[i],separators=(",",":")),("ok" if ok else "not ok")+f" {i+1} - {entry}: R81 {title}"])
            if not ok:out.extend(["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  expected: 'function'","  actual: 'undefined'","  operator: 'strictEqual'","  ..."])
        count=2 if mode=="red" else 8;out.extend(["1..8","# tests 8","# suites 0",f"# pass {count}",f"# fail {8-count}","# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"])
        return ("\n".join(out)+"\n").encode()
    old,new=tap("red"),tap("green");prior=node(old,1,"red");node(new,0,"green",prior)
    ts="".join(f"r81-screen-world.types.ts({l},{c}): error TS2339: Property 'fromScreen' does not exist on type 'Camera'.\n" for l,c in TS_EXPECTED).encode();types(ts,2,"red");suggest=ts.replace(b"TS2339",b"TS2551").replace(b"Camera'.",b"Camera'. Did you mean 'toScreen'?");types(suggest,2,"red");types(b"",0,"green")
    msg={"reason":"compiler-message","message":{"code":{"code":"E0599"},"level":"error","message":"no method named `unproject_point` found for reference TriaEngine","spans":[{"file_name":"src/graph/r81_screen_world_tests.rs","is_primary":True,"line_start":7,"line_end":7}]}}
    cr=("".join(json.dumps(x)+"\n" for x in [msg,{"reason":"build-finished","success":False}])).encode();ce=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n";native_compile(cr,ce,101)
    def host(mode):
        names=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        return ("\n".join([f"test textures::fixture::{n} ... ok" for n in names]+[CONTROL]+([] if mode=="red" else list(DESIRED))+[f"test result: ok. {len(names)} passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s"])+"\n").encode()
    h0,h1=host("red"),host("green");native_host(h0,b"",0,"red");native_host(h1,b"",0,"green")
    negative=[lambda:node(old,0,"red"),lambda:node(old.replace(SENTINEL.encode(),b"wrong"),1,"red"),lambda:node(old.replace(b"existingRays",b"wrong"),1,"red"),lambda:node(old.replace(b"# pass 2",b"# pass 1"),1,"red"),lambda:node(old.replace(b"  actual: 'undefined'",b"  actual: 'string'"),1,"red"),lambda:node(new,0,"green"),lambda:node(new,0,"green",{**prior,"positive":1}),lambda:node(new.replace(b'"invalidJs":23',b'"invalidJs":24'),0,"green",prior),lambda:node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),lambda:types(suggest.replace(b"toScreen",b"rayAt"),2,"red"),lambda:types(ts.replace(b"TS2339",b"TS2345"),2,"red"),lambda:types(ts+ts,2,"red"),lambda:types(b"warning",0,"green"),lambda:native_compile(cr.replace(b"E0599",b"E0609"),ce,101),lambda:native_compile(cr.replace(b'"line_start": 7',b'"line_start": 8'),ce,101),lambda:native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),lambda:native_host(h1.replace(b"near_far_closed=true",b"near_far_closed=false"),b"",0,"green")]
    for x in negative:
        try:x()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError("invalid synthetic guard accepted")
    print(f"SYNTHETIC ONLY: 7 positive / {len(negative)} negative parser controls")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--self-test",action="store_true");p.add_argument("--kind",choices=("node","types","native-compile","native-host","official"));p.add_argument("--mode",choices=tuple(STATUS));p.add_argument("--log",type=Path);p.add_argument("--stderr",type=Path);p.add_argument("--exit",dest="exit_path",type=Path);p.add_argument("--receipt",type=Path);p.add_argument("--prior",type=Path);a=p.parse_args()
    if a.self_test:self_test();return
    need(all((a.kind,a.mode,a.log,a.stderr,a.exit_path,a.receipt)),"actual raw and new receipt required")
    raw=a.log.read_bytes();err=a.stderr.read_bytes();ex=a.exit_path.read_bytes();need(re.fullmatch(rb"(?:0|1|2|101)\n",ex) is not None,"exact exit file");rc=int(ex);prior=json.loads(a.prior.read_bytes(),object_pairs_hook=uniq) if a.prior else None
    if a.kind=="native-compile":need(a.mode=="red","old only");v=native_compile(raw,err,rc)
    elif a.kind=="native-host":v=native_host(raw,err,rc,a.mode)
    else:
        need(not err,"unexpected separate stderr")
        v=node(raw,rc,a.mode,prior) if a.kind=="node" else types(raw,rc,a.mode) if a.kind=="types" else official(raw,rc)
    v.update(exitSha256=H(ex),stderrBytes=len(err),stderrSha256=H(err));need(not a.receipt.exists(),"new receipt only");a.receipt.write_text(json.dumps(v,indent=2,sort_keys=True)+"\n");print(v["classification"])
if __name__=="__main__":main()
