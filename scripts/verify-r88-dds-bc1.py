#!/usr/bin/env python3
"""R88 independent legacy BC1 wire/actual native proof.
Official-source mode pins r188 RGB format and block extent, not decoded pixels.
No Tria, browser or Three.js execution here.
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

def need(ok,why):
    if not ok:raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"duplicate JSON field "+k)
        out[k]=v
    return out

def strict_json(raw):
    return json.loads(raw,object_pairs_hook=unique)

def decode(s):return "decoding failed: "+s
def unsupported(s):return "unsupported asset feature: "+s
def limit(s):return "asset limit exceeded: "+s
def eh(s):return s.encode().hex()
OLD=unsupported("DDS supports only the legacy DXT5/BC3 FourCC")
UNKNOWN=unsupported("unrecognized image encoding (expected PNG, JPEG, WebP or TGA)")
PAYLOAD=unsupported("DDS DXT1/BC1 block payload length mismatch")

# Independently pack standard 31 header words and literal authored block data.
def wire(w,h,payload,mip=0):
    words=[0]*31
    words[0:7]=[124,0xa1007 if mip else 0x81007,h,w,len(payload),0,mip]
    words[18:21]=[32,4,int.from_bytes(b"DXT1","little")]
    words[26]=0x1000
    return b"DDS "+struct.pack("<31I",*words)+payload

# Literal expected RGBA independently checked by integer BC1 palette and crop
# oracle below. Explicit source row selector order, no use of Tria's decoder.
SAMPLES=(
    ("four-color",4,4,"00f81f00e4e4e4e4","ff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaff",0),
    ("punchthrough",4,4,"1f0000f8e41b6c93","0000ffffff0000ff7f007fff00000000000000007f007fffff0000ff0000ffff0000ffff000000007f007fffff0000ff000000000000ffffff0000ff7f007fff",0),
    ("equal-endpoints",4,4,"e007e007e4e4e4e4","00ff00ff00ff00ff00ff00ff0000000000ff00ff00ff00ff00ff00ff0000000000ff00ff00ff00ff00ff00ff0000000000ff00ff00ff00ff00ff00ff00000000",0),
    ("rgb565-mid",4,4,"3ba53022e41b6c93","a5a6deff214584ff7985c0ff4d65a2ff4d65a2ff7985c0ff214584ffa5a6deffa5a6deff4d65a2ff7985c0ff214584ff4d65a2ffa5a6deff214584ff7985c0ff",0),
    ("tiny",1,1,"1f0000f803ffffff","00000000",0),
    ("crop5x3",5,3,"00f81f00e4e4e4e41f0000f80055aaff","ff0000ff0000ffffaa0055ff5500aaff0000ffffff0000ff0000ffffaa0055ff5500aaffff0000ffff0000ff0000ffffaa0055ff5500aaff7f007fff",0),
    ("crop5x7",5,7,"00f81f00e41b6c931f0000f80055aaffe007e007e4e4e4e43ba530220055aaff","ff0000ff0000ffffaa0055ff5500aaff0000ffff5500aaffaa0055ff0000ffffff0000ffff0000ffff0000ff5500aaffaa0055ff0000ffff7f007fff5500aaffff0000ff0000ffffaa0055ff0000000000ff00ff00ff00ff00ff00ff00000000a5a6deff00ff00ff00ff00ff00ff00ff00000000214584ff00ff00ff00ff00ff00ff00ff000000007985c0ff",0),
    ("mip-one",4,4,"00f81f00e4e4e4e4","ff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaff",1),
)

def color565(x):
    r,g,b=(x>>11)&31,(x>>5)&63,x&31
    return (r*8+r//4,g*4+g//16,b*8+b//4)

def bc1_oracle(raw,w,h):
    assert len(raw)>=128 and raw[:4]==b"DDS "
    size,flags,height,width,linear,depth,mip=struct.unpack_from("<7I",raw,4)
    need(size==124 and flags in (0x81007,0xa1007)and(height,width)==(h,w)and depth==0 and mip==(1 if flags==0xa1007 else 0),"exact prospective legacy header")
    need(struct.unpack_from("<II4s",raw,76)==(32,4,b"DXT1")and struct.unpack_from("<4I",raw,108)==(0x1000,0,0,0),"exact FourCC/caps")
    blocks_x=(w+3)//4;blocks_y=(h+3)//4
    need(linear==len(raw)-128==blocks_x*blocks_y*8,"exact independent BC1 payload")
    out=bytearray(w*h*4)
    for i,(c0,c1,selectors)in enumerate(struct.iter_unpack("<HHI",raw[128:])):
        a,b=color565(c0),color565(c1)
        mix=lambda p,q,n:tuple((p*x+q*y)//n for x,y in zip(a,b))
        if c0>c1:
            palette=((*a,255),(*b,255),(*mix(2,1,3),255),(*mix(1,2,3),255))
        else:
            palette=((*a,255),(*b,255),(*mix(1,1,2),255),(0,0,0,0))
        for j in range(16):
            x=(i%blocks_x)*4+j%4;y=(i//blocks_x)*4+j//4
            if x<w and y<h:
                at=(y*w+x)*4
                out[at:at+4]=bytes(palette[(selectors>>(2*j))&3])
    return bytes(out)

def valid_cases():
    out={}
    for name,w,h,payload,want,mip in SAMPLES:
        b=wire(w,h,bytes.fromhex(payload),mip);expected=bytes.fromhex(want)
        need(bc1_oracle(b,w,h)==expected,"independent literal BC1 sample "+name)
        out[name]=(w,h,b,expected)
    need(len(out)==8,"all eight independent selected valid wires")
    return out

RGBA=bytes.fromhex("112233ff445566ff778899ffaabbccffddeeffff09c811ff")
TGA=bytes.fromhex("000002000000000000000000030002001820332211665544998877ccbbaaffeedd11c809")
BMP=bytes.fromhex("424d4e0000000000000036000000280000000300000002000000010018000000000018000000c40e0000c40e00000000000000000000ccbbaaffeedd11c809a1b2c3332211665544998877d4e5f6")
PNG=bytes.fromhex("89504e470d0a1a0a0000000d49484452000000030000000208020000001216f14d0000001d4944415478da6310543276094d2bef98c9b06af799bbeffe739e10040049dd08db8f5b41310000000049454e44ae426082")
GRAY=bytes.fromhex("00000300000000000000000002000100102811007fff")
GRAY_RGBA=bytes.fromhex("111111007f7f7fff")
BC3={
 "one":(4,4,"440aeddb1d91e2afc5708af4992fed7f12f5ca4f6da976deb5b2cd37096118a6","d2463c538e1bb020287a0ce4470cafa815abecf831644b43e62bbb60a10b4bc7"),
 "crop":(5,3,"098d88f7153bc08251907e616b956a9fd8d49c3360f2198e0f667818e05c76ac","53f17a1873d09499c24823eaa7d96ee3358593e09baac8af1905858ae3f30f94"),
 "tiny":(1,1,"d609a4c57f357e1e6b92a140104f7a143b4d6de44edd94192ea0fa85aed8d4b3","37e32c9b3e61a26e7a72e6397b07e02722f4e430f47b6f21a24e4f36e4c2633c"),
 "rows":(8,8,"f91c8b6038e75b22984e9649289bf5b4bef9c9a52a80add25b10fdbb6e857989","0acd821cfcc99d86fe98b3909af366ef4af41a04e711bef07913ea138d86e9cd"),
 "endpoints":(4,1,"32ecaad67c2ed7cb4b7f3d1e598daef0dcd0c0b65d95707d556dc5a35a05b5fb","009a22b894d136f0c595357c8b6c4d9f7ec24aa9d8f236de597d771ce37e2ec1"),
}
# Exact prior R79 fixtures from original accepted tree; no recomposition.
def retained_cases(repo):
    folder=repo/"crates/tria/fixtures/r79-dds-bc3"
    out={}
    for n,(w,h,b,r)in BC3.items():
        wire=(folder/(n+".dds")).read_bytes();want=(folder/(n+".rgba")).read_bytes()
        need(sha(wire)==b and sha(want)==r and len(want)==w*h*4,"exact prior R79 BC3 fixture "+n)
        out["bc3-"+n]=(w,h,wire,want)
    out.update({"tga24":(3,2,TGA,RGBA),"bmp24":(3,2,BMP,RGBA),"png-rgb":(3,2,PNG,RGBA),"r86-gray-alpha":(2,1,GRAY,GRAY_RGBA)})
    return out

def patch(raw,at,value):
    return raw[:at]+struct.pack("<I",value)+raw[at+4:]

def denial_cases(raw):
    header=decode("invalid or truncated DDS header")
    sizes=decode("invalid DDS header sizes")
    flags=decode("invalid ordinary DDS header flags")
    profile=unsupported("DDS supports only ordinary single-level 2D textures")
    dim=limit("DDS image dimensions")
    entries=[
        ("wrong-magic",b"XDDS"+raw[4:],UNKNOWN),
        ("short-header",raw[:127],header),
        ("header-size",patch(raw,4,123),sizes),
        ("pixel-format-size",patch(raw,76,31),sizes),
        ("flags-missing",patch(raw,8,0x80007),flags),
        ("flags-extra",patch(raw,8,0x8100f),flags),
        ("depth",patch(raw,24,2),profile),
        ("mip-count",patch(raw,28,2),profile),
        ("mip-flag-no-count",patch(raw,8,0xa1007),profile),
        ("no-caps-texture",patch(raw,108,0),profile),
        ("cube",patch(raw,112,0x200),profile),
        ("volume",patch(raw,112,0x200000),profile),
        ("caps3",patch(raw,116,1),profile),
        ("caps4",patch(raw,120,1),profile),
        ("pixel-format-flags",patch(raw,80,5),OLD),
        *[(n,patch(raw,84,int.from_bytes(n.upper().encode(),"little")),OLD)for n in ("dxt2","dxt3","dxt4","dx10")],
        ("zero-width",patch(raw,16,0),decode("zero-sized DDS image")),
        ("zero-height",patch(raw,12,0),decode("zero-sized DDS image")),
        ("huge-width",patch(raw,16,2**32-1),dim),
        ("huge-height",patch(raw,12,2**32-1),dim),
        ("linear-size-short",patch(raw,20,7),PAYLOAD),
        ("linear-size-long",patch(raw,20,16),PAYLOAD),
        ("truncated-block",raw[:-1],PAYLOAD),
        ("extra-payload",raw+b"\0",PAYLOAD),
    ]
    out={n:(b,(len(b),4,16),error)for n,b,error in entries}
    out["dimension-cap"]=(raw,(len(raw),3,16),dim)
    out["pixel-cap"]=(raw,(len(raw),4,15),limit("DDS image pixels"))
    out["encoded-cap"]=(raw,(len(raw)-1,4,16),limit("encoded image bytes"))
    huge=patch(patch(raw,16,2**32-1),12,2**32-1)
    out["huge-grid-pixel-cap"]=(huge,(len(raw),2**32-1,16),limit("DDS image pixels"))
    need(len(out)==31,"all exact unique malformed/cap cases")
    return out

NAMES={"r88_dds_bc1_legacy_controls","r88_dds_bc1_valid_owned_pixels","r88_dds_bc1_malformed_and_caps","r88_dds_bc1_mtl_stage_and_glb"}
FAIL=NAMES-{"r88_dds_bc1_legacy_controls"}
SENT=["R88_DDS_BC1_REQUIRED "+s for s in ("valid","content","facade")]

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


OBJ=(b"mtllib bc1-sheet.mtl\no r88-sheet\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\n"
     b"vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n")
MTL=b"newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./color map.dds\n"

def tga(w,h,rgba):
    h0=struct.pack("<BBBHHBHHHHBB",0,0,2,0,0,0,0,0,w,h,32,0x28)
    return h0+b"".join(bytes((b,g,r,a))for r,g,b,a in struct.iter_unpack("4B",rgba))

def png(png_bytes,w,h,want):
    need(png_bytes[:8]==b"\x89PNG\r\n\x1a\n","PNG magic")
    at=8;kinds=[];packed=bytearray()
    while at<len(png_bytes):
        need(len(png_bytes)-at>=12,"PNG chunk header")
        n=struct.unpack_from(">I",png_bytes,at)[0];end=at+12+n
        need(end<=len(png_bytes),"PNG chunk extent")
        k=png_bytes[at+4:at+8];b=png_bytes[at+8:at+8+n]
        need(zlib.crc32(k+b)==struct.unpack_from(">I",png_bytes,at+8+n)[0],"PNG CRC")
        kinds.append(k)
        if k==b"IHDR":
            need(b==struct.pack(">IIBBBBB",w,h,8,6,0,0,0),"exact RGBA PNG layout")
        elif k==b"IDAT":packed.extend(b)
        elif k==b"IEND":need(not b and end==len(png_bytes),"PNG exact end")
        else:need(False,"unexpected GLB PNG chunk")
        at=end
    need(kinds==[b"IHDR",b"IDAT",b"IEND"],"exact exported PNG chunks")
    stride=w*4;d=zlib.decompressobj()
    raw=d.decompress(packed,h*(stride+1)+1)
    need(len(raw)==h*(stride+1)and d.eof and not d.unused_data and not d.unconsumed_tail,"bounded exact PNG inflate")
    out=bytearray()
    def paeth(a,b,c):
        p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
        return a if pa<=pb and pa<=pc else (b if pb<=pc else c)
    for y in range(h):
        f=raw[y*(stride+1)];need(0<=f<=4,"valid PNG filter")
        for x,v in enumerate(raw[y*(stride+1)+1:(y+1)*(stride+1)]):
            left=out[-4]if x>=4 else 0;up=out[-stride]if y else 0;corner=out[-stride-4]if x>=4 and y else 0
            pred=(0,left,up,(left+up)//2,paeth(left,up,corner))[f]
            out.append((v+pred)&255)
    need(bytes(out)==want,"independently unfiltered full GLB RGBA8 including BC1 punchthrough")
    return sha(png_bytes)

def binary(row,k,size=None):
    v=row[k];need(re.fullmatch("[0-9a-f]+",v)and len(v)%2==0,"canonical raw "+k)
    b=bytes.fromhex(v);need(size is None or len(b)==size,"exact raw byte extent "+k)
    return b

def glb_info(b,w,h,want):
    need(len(b)>=28 and b[:12]==struct.pack("<4sII",b"glTF",2,len(b)),"GLB header")
    n,k=struct.unpack_from("<I4s",b,12)
    need(k==b"JSON" and n%4==0 and n<=len(b)-28,"GLB JSON extent")
    js=strict_json(b[20:20+n]);m=js["materials"][0];pbr=m["pbrMetallicRoughness"]
    need(m["alphaMode"]=="BLEND"and pbr["baseColorFactor"]==[1,1,1,.75],"GLB explicit alpha")
    tex=js["textures"][pbr["baseColorTexture"]["index"]];im=js["images"][tex["source"]];view=js["bufferViews"][im["bufferView"]]
    need(im["mimeType"]=="image/png"and view.get("buffer",0)==0,"embedded PNG only")
    length,k=struct.unpack_from("<I4s",b,20+n);start=28+n
    need(k==b"BIN\0"and length%4==0 and start+length==len(b),"complete GLB BIN")
    at=view.get("byteOffset",0);count=view["byteLength"]
    need(0<=at<=length and 0<count<=length-at,"bounded image range")
    return {"bytes":len(b),"sha256":sha(b),"pngSha256":png(b[start+at:start+at+count],w,h,want)}

def facade(row,wire,want):
    expected=dict(old="false",source=OBJ.hex(),mtl=MTL.hex(),wire=wire.hex(),rgba=want.hex(),resource_exact="true",stage_budget_exact="true",workers_exact="true",reopen_exact="true")
    need(all(row[k]==v for k,v in expected.items())and set(row)=={"case","frame","depth","glb","covered",*expected},"exact complete owned facade row")
    f=binary(row,"frame",65*49*4);d=binary(row,"depth",65*49*4);b=binary(row,"glb")
    covered=sum(any(f[i:i+3])for i in range(0,len(f),4))
    need(covered>100 and str(covered)==row["covered"]and all(math.isfinite(x[0])for x in struct.iter_unpack("<f",d)),"nonvacuous complete CPU frame and finite depth")
    return dict(frameSha256=sha(f),depthSha256=sha(d),glb=glb_info(b,4,4,want),covered=covered)

def native(stdout,stderr,rc,phase,repo):
    old=phase=="old";result=named_result(stdout,stderr,rc,phase)
    valid=valid_cases();legacy=retained_cases(repo)
    lr=keyed(stdout,"R88_BC1_LEGACY",legacy)
    for n,(w,h,b,want)in legacy.items():
        row_exact(lr,n,dict(width=str(w),height=str(h),wire=b.hex(),rgba=want.hex(),source_owned="true"))
    forgery=patch(legacy["bc3-crop"][2],84,int.from_bytes(b"DXT1","little"))
    need(len(forgery)-128==32 and len(valid["crop5x3"][2])-128==16,"prior forged BC3 size distinct from valid BC1")
    fr=keyed(stdout,"R88_BC1_PRIOR_FORGERY",["r79-dxt1-forgery"])
    row_exact(fr,"r79-dxt1-forgery",dict(wire=forgery.hex(),kind="unsupported",rejected="true"))
    vr=keyed(stdout,"R88_BC1_VALID",valid)
    for n,(w,h,b,want)in valid.items():
        row=dict(old=str(old).lower(),width=str(w),height=str(h),wire=b.hex())
        if old:row.update(rgba="none",error=eh(OLD))
        else:row.update(rgba=want.hex(),source_owned="true")
        row_exact(vr,n,row)
    need(tagged(stdout,"R88_BC1_VALID_TERMINAL")==[f"missing={8 if old else 0} total=8"],"exact selected valid terminal")
    ds=denial_cases(valid["four-color"][2]);dr=keyed(stdout,"R88_BC1_DENIAL",ds)
    changed={"zero-width","zero-height","huge-width","huge-height","linear-size-short","linear-size-long","truncated-block","extra-payload","dimension-cap","pixel-cap","huge-grid-pixel-cap"}
    need(len(changed)==11 and changed<=set(ds),"exact old DXT1 post-header missing denial differences")
    for n,(b,caps,error)in ds.items():
        historical=old and n in changed
        row_exact(dr,n,dict(old=str(historical).lower(),bytes_cap=str(caps[0]),dimension_cap=str(caps[1]),pixels_cap=str(caps[2]),wire=b.hex(),error=eh(OLD if historical else error)))
    need(tagged(stdout,"R88_BC1_DENIAL_TERMINAL")==[f"missing={11 if old else 0} total=31"],"exact malformed/cap terminal")
    names=["healthy-tga-opaque","target-opaque","healthy-tga-alpha","target-alpha"]
    mr=keyed(stdout,"R88_BC1_MTL",names);healthy={}
    for suffix,n in (("opaque","four-color"),("alpha","punchthrough")):
        _,_,b,want=valid[n];h="healthy-tga-"+suffix;t="target-"+suffix
        healthy[h]=facade(mr[h],tga(4,4,want),want)
        if old:
            row_exact(mr,t,dict(old="true",source=OBJ.hex(),mtl=MTL.hex(),wire=b.hex(),error=eh(OLD),resource_exact="true"))
        else:
            need(facade(mr[t],b,want)==healthy[h] and all(mr[t][k]==mr[h][k]for k in ("rgba","frame","depth","glb")),"complete raw corrected BC1/TGA stage/GLB identity "+suffix)
    need(tagged(stdout,"R88_BC1_MTL_TERMINAL")==[f"missing={2 if old else 0} total=2"],"exact MTL terminal")
    return dict(status="PASS",phase=phase,namedResult=result,legacy=9,legacyForgery=1,valid=8,denials=31,facade=4,oldMissing=21 if old else 0,
        healthyFacade=healthy,rawSha256=sha(stdout.encode()),stderrSha256=sha(stderr.encode()),
        rows=dict(legacy=lr,legacyForgery=fr,valid=vr,denials=dr,facade=mr))

def official_source(raw):
    need((len(raw),sha(raw))==(4490394,"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact existing r188 tar")
    pins={
      "package/examples/jsm/loaders/DDSLoader.js":(9084,"c0ebc0ccd6ab51852958f2fcd5b04d99c550b016c750b87c94e96e50460f9301"),
      "package/src/constants.js":(33373,"d8d2706430328b41afdacf681c1430e875d25c40ca1fab3d308cd1ab83a3ba35"),
      "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
    }
    data={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
        members=t.getmembers()
        for n,v in pins.items():
            selected=[m for m in members if m.name==n]
            need(len(selected)==1 and selected[0].isfile(),"one regular official source")
            b=t.extractfile(selected[0]).read();need((len(b),sha(b))==v,"pinned official member "+n);data[n]=b
    src=data["package/examples/jsm/loaders/DDSLoader.js"]
    need(re.search(rb"case FOURCC_DXT1:\s*blockBytes = 8;\s*dds.format = RGB_S3TC_DXT1_Format;\s*break;",src)is not None,"r188 exact DXT1 RGB source branch")
    need(b"dataLength = Math.ceil( width / 4 ) * Math.ceil( height / 4 ) * blockBytes;"in src and b"byteArray = new Uint8Array( buffer, dataOffset, dataLength );"in src and b"dataOffset += dataLength;"in src,"r188 exact source block extent and payload order")
    need(b"export const RGB_S3TC_DXT1_Format = 33776;"in data["package/src/constants.js"]and strict_json(data["package/package.json"])["version"]=="0.188.0","official exact DXT1 format and r188")
    return dict(status="PASS",scope="source only; official r188 compressed RGB format/block extent, no decoded RGBA, alpha or native renderer parity",
        tarBytes=len(raw),tarSha256=sha(raw),format=33776,blockBytes=8,ceilingBlockGrid=True,
        members={n:{"bytes":len(b),"sha256":sha(b)}for n,b in data.items()})

if __name__=="__main__":
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="mode",required=True)
    n=sub.add_parser("native")
    n.add_argument("--stdout",required=True,type=Path);n.add_argument("--stderr",required=True,type=Path);n.add_argument("--exit",required=True,type=int);n.add_argument("--phase",required=True,choices=("old","corrected"));n.add_argument("--repo",required=True,type=Path)
    o=sub.add_parser("official-source");o.add_argument("--tar",required=True,type=Path)
    a=p.parse_args()
    result=native(a.stdout.read_text(),a.stderr.read_text(),a.exit,a.phase,a.repo)if a.mode=="native"else official_source(a.tar.read_bytes())
    print(json.dumps(result,indent=2,sort_keys=True))
