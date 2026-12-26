#!/usr/bin/env python3
"""R71 native authored tangent back-face strict actual image guard.
Independent source-space normal and projected mask; no cross-device claim.
"""
import argparse, hashlib, json, math, pathlib, re, struct
P=pathlib.Path
def require(v,msg):
    if not v:raise AssertionError(msg)
def sha(v):return hashlib.sha256(v).hexdigest()
def canon(v):return sha(json.dumps(v,sort_keys=True,separators=(",",":")).encode())
# Explicit independent literal row order, source mesh hand, camera and route.
# (case, back, hand, basis, map-active, visible, perspective, standard-lit, target)
CASES=[
    ("front-positive",False,1,"authored",True,True,False,False,False),
    ("back-positive",True,1,"authored",True,True,False,False,True),
    ("front-negative",False,-1,"authored",True,True,False,False,False),
    ("back-negative",True,-1,"authored",True,True,False,False,True),
    ("front-derivative",False,1,"derivative",True,True,False,False,False),
    ("back-derivative",True,1,"derivative",True,True,False,False,False),
    ("front-single",False,1,"authored",True,True,False,False,False),
    ("back-single",True,1,"authored",True,False,False,False,False),
    ("front-no-map",False,1,"authored",False,True,False,False,False),
    ("back-no-map",True,1,"authored",False,True,False,False,False),
    ("front-zero-scale",False,1,"authored",False,True,False,False,False),
    ("back-zero-scale",True,1,"authored",False,True,False,False,False),
    ("front-contracted",False,1,"contracted",True,True,False,False,False),
    ("back-contracted",True,1,"contracted",True,True,False,False,True),
    ("back-reflected-legacy",True,1,"reflected",True,True,False,False,False),
    ("front-perspective",False,1,"authored",True,True,True,False,False),
    ("back-perspective",True,1,"authored",True,True,True,False,True),
    ("front-standard-light",False,1,"authored",True,True,False,True,False),
    ("back-standard-light",True,1,"authored",True,True,False,True,True),
]
MASK={64*y+x for y in range(16,48) for x in range(16,48)}
TARGETS={row[0] for row in CASES if row[-1]}
ARMS=("subject1","subject4","legacy-ref","wanted-ref")
TEST="r71_authored_tangent_backface_normal_map_matches_baked_reference"
TERMINAL="R71 authored tangent back-face X orientation differs from independent reference"
def display(x):
    x=max(0.,min(1.,x));return 255.*(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)
def oracle(row):
    case,back,hand,basis,active,visible,perspective,lit,target=row
    s=-1. if back else 1.; y=105/255; x=1/math.sqrt(2+y*y);g=x*y
    # Work directly in represented camera axes. World Z is facing the eye.
    if not active:
        old=wanted=(0.,0.,1.)
    elif basis=="derivative":
        old=wanted=(s*x,g,x)
    elif basis=="reflected":
        old=wanted=(-s*x,s*hand*g,x)
    else:
        old=(s*x,s*hand*g,x)
        wanted=(x,s*hand*g,x) if target else old
    if lit:
        rgb=lambda n:(display(max(0.,n[0])),0.,0.,255.)
    else:
        rgb=lambda n:tuple(127.5*(1+v) for v in n)+(255.,)
    depth=struct.pack("<f",.75 if perspective else .5)
    z=struct.pack("<f",1.)
    mask=MASK if visible else set()
    dep=b"".join(depth if i in mask else z for i in range(4096))
    return rgb(old),rgb(wanted),dep,mask
def check_color(buf,codes,mask,name):
    require(len(buf)==16384,"whole RGBA length "+name)
    for i in range(4096):
        expected=codes if i in mask else (0.,0.,0.,255.)
        for v,e in zip(buf[4*i:4*i+4],expected):
            allowed=(127,128) if e==127.5 else (math.floor(e+.5),)
            require(v in allowed,"independent RGBA "+name+" pixel "+str(i))
def exact_changed(a,b):
    require(len(a)==len(b)==16384,"complete compared raw")
    return {i for i in range(4096) if a[4*i:4*i+4]!=b[4*i:4*i+4]}
