#!/usr/bin/env python3
"""Fail-closed R79 raw-point pixel old/corrected source, installed and native evidence."""
import argparse, hashlib, json, re
from pathlib import Path

MARKER="# R79_GEOMETRY_ATTRIBUTES "
SENTINEL="R79_GEOMETRY_ATTRIBUTES_REQUIRED"
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
TITLES=tuple((entry,title,case,positive) for entry in ("CPU","GPU-capable CPU") for title,case,positive in (
    ("existing stored attributes and partial packet controls","control",True),
    ("exact complete static readback and ownership","owned",False),
    ("topology optional streams and hidden authored UV0","topologies",False),
    ("malformed arguments and packet validation","denials",False)))
NATIVE_NAMES=("r79_geometry_attributes_native_existing_stored_reference","r79_geometry_attributes_native_full_owned_wire","r79_geometry_attributes_native_hidden_optional_topologies","r79_geometry_attributes_native_atomic_denials")
CONTROL="R79_GEOMETRY_ATTRIBUTES_NATIVE old_stored=true legacy_packet60=true authored_streams=true hidden_uv0=true signed_zero=true retained_full_frame_glb=true no_mutation=true"
DESIRED=(
    "R79_GEOMETRY_ATTRIBUTES_NATIVE full_packet248=true complete_owned_streams=true exact_budget=true signed_zero=true clone_range=true glb_json_frame=true no_mutation=true",
    "R79_GEOMETRY_ATTRIBUTES_NATIVE hidden_packet272=true primary_sampling_uv1=true line92=true points124=true empty20=true absent_present_empty_distinct=true legacy_unchanged=true",
    "R79_GEOMETRY_ATTRIBUTES_NATIVE denials=10 stale_missing_deformed=true cap_exact=true arcs_cache_preserved=true unchanged_json_glb_telemetry=true no_id_consumed=true")
GOLD={
    "old":{"bytes":60,"sha256":"e6cf284103ac6adb0c244889527576732b864507a10d5c62d951235cecfd39cb"},
    "full":{"bytes":248,"sha256":"e0a5faedd6e22afa89e2d72dfbde0a1ccedad76cbb4c11630e07d0d3dd3cef20"},
    "hidden":{"bytes":272,"sha256":"b8ec34763a02b68821c17a6c7a8cfec9a42f80cb735a2642cb51900376f81b67"},
    "line":{"bytes":92,"sha256":"14a37887612f644688f38b4a4872f1bd79326935b1304bba6531bcb2aba87b99"},
    "points":{"bytes":124,"sha256":"d38a2cdde16640608b548ce5789d821a231f45398c7d190eac894a343efa4eaf"},
    "empty":{"bytes":20,"sha256":"2443085e6d56c5a38e87a1a3153ea6e48d03f3e53aeb0a1b98c02f948493a8e8"}}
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
def gold_check():
    import struct
    p=[-0.,0,0,1,0,0,0,1,0];i=[0,1,2];n=[0,0,1]*3
    uv=[.125,.875,.5,.875,.125,.25];uv1=[.25,.75,.75,.75,.25,.25]
    c=[1,0,0,1,0,.5,0,.5,0,0,1,.25];t=[1,0,0,1,1,0,0,1,1,0,0,-1]
    def packet(h,fs,idx):
        return struct.pack("<"+"I"*len(h),*h)+struct.pack("<"+"f"*len(fs),*fs)+struct.pack("<"+"I"*len(idx),*idx)
    literal={
      "old":packet([0,3,3],p,i),"full":packet([1,0,3,3,13],p+n+uv+uv1+c+t,i),
      "hidden":packet([1,0,3,3,15],p+n+uv1+uv1+uv+c+t,i),
      "line":packet([1,1,2,2,0],p[:6]+[0]*10,[1,0]),"points":packet([1,2,3,2,0],p+[0]*15,[2,0]),
      "empty":packet([1,1,0,0,0],[],[])}
    need(GOLD=={k:{"bytes":len(b),"sha256":sha(b)} for k,b in literal.items()},"independent literal packet bytes")
