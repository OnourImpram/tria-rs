#!/usr/bin/env python3
"""R87 independent BMP24 wire/native actual proof; no Tria invocation.
Official-source mode checks r188 browser delegation, not native BMP pixels.
"""
import argparse
import hashlib
import io
import json
import math
import re
import struct
import tarfile
import zlib
from pathlib import Path


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    obj = {}
    for key, value in pairs:
        need(key not in obj, "duplicate JSON field " + key)
        obj[key] = value
    return obj


def strict_json(raw):
    return json.loads(raw, object_pairs_hook=unique)


TOP = ((17,34,51),(68,85,102),(119,136,153),(33,158,127))
BOTTOM = ((170,187,204),(221,238,255),(9,200,17),(240,70,11))
RGBA = bytes.fromhex("112233ff445566ff778899ffaabbccffddeeffff09c811ff")
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000030000000208020000001216f14d0000001d4944415478da6310543276094d2bef98c9b06af799bbeffe739e10040049dd08db8f5b41310000000049454e44ae426082")
GRAY_ALPHA = bytes.fromhex("00000300000000000000000002000100102811007fff")
GRAY_ALPHA_RGBA = bytes.fromhex("111111007f7f7fff")
OBJ = (b"mtllib bmp-test.mtl\no r87-sheet\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\n"
       b"vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n")
MTL = b"newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./rgb map.bmp\n"
OLD = "decoding failed: The image format Bmp is not supported"
UNKNOWN = "unsupported asset feature: unrecognized image encoding (expected PNG, JPEG, WebP or TGA)"


def valid_cases():
    out = {}
    for width in range(1,5):
        rows = (TOP[:width],BOTTOM[:width])
        rgba = bytes(v for row in rows for rgb in row for v in (*rgb,255))
        pad = (-3*width)%4
        for top_down in (False,True):
            physical = rows if top_down else rows[::-1]
            payload = b"".join(bytes(v for rgb in row for v in rgb[::-1])+padding[:pad]
                               for row,padding in zip(physical,(b"\xa1\xb2\xc3",b"\xd4\xe5\xf6")))
            header = struct.pack("<2sIHHI",b"BM",54+len(payload),0,0,54)
            dib = struct.pack("<IiiHHIIiiII",40,width,-2 if top_down else 2,1,24,0,
                              0 if top_down else len(payload),3780,3780,0,0)
            name = f"w{width}-"+("top" if top_down else "bottom")
            out[name] = (width,2,header+dib+payload,rgba)
    # Both biSizeImage conventions independently tested in each row order,
    # with ordinary omitted (zero) x/y pixels-per-meter metadata.
    for original,name,declared in (("w3-bottom","w3-bottom-zero-size-dpi",0),
                                   ("w3-top","w3-top-exact-size-dpi",24)):
        width,height,source,rgba=out[original]
        wire=source[:34]+struct.pack("<Iii",declared,0,0)+source[46:]
        out[name]=(width,height,wire,rgba)
    need(len(out)==10 and out["w3-bottom"][3]==RGBA,"complete independent BMP/RGBA samples")
    return out


VALID = valid_cases()
RAW = VALID["w3-bottom"][2]
TGA = struct.pack("<BBBHHBHHHHBB",0,0,2,0,0,0,0,0,3,2,24,0x20)+bytes(
    v for row in (TOP[:3],BOTTOM[:3]) for rgb in row for v in rgb[::-1])


def decode(message):
    return "decoding failed: "+message


def unsupported(message):
    return "unsupported asset feature: "+message


def limit(message):
    return "asset limit exceeded: "+message


def eh(s):
    return s.encode().hex()


def replace(raw, offset, data):
    return raw[:offset]+data+raw[offset+len(data):]


def sized(raw):
    return replace(raw,2,struct.pack("<I",len(raw)))


