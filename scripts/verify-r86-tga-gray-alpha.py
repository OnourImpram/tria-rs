#!/usr/bin/env python3
"""Independent R86 literal wire/actual-log checks (no Tria invocation)."""
import argparse
import hashlib
import json
import math
import re
import struct
import zlib
from pathlib import Path

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    obj = {}
    for k, v in pairs:
        need(k not in obj, "duplicate JSON field " + k)
        obj[k] = v
    return obj

def strict_json(raw):
    return json.loads(raw, object_pairs_hook=unique)

def read_json_line(row):
    return strict_json(row)

RGBA = bytes.fromhex("11111100111111004040407fffffffff000000ff8080804080808040c8c8c801")
LOGICAL = (((17,0),(17,0),(64,127),(255,255)), ((0,255),(128,64),(128,64),(200,1)))
ID = b"R86"
FOOT = bytes(8) + b"TRUEVISION-XFILE.\0"
UNKNOWN = "unrecognized image encoding (expected PNG, JPEG, WebP or TGA)"
PAYLOAD = "TGA grayscale-alpha payload length mismatch"
METADATA = "TGA grayscale-alpha extension or developer data"
WRAP = "TGA grayscale-alpha RLE repeat exceeds scanline"
OBJ = (b"mtllib gray-alpha.mtl\no r86-sheet\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\n"
       b"vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n")
MTL = b"newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./gray alpha.tga\n"

def header(kind, w, h, depth, attr, ident=b"", cmap=0, first=0, n=0, bits=0):
    return struct.pack("<BBBHHBHHHHBB",len(ident),cmap,kind,first,n,bits,0,0,w,h,depth,attr) + ident

def raw_pixels(row):
    return bytes(x for p in row for x in p)

def rle_row(row):
    out = bytearray()
    i = 0
    while i < len(row):
        n = 1
        while n < 128 and i + n < len(row) and row[i+n] == row[i]:
            n += 1
        if n > 1:
            out.extend((128 | (n-1), *row[i]))
            i += n
        else:
            start = i
            i += 1
            while i < len(row) and i-start < 128 and not (i+1 < len(row) and row[i] == row[i+1]):
                i += 1
            out.append(i-start-1)
            out.extend(raw_pixels(row[start:i]))
    return bytes(out)

def valid_cases():
    out = {}
    for label, attr in (("ul",0x28),("ur",0x38),("bl",0x08),("br",0x18)):
        rows = LOGICAL if attr & 32 else LOGICAL[::-1]
        rows = tuple(r[::-1] if attr & 16 else r for r in rows)
        out["raw-"+label] = (4,2,header(3,4,2,16,attr,ID)+b"".join(map(raw_pixels,rows)),RGBA)
        out["rle-"+label] = (4,2,header(11,4,2,16,attr,ID)+b"".join(map(rle_row,rows)),RGBA)
    for label, original in (("raw-v2","raw-ul"),("rle-v2","rle-ur")):
        w,h,wire,want = out[original]
        out[label] = (w,h,wire+FOOT,want)
    out["literal-cross-row"] = (4,2,header(11,4,2,16,0x28,ID)+bytes([7])+b"".join(map(raw_pixels,LOGICAL)),RGBA)
    for w, body in ((128,bytes([255,77,0])),(129,bytes([255,77,0,0,77,0]))):
        out["repeat"+str(w)] = (w,1,header(11,w,1,16,0x28)+body,bytes([77,77,77,0])*w)
    need(len(out)==13 and len(FOOT)==26,"independent complete TGA wire set")
    need(RGBA==bytes(x for row in LOGICAL for l,a in row for x in (l,l,l,a)),"independent full straight RGBA")
    return out

VALID = valid_cases()
RAW = VALID["raw-ul"][2]
RLE = VALID["rle-ur"][2]

def unsupported(kind, depth=16):
    return "unsupported asset feature: TGA image type %d with %d bpp" % (kind,depth)

def unknown():
    return "unsupported asset feature: "+UNKNOWN