def cases(mode):
    gold_check()
    rows=[]
    for entry,_,case,positive in TITLES:
        common={"entry":entry,"case":case,"gold":GOLD}
        asset=entry=="GPU-capable CPU"
        if positive:row={**common,"oldPacketExact":True,"oldOwned":True,"unbound":True,"glbAllAuthored":True,"fullRgbaRetained":True,"importedUv0Uv1":asset}
        elif mode=="red":row={**common,"case":case+"-absent","types":["undefined"]*2,"unchanged":True,"errorClass":"TypeError"}
        elif case=="owned":row={**common,"complete":True,"signedZero":True,"rawExact":True,"allOwned":True,"capExact":True,"rangeClone":True,"retiredOwned":True,"noRender":True}
        elif case=="topologies":row={**common,"lines":True,"points":True,"empty":True,"absentNull":True,"capExact":True,"primarySamplingUv1":asset,"hiddenSourceUv0":asset,"morphDenied":asset,"immutable":True}
        elif case=="denials":row={**common,"invalidArgs":14,"invalidJsRawCalls":0,"poisonCoercions":0,"malformedPackets":16,"metadataReads":0,"nonzeroOffset":True,"stale":True,"noIdConsumed":True,"immutable":True}
        else:raise ValueError("unknown case")
        rows.append(row)
    return rows
def node(raw,rc,mode,prior=None):
    text=raw.decode();lines=text.splitlines();passed=2 if mode=="red" else 8
    need(rc==(1 if mode=="red" else 0) and lines and lines[0]=="TAP version 13" and lines.count("1..8")==1,"actual TAP8 exit")
    for k,n in (("tests",8),("suites",0),("pass",passed),("fail",8-passed),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"exact TAP "+k)
    want=[("ok" if mode=="green" or positive else "not ok",str(i+1),entry+": R79 "+title) for i,(entry,title,_,positive) in enumerate(TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"exact ordered outcomes")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    need(len(blocks)==8-passed,"exact failure blocks")
    for block in blocks:
        ls=block.splitlines()
        need(ls.count("  failureType: 'testCodeFailure'")==1 and ls.count("  code: 'ERR_ASSERTION'")==1 and ls.count("  name: 'AssertionError'")==1 and [x for x in ls if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"unrelated setup/runtime failure")
    rows=[json.loads(x[len(MARKER):],object_pairs_hook=unique) for x in lines if x.startswith(MARKER)]
    need(len(rows)==8 and exact(rows,cases(mode)),"exact all8 source/installed raw cases and literal bytes")
    controls=[rows[i] for i in (0,4)]
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and prior["tests"]==8 and prior["positive"]==2 and prior["guardedRed"]==6 and exact(controls,prior["controls"]) and exact(prior["witnesses"],cases("red")),"actual admitted old exact controls required")
    return {"classification":STATUS[mode],"rc":rc,"tests":8,"positive":passed,"guardedRed":8-passed,"controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}
TS_EXPECTED=[(5,33),(6,35)]
def types(raw,rc,mode):
    if mode=="green":
        need(rc==0 and raw==b"","strict source/packed TSC failed")
        rows=[]
    else:
        need(rc==2,"ordinary pinned TSC diagnostics")
        pat=re.compile(r"(?:.*[/\\])?r79-geometry-attributes\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'readAttributes' does not exist on type 'Geometries'\.")
        matches=[pat.fullmatch(l) for l in raw.decode().splitlines()]
        need(len(matches)==2 and all(matches),"only exact missing public method on both entry types")
        found=[(int(m.group(1)),int(m.group(2))) for m in matches]
        need(found==TS_EXPECTED,"exact old strict fixture spans")
        rows=[{"line":l,"column":c,"method":"readAttributes","code":"TS2339"} for l,c in found]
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
    need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("src/geometry/r79_geometry_attributes_tests.rs") and spans[0]["line_start"]==spans[0]["line_end"]==7 and re.search(r"no method named `geometry_attributes_snapshot`",m["message"]) and "TriaEngine" in m["message"],"exact frozen native missing selector span")
    e=err.decode();need("could not compile `tria-wasm`" in e and not re.search(r"^error(?!: could not compile)",e,re.M),"ordinary old compiler error only")
    return {"classification":STATUS["red"],"rc":rc,"diagnostics":[{"code":"E0599","file":spans[0]["file_name"],"line":7,"method":"geometry_attributes_snapshot","message":m["message"]}],"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def native_host(raw,err,rc,mode):
    need(rc==0,"actual native host failed")
    text=raw.decode();ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(ns))],"exact native test pass count")
    for n in ns:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native test")
    marks=sorted(re.findall(r"^R79_GEOMETRY_ATTRIBUTES_NATIVE[^\n]+$",text,re.M))
    need(marks==sorted([CONTROL]+([] if mode=="red" else list(DESIRED))) and not re.search(r"^error",err.decode(),re.M),"exact all native desired and old control markers")
    return {"classification":"old_healthy_control" if mode=="red" else STATUS["green"],"rc":rc,"passed":len(ns),"namedTests":list(ns),"markers":marks,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),"stderrBytes":len(err),"stderrSha256":sha(err)}
