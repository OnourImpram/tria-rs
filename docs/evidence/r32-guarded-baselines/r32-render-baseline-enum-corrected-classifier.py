import json, pathlib, re, sys
root=pathlib.Path(sys.argv[1])
def require(c,m):
    if not c: raise ValueError(m)
def inventory(rows,expected,label,n):
    actual=[tuple(row[:n]) for row in rows]
    require(len(actual)==len(set(actual)) and set(actual)==expected,label+" inventory")
def classify(kind):
    log=(root/(kind+".log")).read_text(errors="replace")
    rc=int((root/(kind+".exit")).read_text().strip())
    gpu=kind=="gpu"; modes=("GPU WebGpuFull samples=1","GPU WebGpuFull samples=4","GPU WebGl2Downlevel samples=1") if gpu else ("CPU",)
    shapes=("Line","Point"); alphas=("00000000","3f000000","3f7fbe77","3f800000")
    mode=r"(CPU|GPU (?:WebGpuFull|WebGl2Downlevel) samples=[14])"
    controls=re.findall(r"R32_RAW_BLEND_CONTROL "+mode+r" kind=(Line|Point) overlap=(\d+) opaque_blocked=(\d+) mask_exact=true opaque_blocker_exact=true",log)
    depth=re.findall(r"R32_RAW_BLEND_DEPTH "+mode+r" kind=(Line|Point) alpha_bits=([0-9a-f]{8}) colored=(\d+) debug_diff=(\d+) raw_depth=(\d+|na) tested_depth=(\d+|na) always_depth=(\d+|na)",log)
    order=re.findall(r"R32_RAW_BLEND_ORDER "+mode+r" kind=(Line|Point) raw_near=(true|false) diff=(\d+) reversed_diff=(\d+) actual_depth=(\d+|na) reversed_depth=(\d+|na) center=\[([0-9, ]+)\] reference_center=\[([0-9, ]+)\]",log)
    inventory(controls,{(m,s) for m in modes for s in shapes},"control",2)
    inventory(depth,{(m,s,a) for m in modes for s in shapes for a in alphas},"depth",3)
    inventory(order,{(m,s,n) for m in modes for s in shapes for n in ("true","false")},"order",3)
    require(log.count("R32_RAW_BLEND_CONTROL ")==len(controls) and log.count("R32_RAW_BLEND_DEPTH ")==len(depth) and log.count("R32_RAW_BLEND_ORDER ")==len(order),"malformed/duplicate witness row")
    require(all(int(x[2])>0 and int(x[3])>0 for x in controls),"opaque/MASK/control coverage")
    require(all((int(x[3])==0 if x[2]=="00000000" else int(x[3])>0) for x in depth),"missing visible/invisible alpha control")
    require(all(all(v=="na" for v in x[5:]) if gpu else all(v.isdigit() for v in x[5:]) for x in depth),"depth telemetry type")
    for x in order:
        ref=list(map(int,x[8].split(","))); actual=list(map(int,x[7].split(",")))
        require(len(ref)==len(actual)==4 and all(0<=v<=255 for v in ref+actual) and ref[0]>0 and ref[2]>0 and ref[3]==255,"order overlap reference")
        require(all(v=="na" for v in x[5:7]) if gpu else all(v.isdigit() for v in x[5:7]),"order depth telemetry")
    adapters=re.findall(r"R32_RAW_BLEND_ADAPTER (WebGpuFull|WebGl2Downlevel) samples=([14]) hdr=(\S+) (.*)",log)
    if gpu:
        inventory(adapters,{("WebGpuFull","1"),("WebGpuFull","4"),("WebGl2Downlevel","1")},"adapter",2)
        require(log.count("R32_RAW_BLEND_ADAPTER ")==3 and all("device_type: Cpu" in x[3] and "backend: Vulkan" in x[3] and "llvmpipe" in x[3].lower() for x in adapters),"not strict software Vulkan")
    else: require(not adapters,"unexpected CPU adapter")
    marker="R32_RAW_BLEND_CONTRACT_RED"
    if rc==0:
        require(re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out",log) and marker not in log,"unexpected passing test count")
        require(all(int(x[4])==0 and (gpu or all(v=="0" for v in x[5:])) for x in depth),"depth contract not green")
        require(all(int(x[3])==int(x[4])==0 and (gpu or x[5]==x[6]=="0") for x in order),"order contract not green")
        status="observed_no_gap"
    else:
        require(rc==101 and log.count(marker)==1 and len(re.findall(r"\bpanicked at\b",log))==1,"not exact guarded native contract panic")
        require(re.search(r"test result: FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; 1 filtered out",log),"wrong Rust counts")
        require(re.search(r"(?m)^\s+"+kind+r"_raw_blend_depth_and_order\s*$",log),"wrong failing test")
        if gpu:
            require(all(int(x[4])>0 for x in depth if x[2]=="00000000"),"not all invisible occlusion cases red")
            require(all((int(x[3])>0 and int(x[4])>0) if x[2]=="true" else (x[3]==x[4]=="0") for x in order),"near/far order pattern not guarded")
        else:
            require(all(x[4]=="0" and all(v=="0" for v in x[5:]) for x in depth if x[2] in ("00000000","3f000000")),"CPU alpha0/.5 positive control")
            require(all(int(x[4])>0 and all(int(v)>0 for v in x[5:]) for x in depth if x[2]=="3f800000"),"CPU alpha1 red absent")
            require(all(x[3]==x[4]==x[5]==x[6]=="0" for x in order),"CPU order positive control")
        status="confirmed_guarded_red"
    return {"status":status,"exit":rc,"controls":controls,"depth":depth,"order":order,"adapters":adapters}
results={}
for kind in ("cpu","gpu"):
    try: results[kind]=classify(kind)
    except Exception as err: results[kind]={"status":"inconclusive","reason":str(err)}
(root/"render-classification.json").write_text(json.dumps(results,indent=2)+"\n")
print(json.dumps(results,indent=2))
sys.exit(1 if any(x["status"]=="inconclusive" for x in results.values()) else 0)