def decode(message):
    return "decoding failed: "+message

def limit(message):
    return "asset limit exceeded: "+message

def eh(s):
    return s.encode().hex()

def replace(raw,offset,value):
    return raw[:offset]+bytes([value])+raw[offset+1:]

def legacy_cases():
    gray=bytes(l for row in LOGICAL for l,_ in row)
    bgr=bytes(x for g in gray for x in (g,g,g))
    opaque=bytes(x for g in gray for x in (g,g,g,255))
    palette=bytes(x for g in (17,64,255,0,128,200) for x in (g,g,g))
    return {
        "gray8":(header(3,4,2,8,0x20)+gray,opaque),
        "rgb24":(header(2,4,2,24,0x20)+bgr,opaque),
        "rgba32":(header(2,4,2,32,0x28)+RGBA,RGBA),
        "indexed":(header(1,4,2,8,0x20,cmap=1,first=17,n=6,bits=24)+palette+bytes([17,17,18,19,20,21,21,22]),opaque),
    }

def domain_cases():
    changes = (
        ("palette",1,1,unsupported(3)),("palette-index",3,1,unsupported(3)),
        ("palette-length",5,1,unsupported(3)),("palette-bits",7,24,unsupported(3)),
        ("palette-type2",1,2,decode("invalid TGA header flags")),
        ("attribute0",17,0x20,unsupported(3)),("attribute7",17,0x27,unsupported(3)),
        ("attribute9",17,0x29,unsupported(3)),("interleave",17,0x68,decode("invalid TGA header flags")),
        ("truecolor16",2,2,unsupported(2)),("indexed16",2,1,unsupported(1)),
    )
    data={n:(replace(RAW,i,v),e,unknown()) for n,i,v,e in changes}
    data["short-header"]=(RAW[:17],decode("truncated TGA header"),unknown())
    return data

def content_cases():
    pre=RLE[:21]
    both=lambda s:(s,s)
    rows=(
        ("short-id",RAW[:20],both(decode("truncated TGA header/metadata: need 21 bytes, got 20"))),
        ("short-raw",RAW[:-1],both(decode(PAYLOAD))),
        ("extra-raw",RAW+b"\xaa",both(decode(PAYLOAD))),
        ("short-raw-footer",RAW[:-1]+FOOT,both(decode(PAYLOAD))),
        ("missing-rle-header",pre,both(decode("truncated TGA RLE packet header"))),
        ("short-rle-repeat",pre+bytes([0x81,17]),both(decode("truncated TGA RLE pixel"))),
        ("short-rle-literal",pre+bytes([7,17,0]),both(decode("truncated TGA RLE literal run"))),
        ("rle-overrun",pre+bytes([0x88,17,0]),both(decode("TGA RLE packet exceeds image size"))),
        ("rle-repeat-wrap",pre+bytes([0x84,17,0,2,17,0,17,0,17,0]),both(decode(WRAP))),
        ("extra-rle",RLE+b"\xaa",both(decode(PAYLOAD))),
        ("short-rle-footer",RLE[:-1]+FOOT,both(decode("truncated TGA RLE literal run"))),
        ("extension-footer",RAW+replace(FOOT,0,1),both("unsupported asset feature: "+METADATA)),
        ("developer-footer",RAW+replace(FOOT,4,1),both("unsupported asset feature: "+METADATA)),
        ("zero-width",replace(RAW,12,0),(decode("zero-sized TGA image"),unknown())),
        ("zero-height",replace(RAW,14,0),(decode("zero-sized TGA image"),unknown())),
    )
    data={n:(b,(len(b),4,8),e) for n,b,e in rows}
    data["dimension-cap"]=(RAW,(len(RAW),3,8),both(limit("TGA image dimensions")))
    data["pixel-cap"]=(RAW,(len(RAW),4,7),both(limit("TGA image pixels")))
    data["encoded-cap"]=(RAW,(len(RAW)-1,4,8),(limit("encoded TGA bytes"),limit("encoded image bytes")))
    return data