def denial_cases():
    word=lambda n:struct.pack("<I",n)
    signed=lambda n:struct.pack("<i",n)
    short=lambda n:struct.pack("<H",n)
    layout=unsupported("BMP image layout (expected 24-bit BI_RGB)")
    offset=unsupported("BMP pixel offset (expected 54)")
    dib=unsupported("BMP DIB header (expected 40-byte BITMAPINFOHEADER)")
    dimension=decode("invalid BMP dimensions")
    entries=(
        ("short-magic-only",RAW[:2],decode("truncated BMP header")),
        ("short-file-header",RAW[:13],decode("truncated BMP header")),
        ("short-dib",RAW[:53],decode("truncated BMP header")),
        ("file-size-short",replace(RAW,2,word(77)),decode("BMP file size mismatch")),
        ("file-size-long",replace(RAW,2,word(79)),decode("BMP file size mismatch")),
        ("reserved-one",replace(RAW,6,b"\x01"),decode("invalid BMP reserved fields")),
        ("reserved-two",replace(RAW,8,b"\x01"),decode("invalid BMP reserved fields")),
        ("offset-inside",replace(RAW,10,word(53)),offset),
        ("offset-gap",replace(RAW,10,word(55)),offset),
        ("offset-real-gap",replace(sized(RAW[:54]+b"\xcc"+RAW[54:]),10,word(55)),offset),
        ("offset-huge",replace(RAW,10,word(2**32-1)),offset),
        ("dib-os2",replace(RAW,14,word(12)),dib),
        ("dib-v4",replace(RAW,14,word(108)),dib),
        ("dib-v5",replace(RAW,14,word(124)),dib),
        ("width-zero",replace(RAW,18,signed(0)),dimension),
        ("width-negative",replace(RAW,18,signed(-3)),dimension),
        ("height-zero",replace(RAW,22,signed(0)),dimension),
        ("height-min",replace(RAW,22,signed(-(2**31))),dimension),
        ("planes-zero",replace(RAW,26,short(0)),decode("invalid BMP plane count")),
        ("planes-two",replace(RAW,26,short(2)),decode("invalid BMP plane count")),
        ("indexed8",replace(RAW,28,short(8)),layout),
        ("rgb16",replace(RAW,28,short(16)),layout),
        ("rgba32",replace(RAW,28,short(32)),layout),
        ("rle8",replace(RAW,30,word(1)),layout),
        ("bitfields",replace(RAW,30,word(3)),layout),
        ("image-size-short",replace(RAW,34,word(23)),decode("BMP image size mismatch")),
        ("image-size-long",replace(RAW,34,word(25)),decode("BMP image size mismatch")),
        ("palette-used",replace(RAW,46,word(1)),unsupported("BMP palette metadata")),
        ("palette-important",replace(RAW,50,word(1)),unsupported("BMP palette metadata")),
        ("truncated-pixel",sized(RAW[:-4]),decode("BMP pixel payload length mismatch")),
        ("truncated-padding",sized(RAW[:-1]),decode("BMP pixel payload length mismatch")),
        ("trailing-byte",sized(RAW+b"\x6d"),decode("BMP pixel payload length mismatch")),
        ("width-huge",replace(RAW,18,signed(2**31-1)),limit("BMP image dimensions")),
        ("height-huge",replace(RAW,22,signed(-(2**31-1))),limit("BMP image dimensions")),
    )
    out={n:(wire,(len(wire),3,6),error) for n,wire,error in entries}
    out["dimension-cap"]=(RAW,(len(RAW),2,6),limit("BMP image dimensions"))
    out["pixel-cap"]=(RAW,(len(RAW),3,5),limit("BMP image pixels"))
    out["encoded-cap"]=(RAW,(len(RAW)-1,3,6),limit("encoded image bytes"))
    huge_grid=replace(replace(RAW,18,signed(2**31-1)),22,signed(-(2**31-1)))
    out["huge-grid-pixel-cap"]=(huge_grid,(len(RAW),2**32-1,6),limit("BMP image pixels"))
    need(len(out)==38,"exact unique malformed and cap cases")
    return out


NAMES={
    "r87_bmp24_legacy_controls","r87_bmp24_valid_owned_pixels",
    "r87_bmp24_malformed_and_caps","r87_bmp24_mtl_stage_and_glb",
}
FAIL=NAMES-{"r87_bmp24_legacy_controls"}
SENT=["R87_BMP24_REQUIRED "+s for s in ("valid","content","facade")]


