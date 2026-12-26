#!/usr/bin/env python3
"""Strict R70 native opt-in transparency evidence; independent full pixels."""
import argparse, hashlib, json, pathlib, re, struct
P=pathlib.Path
def need(v,m):
    if not v: raise AssertionError(m)
def sha(v): return hashlib.sha256(v).hexdigest()
def digest(lines): return sha("\n".join(lines).encode())
def canonical(v): return sha(json.dumps(v,sort_keys=True,separators=(",",":")).encode())
# (case, layout, camera shift for GPU, expected explicit status)
CASES=[
 ("axis","cross",0,"applied"),("rotated-translated","cross",0,"applied"),
 ("jitter","cross",1,"applied"),("centered","center",0,"applied"),
 ("depth-tie-offaxis","offtie",0,"applied"),("equal-metrics-tie","equaltie",0,"applied"),
 ("opaque-mask-cover","mask",0,"applied"),("combined-only","cross",0,"unsupported-camera"),
 ("compensated-nonrigid","cross",0,"unsupported-camera"),("optical-mixed","cross",0,"unsupported-group"),
 ("posed-mixed","cross",0,"unsupported-group"),("point-mixed","cross",0,"unsupported-group"),
 ("custom-mixed","cross",0,"unsupported-group"),("hidden-custom","cross",0,"applied"),
 ("empty","empty",0,"no-transparent")]
ORDERS=("blue-red","red-blue")
CPU_MODES=("cpu-direct","cpu-stage")
GPU_MODES=("full1","full4","downlevel1")
ARMS=("default","request","repeat","legacy-ref","view-ref")
BLACK=(0,0,0,255)
# Integer rectangles, independent of Rust mesh generation or rendering.
def shape(layout):
    if layout=="empty":return None,None
    if layout=="equaltie":return (16,22,40,42),(24,22,48,42)
    return (12,22,42,42),(20,22,44,42) if layout=="center" else (34,22,58,42)
def inside(r,x,y): return r is not None and r[0]<=x<r[2] and r[1]<=y<r[3]
def colors(layout,order):
    if layout=="center": return True,True
    if layout=="equaltie":return order=="blue-red",order=="blue-red"
    if layout=="offtie":return False,order=="blue-red"
    return False,True
def literal(layout,last_red,shift):
    a,b=shape(layout); result=[]
    for y in range(64):
        for x0 in range(64):
            x=x0-shift
            if layout=="mask" and inside((36,28,40,36),x,y):
                rgb=(0,255,0,255)
            elif inside(a,x,y) and inside(b,x,y):
                rgb=(188,0,137,255) if last_red else (137,0,188,255)
            elif inside(a,x,y):rgb=(0,0,188,255)
            elif inside(b,x,y):rgb=(188,0,0,255)
            else:rgb=BLACK
            result.append(rgb)
    return result
def check_ref(raw,expected,name):
    need(len(raw)==16384,"whole RGBA buffer "+name)
    for i,p in enumerate(expected):
        for actual,code in zip(raw[4*i:4*i+4],p):
            need(abs(actual-code)<=(1 if code in (137,188) else 0),"analytic independent RGBA "+name+" pixel "+str(i))
def pixel_diff(a,b):
    need(len(a)==len(b)==16384,"whole RGBA lengths")
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,16384,4))
def depth_literal(layout,reference=False):
    a,b=shape(layout)
    return b"".join(struct.pack("<f",0.75 if reference and (inside(a,x,y) or inside(b,x,y))
          else 0.5 if not reference and layout=="mask" and inside((36,28,40,36),x,y)
          else 1.) for y in range(64) for x in range(64))
def rows():
    return [(m,c,o) for m in CPU_MODES for c in (CASES if m=="cpu-direct" else [CASES[i] for i in (0,3,4)]) for o in ORDERS]
def gpu_rows():return [(m,c,o) for m in GPU_MODES for c in CASES for o in ORDERS]
def mode_row(mode,case,order,phase):
    name,layout,jitter,admission=case
    old,wanted=colors(layout,order)
    cpu=mode in CPU_MODES
    coverage={"empty":0,"center":640,"equaltie":640}.get(layout,920)
    gap=0 if old==wanted or layout=="empty" else 128 if layout=="mask" else 160
    active=admission=="applied";corrected=phase=="corrected"
    requested=0 if corrected and active else gap
    status=admission if corrected else "legacy"
    sorted_name=lambda last: "none" if layout=="empty" else "blue-red" if last else "red-blue"
    old_order=sorted_name(old) if cpu else "na"
    req_order=sorted_name(wanted if corrected and active else old) if cpu else "na"
    unresolved=int(active and gap>0 and not corrected)
    line=(f"R70_TRANSPARENCY_ROW mode={mode} case={name} insertion={order} status={status} "
          f"active={int(active)} gap={gap} requested_diff={requested} default_diff=0 coverage={coverage} "
          f"old_order={old_order} requested_order={req_order} depth={'exact' if cpu else 'na'} repeat=exact unresolved={unresolved}")
    return line,old,wanted,gap,active,cpu,jitter,coverage,unresolved

