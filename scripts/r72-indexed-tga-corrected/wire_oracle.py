#!/usr/bin/env python3
"""Independent tiny TGA wire/analytic RGBA fixture oracle, not native evidence."""
import hashlib
import json
import struct

W, H = 4, 2
ID = b"R72-TGA"
RGB = ((17,39,201),(204,63,15),(5,211,87),(109,7,131))
GRAY = (21,170,63,248)
ALPHA = (255,64,0,129)
CANON = (0,1,1,2,3,3,0,2)
# Independently explicit wire traversal maps and row-limited RLE packet tables.
ORIGINS = (
    ("bl",0,0,(3,3,0,2,0,1,1,2), ((True,(3,3)),(False,(0,2)),(False,(0,)),(True,(1,1)),(False,(2,)))),
    ("br",0x10,17,(2,0,3,3,2,1,1,0), ((False,(2,0)),(True,(3,3)),(False,(2,)),(True,(1,1)),(False,(0,)))),
    ("ul",0x20,252,(0,1,1,2,3,3,0,2), ((False,(0,)),(True,(1,1)),(False,(2,)),(True,(3,3)),(False,(0,2)))),
    ("ur",0x30,17,(2,1,1,0,2,0,3,3), ((False,(2,)),(True,(1,1)),(False,(0,)),(False,(2,0)),(True,(3,3)))),
)
BY_FLAGS = {flags:(order,packets) for _,flags,_,order,packets in ORIGINS}
UNKNOWN = "unrecognized image encoding (expected PNG, JPEG, WebP or TGA)"
PALETTE_ERR = "TGA palette index outside color map"
HEADER_ERR = "TGA indexed color map"

def error(kind, message):
    return (kind+"("+json.dumps(message,ensure_ascii=False)+")").encode().hex()
def unsupported(kind,bpp):
    return error("Unsupported",f"TGA image type {kind} with {bpp} bpp")
UNKNOWN_HEX=error("Unsupported",UNKNOWN)
def header(kind,bpp,flags,palette=None):
    first,count,bits=palette or (0,0,0)
    out=struct.pack("<BBBHHBHHHHBB",len(ID),int(palette is not None),kind,first,count,bits,0,0,W,H,bpp,flags)
    assert len(out)==18
    return out+ID
def bgr_palette(): return b"".join(bytes((b,g,r)) for r,g,b in RGB)
def records(bpp,first=None):
    if first is not None: return [bytes([first+i]) for i in range(4)]
    if bpp==8: return [bytes([g]) for g in GRAY]
    return [bytes([b,g,r]+([ALPHA[i]] if bpp==32 else [])) for i,(r,g,b) in enumerate(RGB)]
def rgba(bpp):
    return b"".join(bytes([GRAY[i]]*3+[255] if bpp==8 else [*RGB[i],ALPHA[i] if bpp==32 else 255]) for i in CANON)
def payload(flags,rec,rle):
    order,packets=BY_FLAGS[flags&0x30]
    if not rle: return b"".join(rec[i] for i in order)
    assert tuple(i for _,p in packets for i in p)==order
    out=bytearray()
    for repeat,p in packets:
        assert 1<=len(p)<=128 and (not repeat or len(set(p))==1)
        out.append((0x80 if repeat else 0)|(len(p)-1))
        out.extend(rec[p[0]] if repeat else b"".join(rec[i] for i in p))
    return bytes(out)
def indexed(kind,flags,first,footer=False):
    out=header(kind,8,flags,(first,4,24))+bgr_palette()+payload(flags,records(8,first),kind==9)
    if footer: out+=b"\0"*8+b"TRUEVISION-XFILE.\0"
    return out
def ordinary(kind,bpp,flags,legacy=False):
    return header(kind,bpp,flags,(17,4,24) if legacy else None)+(bgr_palette() if legacy else b"")+payload(flags,records(bpp),kind in (10,11))
def wire(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"wire":data.hex()}
def valid(case,data,bpp,reference=True):
    return {"case":case,**wire(data),"rgba":rgba(bpp).hex(),"threeReference":reference}
def pair(case,data,direct,detected):
    return {"case":case,**wire(data),"direct":direct,"detected":detected}
def changed(data,i,v):
    b=bytearray(data);b[i]=v;return bytes(b)
def domain(case,data,corrected,old_flags=False):
    old=error("Decode","invalid TGA header flags") if old_flags else unsupported(1,data[16])
    return {"case":case,**wire(data),"oldDirect":old,"correctedDirect":corrected,"detected":UNKNOWN_HEX}
def content(case,data,corrected):
    return {"case":case,**wire(data),"oldDirect":unsupported(data[2],8),"oldDetected":UNKNOWN_HEX,
            "correctedDirect":corrected,"correctedDetected":corrected,"oldGap":True}

