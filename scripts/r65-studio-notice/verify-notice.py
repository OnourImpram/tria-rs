#!/usr/bin/env python3
"""Independent R65 test-only raw notice/fallback classifier; no browser execution."""
import argparse
import base64
import binascii
import gzip
import hashlib
import json
import math
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path

A="22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b"
T="932a4155d861d4b64e1c8369b5b5869dfced3be6"
OLD_INPUT="bb2b425029d943ba6ef5c2e71c3871794b13f2780c7da50b9743128d485dc22e"
OLD_TEMPLATE="9c0de6bf75005602086768fc8b7fd4347271686d263a77344dd22b72e7e8de1a"
PREFIX="GPU unavailable; running real Rust/WASM CPU renderer."
SHORT="R65 controlled WebGL2 rejection"
LONG="R65 controlled long reason "+("0123456789ABCDEFGHIJ"*20)
LOADING="Initializing Tria.rs v1.0.0 WebAssembly engine…"
SIZES=[("reported",1280,937),("wide",1440,900),("medium",1020,768),("breakpoint-above",961,768),("breakpoint",960,768),("tablet",768,1024),("mobile",390,844),("narrow",320,568)]
NODES={"viewport","notice","footer","hint","transport","hud","play","scrub","timeval","out","in","reset"}
BUTTONS=("play","scrub","out","in","reset")
CONTROL_RECTS=("play","scrub","timeval","out","in","reset")
H=lambda b:hashlib.sha256(b).hexdigest()