def named_result(stdout,stderr,rc,phase):
    old=phase=="old"; failed=FAIL if old else set()
    need(rc==(101 if old else 0),"exact intended native runtime return")
    need(not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr),"no unrelated compile/tool error")
    names=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ",stdout)
    need(len(names)==4 and set(names)==NAMES,"exact all four test names and counts")
    want=f"test result: {'FAILED' if old else 'ok'}. {4-len(failed)} passed; {len(failed)} failed; 0 ignored;"
    need(stdout.count(want)==1,"exact completed native counts")
    for n in NAMES:
        count=len(re.findall(r"(?m)^[ \t]+(?:[A-Za-z0-9_]+::)*"+re.escape(n)+r"$",stdout))
        need(count==(n in failed),"exact failed test list "+n)
    combined=stdout+"\n"+stderr
    for s in SENT:
        need(combined.count(s)==int(old),"exact intended runtime sentinel "+s)
    need(len(re.findall(r"(?m)^thread .* panicked at ",combined))==len(failed),"no extra or unrelated panic")
    return {"passed":4-len(failed),"failed":len(failed),"failedNames":sorted(failed),"names":sorted(NAMES)}


def tagged(raw,tag):
    rows=[]
    for line in raw.splitlines():
        if tag+" " in line:
            prefix,row=line.split(tag+" ",1)
            need(not prefix or re.fullmatch(r"test [A-Za-z0-9_:]+ \.\.\. ",prefix),"precise marker origin "+tag)
            rows.append(row)
    return rows


def fields(row):
    out={}
    for part in row.split(" "):
        need("=" in part,"invalid marker field")
        k,v=part.split("=",1)
        need(k not in out,"duplicate marker field "+k)
        out[k]=v
    return out


def keyed(stdout,tag,want):
    rows=list(map(fields,tagged(stdout,tag)))
    need(len(rows)==len(want),"exact marker count "+tag)
    result={r["case"]:r for r in rows}
    need(len(rows)==len(result) and set(result)==set(want),"exact unique marker case names "+tag)
    return result


def row_exact(rows,k,row):
    need(rows[k]=={"case":k,**row},"exact complete marker row "+k)


def png_pixels(png, channels, color_type, filters):
    need(png[:8]==b"\x89PNG\r\n\x1a\n","PNG magic")
    at=8; kinds=[]; packed=bytearray(); stride=3*channels
    while at<len(png):
        need(len(png)-at>=12,"PNG chunk bounds")
        n=struct.unpack_from(">I",png,at)[0]; end=at+12+n
        need(end<=len(png),"PNG payload bounds")
        k=png[at+4:at+8]; b=png[at+8:at+8+n]; crc=struct.unpack_from(">I",png,at+8+n)[0]
        need(zlib.crc32(k+b)==crc,"PNG CRC")
        kinds.append(k)
        if k==b"IHDR":
            need(b==struct.pack(">IIBBBBB",3,2,8,color_type,0,0,0),"PNG exact layout")
        elif k==b"IDAT":
            packed.extend(b)
        elif k==b"IEND":
            need(not b and end==len(png),"PNG exact end")
        else:
            need(False,"unexpected PNG chunk")
        at=end
    need(kinds==[b"IHDR",b"IDAT",b"IEND"],"exact PNG chunks")
    d=zlib.decompressobj(); data=d.decompress(packed,2*(stride+1)+1)
    need(len(data)==2*(stride+1) and d.eof and not d.unused_data and not d.unconsumed_tail,"bounded exact PNG inflate")
    out=bytearray()
    for y in range(2):
        f=data[y*(stride+1)]; need(f in filters,"known row filter")
        for x,b in enumerate(data[y*(stride+1)+1:(y+1)*(stride+1)]):
            if f==1:
                pred=out[-channels] if x>=channels else 0
            elif f==2:
                pred=out[-stride] if y else 0
            else:
                pred=0
            out.append((b+pred)&255)
    return bytes(out)


def binary(row,k,exact_len=None):
    val=row[k]; need(re.fullmatch("[0-9a-f]+",val) and len(val)%2==0,"canonical raw hex "+k)
    raw=bytes.fromhex(val)
    need(exact_len is None or len(raw)==exact_len,"complete raw bytes "+k)
    return raw


