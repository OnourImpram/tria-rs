#!/usr/bin/env python3
"""Independent archive-side verification of the exact fixed Tria A/B report."""
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct
import subprocess
import sys
import zlib

W, H = 800, 600
BASE = "5eb7081541b8d589fe745fd1b38f6885406d786a"
VARIANTS = ("baseline", "candidate")
PALETTE = ((97, 173, 246), (246, 158, 97), (97, 218, 184), (229, 215, 249))
FIXTURE_SHA = {16: "e6c6baafa25626fe611727ec9b6d0318c1d3704bc77589e90555523dced9d797", 32: "7912bb141a41b1be993b39ee89ad283bea5e981a72a1ed8acce5665dc1fa70ca"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def png_rgba(raw):
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    at, idat, header, end = 8, bytearray(), None, False
    while at < len(raw):
        assert not end and at + 12 <= len(raw)
        n, kind = struct.unpack(">I4s", raw[at:at + 8])
        assert at + 12 + n <= len(raw)
        payload = raw[at + 8:at + 8 + n]
        assert zlib.crc32(kind + payload) == struct.unpack(">I", raw[at + 8 + n:at + 12 + n])[0]
        if kind == b"IHDR":
            assert at == 8 and n == 13
            header = struct.unpack(">IIBBBBB", payload)
        elif kind == b"IDAT":
            idat.extend(payload)
        elif kind == b"IEND":
            assert n == 0
            end = True
        elif kind == b"tRNS":
            raise AssertionError("unexpected alpha encoding")
        at += n + 12
    assert end and at == len(raw) and header in [(W, H, 8, c, 0, 0, 0) for c in (2, 6)]
    channels = 3 if header[3] == 2 else 4
    stride = W * channels
    expected = H * (stride + 1)
    dec = zlib.decompressobj()
    data = dec.decompress(idat, expected + 1)
    assert len(data) == expected and dec.eof and not dec.unused_data and not dec.unconsumed_tail
    previous = bytearray(stride)
    out = bytearray()
    for y in range(H):
        filter_type = data[y * (stride + 1)]
        row = bytearray(data[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        assert 0 <= filter_type <= 4
        for x in range(stride):
            a = row[x - channels] if x >= channels else 0
            b = previous[x]
            c = previous[x - channels] if x >= channels else 0
            if filter_type == 1:
                row[x] = (row[x] + a) & 255
            elif filter_type == 2:
                row[x] = (row[x] + b) & 255
            elif filter_type == 3:
                row[x] = (row[x] + ((a + b) // 2)) & 255
            elif filter_type == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[x] = (row[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        if channels == 4:
            out.extend(row)
        else:
            for x in range(0, stride, 3):
                out.extend(row[x:x + 3])
                out.append(255)
        previous = row
    return bytes(out)


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def inspect(raw, side):
    assert len(raw) == W * H * 4
    counts = [0] * 4
    for off in range(0, len(raw), 4):
        r, g, b, a = raw[off:off + 4]
        assert a == 255
        if (r, g, b) == (0, 0, 0):
            continue
        matches = [i for i, rgb in enumerate(PALETTE) if max(abs(r-rgb[0]), abs(g-rgb[1]), abs(b-rgb[2])) <= 2]
        assert len(matches) == 1
        counts[matches[0]] += 1
    foreground = sum(counts)
    assert .08 <= foreground / (W * H) <= .25 and all(n >= foreground * .1 for n in counts)
    half = side // 2
    for row, col in [(0, 0), (0, side-1), (side-1, 0), (side-1, side-1), (half, half), (half-1, half), (half, half-1)]:
        cell = 2 / side
        x, y, z = f32(-1+(col+.5)*cell), f32(1-(row+.5)*cell), f32(((row+col)%3-1)*cell*.08)
        depth = 3-z-f32(cell*.72)/2
        tangent = math.tan(f32(math.pi/3)/2)
        px = math.floor((.5+.5*x/(depth*tangent*(W/H)))*W)
        py = math.floor((.5-.5*y/(depth*tangent))*H)
        assert max(abs(v-w) for v,w in zip(raw[4*(py*W+px):4*(py*W+px)+3],PALETTE[(row+2*col)%4])) <= 2
    return foreground, counts


def pair(a, b):
    union = intersection = delta = 0
    for pos in range(0, len(a), 4):
        x, y = a[pos:pos+3], b[pos:pos+3]
        on_x, on_y = x != b"\0\0\0", y != b"\0\0\0"
        if on_x or on_y:
            union += 1
            intersection += on_x and on_y
            delta += sum(abs(i-j) for i,j in zip(x,y))
    assert union
    iou, mae = intersection / union, delta / (3 * union)
    assert iou >= .97 and mae <= 5
    return {"union": union, "intersection": intersection, "maskIou": iou, "unionRgbMae": mae}


def stats(n):
    return {"instances": n, "triangles": n*12, "drawCalls": 1, "shadowDrawCalls": 0, "residentMeshes": 1, "residentTextures": 0}


def verify_device(device, reference, profile, timed=False):
    assert device["canvasPhysical"] == device["canvasCss"] == [W, H]
    assert device["devicePixelRatio"] == 1 and device["visible"] is True and device["profile"] == profile
    adapter = device["adapter"]
    assert adapter["vendor"] and adapter["architecture"] and adapter["isFallbackAdapter"] is True
    assert isinstance(device["deviceId"],int) and device["deviceId"] > 0 and isinstance(device["configurationId"],int) and device["configurationId"] > 0
    assert isinstance(device["format"],str) and device["format"]
    for key in ("adapter","deviceId","configurationId","format","features"):
        assert device[key] == reference[key]
    if timed:
        assert device["physicalBefore"] == [W,H] and device["dprBefore"] == 1


def draw_guard(raw, variant, n, device):
    assert raw["calls"] == 2 and raw["counts"] == [1] and raw["unknown"] == 0 and len(raw["draws"]) == 2
    a,b = raw["draws"]
    common = {"first":0,"firstInstance":0,"topology":"triangle-list","samples":1,"deviceId":device}
    ea = {"method":"drawIndexed","count":36,"instances":n,"baseVertex":0,"vertexEntry":"vs_main","fragmentEntry":"fs_main" if variant=="baseline" else "fs_unlit_opaque_untextured",**common}
    eb = {"method":"draw","count":3,"instances":1,"vertexEntry":"vs_fullscreen","fragmentEntry":"fs_main",**common}
    label = "Tria PBR opaque cull" if variant=="baseline" else "Tria untextured opaque unlit cull"
    assert a["pipelineLabel"] in (None,label) and b["pipelineLabel"] in (None,"Tria Post -> target")
    assert {k:v for k,v in a.items() if k!="pipelineLabel"} == ea and {k:v for k,v in b.items() if k!="pipelineLabel"} == eb


def same(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:same(a[k],b[k])
    elif isinstance(a,list):
        assert len(a)==len(b)
        for x,y in zip(a,b):same(x,y)
    elif isinstance(a,(int,float)) and not isinstance(a,bool):
        assert math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-9),(a,b)
    else:
        assert a==b


def describe(raw):
    ordered=sorted(raw); m=statistics.median(ordered)
    return {"samples":len(raw),"medianMs":m,"p95Ms":ordered[math.ceil(.95*len(raw))-1],"minMs":ordered[0],"maxMs":ordered[-1],"madMs":statistics.median(abs(v-m) for v in ordered)}


def timing_row(row, passes, reference, profile, n):
    assert row["stats"] == stats(n) and row["frameStats"] == [stats(n)]*passes
    assert all(len(row[k])==passes for k in ("submission","fenceWait","completion","devices"))
    for s,f,c,d in zip(row["submission"],row["fenceWait"],row["completion"],row["devices"]):
        assert all(math.isfinite(v) for v in (s,f,c)) and s>=0 and f>=0 and c>0 and c+1e-6>=s+f
        verify_device(d,reference,profile,True)


def schedule(raw,passes,refs,profile,n):
    assert len(raw)==8
    for block in range(2):
        names=("baseline","candidate","candidate","baseline") if block==0 else ("candidate","baseline","baseline","candidate")
        for position,variant in enumerate(names):
            slot=raw[block*4+position]
            assert (slot["block"],slot["position"],slot["variant"])==(block,position,variant)
            timing_row(slot["row"],passes,refs[variant],profile,n)


def summarize(slots):
    result={v:{k:describe([x for s in slots if s["variant"]==v for x in s["row"][k]]) for k in ("submission","fenceWait","completion")} for v in VARIANTS}
    result["baselineOverCandidateCompletion"]=result["baseline"]["completion"]["medianMs"]/result["candidate"]["completion"]["medianMs"]
    return result


def source_verify(variant, roots, receipt, candidate):
    root=roots[variant]
    revision=BASE if variant=="baseline" else candidate
    def git(*args):return subprocess.check_output(["git",*args],cwd=root,text=True).strip()
    assert git("rev-parse","HEAD")==receipt["revision"]==revision and git("rev-parse","HEAD^{tree}")==receipt["tree"]
    assert not git("status","--porcelain","--untracked-files=no")
    pkg="packages/tria-web"
    paths=set(git("ls-files",pkg+"/src",pkg+"/tsconfig.json",pkg+"/package.json",pkg+"/wasm",pkg+"/examples").splitlines())
    assert paths==set(receipt["sourceFiles"])
    for path, row in receipt["sourceFiles"].items():
        f=root/path;assert f.is_file() and not f.is_symlink()
        body=f.read_bytes();assert row=={"bytes":len(body),"sha256":digest(body)}
    binding_raw=(root/pkg/"wasm/BUILD_BINDING.json").read_bytes()
    binding=json.loads(binding_raw)
    assert receipt["binding"]=={"sha256":digest(binding_raw),"inputCount":len(binding["inputs"]["files"]),"outputCount":len(binding["outputs"]),"outputs":binding["outputs"]}
    for path, expected in {**binding["inputs"]["files"],**binding["outputs"]}.items():
        assert digest((root/path).read_bytes())==expected
    for path,row in receipt["served"].items():
        assert path.startswith("/"+pkg+"/")
        key=path[1:]
        if key.startswith(pkg+"/dist/"):
            assert row==receipt["emitted"][key[len(pkg)+1:]]
        else:
            assert row==receipt["sourceFiles"][key]


def main(argv):
    directory, base, target, candidate, output=map(Path,argv)
    candidate=str(candidate)
    report=json.loads((directory/"tria-ab.json").read_bytes())
    assert report["schema"]==1 and report["status"]=="VERIFIED"
    assert report["viewport"]=={"width":W,"height":H,"samples":1,"devicePixelRatio":1}
    assert report["config"]=={"sides":[16,32],"warmBlocks":2,"warmPasses":1,"blocks":2,"passes":3}
    profile=report["browser"]
    assert profile["requestedProfile"]=="software-vulkan-headful" and profile["mode"]=="headful-x11" and profile["browserVersion"]
    assert report["tools"]=={"typescript":"6.0.2","playwright":"1.62.1"}
    roots={"baseline":base,"candidate":target}
    for variant in VARIANTS:source_verify(variant,roots,report["variants"][variant],candidate)
    assert set(report["harness"])=={"scripts/benchmark-tria-ab.mjs","scripts/tria-ab-gate.mjs","scripts/same-scene-browser.mjs","scripts/same-scene-gate.mjs","scripts/same-scene-observers.mjs","scripts/browser-launch.cjs"}
    for path,h in report["harness"].items():assert digest((target/path).read_bytes())==h
    for filename in ("same-scene.html","same-scene.mjs","same-scene-page.mjs"):
        key="packages/tria-web/examples/"+filename
        assert report["variants"]["baseline"]["sourceFiles"][key]==report["variants"]["candidate"]["sourceFiles"][key]
    seen={"tria-ab.json"}
    def read(e):
        name=e["file"];assert Path(name).name==name and name not in seen
        seen.add(name);p=directory/name;assert p.is_file() and not p.is_symlink()
        raw=p.read_bytes();assert len(raw)==e["bytes"] and digest(raw)==e["sha256"]
        return raw
    results=[]
    assert [w["side"] for w in report["workloads"]]==[16,32]
    for item in report["workloads"]:
        side=item["side"];n=side*side
        assert item["instances"]==n and item["triangles"]==12*n and item["status"]=="VERIFIED" and item["fixtureSha256"]==FIXTURE_SHA[side]
        refs={};cpu={};scenes={};images={}
        for variant in VARIANTS:
            route=item[variant];c=route["cpu"];cpu[variant]=read(c["rgba"])
            assert png_rgba(read(c["png"]))==cpu[variant]
            scenes[variant]=read(c["scene"])
            assert c["telemetry"]["nodes"]==c["telemetry"]["draws"]==n and c["telemetry"]["triangles"]==12*n
            fg,counts=inspect(cpu[variant],side); assert c["visual"]["foreground"]==fg and c["visual"]["paletteCounts"]==counts
            assert route["setup"]["backend"]=="webgpu" and route["setup"]["reused"] is False
            served=report["variants"][variant]["served"]
            for row in route["received"]:
                assert row["status"]==200 and {"bytes":row["bytes"],"sha256":row["sha256"]}==served[row["path"]]
            for name in ("examples/same-scene.html","examples/same-scene.mjs","examples/same-scene-page.mjs","dist/gpu.js","wasm/tria_wasm_gpu.js","wasm/tria_wasm_gpu_bg.wasm"):
                assert "/packages/tria-web/"+name in {r["path"] for r in route["received"]}
            refs[variant]=route["pre"]["device"]
            for phase in ("pre","post"):
                pic=route[phase];dev=pic["device"];verify_device(dev,refs[variant],profile)
                assert pic["stats"]==stats(n) and pic["screenshotPhysical"]==[W,H]
                draw_guard(pic["sampleEvidence"],variant,n,dev["deviceId"])
                raw=read(pic["rgba"]);assert png_rgba(read(pic["png"]))==raw
                fg,counts=inspect(raw,side);assert pic["visual"]["foreground"]==fg and pic["visual"]["paletteCounts"]==counts
                same(pair(cpu[variant],raw),pic["pairedCpu"])
                images[(variant,phase)]=raw
        assert cpu["baseline"]==cpu["candidate"] and scenes["baseline"]==scenes["candidate"]
        assert all(raw==images[("baseline","pre")] for raw in images.values())
        for k in ("adapter","format","features"):assert refs["baseline"][k]==refs["candidate"][k]
        for v in VARIANTS:timing_row(item["first"][v],1,refs[v],profile,n)
        schedule(item["warm"],1,refs,profile,n);schedule(item["measured"],3,refs,profile,n)
        summary=summarize(item["measured"])
        summary["blocks"]=[{"block":b,**summarize(item["measured"][b*4:b*4+4])} for b in range(2)]
        same(summary,item["summary"])
        results.append({"side":side,"rgbaSha256":digest(images[("baseline","pre")]),"cpuSha256":digest(cpu["baseline"]),"summary":summary})
    assert seen=={p.name for p in directory.iterdir()} and len(seen)==29
    output.write_text(json.dumps({"verified":True,"reportSha256":digest((directory/"tria-ab.json").read_bytes()),"images":12,"rgba":12,"scenes":4,"workloads":results},indent=2)+"\n")
    print("Independent exact A/B images, timing samples, provenance and native draw receipt verified.")


if __name__=="__main__":
    if len(sys.argv)!=6:raise SystemExit("verify-tria-ab.py RESULT_DIR BASELINE_ROOT CANDIDATE_ROOT CANDIDATE_SHA RECEIPT")
    main(sys.argv[1:])