prior=[];targets=[]
for origin,flags,first,_,_ in ORIGINS:
    for label,kind in (("raw",2),("rle",10)):
        prior.append(valid(f"rgb_{label}_{origin}",ordinary(kind,24,flags),24))
    for label,kind in (("raw",1),("rle",9)):
        targets.append(valid(f"indexed_{label}_{origin}",indexed(kind,flags,first,kind==1 and flags==0x10),24))
prior += [valid("gray_raw_ul",ordinary(3,8,0x20),8),valid("gray_rle_br",ordinary(11,8,0x10),8),
          valid("bgra_rle_bl",ordinary(10,32,0x08),32),valid("legacy_rgb_map_skip",ordinary(2,24,0x20,True),24,False)]
ordinary_raw=ordinary(2,24,0x20)
prior_bounds=[pair("width",ordinary_raw,error("Limit","TGA image dimensions"),error("Limit","TGA image dimensions")),
              pair("pixels",ordinary_raw,error("Limit","TGA image pixels"),error("Limit","TGA image pixels")),
              pair("encoded",ordinary_raw,error("Limit","encoded TGA bytes"),error("Limit","encoded image bytes"))]
short=ordinary_raw[:-1];short_msg=error("Decode",f"truncated TGA image data: expected {len(ordinary_raw)} bytes (4x2 24bpp), got {len(short)} (short by 1 bytes)")
prior_bounds.append(pair("raw_short",short,short_msg,short_msg))
raw=indexed(1,0x20,17); rle=indexed(9,0x20,17); offset=18+len(ID)+12
assert offset==37 and len(raw)==45
header_error=error("Invalid",HEADER_ERR);flags_error=error("Decode","invalid TGA header flags")
domains=[
 domain("no_map",changed(raw,1,0),header_error),
 domain("empty_map",changed(raw,5,0),header_error),
 domain("range_overflow",changed(raw,3,253),header_error),
 domain("palette16",changed(raw,7,16),unsupported(1,8)),
 domain("index16",changed(raw,16,16),unsupported(1,16)),
 domain("interleaved",changed(raw,17,0x60),flags_error,True),
 domain("alpha_descriptor",changed(raw,17,0x21),header_error),
 domain("map_type2",changed(raw,1,2),flags_error,True),
]
def metadata(got):return error("Decode",f"truncated TGA header/metadata: need {offset} bytes, got {got}")
def packet(p):return rle[:offset]+bytes(p)
contents=[
 content("truncated_id",raw[:18+len(ID)-1],metadata(18+len(ID)-1)),
 content("truncated_palette",raw[:offset-1],metadata(offset-1)),
 content("raw_short",raw[:-1],error("Decode",f"truncated TGA image data: expected {len(raw)} bytes (4x2 8bpp), got {len(raw)-1} (short by 1 bytes)")),
 content("index_below",changed(raw,offset,16),error("Decode",PALETTE_ERR)),
 content("index_above",changed(raw,offset,21),error("Decode",PALETTE_ERR)),
 content("rle_index_above",packet([0x87,21]),error("Decode",PALETTE_ERR)),
 content("rle_no_header",packet([]),error("Decode","truncated TGA RLE packet header")),
 content("rle_no_index",packet([0x87]),error("Decode","truncated TGA RLE pixel")),
 content("rle_literal_short",packet([7,17,18]),error("Decode","truncated TGA RLE literal run")),
 content("rle_overrun",packet([0x88,17]),error("Decode","TGA RLE packet exceeds image size")),
 content("width",raw,error("Limit","TGA image dimensions")),
 content("pixels",raw,error("Limit","TGA image pixels")),
 {"case":"encoded",**wire(raw),"oldDirect":error("Limit","encoded TGA bytes"),"oldDetected":error("Limit","encoded image bytes"),
  "correctedDirect":error("Limit","encoded TGA bytes"),"correctedDetected":error("Limit","encoded image bytes"),"oldGap":False},
]
mtl=[valid("rgb_raw_ul",ordinary_raw,24),valid("indexed_raw_ul",indexed(1,0x20,252),24)]
assert (len(prior),len(prior_bounds),len(targets),len(domains),len(contents),len(mtl))==(12,4,8,8,13,2)
assert {x["rgba"] for x in targets}=={rgba(24).hex()}
assert len({x["wire"] for x in targets})==8
print(json.dumps({"classification":"pure_original_tga_wire_and_analytic_oracle",
                  "prior":prior,"priorBounds":prior_bounds,"targets":targets,"domains":domains,"contents":contents,"mtl":mtl},
                 sort_keys=True,indent=2))