def runtime_guard(root,backend,expected_rows,phase):
    text=(root/(backend+".log")).read_text();code=(root/(backend+".exit")).read_text().strip()
    old=phase=="old"
    target=("r70_requested_perspective_transparency_" if phase=="corrected" else "r70_legacy_perspective_transparency_")+backend
    expected_code="101" if old else "0"
    need(code==expected_code,"actual exit "+backend)
    kind="desired" if phase=="corrected" else "legacy"
    need(len(re.findall(r"(?m)^\s*Running tests/r70_perspective_transparency_"+kind+r"\.rs \([^\n]+\)\s*$",text))==1,"actual exact native test binary")
    need(len(re.findall(r"(?m)^running 1 test\s*$",text))==1,"actual named runtime count")
    need(len(re.findall(r"(?m)^test "+re.escape(target)+r" \.\.\. ",text))==1,"exact actual test selector")
    lines=[]
    for line in text.splitlines():
        if "R70_TRANSPARENCY_" in line:
            m=re.fullmatch(r"(?:test "+re.escape(target)+r" \.\.\. )?(R70_TRANSPARENCY_.+)",line)
            need(m is not None,"exact libtest marker framing");lines.append(m[1])
    markers=[];unresolved=0
    for mode,case,order in expected_rows:
        l,*_,u=mode_row(mode,case,order,phase)
        markers.append(l);unresolved+=u
    summary=f"R70_TRANSPARENCY_DONE backend={backend} rows={len(expected_rows)} unresolved={unresolved}"
    expected=markers+[summary]
    adapter_rows=[]
    if backend=="gpu":
        at=0;complete=[]
        for mode,tier,samples in [("full1","WebGpuFull",1),("full4","WebGpuFull",4),("downlevel1","WebGl2Downlevel",1)]:
            need(at<len(lines),"actual adapter present")
            ad=lines[at];at+=1
            pfx=f"R70_TRANSPARENCY_ADAPTER mode={mode} tier={tier} samples={samples} hdr=Rgba16Float AdapterInfo {{"
            need(ad.startswith(pfx) and ad.endswith("}") and "llvmpipe" in ad.lower()
                 and "device_type: Cpu" in ad and "backend: Vulkan" in ad,"exact real Vulkan software adapter "+mode)
            adapter_rows.append(ad);complete.extend(lines[at:at+30]);at+=30
        need(lines[at:]==[summary],"exact GPU terminal chronology")
        need(complete==markers,"exact ordered GPU rows")
    else:need(lines==expected,"exact ordered CPU rows")
    if old:
        count=14 if backend=="cpu" else 33
        need(unresolved==count,"exact predicted genuine old gap count")
        need(text.count("R70 explicit perspective view-depth ordering is absent")==1,"only intended missing-capability terminal")
        need(re.search(r"(?m)^\s*left: "+str(count)+r"\s*$",text) and re.search(r"(?m)^\s*right: 0\s*$",text),"exact terminal expected old gap assertion")
        need(len(re.findall(r"(?m)^test result: FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; 1 filtered out; finished in .+$",text))==1,"actual intended failed summary")
        need(text.count("panicked at")==1 and not re.search(r"(?m)^error\[E",text),"no unrelated panic/compiler error")
    else:
        need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in .+$",text))==1,"actual retained/corrected green summary")
        need("panicked at" not in text and not re.search(r"(?m)^error",text),"no unrelated diagnostics")
    return {"actual_exit":int(code),"test":target,"rows":len(expected_rows),"unresolved":unresolved,"marker_digest":digest(expected),"adapter_rows":adapter_rows,
            "log_bytes":len(text.encode()),"log_sha256":sha(text.encode())}

def compile_guard(root):
    need((root/"desired-compile.exit").read_text().strip()=="101","actual missing API compile exit")
    stderr=(root/"desired-compile.stderr").read_text()
    need("could not compile" in stderr and "r70_perspective_transparency_desired" in stderr,"cargo exact desired target terminal")
    records=[]
    for line in (root/"desired-compile.jsonl").read_text().splitlines():
        x=json.loads(line)
        if x.get("reason")=="compiler-message" and x["message"]["level"]=="error":
            d=x["message"];records.append(d)
    slines={5:("E0432",None),17:("E0599","sort_with_perspective_transparency_depth"),
           18:("E0599","extract_with_perspective_transparency_depth"),26:("E0599","render_to_rgba_with_perspective_transparency_depth")}
    actual={}
    for d in records:
        spans=[s for s in d["spans"] if s["is_primary"]]
        need(spans and all(s["file_name"] in ("tests/r70_perspective_transparency_desired.rs","crates/tria-wgpu/tests/r70_perspective_transparency_desired.rs") for s in spans),"only exact desired fixture diagnostics")
        lines={s["line_start"] for s in spans};need(len(lines)==1,"primary span one exact line")
        n=lines.pop();need(n in slines and n not in actual,"exact unique diagnostic line")
        code,method=slines[n];need(d["code"] and d["code"]["code"]==code,"exact error code")
        message=d["message"]
        if method:need(message.startswith("no method named `"+method+"` found"),"exact absent method "+method)
        else:need("unresolved imports" in message and "PerspectiveTransparencySortFallback" in message and "PerspectiveTransparencySortStatus" in message,"exact two absent status types")
        actual[n]={"code":code,"message":message}
    need(set(actual)==set(slines),"all and only exact missing API diagnostics")
    return {"actual_exit":101,"diagnostics":actual,"runtime_executed":False,
            "jsonl_sha256":sha((root/"desired-compile.jsonl").read_bytes()),"stderr_sha256":sha(stderr.encode())}

