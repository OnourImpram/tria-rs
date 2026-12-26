#!/usr/bin/env python3
"""R67 exact old/new raw classifier; synthetic self-tests are not product evidence."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

MARKER = "# R67_GEOMETRY_AFFINE "
SENTINEL = "R67_GEOMETRY_AFFINE_REQUIRED"
ENTRIES = ("CPU", "GPU-capable CPU")
TITLES = (
    "existing authored stored transform controls",
    "static affine resource full-stream and independent edit",
    "malformed affine boundaries raw packet and ownership",
)
ASSET_TITLES = (
    "existing imported UV selector and literal bake controls",
    "transformed imported hidden UV outlives original model",
)
STATUS = {"red":"confirmed_guarded_red","green":"no_gap_observed"}
RED, GREEN, WHITE, CYAN = [255,0,0,255], [0,255,0,255], [255,255,255,255], [0,255,255,255]
TYPE_POSITIONS = ((5,38),(6,40))
HEX = re.compile(r"[0-9a-f]{64}")
NATIVE_CONTROL = "R67_RAW_GEOMETRY_AFFINE_CONTROL native_literal=true reflection=true rotation=true normals_tangents=true all_streams=true hidden_uv0=true legacy_clone_merge=true source_exact=true"
NATIVE_MARKERS = (
    "R67_RAW_GEOMETRY_AFFINE literal=true reflection=true normals_tangents=true all_streams=true hidden_uv0=true payload_exact=true source_unchanged=true independent_edit_release=true",
    "R67_RAW_GEOMETRY_AFFINE generated_policy=true line_point=true translation=true rotation=true primitive_cache_exact=true",
    "R67_RAW_GEOMETRY_AFFINE denials=14 malformed_matrix=true orientation_range=true overflow=true budget=true skin_morph=true stale=true atomic=true no_id_consumption=true",
)
NATIVE_NAMES = (
    "r67_affine_legacy_control",
    "r67_affine_native_streams_and_independent_resources",
    "r67_affine_native_policy_and_topology",
    "r67_affine_native_atomic_denials",
)

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def exact(a,b):
    # Enforce JSON literal type as well as values (true is not integer 1).
    return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))

def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"duplicate JSON key")
        out[k]=v
    return out

def digest(value):
    need(type(value) is str and HEX.fullmatch(value),"whole raw digest")

def pixel(baked):
    x,y,z=(4/3,-1/12,1/12) if baked else (-1/6,-1/6,1/6)
    scale=88/(2*(5-z)*math.tan(.9/2))
    return [math.floor(112/2+(x-.75)*scale),math.floor(88/2-y*scale)]

def capture(value,color,baked):
    need(type(value) is dict and set(value)=={"sha256","probe","pixel"},"exact capture fields")
    digest(value["sha256"])
    need(exact(value["probe"],color) and exact(value["pixel"],pixel(baked)),"independent analytic pixel/probe")

def gold(value,asset=False):
    fields={"original","baked","originalPrimitiveSha256","bakedPrimitiveSha256"}| (set() if asset else {"edited"})
    need(type(value) is dict and set(value)==fields,"exact gold fields")
    color=CYAN if asset else RED
    capture(value["original"],color,False);capture(value["baked"],color,True)
    if not asset:capture(value["edited"],GREEN,True)
    frames=[value[k]["sha256"] for k in ("original","baked") if k in value]
    if not asset:frames.append(value["edited"]["sha256"])
    need(len(set(frames))==len(frames),"nonvacuous full rendered references")
    for k in ("originalPrimitiveSha256","bakedPrimitiveSha256"):digest(value[k])
    need(value["originalPrimitiveSha256"]!=value["bakedPrimitiveSha256"],"full literal GLB different")

def absent(entry,case,g):
    return {"entry":entry,"case":case+"-absent","gold":g,"publicType":"undefined","rawType":"undefined","unchanged":True,"errorClass":"TypeError"}

def core(entry,g,lossy,mode):
    control={"entry":entry,"case":"control","gold":g,"lossy":lossy,"storedLocalUnchanged":True,
             "cloneMergeHealthy":True,"partialReadbackLosesColor":True}
    if mode=="red":return [control,absent(entry,"independent",g),absent(entry,"denials",g)]
    return [control,
        {"entry":entry,"case":"independent","gold":g,"distinctId":True,"sourceBeforeBindingExact":True,
         "reflectedWindingAndNormals":True,"allGlbStreams":True,"independentEditRemove":True,"boundRemovalDenied":True},
        {"entry":entry,"case":"denials","gold":g,"invalidJs":15,"invalidJsRawCalls":0,"invalidNative":5,
         "rawDirectDenials":6,"readOnce":[1]*16,"uncheckedIterator":False,"intrinsicCrossRealm":True,
         "rawPacketExact":True,"disposedRawCalls":0,"laterGetterReads":0,"noIdConsumption":True,"unrelatedOwnerHealthy":True}]

def imported(g,mode):
    entry=ENTRIES[1]
    control={"entry":entry,"case":"imported-control","gold":g,"originalUV0AndUV1Exact":True,"selectedUV1":True,"legacyCloneHealthy":True}
    if mode=="red":return [control,absent(entry,"imported",g)]
    return [control,{"entry":entry,"case":"imported","gold":g,"hiddenUV0Preserved":True,"selectedUV1":True,
                     "sourceRetired":True,"independentResourceLive":True,"fullReferenceExact":True}]

def titles():
    return [(entry+": R67 "+t,i==0) for entry in ENTRIES for i,t in enumerate(TITLES)]+[
        (ENTRIES[1]+": R67 "+t,i==0) for i,t in enumerate(ASSET_TITLES)]

def classify_node(raw,rc,mode,prior=None):
    s=raw.decode("utf-8");lines=s.splitlines()
    need(lines and lines[0]=="TAP version 13" and lines.count("1..8")==1,"exact TAP8")
    passed=3 if mode=="red" else 8
    need(rc==(1 if mode=="red" else 0),"actual Node exit")
    for key,count in (("tests",8),("suites",0),("pass",passed),("fail",8-passed),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+key+r" (\d+)$",s,re.M)==[str(count)],"TAP "+key)
    wanted=[("ok" if mode=="green" or healthy else "not ok",str(i+1),title) for i,(title,healthy) in enumerate(titles())]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==wanted,"exact ordered outcomes")
    errors=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(errors)==8-passed,"exact failure blocks")
    for block in errors:
        rows=block.splitlines()
        need(rows.count("  failureType: 'testCodeFailure'")==1 and rows.count("  code: 'ERR_ASSERTION'")==1 and
             rows.count("  name: 'AssertionError'")==1,"not exact ordinary assertion")
        need([x for x in rows if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"unrelated setup or earlier fixture failure")
    marked=[line for line in lines if line.startswith(MARKER)]
    need(len(marked)==8,"one exact marker per test")
    rows=[json.loads(line[len(MARKER):],object_pairs_hook=unique) for line in marked]
    controls=[]
    for i,entry in enumerate(ENTRIES):
        j=i*3;g=rows[j]["gold"];lossy=rows[j]["lossy"]
        gold(g);capture(lossy,WHITE,False)
        need(lossy["sha256"] not in {g[k]["sha256"] for k in ("original","baked","edited")},"lossy control nonvacuous")
        need(exact(rows[j:j+3],core(entry,g,lossy,mode)),"exact core raw rows")
        controls.append(rows[j])
    need(exact({k:v for k,v in controls[0].items() if k!="entry"},{k:v for k,v in controls[1].items() if k!="entry"}),"base and asset CPU references differ")
    g=rows[6]["gold"];gold(g,True)
    need(exact(rows[6:],imported(g,mode)),"exact imported raw rows")
    controls.append(rows[6])
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and prior["tests"]==8 and
             prior["positive"]==3 and prior["guardedRed"]==5,"actual old admission required")
        need(exact(controls,prior["controls"]),"corrected old control reference changed")
        need(type(prior["witnesses"]) is list and len(prior["witnesses"])==8,"old raw inventory")
        want=core(ENTRIES[0],rows[0]["gold"],rows[0]["lossy"],"red")+core(ENTRIES[1],rows[3]["gold"],rows[3]["lossy"],"red")+imported(g,"red")
        need(exact(prior["witnesses"],want),"corrected target differs from independent old references")
    return {"classification":STATUS[mode],"rc":rc,"tests":8,"positive":passed,"guardedRed":8-passed,
        "controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}

def classify_types(raw,rc,mode):
    s=raw.decode("utf-8")
    if mode=="green":
        need(rc==0 and s=="","strict declarations not clean");diagnostics=[]
    else:
        need(rc in (1,2),"ordinary TypeScript diagnostic exit")
        pattern=re.compile(r"(?:.*[/\\])?r67-geometry-affine\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'transformed' does not exist on type 'Geometries'\.")
        m=[pattern.fullmatch(l) for l in s.splitlines()]
        need(len(m)==2 and all(m),"exact two missing-method diagnostics")
        found=tuple((int(x.group(1)),int(x.group(2))) for x in m)
        need(found==TYPE_POSITIONS,"exact positive call locations")
        diagnostics=[{"line":l,"column":c,"code":"TS2339"} for l,c in found]
    return {"classification":STATUS[mode],"rc":rc,"diagnostics":diagnostics,"rawBytes":len(raw),"rawSha256":sha(raw)}

def classify_native_compile(stdout,stderr,rc):
    need(rc==101,"actual old ordinary compiler exit")
    rows=[json.loads(line,object_pairs_hook=unique) for line in stdout.decode("utf-8").splitlines()]
    need(rows and rows[-1]=={"reason":"build-finished","success":False},"native terminal compile denial")
    msgs=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    coded=[m for m in msgs if m.get("code") is not None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599","exact sole old missing-method error")
    need(len(msgs)==1 or (len(msgs)==2 and msgs[-1].get("code") is None and msgs[-1]["message"]=="aborting due to 1 previous error"),"unrelated native errors")
    m=coded[0];need("no method named `transformed_geometry`" in m["message"] and "TriaEngine" in m["message"],"wrong missing API")
    p=[x for x in m["spans"] if x["is_primary"]]
    need(len(p)==1 and p[0]["file_name"].replace("\\","/").endswith("src/geometry/r67_affine_tests.rs") and p[0]["line_start"]==p[0]["line_end"]==7,"exact native target")
    e=stderr.decode("utf-8");need("could not compile `tria-wasm`" in e and not re.search(r"^error(?!: could not compile)",e,re.M),"ordinary Cargo error")
    return {"classification":STATUS["red"],"rc":rc,"diagnostic":{"code":"E0599","file":p[0]["file_name"],"line":7,"message":m["message"]},"stdoutBytes":len(stdout),"stdoutSha256":sha(stdout),"stderrBytes":len(stderr),"stderrSha256":sha(stderr)}

def classify_native_host(stdout,stderr,rc,mode):
    need(rc==0,"native control failed")
    s=stdout.decode("utf-8");count=1 if mode=="red" else 4
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(count)],"native exact summary")
    names=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
    for name in names:need(len(re.findall(r"^test [^\n]*::"+name+r" \.\.\. ok$",s,re.M))==1,"native named test "+name)
    actual=sorted(re.findall(r"^R67_RAW_GEOMETRY_AFFINE[^\n]+$",s,re.M))
    need(actual==sorted([NATIVE_CONTROL]+([] if mode=="red" else list(NATIVE_MARKERS))),"native exact markers")
    need(not re.search(r"^error",stderr.decode("utf-8"),re.M),"native host errors")
    return {"classification":"old_healthy_control" if mode=="red" else STATUS["green"],"rc":rc,"passed":count,"namedTests":list(names),"markers":actual,"stdoutBytes":len(stdout),"stdoutSha256":sha(stdout),"stderrBytes":len(stderr),"stderrSha256":sha(stderr)}

def synthetic_node(mode):
    c=lambda d,color,b:{"sha256":d*64,"probe":color,"pixel":pixel(b)}
    g={"original":c("1",RED,False),"baked":c("2",RED,True),"edited":c("3",GREEN,True),
       "originalPrimitiveSha256":"a"*64,"bakedPrimitiveSha256":"b"*64}
    loss=c("4",WHITE,False)
    imp={"original":c("5",CYAN,False),"baked":c("6",CYAN,True),"originalPrimitiveSha256":"c"*64,"bakedPrimitiveSha256":"d"*64}
    rows=core(ENTRIES[0],g,loss,mode)+core(ENTRIES[1],g,loss,mode)+imported(imp,mode)
    out=["TAP version 13"]
    for i,((title,healthy),row) in enumerate(zip(titles(),rows),1):
        red=mode=="red" and not healthy
        out.extend([MARKER+json.dumps(row,separators=(",",":")),("not ok" if red else "ok")+" "+str(i)+" - "+title,"  ---","  duration_ms: 1"])
        if red:out.extend(["  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'"])
        out.append("  ...")
    passed=3 if mode=="red" else 8
    out.extend(["1..8","# tests 8","# suites 0","# pass "+str(passed),"# fail "+str(8-passed),"# cancelled 0","# skipped 0","# todo 0","# duration_ms 10"])
    return ("\n".join(out)+"\n").encode()

def self_test():
    old=synthetic_node("red");new=synthetic_node("green")
    previous=classify_node(old,1,"red")
    need(previous["positive"]==3 and classify_node(new,0,"green",previous)["positive"]==8,"synthetic Node")
    ty=("\n".join(f"r67-geometry-affine.types.ts({l},{c}): error TS2339: Property 'transformed' does not exist on type 'Geometries'." for l,c in TYPE_POSITIONS)+"\n").encode()
    need(len(classify_types(ty,2,"red")["diagnostics"])==2 and not classify_types(b"",0,"green")["diagnostics"],"synthetic types")
    m={"level":"error","code":{"code":"E0599"},"message":"no method named `transformed_geometry` found for mutable reference `&mut TriaEngine` in the current scope",
       "spans":[{"file_name":"src/geometry/r67_affine_tests.rs","is_primary":True,"line_start":7,"line_end":7}]}
    cargo=(json.dumps({"reason":"compiler-message","message":m})+"\n"+json.dumps({"reason":"build-finished","success":False})+"\n").encode()
    err=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n"
    need(classify_native_compile(cargo,err,101)["diagnostic"]["code"]=="E0599","synthetic compile")
    def host(mode):
        names=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        markers=[NATIVE_CONTROL]+([] if mode=="red" else list(NATIVE_MARKERS))
        return ("\n".join([*markers,*["test geometry::"+name+" ... ok" for name in names],f"test result: ok. {len(names)} passed; 0 failed; 0 ignored; 0 measured; 100 filtered out; finished in 0.01s"])+"\n").encode()
    h0,h1=host("red"),host("green")
    need(classify_native_host(h0,b"",0,"red")["passed"]==1 and classify_native_host(h1,b"",0,"green")["passed"]==4,"synthetic host")
    negatives=[
        lambda:classify_node(old,0,"red"),
        lambda:classify_node(old.replace(SENTINEL.encode(),b"unrelated"),1,"red"),
        lambda:classify_node(old.replace(b'"rawType":"undefined"',b'"rawType":"function"'),1,"red"),
        lambda:classify_node(old.replace(b'"unchanged":true',b'"unchanged":false'),1,"red"),
        lambda:classify_node(old.replace(b'"rawType":"undefined"',b'"rawType":"undefined","rawType":"undefined"'),1,"red"),
        lambda:classify_node(old.replace(b'"pixel":'+json.dumps(pixel(False),separators=(",",":")).encode(),b'"pixel":[0,0]'),1,"red"),
        lambda:classify_node(old.replace(b'"originalPrimitiveSha256":"'+b'a'*64+b'"',b'"originalPrimitiveSha256":"bad"'),1,"red"),
        lambda:classify_node(old.replace(b"# skipped 0",b"# skipped 1"),1,"red"),
        lambda:classify_node(new,0,"green"),
        lambda:classify_node(new.replace(b'"distinctId":true',b'"distinctId":1'),0,"green",previous),
        lambda:classify_node(new.replace(b'"rawPacketExact":true',b'"rawPacketExact":false'),0,"green",previous),
        lambda:classify_node(new.replace(b'"hiddenUV0Preserved":true',b'"hiddenUV0Preserved":false'),0,"green",previous),
        lambda:classify_node(new.replace(b'"laterGetterReads":0',b'"laterGetterReads":1'),0,"green",previous),
        lambda:classify_node(new.replace(b'"sha256":"'+b'1'*64+b'"',b'"sha256":"'+b'9'*64+b'"'),0,"green",previous),
        lambda:classify_types(ty+ty,2,"red"),lambda:classify_types(ty.replace(b"TS2339",b"TS2345"),2,"red"),
        lambda:classify_types(b"warning",0,"green"),
        lambda:classify_native_compile(cargo,err,0),lambda:classify_native_compile(cargo.replace(b"E0599",b"E0609"),err,101),
        lambda:classify_native_compile(cargo.replace(b'"line_start": 7',b'"line_start": 6'),err,101),
        lambda:classify_native_host(h0.replace(NATIVE_CONTROL.encode(),b"absent"),b"",0,"red"),
        lambda:classify_native_host(h1.replace(b"orientation_range=true",b"orientation_range=false"),b"",0,"green"),
    ]
    for i,probe in enumerate(negatives):
        try:probe()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError("pure parser negative passed "+str(i))
    print("SYNTHETIC ONLY: 7 positive / 22 negative parser controls")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--kind",choices=("node","types","native-compile","native-host"))
    p.add_argument("--mode",choices=tuple(STATUS))
    p.add_argument("--log",type=Path)
    p.add_argument("--exit",dest="exit_file",type=Path)
    p.add_argument("--stderr",type=Path)
    p.add_argument("--prior",type=Path)
    p.add_argument("--receipt",type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(all((a.kind,a.mode,a.log,a.exit_file,a.stderr,a.receipt)),"kind/mode/log/exit/stderr/receipt required")
    exit_bytes=a.exit_file.read_bytes()
    need(re.fullmatch(rb"(?:0|1|2|101)\n",exit_bytes) is not None,"exact exit file")
    rc=int(exit_bytes);raw=a.log.read_bytes();stderr=a.stderr.read_bytes()
    prior=json.loads(a.prior.read_text(),object_pairs_hook=unique) if a.prior else None
    if a.kind=="native-compile":
        need(a.mode=="red","native compile guard old only");result=classify_native_compile(raw,stderr,rc)
    elif a.kind=="native-host":result=classify_native_host(raw,stderr,rc,a.mode)
    else:
        need(stderr==b"","separate Node/TS stderr not empty")
        result=classify_node(raw,rc,a.mode,prior) if a.kind=="node" else classify_types(raw,rc,a.mode)
    result["exitSha256"]=sha(exit_bytes);result["stderrSha256"]=sha(stderr);result["stderrBytes"]=len(stderr)
    need(not a.receipt.exists(),"refuse overwrite raw receipt")
    a.receipt.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(result["classification"])

if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError) as exc:
        print("R67 inconclusive / rejected: "+str(exc),file=sys.stderr);sys.exit(1)
