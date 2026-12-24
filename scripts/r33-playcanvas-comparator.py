#!/usr/bin/env python3
"""Prepare exact existing PLY + pinned PlayCanvas build, then independently read 3 screenshots."""
import argparse
import base64
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import shutil
import struct
import tarfile
import urllib.request
import zipfile
import zlib

ARCHIVE_SHA = "6a6713a8d09bf1fe9f459a5457c57089115967591c1da787ede5de34b1718424"
PLY_SHA = "4b09c439070339a711329d307ec15d2130389ad576e0121def67b1962de35972"
PC_URL = "https://registry.npmjs.org/playcanvas/-/playcanvas-2.24.3.tgz"
PC_VERSION = "2.24.3"
PC_SOURCE = "2e89103f489f54078202535e498b5eefc7e261cc"
PC_SHA = "eef45e6e249d0595bad064a763886aaba4493a839a5bdca8b6eea24de31fa5ac"
PC_INTEGRITY = "sha512-ai+kWEg3ERFk4ktSmPe/bN+fBb0PObWp1rZI1dixaDbv1NxP6SkwHKVHn9YoKNBNxCJqYs1DCpAicO+HAQ904A=="
PC_BYTES = 13352427
SIZE = 65

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

def verify_original(path):
    raw = path.read_bytes()
    assert len(raw) == 21374 and sha(raw) == ARCHIVE_SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == 22 and z.testzip() is None
        assert all("/" not in n and n not in (".", "..") for n in names)
        hashes = {}
        for line in z.read("SHA256SUMS").decode().splitlines():
            digest, name = line.split(maxsplit=1)
            name = name.removeprefix("./")
            assert name not in hashes and sha(z.read(name)) == digest
            hashes[name] = digest
        assert set(hashes) == set(names) - {"SHA256SUMS"}
        ply = z.read("external-classic.ply")
        serializer = json.loads(z.read("serializer-receipt.json"))
        cpu = json.loads(z.read("tria-cpu-receipt.json"))
    assert len(ply) == 1774 and sha(ply) == PLY_SHA
    assert serializer["sha256"] == cpu["artifactSha256"] == PLY_SHA
    assert serializer["count"] == 1 and serializer["shDegree"] == 3
    assert cpu["allSemanticAssertionsPassed"] and cpu["noGpuRendererCreated"]
    assert [x["name"] for x in cpu["results"]] == ["front", "back", "side"]
    assert [[*x["center"]] for x in cpu["results"]] == [[137,179,179,255], [211,179,179,255], [179,188,179,255]]
    return ply, serializer, cpu