def audit(root,phase,old_map=None):
    cpu=runtime_guard(root,"cpu",rows(),phase)
    gpu=runtime_guard(root,"gpu",gpu_rows(),phase)
    compile_result=compile_guard(root) if phase=="old" else None
    data={};changed_expected=set()
    for mode,case,order in rows()+gpu_rows():
        _,old,wanted,gap,active,is_cpu,jitter,coverage,_=mode_row(mode,case,order,phase)
        name,layout,*_=case;base=f"{mode}--{name}--{order}--"
        arms=ARMS+("default-many",) if is_cpu else ARMS
        payload={}
        for arm in arms:
            for ext in (("rgba","depth") if is_cpu else ("rgba",)):
                n=base+arm+"."+ext;p=root/"raw"/n
                need(p.is_file() and not p.is_symlink(),"complete exact raw inventory "+n)
                b=p.read_bytes();need(len(b)==16384,"whole raw size "+n)
                data[n]={"bytes":len(b),"sha256":sha(b)};payload[arm+"."+ext]=b
        oldref=payload["legacy-ref.rgba"];viewref=payload["view-ref.rgba"]
        check_ref(oldref,literal(layout,old,0 if is_cpu else jitter),base+"legacy-ref")
        check_ref(viewref,literal(layout,wanted,0 if is_cpu else jitter),base+"view-ref")
        need(pixel_diff(oldref,viewref)==gap,"independent exact separation "+base)
        need(payload["default.rgba"]==oldref,"complete default vs legacy reference "+base)
        expected=viewref if phase=="corrected" and active else oldref
        need(payload["request.rgba"]==payload["repeat.rgba"]==expected,"complete request/repeat exact "+base)
        if active and gap:
            changed_expected.update((base+"request.rgba",base+"repeat.rgba"))
        need(sum(payload["default.rgba"][i:i+4]!=bytes(BLACK) for i in range(0,16384,4))==coverage,"nonvacuous exact coverage")
        if is_cpu:
            need(payload["default-many.rgba"]==payload["default.rgba"],"whole worker equality")
            for arm in ("default","default-many","request","repeat"):
                need(payload[arm+".depth"]==depth_literal(layout),"complete analytic subject depth "+base+arm)
            for arm in ("legacy-ref","view-ref"):
                need(payload[arm+".depth"]==depth_literal(layout,True),"complete opaque reference depth "+base+arm)
    need(set(data)=={p.name for p in (root/"raw").iterdir()} and len(data)==882,"exclusive all882 complete raw buffers")
    need(sum(r["bytes"] for r in data.values())==882*16384,"exact total raw bytes")
    need(len(changed_expected)==94,"exact expected only requested targets changed")
    old_new=None
    if old_map is not None:
        historical=json.loads(old_map.read_text())
        need(historical["classification"]=="guarded_old_missing_explicit_perspective_transparency_depth" and historical["raw_canonical_sha256"]==canonical(historical["raw"]),"prior admitted old receipt")
        need(set(historical["raw"])==set(data),"same complete old/current raw names")
        changed={n for n in data if data[n]!=historical["raw"][n]}
        need(changed==(changed_expected if phase=="corrected" else set()),"only exact intended old-to-new buffer changes; no historical parity waiver")
        old_new={"old_receipt_sha256":sha(old_map.read_bytes()),"changed":len(changed),"retained":len(data)-len(changed)}
    return {"classification":{"old":"guarded_old_missing_explicit_perspective_transparency_depth","retained":"actual_retained_default_perspective_transparency_exact","corrected":"actual_explicit_perspective_transparency_depth_corrected_exact"}[phase],
      "phase":phase,"cpu":cpu,"gpu":gpu,"missing_api":compile_result,"complete_raw":882,"complete_raw_bytes":882*16384,
      "raw_canonical_sha256":canonical(data),"raw":data,"old_new":old_new,
      "scope":"Native CPU/GPU explicit bounded draw-center ordering. Default perspective radial and R40 orthographic unchanged; no OIT or Web claim."}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=P,required=True);p.add_argument("--phase",choices=("old","retained","corrected"),required=True)
    p.add_argument("--old-map",type=P);p.add_argument("--out",type=P,required=True);a=p.parse_args()
    result=audit(a.root,a.phase,a.old_map)
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(result["classification"])
