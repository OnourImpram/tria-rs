#!/usr/bin/env python3
"""R87 adjacent R65 actual control, independent complete native raw check."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

MODES=(("full1","WebGpuFull",1),("full4","WebGpuFull",4),("tier1","WebGl2Downlevel",1))
KINDS=("point","spot")
CASES=(
    ("x_pos",128,128,True,False),("x_neg",144,128,True,False),
    ("y_pos",128,85,True,False),("y_neg",128,171,True,False),
    ("corner",128,85,True,False),("edge",0,128,True,False),
    ("outer_corner",0,0,True,False),("interior",120,128,False,False),
    ("same_cell",127,128,False,False),("reset",120,128,False,False),
    ("ortho",128,128,False,True),
)
SHIFTS=((.25,0.),(-.375,0.),(0.,-.375),(0.,.375),(.25,-.375),(.75,0.),(.75,.75),(.25,-.25),(.25,0.),(0.,0.),(0.,0.))
ROLES=("dark","all","clustered","repeat")
SIZE=257
BYTES=SIZE*SIZE*4

def record(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def need(x,why):
    if not x:
        raise AssertionError(why)

def markers(text,prefix):
    return [line[line.index(prefix):].strip() for line in text.splitlines() if prefix in line]

def one_test(text,name):
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",text)==["1"],"one actual adjacent test")
    need(re.search(r"(?m)^test .*"+re.escape(name)+r"(?:\s|\.)",text) is not None,"actual named adjacent test")
    need(text.count("test result: ok. 1 passed; 0 failed; 0 ignored;")==1,"actual single adjacent PASS")
    need(not re.search(r"error\[E\d+\]|could not compile",text),"no compiler error")

def raw_row(dark,full,cluster,repeat,x,y):
    # Literal independent proof of the entire image, not just one probe.
    need(all(len(b)==BYTES for b in (dark,full,cluster,repeat)),"complete R65 readbacks")
    p=dark[:4]
    need(p[0]>0 and p[1:]==b"\0\0\xff" and dark==p*(SIZE*SIZE),"complete uniform dark control")
    i=(y*SIZE+x)*4
    q=full[i:i+4]
    need(q[1]>24 and q[0:1]+q[2:]==p[0:1]+p[2:],"genuinely lit positive target/control")
    need(full[:i]==dark[:i] and full[i+4:]==dark[i+4:],"exact one-pixel light support")
    need(full==cluster==repeat,"whole all-light/clustered/repeat exact")
    return p[1],q[1],cluster[i+1]

def pure():
    need(len(MODES)==3 and len(KINDS)==2 and len(CASES)==11 and len(ROLES)==4,"frozen inventory")
    need(sum(c[3] for c in CASES)==7 and sum(not c[3] for c in CASES)==4,"14 targets and8 controls per mode")
    need(len(SHIFTS)==len(CASES),"exact independent shift table")
    stable=lambda x,y,shift: (math.floor((x+.5-shift[0])*16/SIZE),math.floor((y+.5-shift[1])*9/SIZE))
    need(stable(0,128,SHIFTS[5])==(-1,4) and stable(0,0,SHIFTS[6])==(-1,-1),"real signed outside-grid analytical controls")
    need(BYTES==264196 and 264*BYTES==69747744,"literal complete raw amounts")
    # Explicitly synthetic, never submitted as observed native outputs.
    p=bytes((61,0,0,255));q=bytes((61,31,0,255))
    dark=p*(SIZE*SIZE)
    i=(128*SIZE+128)*4
    lit=dark[:i]+q+dark[i+4:]
    need(raw_row(dark,lit,lit,lit,128,128)==(0,31,31),"synthetic control")
    bads=((dark,lit,lit,lit[:-4]),(dark,lit,dark,lit),
          (dark,lit[:4]+q+lit[8:],lit,lit),(dark,lit[:i]+p+lit[i+4:],lit,lit))
    rejected=0
    for b in bads:
        try:
            raw_row(*b,128,128)
        except AssertionError:
            rejected+=1
    need(rejected==len(bads),"four synthetic corruptions refused")
    return {"schema":"tria-r87-r65-oracle-plan-v1","runtime":"NOT_RUN","rows":66,"targets":42,"controls":24,
            "all_raw_members":264,"all_raw_bytes":69747744,"synthetic_negatives":4}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--proof",type=Path)
    args=p.parse_args()
    if args.self_test:
        print(json.dumps(pure(),sort_keys=True,indent=2))
        return
    need(args.proof is not None,"actual proof path")
    root=args.proof
    receipt=root/"retained-r65.json"
    need(not receipt.exists(),"fresh retained receipt")
    for name in ("retained-r65-analytic","retained-r65-runtime"):
        need((root/f"{name}.exit").read_bytes()==b"0\n","actual exit "+name)
    al=(root/"retained-r65-analytic.log").read_text()
    run=(root/"retained-r65-runtime.log").read_text()
    one_test(al,"r65_cluster_jitter_analytic")
    one_test(run,"actual_clustered_jitter_matches_same_vp_all_lights")
    want_a=[]
    for kind in KINDS:
        for (case,x,y,target,ortho),shift in zip(CASES,SHIFTS,strict=True):
            stable=(math.floor((x+.5-shift[0])*16/SIZE),math.floor((y+.5-shift[1])*9/SIZE))
            raw=(math.floor((x+.5)*16/SIZE),math.floor((y+.5)*9/SIZE))
            want_a.append((kind,case,int(target),int(ortho),x,y,*stable,*raw))
    vals=[]
    for row in markers(al,"R65_JITTER_GEOMETRY "):
        m=re.fullmatch(r"R65_JITTER_GEOMETRY kind=(point|spot) case=([a-z_]+) target=([01]) ortho=([01]) x=(\d+) y=(\d+) sx=(-?\d+) sy=(-?\d+) rx=(\d+) ry=(\d+) margin=([-+0-9.eE]+) support_one_pixel=true stable_grid_exact=true",row)
        need(m is not None,"exact actual R65 analytic row")
        kind,case,t,o,x,y,sx,sy,rx,ry,margin=m.groups()
        need(0<=int(rx)<16 and 0<=int(ry)<9 and math.isfinite(float(margin)) and float(margin)>.0005,"actual positive geometric margin and physical tile")
        vals.append((kind,case,int(t),int(o),int(x),int(y),int(sx),int(sy),int(rx),int(ry)))
    need(vals==want_a and markers(al,"R65_JITTER_ANALYTIC_DONE ")==["R65_JITTER_ANALYTIC_DONE rows=22 targets=14 controls=8"],"all22 analytic rows exact order")
    primary=json.loads((root/"independent-receipt.json").read_bytes())
    need(primary["phase"]=="corrected" and primary["runtime_exit"]==0 and primary["actual_raw_members"]==156 and primary["actual_raw_bytes"]==29989256,"admitted same-run corrected primary witness")
    primary_adapter=primary["adapter"]
    raw=root/"retained-r65-raw"
    expected={f"{mode}-{kind}-{case}-{role}.rgba" for mode,_,_ in MODES for kind in KINDS
              for case,*_ in CASES for role in ROLES}
    paths=list(raw.iterdir())
    need(len(paths)==len(expected)==264 and {x.name for x in paths}==expected and
         all(x.is_file() and not x.is_symlink() for x in paths),"all actual retained raw paths")
    data_map={}
    chron=[]
    probes=[]
    for mode,tier,samples in MODES:
        chron.append(f"R65_JITTER_ADAPTER mode={mode} tier={tier} samples={samples} hdr=Rgba16Float {primary_adapter}")
        for kind in KINDS:
            for case,x,y,target,_ in CASES:
                names=[f"{mode}-{kind}-{case}-{role}.rgba" for role in ROLES]
                data=[(raw/n).read_bytes() for n in names]
                for n,v in zip(names,data,strict=True):
                    data_map[n]=record(v)
                d,a,c=raw_row(*data,x,y)
                chron.append(f"R65_JITTER_ROW mode={mode} kind={kind} case={case} target={int(target)} x={x} y={y} bytes={BYTES} dark_g={d} all_g={a} actual_g={c} separation=1 reference_diff=0 repeat_exact=true stats_exact=true graph_exact=true")
                probes.append({"mode":mode,"kind":kind,"case":case,"target":target,"xy":[x,y],"lit_green":a})
    chron.append("R65_JITTER_DONE rows=66 targets=42 controls=24 red=0")
    actual=[]
    for l in run.splitlines():
        m=re.search(r"R65_JITTER_(?:ADAPTER|ROW|DONE) ",l)
        if m:actual.append(l[m.start():].strip())
    need(actual==chron and len(probes)==66 and sum(x["target"] for x in probes)==42,
         "complete retained actual chronology, same adapter, and zero omitted light")
    need(len(data_map)==264 and sum(x["bytes"] for x in data_map.values())==69747744,
         "complete retained actual raw bytes")
    out={"schema":"tria-r87-r65-retained-actual-v1","allExact":True,"analytic_rows":22,"rows":66,
         "targets":42,"controls":24,"red":0,"adapter":primary_adapter,"same_adapter_as_primary":True,
         "whole_all_clustered_repeat_equal":True,"each_dark_uniform_one_pixel_lit":True,
         "raw_members":len(data_map),"raw_bytes":sum(x["bytes"] for x in data_map.values()),
         "raw":data_map,"probes":probes,"analytic_log":record((root/"retained-r65-analytic.log").read_bytes()),
         "runtime_log":record((root/"retained-r65-runtime.log").read_bytes()),
         "historical_direct_raw_comparison_claim":False,
         "scope":"Actual same-host retained R65 native software reference only. No unrelated historical raw or physical performance claim."}
    receipt.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
    print("R87_RETAINED_R65_PASS rows=66 targets=42 controls=24 red=0 raw=264 bytes=69747744")

if __name__=="__main__":
    main()
