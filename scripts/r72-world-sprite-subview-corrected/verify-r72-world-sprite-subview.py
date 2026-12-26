#!/usr/bin/env python3
"""Independently verify actual R72 complete CPU native RGBA/depth and marker proof."""
import argparse, hashlib, json, pathlib, re, struct
P=pathlib.Path
def need(v,m):
    if not v:raise AssertionError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def row(b):return {"bytes":len(b),"sha256":sha(b)}
def canon(v):return sha(json.dumps(v,sort_keys=True,separators=(",",":")).encode())
# name, offset, extent, depth, intended old discrepancy, retained combined-only, raw point
CASES=[
 ("perspective-full",(0,0),(64,64),.75,False,False,False),
 ("perspective-nw",(0,0),(32,32),.75,True,False,False),
 ("perspective-ne",(32,0),(32,32),.75,True,False,False),
 ("perspective-sw",(0,32),(32,32),.75,True,False,False),
 ("perspective-se",(32,32),(32,32),.75,True,False,False),
 ("perspective-center",(16,16),(32,32),.75,False,False,False),
 ("perspective-west",(0,0),(32,64),.75,False,False,False),
 ("perspective-east",(32,0),(32,64),.75,False,False,False),
 ("orthographic-full",(0,0),(64,64),.5,False,False,False),
 ("orthographic-nw",(0,0),(32,32),.5,False,False,False),
 ("orthographic-ne",(32,0),(32,32),.5,False,False,False),
 ("orthographic-sw",(0,32),(32,32),.5,False,False,False),
 ("orthographic-se",(32,32),(32,32),.5,False,False,False),
 ("pixels-full",(0,0),(64,64),.75,False,False,False),
 ("pixels-nw",(0,0),(32,32),.75,False,False,False),
 ("pixels-ne",(32,0),(32,32),.75,False,False,False),
 ("pixels-sw",(0,32),(32,32),.75,False,False,False),
 ("pixels-se",(32,32),(32,32),.75,False,False,False),
 ("combined-only-nw",(0,0),(32,32),.75,False,True,False),
 ("raw-point-se",(32,32),(32,32),.75,False,False,True),
]
TEST="r72_world_sprite_perspective_subviews_preserve_projected_extent"
TERMINAL="R72 world-sized perspective sprite is expanded by the subview shift"
ARMS=("subject1","subject4","wanted-ref1","wanted-ref4","legacy-ref1","legacy-ref4")
BLACK=bytes((0,0,0,255)); RED=bytes((255,0,0,255))
PALETTE=[RED,bytes((0,255,0,255)),bytes((0,0,255,255)),bytes((255,255,0,255))]
def literal(case,enlarged):
    name,off,size,dep,target,combined,raw=case
    color=bytearray();depth=bytearray();covered=0
    lo,hi=(14,50) if enlarged else (16,48)
    for local_y in range(size[1]):
        y=off[1]+local_y
        for local_x in range(size[0]):
            x=off[0]+local_x
            hit=(x,y)==(32,32) if raw else lo<=x<hi and lo<=y<hi
            color+= (RED if raw else PALETTE[(x>=32)+2*(y>=32)]) if hit else BLACK
            depth+=struct.pack("<f",dep if hit else 1.)
            covered+=int(hit)
    return bytes(color),bytes(depth),covered
def crop(b,off,size):
    return b"".join(b[4*(64*(off[1]+y)+off[0]):4*(64*(off[1]+y)+off[0]+size[0])] for y in range(size[1]))
def expected(phase):
    raw={};markers=[];rows={}
    for case in CASES:
        name,off,size,dep,target,combined,point=case
        want=literal(case,combined);legacy=literal(case,target or combined)
        subject=legacy if phase=="old" else want
        diff=sum(subject[0][i:i+4]!=want[0][i:i+4] for i in range(0,len(want[0]),4))
        depth_diff=sum(subject[1][i:i+4]!=want[1][i:i+4] for i in range(0,len(want[1]),4))
        need((diff,depth_diff)==((68,68) if target and phase=="old" else (0,0)),"independent analytic old gap")
        if target:need((want[2],legacy[2])==(256,324),"independent analytic counts")
        for arm,values in zip(ARMS,(subject,subject,want,want,legacy,legacy)):
            raw[f"{name}--{arm}.rgba"]=values[0];raw[f"{name}--{arm}.depth"]=values[1]
        checked=str(not combined and not point).lower()
        markers.append(f"R72_SPRITE_ROW case={name} target={int(target)} want={want[2]} legacy={legacy[2]} actual={subject[2]} color_diff={diff} depth_diff={depth_diff} picks={subject[2]} worker_exact=true crop_checked={checked} extent=true analytic=true")
        rows[name]={"target":target,"combined_only":combined,"raw_point":point,"size":list(size),"offset":list(off),"want":want[2],"legacy":legacy[2],"actual":subject[2],"color_diff":diff,"depth_diff":depth_diff,"prepared_or_raw_picks":subject[2]}
    markers.append(f"R72_SPRITE_DONE rows=20 unresolved={4 if phase=='old' else 0}")
    need(len(raw)==240 and sum(map(len,raw.values()))==1523712 and len(markers)==21,"exact analytic inventory")
    return raw,markers,rows