NAMES={
 "r86_tga_gray_alpha_legacy_controls","r86_tga_gray_alpha_unselected_domain",
 "r86_tga_gray_alpha_valid_owned_pixels","r86_tga_gray_alpha_selected_content_and_caps",
 "r86_tga_gray_alpha_mtl_stage_and_glb",
}
FAIL={n for n in NAMES if n not in ("r86_tga_gray_alpha_legacy_controls","r86_tga_gray_alpha_unselected_domain")}
SENT=["R86_TGA_GRAY_ALPHA_REQUIRED "+s for s in ("valid","content","facade")]
def named_result(stdout,stderr,rc,phase):
    old=phase=="old"; failed=FAIL if old else set()
    need(rc==(101 if old else 0),"exact intended runtime return")
    need(not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr),"no unrelated compile/tool error")
    names=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ",stdout)
    need(len(names)==5 and set(names)==NAMES,"exact all five executed test names")
    want=f"test result: {'FAILED' if old else 'ok'}. {5-len(failed)} passed; {len(failed)} failed; 0 ignored;"
    need(stdout.count(want)==1,"exact completed native counts")
    for n in NAMES:
        count=len(re.findall(r"(?m)^[ \t]+(?:[A-Za-z0-9_]+::)*"+re.escape(n)+r"$",stdout))
        need(count==(n in failed),"exact failed test list "+n)
    combined=stdout+"\n"+stderr
    for s in SENT:
        need(combined.count(s)==int(old),"exact intended runtime sentinel "+s)
    need(len(re.findall(r"(?m)^thread .* panicked at ",combined))==len(failed),"no extra or unrelated panic")
    return {"passed":5-len(failed),"failed":len(failed),"failedNames":sorted(failed),"names":sorted(NAMES)}

def tagged(raw,tag):
    rows=[]
    for line in raw.splitlines():
        if tag+" " in line:
            prefix,row=line.split(tag+" ",1)
            need(not prefix or re.fullmatch(r"test [A-Za-z0-9_:]+ \.\.\. ",prefix),"precise actual stdout marker origin "+tag)
            rows.append(row)
    return rows

def fields(row):
    p={}
    for item in row.split(" "):
        need("=" in item,"invalid marker field")
        k,v=item.split("=",1);need(k not in p,"duplicate marker field "+k)
        p[k]=v
    return p

def keyed(stdout,tag,want):
    rows=list(map(fields,tagged(stdout,tag)))
    need(len(rows)==len(want),"exact marker count "+tag)
    result={r["case"]:r for r in rows}
    need(set(result)==set(want),"exact marker case names "+tag)
    return result

def row_exact(rows,k,row):
    expected={"case":k,**row};need(rows[k]==expected,"exact complete row "+k)

def png_rgba(png):
    need(png[:8]==b"\x89PNG\r\n\x1a\n","PNG magic")
    at=8; kinds=[]; packed=bytearray()
    while at < len(png):
        need(len(png)-at>=12,"PNG chunk bounds")
        n=struct.unpack_from(">I",png,at)[0];end=at+12+n
        need(end<=len(png),"PNG payload bounds")
        k=png[at+4:at+8];b=png[at+8:at+8+n];crc=struct.unpack_from(">I",png,at+8+n)[0]
        need(zlib.crc32(k+b)==crc,"PNG CRC")
        kinds.append(k)
        if k==b"IHDR": need(b==struct.pack(">IIBBBBB",4,2,8,6,0,0,0),"PNG exact RGBA8 layout")
        elif k==b"IDAT": packed.extend(b)
        elif k==b"IEND": need(not b and end==len(png),"PNG exact end")
        else: need(False,"unexpected PNG chunk")
        at=end
    need(kinds==[b"IHDR",b"IDAT",b"IEND"],"exact exported PNG chunks")
    d=zlib.decompressobj();data=d.decompress(packed,35)
    need(len(data)==34 and d.eof and not d.unused_data and not d.unconsumed_tail,"bounded exact PNG inflate")
    out=bytearray()
    for y in range(2):
        f=data[y*17];need(f in (1,2),"known exporter row filter")
        for x,b in enumerate(data[y*17+1:y*17+17]):
            pred=(out[-4] if x>=4 else 0) if f==1 else (out[-16] if y else 0)
            out.append((b+pred)&255)
    return bytes(out)

