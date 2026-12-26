#!/usr/bin/env python3
"""Strict independent R73 full world-line color/depth/crop old/corrected audit."""
import argparse,hashlib,json,pathlib,re,struct
P=pathlib.Path
def need(v,m):
    if not v:raise AssertionError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def row(b):return {"bytes":len(b),"sha256":sha(b)}
def canon(x):return sha(json.dumps(x,sort_keys=True,separators=(",",":")).encode())
# Name, primitive, top-left crop and size, target, ortho, combined-only.
R=[
 ("h-full","h",0,0,64,64,0,0,0),("v-full","v",0,0,64,64,0,0,0),
 ("dash-h-full","dash",0,0,64,64,0,0,0),
 ("h-nw","h",0,0,32,32,1,0,0),("h-ne","h",32,0,32,32,1,0,0),
 ("h-sw","h",0,32,32,32,1,0,0),("h-se","h",32,32,32,32,1,0,0),
 ("v-nw","v",0,0,32,32,1,0,0),("v-ne","v",32,0,32,32,1,0,0),
 ("v-sw","v",0,32,32,32,1,0,0),("v-se","v",32,32,32,32,1,0,0),
 ("dash-h-nw","dash",0,0,32,32,1,0,0),("dash-h-ne","dash",32,0,32,32,1,0,0),
 ("dash-h-sw","dash",0,32,32,32,1,0,0),("dash-h-se","dash",32,32,32,32,1,0,0),
 ("h-center","h",16,16,32,32,0,0,0),("v-center","v",16,16,32,32,0,0,0),
 ("h-west","h",0,0,32,64,0,0,0),("h-east","h",32,0,32,64,0,0,0),
 ("dash-h-center","dash",16,16,32,32,0,0,0),("dash-h-west","dash",0,0,32,64,0,0,0),
 ("ortho-h-full","h",0,0,64,64,0,1,0),("ortho-h-nw","h",0,0,32,32,0,1,0),
 ("ortho-h-se","h",32,32,32,32,0,1,0),
 ("pixels-h-nw","h",0,0,32,32,0,0,0),("pixels-v-se","v",32,32,32,32,0,0,0),
 ("combined-h-nw","h",0,0,32,32,0,0,1),("combined-v-se","v",32,32,32,32,0,0,1),
 ("raw-h-full","raw",0,0,64,64,0,0,0),("raw-h-se","raw",32,32,32,32,0,0,0),
 ("r72-sprite-nw","sprite",0,0,32,32,0,0,0)
]
ARMS=("subject1","subject4","wanted-ref1","wanted-ref4","legacy-ref1","legacy-ref4")
TEST="r73_world_line_perspective_subviews_preserve_projected_width"
TERMINAL="R73 world-width perspective line is expanded by the subview shift"
RED=bytes((255,0,0,255));BLACK=bytes((0,0,0,255))
def literal(case,expand):
    n,k,ox,oy,w,h,target,ortho,combined=case
    color=bytearray();depth=bytearray();covered=0
    for y in range(oy,oy+h):
        for x in range(ox,ox+w):
            # Doubled pixel center relative to full viewport center, no
            # float sampler/raster math. Old band half-width 17.88854
            # reaches exactly 18 pixel centers; desired half-width16.
            cross=36 if expand else 32
            if k=="v":hit=abs(2*x+1-64)<cross and 16<=y<48
            elif k=="dash":hit=abs(2*y+1-64)<cross and (16<=x<24 or 32<=x<40)
            elif k=="raw":hit=16<=x<48 and y==32
            elif k=="sprite":hit=16<=x<48 and 16<=y<48
            else:hit=16<=x<48 and abs(2*y+1-64)<cross
            color+=RED if hit else BLACK
            depth+=struct.pack("<f",(.5 if ortho else .75) if hit else 1.)
            covered+=int(hit)
    return bytes(color),bytes(depth),covered
def expected(phase):
    raw={};marks=[];rows={}
    for case in R:
        n,k,ox,oy,w,h,target,ortho,combined=case
        want=literal(case,combined);legacy=literal(case,target or combined)
        subject=legacy if phase=="old" else want
        diff=sum(subject[0][i:i+4]!=want[0][i:i+4] for i in range(0,len(want[0]),4))
        dd=sum(subject[1][i:i+4]!=want[1][i:i+4] for i in range(0,len(want[1]),4))
        need((diff,dd)==((16,16) if target and k=="dash" and phase=="old" else (32,32) if target and phase=="old" else (0,0)),"exact analytic old excess mask")
        if target:need((want[2],legacy[2])==((128,144) if k=="dash" else (256,288)),"exact analytic target widths")
        for arm,p in zip(ARMS,(subject,subject,want,want,legacy,legacy)):
            raw[f"{n}--{arm}.rgba"]=p[0];raw[f"{n}--{arm}.depth"]=p[1]
        picks=0 if k=="raw" else subject[2]
        marks.append(f"R73_LINE_ROW case={n} target={target} want={want[2]} legacy={legacy[2]} actual={subject[2]} color_diff={diff} depth_diff={dd} picks={picks} worker_exact=true crop_checked={str(not combined).lower()} extent=true analytic=true")
        rows[n]={"kind":k,"offset":[ox,oy],"size":[w,h],"target":bool(target),"combined_only":bool(combined),"want":want[2],"legacy":legacy[2],"actual":subject[2],"color_diff":diff,"depth_diff":dd,"prepared_picks":picks}
    marks.append(f"R73_LINE_DONE rows=31 unresolved={12 if phase=='old' else 0}")
    need(len(raw)==372 and sum(map(len,raw.values()))==2408448 and len(marks)==32 and sum(x[6] for x in R)==12,"complete analytic exact inventory")
    return raw,marks,rows