def audit(root,phase,old_map=None):
    exp,markers,rows=expected(phase)
    files={p.name:p for p in (root/"raw").iterdir() if p.is_file()}
    need(set(files)==set(exp) and len(list((root/"raw").iterdir()))==240,"exclusive complete actual raw names")
    bank={n:p.read_bytes() for n,p in files.items()}
    need(all(bank[n]==b for n,b in exp.items()),"all independent literal complete RGBA/depth bytes")
    for case in CASES:
        n,off,size,dep,target,combined,raw=case
        if combined or raw:continue
        full="orthographic-full" if n.startswith("orthographic-") else "perspective-full"
        for ext in ("rgba","depth"):
            for arm in ("wanted-ref1","wanted-ref4"):
                need(bank[f"{n}--{arm}.{ext}"]==crop(bank[f"{full}--wanted-ref1.{ext}"],off,size),"direct complete full/tile reference crop")
    log=(root/"run.log").read_text()
    code=int((root/"run.exit").read_text().strip())
    need(code==(101 if phase=="old" else 0),"actual intended native exit")
    need(log.count("test "+TEST+" ... ")==1 and len(re.findall(r"(?m)^running 1 test\s*$",log))==1,"exact one actual named test")
    need("error[E" not in log,"not a compiler failure")
    actual=[]
    for l in log.splitlines():
        if "R72_SPRITE_" in l:
            mm=re.fullmatch(r"(?:test "+re.escape(TEST)+r" \.\.\. )?(R72_SPRITE_.+)",l)
            need(mm is not None,"exact actual marker framing")
            actual.append(mm[1])
    need(actual==markers,"exact ordered markers and expected counts")
    if phase=="old":
        need(log.count("panicked at")==1 and log.count(TERMINAL)==1,"sole intended old terminal")
        need(re.findall(r"(?m)^\s*left: (\d+)\s*$",log)==["4"] and re.findall(r"(?m)^\s*right: (\d+)\s*$",log)==["0"],"exact unresolved4")
        need(len(re.findall(r"(?m)^test result: FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",log))==1,"exact actual old summary")
    else:
        need("panicked at" not in log and TERMINAL not in log,"corrected no terminal")
        need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",log))==1,"exact actual corrected summary")
    rawmap={n:row(v) for n,v in bank.items()}
    old_new=None
    if phase=="corrected":
        need(old_map is not None,"corrected requires immutable prior receipt")
        old_bytes=old_map.read_bytes();o=json.loads(old_bytes)
        old_expected,om,orows=expected("old")
        need(o["classification"]=="guarded_old_world_sprite_subview_discrepancy" and o["rows"]==orows and o["runtime"]["marker_sha256"]==sha("\n".join(om).encode()) and o["runtime"]["actual_exit"]==101,"exact admitted historical old receipt")
        need(o["raw"]=={n:row(v) for n,v in old_expected.items()} and o["raw_canonical_sha256"]==canon(o["raw"]),"complete historical raw hash map")
        target_names={f"{n}--{arm}.{ext}" for n,_,_,_,target,_,_ in CASES if target for arm in ("subject1","subject4") for ext in ("rgba","depth")}
        changed={n for n in rawmap if rawmap[n]!=o["raw"][n]}
        need(changed==target_names and len(changed)==16,"exact only expected subject rgba/depth changes")
        old_new={"changed":16,"retained":224,"old_receipt_sha256":sha(old_bytes)}
    return {"classification":"guarded_old_world_sprite_subview_discrepancy" if phase=="old" else "actual_corrected_world_sprite_subview_scope_exact",
            "phase":phase,"runtime":{"actual_exit":code,"marker_sha256":sha("\n".join(markers).encode()),"markers":len(markers),"rows":20,"unresolved":4 if phase=="old" else 0},
            "rows":rows,"healthy_rows":16,"raw_count":240,"raw_bytes":1523712,"raw":rawmap,"raw_canonical_sha256":canon(rawmap),"old_new":old_new}
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=P,required=True);p.add_argument("--phase",choices=["old","corrected"],required=True)
    p.add_argument("--old-map",type=P);p.add_argument("--out",type=P,required=True);a=p.parse_args()
    out=audit(a.root,a.phase,a.old_map);a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n");print(out["classification"])
if __name__=="__main__":main()