def glb_info(glb):
    need(len(glb)>=28 and glb[:12]==struct.pack("<4sII",b"glTF",2,len(glb)),"complete exact GLB header")
    n,k=struct.unpack_from("<I4s",glb,12)
    need(k==b"JSON" and n%4==0 and n<=len(glb)-28,"GLB JSON chunk")
    obj=strict_json(glb[20:20+n]); m=obj["materials"][0]; pbr=m["pbrMetallicRoughness"]
    need(m["alphaMode"]=="BLEND" and pbr["baseColorFactor"]==[1,1,1,.75],"authored GLB alpha/material")
    tex=obj["textures"][pbr["baseColorTexture"]["index"]]
    img=obj["images"][tex["source"]]; view=obj["bufferViews"][img["bufferView"]]
    need(img["mimeType"]=="image/png" and view.get("buffer",0)==0,"exact embedded image route")
    nbin,k=struct.unpack_from("<I4s",glb,20+n)
    start=28+n
    need(k==b"BIN\0" and nbin%4==0 and start+nbin==len(glb),"whole GLB BIN extent")
    off=view.get("byteOffset",0); length=view["byteLength"]
    need(0<=off<=nbin and 0<length<=nbin-off,"embedded PNG bounds")
    png=glb[start+off:start+off+length]
    need(png_pixels(png,4,6,(1,2))==RGBA,"independent full embedded straight RGBA")
    return {"bytes":len(glb),"sha256":sha(glb),"pngSha256":sha(png)}


def facade(row,wire):
    expected={"source":OBJ.hex(),"mtl":MTL.hex(),"wire":wire.hex(),"rgba":RGBA.hex(),
              "resource_exact":"true","stage_budget_exact":"true","workers_exact":"true","reopen_exact":"true","old":"false"}
    need(all(row[k]==v for k,v in expected.items()),"exact healthy/current facade literal")
    need(set(row)=={"case","frame","depth","glb","covered",*expected},"complete exact facade field set")
    f=binary(row,"frame",65*49*4); d=binary(row,"depth",65*49*4); glb=binary(row,"glb")
    covered=sum(any(f[i:i+3]) for i in range(0,len(f),4))
    need(covered>100 and row["covered"]==str(covered),"independent full frame coverage")
    need(all(math.isfinite(x[0]) for x in struct.iter_unpack("<f",d)),"complete finite depth")
    return {"frameSha256":sha(f),"depthSha256":sha(d),"glb":glb_info(glb),"covered":covered}


def native(stdout,stderr,rc,phase):
    old=phase=="old"; result=named_result(stdout,stderr,rc,phase)
    need(png_pixels(PNG,3,2,(0,))==bytes(v for row in (TOP[:3],BOTTOM[:3]) for rgb in row for v in rgb),
         "independent healthy literal PNG source pixels")
    legacy={"tga24":(3,2,TGA,RGBA),"png-rgb":(3,2,PNG,RGBA),"r86-gray-alpha":(2,1,GRAY_ALPHA,GRAY_ALPHA_RGBA)}
    lr=keyed(stdout,"R87_BMP_LEGACY",legacy)
    for n,(w,h,wire,want) in legacy.items():
        row_exact(lr,n,dict(width=str(w),height=str(h),wire=wire.hex(),rgba=want.hex(),source_owned="true"))
    ld=keyed(stdout,"R87_BMP_LEGACY_DENIAL",["wrong-magic"])
    row_exact(ld,"wrong-magic",dict(wire=(b"ZZ"+RAW[2:]).hex(),error=eh(UNKNOWN),capped=eh(limit("encoded image bytes"))))
    vr=keyed(stdout,"R87_BMP_VALID",VALID)
    for n,(w,h,b,p) in VALID.items():
        row=dict(width=str(w),height=str(h),wire=b.hex(),old=str(old).lower())
        if old:
            row.update(rgba="none",error=eh(OLD))
        else:
            row.update(rgba=p.hex(),source_owned="true")
        row_exact(vr,n,row)
    need(tagged(stdout,"R87_BMP_VALID_TERMINAL")==[f"missing={10 if old else 0} total=10"],"exact valid terminal")
    cases=denial_cases(); dr=keyed(stdout,"R87_BMP_DENIAL",cases)
    for n,(wire,caps,error) in cases.items():
        historical=old and n!="encoded-cap"
        row_exact(dr,n,dict(old=str(historical).lower(),bytes_cap=str(caps[0]),dimension_cap=str(caps[1]),
                         pixels_cap=str(caps[2]),wire=wire.hex(),error=eh(OLD if historical else error)))
    need(tagged(stdout,"R87_BMP_DENIAL_TERMINAL")==[f"missing={37 if old else 0} total=38"],"exact malformed cap terminal")
    targets={"target-bottom":VALID["w3-bottom"][2],"target-top":VALID["w3-top"][2]}
    mr=keyed(stdout,"R87_BMP_MTL",["healthy-tga24",*targets])
    healthy=facade(mr["healthy-tga24"],TGA)
    for n,wire in targets.items():
        if old:
            row_exact(mr,n,dict(old="true",source=OBJ.hex(),mtl=MTL.hex(),wire=wire.hex(),error=eh(OLD),resource_exact="true"))
        else:
            need(facade(mr[n],wire)==healthy,"complete corrected stage/GLB/depth equals independent healthy TGA")
            need(all(mr[n][k]==mr["healthy-tga24"][k] for k in ("rgba","frame","depth","glb")),"complete actual raw stage identity")
    need(tagged(stdout,"R87_BMP_MTL_TERMINAL")==[f"missing={2 if old else 0} total=2"],"exact MTL terminal")
    return {"status":"PASS","phase":phase,"namedResult":result,"legacy":3,"legacyDenials":1,"valid":10,
            "denials":38,"facade":3,"oldMissing":49 if old else 0,"healthyFacade":healthy,
            "rawSha256":sha(stdout.encode()),"stderrSha256":sha(stderr.encode()),
            "rows":{"legacy":lr,"legacyDenial":ld,"valid":vr,"denials":dr,"facade":mr}}


