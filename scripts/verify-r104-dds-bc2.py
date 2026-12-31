#!/usr/bin/env python3
"""R104 native and official DDS BC2 observer, independent literal wire oracle.
No Tria decoder, wasm, renderer or Three.js execution. Source identity is a host gate.
"""
import argparse, hashlib, json, re, runpy, struct
from pathlib import Path

def need(ok,msg):
    if not ok: raise ValueError(msg)

def sha(b):return hashlib.sha256(b).hexdigest()
def pair(b):return dict(bytes=len(b),sha256=sha(b))
def decode(s):return "decoding failed: "+s
def unsupported(s):return "unsupported asset feature: "+s
def limit(s):return "asset limit exceeded: "+s
def eh(s):return s.encode().hex()
OLD=unsupported("DDS supports only the legacy DXT5/BC3 FourCC")
PINS=(
    ("ascending-alpha-low-first",4,4,"444453207c0000000710080004000000040000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000001032547698badcfe1f0000f8e4e4e4e4","0000ff00ff0000115500aa22aa0055330000ff44ff0000555500aa66aa0055770000ff88ff0000995500aaaaaa0055bb0000ffccff0000dd5500aaeeaa0055ff"),
    ("descending-alpha-high-first",4,4,"444453207c000000071008000400000004000000100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020000000040000004458543300000000000000000000000000000000000000000010000000000000000000000000000000000000efcdab896745230100f81f00e41b6c93","ff0000ff0000ffeeaa0055dd5500aacc5500aabbaa0055aa0000ff99ff000088ff0000775500aa66aa0055550000ff445500aa33ff0000220000ff11aa005500"),
    ("equal-rgb-endpoints",4,4,"444453207c0000000710080004000000040000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000000ff01ee12dd23cc3e007e007e41b6c93","00ff00ff00ff000000ff000000ff00ff00ff00ee00ff001100ff001100ff00ee00ff00dd00ff002200ff002200ff00dd00ff00cc00ff003300ff003300ff00cc"),
    ("crop5x7",5,7,"444453207c0000000710080007000000050000004000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000001032547698badcfe1f0000f8e4e4e4e4efcdab896745230100f81f00e41b6c930ff01ee12dd23cc3e007e007e41b6c9300123456789abcde3ba5302203e41b93","0000ff00ff0000115500aa22aa005533ff0000ff0000ff44ff0000555500aa66aa0055775500aabb0000ff88ff0000995500aaaaaa0055bbff0000770000ffccff0000dd5500aaeeaa0055ff5500aa3300ff00ff00ff000000ff000000ff00ff4d65a20000ff00ee00ff001100ff001100ff00eea5a6de4400ff00dd00ff002200ff002200ff00dd4d65a288"),
    ("tiny-alpha-zero-selector3",1,1,"444453207c00000007100800010000000100000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000004000000445854330000000000000000000000000000000000000000001000000000000000000000000000000000000000123456789abcde3ba5302203e41b93","4d65a200"),
    ("mip-one",4,4,"444453207c00000007100a0004000000040000001000000000000000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000001032547698badcfe1f0000f8e4e4e4e4","0000ff00ff0000115500aa22aa0055330000ff44ff0000555500aa66aa0055770000ff88ff0000995500aaaaaa0055bb0000ffccff0000dd5500aaeeaa0055ff"),
    ("r79-r90-former-dxt3-denial",5,3,"444453207c000000071008000300000005000000200000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020000000040000004458543300000000000000000000000000000000000000000010000000000000000000000000000000000000d20088c6fa88c6fa00f8e007e4e4e4e400fa37a2b137a2b11f0000f81b1b1b1b","ff00002200ff00ddaa55000055aa0000aa005500ff00008800ff0088aa55006655aa00ccaa005577ff0000aa00ff00ffaa55008855aa0088aa005511"),
)

def pack(w,h,payload,mip):
    words=[0]*31
    words[:7]=[124,0xa1007 if mip else 0x81007,h,w,len(payload),0,mip]
    words[18:21]=[32,4,int.from_bytes(b"DXT3","little")]
    words[26]=0x1000
    return b"DDS "+struct.pack("<31I",*words)+payload

