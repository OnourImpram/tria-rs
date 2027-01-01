#!/usr/bin/env python3
"""Pure R109 literal BMP32 BGRX wire and archived witness verifier; never renders."""
import argparse,csv,hashlib,json,re,struct,math,zlib
from collections import Counter
from pathlib import Path
H="e033bceda63f7a7411d476398c90603b1f4214c529a9fd17629e3c9b624652ef"
OLD_WEB_MARKER="0dd757aeab4dc0f00e5c9b2c579615ddde9c435ed77f05706333fe86daa53174"
OLD="U:BMP image layout (expected 24-bit BI_RGB)"
R87="091ffefd6f688f318d56224f26119048ded09ad0c19ec54466ee9c31caad389d"
HISTORIC="c4495c4eedc54840229f7365212f950175fd362d8aed1354aebd9574003afbc6"
NATIVE=("r109_bgrx_legacy_and_unselected_controls","r109_bgrx_valid_owned_pixels","r109_bgrx_typed_boundaries","r109_bgrx_owned_mtl_stage_glb")
WEB=("R109 opaque BMP32 BGRX base entry remains model-free","R109 opaque BMP32 BGRX retained legacy and unselected sidecar controls","R109 opaque BMP32 BGRX actual legal sidecar colors, origins and ownership","R109 opaque BMP32 BGRX malformed sidecars are typed and atomic")
sha=lambda b:hashlib.sha256(b).hexdigest()
def unique_json(line):
    def pairs(a):
        out={}
        for k,v in a:
            assert k not in out;k0=k;out[k0]=v
        return out
    return json.loads(line,object_pairs_hook=pairs)
def binary(s):
    b=bytes.fromhex(s);assert b.hex()==s;return b
def texthex(s):return s.encode().hex()
def native_rows(raw,tag):
    out=[]
    for line in raw.splitlines():
        if tag+" " not in line:continue
        a,b=line.split(tag+" ",1)
        assert not a or re.fullmatch(r"test [A-Za-z0-9_:]+ \.\.\. ",a)
        p={}
        for item in b.split(" "):
            k,v=item.split("=",1);assert k not in p;p[k]=v
        out.append(p)
    return out
def keyed(rows):
    mapped={r["case"]:r for r in rows};assert len(mapped)==len(rows);return mapped