def official_source(raw):
    expected_tar=(4490394,"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9")
    need((len(raw),sha(raw))==expected_tar,"exact pre-existing official r188 tar")
    expected={
        "package/src/loaders/ImageLoader.js":(3648,"1ff900a403c9dd1cfa32eddb795fe11007e58b23a5c01ae8374c24cfc28c3a88"),
        "package/src/loaders/TextureLoader.js":(2410,"dcb288b122419e2d9fc148d493e520c9f86b4e41c4400ff5982cf19dfe7b78a0"),
        "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
    }
    data={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
        members=archive.getmembers()
        for path,info in expected.items():
            selected=[member for member in members if member.name==path]
            need(len(selected)==1 and selected[0].isfile(),"exact regular official source member")
            body=archive.extractfile(selected[0]).read()
            need((len(body),sha(body))==info,"exact official source identity "+path)
            data[path]=body
    image=data["package/src/loaders/ImageLoader.js"]; texture=data["package/src/loaders/TextureLoader.js"]
    need(image.count(b"const image = createElementNS( 'img' );")==1 and image.count(b"image.src = url;")==1,
         "actual r188 ImageLoader browser image delegation source")
    need(texture.count(b"new ImageLoader( this.manager )")==1 and texture.count(b"loader.load( url, function ( image )")==1,
         "actual r188 TextureLoader delegation source")
    need(strict_json(data["package/package.json"])["version"]=="0.188.0","actual r188 version")
    return {"status":"PASS","scope":"source only, browser image element delegation; no r188 native BMP codec or pixel parity claim",
            "tarBytes":len(raw),"tarSha256":sha(raw),
            "members":{p:{"bytes":len(b),"sha256":sha(b)} for p,b in data.items()}}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("native","official-source"))
    p.add_argument("--stdout",type=Path)
    p.add_argument("--stderr",type=Path)
    p.add_argument("--exit",type=Path)
    p.add_argument("--phase",choices=("old","corrected"))
    p.add_argument("--official-tar",type=Path)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    if a.mode=="native":
        need(a.stdout is not None and a.stderr is not None and a.exit is not None and a.phase is not None,"exact native raw sources")
        result=native(a.stdout.read_text(encoding="utf-8"),a.stderr.read_text(encoding="utf-8"),int(a.exit.read_text()),a.phase)
    else:
        need(a.official_tar is not None,"existing exact shared official archive")
        result=official_source(a.official_tar.read_bytes())
    output=json.dumps(result,sort_keys=True,separators=(",",":"))+"\n"
    if a.out:
        a.out.write_text(output,encoding="utf-8")
    else:
        print(output,end="")


if __name__=="__main__":
    main()