def strict_json(raw):
    def pairs(items):
        d={}
        for k,v in items:
            assert k not in d
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def regular(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p.absolute(),p
    return p.read_bytes()

def number(v):
    assert type(v) in (float,int) and math.isfinite(v)
    return v

def rect(r):
    assert set(r)=={"left","right","top","bottom","width","height"}
    for n in r.values(): number(n)
    assert r["width"]>=0 and r["height"]>=0
    assert abs(r["right"]-r["left"]-r["width"])<=.02 and abs(r["bottom"]-r["top"]-r["height"])<=.02
    return r

def inside(a,b,eps=1):
    return a["left"]>=b["left"]-eps and a["right"]<=b["right"]+eps and a["top"]>=b["top"]-eps and a["bottom"]<=b["bottom"]+eps

def area(a,b):
    return max(0,min(a["right"],b["right"])-max(a["left"],b["left"]))*max(0,min(a["bottom"],b["bottom"])-max(a["top"],b["top"]))

def layout_flags(row):
    n=row["nodes"];notice=n["notice"]["rect"];vp=n["viewport"]["rect"]
    intersections={k:area(notice,n[k]["rect"]) for k in ("hint","transport",*CONTROL_RECTS) if n[k]["visible"]}
    overlap=any(v>.5 for v in intersections.values())
    clipped=(not inside(notice,vp) or n["notice"]["scrollWidth"]>n["notice"]["clientWidth"]+1 or
             n["notice"]["scrollHeight"]>n["notice"]["clientHeight"]+1 or
             any(not inside(t,notice) for t in row["textRects"]))
    hits=all(h["ok"] for h in row["hits"])
    return {"overlap":overlap,"clipped":clipped,"hitsPassed":hits,"targetPassed":not overlap and not clipped and hits},intersections

def png_chunks(data):
    assert data[:8]==b"\x89PNG\r\n\x1a\n"
    pos=8;chunks=[]
    while pos<len(data):
        size=struct.unpack(">I",data[pos:pos+4])[0];kind=data[pos+4:pos+8]
        assert pos+12+size<=len(data)
        payload=data[pos+8:pos+8+size];crc=struct.unpack(">I",data[pos+8+size:pos+12+size])[0]
        assert binascii.crc32(kind+payload)&0xffffffff==crc
        chunks.append((kind,payload));pos+=size+12
        if kind==b"IEND":break
    assert pos==len(data) and chunks[0][0]==b"IHDR" and chunks[-1]==(b"IEND",b"")
    w,h,depth,color,comp,filt,interlace=struct.unpack(">IIBBBBB",chunks[0][1])
    assert w>0 and h>0 and w*h<=16777216 and comp==filt==0
    return w,h,depth,color,interlace,chunks

def png_nonblank(data):
    # Standard PNG color type 2/6, non-interlaced 8-bit actual Playwright capture.
    w,h,depth,color,interlace,chunks=png_chunks(data);assert depth==8 and color in (2,6) and interlace==0
    channels=3 if color==2 else 4;stride=w*channels
    raw=zlib.decompress(b"".join(b for k,b in chunks if k==b"IDAT"))
    assert len(raw)==h*(stride+1)
    xs=[min(w-1,int((x+.5)*w/min(128,w))) for x in range(min(128,w))]
    ys=[min(h-1,int((y+.5)*h/min(96,h))) for y in range(min(96,h))]
    chosen=set(ys);samples=[];prev=bytearray(stride)
    def paeth(a,b,c):
        p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
        return a if pa<=pb and pa<=pc else b if pb<=pc else c
    for y in range(h):
        start=y*(stride+1);f=raw[start];row=bytearray(raw[start+1:start+1+stride]);assert f in range(5)
        if f:
            for i in range(stride):
                a=row[i-channels] if i>=channels else 0;b=prev[i];c=prev[i-channels]if i>=channels else 0
                v=a if f==1 else b if f==2 else (a+b)//2 if f==3 else paeth(a,b,c)
                row[i]=(row[i]+v)&255
        if y in chosen:
            samples.extend(tuple(row[x*channels:x*channels+3]) for x in xs)
        prev=row
    colors=len(set(samples));assert colors>=16
    bins={}
    for color in samples:
        key=tuple(v>>4 for v in color);bins[key]=bins.get(key,0)+1
    coverage=1-max(bins.values())/len(samples);assert coverage>=.004
    return {"independentColors":colors,"independentCoverage":coverage,"width":w,"height":h}

class Evidence:
    def __init__(self,root):
        self.root=root;self.names=set()
    def file(self,name,expected,bytes_,digest):
        assert name==expected and re.fullmatch(r"[A-Za-z0-9_-]+\.(?:rgba|png)",name) and name not in self.names
        self.names.add(name)
        raw=regular(self.root/name);assert len(raw)==bytes_ and H(raw)==digest
        return raw
    def frame(self,f,label,previous=0):
        assert f["scene"]==0 and f["name"]=="glTF PBR Gallery" and f["backend"]=="CPU · Rust/WASM"
        assert type(f["serial"])is int and f["serial"]>previous
        w,h=f["width"],f["height"];assert type(w)is type(h)is int and 0<w<=720 and 0<h<=720
        raw=self.file(f["file"],"native-"+label+".rgba",f["bytes"],f["sha256"])
        assert len(raw)==w*h*4
        colors=len({v[0] for v in struct.iter_unpack("<I",raw)})
        assert colors==f["uniqueColors"] and colors>32
        return f
    def geometry(self,row,phase,label,w,h,expected):
        assert (row["phase"],row["label"],row["w"],row["h"])==(phase,label,w,h)
        assert row["innerWidth"]==w and row["innerHeight"]==h and row["documentWidth"]<=w+1
        assert set(row["nodes"])==NODES
        for key,n in row["nodes"].items():
            b=rect(n["rect"])
            assert type(n["visible"])is type(n["hidden"])is bool
            assert n["visible"]==(not n["hidden"] and n["display"]!="none" and n["visibility"]=="visible" and b["width"]>0 and b["height"]>0),key
            for k in ("clientWidth","clientHeight","scrollWidth","scrollHeight"):assert number(n[k])>=0
        n=row["nodes"];vp=n["viewport"]["rect"];notice=n["notice"]
        assert n["viewport"]["visible"] and n["footer"]["visible"] and n["transport"]["visible"]
        assert notice["visible"] and notice["role"]=="status" and notice["text"]==expected
        assert all(n[k]["visible"] and inside(n[k]["rect"],vp) for k in CONTROL_RECTS)
        assert row["textRects"]
        for t in row["textRects"]:rect(t)
        expected_hits=[(k,u,.5) for k in BUTTONS for u in (.5,.25,.75)]
        assert [(x["key"],x["u"],x["v"])for x in row["hits"]]==expected_hits
        for hit in row["hits"]:
            assert type(hit["ok"])is bool;b=n[hit["key"]]["rect"]
            assert abs(hit["x"]-(b["left"]+b["width"]*hit["u"]))<1e-6 and abs(hit["y"]-(b["top"]+b["height"]*hit["v"]))<1e-6
            if hit["ok"]:assert hit["hitTag"] is not None
        flags,intersections=layout_flags(row)
        assert all(row[k]==value for k,value in flags.items())
        s=row["screenshot"];png=self.file(s["file"],"geometry-"+phase+"-"+label+".png",s["bytes"],s["sha256"])
        pw,ph,*_=png_chunks(png);assert abs(pw-vp["width"])<=2 and abs(ph-vp["height"])<=2
        return {"phase":phase,"label":label,"size":[w,h],"intersections":intersections,"hudIntersection":area(notice["rect"],n["hud"]["rect"]) if n["hud"]["visible"]else 0,"flags":flags,"screenshotSha256":s["sha256"]}

def state(s):
    assert s["hash"] in ("#cpu","#webgl2") and s["sceneParam"]=="gltf-pbr-gallery" and s["scene"]==0
    assert type(s["gen"])is int and s["gen"]>=0 and type(s["serial"])is int and s["serial"]>=0
    for k in ("hasGpu","autoDisabled","playing","noticeHidden"):assert type(s[k])is bool
    for k in ("yaw","pitch","zoom","t"):number(s[k])
    return s

def forced(s):
    state(s)
    assert s["gen"]==0 and s["state"]=="Init" and not s["hasGpu"] and s["engine"]=="cpu" and not s["autoDisabled"]
    assert s["backend"]=="CPU · Rust/WASM" and s["hash"]=="#cpu" and s["share"]=="cpu" and not s["playing"] and s["noticeHidden"] and s["notice"]==""
def trace(rows):
    assert isinstance(rows,list)and rows
    last=-1
    for e in rows:
        assert number(e["at"])>=last;last=e["at"]
        assert type(e["hidden"])is bool and type(e["autoDisabled"])is bool and type(e["gen"])is int and type(e["serial"])is int
        assert isinstance(e["text"],str)and isinstance(e["display"],str)
    return rows

def announcements(rows,gen):
    return [e for e in trace(rows) if not e["hidden"] and e["display"]!="none" and e["gen"]==gen and e["text"].startswith(PREFIX)]

def terminal(s,g):
    state(s);assert s["gen"]==g and s["state"]=="Failed" and not s["hasGpu"] and s["engine"]=="cpu" and s["autoDisabled"]

def expire(rows,text,gen):
    events=[e for e in trace(rows)if e["text"]==text and e["gen"]==gen and not e["hidden"] and e["display"]!="none"]
    assert events;start=events[0]["at"]
    end=next(e["at"] for e in rows if e["text"]==text and e["gen"]==gen and e["hidden"] and e["at"]>=start)
    assert 4300<=end-start<=20000
    return end-start

def inspect(raw,ev,expected):
    assert raw["schema"]=="tria-r65-studio-notice-browser-v1" and raw["playwright"]=="1.62.1"
    assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+",raw["browser"])
    assert raw["signals"]=={"errors":[],"external":[],"http":[]}
    g=raw["geometry"];boot=g["boot"]
    assert boot=={"used":1,"bytes":raw["source"]["wasmBytes"],"digest":raw["source"]["wasmSha256"],"restored":True,"complete":True,"released":False,"studioNull":True}
    first=ev.frame(g["forcedFrame"],"forced-boot");forced(g["forced"])
    rows=trace(g["bootTrace"]);assert rows[0]["text"]==LOADING and not rows[0]["hidden"] and any(x["text"]=="" and x["hidden"] for x in rows)
    assert not announcements(rows,0)
    result=[]
    for phase,text in (("loading",LOADING),("long",PREFIX+" "+LONG[:320])):
        assert len(g[phase])==len(SIZES)
        result.extend(ev.geometry(row,phase,*spec,text) for row,spec in zip(g[phase],SIZES,strict=True))
    assert [x["label"]for x in g["interactions"]]==["reported","mobile","narrow"]
    for i in g["interactions"]:
        b,p,q,s,z,reset=[state(i[k])for k in ("before","play","paused","scrub","zoomed","reset")]
        for x in (b,p,q,s,z,reset):assert x["notice"]==PREFIX+" "+LONG[:320] and not x["noticeHidden"] and x["backend"]=="CPU · Rust/WASM"
        assert not b["playing"] and p["playing"] and p["playLabel"]=="Pause" and p["serial"]>b["serial"]
        assert not q["playing"] and q["playLabel"]=="Play" and s["serial"]>q["serial"] and s["t"]==.02 and s["timeText"]=="0.02s"
        assert z["serial"]>s["serial"] and z["zoom"]<s["zoom"]
        assert reset["zoom"]==1 and reset["yaw"]==.65 and reset["pitch"]==.28 and reset["t"]==0 and reset["timeText"]=="0.00s"
        ev.frame(i["frame"],"interact-"+i["label"],z["serial"])
    assert [x["label"]for x in g["otherFrames"]]==[x[0]for x in SIZES if x[0]not in ("reported","mobile","narrow")]
    for x in g["otherFrames"]:ev.frame(x["frame"],"layout-"+x["label"])
    assert g["cleared"]["noticeHidden"] and g["cleared"]["notice"]==""
    assert [x["scenario"]for x in raw["rejections"]]==["empty-error","empty-string","short","long"]
    rejections=[]
    for row in raw["rejections"]:
        case=row["scenario"];before=ev.frame(row["first"],"before-"+case);forced(row["before"])
        assert row["prep"]=={"noWebGpu":True}
        terminal(row["terminal"],1);terminal(row["after"],1);assert row["after"]["backend"]=="CPU · Rust/WASM"
        assert row["restored"]=={"calls":[{"kind":"webgl2","id":"gpu","connected":True,"current":True}],"restored":True}
        after=ev.frame(row["finalFrame"],"after-"+case,before["serial"])
        # Both observations are the same paused native CPU authored scene; a
        # controlled acquisition failure cannot mutate its framebuffer.
        assert before["width"]==after["width"] and before["height"]==after["height"] and before["sha256"]==after["sha256"]
        tr=trace(row["trace"]);assert tr[0]["hidden"] and tr[0]["text"]=="" and tr[0]["gen"]==0
        visible=announcements(tr,1);assert not announcements(tr,0)
        text=PREFIX+" "+(SHORT if case=="short"else LONG[:320]) if case in ("short","long")else None
        assert row["expected"]==text
        if text is not None:
            assert visible and all(x["text"]==text for x in visible)
            target=True
        else:
            target=bool(visible) and all(x["text"]==PREFIX for x in visible)
            if expected=="old":
                assert not visible and row["terminal"]["noticeHidden"] and row["terminal"]["notice"]==""
            else:assert target
        assert row["targetPassed"]==target
        if case=="short":
            elapsed=expire(tr,text,1)
            assert abs(elapsed-row["expirationMs"])<1e-6 and row["after"]["noticeHidden"] and row["after"]["notice"]==text
        else:assert row["expirationMs"]is None
        rejections.append({"case":case,"announcements":len(visible),"targetPassed":target,"expiryMs":row["expirationMs"],"nativeBeforeAfterExact":True})
    timers=raw["timers"];before=ev.frame(timers["first"],"stale-before");forced(timers["before"])
    st=timers["stale"];assert st["current"] is False and st["old"] is False and st["restored"]
    assert st["calls"]==[{"index":0,"id":"gpu","current":True},{"index":1,"id":"gpu","current":True}]
    current={"gen":2,"state":"Failed","text":PREFIX+" R65 current-generation rejection","hidden":False,"autoDisabled":True}
    assert st["currentState"]==st["after"]==current
    sr=trace(timers["staleTrace"])
    assert any(not x["hidden"] and x["gen"]==2 and x["text"]==current["text"]for x in sr)
    assert not any("R65 stale rejection" in x["text"] for x in sr)
    after=ev.frame(timers["finalFrame"],"stale-after",before["serial"]);assert before["sha256"]==after["sha256"]
    rr=trace(timers["replacementTrace"])
    aa=next(x for x in rr if x["text"]=="R65 timer A" and not x["hidden"])
    bb=next(x for x in rr if x["text"]=="R65 timer B" and not x["hidden"])
    assert bb["at"]>aa["at"] and bb["gen"]==aa["gen"]==2
    dt=expire(rr,"R65 timer B",2);assert abs(dt-timers["replacementExpiryMs"])<1e-6
    sticky=timers["sticky"];assert sticky["elapsed"]>=4500 and sticky["visible"] and sticky["text"]=="R65 persistent notice" and sticky["cleared"]
    ss=trace(timers["stickyTrace"])
    assert any(x["text"]=="R65 persistent notice" and not x["hidden"]for x in ss)and any(x["text"]=="" and x["hidden"]for x in ss)
    assert not any(x["text"]=="R65 persistent notice" and x["hidden"]for x in ss)
    w=raw["webgl"];assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+",w["browser"])
    s=state(w["state"]);assert s["hash"]=="#webgl2" and s["share"]=="webgl2" and s["gen"]==1 and s["state"]=="Ready" and s["hasGpu"] and s["engine"]=="auto" and not s["autoDisabled"] and s["backend"].startswith("WebGL2") and s["noticeHidden"] and s["notice"]==""
    assert "--use-angle=swiftshader" in w["args"] and "--use-gl=angle" in w["args"]
    assert w["profile"]=="default" and w["mode"]=="headless" and w["headless"]is True
    v=w["pixels"];cs=v["canvasState"]
    assert v["gpuFence"]["kind"]=="webgl2" and v["gpuFence"]["serial"]==v["renderSerial"]==cs["serial"]>0
    assert cs["scene"]=="0" and cs["backend"]==s["backend"] and not cs["hidden"] and not cs["documentHidden"]
    assert v["colors"]>=16 and v["coverage"]>=.004 and v["occupiedCells"]>=2
    png=ev.file(w["file"],"genuine-webgl2.png",w["bytes"],v["sha256"]);ind=png_nonblank(png);assert (ind["width"],ind["height"])==(v["width"],v["height"])
    attempts=v["captureAttempts"];rejected=v["rejectedCaptures"]
    assert type(attempts)is int and 1<=attempts<=3 and len(rejected)==attempts-1
    last=0
    for f in w["rejectedFiles"]:
        i=f["attempt"];assert type(i)is int and last<i<attempts;last=i
        b=ev.file(f["file"],"genuine-webgl2-attempt"+str(i)+".png",f["bytes"],f["sha256"]);png_chunks(b)
        if "sha256" in rejected[i-1]:assert f["sha256"]==rejected[i-1]["sha256"]
    for i,q in enumerate(rejected,1):
        assert q["reason"]
        if "sha256" in q:assert any(f["attempt"]==i for f in w["rejectedFiles"])
    layout=all(x["flags"]["targetPassed"]for x in result);targets=layout and all(x["targetPassed"]for x in rejections)
    assert raw["layoutPassed"]==layout and raw["targetPassed"]==targets
    if expected=="old":assert not targets and sum(not x["targetPassed"]for x in rejections)==2
    else:assert targets
    assert ev.names=={p.name for p in ev.root.iterdir() if p.suffix in (".png",".rgba")}
    return {"layoutRows":result,"layoutGaps":sum(not x["flags"]["targetPassed"]for x in result),"fallbackRows":rejections,
        "controlledEmptyTerminalGaps":sum(not x["targetPassed"]for x in rejections),"genuineWebgl2":{"backend":s["backend"],"raw":ind,"sha256":v["sha256"]},
        "forcedCpuHealthy":True,"currentGenerationIsolation":True,"replacementExpiryMs":dt,"stickyClear":True,
        "nativeRawCount":sum(x.endswith(".rgba")for x in ev.names),"pngCount":sum(x.endswith(".png")for x in ev.names),"targetPassed":targets}

def source_pin(a,raw):
    source=a.source.resolve()
    G=lambda *args:subprocess.check_output(["git","-C",str(source),*args])
    head,tree=G("rev-parse","HEAD","HEAD^{tree}").decode().split()
    assert G("status","--porcelain","--untracked-files=no")==b""
    names=set(G("ls-files","-z").decode().split("\0")[:-1])
    sys.path.insert(0,str(source/"scripts"))
    from artifact_inputs import verify_binding,input_snapshot
    binding_bytes=regular(a.binding.resolve());binding=strict_json(binding_bytes)
    built=regular(a.studio.resolve());m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",built);assert m
    wasm=gzip.decompress(base64.b64decode(m[1],validate=True));assert wasm[:8]==b"\0asm\x01\0\0\0"
    verify_binding(source,names,"studio",binding,{"dist/Tria-Studio.html":a.studio.resolve()})
    snap=input_snapshot(source,names,"studio");assert snap==binding["inputs"] and H(wasm)==binding["embedded_wasm_sha256"]
    pin={"commit":head,"tree":tree,"templateSha256":H((source/"apps/studio/index.html").read_bytes()),"htmlSha256":H(built),"htmlBytes":len(built),
        "bindingSha256":H(binding_bytes),"inputSha256":snap["sha256"],"inputCount":len(snap["files"]),"wasmSha256":H(wasm),"wasmBytes":len(wasm)}
    assert raw["source"]==pin
    for n,h in snap["files"].items():
        assert H(G("show",head+":"+n))==H((source/n).read_bytes())==h
    if a.expect=="old":
        assert G("rev-parse",A+"^{tree}").decode().strip()==T and (snap["sha256"],len(snap["files"]),pin["templateSha256"])==(OLD_INPUT,215,OLD_TEMPLATE)
        for n,h in snap["files"].items():assert H(G("show",A+":"+n))==h
    return pin

def main():
    p=argparse.ArgumentParser();p.add_argument("--source",required=True,type=Path);p.add_argument("--studio",required=True,type=Path);p.add_argument("--binding",required=True,type=Path)
    p.add_argument("--raw",required=True,type=Path);p.add_argument("--evidence",required=True,type=Path);p.add_argument("--runner-exit",required=True,type=Path)
    p.add_argument("--expect",required=True,choices=("old","desired"));p.add_argument("--receipt",required=True,type=Path);a=p.parse_args()
    b=regular(a.raw.resolve());raw=strict_json(b)
    rc=regular(a.runner_exit.resolve());assert rc==(b"1\n" if a.expect=="old"else b"0\n")
    pin=source_pin(a,raw)
    result=inspect(raw,Evidence(a.evidence.resolve()),a.expect)
    out={"schema":"tria-r65-studio-notice-independent-v1","classification":"observed_empty_terminal_gap_with_qualified_geometry" if a.expect=="old" else "observed_notice_and_terminal_no_gap",
        "expect":a.expect,"runnerExit":int(rc),"source":pin,"rawSha256":H(b),"rawBytes":len(b),**result}
    a.receipt.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n");print(json.dumps({k:v for k,v in out.items()if k!="layoutRows"},sort_keys=True))
if __name__=="__main__":main()
