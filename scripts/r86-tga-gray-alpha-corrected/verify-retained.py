#!/usr/bin/env python3
"""Exact retained actual named native tests and complete raw row/data maps."""
import hashlib,json,re,struct,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:{"bytes":len(b),"sha256":H(b)}
def need(ok,label):
    if not ok:raise ValueError(label)
R72_NAMES={"r72_prior_nonindexed_tga_exact","r72_prior_tga_limits_and_short_payload","r72_desired_indexed_tga_all_origins_raw_rle","r72_desired_indexed_tga_content_and_bounds","r72_domain_indexed_tga_invalid_or_unsupported_headers","r72_desired_mtl_indexed_tga_image_decode"}
R79_NAMES={"r79_prior_rgba_tga_and_mtl_glb_exact","r79_prior_dds_malformed_and_caps_deny","r79_desired_dds_bc3_owned_rgba","r79_desired_dds_mtl_glb_cpu"}
EXT_NAMES=("hdr_decoder_handles_flat_and_rle_and_rejects_malformed","tga_decoder_handles_uncompressed_rle_and_reports_short_payload","ktx2_decoder_rejects_bad_magic_and_truncated_container")
SAMPLES={"one":(4,4),"crop":(5,3),"tiny":(1,1),"rows":(8,8),"endpoints":(4,1)}
DENY={"magic","short-header","header-size","missing-pixel-format-flag","zero-height","zero-width","huge-width","linear-size","depth","mip-count","pixel-format-size","pixel-format-flags","dxt1","dxt2","dxt3","dxt4","dx10","no-caps-texture","cube","volume","short-block","extra-payload","valid-mipped","valid-dx10"}
CAP={"encoded-cap","dimension-cap","pixel-cap"}
R72_GROUPS={
    "R72_TGA_PRIOR":{f"rgb_{kind}_{origin}" for kind in ("raw","rle") for origin in ("bl","br","ul","ur")}|{"gray_raw_ul","gray_rle_br","bgra_rle_bl","legacy_rgb_map_skip"},
    "R72_TGA_PRIOR_BOUND":{"width","pixels","encoded","raw_short"},
    "R72_TGA_TARGET":{f"indexed_{kind}_{origin}" for kind in ("raw","rle") for origin in ("bl","br","ul","ur")},
    "R72_TGA_CONTENT":{"truncated_id","truncated_palette","raw_short","index_below","index_above","rle_index_above","rle_no_header","rle_no_index","rle_literal_short","rle_overrun","width","pixels","encoded"},
    "R72_TGA_DOMAIN":{"no_map","empty_map","range_overflow","palette16","index16","interleaved","alpha_descriptor","map_type2"},
    "R72_TGA_MTL":{"rgb_raw_ul","indexed_raw_ul"},
}
R79_GROUPS={"R79_DDS_PRIOR":set(SAMPLES),"R79_DDS_DENY":DENY|CAP,"R79_DDS_TARGET":set(SAMPLES),"R79_DDS_FACADE":{"prior","target"}}
def result(raw,err,rc,names):
    s=raw.decode();e=err.decode()
    need(rc==0 and not re.search(r"(?m)^error(?:\[[^\]]+\])?: ",e) and "panicked at" not in s+e,"retained full native success")
    got=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ",s)
    need(len(got)==len(names) and set(got)==set(names),"exact retained named test set")
    need(len(re.findall(r"(?m)^test result: ok\. "+str(len(names))+r" passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s))==1,"exact retained completed test counts")
    return {"passed":len(names),"names":sorted(names),"stdout":M(raw),"stderr":M(err),"exit":rc}
def groups(raw,prefix,want,term=None):
    found={k:{} for k in want};terms=[]
    for line in raw.decode().splitlines():
        m=re.search(r"(^|test [A-Za-z0-9_:]+ \.\.\. )("+prefix+r"[A-Z_]+) (.*)$",line)
        if not m:continue
        need(m.start()==0,"exact actual marker origin")
        tag,row=m[2],m[3]
        if term and tag==term[0]:
            terms.append(row);continue
        need(tag in found,"unexpected retained marker "+tag)
        d={}
        for token in row.split(" "):
            need("=" in token,"exact marker field")
            k,v=token.split("=",1);need(k not in d,"duplicate marker field");d[k]=v
        k=d["case"];need(k not in found[tag],"duplicate actual marker case");found[tag][k]=d
    need(all(set(found[k])==want[k] for k in want),"all exact retained marker names")
    if term:need(terms==[term[1]],"exact retained terminal")
    return found
def hexb(s):
    need(re.fullmatch(r"[0-9a-f]+",s) and len(s)%2==0,"canonical hex");return bytes.fromhex(s)
def fnv(b):
    v=0xcbf29ce484222325
    for x in b:v=((v^x)*0x100000001b3)&((1<<64)-1)
    return str(v)
def prior_r72(raw,err,rc):
    receipt=result(raw,err,rc,R72_NAMES);g=groups(raw,"R72_TGA_",R72_GROUPS)
    for tag,rows in g.items():
        for n,row in rows.items():
            wire=hexb(row["wire"]);need(len(wire)>=18,"complete retained TGA wire")
            if "direct" in row:hexb(row["direct"]);hexb(row["detected"])
            if "rgba" in row:need(len(hexb(row["rgba"]))==32,"complete retained 4x2 pixels")
            if "expected" in row:need(row["rgba"]==row["expected"],"exact retained current decoded pixels")
            if "old" in row:need(row["old"]=="false","no retained missing capability")
            if "selected" in row:need(row["selected"]=="true","retained selected domain")
            if "typed" in row:need(row["typed"]=="true","retained precise selected denial")
            if "direct_detected_exact" in row:need(row["direct_detected_exact"]=="true","retained direct/detected exact")
    return {**receipt,"rows":g,"rowCount":sum(map(len,g.values()))}
def prior_r79(root,raw,err,rc,out):
    receipt=result(raw,err,rc,R79_NAMES);g=groups(raw,"R79_DDS_",R79_GROUPS,("R79_DDS_TARGET_TERMINAL","missing=0 total=5"))
    expected={f"prior-{n}.{x}" for n in SAMPLES for x in ("tga","rgba")}|{f"target-{n}.rgba" for n in SAMPLES}|{f"deny-{n}.dds" for n in DENY}|{f"{n}.{ext}" for n in ("prior","target") for ext in ("texture.rgba","frame.rgba","frame.depth","glb")}
    need(len(expected)==47 and {p.name for p in out.iterdir()}==expected and all(p.is_file() and not p.is_symlink() for p in out.iterdir()),"all47 retained raw R79 files")
    data={n:(out/n).read_bytes() for n in sorted(expected)}
    base=root/"crates/tria/fixtures/r79-dds-bc3"
    for n,(w,h) in SAMPLES.items():
        p=(base/(n+".rgba")).read_bytes();wire=(base/(n+".dds")).read_bytes()
        need(len(p)==w*h*4 and data[f"prior-{n}.rgba"]==data[f"target-{n}.rgba"]==p,"exact R79 retained full authored pixels")
        prior=g["R79_DDS_PRIOR"][n];target=g["R79_DDS_TARGET"][n]
        need(prior==dict(case=n,width=str(w),height=str(h),wire=fnv(data[f"prior-{n}.tga"]),rgba=p.hex(),exact="true"),"complete R79 retained TGA result")
        need(target==dict(case=n,selected="true",width=str(w),height=str(h),wire=fnv(wire),rgba=p.hex(),owned="true"),"complete retained DDS owned result")
    for n,row in g["R79_DDS_DENY"].items():
        wire=data[f"deny-{n}.dds"] if n in DENY else (base/"crop.dds").read_bytes()
        need(row["wire"]==fnv(wire) and row["rejected"]=="true" and row["kind"] in ("decode","unsupported","invalid","limit"),"exact retained denial wire and typed kind")
    for n,row in g["R79_DDS_FACADE"].items():
        p=data[n+".texture.rgba"];f=data[n+".frame.rgba"];d=data[n+".frame.depth"];glb=data[n+".glb"]
        need(p==(base/"rows.rgba").read_bytes() and len(f)==65*49*4 and len(d)==65*49*4 and glb[:12]==struct.pack("<4sII",b"glTF",2,len(glb)),"full retained R79 facade raw")
        covered=sum(any(f[i:i+3]) for i in range(0,len(f),4))
        need(row==dict(case=n,selected="true",rgba=p.hex(),frame=fnv(f),depth=fnv(d),glb=fnv(glb),glb_bytes=str(len(glb)),covered=str(covered),resource_exact="true",stage_budget_exact="true",workers_exact="true",reopen_exact="true") and covered>100,"exact retained R79 complete raw binding")
    for ext in ("texture.rgba","frame.rgba","frame.depth","glb"):need(data["prior."+ext]==data["target."+ext],"complete retained DDS/TGA facade equivalence")
    return {**receipt,"rows":g,"terminal":"missing=0 total=5","rowCount":1+sum(map(len,g.values())),"rawFiles":{n:M(b) for n,b in data.items()}}
def extension(raw,err,rc,name):
    need(name in EXT_NAMES,"retained named v1 extension")
    return result(raw,err,rc,{name})
