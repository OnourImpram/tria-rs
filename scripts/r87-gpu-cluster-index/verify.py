#!/usr/bin/env python3
"""R87 native actual clustered queue packet/call proof; independent raw oracle."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct
from functools import lru_cache

# name, first admitted original index, no lights, green, jitter, width, height, required corrected write
PHASES = (
    ("cold", 0, False, False, False, 64, 64, True),
    ("repeat", 0, False, False, False, 64, 64, False),
    ("recolor", 0, False, True, False, 64, 64, False),
    ("jitter", 0, False, True, True, 64, 64, False),
    ("cull-zero", 1, False, True, False, 64, 64, True),
    ("repeat-cull", 1, False, True, False, 64, 64, False),
    ("restore-membership", 0, False, True, False, 64, 64, True),
    ("empty", 0, True, False, False, 64, 64, True),
    ("restore-lights", 0, False, True, False, 64, 64, True),
    ("resize", 0, False, True, False, 96, 64, False),
    ("clear-cache", 0, False, True, False, 96, 64, True),
    ("consumed-backend", 0, False, True, False, 96, 64, True),
    ("warm-after-fault-and-portable-denial", 0, False, True, False, 96, 64, False),
)
MODES = (("full1", 1, False), ("full4", 4, False), ("tier1", 1, True))
CELLS = 16*9*16
SLOTS = ("lights", "cells", "indices")
CAPACITIES = (8192, 32768, 2_097_152)

def need(ok, why):
    if not ok:
        raise AssertionError(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def record(data):
    return {"bytes": len(data), "sha256": sha(data)}

@lru_cache(maxsize=None)
def oracle(phase, tier1):
    _, first, empty, green, jitter, w, h, _ = phase
    if empty:
        return bytes((0,0,0,255))*(w*h), (bytes(64), bytes(16 if tier1 else 8), bytes(16 if tier1 else 4))
    rgb = (0,1,0) if green else (1,0,0)
    lights = bytearray()
    for i in range(128):
        bright = i == 127
        cull = first == 1 and i == 0
        lights.extend(struct.pack("<16f", 0,0,-1000 if cull else -1,1,
                                  *(rgb if bright else (0,0,0)),1024 if bright else 0,
                                  0,-1,0,1 if cull else 128,1,0,0,0))
    count = 128-first
    fmt = "f" if tier1 else "I"
    cells = b"".join(struct.pack("<2"+fmt, count*i,count) for i in range(CELLS))
    if jitter:
        cells += struct.pack("<12f",1,0,0,0,0,1,0,0,0,0,-1,0)
    indices = struct.pack("<"+str(count)+fmt,*range(first,128))*CELLS
    if tier1:
        indices += bytes(2048*36*16-len(indices))
    rgba = bytes((0,255,0,255) if green else (255,0,0,255))*(w*h)
    return rgba,(bytes(lights),cells,indices)

def expected(phase, tier1, old):
    rgba,packets=oracle(phase,tier1)
    index=old or tier1 or phase[-1]
    return rgba,packets if index else (packets[0],packets[1],b""),index

def extent(slot, size, empty, tier1):
    if not size or not tier1:
        return "0x0"
    if slot==2 and not empty:
        return "2048x36"
    return f"{size//16}x1"

def row(mode, phase, old, tier1):
    label,first,empty,green,jitter,w,h,_=phase
    _,packets,active=expected(phase,tier1,old)
    lens=[len(x) for x in packets]
    caps=[CAPACITIES[i] if n else 0 for i,n in enumerate(lens)]
    dims=[extent(i,n,empty,tier1) for i,n in enumerate(lens)]
    b=lambda x:str(x).lower()
    return (f"R87_ROW mode={mode} phase={label} w={w} h={h} first={first} empty={b(empty)} jitter={b(jitter)} green={b(green)} "
            f"index_calls={int(active)} light_bytes={lens[0]} cell_bytes={lens[1]} index_bytes={lens[2]} "
            f"light_capacity={caps[0]} cell_capacity={caps[1]} index_capacity={caps[2]} "
            f"light_extent={dims[0]} cell_extent={dims[1]} index_extent={dims[2]} exact=true")

def pure():
    need(len(PHASES)==13 and len({p[0] for p in PHASES})==13 and CELLS==2304,"exact frozen phase inventory")
    # Independent conservative saturation lower bound under full jittered sample domain.
    d=math.sqrt(4.25**2+4.0**2+3.0**2)
    radiance=1024*(1-(d/128)**4)**2/(d*d+1)
    minimum=radiance*3/d/math.pi
    need(minimum>3.0,"endpoint margin")
    # Prove a real stale membership can omit the sole bright index127.
    stale_cells=[z*144+y*16 for z in range(16) for y in range(9) if (z*144+y*16)%128==0]
    need({c//144 for c in stale_cells}==set(range(16)),"stale bright loss all slices")
    need(all(127 not in [(127*c+i)%128 for i in range(127)] for c in stale_cells),"stale packet misses bright")
    result={}
    for old in (True,False):
        records={}
        Mode={}
        for mode,_,tier1 in MODES:
            total=0;calls=0
            for p in PHASES:
                color,packets,write=expected(p,tier1,old)
                for suffix,data in zip(("color.rgba",*(s+".upload" for s in SLOTS)),(color,*packets),strict=True):
                    records[f"{mode}/{p[0]}-{suffix}"]=record(data)
                calls+=int(write);total+=len(packets[2])
            want=(13,14_155_792) if tier1 else (13,14_137_348) if old else (7,7_068_676)
            need((calls,total)==want,mode+" literal arithmetic")
            Mode[mode]={"index_calls":calls,"index_bytes":total}
        need(len(records)==156,"all raw paths")
        result["old" if old else "corrected"]={"modes":Mode,"raw_members":len(records),"raw_bytes":sum(v["bytes"] for v in records.values()),"records":records}
    old,new=(result[k]["records"] for k in ("old","corrected"))
    changed={p for p,v in old.items() if new[p]!=v}
    need(len(changed)==12 and all(p.endswith("-indices.upload") and new[p]["bytes"]==0 for p in changed),"12 intended no-write payloads only")
    need(result["old"]["raw_bytes"]==44_126_600 and result["corrected"]["raw_bytes"]==29_989_256,"literal full raw amounts")
    # Negative controls are purely synthetic oracle checks, never called actual.
    def reject(data, expected_data):
        need(data!=expected_data,"negative control differs")
        return record(data)!=record(expected_data)
    x=oracle(PHASES[0],False)[1][2]
    y=oracle(PHASES[4],False)[1][2]
    need(reject(x[:-4],x) and reject(bytes([1])+x[1:],x) and reject(x[:len(y)],y),"truncated/mutated/stale packet rejected")
    return {"old":result["old"],"corrected":result["corrected"],"changed_index_payloads":sorted(changed),"minimum_literal_saturation":minimum,"stale_cells":stale_cells,"synthetic_negatives":3}

def rows(text, prefix):
    return [line[line.index(prefix):].strip() for line in text.splitlines() if prefix in line]

def actual(args):
    old=args.phase=="old"
    expected_data=pure()
    design=expected_data[args.phase]
    log=args.log.read_text()
    need(args.runtime_exit==(101 if old else 0),"actual intentional terminal status")
    need(re.findall(r"(?m)^running (\d+) tests?\s*$",log)==["1"],"exactly one actual private test")
    marker="R87 observed old redundant complete cluster-index writes after all exact healthy controls"
    target="r87_actual_cluster_index_upload_reuse"
    if old:
        need(log.count(marker)==1 and "test result: FAILED. 0 passed; 1 failed; 0 ignored;" in log,"exact intended old failure only")
    else:
        need(marker not in log and "test result: ok. 1 passed; 0 failed; 0 ignored;" in log,"exact corrected passed private test")
    need(target in log and re.search(r"(?m)^test .*"+target,log) is not None,"actual target")
    need(not re.search(r"error\[E\d+\]|could not compile",log),"no compiler error")
    adapters=rows(log,"R87_ADAPTER ")
    need(len(adapters)==3,"three adapter observations")
    actual_infos=[]
    expected_chron=[]
    for adapter,(mode,samples,tier1) in zip(adapters,MODES,strict=True):
        prefix=f"R87_ADAPTER mode={mode} samples={samples} info="
        need(adapter.startswith(prefix),mode+" adapter")
        info=adapter[len(prefix):]
        need("llvmpipe" in info.lower() and "backend: Vulkan" in info and "device_type: Cpu" in info,mode+" actual software adapter")
        actual_infos.append(info)
        expected_chron.append(adapter)
        for p in PHASES:
            if p[0]=="consumed-backend":
                expected_chron.append(f"R87_FAULT mode={mode} consumed_backend=true")
            if p[0]=="warm-after-fault-and-portable-denial":
                expected_chron.append(f"R87_PORTABLE mode={mode} typed_frame=true cluster_writes=0")
            expected_chron.append(row(mode,p,old,tier1))
        totals=design["modes"][mode]
        expected_chron.append(f'R87_MODE_TERMINAL mode={mode} phases=13 raw=52 writes={totals["index_calls"]} bytes={totals["index_bytes"]} fault=1 portable=1')
    need(actual_infos[0]==actual_infos[1]==actual_infos[2],"same actual adapter across profiles")
    expected_chron.append(f"R87_TERMINAL old_baseline={str(old).lower()} phases=39 raw=156 active_index_packets_exact=true colors_exact=true")
    marker_lines=[]
    for line in log.splitlines():
        m=re.search(r"R87_(?:ADAPTER|FAULT|PORTABLE|ROW|MODE_TERMINAL|TERMINAL) ",line)
        if m:
            marker_lines.append(line[m.start():].strip())
    need(marker_lines==expected_chron,"exact actual phase chronology and counters")
    paths=sorted(p for p in args.raw.rglob("*") if p.is_file())
    need(all(not p.is_symlink() for p in paths),"regular raw evidence")
    raw={p.relative_to(args.raw).as_posix():p for p in paths}
    need(set(raw)==set(design["records"]),"complete actual raw names")
    records={}
    for p,expect in design["records"].items():
        data=raw[p].read_bytes()
        # Independent raw-complete comparison (not only receipt hash).
        mode,stem=p.split("/")
        label,suffix=stem.rsplit("-",1)
        phase=next(x for x in PHASES if x[0]==label)
        tier1=mode=="tier1"
        color,packet,_=expected(phase,tier1,old)
        want=color if suffix=="color.rgba" else packet[SLOTS.index(suffix.removesuffix(".upload"))]
        need(data==want and record(data)==expect,p+" literal complete actual")
        records[p]=record(data)
    prior=None
    if not old:
        need(args.prior is not None,"exact admitted prior old actual receipt required")
        prev=json.loads(args.prior.read_bytes())
        need(prev["phase"]=="old" and prev["raw"]==expected_data["old"]["records"],"prior old oracle and actual receipt join")
        changed={p for p,got in records.items() if prev["raw"][p]!=got}
        need(sorted(changed)==expected_data["changed_index_payloads"],"exact old/new changes only 12 actual skipped writes")
        prior={"literal_retained":len(raw)-len(changed),"changed_index_payloads":sorted(changed),"receipt":record(args.prior.read_bytes()),"adapter":prev["adapter"]}
    else:
        need(args.prior is None,"no corrected carry-in during old")
    receipt={"schema":1,"phase":args.phase,"adapter":actual_infos[0],"actual_raw_members":len(records),"actual_raw_bytes":sum(v["bytes"] for v in records.values()),"raw":records,
             "actual_modes":design["modes"],"actual_backend_callbacks":3,"actual_portable_denials":3,"runtime_exit":args.runtime_exit,
             "actual_log":record(args.log.read_bytes()),"prior":prior,"scope":"actual software adapter queue calls and literal bytes only; no physical performance/VRAM, no GPU index buffer map. Entire saturated ordinary lit output and all observed queue args independently validated."}
    args.receipt.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(f"R87_FULL_RAW_PASS phase={args.phase} members={len(records)} bytes={receipt['actual_raw_bytes']} full_modes=2 tier1=1")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--phase",choices=["old","corrected"])
    p.add_argument("--raw",type=Path)
    p.add_argument("--log",type=Path)
    p.add_argument("--runtime-exit",type=int)
    p.add_argument("--prior",type=Path)
    p.add_argument("--receipt",type=Path)
    args=p.parse_args()
    if args.self_test:
        d=pure()
        print(json.dumps({k:({x:y for x,y in v.items() if x!="records"} if isinstance(v,dict) else v) for k,v in d.items()},indent=2,sort_keys=True))
    else:
        need(all(x is not None for x in (args.phase,args.raw,args.log,args.runtime_exit,args.receipt)),"complete actual inputs")
        actual(args)