def glb_info(glb):
    need(len(glb)>=28 and glb[:12]==struct.pack("<4sII",b"glTF",2,len(glb)),"complete exact GLB header")
    n,k=struct.unpack_from("<I4s",glb,12)
    need(k==b"JSON" and n%4==0 and n<=len(glb)-28,"GLB JSON chunk")
    obj=strict_json(glb[20:20+n]);m=obj["materials"][0];pbr=m["pbrMetallicRoughness"]
    need(m["alphaMode"]=="BLEND" and pbr["baseColorFactor"]==[1,1,1,.75],"authored GLB alpha/material")
    tex=obj["textures"][pbr["baseColorTexture"]["index"]]
    img=obj["images"][tex["source"]];view=obj["bufferViews"][img["bufferView"]]
    need(img["mimeType"]=="image/png" and view.get("buffer",0)==0,"exact embedded image route")
    nbin,k=struct.unpack_from("<I4s",glb,20+n)
    start=28+n;need(k==b"BIN\0" and nbin%4==0 and start+nbin==len(glb),"whole GLB BIN extent")
    off=view.get("byteOffset",0);length=view["byteLength"]
    need(0<=off<=nbin and 0<length<=nbin-off,"embedded PNG bounds")
    png=glb[start+off:start+off+length]
    need(png_rgba(png)==RGBA,"independent full embedded straight RGBA")
    return {"bytes":len(glb),"sha256":sha(glb),"pngSha256":sha(png)}

def binary(row,k,exact_len=None):
    val=row[k];need(re.fullmatch("[0-9a-f]+",val) and len(val)%2==0,"canonical raw hex "+k)
    raw=bytes.fromhex(val)
    need(exact_len is None or len(raw)==exact_len,"complete raw bytes "+k)
    return raw

def facade(row,wire):
    expected={"source":OBJ.hex(),"mtl":MTL.hex(),"wire":wire.hex(),"rgba":RGBA.hex(),
              "resource_exact":"true","stage_budget_exact":"true","workers_exact":"true","reopen_exact":"true","old":"false"}
    need(all(row[k]==v for k,v in expected.items()),"exact healthy/current facade literal")
    need(set(row)=={"case","frame","depth","glb","covered",*expected},"complete exact facade field set")
    f=binary(row,"frame",65*49*4);d=binary(row,"depth",65*49*4);glb=binary(row,"glb")
    covered=sum(any(f[i:i+3]) for i in range(0,len(f),4))
    need(covered>100 and row["covered"]==str(covered),"independent full frame coverage")
    need(all(math.isfinite(x[0]) for x in struct.iter_unpack("<f",d)),"complete finite depth")
    return {"frameSha256":sha(f),"depthSha256":sha(d),"glb":glb_info(glb),"covered":covered}