def prepare(original, site, evidence):
    # Never regenerate the source PLY. The exact earlier original ZIP is a Git blob
    # on the helper parent and is verified before extracting the one file.
    ply, serializer, cpu = verify_original(original)
    site.mkdir(parents=True, exist_ok=False)
    evidence.mkdir(parents=True, exist_ok=True)
    (site / "external-classic.ply").write_bytes(ply)
    dump(site / "expected.json", {"row": serializer["row"], "plySha256": PLY_SHA})
    # Only the exact engine archive from the verified lock; no code execution or
    # npm install for this dependency. Reject all foreign URLs and excessive bytes.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            raise RuntimeError("unapproved archive redirect")
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(PC_URL, timeout=60) as response:
        assert response.geturl() == PC_URL
        packed = response.read(PC_BYTES + 1)
    assert len(packed) == PC_BYTES and sha(packed) == PC_SHA
    assert "sha512-" + base64.b64encode(hashlib.sha512(packed).digest()).decode() == PC_INTEGRITY
    total = 0
    count = 0
    seen = set()
    fflate = None
    with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as tar:
        # Read/copy files only from the exact ESM subtree. No extraction of symlinks,
        # absolute names, parent paths, executable scripts or native archives.
        for member in tar:
            name = PurePosixPath(member.name)
            assert not name.is_absolute() and ".." not in name.parts and name.parts[:1] == ("package",)
            assert member.name not in seen and (member.isfile() or member.isdir())
            seen.add(member.name)
            if member.name == "package/package.json":
                assert member.isfile() and member.size < 100_000
                manifest = json.load(tar.extractfile(member))
                assert manifest["name"] == "playcanvas" and manifest["version"] == PC_VERSION
                assert manifest["license"] == "MIT" and manifest["module"] == "build/playcanvas/src/index.js"
                dump(evidence / "playcanvas-package.json", manifest)
            # The pinned official build generates this single bundled local import
            # beside src (utils/esbuild-build-target.mjs rewriteFflate/writeFflate).
            # Keep an exact filename whitelist: no extra package, dependency or CDN.
            if member.name == "package/build/playcanvas/modules/fflate/esm/browser.js":
                assert member.isfile() and 0 < member.size <= 262144 and fflate is None
                fflate = tar.extractfile(member).read()
                assert len(fflate) == member.size
                dst = site / "modules/fflate/esm/browser.js"
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(fflate)
            prefix = ("package", "build", "playcanvas", "src")
            if name.parts[:len(prefix)] != prefix or not member.isfile():
                continue
            tail = name.parts[len(prefix):]
            assert tail and member.size <= 8_000_000
            total += member.size
            count += 1
            assert total <= 80_000_000 and count <= 10_000
            target = site.joinpath("playcanvas", *tail)
            assert not target.exists()
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            assert target.stat().st_size == member.size
    assert (site / "playcanvas/index.js").is_file() and (evidence / "playcanvas-package.json").is_file()
    assert fflate is not None and (site / "modules/fflate/esm/browser.js").is_file()
    dump(evidence / "inputs.json", {
        "originalArchive": {"artifact": 17790614146, "run": 51644553178, "bytes": 21374, "sha256": ARCHIVE_SHA},
        "ply": {"bytes": len(ply), "sha256": PLY_SHA, "count": 1, "shDegree": 3},
        "officialEngine": {"version": PC_VERSION, "source": PC_SOURCE, "url": PC_URL, "bytes": PC_BYTES,
                           "sha256": PC_SHA, "integrity": PC_INTEGRITY, "license": "MIT",
                           "servedEsmFiles": count, "servedEsmBytes": total,
                           "bundledFflate": {"path": "modules/fflate/esm/browser.js", "bytes": len(fflate), "sha256": sha(fflate)}},
        "historicalTriaCpu": {"scope": cpu["scope"], "moduleSha256": cpu["moduleSha256"],
                               "bindingSha256": cpu["bindingSha256"], "results": cpu["results"]},
        "noSerializerReexecution": True, "noTriaReexecution": True,
    })
    print("Exact original PLY and official PlayCanvas ESM + bundled fflate verified; no serializer/npm execution")

