#!/usr/bin/env python3
"""Current actual adjacent shadow controls; no historical PNG equality claim."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

ROLES = ("disabled","empty","filtered","masked","offscreen_disabled","offscreen","empty_after","visible","empty_again","offscreen_again")
SHADOWS = ("offscreen","visible","offscreen_again")
LIGHTS = ("spots-off","spots","mixed-2-0-1","mixed-3-1-1","mixed-4-2-0",
          "mixed-4-4-2","area","size-0")
SEAMS = ("tilted seam +X","tilted seam -X","away from seam","horizontal floor with overscan","same tilted receiver, spot")
ADAPTER = re.compile(r'AdapterInfo \{ name: "llvmpipe[^"]*", vendor: 65541, device: 0, device_type: Cpu, driver: "llvmpipe", driver_info: "Mesa [^"]+", backend: Vulkan \}')


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def meta(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}


def selected(root, name, test, adapters, adapter):
    raw=(root/(name+".log")).read_bytes()
    log=raw.decode()
    need((root/(name+".exit")).read_text()=="0\n",name+" exit")
    need(re.findall(r"(?m)^running (\d+) tests?$",log)==["1"],name+" selected test")
    need(re.findall(r"(?m)^test ([\w:]+) \.\.\. ",log)==[test],name+" exact name")
    need(re.findall(r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured;",log)==[("ok","1","0","0","0")],name+" terminal")
    need("panicked at" not in log,name+" no panic")
    need(ADAPTER.findall(log)==[adapter]*adapters,name+" exact software adapter")
    return log,meta(raw)


def r51(root, adapter):
    log, info=selected(root,"r51","gpu::r51_empty_shadow_tests::no_admitted_caster_needs_no_shadow_pass_or_array",3,adapter)
    path=root/"r51-raw"
    raw={p.name:p.read_bytes() for p in path.iterdir() if p.is_file() and not p.is_symlink()}
    need(set(raw)=={f"{m}-{r}.rgba" for m in range(3) for r in ROLES},"R51 exact all30 raw")
    markers=[line[line.index("R51_SHADOW_"):] for line in log.splitlines() if "R51_SHADOW_" in line]
    modes=[m for m in markers if m.startswith("R51_SHADOW_ADAPTER\t")]
    need(len(modes)==3,"R51 three modes")
    for mode,tier,samples in [(0,"WebGpuFull",1),(1,"WebGpuFull",4),(2,"WebGl2Downlevel",1)]:
        need(modes[mode]==f"R51_SHADOW_ADAPTER\t{mode}\t{tier}\t{samples}\t{adapter}","R51 exact mode")
    rows=[m for m in markers if m.startswith("R51_SHADOW_ROW\t")]
    need(len(rows)==30,"R51 30 actual role rows")
    positive=[]
    for mode in range(3):
        images={}
        for i,role in enumerate(ROLES):
            fields=rows[mode*10+i].split("\t")
            need(fields[:3]==["R51_SHADOW_ROW",str(mode),role] and len(fields)==10,"R51 exact row")
            layers,allocated,passes,res,draws,coverage=map(int,fields[3:9])
            pixel=bytes(map(int,fields[9].split(",")))
            data=raw[f"{mode}-{role}.rgba"]
            need(len(data)==97*97*4 and data[3::4]==b"\xff"*(97*97),"R51 complete opaque RGBA")
            actual_cov=sum(max(data[j:j+3])>0 for j in range(0,len(data),4))
            center=(97*48+48)*4
            expect=11 if role in SHADOWS else 0
            need((layers,allocated,passes,draws)==(expect,)*4,"R51 exact map/pass/draw")
            need((res==256 if expect else res in (16,256)) and actual_cov==coverage and coverage>1000 and data[center:center+4]==pixel,"R51 actual raw-derived coverage/center")
            images[role]=data
        reference=images["disabled"]
        for role in ("empty","filtered","masked","offscreen_disabled","empty_after","empty_again"):
            need(images[role]==reference,"R51 empty/full exact")
        need(images["offscreen"]==images["offscreen_again"],"R51 warm exact")
        blocked=images["offscreen"]
        dark=sum(any(reference[i+k]-blocked[i+k]>=8 for k in range(3)) for i in range(0,len(reference),4))
        delta=sum(max(0,reference[center+k]-blocked[center+k]) for k in range(3))
        need(dark>100 and delta>20,"R51 actual positive shadow")
        positive.append(f"R51_SHADOW_POSITIVE\t{mode}\t{dark}\t{delta}")
    need([m for m in markers if m.startswith("R51_SHADOW_POSITIVE\t")]==positive,"R51 exact positive rows")
    invalid=[m for m in markers if m.startswith("R51_SHADOW_INVALID_EXTENT\t")]
    need(len(invalid)==6,"R51 six extent denials")
    for i,m in enumerate(invalid):
        tag,mode,too_large,limit=m.split("\t")
        need(int(mode)==i//2 and int(too_large)==int(limit)+1 and 0<int(limit)<65536,"R51 extent row")
    need(markers[-1]=="R51_SHADOW_FINISHED\t30\t0","R51 terminal")
    need(len(markers)==43,"R51 exact marker inventory")
    return {"log":info,"raw":{k:meta(v) for k,v in sorted(raw.items())},"positive":positive}


def seams(root,adapter):
    log,info=selected(root,"r28","biased_point_shadow_receiver_uses_the_face_that_covers_it",3,adapter)
    rows=re.findall(r"(?m)(tilted seam [+-]X|away from seam|horizontal floor with overscan|same tilted receiver, spot): open=\[([0-9, ]+)\] blocker_no_shadow=\[([0-9, ]+)\] blocked=\[([0-9, ]+)\]",log)
    need([r[0] for r in rows]==list(SEAMS)*3,"R28 complete15 seam roles")
    result=[]
    for name,a,b,c in rows:
        a,b,c=[tuple(map(int,s.split(", "))) for s in (a,b,c)]
        need(len(a)==4 and a[0]>100 and a==b and c==(0,0,0,255),"R28 actual same-device center controls")
        result.append({"case":name,"open":a,"unshadowed":b,"blocked":c})
    return {"log":info,"rows":result}


def decode_png(data):
    need(data.startswith(b"\x89PNG\r\n\x1a\n"),"PNG signature")
    pos=8;chunks=[];parts=[]
    while pos<len(data):
        n=struct.unpack_from(">I",data,pos)[0]
        tag=data[pos+4:pos+8];payload=data[pos+8:pos+8+n]
        need(pos+12+n<=len(data) and zlib.crc32(tag+payload)==struct.unpack_from(">I",data,pos+8+n)[0],"PNG chunk CRC")
        chunks.append(tag)
        if tag==b"IHDR":
            need(payload==struct.pack(">2I5B",320,200,8,6,0,0,0),"PNG exact RGBA descriptor")
        if tag==b"IDAT":parts.append(payload)
        if tag==b"IEND":need(payload==b"","PNG IEND")
        pos+=n+12
    need(chunks==[b"IHDR"]+[b"IDAT"]*len(parts)+[b"IEND"] and len(parts)>0,"PNG exact chunk inventory")
    raw=zlib.decompress(b"".join(parts));stride=1280
    need(len(raw)==(stride+1)*200,"PNG exact expanded size")
    out=bytearray();previous=bytearray(stride)
    for y in range(200):
        row=bytearray(raw[y*(stride+1)+1:(y+1)*(stride+1)])
        tag=raw[y*(stride+1)]
        # The exact existing encoder selects Sub or Up; no source change.
        need(tag in (1,2),"PNG filter from actual encoder")
        if tag==1:
            for i in range(4,stride):row[i]=(row[i]+row[i-4])&255
        else:
            for i in range(stride):row[i]=(row[i]+previous[i])&255
        out.extend(row);previous=row
    return bytes(out)


def image_pairs(root,adapter):
    light,li=selected(root,"lights","local_shadows_and_area_lights_agree_with_cpu",2,adapter)
    draw,di=selected(root,"draw","shadow_switches_match",1,adapter)
    lrows=re.findall(r"(?m)([a-z0-9-]+): mean difference ([0-9.]+) of 255, (\d+) lit pixels",light)
    drows=re.findall(r"(?m)(shadow-switches): mean difference ([0-9.]+) of 255",draw)
    need([r[0] for r in lrows]==list(LIGHTS) and len(drows)==1,"actual adjacent image roster")
    files={p.name:p.read_bytes() for p in (root/"images").iterdir() if p.is_file() and not p.is_symlink()}
    need(set(files)=={name+"-"+side+".png" for name in (*LIGHTS,"shadow-switches") for side in ("cpu","gpu")},"complete eighteen PNG")
    result=[]
    for name,mean,*lit in [*lrows,*drows]:
        cpu_data=files[name+"-cpu.png"];gpu_data=files[name+"-gpu.png"]
        cpu,gpu=decode_png(cpu_data),decode_png(gpu_data)
        total=sum(abs(a-b) for i,(a,b) in enumerate(zip(cpu,gpu,strict=True)) if i%4!=3)
        actual_mean=total/(320*200*3)
        need(actual_mean<1.5 and format(actual_mean,".3f" if lit else ".4f")==mean,"actual complete RGB MAE and exact reported display")
        if lit:need(sum(x>60 for x in cpu[::4])==int(lit[0]) and int(lit[0])>4000,"current CPU lit witness")
        result.append({"scene":name,"cpuPng":meta(cpu_data),"gpuPng":meta(gpu_data),"cpuRGBA":meta(cpu),"gpuRGBA":meta(gpu),"mean":actual_mean})
    return {"lightsLog":li,"drawLog":di,"images":result}


def main():
    a=argparse.ArgumentParser();a.add_argument("--root",type=Path,required=True);a.add_argument("--primary",type=Path,required=True);a.add_argument("--out",type=Path,required=True);args=a.parse_args()
    adapter=json.loads(args.primary.read_text())["adapter"]
    numeric,ninfo=selected(args.root,"numeric","scene::point_shadow_faces::tests::represented_bounds_keep_touching_uncertain_and_overflowing_faces",0,adapter)
    r={"classification":"actual current adjacent software shadow controls (no historical raw equality claimed)","numeric":ninfo,"r51":r51(args.root,adapter),"r28":seams(args.root,adapter),"imagePairs":image_pairs(args.root,adapter)}
    args.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print("R81 adjacent actual PASS: numeric1 R51raw30 R28centers15 current image pairs9")


if __name__=="__main__":main()