def png_rgba(b):
    assert b[:8]==b"\x89PNG\r\n\x1a\n";p=8;idat=[];header=None
    while p<len(b):
        n=struct.unpack_from(">I",b,p)[0];tag=b[p+4:p+8];v=b[p+8:p+8+n];crc=struct.unpack_from(">I",b,p+8+n)[0]
        assert zlib.crc32(tag+v)==crc;p+=12+n
        if tag==b"IHDR":header=struct.unpack(">IIBBBBB",v)
        if tag==b"IDAT":idat.append(v)
        if tag==b"IEND":break
    assert p==len(b) and header
    w,h,depth,color,cm,fm,im=header;assert depth==8 and color in (2,6) and cm==fm==im==0
    q=3 if color==2 else 4;size=w*q;r=zlib.decompress(b"".join(idat));assert len(r)==h*(size+1)
    previous=[0]*size;rgba=[]
    def paeth(a,b,c):
        p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
        return a if pa<=pb and pa<=pc else b if pb<=pc else c
    for y in range(h):
        f=r[y*(size+1)];row=list(r[y*(size+1)+1:(y+1)*(size+1)]);assert 0<=f<=4
        for i in range(size):
            a=row[i-q] if i>=q else 0;b=previous[i];c=previous[i-q] if i>=q else 0
            row[i]=(row[i]+(0,a,b,(a+b)//2,paeth(a,b,c))[f])&255
        for i in range(0,size,q):rgba.extend(row[i:i+q]+([255] if q==3 else []))
        previous=row
    return w,h,bytes(rgba)
def model_glb(b,c):
    assert b[:4]==b"glTF" and struct.unpack_from("<II",b,4)==(2,len(b))
    n,kind=struct.unpack_from("<I4s",b,12);assert kind==b"JSON"
    j=json.loads(b[20:20+n]);start=28+n;length,kind=struct.unpack_from("<I4s",b,20+n)
    assert kind==b"BIN\0" and start+length==len(b)
    assert len(j["materials"])==1
    m=j["materials"][0];t=j["textures"][m["pbrMetallicRoughness"]["baseColorTexture"]["index"]];image=j["images"][t["source"]]
    assert image["mimeType"]=="image/png"
    view=j["bufferViews"][image["bufferView"]];assert view["buffer"]==0
    off=view.get("byteOffset",0);p=b[start+off:start+off+view["byteLength"]]
    w,h,pixels=png_rgba(p)
    assert (w,h,pixels.hex())==(int(c["w"]),int(c["h"]),c["rgba"])
    return sha(b)
def bitmap(c,admit32):
    """Independent selected wire classifier and top-left pixel oracle."""
    b=binary(c["wire"]);cap,dim,pixels=map(int,(c["byteCap"],c["dimensionCap"],c["pixelCap"]))
    def no(error):return error,None
    if len(b)>cap:return no("L:encoded image bytes")
    assert b[:2]==b"BM"
    if len(b)<54:return no("D:truncated BMP header")
    size,res1,res2,off=struct.unpack_from("<IHHI",b,2)
    dib,w,h,planes,depth,comp,image_size,_,_,used,important=struct.unpack_from("<IiiHHIIiiII",b,14)
    if dib!=40:return no("U:BMP DIB header (expected 40-byte BITMAPINFOHEADER)")
    if size!=len(b):return no("D:BMP file size mismatch")
    if res1 or res2:return no("D:invalid BMP reserved fields")
    if off!=54:return no("U:BMP pixel offset (expected 54)")
    if w<=0 or h in (0,-2**31):return no("D:invalid BMP dimensions")
    if planes!=1:return no("D:invalid BMP plane count")
    if comp!=0 or depth not in ((24,32) if admit32 else (24,)):return no(OLD)
    if used or important:return no("U:BMP palette metadata")
    h_abs=abs(h)
    if w>dim or h_abs>dim:return no("L:BMP image dimensions")
    if w*h_abs>pixels:return no("L:BMP image pixels")
    n=depth//8;stride=((w*n+3)//4)*4;payload=stride*h_abs
    if image_size not in (0,payload):return no("D:BMP image size mismatch")
    if len(b)-54!=payload:return no("D:BMP pixel payload length mismatch")
    assert (w,h_abs)==(int(c["w"]),int(c["h"]))
    ordered=[]
    for i in range(h_abs):
        row=i if h<0 else h_abs-1-i
        for x in range(w):
            blue,green,red=b[54+row*stride+x*n:54+row*stride+x*n+3]
            ordered.extend([red,green,blue,255])
    return "-",bytes(ordered)
def fixtures(repo):
    raw=(repo/"crates/tria/tests/r109-bmp32-bgrx.tsv").read_bytes();assert sha(raw)==H
    old=(repo/"crates/tria/tests/r87_bmp24.rs").read_bytes();assert sha(old)==R87
    rows=list(csv.DictReader(raw.decode().splitlines(),delimiter="\t"))
    assert len(rows)==len({x["case"] for x in rows})==58
    assert Counter(x["group"] for x in rows)=={"legacy":10,"target-legal":12,"target-denial":13,"retained-denial":23}
    assert Counter(x["group"] for x in rows if x["web"]=="1")=={"legacy":10,"target-legal":11,"target-denial":11,"retained-denial":22}
    assert {x["case"] for x in rows if x["model"]=="1"}=={"healthy-24-w3-bottom","bgrx-w1-bottom","bgrx-w3-top","bgrx-zero-size-bottom","r87-original-rgba32"}
    for c in rows:
        b=binary(c["wire"]);positive=c["group"] in ("legacy","target-legal")
        if b.startswith(b"BM"):
            for phase,key in ((False,"oldError"),(True,"newError")):
                e,pixels=bitmap(c,phase);assert e==c[key],(c["case"],e,c[key])
                if pixels is not None:assert pixels==binary(c["rgba"])
        else:
            assert c["case"] in ("healthy-tga","healthy-png") and positive and c["oldError"]==c["newError"]=="-"
        if positive:
            rw,rh,rgba=png_rgba(binary(c["png"]))
            assert (rw,rh,rgba.hex())==(int(c["w"]),int(c["h"]),c["rgba"])
            assert all(x==255 for x in rgba[3::4])
        else:assert c["png"]==c["rgba"]=="-"
        if c["case"]=="r87-original-rgba32":
            m=re.search(rb'"w3-bottom",\s*3,\s*2,\s*"([0-9a-f]+)"',old)
            prior=bytearray.fromhex(m[1].decode());prior[28:30]=struct.pack("<H",32)
            assert b==prior and sha(b)==HISTORIC and c["rgba"]=="112233ff994455ffe5d477ffaabbccff11ddeeffb2a109ff"
        if c["case"]=="bgrx-all-reserved-byte-values":assert b[57::4]==bytes(range(256))
    return rows
def native(cs,stdout,stderr,rc,old):
    assert rc==(101 if old else 0)
    assert set(re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ",stdout))==set(NATIVE)
    failed=set(NATIVE[1:]) if old else set()
    assert stdout.count("test result: "+("FAILED" if old else "ok")+". "+str(4-len(failed))+" passed; "+str(len(failed))+" failed; 0 ignored;")==1
    for name in NATIVE:assert len(re.findall(r"(?m)^[ \t]+"+name+r"$",stdout))==(name in failed)
    combined=stdout+"\n"+stderr
    for group in ("valid","denial","model"):assert combined.count("R109_BMP32_BGRX_REQUIRED "+group)==int(old)
    assert len(re.findall(r"(?m)^thread .* panicked at ",combined))==len(failed)
    assert not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr)
    a=keyed(native_rows(stdout,"R109_BMP_NATIVE"));assert set(a)=={x["case"] for x in cs}
    for c in cs:
        historical=old and c["group"].startswith("target")
        positive=c["group"]=="legacy" or c["group"]=="target-legal" and not old
        expected={"case":c["case"],"group":c["group"],"old":str(historical).lower(),"width":c["w"],"height":c["h"],"bytes_cap":c["byteCap"],"dim_cap":c["dimensionCap"],"pixels_cap":c["pixelCap"],"wire":c["wire"],"rgba":c["rgba"] if positive else "-","error":"-" if positive else texthex(c["oldError"] if historical else c["newError"]),"source_owned":"true"}
        assert a[c["case"]]==expected,c["case"]
    models=keyed(native_rows(stdout,"R109_BMP_MODEL"));assert set(models)=={c["case"] for c in cs if c["model"]=="1"}
    for c in cs:
        if c["model"]!="1":continue
        r=models[c["case"]];historical=old and c["group"]=="target-legal"
        if historical:
            assert r=={"case":c["case"],"old":"true","wire":c["wire"],"error":texthex(OLD),"reference_rgba":c["rgba"],"owned":"true"}
        else:
            assert set(r)=={"case","old","wire","rgba","frame","depth","glb","owned","reference_exact","roundtrip_exact"}
            assert all(r[k]==v for k,v in {"case":c["case"],"old":"false","wire":c["wire"],"rgba":c["rgba"],"owned":"true","reference_exact":"true","roundtrip_exact":"true"}.items())
            frame,depth,glb=[binary(r[k]) for k in ("frame","depth","glb")]
            assert len(frame)==len(depth)==32*24*4 and any(frame[i] for i in range(len(frame)) if i%4!=3)
            assert all(math.isfinite(v[0]) for v in struct.iter_unpack("<f",depth))
            model_glb(glb,c)
    terminals=native_rows(stdout,"R109_BMP_TERMINAL")
    assert {r["group"]:r for r in terminals}=={g:{"group":g,"total":str(total),"missing":str(missing if old else 0)} for g,total,missing in [("valid",12,12),("denial",13,13),("model",5,4)]} and len(terminals)==3
    raw=[l for l in stdout.splitlines() if l.startswith("R109_BMP_") or re.search(r"test [A-Za-z0-9_:]+ \.\.\. R109_BMP_",l)]
    assert len(raw)==66
    return {"status":"PASS","phase":"old" if old else "green","nativeRows":58,"modelRows":5,"oldValues":29 if old else 0,"markerSha256":sha("\n".join(raw).encode()),"rows":a,"modelRowsRaw":models,"terminalRows":terminals}
def err(s):
    return "asset: "+{"U":"unsupported asset feature","D":"decoding failed","L":"asset limit exceeded"}[s[0]]+": "+s[2:]
def web(cs,stdout,stderr,rc,old):
    assert rc==(1 if old else 0) and stderr==""
    names=re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$",stdout)
    assert names==[("not ok" if old and i>=3 else "ok",str(i),n) for i,n in enumerate(WEB,1)]
    for k,n in (("tests",4),("pass",2 if old else 4),("fail",2 if old else 0),("cancelled",0),("skipped",0),("todo",0)):
        assert re.findall(r"(?m)^# "+k+r" (\d+)$",stdout)==[str(n)]
    for s in ("valid","denial"):
        assert stdout.count("R109_BMP32_BGRX_WEB_REQUIRED "+s)==int(old)
    raw=[l.removeprefix("# R109_BMP_WEB ") for l in stdout.splitlines() if l.startswith("# R109_BMP_WEB ")]
    assert len(raw)==55
    a=keyed([unique_json(x) for x in raw]);want={c["case"]:c for c in cs if c["web"]=="1"};assert set(a)==set(want)|{"base"}
    assert a["base"]=={"case":"base","group":"base","old":False,"modelFree":True,"owned":True,"rgba":want["healthy-24-w3-bottom"]["rgba"]}
    for name,c in want.items():
        r=a[name];historical=old and c["group"].startswith("target")
        positive=c["group"]=="legacy" or c["group"]=="target-legal" and not old
        assert all(r[k]==v for k,v in {"case":name,"group":c["group"],"old":historical,"wire":c["wire"],"owned":True}.items())
        if positive:
            assert set(r)=={"case","group","old","wire","ids","frameSha256","glbSha256","glbBytes","rgba","referenceExact","roundtripExact","owned"}
            assert r["rgba"]==c["rgba"] and r["referenceExact"] is r["roundtripExact"] is True
            assert type(r["glbBytes"])==int and r["glbBytes"]>100
            for k in ("frameSha256","glbSha256"):assert re.fullmatch(r"[0-9a-f]{64}",r[k])
            assert set(r["ids"])=={"root","node","geometry","material","texture"} and all(type(v)==int and v>=0 for v in r["ids"].values())
        else:
            assert set(r)=={"case","group","old","wire","error","before","after","next","atomic","recovered","owned"}
            assert r["error"]==err(c["oldError"] if historical else c["newError"])
            assert r["atomic"] is r["recovered"] is True and r["before"]==r["after"] and re.fullmatch(r"[0-9a-f]{64}",r["before"])
            assert set(r["next"])=={"root","node","geometry","material","texture"} and all(type(v)==int and v>=0 for v in r["next"].values())
    digest=sha("\n".join(raw).encode())
    if old:assert digest==OLD_WEB_MARKER
    return {"status":"PASS","phase":"old" if old else "green","webRows":55,"oldValues":22 if old else 0,"markerSha256":digest,"rows":a,"rawMarkerRows":raw}
def official(cs,stdout,stderr,rc):
    assert rc==0 and stderr==""
    raw=[l.removeprefix("R109_BMP_OFFICIAL ") for l in stdout.splitlines() if l.startswith("R109_BMP_OFFICIAL ")]
    expected={c["case"]:c for c in cs if c["wire"].startswith("424d") and c["group"] in ("legacy","target-legal")}
    assert len(raw)==len(expected)==20 and len(stdout.splitlines())==21
    meta=[unique_json(l.removeprefix("R109_BMP_OFFICIAL_META ")) for l in stdout.splitlines() if l.startswith("R109_BMP_OFFICIAL_META ")]
    assert len(meta)==1
    pins={"src/loaders/ImageLoader.js":"1ff900a403c9dd1cfa32eddb795fe11007e58b23a5c01ae8374c24cfc28c3a88",
          "src/loaders/TextureLoader.js":"dcb288b122419e2d9fc148d493e520c9f86b4e41c4400ff5982cf19dfe7b78a0",
          "examples/jsm/loaders/MTLLoader.js":"19ea5563d215d4b2bb4ac2f8d84a6f2cb208d0ef560c7c4946e09ac6c29a919e",
          "build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
          "build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"}
    served={"/three.core.js":pins["build/three.core.js"],"/three.module.js":pins["build/three.module.js"]}
    assert meta[0]=={"revision":188,"playwright":"1.62.1","browserVersion":"151.0.7922.34","headless":True,"servedModules":served,"sourcePins":pins,"browserImageDelegation":True}
    actual=keyed([unique_json(x) for x in raw]);assert set(actual)==set(expected)
    for name,c in expected.items():
        assert actual[name]=={"case":name,"revision":188,"wire":c["wire"],"width":int(c["w"]),"height":int(c["h"]),"rawRgba":c["rgba"],"opaque":True,"browserImage":True,"rawParity":True}
    return {"status":"PASS","officialRows":20,"scope":"Browser image delegation only; no renderer parity claim","metadata":meta[0],"rows":actual,"markerSha256":sha("\n".join(raw).encode())}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",required=True,type=Path);p.add_argument("--scope",choices=["native","web","official"],required=True);p.add_argument("--phase",choices=["old","green"],required=True)
    p.add_argument("--stdout",type=Path,required=True);p.add_argument("--stderr",type=Path,required=True);p.add_argument("--exit",type=Path,required=True)
    a=p.parse_args();cs=fixtures(a.repo);stdout=a.stdout.read_bytes();stderr=a.stderr.read_bytes();rc=int(a.exit.read_text());old=a.phase=="old"
    args=(cs,stdout.decode(),stderr.decode(),rc)
    r=official(*args) if a.scope=="official" else (native if a.scope=="native" else web)(*args,old)
    print(json.dumps({**r,"stdoutSHA256":sha(stdout),"stderrSHA256":sha(stderr),"stdoutBytes":len(stdout),"stderrBytes":len(stderr),"exit":rc},sort_keys=True,separators=(",",":")))