def crop(b,ox,oy,w,h):
    return b"".join(b[4*(64*y+ox):4*(64*y+ox+w)] for y in range(oy,oy+h))
def audit(root,phase,old_map=None):
    want,marks,rows=expected(phase)
    paths={p.name:p for p in (root/"raw").iterdir() if p.is_file()}
    need(set(paths)==set(want) and len(list((root/"raw").iterdir()))==372,"exclusive full raw")
    bank={n:p.read_bytes() for n,p in paths.items()}
    need(all(bank[n]==v for n,v in want.items()),"every independent literal complete actual raw color/depth byte")
    for n,k,ox,oy,w,h,target,ortho,combined in R:
        if combined:continue
        full="ortho-h-full" if ortho else {"h":"h-full","v":"v-full","dash":"dash-h-full","raw":"raw-h-full","sprite":"h-full"}[k]
        for arm in ("wanted-ref1","wanted-ref4"):
            for ext in ("rgba","depth"):
                need(bank[f"{n}--{arm}.{ext}"]==crop(bank[f"{full}--wanted-ref1.{ext}"],ox,oy,w,h),"actual direct whole full/tile crop")
    log=(root/"run.log").read_text();exit=int((root/"run.exit").read_text().strip())
    need(exit==(101 if phase=="old" else 0),"actual intended runtime exit")
    need(log.count("test "+TEST+" ... ")==1 and len(re.findall(r"(?m)^running 1 test\s*$",log))==1 and "error[E" not in log,"exact genuine native selected test")
    actual=[]
    for l in log.splitlines():
        if "R73_LINE_" in l:
            m=re.fullmatch(r"(?:test "+re.escape(TEST)+r" \.\.\. )?(R73_LINE_.+)",l)
            need(m is not None,"exact marker framing");actual.append(m[1])
    need(actual==marks,"all32 exact ordered actual markers")
    if phase=="old":
        need(log.count("panicked at")==1 and log.count(TERMINAL)==1 and re.findall(r"(?m)^\s*left: (\d+)\s*$",log)==["12"] and re.findall(r"(?m)^\s*right: (\d+)\s*$",log)==["0"],"sole intended terminal twelve targets")
        need(len(re.findall(r"(?m)^test result: FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",log))==1,"exact actual old summary")
    else:
        need("panicked at" not in log and TERMINAL not in log,"corrected no failures")
        need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",log))==1,"exact actual corrected summary")
    raw={n:row(v) for n,v in bank.items()};old_new=None
    if phase=="corrected":
        need(old_map is not None,"corrected requires exact admitted historical old map")
        b=old_map.read_bytes();o=json.loads(b);oldraw,oldmark,oldrows=expected("old")
        need(o["classification"]=="guarded_old_world_line_subview_discrepancy" and o["rows"]==oldrows and o["runtime"]["actual_exit"]==101 and o["runtime"]["marker_sha256"]==sha("\n".join(oldmark).encode()),"exact admitted historical old classification")
        need(o["raw"]=={n:row(v) for n,v in oldraw.items()} and o["raw_canonical_sha256"]==canon(o["raw"]),"historical exact complete raw bank")
        names={f"{n}--{arm}.{ext}" for n,_,_,_,_,_,target,_,_ in R if target for arm in ("subject1","subject4") for ext in ("rgba","depth")}
        need({n for n in raw if raw[n]!=o["raw"][n]}==names and len(names)==48,"exact corrected changed48 retained324")
        old_new={"changed":48,"retained":324,"old_receipt_sha256":sha(b)}
    return {"classification":"guarded_old_world_line_subview_discrepancy" if phase=="old" else "actual_corrected_world_line_subview_scope_exact","phase":phase,
            "runtime":{"actual_exit":exit,"marker_sha256":sha("\n".join(marks).encode()),"markers":32,"rows":31,"unresolved":12 if phase=="old" else 0},
            "rows":rows,"healthy_rows":19,"raw_count":372,"raw_bytes":2408448,"raw":raw,"raw_canonical_sha256":canon(raw),"old_new":old_new}
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=P,required=True);p.add_argument("--phase",choices=["old","corrected"],required=True);p.add_argument("--old-map",type=P);p.add_argument("--out",type=P,required=True);a=p.parse_args()
    r=audit(a.root,a.phase,a.old_map);a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n");print(r["classification"])
if __name__=="__main__":main()