def self_test():
    def tap(mode):
        out=["TAP version 13"];rs=cases(mode)
        for i,(entry,title,_,positive) in enumerate(TITLES):
            good=mode=="green" or positive
            out.extend([MARKER+json.dumps(rs[i],separators=(",",":")),("ok" if good else "not ok")+f" {i+1} - {entry}: R79 {title}"])
            if not good:out.extend(["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."])
        n=2 if mode=="red" else 8
        out.extend(["1..8","# tests 8","# suites 0",f"# pass {n}",f"# fail {8-n}","# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"])
        return ("\n".join(out)+"\n").encode()
    old,new=tap("red"),tap("green");prior=node(old,1,"red");node(new,0,"green",prior)
    ts="".join(f"r79-geometry-attributes.types.ts({l},{c}): error TS2339: Property 'readAttributes' does not exist on type 'Geometries'.\n" for l,c in TS_EXPECTED).encode()
    types(ts,2,"red");types(b"",0,"green")
    msg={"reason":"compiler-message","message":{"code":{"code":"E0599"},"level":"error","message":"no method named `geometry_attributes_snapshot` found for reference TriaEngine in the current scope","spans":[{"file_name":"src/geometry/r79_geometry_attributes_tests.rs","is_primary":True,"line_start":7,"line_end":7}]}}
    cr=("".join(json.dumps(x)+"\n" for x in [msg,{"reason":"build-finished","success":False}])).encode();ce=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n"
    native_compile(cr,ce,101)
    def host(mode):
        ns=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        return ("\n".join([f"test geometry::fixture::{n} ... ok" for n in ns]+[CONTROL]+([] if mode=="red" else list(DESIRED))+[f"test result: ok. {len(ns)} passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.00s"])+"\n").encode()
    h0,h1=host("red"),host("green");native_host(h0,b"",0,"red");native_host(h1,b"",0,"green")
    probes=[lambda:node(old,0,"red"),lambda:node(old.replace(SENTINEL.encode(),b"wrong"),1,"red"),lambda:node(old.replace(b"oldPacketExact",b"wrong"),1,"red"),lambda:node(old.replace(b"# pass 2",b"# pass 1"),1,"red"),
        lambda:node(old.replace(GOLD["full"]["sha256"].encode(),b"x"*64),1,"red"),lambda:node(new,0,"green"),lambda:node(new,0,"green",{**prior,"positive":1}),lambda:node(new.replace(b'"malformedPackets":16',b'"malformedPackets":17'),0,"green",prior),
        lambda:node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),lambda:types(ts.replace(b"TS2339",b"TS2345"),2,"red"),lambda:types(ts+ts,2,"red"),lambda:types(b"warning",0,"green"),lambda:native_compile(cr.replace(b"E0599",b"E0609"),ce,101),lambda:native_compile(cr.replace(b'"line_start": 7',b'"line_start": 8'),ce,101),lambda:native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),lambda:native_host(h1.replace(b"cap_exact=true",b"cap_exact=false"),b"",0,"green")]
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
