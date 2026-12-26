#!/usr/bin/env python3
"""Strict R66 actual raw classifier; pure self-tests are never product evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

MARKER = "# R66_GEOMETRY_MERGE "
SENTINEL = "R66_GEOMETRY_MERGE_REQUIRED"
ENTRIES = ("CPU", "GPU-capable CPU")
CORE_TITLES = (
    "existing independently authored separate and merged control",
    "compatible merge preserves streams and creates independent resources",
    "merge rejects incompatible or invalid inputs atomically",
)
CASES = ("control", "independent", "denials")
STATUS = {"red":"confirmed_guarded_red","green":"no_gap_observed"}
RED, BLUE, GREEN, WHITE = [255,0,0,255], [0,0,255,255], [0,255,0,255], [255,255,255,255]
PROBES = {"original": [RED, BLUE], "edited": [GREEN, BLUE]}
TYPE_POSITIONS = ((5,38),(6,40))
HEX = re.compile(r"[0-9a-f]{64}")
NATIVE_CONTROL = "R66_RAW_GEOMETRY_MERGE_CONTROL native_exact=true hidden_uv0=true legacy_clone=true budgets=true sources_exact=true"
NATIVE_MARKERS = (
    "R66_RAW_GEOMETRY_MERGE streams=all hidden_uv0=true distinct_allocation=true authored_policy=true independent_release=true",
    "R66_RAW_GEOMETRY_MERGE repeated_ids=true index_offsets=true generated_policy=true source_unchanged=true",
    "R66_RAW_GEOMETRY_MERGE mixed_policy_denied=true skin_joint_weight_morph_denied=true incompatible_denied=true budgets_denied=true payload_cap=true atomic=true no_id_consumption=true",
)
NATIVE_NAMES = ("r66_merge_legacy_control","r66_merge_native_streams_and_independent_resources",
                "r66_merge_native_uniform_generated_normals_and_order","r66_merge_native_atomic_denials_and_caps")

def need(ok,why):
    if not ok:
        raise ValueError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def exact(a,b):
    return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))

def unique(pairs):
    result={}
    for key,value in pairs:
        need(key not in result,"duplicate JSON key")
        result[key]=value
    return result

def capture(value,colors=None,count=None):
    need(type(value) is dict and set(value)=={"sha256","probes"},"capture fields")
    need(type(value["sha256"]) is str and HEX.fullmatch(value["sha256"]),"whole RGBA digest")
    probes=value["probes"]
    need(type(probes) is list and len(probes)==(len(colors) if colors is not None else count),"analytic probe count")
    need(all(type(p) is list and len(p)==4 and all(type(v) is int and 0<=v<=255 for v in p) and p[3]==255 for p in probes),"opaque byte probes")
    if colors is not None:
        need(probes==colors,"exact independent analytic colors")
    return value

def core_expected(entry, gold, lossy, mode):
    control = {"entry":entry,"case":"control","gold":gold,"lossy":lossy,
        "exactAuthoredMerge":True,"partialReadbackLosesColor":True,"legacyCloneHealthy":True}
    if mode == "red":
        return [control,*[{"entry":entry,"case":c+"-absent","gold":gold,
            "publicType":"undefined","rawType":"undefined","unchanged":True,
            "errorClass":"TypeError"} for c in CASES[1:]]]
    return [control,{"entry":entry,"case":"independent","gold":gold,
        "distinctId":True,"sourceUnchangedBeforeBinding":True,"fullGlbStreams":True,
        "explicitRebindOnly":True,"independentEditRemove":True,"boundRemovalDenied":True},
        {"entry":entry,"case":"denials","gold":gold,"invalidJs":11,"invalidRaw":8,
        "invalidJsRawCalls":0,"oversizeReads":0,"readOnce":[1,1],"uncheckedIterator":False,
        "noIdConsumption":True,"repeatOrder":True,"topologies":["lines","points","empty-lines"],
        "rawPacketExact":True,"disposedRawCalls":0,"unrelatedOwnerHealthy":True}]

def titles():
    return [(entry+": R66 "+t, i==0) for entry in ENTRIES for i,t in enumerate(CORE_TITLES)]

def classify_node(raw,rc,mode,prior=None):
    s=raw.decode("utf-8");lines=s.splitlines()
    need(lines and lines[0]=="TAP version 13" and lines.count("1..6")==1,"exact TAP6")
    positive=2 if mode=="red" else 6
    need(rc==(1 if mode=="red" else 0),"actual Node exit")
    for key,count in (("tests",6),("suites",0),("pass",positive),("fail",6-positive),
                      ("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+key+r" (\d+)$",s,re.M)==[str(count)],"TAP "+key)
    wanted=[("ok" if mode=="green" or healthy else "not ok",str(i+1),title)
            for i,(title,healthy) in enumerate(titles())]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==wanted,"exact ordered TAP outcomes")
    failures=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(failures)==6-positive,"exact failure blocks")
    for block in failures:
        rows=block.splitlines()
        need(rows.count("  failureType: 'testCodeFailure'")==1 and rows.count("  code: 'ERR_ASSERTION'")==1
            and rows.count("  name: 'AssertionError'")==1,"not exact guarded ordinary assertion")
        need([x for x in rows if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],
             "unrelated failure before exact missing-admission assertion")
    marker_lines=[line for line in lines if line.startswith(MARKER)]
    need(len(marker_lines)==6,"one exact marker per test")
    rows=[json.loads(line[len(MARKER):],object_pairs_hook=unique) for line in marker_lines]
    controls=[]
    for i,entry in enumerate(ENTRIES):
        j=i*3;gold=rows[j]["gold"];lossy=rows[j]["lossy"]
        need(type(gold) is dict and set(gold)==set(PROBES)|{"primitiveSha256"},"exact independent reference fields")
        need(type(gold["primitiveSha256"]) is str and HEX.fullmatch(gold["primitiveSha256"]),"full GLB decoded stream digest")
        for k,colors in PROBES.items():capture(gold[k],colors)
        capture(lossy,[WHITE,BLUE])
        need(len({gold["original"]["sha256"],gold["edited"]["sha256"],lossy["sha256"]})==3,
             "old/authored-edited/lossy references not all distinct")
        need(exact(rows[j:j+3],core_expected(entry,gold,lossy,mode)),"exact raw witness")
        controls.append(rows[j])
    need(exact({k:v for k,v in controls[0].items() if k!="entry"},
               {k:v for k,v in controls[1].items() if k!="entry"}),"base vs asset-capable CPU complete references differ")
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and
             prior["positive"]==2 and prior["guardedRed"]==4 and prior["tests"]==6,"exact admitted old Node reference required")
        need(exact(controls,prior["controls"]),"corrected controls differ from earlier actual old run")
        need(type(prior["witnesses"]) is list and len(prior["witnesses"])==6,"prior target inventory")
        for i,row in enumerate(rows):
            prev=prior["witnesses"][i]
            if i in (0,3):need(exact(row,prev),"old healthy control changed")
            else:
                need(exact(prev,core_expected(row["entry"],row["gold"],controls[i//3]["lossy"],"red")[i%3]),
                     "corrected target differs from old independent references")
    return {"classification":STATUS[mode],"rc":rc,"tests":6,"positive":positive,"guardedRed":6-positive,
        "controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}

def classify_types(raw,rc,mode):
    s=raw.decode("utf-8")
    if mode=="green":
        need(rc==0 and s=="","strict declarations not clean");diagnostics=[]
    else:
        need(rc in (1,2),"ordinary TypeScript diagnostic exit")
        pattern=re.compile(r"(?:.*[/\\])?r66-geometry-merge\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'mergeCompatible' does not exist on type 'Geometries'\.")
        m=[pattern.fullmatch(l) for l in s.splitlines()]
        need(len(m)==2 and all(m),"exact two substantive missing-method diagnostics")
        found=tuple((int(x.group(1)),int(x.group(2))) for x in m)
        need(found==TYPE_POSITIONS,"diagnostic is not exact positive calls")
        diagnostics=[{"line":l,"column":c,"code":"TS2339"} for l,c in found]
    return {"classification":STATUS[mode],"rc":rc,"diagnostics":diagnostics,"rawBytes":len(raw),"rawSha256":sha(raw)}

def classify_native_compile(stdout,stderr,rc):
    need(rc==101,"old Cargo ordinary compile-denial exit")
    lines=stdout.decode("utf-8").splitlines()
    rows=[json.loads(l,object_pairs_hook=unique) for l in lines]
    need(rows and rows[-1]=={"reason":"build-finished","success":False},"native compile terminal diagnostic")
    msgs=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    coded=[m for m in msgs if m.get("code") is not None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599","exact sole native missing-method diagnostic")
    need(len(msgs)==1 or (len(msgs)==2 and msgs[-1].get("code") is None and msgs[-1]["message"]=="aborting due to 1 previous error"),"unrelated native errors")
    m=coded[0];need("no method named `merge_compatible_geometries`" in m["message"] and "TriaEngine" in m["message"],"wrong missing API error")
    p=[x for x in m["spans"] if x["is_primary"]];need(len(p)==1 and p[0]["file_name"].replace("\\","/").endswith("src/geometry/r66_merge_tests.rs") and p[0]["line_start"]==p[0]["line_end"]==6,"wrong exact native target span")
    e=stderr.decode("utf-8");need("could not compile `tria-wasm`" in e and not re.search(r"^error(?!: could not compile)",e,re.M),"ordinary Cargo terminal error required")
    return {"classification":"confirmed_guarded_red","rc":rc,"diagnostic":{"code":"E0599","file":p[0]["file_name"],"line":6,"message":m["message"]},"stdoutBytes":len(stdout),"stdoutSha256":sha(stdout),"stderrBytes":len(stderr),"stderrSha256":sha(stderr)}

def classify_native_host(stdout,stderr,rc,mode):
    need(rc==0,"native host process failed")
    s=stdout.decode("utf-8");p=1 if mode=="red" else 4
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(p)],"native host summary")
    expected=(NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES)
    for name in expected:
        need(len(re.findall(r"^test [^\n]*::"+name+r" \.\.\. ok$",s,re.M))==1,"native exact named test "+name)
    found=sorted(re.findall(r"^R66_RAW_GEOMETRY_MERGE[^\n]+$",s,re.M))
    markers=sorted([NATIVE_CONTROL]+([] if mode=="red" else list(NATIVE_MARKERS)))
    need(found==markers,"native exact markers")
    need(not re.search(r"^error",stderr.decode("utf-8"),re.M),"native host stderr errors")
    return {"classification":"old_healthy_control" if mode=="red" else "no_gap_observed","rc":rc,"passed":p,
        "namedTests":list(expected),"markers":found,"stdoutBytes":len(stdout),"stdoutSha256":sha(stdout),"stderrBytes":len(stderr),"stderrSha256":sha(stderr)}

def synthetic_node(mode):
    # Pure parser scaffolding, never actual evidence.
    g={k:{"sha256":str(i+1)*64,"probes":v} for i,(k,v) in enumerate(PROBES.items())}
    g["primitiveSha256"]="a"*64;lossy={"sha256":"3"*64,"probes":[WHITE,BLUE]}
    rows=[]
    for entry in ENTRIES:rows.extend(core_expected(entry,g,lossy,mode))
    out=["TAP version 13"]
    for i,((title,healthy),row) in enumerate(zip(titles(),rows),1):
        red=mode=="red" and not healthy
        out.extend([MARKER+json.dumps(row,separators=(",",":")),
            ("not ok" if red else "ok")+" "+str(i)+" - "+title,"  ---","  duration_ms: 1"])
        if red:out.extend(["  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'",
                           "  code: 'ERR_ASSERTION'","  name: 'AssertionError'"])
        out.append("  ...")
    p=2 if mode=="red" else 6
    out.extend(["1..6","# tests 6","# suites 0","# pass "+str(p),"# fail "+str(6-p),
                "# cancelled 0","# skipped 0","# todo 0","# duration_ms 10"])
    return ("\n".join(out)+"\n").encode()

def self_test():
    old=synthetic_node("red");new=synthetic_node("green")
    a=classify_node(old,1,"red");need(a["positive"]==2,"old synthetic")
    need(classify_node(new,0,"green",a)["positive"]==6,"green synthetic")
    ty=("\n".join(f"r66-geometry-merge.types.ts({l},{c}): error TS2339: Property 'mergeCompatible' does not exist on type 'Geometries'." for l,c in TYPE_POSITIONS)+"\n").encode()
    need(len(classify_types(ty,2,"red")["diagnostics"])==2 and not classify_types(b"",0,"green")["diagnostics"],"synthetic types")
    m={"level":"error","code":{"code":"E0599"},"message":"no method named `merge_compatible_geometries` found for mutable reference `&mut TriaEngine` in the current scope",
       "spans":[{"file_name":"src/geometry/r66_merge_tests.rs","is_primary":True,"line_start":6,"line_end":6}]}
    cargo=(json.dumps({"reason":"compiler-message","message":m})+"\n"+json.dumps({"reason":"build-finished","success":False})+"\n").encode()
    cargo_err=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n"
    need(classify_native_compile(cargo,cargo_err,101)["diagnostic"]["code"]=="E0599","synthetic native missing method")
    def native_synthetic(mode):
        names=NATIVE_NAMES[:1] if mode=="red" else NATIVE_NAMES
        markers=[NATIVE_CONTROL]+([] if mode=="red" else list(NATIVE_MARKERS))
        return ("\n".join([*markers,*["test geometry::"+name+" ... ok" for name in names],
            f"test result: ok. {len(names)} passed; 0 failed; 0 ignored; 0 measured; 100 filtered out; finished in 0.01s"])+"\n").encode()
    host_old=native_synthetic("red");host_new=native_synthetic("green")
    need(classify_native_host(host_old,b"",0,"red")["passed"]==1 and classify_native_host(host_new,b"",0,"green")["passed"]==4,"synthetic native host controls")
    negatives=[
        lambda:classify_native_compile(cargo,cargo_err,0),
        lambda:classify_native_compile(cargo.replace(b"E0599",b"E0609"),cargo_err,101),
        lambda:classify_native_compile(cargo.replace(b'"line_start": 6',b'"line_start": 7'),cargo_err,101),
        lambda:classify_native_host(host_old.replace(NATIVE_CONTROL.encode(),b"absent"),b"",0,"red"),
        lambda:classify_native_host(host_new.replace(b"payload_cap=true",b"payload_cap=false"),b"",0,"green"),
        lambda:classify_node(old,0,"red"),
        lambda:classify_node(old.replace(b"# skipped 0",b"# skipped 1"),1,"red"),
        lambda:classify_node(old.replace(SENTINEL.encode(),b"Unrelated"),1,"red"),
        lambda:classify_node(old.replace(b'"publicType":"undefined"',b'"publicType":"function"'),1,"red"),
        lambda:classify_node(old.replace(b'"unchanged":true',b'"unchanged":false'),1,"red"),
        lambda:classify_node(old.replace(b'"primitiveSha256":"' + b'a'*64+b'"',b'"primitiveSha256":"bad"'),1,"red"),
        lambda:classify_node(old.replace(b'"rawType":"undefined"',b'"rawType":"undefined","rawType":"undefined"'),1,"red"),
        lambda:classify_node(new,0,"green",None),
        lambda:classify_node(new.replace(b'"invalidJsRawCalls":0',b'"invalidJsRawCalls":1'),0,"green",a),
        lambda:classify_node(new.replace(b'"rawPacketExact":true',b'"rawPacketExact":false'),0,"green",a),
        lambda:classify_node(new.replace(b'"distinctId":true',b'"distinctId":1'),0,"green",a),
        lambda:classify_node(new.replace(b'"sha256":"'+b'1'*64+b'"',b'"sha256":"'+b'9'*64+b'"'),0,"green",a),
        lambda:classify_types(ty+ty,2,"red"),
        lambda:classify_types(ty.replace(b"TS2339",b"TS2345"),2,"red"),
        lambda:classify_types(b"warning",0,"green"),
    ]
    for i,probe in enumerate(negatives):
        try:probe()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError("pure parser negative passed "+str(i))
    print("SYNTHETIC ONLY: 7 positive / 20 negative parser controls")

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
    exit_bytes=a.exit_file.read_bytes();need(re.fullmatch(rb"(?:0|1|2|101)\n",exit_bytes) is not None,"exact exit file")
    rc=int(exit_bytes);raw=a.log.read_bytes();stderr=a.stderr.read_bytes()
    prior=json.loads(a.prior.read_text(),object_pairs_hook=unique) if a.prior else None
    if a.kind=="native-compile":
        need(a.mode=="red","native compile guard old only");result=classify_native_compile(raw,stderr,rc)
    elif a.kind=="native-host":
        result=classify_native_host(raw,stderr,rc,a.mode)
    else:
        need(stderr==b"","separate native-backed Node/TS stderr not empty")
        result=classify_node(raw,rc,a.mode,prior) if a.kind=="node" else classify_types(raw,rc,a.mode)
    result["exitSha256"]=sha(exit_bytes);result["stderrSha256"]=sha(stderr);result["stderrBytes"]=len(stderr)
    need(not a.receipt.exists(),"refuse overwrite raw receipt")
    a.receipt.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(result["classification"])

if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError) as exc:
        print("R66 inconclusive / rejected: "+str(exc),file=sys.stderr);sys.exit(1)
