import json,re
NATIVE_POS=["r38_gltf_default_material_legacy_asset_and_obj_defaults_unchanged","r38_gltf_default_material_explicit_empty_and_nondefault_controls","r38_gltf_default_material_explicit_pbr_frame_and_export_control"]
NATIVE_RED={"r38_gltf_default_material_json_omission_matches_empty":["JSON glTF omitted material used native defaults","left: [0.0, 0.55]","right: [1.0, 1.0]"],"r38_gltf_default_material_glb_omission_matches_empty":["GLB omitted material used native defaults","left: [0.0, 0.55]","right: [1.0, 1.0]"],"r38_gltf_default_material_parsed_omission_matches_empty":["filter-aware parsed glTF omitted material used native defaults","left: [0.0, 0.55]","right: [1.0, 1.0]"],"r38_gltf_default_material_omitted_pbr_frame_matches_empty":["glTF implicit material changed covered CPU PBR frame at pixel <index>; omitted [R,G,B,255]; empty [R,G,B,255]","Actual fixture same depth arrays, first differing pixel checked covered by both and alpha255; guard require distinct tuple, valid pixel index 0..5102, named panic. Do not force assumed numeric pixel."],"r38_gltf_default_material_omitted_export_matches_empty":["glTF implicit material became incorrect authored GLB factors","left: [0.0, 0.55]","right: [1.0, 1.0]"]}
NATIVE_ALL=set(NATIVE_POS)|set(NATIVE_RED)
RAW_POS=["R38 base CPU raw entry still has no asset-model ABI","R38 raw asset entry explicit empty and nondefault material controls"]
RAW_RED=["R38 raw asset entry JSON omitted material matches explicit empty","R38 raw asset entry GLB omitted material matches explicit empty"]
RAW_ALL=set(RAW_POS)|set(RAW_RED)
TARGET="r38_gltf_default_material"

def require(value,why):
    if not value:
        raise ValueError(why)

def exact_names(rows,names):
    n=[row[0] for row in rows]
    return len(n)==len(names) and len(set(n))==len(names) and set(n)==set(names)

def classify_native(log,rc):
    try:
        require(rc in (0,101),"unexpected native exit")
        require(len(re.findall(r"(?m)^\s*Running tests/"+TARGET+r"\.rs \([^\n]+\)\s*$",log))==1,"exact native harness")
        require(len(re.findall(r"(?m)^running 8 tests\s*$",log))==1,"eight native test inventory")
        rows=re.findall(r"(?m)^test (\w+) \.\.\. (ok|FAILED|ignored)\s*$",log)
        require(exact_names(rows,NATIVE_ALL),"exact eight native rows")
        states=dict(rows)
        require(all(states[n]=="ok" for n in NATIVE_POS),"three positive native controls")
        require("could not compile" not in log and not re.search(r"(?m)^error(?:\[E\d+\])?: (?!test failed, to rerun pass `-p tria --test "+TARGET+r"`\s*$)",log),"no compile/setup error")
        require(log.count("test result: ")==1,"one native harness summary")
        if rc==0:
            require(all(v=="ok" for v in states.values()) and log.count("test result: ok. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;")==1 and "panicked at " not in log,"exact native no-gap")
            return {"status":"observed_no_gap","exit":rc,"rows":rows}
        require(all(states[n]=="FAILED" for n in NATIVE_RED),"five intended native failures")
        require(log.count("test result: FAILED. 3 passed; 5 failed; 0 ignored; 0 measured; 0 filtered out;")==1,"exact native red summary")
        require(log.count("panicked at ")==5,"five exact native panics")
        blocks=re.findall(r"(?ms)^---- (r38_gltf_default_material_\w+) stdout ----\s*\n(.*?)(?=^---- r38_gltf_default_material_\w+ stdout ----|^failures:\s*$|\Z)",log)
        require(exact_names(blocks,NATIVE_RED),"five named native blocks")
        pixel=None
        for name,block in blocks:
            require(len(re.findall(r"(?m)^thread '"+re.escape(name)+r"'[^\r\n]* panicked at crates/tria/tests/"+TARGET+r"\.rs:\d+:\d+:\s*$",block))==1,name+" exact fixture panic")
            if name.endswith("_omitted_pbr_frame_matches_empty"):
                hits=re.findall(r"(?m)^glTF implicit material changed covered CPU PBR frame at pixel (\d+); omitted \[(\d+), (\d+), (\d+), (\d+)\]; empty \[(\d+), (\d+), (\d+), (\d+)\]\s*$",block)
                require(len(hits)==1,"exact covered CPU pixel sentinel")
                i,*rgba=map(int,hits[0])
                a,b=rgba[:4],rgba[4:]
                require(0<=i<81*63 and all(0<=v<=255 for v in rgba) and a[3]==b[3]==255 and a!=b,"opaque same-geometry CPU pixel must differ")
                pixel={"index":i,"omitted":a,"empty":b}
            else:
                marker,left,right=NATIVE_RED[name]
                require(len(re.findall(r"(?m)^assertion `left == right` failed: "+re.escape(marker)+r"\s*$",block))==1,name+" exact factor assertion")
                require(len(re.findall(r"(?m)^\s*"+re.escape(left)+r"\s*$",block))==1,name+" exact native default factors")
                require(len(re.findall(r"(?m)^\s*"+re.escape(right)+r"\s*$",block))==1,name+" exact glTF default factors")
        require(pixel is not None,"actual CPU differential pixel")
        failures=re.findall(r"(?m)^ {4}(r38_gltf_default_material_\w+)\s*$",log)
        require(len(failures)==5 and set(failures)==set(NATIVE_RED),"exact native harness failure list")
        require(log.count("error: test failed, to rerun pass `-p tria --test "+TARGET+"`")==1,"exact Cargo failure footer")
        return {"status":"confirmed_guarded_red","exit":rc,"rows":rows,"pixelEvidence":pixel}
    except Exception as e:
        return {"status":"inconclusive","exit":rc,"reason":str(e)}