def native(stdout,stderr,rc,phase):
    old=phase=="old"
    result=named_result(stdout,stderr,rc,phase)
    legacy=legacy_cases();lr=keyed(stdout,"R86_TGA_LEGACY",legacy)
    for n,(w,p) in legacy.items():
        row_exact(lr,n,{"wire":w.hex(),"rgba":p.hex(),"direct_detected_exact":"true"})
    vr=keyed(stdout,"R86_TGA_VALID",VALID)
    for n,(w,h,b,p) in VALID.items():
        prefix={"width":str(w),"height":str(h),"wire":b.hex(),"old":str(old).lower()}
        if old:
            prefix.update(rgba="none",direct=eh(unsupported(b[2])),detected=eh(unknown()))
        else:
            prefix.update(rgba=p.hex(),source_owned="true")
        row_exact(vr,n,prefix)
    need(tagged(stdout,"R86_TGA_VALID_TERMINAL")==[f"missing={13 if old else 0} total=13"],"exact valid terminal")
    domain=domain_cases();dr=keyed(stdout,"R86_TGA_DOMAIN",domain)
    for n,(wire,a,b) in domain.items():
        row_exact(dr,n,{"wire":wire.hex(),"direct":eh(a),"detected":eh(b)})
    content=content_cases();cr=keyed(stdout,"R86_TGA_CONTENT",content)
    for n,(wire,caps,(a,b)) in content.items():
        historical=old and n!="encoded-cap"
        if historical: a,b=unsupported(wire[2]),unknown()
        row_exact(cr,n,dict(old=str(historical).lower(),bytes_cap=str(caps[0]),dimension_cap=str(caps[1]),pixels_cap=str(caps[2]),wire=wire.hex(),direct=eh(a),detected=eh(b)))
    need(tagged(stdout,"R86_TGA_CONTENT_TERMINAL")==[f"missing={17 if old else 0} total=18"],"exact malformed/cap terminal")
    mr=keyed(stdout,"R86_TGA_MTL",["healthy-rgba32","target-rle-v2"])
    healthy=facade(mr["healthy-rgba32"],legacy["rgba32"][0])
    target=VALID["rle-v2"][2]
    if old:
        row_exact(mr,"target-rle-v2",{"old":"true","source":OBJ.hex(),"mtl":MTL.hex(),"wire":target.hex(),"error":eh(unknown()),"resource_exact":"true"})
    else:
        current=facade(mr["target-rle-v2"],target)
        need(current==healthy,"complete corrected stage/GLB/pixel/depth equals independent legacy control")
        need(all(mr["target-rle-v2"][k]==mr["healthy-rgba32"][k] for k in ("rgba","frame","depth","glb")),"complete actual raw stage equality")
    return {"status":"PASS","phase":phase,"namedResult":result,"valid":13,"legacy":4,"unselected":12,"content":18,
            "oldMissing":30 if old else 0,"healthyFacade":healthy,"rawSha256":sha(stdout.encode()),"stderrSha256":sha(stderr.encode()),
            "rows":{"legacy":lr,"valid":vr,"domain":dr,"content":cr,"facade":mr}}

def official(stdout):
    lines=tagged(stdout,"R86_TGA_OFFICIAL")
    need(len(lines)==1,"exact one official result")
    data=read_json_line(lines[0]);want=[]
    for n,(w,h,wire,rgba) in VALID.items():
        want.append(dict(name=n,width=w,height=h,wire=wire.hex(),wireSha256=sha(wire),rgba=rgba.hex(),rgbaSha256=sha(rgba)))
    need(data=={"revision":188,"scope":"positive selected gray16 explicit alpha bytes; complete top-left RGBA only","results":want},
         "all actual official r188 wire/full RGBA semantic rows")
    return {"status":"PASS","count":13,"scope":data["scope"],"rawSha256":sha(stdout.encode()),"results":want}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("native","official"))
    p.add_argument("--stdout",required=True,type=Path)
    p.add_argument("--stderr",type=Path)
    p.add_argument("--exit",type=Path)
    p.add_argument("--phase",choices=("old","corrected"))
    p.add_argument("--out",type=Path)
    a=p.parse_args();raw=a.stdout.read_text(encoding="utf-8")
    if a.mode=="native":
        need(a.stderr is not None and a.exit is not None and a.phase is not None,"exact native raw sources")
        result=native(raw,a.stderr.read_text(encoding="utf-8"),int(a.exit.read_text()),a.phase)
    else:
        need(a.stderr is not None and a.exit is not None and not a.stderr.read_bytes() and int(a.exit.read_text())==0,"actual official exit and empty stderr")
        result=official(raw)
    output=json.dumps(result,sort_keys=True,separators=(",",":"))+"\n"
    if a.out: a.out.write_text(output,encoding="utf-8")
    else: print(output,end="")

if __name__=="__main__":
    main()