def color565(value):
    # Existing integer conversion policy; RGB endpoint and interpolation
    # quantization are compatible with retained BC1/BC3 fixtures.
    r,g,b=value//2048,value//32%64,value%32
    return (r*8+r//4,g*4+g//16,b*8+b//4)

def oracle(raw,w,h):
    bx=(w+3)//4;by=(h+3)//4
    need(len(raw)==128+16*bx*by and raw[:4]==b"DDS ","exact BC2 block extent")
    mip=1 if raw[8:12]==struct.pack("<I",0xa1007) else 0
    need(raw==pack(w,h,raw[128:],mip),"exact BC2 header and payload")
    out=bytearray(w*h*4)
    for i,(alpha,c0,c1,indices) in enumerate(struct.iter_unpack("<QHHI",raw[128:])):
        rgb0,rgb1=color565(c0),color565(c1)
        rgb=(rgb0,rgb1,tuple((2*a+b)//3 for a,b in zip(rgb0,rgb1)),
             tuple((a+2*b)//3 for a,b in zip(rgb0,rgb1)))
        for j in range(16):
            x=(i%bx)*4+j%4;y=(i//bx)*4+j//4
            if x<w and y<h:
                p=4*(y*w+x)
                out[p:p+4]=bytes((*rgb[(indices>>(2*j))&3],((alpha>>(4*j))&15)*17))
    return bytes(out)

def valid_cases(repo):
    valid={}
    for name,w,h,wire,rgba in PINS:
        b=bytes.fromhex(wire);want=bytes.fromhex(rgba)
        need(name not in valid and oracle(b,w,h)==want and len(want)==w*h*4,"exact independent literal "+name)
        valid[name]=(w,h,b,want)
    raw=(repo/"crates/tria/fixtures/r79-dds-bc3/crop.dds").read_bytes()
    need(sha(raw)=="098d88f7153bc08251907e616b956a9fd8d49c3360f2198e0f667818e05c76ac","exact historical BC3 fixture")
    need(raw[:84]+b"DXT3"+raw[88:]==valid["r79-r90-former-dxt3-denial"][2],"exact prior denial row reclassified by format")
    a=valid["ascending-alpha-low-first"][3]
    need(a[3::4]==bytes(range(0,256,17)) and a[:4]==b"\0\0\xff\0","all alpha codes and RGB retained at alpha zero")
    need(valid["tiny-alpha-zero-selector3"][3]==bytes.fromhex("4d65a200"),"selector3 independent alpha, tiny partial edges")
    need(len(valid)==7,"all seven valid wires")
    return valid

def prior(repo,valid):
    script=repo/"scripts/verify-r88-dds-bc1.py"
    need(sha(script.read_bytes())=="330c5369e39f591c435d40cb65b8f109f6b48568d94bfe978ba6ebff8d7957a0","unchanged frozen R88 guard")
    g=runpy.run_path(str(script),run_name="r104_retained_r88")
    held={k:v for k,v in g["retained_cases"](repo).items() if k.startswith("bc3-")}
    for name in ("four-color","punchthrough"):held["bc1-"+name]=g["valid_cases"]()[name]
    script=repo/"scripts/verify-r90-dds-rgb.py"
    need(sha(script.read_bytes())=="7c4d0ed6dc5c602c268113bf37e5333759e2777e9acc3349c01ba07db9c8842b","unchanged frozen R90 guard")
    held.update(runpy.run_path(str(script),run_name="r104_retained_r90")["valid_cases"]())
    for n,case in (("tga32","ascending-alpha-low-first"),("tga32-crop","crop5x7")):
        w,h,_,want=valid[case];held[n]=(w,h,g["tga"](w,h,want),want)
    need(len(held)==11,"all eleven prior DDS and lossless controls")
    return g,held

def patch(raw,at,x):return raw[:at]+struct.pack("<I",x)+raw[at+4:]

def denials(raw,bc1):
    profile=unsupported("DDS supports only ordinary single-level 2D textures")
    payload=decode("DDS block payload length mismatch")
    dim=limit("DDS image dimensions")
    entries=[
        ("short-header",raw[:127],decode("invalid or truncated DDS header")),
        ("header-size",patch(raw,4,123),decode("invalid DDS header sizes")),
        ("pixel-format-size",patch(raw,76,31),decode("invalid DDS header sizes")),
        ("flags-extra-pitch",patch(raw,8,0x8100f),decode("invalid ordinary DDS header flags")),
        ("volume",patch(raw,24,2),profile),
        ("mip-count-two",patch(raw,28,2),profile),
        ("cube",patch(raw,112,0x200),profile),
        ("dxt2-premultiplied",raw[:84]+b"DXT2"+raw[88:],OLD),
        ("dxt4-premultiplied",raw[:84]+b"DXT4"+raw[88:],OLD),
        ("dx10-unsupported",raw[:84]+b"DX10"+raw[88:],OLD),
        ("format-flags",patch(raw,80,5),OLD),
        ("zero-width",patch(raw,16,0),decode("zero-sized DDS image")),
        ("zero-height",patch(raw,12,0),decode("zero-sized DDS image")),
        ("huge-width",patch(raw,16,2**32-1),dim),
        ("linear-size-short",patch(raw,20,8),payload),
        ("linear-size-long",patch(raw,20,32),payload),
        ("truncated-block",raw[:143],payload),
        ("forged-bc1-size",patch(raw[:136],20,8),payload),
        ("r88-r90-bc1-dxt3-malformed",bc1[:84]+b"DXT3"+bc1[88:],payload),
        ("extra-byte",raw+b"\0",payload),
    ]
    out={n:(b,(len(b),4,16),err)for n,b,err in entries}
    out.update({
        "encoded-cap":(raw,(len(raw)-1,4,16),limit("encoded image bytes")),
        "dimension-cap":(raw,(len(raw),3,16),dim),
        "pixel-cap":(raw,(len(raw),4,15),limit("DDS image pixels")),
        "huge-grid-pixel-cap":(patch(patch(raw,16,2**32-1),12,2**32-1),(len(raw),2**32-1,16),limit("DDS image pixels")),
    })
    changed={n for n,_,_ in entries[11:]}|{"dimension-cap","pixel-cap","huge-grid-pixel-cap"}
    need(len(out)==24 and len(changed)==12 and all(out[n][2]!=OLD for n in changed),"24 exact negatives including 12 intended specificity changes")
    return out,changed

TESTS={"r104_dds_bc2_retained_healthy","r104_dds_bc2_valid_owned_pixels","r104_dds_bc2_malformed_and_caps","r104_dds_bc2_mtl_stage_glb"}
SENT=["R104_BC2_REQUIRED "+x for x in ("valid","typed-negative","facade")]

def native(repo,stdout,stderr,rc,phase):
    valid=valid_cases(repo);g,held=prior(repo,valid)
    old=phase=="old";failed=TESTS-{"r104_dds_bc2_retained_healthy"} if old else set()
    need(rc==(101 if old else 0),"exact actual runtime exit")
    need(not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr),"no unrelated compiler/tool error")
    names=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ",stdout)
    need(len(names)==4 and set(names)==TESTS,"exact test inventory")
    need(stdout.count(f"test result: {'FAILED' if old else 'ok'}. {4-len(failed)} passed; {len(failed)} failed; 0 ignored;")==1,"exact test completion counts")
    for name in TESTS:
        need(len(re.findall(r"(?m)^[ \t]+(?:[A-Za-z0-9_]+::)*"+name+r"$",stdout))==(name in failed),"exact failed test list "+name)
    both=stdout+"\n"+stderr
    for sent in SENT:need(both.count(sent)==int(old),"exact intended sentinel "+sent)
    need(len(re.findall(r"(?m)^thread .* panicked at ",both))==len(failed),"no unexpected panic")
    keyed,row_exact,tagged=(g[n] for n in ("keyed","row_exact","tagged"))
    legacy=keyed(stdout,"R104_BC2_LEGACY",held)
    for n,(w,h,b,want) in held.items():row_exact(legacy,n,dict(width=str(w),height=str(h),wire=b.hex(),rgba=want.hex()))
    rows=keyed(stdout,"R104_BC2_VALID",valid)
    for n,(w,h,b,want)in valid.items():
        base=dict(old=str(old).lower(),width=str(w),height=str(h),wire=b.hex())
        base.update(dict(error=eh(OLD)) if old else dict(rgba=want.hex(),owned="true"))
        row_exact(rows,n,base)
    need(tagged(stdout,"R104_BC2_VALID_DONE")==[f"missing={7 if old else 0} total=7"],"all exact valid outcomes")
    denied,changed=denials(valid["ascending-alpha-low-first"][2],held["bc1-four-color"][2])
    rows=keyed(stdout,"R104_BC2_DENIAL",denied)
    for n,(b,caps,err)in denied.items():
        historical=old and n in changed
        row_exact(rows,n,dict(old=str(historical).lower(),bytes_cap=str(caps[0]),dimension_cap=str(caps[1]),pixels_cap=str(caps[2]),wire=b.hex(),error=eh(OLD if historical else err)))
    need(tagged(stdout,"R104_BC2_DENIAL_DONE")==[f"missing={12 if old else 0} total=24"],"all exact typed-negative outcomes")
    cases=("ascending-alpha-low-first","crop5x7","r79-r90-former-dxt3-denial")
    rows=keyed(stdout,"R104_BC2_MTL",[f"{prefix}-{n}"for n in cases for prefix in ("healthy","target")])
    facades={}
    for n in cases:
        w,h,b,want=valid[n];ctl="healthy-"+n;tgt="target-"+n
        healthy=g["binary"](rows[ctl],"glb")
        base=dict(old="false",wire=g["tga"](w,h,want).hex(),rgba=want.hex(),glb=healthy.hex(),resource_exact="true",budget_exact="true",reopen_exact="true")
        row_exact(rows,ctl,base);facades[ctl]=g["glb_info"](healthy,w,h,want)
        if old:row_exact(rows,tgt,dict(old="true",wire=b.hex(),error=eh(OLD),resource_exact="true"))
        else:
            row_exact(rows,tgt,{**base,"wire":b.hex()})
            need(g["glb_info"](g["binary"](rows[tgt],"glb"),w,h,want)==facades[ctl],"exact actual GLB")
    need(tagged(stdout,"R104_BC2_MTL_DONE")==[f"missing={3 if old else 0} total=3"],"all exact facade outcomes")
    marks=[line[line.index("R104_BC2_"):] for line in stdout.splitlines() if "R104_BC2_" in line]
    need(len(marks)==51,"all literal records: 11 + 7 + 1 + 24 + 1 + 6 + 1")
    return dict(phase=phase,passed=4-len(failed),failed=sorted(failed),valid=7,negative=24,negativePriorityChanged=12,healthy=11,facades=facades,markers=len(marks),literalMarkerSha256=sha("\n".join(marks).encode()),stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))

def official(repo,raw):
    valid=valid_cases(repo)
    prefix="R104_BC2_OFFICIAL "
    lines=raw.splitlines()
    need(len(lines)==1 and lines[0].startswith(prefix),"exact single official raw parser report")
    value=json.loads(lines[0][len(prefix):])
    want=dict(revision=188,scope="positive legacy DXT3 compressed parser format dimensions and exact block payload only",results=[
        dict(case=n,width=w,height=h,wire=b.hex(),payload=b[128:].hex(),format=33778,mipmapCount=1,isCubemap=False)
        for n,(w,h,b,_) in valid.items()])
    need(value==want,"exact seven pinned official parser cases and full compressed bytes")
    return dict(reference=188,cases=7,raw=pair(raw.encode()),compressedOnly=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--phase",choices=["old","new","official","fixtures"],required=True)
    p.add_argument("--stdout",type=Path)
    p.add_argument("--stderr",type=Path)
    p.add_argument("--exit",type=int,dest="rc")
    a=p.parse_args()
    if a.phase=="fixtures":
        v=valid_cases(a.repo);g,h=prior(a.repo,v);d,c=denials(v["ascending-alpha-low-first"][2],h["bc1-four-color"][2])
        result=dict(pureFixtureCheck=True,valid=len(v),healthy=len(h),negative=len(d),priorityChanges=len(c),payloadBytes={n:len(vv[2])-128 for n,vv in v.items()},rgbaBytes={n:len(vv[3])for n,vv in v.items()})
    elif a.phase=="official":result=official(a.repo,a.stdout.read_text())
    else:result=native(a.repo,a.stdout.read_text(),a.stderr.read_text(),a.rc,a.phase)
    print(json.dumps(result,sort_keys=True))

if __name__=="__main__":main()
