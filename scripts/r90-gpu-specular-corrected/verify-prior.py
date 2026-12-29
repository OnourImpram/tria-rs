#!/usr/bin/env python3
"""Exact prior R90 old-to-current corrected raw and chronology join."""
import hashlib,json,re,sys
from pathlib import Path
def need(v,m):
    if not v:raise AssertionError(m)
def rec(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON "+k)
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite")))
def main():
    need(len(sys.argv)==2,"proof directory")
    p=Path(sys.argv[1]).resolve();owner=Path(__file__).resolve().parent
    origin=strict((owner/"prior-r90-origin.json").read_bytes())
    need(origin["schema"]=="tria-r90-native-gpu-admitted-old-actual-v1"and (origin["run"],origin["job"],origin["artifact"],origin["conclusion"])==(52430028003,162187111409,18107370222,"success")
         and origin["helper"]=="95bb09de5fedb899f2e64a73682ed707231e07da"and origin["helperTree"]=="a759c33368818ab43eb30d79571332b5d26b06a1"
         and origin["canonical"]=="5337bb2ba821b8ea66cd0ee1fd8272f80459ac28"and origin["canonicalTree"]=="73d5fac380054c2809fd7327fca0712e61f3ec82"
         and origin["original"]=={"bytes":319095,"sha256":"e88ee934ed8ac7766147ed6b1cfd95e2ae0ade64b18e1c863dd40c3dfc5ff64c","members":613,"manifest":612}
         and origin["independent"]=={"bytes":203320,"sha256":"3040828b8dcccf83280b1e9d89f7e04cff657daf25f0e81a0243ec66fd17e28c"},"exact independently admitted old origin")
    ob=(owner/"prior-r90-old-primary.json").read_bytes();om=(owner/"prior-r90-runtime-markers.txt").read_bytes();ort=(owner/"prior-r90-retained-r89-receipt.json").read_bytes();orx=(owner/"prior-r90-retained-cross-receipt.json").read_bytes()
    need(rec(ob)==origin["oldPrimary"]=={"bytes":50473,"sha256":"a0a88ff2babb5b9a5b4f9828ffae1d635d75d4e6bc0928496409e8ab5ad9b8b3"} and {**rec(om),"count":len(om.splitlines())}==origin["oldMarkers"]=={"bytes":13840,"sha256":"e3052c68e445a4065acf821afca4261deaac8ce8448906c73c8378097c54e35d","count":125}
        and rec(ort)==origin["oldRetained"]=={"bytes":46378,"sha256":"7af321eacbdd694a67288e1b25a0f427f9c8ecf3fff674f2660f90fcf8c961a6"}and rec(orx)==origin["oldRetainedCross"]=={"bytes":44490,"sha256":"8b2c01548eb518d31b0a96880c5bcf0cd1cb36367a1b11dd47dacccbb38e935f"},"exact prior raw receipts and actual ordered markers")
    o=strict(ob);v=strict((p/"primary-guard.log").read_bytes())
    need(o["schema"]==v["schema"]=="tria-r90-native-gpu-specular-maps-actual-v1" and o["phase"]=="old"and v["phase"]=="corrected"
        and o["compile"]["exit"]==101 and o["runtime"]["exit"]==0 and v["compile"]["exit"]==v["runtime"]["exit"]==0
        and o["completeRawMembers"]==264 and o["completeRawBytes"]==4325376 and v["completeRawMembers"]==350 and v["completeRawBytes"]==5734400
        and o["oldNoCallPairs"]==71 and o["actualTypedDenials"]==0 and v["actualTypedDenials"]==71 and v["oldNoCallPairs"]==0
        and o["oldGapCharts"]==v["oldGapCharts"]==28 and o["healthyCharts"]==v["healthyCharts"]==10
        and o["summary"]==v["summary"]and o["deviceLimits"]==v["deviceLimits"]and o["adapter"]==v["adapter"]and o["official"]==v["official"]and o["prior"]is None
        and v["prior"]=={"receipt":rec(ob),"literalOldRaw":264,"newActualRaw":86},"corrected same adapter/limits/raw summary and old/new actual classifications")
    need(len(o["raw"])==264 and len(v["raw"])==350 and all(v["raw"].get(n)==r for n,r in o["raw"].items())and len(set(v["raw"])-set(o["raw"]))==86,"all264 actual old raw literal and86 new")
    raw=p/"raw";seen={}
    for n,r in sorted(v["raw"].items()):
        q=raw/n;need(q.is_file() and not q.is_symlink()and q.resolve()==q and rec(q.read_bytes())==r,"direct complete corrected raw "+n);seen[n]=r
    need(set(seen)=={q.relative_to(raw).as_posix()for q in raw.rglob("*")if q.is_file()},"full complete corrected raw universe")
    # Independent exact ordered old→desired chronology with precisely the
    # new API observations and 2 group / 2 recovery witnesses.
    expected=[];groups=0;recoveries=0;typed=0
    for l in om.decode().splitlines():
        mode=re.search(r" mode=(full1|full4|tier1) ",l)
        if l.startswith("R90_CHART ")and " name=group-physical "in l:
            need(mode is not None,"group mode");expected.append(f"R90_GROUP mode={mode.group(1)} ordinary_draws=1 mapped_draws=4 visible=4 triangles=8 unique_source_uploads=2 repeated_uploads=0 reversed_exact=true");groups+=1
        if l.startswith("R90_DENIAL "):
            k=re.fullmatch(r"(R90_DENIAL mode=(?:full1|full4|tier1) name=[a-z0-9-]+ expected=([A-Za-z]+) ordinal=[^ ]+ slot=[^ ]+) observed=not-called unchanged=true",l)
            need(k is not None,"exact historical no-call witness");expected.append(f"{k.group(1)} observed={k.group(2)} unchanged=true");typed+=1
            if " name=consumed-backend "in l:
                need(mode is not None,"recovery mode");expected.append(f"R90_RECOVERY mode={mode.group(1)} actual_mapped=true baked_exact=true");recoveries+=1
            continue
        if l.startswith("R90_CHART "):
            need(l.endswith(" actual_mapped=false"),"old chart no-call");l=l.removesuffix("false")+"true"
        elif l.startswith("R90_EMPTY "):
            need(l.endswith(" actual_empty=false"),"old empty no-call");l=l.removesuffix("false")+"true"
        elif l.startswith("R90_SHARED_CAP "):
            need(l.endswith(" upload_observed=not-called repeated_uploads=not-called"),"old shared Arc marker")
            l=l.removesuffix(" upload_observed=not-called repeated_uploads=not-called")+" upload_observed=1 repeated_uploads=0"
        elif l.startswith("R90_TERMINAL "):
            need(l=="R90_TERMINAL desired=false charts=38 intended=28 healthy=10 denials=71","exact old terminal");l=l.replace("desired=false","desired=true",1)
        expected.append(l)
    run=(p/"runtime.log").read_bytes();now=[l for l in run.decode().splitlines()if l.startswith("R90_")]
    need((groups,recoveries,typed)==(2,2,71)and len(expected)==129 and now==expected,"all125 transformed plus four new actual ordered chronology")
    # R89 current controls must equal the earlier independently admitted R90
    # old run and the earlier R89 actual original; both prior anchors retained.
    oldr=strict(ort);newr=strict((p/"retained-r89-guard.log").read_bytes())
    oldx=strict(orx);newx=strict((p/"retained-cross-guard.log").read_bytes())
    for k in ("raw","completeRawMembers","completeRawBytes","typedActualDenials","summary","adapter","official","prior"):
        need(oldr[k]==newr[k],"current retained R89 exact earlier old-run "+k)
    for k in ("actualRaw","actualLiteral","actualBytes","actualTyped","actualAdapter","actualRuntimeMarkers"):
        need(oldx[k]==newx[k],"current retained R89 exact earlier cross "+k)
    for label,test in (("private-shader","specular_maps::tests::r90_specular_shader_private_binding_scope"),("private-admission","specular_maps::tests::r90_specular_admission_limits_and_uv")):
        log=(p/(label+".log")).read_bytes().decode()
        need((p/(label+".exit")).read_bytes()==(p/(label+"-tee.exit")).read_bytes()==b"0\n"
            and re.findall(r"(?m)^running (\d+) tests?\s*$",log)==["1"]
            and re.findall(r"(?m)^test (.+) \.\.\. ok$",log)==[test]
            and log.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,
            "actual genuine named supplemental private test "+label)
    print(json.dumps({"schema":"tria-r90-gpu-corrected-prior-actual-join-v1","origin":origin,"actualRaw":seen,"actualLiteralOld":264,"actualNew":86,"actualComplete":350,"actualTyped":71,"actualMarkers":rec(("\n".join(now)+"\n").encode()),"actualMarkerCount":129,"actualGroup":2,"actualRecovery":2,"retainedR89ActualLiteral":270,"retainedR89Typed":57,"retainedR89Markers":98,"actualPrivate":2,"actualAdapter":v["adapter"],"scope":"Current same pinned software Vulkan adapter actual full raw and previous old/adjacent controls. No physical performance claim."},sort_keys=True,indent=2))
if __name__=="__main__":main()