def parse_runtime(root,phase):
    log=(root/"run.log").read_text();rc=(root/"run.exit").read_text()
    is_old=phase=="old";needrc=101 if is_old else 0
    require(rc==str(needrc)+"\n","actual exact exit")
    require(len(re.findall(r"(?m)^\s*Running tests/r71_authored_tangent_backface\.rs \([^\n]+\)\s*$",log))==1,"exact native test target")
    require(len(re.findall(r"(?m)^running 1 test\s*$",log))==1,"one actual test")
    require(log.count("test "+TEST+" ... ")==1,"exact named test")
    rows=[]
    for line in log.splitlines():
        if "R71_TANGENT_" in line:
            m=re.fullmatch(r"(?:test "+re.escape(TEST)+r" \.\.\. )?(R71_TANGENT_.+)",line)
            require(m is not None,"exact marker framing");rows.append(m[1])
    expected=[]
    for case,back,hand,basis,active,visible,persp,lit,target in CASES:
        gap=1024 if target else 0;unresolved=gap if is_old else 0;covered=1024 if visible else 0
        expected.append(f"R71_TANGENT_ROW case={case} target={int(target)} gap={gap} actual_diff={unresolved} covered={covered} worker_exact=true depth_exact=true analytic=true")
    expected.append(f"R71_TANGENT_DONE rows=19 unresolved={5 if is_old else 0}")
    require(rows==expected,"exact complete ordered marker sequence")
    if is_old:
        require(log.count("panicked at")==1 and log.count(TERMINAL)==1 and "error[E" not in log,"only actual intended terminal failure")
        require(re.findall(r"(?m)^\s*left: (\d+)\s*$",log)==["5"] and re.findall(r"(?m)^\s*right: (\d+)\s*$",log)==["0"],"exact old five unresolved terminal")
        summary=r"(?m)^test result: FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s\s*$"
    else:
        require("panicked at" not in log and TERMINAL not in log and not re.search(r"(?m)^error",log),"no corrected errors")
        summary=r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s\s*$"
    require(len(re.findall(summary,log))==1,"actual exact Rust summary")
    return {"actual_exit":needrc,"rows":19,"unresolved":5 if is_old else 0,"markers":len(rows),"marker_sha256":sha("\n".join(rows).encode()),"log_sha256":sha(log.encode())}
def audit(root,phase,old_map=None):
    runtime=parse_runtime(root,phase);is_old=phase=="old";raw={}
    expected_changed=set()
    target_pixels={}
    for row in CASES:
        name=row[0];target=row[-1]
        old_codes,new_codes,depth,mask=oracle(row)
        files={}
        for arm in ARMS:
            for ext in ("rgba","depth"):
                n=f"{name}--{arm}.{ext}";p=root/"raw"/n
                require(p.is_file() and not p.is_symlink(),"complete raw "+n)
                b=p.read_bytes();require(len(b)==16384,"exact raw length "+n)
                files[arm+"."+ext]=b;raw[n]={"bytes":len(b),"sha256":sha(b)}
            require(files[arm+".depth"]==depth,"whole independent depth "+name+"/"+arm)
        old=files["legacy-ref.rgba"];new=files["wanted-ref.rgba"]
        check_color(old,old_codes,mask,name+"/legacy")
        check_color(new,new_codes,mask,name+"/wanted")
        require(exact_changed(old,new)==(mask if target else set()),"exact independent reference separation "+name)
        want=old if is_old else new
        require(files["subject1.rgba"]==files["subject4.rgba"]==want,"whole subject/witness and workers "+name)
        if target:
            expected_changed|={f"{name}--{arm}.rgba" for arm in ("subject1","subject4")}
            target_pixels[name]=len(mask)
    require(len(raw)==152 and set(raw)=={f.name for f in (root/"raw").iterdir()} and len(expected_changed)==10,"complete exclusive whole raw bank")
    require(target_pixels=={n:1024 for n in TARGETS},"all five nonvacuous targets")
    parity=None
    if old_map is not None:
        require(not is_old,"old-map only for corrected actual")
        historic=json.loads(old_map.read_text())
        require(historic["classification"]=="guarded_old_authored_tangent_backface_discrepancy" and canon(historic["raw"])==historic["raw_canonical_sha256"],"immutable old map")
        require(set(historic["raw"])==set(raw),"same complete old/current bank")
        diff={n for n in raw if raw[n]!=historic["raw"][n]}
        require(diff==expected_changed,"exact only ten requested raw changes")
        parity={"changed":len(diff),"retained":len(raw)-len(diff),"old_map_sha256":sha(old_map.read_bytes())}
    return {"classification":"guarded_old_authored_tangent_backface_discrepancy" if is_old else "actual_corrected_authored_tangent_backface_scope_exact","phase":phase,"runtime":runtime,"raw":raw,"raw_canonical_sha256":canon(raw),"raw_count":len(raw),"raw_bytes":sum(v["bytes"] for v in raw.values()),"target_pixels":target_pixels,"healthy_rows":14,"old_new":parity,"scope":"Bounded CPU static authored-tangent normal-map backface X orientation; full image/depth and retained derivative, reflection, single-sided and no-map controls. No Web/GPU or cross-device parity claim."}
def main():
    p=argparse.ArgumentParser();p.add_argument("--phase",choices=("old","corrected"),required=True);p.add_argument("--root",type=P,required=True);p.add_argument("--old-map",type=P);p.add_argument("--out",type=P,required=True);a=p.parse_args()
    result=audit(a.root,a.phase,a.old_map);a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n");print(result["classification"])
if __name__=="__main__":main()
