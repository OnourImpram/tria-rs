#!/usr/bin/env python3
"""Exact prospective R68 old/new native and public Node/TAP guard.

Use only independently authored render controls, exact missing-method diagnostics
and literal marker shapes. A synthetic self-test is not product runtime proof.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ENTRY="GPU-capable CPU"
ENTRIES=("CPU",ENTRY)
MARKER="# R68_TEXTURE_COLORSPACE "
SENTINEL="R68_TEXTURE_COLORSPACE_REQUIRED"
NAMES=("r68_texture_colorspace_legacy_controls","r68_texture_colorspace_native_same_id_shared_color_views",
       "r68_texture_colorspace_native_data_slot_admission","r68_texture_colorspace_native_storage_denials_and_alpha")
CONTROL="R68_RAW_TEXTURE_COLORSPACE_CONTROL native_reinterpret=true analytic_srgb_linear=true shared_rgba=true legacy_clone_update=true data_slot_admission=true compressed_mips_healthy=true"
NATIVE_MARKERS=(
 "R68_RAW_TEXTURE_COLORSPACE same_id=true immutable_rgba=true hidden_uv_levelzero=true color_slots_rebound=5 no_op_outer_material_exact=true prior_arcs_exact=true peer_unchanged=true roundtrip_release=true",
 "R68_RAW_TEXTURE_COLORSPACE data_slots_individually_denied=3 unbound_materials_count=true linear_noop=true atomic=true prior_admission_retained=true color_retag_after_release=true",
 "R68_RAW_TEXTURE_COLORSPACE storage_denials=8 compressed_both_tags=true mipped_both_tags=true stale_invalid_atomic=true no_id_consumption=true nonuniform_alpha_exact=true unbound_retag=true",
)
TITLES=("existing color encoding clone and data-slot controls",
        "same-ID reinterpretation keeps shared color slots and peer isolated",
        "malformed raw and data-slot color admission is atomic")
ASSET_TITLES=("existing imported complementary emissive sampler reference",
             "imported emissive retag preserves sampler selector and live owner")
S=[[128,64,192,255],[32,160,96,255]]
L=[[188,137,225,255],[99,208,165,255]]
B=[0,0,0,255]
HEX=re.compile(r"[0-9a-f]{64}")
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def exact(a,b):
    # Distinguish JSON booleans from numerically equal integers.
    return json.dumps(a,sort_keys=True,separators=(",",":"))==json.dumps(b,sort_keys=True,separators=(",",":"))


def unique(items):
    d={}
    for k,v in items:
        need(k not in d,"duplicate JSON key")
        d[k]=v
    return d


def capture(x,colors):
    need(type(x) is dict and set(x)=={"sha256","probes"} and type(x["sha256"]) is str and
         HEX.fullmatch(x["sha256"]) and exact(x["probes"],colors),"analytic probes / complete frame digest")


def gold(x,asset=False):
    colors=({"before":list(reversed(S)),"linear":list(reversed(L)),"wrong":L}
            if asset else {"before":S*3,"selected":L*2+S,"peer":S*2+L,"both":L*3,"retired":[B]*4+L})
    need(type(x) is dict and set(x)==set(colors),"exact reference inventory")
    for n,c in colors.items():
        capture(x[n],c)
    need(len({v["sha256"] for v in x.values()})==len(colors),"nonvacuous different full reference frames")


def absent(entry,case,g):
    return {"entry":entry,"case":case+"-absent","gold":g,"publicType":"undefined","rawType":"undefined",
            "unchanged":True,"errorClass":"TypeError"}


def core(entry,g,mode):
    control={"entry":entry,"case":"control","gold":g,"legacyCloneUpdate":True,"authoredColorReferences":True,
             "dataSlotAdmission":3,"explicitRebindHealthy":True,"ownedReadback":True}
    if mode=="red":
        return [control,absent(entry,"independent",g),absent(entry,"denials",g)]
    return [control,
        {"entry":entry,"case":"independent","gold":g,"returnsThis":True,"sameIdsAndBindings":True,
         "unchangedPixelsAndMetadata":True,"ownedReadback":True,"peerIsolated":True,"noOpExact":True,
         "roundtripAndRelease":True},
        {"entry":entry,"case":"denials","gold":g,"invalidJs":17,"invalidJsRawCalls":0,"colorCoercions":0,
         "staleNativeCalls":2,"dataSlotDenials":3,"unboundLinearNoops":3,"postReleaseColorRetag":True,
         "priorAdmissionRetained":True,"rawPacketExact":True,"noIdConsumption":True,
         "disposedRawCalls":0,"unrelatedOwnerHealthy":True}]


def imported(g,mode):
    control={"entry":ENTRY,"case":"imported-control","gold":g,"complementarySelector":True,"explicitLevelZero":True,
             "legacyCloneHealthy":True,"ordinaryRecreationLosesExplicitLevelZero":True,"bakedReferencesExact":True}
    if mode=="red":
        return [control,absent(ENTRY,"imported",g)]
    return [control,{"entry":ENTRY,"case":"imported","gold":g,"hiddenComplementarySelector":True,
        "explicitLevelZeroPreserved":True,"sourcePixelsExact":True,"noAutomaticRebind":True,"peerIsolated":True,
        "modelRetiredOriginal":True,"retainedCloneLifetime":True,"fullReferenceExact":True}]


def titles():
    return [(entry+": R68 "+name,i==0) for entry in ENTRIES for i,name in enumerate(TITLES)]+[
        (ENTRY+": R68 "+name,i==0) for i,name in enumerate(ASSET_TITLES)]


def classify_node(raw,rc,mode,prior=None):
    text=raw.decode("utf-8");lines=text.splitlines()
    need(lines and lines[0]=="TAP version 13" and lines.count("1..8")==1,"exact TAP8")
    passed=3 if mode=="red" else 8
    need(rc==(1 if mode=="red" else 0),"actual Node exit")
    for k,n in (("tests",8),("suites",0),("pass",passed),("fail",8-passed),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",text,re.M)==[str(n)],"TAP "+k)
    want=[("ok" if mode=="green" or healthy else "not ok",str(i+1),name)
          for i,(name,healthy) in enumerate(titles())]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",text,re.M)==want,"exact ordered TAP outcomes")
    errors=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",text,re.M|re.S)
    need(len(errors)==8-passed,"exact TAP failure blocks")
    for block in errors:
        rows=block.splitlines()
        need(rows.count("  failureType: 'testCodeFailure'")==1 and rows.count("  code: 'ERR_ASSERTION'")==1 and
             rows.count("  name: 'AssertionError'")==1 and
             [x for x in rows if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"unrelated setup or earlier target failure")
    marked=[s for s in lines if s.startswith(MARKER)]
    need(len(marked)==8,"one raw marker per exact test")
    rows=[json.loads(s[len(MARKER):],object_pairs_hook=unique) for s in marked]
    controls=[]
    for i,entry in enumerate(ENTRIES):
        j=i*3;g=rows[j]["gold"];gold(g)
        need(exact(rows[j:j+3],core(entry,g,mode)),"exact core markers")
        controls.append(rows[j])
    need(exact({k:v for k,v in controls[0].items() if k!="entry"},
               {k:v for k,v in controls[1].items() if k!="entry"}),"base and asset CPU authored references differ")
    g=rows[6]["gold"];gold(g,True)
    need(exact(rows[6:],imported(g,mode)),"exact imported markers")
    controls.append(rows[6])
    if mode=="green":
        need(type(prior) is dict and prior["classification"]==STATUS["red"] and
             prior["tests"]==8 and prior["positive"]==3 and prior["guardedRed"]==5,
             "actual admitted old native-backed guard required")
        need(exact(controls,prior["controls"]),"old independent authored reference changed")
        old=core("CPU",rows[0]["gold"],"red")+core(ENTRY,rows[3]["gold"],"red")+imported(g,"red")
        need(exact(old,prior["witnesses"]),"corrected current gold differs from old actual references")
    return {"classification":STATUS[mode],"rc":rc,"tests":8,"positive":passed,"guardedRed":8-passed,
            "controls":controls,"witnesses":rows,"rawBytes":len(raw),"rawSha256":sha(raw)}


def classify_types(raw,rc,mode):
    text=raw.decode("utf-8")
    if mode=="green":
        need(rc==0 and text=="","strict declarations not clean")
        diagnostic=[]
    else:
        need(rc in (1,2),"ordinary TypeScript exit")
        pat=re.compile(r"(?:.*[/\\])?r68-texture-colorspace\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'setColorSpace' does not exist on type 'Textures'\.")
        msgs=[pat.fullmatch(line) for line in text.splitlines()]
        need(len(msgs)==2 and all(msgs),"exact two missing-method diagnostics")
        found=tuple((int(m.group(1)),int(m.group(2))) for m in msgs)
        need(found==((5,45),(6,49)),"exact positive method source locations")
        diagnostic=[{"line":l,"column":c,"code":"TS2339"} for l,c in found]
    return {"classification":STATUS[mode],"rc":rc,"diagnostics":diagnostic,"rawBytes":len(raw),"rawSha256":sha(raw)}


def classify_native_compile(raw,stderr,rc):
    need(rc==101,"ordinary compiler denial exit")
    rows=[json.loads(line,object_pairs_hook=unique) for line in raw.decode("utf-8").splitlines()]
    need(rows and rows[-1]=={"reason":"build-finished","success":False},"actual terminal compile denial")
    messages=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    coded=[m for m in messages if m.get("code") is not None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599","one missing-method compiler diagnostic")
    need(len(messages)==1 or (len(messages)==2 and messages[-1].get("code") is None and
         messages[-1]["message"]=="aborting due to 1 previous error"),"unrelated native errors")
    m=coded[0];need("no method named `set_texture_color_space`" in m["message"] and "TriaEngine" in m["message"],"wrong missing raw API")
    span=[p for p in m["spans"] if p["is_primary"]]
    need(len(span)==1 and span[0]["file_name"].replace("\\","/").endswith("src/textures/r68_colorspace_tests.rs") and
         span[0]["line_start"]==span[0]["line_end"]==6,"exact source span")
    e=stderr.decode("utf-8")
    need("could not compile `tria-wasm`" in e and not re.search(r"^error(?!: could not compile)",e,re.M),"ordinary Cargo error")
    return {"classification":STATUS["red"],"rc":rc,"diagnostic":{"code":"E0599","file":span[0]["file_name"],
            "line":6,"message":m["message"]},"stdoutBytes":len(raw),"stdoutSha256":sha(raw),
            "stderrBytes":len(stderr),"stderrSha256":sha(stderr)}


def classify_native_host(raw,stderr,rc,mode):
    need(rc==0,"native healthy/desired runtime failed")
    text=raw.decode("utf-8");count=1 if mode=="red" else 4
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(count)],"native exact summary")
    names=NAMES[:1] if mode=="red" else NAMES
    for n in names:
        need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"named test "+n)
    actual=sorted(re.findall(r"^R68_RAW_TEXTURE_COLORSPACE[^\n]+$",text,re.M))
    need(actual==sorted([CONTROL]+([] if mode=="red" else list(NATIVE_MARKERS))),"exact native markers")
    need(not re.search(r"^error",stderr.decode("utf-8"),re.M),"native host unrelated error")
    return {"classification":"old_healthy_control" if mode=="red" else STATUS["green"],"rc":rc,
            "passed":count,"namedTests":list(names),"markers":actual,"stdoutBytes":len(raw),"stdoutSha256":sha(raw),
            "stderrBytes":len(stderr),"stderrSha256":sha(stderr)}


def synthetic_node(mode):
    def c(d,probes):return {"sha256":d*64,"probes":probes}
    g={"before":c("1",S*3),"selected":c("2",L*2+S),"peer":c("3",S*2+L),"both":c("4",L*3),"retired":c("5",[B]*4+L)}
    a={"before":c("6",list(reversed(S))),"linear":c("7",list(reversed(L))),"wrong":c("8",L)}
    rows=core("CPU",g,mode)+core(ENTRY,g,mode)+imported(a,mode)
    out=["TAP version 13"]
    for i,((name,healthy),row) in enumerate(zip(titles(),rows),1):
        red=mode=="red" and not healthy
        out.extend([MARKER+json.dumps(row,separators=(",",":")),("not ok" if red else "ok")+" "+str(i)+" - "+name,"  ---","  duration_ms: 1"])
        if red:out.extend(["  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'"])
        out.append("  ...")
    passed=3 if mode=="red" else 8
    out.extend(["1..8","# tests 8","# suites 0","# pass "+str(passed),"# fail "+str(8-passed),"# cancelled 0","# skipped 0","# todo 0","# duration_ms 10"])
    return ("\n".join(out)+"\n").encode()


def self_test():
    old=synthetic_node("red");new=synthetic_node("green")
    prior=classify_node(old,1,"red");need(prior["positive"]==3 and classify_node(new,0,"green",prior)["positive"]==8,"synthetic node controls")
    ty=("\n".join(f"r68-texture-colorspace.types.ts({l},{c}): error TS2339: Property 'setColorSpace' does not exist on type 'Textures'." for l,c in ((5,45),(6,49)))+"\n").encode()
    need(len(classify_types(ty,2,"red")["diagnostics"])==2 and not classify_types(b"",0,"green")["diagnostics"],"synthetic type controls")
    msg={"level":"error","code":{"code":"E0599"},"message":"no method named `set_texture_color_space` found for mutable reference `&mut TriaEngine` in the current scope",
         "spans":[{"file_name":"src/textures/r68_colorspace_tests.rs","is_primary":True,"line_start":6,"line_end":6}]}
    cargo=(json.dumps({"reason":"compiler-message","message":msg})+"\n"+json.dumps({"reason":"build-finished","success":False})+"\n").encode()
    err=b"error: could not compile `tria-wasm` (lib test) due to 1 previous error\n"
    need(classify_native_compile(cargo,err,101)["diagnostic"]["code"]=="E0599","synthetic compile")
    def host(mode):
        names=NAMES[:1] if mode=="red" else NAMES
        marker=[CONTROL]+([] if mode=="red" else list(NATIVE_MARKERS))
        return ("\n".join([*marker,*["test textures::"+n+" ... ok" for n in names],f"test result: ok. {len(names)} passed; 0 failed; 0 ignored; 0 measured; 100 filtered out; finished in 0.01s"])+"\n").encode()
    h0,h1=host("red"),host("green")
    need(classify_native_host(h0,b"",0,"red")["passed"]==1 and classify_native_host(h1,b"",0,"green")["passed"]==4,"synthetic native host")
    bad=[
        lambda:classify_node(old,0,"red"),
        lambda:classify_node(old.replace(SENTINEL.encode(),b"network failed"),1,"red"),
        lambda:classify_node(old.replace(b'"rawType":"undefined"',b'"rawType":"function"'),1,"red"),
        lambda:classify_node(old.replace(b'"rawType":"undefined"',b'"rawType":"undefined","rawType":"undefined"'),1,"red"),
        lambda:classify_node(old.replace(b'"unchanged":true',b'"unchanged":false'),1,"red"),
        lambda:classify_node(old.replace(b'[128,64,192,255]',b'[0,64,192,255]'),1,"red"),
        lambda:classify_node(new,0,"green"),
        lambda:classify_node(new.replace(b'"dataSlotDenials":3',b'"dataSlotDenials":2'),0,"green",prior),
        lambda:classify_node(new.replace(b'"hiddenComplementarySelector":true',b'"hiddenComplementarySelector":false'),0,"green",prior),
        lambda:classify_node(new.replace(b'"colorCoercions":0',b'"colorCoercions":1'),0,"green",prior),
        lambda:classify_node(new.replace(b'"noOpExact":true',b'"noOpExact":1'),0,"green",prior),
        lambda:classify_node(new.replace(b'"sha256":"'+b'1'*64+b'"',b'"sha256":"'+b'9'*64+b'"'),0,"green",prior),
        lambda:classify_node(new.replace(b"# todo 0",b"# todo 1"),0,"green",prior),
        lambda:classify_types(ty.replace(b"TS2339",b"TS2345"),2,"red"),
        lambda:classify_types(ty+ty,2,"red"),lambda:classify_types(b"warning",0,"green"),
        lambda:classify_native_compile(cargo.replace(b"E0599",b"E0609"),err,101),
        lambda:classify_native_compile(cargo,err,0),
        lambda:classify_native_compile(cargo.replace(b'"line_start": 6',b'"line_start": 7'),err,101),
        lambda:classify_native_host(h0.replace(CONTROL.encode(),b"other"),b"",0,"red"),
        lambda:classify_native_host(h1.replace(b"color_slots_rebound=5",b"color_slots_rebound=4"),b"",0,"green"),
        lambda:classify_native_host(h1.replace(b"unbound_materials_count=true",b"unbound_materials_count=false"),b"",0,"green"),
    ]
    for i,probe in enumerate(bad):
        try:probe()
        except (ValueError,KeyError,TypeError):continue
        raise AssertionError("bad synthetic guard accepted "+str(i))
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
    exit_bytes=a.exit_file.read_bytes();need(re.fullmatch(rb"(?:0|1|2|101)\n",exit_bytes) is not None,"exact exit file")
    rc=int(exit_bytes);raw=a.log.read_bytes();stderr=a.stderr.read_bytes()
    prior=json.loads(a.prior.read_text(),object_pairs_hook=unique) if a.prior else None
    if a.kind=="native-compile":
        need(a.mode=="red","native compile guard old only");result=classify_native_compile(raw,stderr,rc)
    elif a.kind=="native-host":result=classify_native_host(raw,stderr,rc,a.mode)
    else:
        need(stderr==b"","separate Node/TypeScript stderr not empty")
        result=classify_node(raw,rc,a.mode,prior) if a.kind=="node" else classify_types(raw,rc,a.mode)
    result["exitSha256"]=sha(exit_bytes);result["stderrSha256"]=sha(stderr);result["stderrBytes"]=len(stderr)
    need(not a.receipt.exists(),"refuse overwrite raw receipt")
    a.receipt.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(result["classification"])


if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError) as err:
        print("R68 inconclusive / rejected: "+str(err),file=sys.stderr);sys.exit(1)