def classify_raw(log,rc):
    try:
        require(rc in (0,1),"unexpected Node exit")
        require(len(re.findall(r"(?m)^TAP version 13\s*$",log))==1,"exact TAP reporter")
        rows=[(n.strip(),state,int(i)) for state,i,n in re.findall(r"(?m)^(ok|not ok) (\d+) - (R38 [^\n]+)\s*$",log)]
        require(exact_names(rows,RAW_ALL) and [r[2] for r in rows]==[1,2,3,4],"exact four TAP rows")
        states={name:state for name,state,_ in rows}
        require(all(states[n]=="ok" for n in RAW_POS),"two raw controls")
        require(len(re.findall(r"(?m)^1\.\.4\s*$",log))==1,"exact TAP plan")
        def count(label,n):
            require(len(re.findall(r"(?m)^# "+label+" "+str(n)+r"\s*$",log))==1,"exact TAP "+label)
        for key,num in [("tests",4),("suites",0),("cancelled",0),("skipped",0),("todo",0)]:
            count(key,num)
        # The --test child runner prefixes stdout with '# '; direct Node TAP
        # synthetic exercises may leave stdout unprefixed. Both are exact
        # machine-readable reporter receipts, not generic error text.
        witness=[json.loads(s) for s in re.findall(r"(?m)^(?:# )?R38 raw default material witness (\{[^\n]+\})\s*$",log)]
        require(len(witness)==2 and sorted(v["route"] for v in witness)==["GLB","JSON"],"one raw material receipt per route")
        require(all(set(v)=={"route","actual","reference"} and v["reference"]==[1,1] for v in witness),"exact explicit empty factors")
        if rc==0:
            count("pass",4);count("fail",0)
            require(all(v=="ok" for v in states.values()) and all(v["actual"]==[1,1] for v in witness),"raw no-gap exact factors")
            return {"status":"observed_no_gap","exit":rc,"rows":rows,"witness":witness}
        count("pass",2);count("fail",2)
        require(all(states[n]=="not ok" for n in RAW_RED) and all(v["actual"]==[0,0.550000011920929] for v in witness),"exact raw native defaults, both routes")
        blocks=[(n.strip(),b) for n,b in re.findall(r"(?ms)^not ok \d+ - (R38 [^\n]+)\s*\n(.*?)(?=^# Subtest:|^(?:not )?ok \d+ - |^1\.\.4\s*$|\Z)",log)]
        require(exact_names(blocks,RAW_RED),"two exact raw failure blocks")
        for n,b in blocks:
            route="JSON" if " JSON " in n else "GLB"
            require("R38 "+route+" omitted material used native defaults" in b and re.search(r"(?m)^  failureType: ['\"]?testCodeFailure",b) and re.search(r"(?m)^  code: ['\"]?ERR_ASSERTION",b) and re.search(r"(?m)^  operator: ['\"]?deepStrictEqual",b),"exact raw material mismatch "+route)
        return {"status":"confirmed_guarded_red","exit":rc,"rows":rows,"witness":witness}
    except Exception as e:
        return {"status":"inconclusive","exit":rc,"reason":str(e)}