def paeth(a, b, c):
    p = a+b-c
    pa,pb,pc = abs(p-a),abs(p-b),abs(p-c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c

def decode_png(raw):
    # Independent bounded PNG decoder for Playwright's ordinary noninterlaced RGB(A)
    # canvas screenshots; no additional image library or network dependency.
    assert raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) <= 1_000_000
    pos = 8
    idat = bytearray()
    header = None
    ended = False
    while pos < len(raw):
        assert pos + 12 <= len(raw)
        length = struct.unpack_from(">I", raw, pos)[0]
        tag = raw[pos+4:pos+8]
        assert pos+12+length <= len(raw)
        data = raw[pos+8:pos+8+length]
        assert zlib.crc32(tag+data) & 0xffffffff == struct.unpack_from(">I", raw,pos+8+length)[0]
        pos += 12 + length
        if tag == b"IHDR":
            assert header is None and length == 13
            header = struct.unpack(">IIBBBBB", data)
        elif tag == b"IDAT":
            assert header is not None
            idat.extend(data)
        elif tag == b"IEND":
            assert length == 0 and pos == len(raw)
            ended = True
            break
    assert ended and header is not None
    w,h,depth,color,comp,fil,interlace = header
    assert (w,h,depth,comp,fil,interlace) == (SIZE,SIZE,8,0,0,0) and color in (2,6)
    bpp = 3 if color==2 else 4
    stride = bpp*w
    expect = (stride+1)*h
    dec = zlib.decompressobj()
    filtered = dec.decompress(idat, expect+1)
    assert len(filtered) == expect and dec.eof and not dec.unused_data and not dec.unconsumed_tail
    rgba = bytearray()
    prev = bytearray(stride)
    for y in range(h):
        row = bytearray(filtered[y*(stride+1)+1:(y+1)*(stride+1)])
        mode = filtered[y*(stride+1)]
        assert 0 <= mode <= 4
        for i in range(stride):
            a = row[i-bpp] if i>=bpp else 0
            b = prev[i]
            c = prev[i-bpp] if i>=bpp else 0
            guess = (0, a, b, (a+b)//2, paeth(a,b,c))[mode]
            row[i] = (row[i]+guess)&255
        for i in range(0,stride,bpp):
            rgba.extend(row[i:i+3]); rgba.append(row[i+3] if bpp==4 else 255)
        prev = row
    return rgba

def moments(rgba):
    def pixel(x,y):
        i=4*(y*SIZE+x)
        return list(rgba[i:i+4])
    center=pixel(32,32)
    assert center[2] > 40 and center[3] == 255
    assert all(max(pixel(x,y)[:3]) <= 2 for x,y in [(0,0),(64,0),(0,64),(64,64)])
    weighted=[(x,y,pixel(x,y)[2]) for y in range(SIZE) for x in range(SIZE)]
    total=sum(w for x,y,w in weighted)
    assert total>0
    mx=sum(x*w for x,y,w in weighted)/total
    my=sum(y*w for x,y,w in weighted)/total
    xx=sum((x-mx)**2*w for x,y,w in weighted)/total
    xy=sum((x-mx)*(y-my)*w for x,y,w in weighted)/total
    yy=sum((y-my)**2*w for x,y,w in weighted)/total
    assert xx>0 and yy>0 and abs(mx-32)<2 and abs(my-32)<2
    changed=sum(max(rgba[i:i+3])>2 for i in range(0,len(rgba),4))
    assert changed>20 and changed<SIZE*SIZE//2
    return {"center":center, "redBlue":center[0]/center[2], "greenBlue":center[1]/center[2],
            "changed":changed, "centroid":[mx,my], "moments":[xx,xy,yy],
            "correlation":xy/math.sqrt(xx*yy), "verticalRatio":yy/xx,
            "rgbaSha256":sha(rgba)}

def analyze(evidence):
    inputs=json.loads((evidence/"inputs.json").read_text())
    browser=json.loads((evidence/"browser-receipt.json").read_text())
    assert browser["allThreeActualFencedFrames"] and browser["renderer"]=="WebGPU-raster-CPU-sort"
    assert browser["plySha256"]==inputs["ply"]["sha256"]==PLY_SHA
    assert browser["numSplats"]==1 and browser["shBands"]==3
    assert not browser["errors"] and not browser["nonLoopbackRequests"]
    historical=inputs["historicalTriaCpu"]["results"]
    observations=[]
    for name in ["front","back","side"]:
        raw=(evidence/(name+".png")).read_bytes()
        rgba=decode_png(raw)
        (evidence/(name+".rgba")).write_bytes(rgba)
        observations.append({"name":name,**moments(rgba),"pngSha256":sha(raw)})
    f,b,s=observations
    # Within this independent renderer; compare only directional color and axis witnesses.
    # No cross-renderer byte, absolute radiometry, size, speed or quality equality.
    def checks(a):
        f,b,s=a
        assert f["redBlue"]+0.04 < s["redBlue"] < b["redBlue"]-0.04
        assert s["greenBlue"] > max(f["greenBlue"],b["greenBlue"])+0.01
        assert f["correlation"] < -0.35 and b["correlation"] > 0.35 and s["verticalRatio"] > 2
    checks(observations); checks(historical)
    result={"scope":"Actual one-splat independent PlayCanvas WebGPU software raster CPU-sort, compared with earlier historical Tria CPU directional and axis witnesses only",
            "samePlySha256":PLY_SHA,"independentPlayCanvas":observations,"historicalTriaCpu":historical,
            "rankAndAxisChecksPassedBoth":True,"noPhysicalHardwareOrSpeedParityClaim":True}
    dump(evidence/"comparison.json", result)
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="mode",required=True)
    p=sub.add_parser("prepare")
    p.add_argument("--original",type=Path,required=True)
    p.add_argument("--site",type=Path,required=True)
    p.add_argument("--evidence",type=Path,required=True)
    a=sub.add_parser("analyze");a.add_argument("--evidence",type=Path,required=True)
    args=parser.parse_args()
    if args.mode=="prepare": prepare(args.original,args.site,args.evidence)
    else: analyze(args.evidence)
