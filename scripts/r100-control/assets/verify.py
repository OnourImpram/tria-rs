#!/usr/bin/env python3
"""Independent old-proof verifier: original logs/raw wire, never executes product."""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import zlib

ROOT = Path(__file__).resolve().parent
H = lambda b: hashlib.sha256(b).hexdigest()
P = lambda b: {"bytes": len(b), "sha256": H(b)}
U = "KHR_materials_unlit"
E = "KHR_materials_emissive_strength"
T = "KHR_texture_transform"
X = sorted([E, "KHR_materials_clearcoat", "KHR_materials_sheen",
            "KHR_materials_iridescence", "KHR_materials_specular",
            "KHR_materials_anisotropy", "KHR_materials_ior"])

def need(condition, reason):
    if not condition:
        raise ValueError(reason)

def jload(b):
    def unique(rows):
        d = {}
        for k, v in rows:
            need(k not in d, "duplicate JSON " + k)
            d[k] = v
        return d
    return json.loads(b, object_pairs_hook=unique, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def glb(path):
    b = path.read_bytes()
    need(len(b) >= 28 and b[:4] == b"glTF" and struct.unpack_from("<II", b, 4) == (2, len(b)), f"GLB envelope {path.name}")
    n = struct.unpack_from("<I", b, 12)[0]
    need(n % 4 == 0 and b[16:20] == b"JSON" and 28+n <= len(b) and b[24+n:28+n] == b"BIN\0", f"GLB chunks {path.name}")
    bin_size = struct.unpack_from("<I", b, 20+n)[0]
    need(bin_size == len(b)-28-n and bin_size%4 == 0, f"GLB BIN size {path.name}")
    j = jload(b[20:20+n]); raw = b[28+n:]
    need(len(j["buffers"]) == 1 and j["buffers"][0]["byteLength"] <= len(raw), f"embedded buffer {path.name}")
    for view in j["bufferViews"]:
        need(view["buffer"] == 0 and view.get("byteOffset",0)+view["byteLength"] <= len(raw), "valid view")
    return j, raw, P(b)

def mat(j, name):
    n = [n for n in j["nodes"] if n.get("name") == name]
    need(len(n)==1 and "mesh" in n[0], "unique actual mesh node "+name)
    p=j["meshes"][n[0]["mesh"]]["primitives"]
    need(len(p)==1, "one actual primitive")
    return j["materials"][p[0]["material"]], p[0]

def exact_material(j, name, ext, mode=4):
    m,p=mat(j,name)
    need(sorted(m.get("extensions",{})) == sorted(ext) and p.get("mode",4) == mode, "material extension/topology "+name)
    if U in ext:
        need(m["extensions"][U] == {}, "unlit payload")
    return m

def union(j, exp):
    need(len(j.get("extensionsUsed",[]))==len(set(exp)) and set(j.get("extensionsUsed",[]))==set(exp),"exact used union")

def raw_frame(root, tag):
    rgba=(root/(tag+"-rgba")).read_bytes(); dep=(root/(tag+"-depth")).read_bytes()
    need(len(rgba)==len(dep)==65*65*4,"whole frame/depth bytes "+tag)
    z=struct.unpack("<4225f",dep)
    need(all(math.isfinite(v) and 0 <= v <= 1 for v in z),"finite depth "+tag)
    need(any(v<1 for v in z) and len(set(rgba[i:i+4] for i in range(0,len(rgba),4)))>1,"visible geometry "+tag)
    return rgba,dep

def pinned_tap(path, stderr, exitcode):
    b=path.read_bytes(); rows=b.decode().splitlines()
    need(stderr.read_bytes()==b"" and exitcode.read_text().strip()=="1","actual SDK runtime exit1/no stderr")
    expected=[("base",x)for x in range(1,11)]+[("asset",x)for x in range(1,11)]
    status=[(m[1],int(m[2]),m[3])for l in rows if (m:=re.fullmatch(r"(ok|not ok) (\d+) - (.+)",l))]
    need(len(status)==20 and [s[1]for s in status]==list(range(1,21)),"all 20 actual TAP tests")
    names=["dormant extension conflict (physical)","dormant extension conflict (unlit)",
           "healthy controls for lit extension union and plain unlit raw topology",
           "mixed texture MASK / BLEND branch union and ownership","active optical transmission only exported draws (mask=false)",
           "active optical transmission only exported draws (mask=true)",
           "visible lines emissive strength incompatible, cache atomic (styled=false)",
           "visible lines emissive strength incompatible, cache atomic (styled=true)",
           "visible points emissive strength incompatible, cache atomic (styled=false)",
           "visible points emissive strength incompatible, cache atomic (styled=true)"]
    for (result,i,name),(entry,k) in zip(status,expected,strict=True):
        need(name==entry+": R100 "+names[k-1] and result==("ok"if k==3 else"not ok"),"intended exact test status "+name)
    need(rows.count("# tests 20")==rows.count("# pass 2")==rows.count("# fail 18")==1 and rows.count("# skipped 0")==1,"no missing/skipped SDK tests")
    need(b.count(b"failureType: 'testCodeFailure'")==18 and b.count(b"incompatible dormant physical extensions must not coexist with unlit")==6 and b.count(b"error: 'Missing expected exception.'")==4 and b.count(b"error: 'Missing expected exception: a previously observed triangle/material cache must not bypass denial'")==8,"18 isolated assertion failures")
    markers=[jload(l[len("# R100_UNLIT_GLB "):])for l in rows if l.startswith("# R100_UNLIT_GLB ")]
    need(markers==jload((ROOT/"old-sdk-pins.json").read_bytes()),"all24 actual old SDK marker hashes and semantic values exact")
    return {"log":P(b),"rows":len(markers),"tests":20,"healthy":2,"red":18,"oldRows":markers}

def png_rgba(b):
    need(b[:8]==b"\x89PNG\r\n\x1a\n","PNG signature")
    pos=8; data=b""; wh=None
    while pos<len(b):
        n=int.from_bytes(b[pos:pos+4],"big"); kind=b[pos+4:pos+8]; chunk=b[pos+8:pos+8+n]
        need(pos+12+n<=len(b) and zlib.crc32(kind+chunk)==int.from_bytes(b[pos+8+n:pos+12+n],"big"),"PNG CRC")
        if kind==b"IHDR":
            wh=struct.unpack(">IIBBBBB",chunk);need(wh==(2,1,8,6,0,0,0),"exact 2x1 RGBA8")
        elif kind==b"IDAT":data+=chunk
        pos+=12+n
    need(pos==len(b) and wh is not None,"PNG full extent")
    raw=zlib.decompress(data);need(len(raw)==9,"two RGBA texels")
    f=raw[0];need(0<=f<=4,"PNG filter"); row=[]
    for i,v in enumerate(raw[1:]):
        left=row[i-4]if i>=4 else 0
        row.append((v+(left if f in (1,4) else left//2 if f==3 else 0))&255)
    return row

def mixed(j,raw,normal):
    left=exact_material(j,"left",[U] if normal else [U,E,"KHR_materials_clearcoat","KHR_materials_ior"])
    right=exact_material(j,"right",["KHR_materials_clearcoat","KHR_materials_ior"])
    need(left.get("alphaMode")=="MASK" and left.get("alphaCutoff")==0.5 and right.get("alphaMode")=="BLEND","MASK / BLEND coverage")
    need(left.get("doubleSided") is right.get("doubleSided") is True,"double sided")
    need(len(j["images"])==len(j["textures"])==1,"shared single image and texture")
    for m in [left,right]:
        p=m["pbrMetallicRoughness"]["baseColorTexture"]
        need(p["index"]==0 and p["extensions"][T]=={"offset":[.25,.125],"scale":[.5,.75],"rotation":.25},"exact KHR texture transform")
    image=j["images"][0];need(image["mimeType"]=="image/png","embedded PNG")
    v=j["bufferViews"][image["bufferView"]];o=v.get("byteOffset",0)
    need(png_rgba(raw[o:o+v["byteLength"]])==[255,80,40,255,40,180,255,0],"actual embedded exact RGBA")
    union(j,[U,T,"KHR_materials_clearcoat","KHR_materials_ior"]+([]if normal else[E]))

def native_raw(root):
    names = set()
    def G(tag,name):
        file=tag+"-"+name+".glb";names.add(file);return glb(root/file)
    def F(tag):
        names.update({tag+"-rgba",tag+"-depth"});return raw_frame(root,tag)
    for tag in ["triangle-flag","triangle-enum"]:
        j,_,p=G(tag,"whole");jb,_,pb=G(tag,"branch");jn,_,pn=G(tag,"normal")
        need(p==pb,"literal old branch/whole "+tag)
        exact_material(j,"unlit",[U]+X);union(j,[U]+X);exact_material(jn,"unlit",[U]);union(jn,[U])
        need(F(tag)==F(tag+"-normal") and p!=pn,"inactive authored extension pixel/depth exact "+tag)
    j,_,_=G("physical","whole");exact_material(j,"physical",X);union(j,X);F("physical")
    j,b,_=G("mixed","whole");mixed(j,b,False)
    jn,bn,_=G("mixed","normal");mixed(jn,bn,True)
    jl,_,_=G("mixed","left");exact_material(jl,"left",[U,E,"KHR_materials_clearcoat","KHR_materials_ior"])
    jr,_,_=G("mixed","right");exact_material(jr,"right",["KHR_materials_clearcoat","KHR_materials_ior"])
    need(mat(j,"right")[0]==mat(jn,"right")[0]==mat(jr,"right")[0],"exact physical sibling material")
    need(F("mixed")==F("mixed-normal"),"dormant mixed full frame/depth")
    for tag in ["optical-opaque","optical-mask"]:
        j,_,_=G(tag,"whole");k,_,_=G(tag,"branch");safe,_,_=G(tag,"safe")
        for doc in [j,k]:
            m=exact_material(doc,"optical",[U,"KHR_materials_transmission"])
            need(m["extensions"]["KHR_materials_transmission"]=={"transmissionFactor":.75},"actual optical factor")
        exact_material(safe,"good",[U])
        for name in ["hidden","masked"]:
            no,_,_=G(tag,name);exact_material(no,"good",[U]);need("KHR_materials_transmission"not in no.get("extensionsUsed",[]),"excluded optical not exported")
        F(tag)
    for kind,mode in [("line",1),("point",0)]:
        for style in ["raw","styled"]:
            tag="flat-"+kind+"-"+style
            sh,_,_=G(tag,"shared");tri,_,_=G(tag,"triangle")
            j,_,_=G(tag,"whole");jn,_,_=G(tag,"normal")
            exact_material(sh,"triangle",[U,E]);exact_material(sh,"flat",[U,E],mode)
            exact_material(tri,"triangle",[U,E]);m=exact_material(j,"flat",[U,E],mode)
            need(m["extensions"][E]["emissiveStrength"]==2,"actual active nontriangle strength")
            exact_material(jn,"flat",[U],mode)
            u,v=F(tag);x,y=F(tag+"-normal");need(u!=x and v==y,"actually visible emissive pixel change, depth retained")
    need(len(names)==71 and set(p.name for p in root.iterdir())==names,"all exact 71 raw native evidence files")
    return {n:P((root/n).read_bytes())for n in sorted(names)}

def native_logs(proof,profile):
    e=proof/profile
    old=(e/"observer.stdout").read_bytes();err=(e/"observer.stderr").read_bytes()
    need((e/"observer.exit").read_text().strip()=="0" and b"test result: ok. 1 passed; 0 failed;" in old and b"error:" not in err,"actual native old observer passes")
    tags=["triangle-flag","triangle-enum","physical","mixed","optical-opaque","optical-mask","flat-line-raw","flat-line-styled","flat-point-raw","flat-point-styled"]
    for tag in tags:need(old.count(("R100_UNLIT_NATIVE_OLD "+tag+" ").encode())==1,"native observer literal case "+tag)
    for lane in ["desired-no-assets","desired-assets"]:
        b=(e/(lane+".stdout")).read_bytes();k=(e/(lane+".stderr")).read_bytes()
        need((e/(lane+".exit")).read_text().strip()=="101" and b"test result: FAILED. 1 passed; 4 failed;"in b and b"error[E"not in k,"actual native desired 4 runtime reds,1 healthy")
        want=["effective_unlit_does_not_emit_incompatible_dormant_extensions","mixed_textured_mask_blend_preserves_distinct_extension_union_and_pixels","active_unlit_optical_transmission_is_typed_and_filtered_by_export_scope","flat_emissive_strength_is_visibly_active_and_cannot_be_silently_dropped"]
        for n in want:need(re.search(rb"(?m)^    "+n.encode()+rb"$",b) is not None,"specific actual failure-summary test "+n)
        need(re.search(rb"test physical_extensions_and_dormant_neutral_unlit_are_healthy_controls \.\.\. ok",b)is not None,"native healthy control")
        # panic reasons distinguish missing typed admission vs malformed wire.
        full=b+k;need(b"expected typed optical:transmission failure" in full and b"expected typed flat:emissive_strength failure"in full,"actual missing typed validation")
        need(b"EXTENSIONS.iter().all" in full,"actual dormant extension conflict")
    return native_raw(e/"raw")

def official(proof):
    expected={"basic-mask":"2b2c785cdc8db802b5c9bbac4d2877b106d700a72fc8c1db3cb39608e09e8a7d",
              "physical-blend":"7d44a21e447bccca4d42477ed6849aa71a610e464ff55d019cf147f9f042d89b",
              "mixed":"e0de212dac26efd9f7afe713c4dcfbb5ff9d2170913b37504166a722f18996aa",
              "physical-optical":"26132cfde2dcc3ba486d4a16e5b99bfc70ea73ac712f805a04eecf8a900b8c0e"}
    b=(proof/"official.stdout").read_bytes()
    need((proof/"official.exit").read_text().strip()=="0" and (proof/"official.stderr").read_bytes()==b"","official zero/stderr")
    rows=[jload(l[len("R100_UNLIT_OFFICIAL "):])for l in b.decode().splitlines()if l.startswith("R100_UNLIT_OFFICIAL ")]
    need([r["case"]for r in rows]==list(expected),"four actual official cases")
    for r in rows:
        tag=r["case"];path=proof/"official"/(tag+".glb");j,_,p=glb(path)
        need(path.read_bytes().hex()==r["hex"] and p=={"bytes":r["bytes"],"sha256":r["sha256"]} and r["sha256"]==expected[tag]and r["sourceUnchanged"]is True and r["revision"]==188,"actual exact pinned r188 GLB "+tag)
        if tag in ["basic-mask","mixed"]:
            m=exact_material(j,"basic",[U]);need(m["alphaMode"]=="MASK"and m["alphaCutoff"]==.5,"genuine basic MASK")
        if tag in ["physical-blend","mixed"]:
            m=exact_material(j,"physical",X);need(m["alphaMode"]=="BLEND","genuine physical BLEND")
        if tag=="physical-optical":
            m=exact_material(j,"optical",X+["KHR_materials_transmission","KHR_materials_volume"]);need(m["extensions"]["KHR_materials_transmission"]=={"transmissionFactor":.75},"genuine optical physical")
    return {r["case"]:r["sha256"]for r in rows}

def main():
    p=argparse.ArgumentParser();p.add_argument("--proof",type=Path,required=True);p.add_argument("--sdk-only",action="store_true");a=p.parse_args();d=a.proof
    result={}
    for name in ["source-old","installed-old"]:
        result[name]=pinned_tap(d/(name+".tap"),d/(name+".stderr"),d/(name+".exit"))
    need(result["source-old"]["oldRows"]==result["installed-old"]["oldRows"],"packed/checkout original witnesses identical")
    if not a.sdk_only:
        maps={p:native_logs(d,p)for p in ["debug","release"]}
        result.update({"nativeRawFiles":{p:len(m)for p,m in maps.items()},"nativeRawMaps":maps,"nativeProfileDifferences":[k for k in maps["debug"]if maps["debug"][k]!=maps["release"][k]],"nativeObservedProfiles":2,"official":official(d)})
    result["classification"]="OLD_PROOF_OBSERVED" if not a.sdk_only else "SDK_OLD_PARTIAL"
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":main()
