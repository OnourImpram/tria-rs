#!/usr/bin/env python3
"""R105 independent authored wire oracle + exact OLD/NEW native and public Web raw gate."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct

BASE="e962137a1b61ae4a4b923966d8e082dcef0f54ac"
TREE="5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0"
CORPUS="70918259bbf91686b6fae9076459009d84fa40d9d9e07e11d2c53793c9bf0f98"
KHRONOS_COMMIT="70b5e4101725950fb8f3f94dd72c37e758ce5daf"
KHRONOS_SHA="f59a411d42b52ff7099b98d57fcb2bf4cb2835e7f543d55ab2b08e40c9bec6dc"
DRACO_SHA="02b56462fd51ce25d63ac4578a2a343ec98024595453e182accc98485fb76a3a"
CODES={5120:"b",5121:"B",5122:"h",5123:"H",5126:"f"}
SEMANTICS=("POSITION","NORMAL","TANGENT")
ERR="invalid asset: invalid attribute component or normalization"
NAMES_NATIVE=(
    "r105_quantized_morph_legal_controls",
    "r105_quantized_morph_requires_semantic_component_validation",
    "r105_quantized_morph_retains_existing_denials",
)
STATUS_NATIVE=("legal","old-accept","retained-denial")
NAMES_WEB=(
    "R105 quantized morph legal signed/FLOAT, sparse, Draco and unsigned base controls",
    "R105 retains existing malformed/extension/shape/stride and sparse denials",
    "R105 rejects incompatible signedness/normalization on morph targets",
)
STATUS_WEB=("legal","retained-denial","old-accept")
MALFORMED={
    "retained-shape":"invalid asset: accessor shape or count",
    "retained-count":"invalid asset: accessor shape or count",
    "retained-stride":"invalid asset: unaligned vertex attribute",
    "retained-sparse-duplicate":"invalid asset: sparse indices out of range or not strictly increasing",
    "retained-sparse-view-target":"invalid asset: sparse bufferView target",
    "retained-sparse-truncated":"invalid asset: accessor outside bufferView",
    "retained-missing-tangent":"invalid asset: morph tangent without base tangent",
    "retained-nonfinite-f32":"invalid asset: non-finite accessor data",
    "retained-sample-cap":"asset limit exceeded: morph samples",
    "retained-vertex-cap":"asset limit exceeded: vertices",
}
def digest(b): return hashlib.sha256(b).hexdigest()
def fbits(x): return struct.unpack("<I",struct.pack("<f",x))[0]
def fnv(b):
    h=0xcbf29ce484222325
    for x in b: h=((h^x)*0x100000001b3)&0xffffffffffffffff
    return f"{h:016x}"
def load_json(text):
    def pairs(items):
        out={}
        for key,value in items:
            assert key not in out,key
            out[key]=value
        return out
    return json.loads(text,object_pairs_hook=pairs)
def value(code,normalized,x):
    if normalized and code!=5126:
        x=max(-1,x/{5120:127,5121:255,5122:32767,5123:65535}[code])
    return fbits(x)
def read_accessor(doc,buf,id):
    a=doc["accessors"][id]
    code=a["componentType"];norm=a.get("normalized",False)
    assert a["type"]=="VEC3" and a["count"]==3
    size=struct.calcsize(CODES[code]);width=size*3
    def read(view,off,count,fmt,stride):
        v=doc["bufferViews"][view];start=v.get("byteOffset",0)+off
        assert v["buffer"]==0 and start+((count-1)*stride)+struct.calcsize(fmt)<=v.get("byteOffset",0)+v["byteLength"]
        return [struct.unpack_from(fmt,buf,start+i*stride) for i in range(count)]
    if "bufferView" in a:
        v=doc["bufferViews"][a["bufferView"]]
        raw=read(a["bufferView"],a.get("byteOffset",0),3,"<"+CODES[code]*3,v.get("byteStride",width))
    else: raw=[(0,0,0)]*3
    if "sparse" in a:
        s=a["sparse"];ix=s["indices"];vals=s["values"]
        assert ix["componentType"]==5121 and s["count"]==2
        indices=read(ix["bufferView"],ix.get("byteOffset",0),2,"<B",1)
        assert indices==[(0,),(2,)]
        for i,v in zip(indices,read(vals["bufferView"],vals.get("byteOffset",0),2,"<"+CODES[code]*3,width)):
            raw[i[0]]=v
    return [value(code,norm,x) for r in raw for x in r]
def fixtures(repo):
    p=repo/"crates/tria-assets/fixtures/r105-morph-quantization.json"
    raw=p.read_bytes();assert digest(raw)==CORPUS
    corpus=load_json(raw)
    assert corpus["schema"]=="r105-gltf-quantized-morph-semantic-v1"
    assert corpus["khronosCommit"]==KHRONOS_COMMIT and corpus["khronosSha256"]==KHRONOS_SHA
    draco=(repo/"crates/tria-assets/fixtures/blender_draco_triangle.glb").read_bytes()
    assert digest(draco)==DRACO_SHA
    j=struct.unpack_from("<I",draco,12)[0];base_draco=draco[28+j:]
    cs=corpus["cases"]
    assert len(cs)==len({c["case"] for c in cs})==92
    assert Counter(c["status"] for c in cs)=={"legal":35,"old-accept":35,"retained-denial":22}
    assert Counter((c["draco"],c["status"]) for c in cs)=={(False,"legal"):29,(True,"legal"):6,(False,"old-accept"):32,(True,"old-accept"):3,(False,"retained-denial"):22}
    core={tuple(c[k] for k in ("semantic","component","normalized","layout")) for c in cs if c["case"].startswith("core-") and c["extension"]}
    assert core=={(s,k,n,l) for s in SEMANTICS for k in CODES for n in (False,True) for l in ("dense","sparse")}
    assert {c["case"] for c in cs if c["case"].startswith("retained-")}==set(MALFORMED)
    assert {c["case"] for c in cs if c["case"].startswith("base-")}=={f"base-position-{k}-{n}" for k in ("u8","u16") for n in ("raw","norm")}
    for c in cs:
        name=c["case"];doc=c["doc"];buf=bytes.fromhex(c["bin"]);p=doc["meshes"][0]["primitives"][0]
        assert len(buf)==doc["buffers"][0]["byteLength"] and doc["buffers"][0]["uri"]=="morph.bin"
        assert doc["nodes"][0]["weights"]==[.5] and doc["meshes"][0]["weights"]==[.25]
        assert doc["meshes"][0]["extras"]["targetNames"]==["Delta"]
        assert p["targets"]==[{c["semantic"]:c["targetAccessor"]}]
        a=doc["accessors"][c["targetAccessor"]];code=c["component"];norm=c["normalized"]
        assert a["componentType"]==code and a.get("normalized",False)==norm
        assert ("sparse" in a)==(c["layout"]=="sparse")
        ext="KHR_mesh_quantization" in doc.get("extensionsRequired",[])
        assert ext==c["extension"]==("KHR_mesh_quantization" in doc.get("extensionsUsed",[]))
        if c["draco"]:
            assert buf.startswith(base_draco) and "KHR_draco_mesh_compression" in p["extensions"]
            base_bits=list(map(fbits,[-1.,0.,1.,1.,0.,1.,1/16384.,0.,-1.]))
        else: base_bits=read_accessor(doc,buf,p["attributes"]["POSITION"])
        assert base_bits==c["baseBits"],name
        if name in MALFORMED:
            assert c["status"]=="retained-denial" and c["expectedError"]==MALFORMED[name] and c["deltaBits"] is None
            continue
        # Normative independent Khronos table: signed morph delta component
        # restrictions, never apply base POSITION unsigned rule to a delta.
        good=(code==5126 and not norm) or (ext and code in (5120,5122) and (c["semantic"]=="POSITION" or norm))
        old=(code==5126 and not norm) or (ext and code!=5126)
        assert c["status"]==("legal" if good else "old-accept" if old else "retained-denial"),name
        assert c["expectedError"]==(None if good else ERR)
        if old: assert c["deltaBits"]==read_accessor(doc,buf,c["targetAccessor"]),name
        else: assert c["deltaBits"] is None
    return cs
def check_raw(cs,phase,mode,stdout,stderr,exitcode):
    old=phase=="old"
    native=mode=="native"
    cs=[c for c in cs if native or "caps" not in c]
    statuses=STATUS_NATIVE if native else STATUS_WEB
    names=NAMES_NATIVE if native else NAMES_WEB
    order=[c for s in statuses for c in cs if c["status"]==s]
    prefix="R105_MORPH_QUANT_NATIVE " if native else "# R105_MORPH_QUANT_WEB "
    lines=[]
    for line in stdout.splitlines():
        if prefix in line:
            if native: assert line.startswith(prefix) or re.match(r"^test r105_quantized_morph_\w+ \.\.\. R105_MORPH_QUANT_NATIVE ",line),line
            else: assert line.startswith(prefix),line
            lines.append(line.split(prefix,1)[1])
    rows=list(map(load_json,lines))
    assert len(rows)==len(order)==(92 if native else 90)
    assert [r["case"] for r in rows]==[c["case"] for c in order]
    for r,c in zip(rows,order):
        b=bytes.fromhex(c["bin"]);expect={"case":c["case"],"status":c["status"],"semantic":c["semantic"],"wireBytes":len(b)}
        if native: expect.update(wireFNV64=fnv(b),wireHex=c["bin"])
        else: expect["wireSha256"]=digest(b)
        result=r["result"]
        accept=c["status"]=="legal" or old and c["status"]=="old-accept"
        if accept:
            if native:
                expect["result"]={"old":c["status"]=="old-accept","accepted":True,"baseBits":c["baseBits"],"deltaBits":c["deltaBits"],"floatReferenceExact":True,"posesExact":True,"restUnchanged":True}
            else:
                assert re.fullmatch(r"[0-9a-f]{64}",result["sha256"]) and 1024<result["bytes"]<4096
                expect["result"]={"accepted":True,"baseBits":c["baseBits"],"deltaBits":c["deltaBits"],"sha256":result["sha256"],"bytes":result["bytes"],"floatReferenceExact":True}
        else:
            if native: expect["result"]={"old":False,"accepted":False,"error":c["expectedError"]}
            else: expect["result"]={"accepted":False,"error":"Error: "+c["expectedError"],"unchanged":True}
        assert r==expect,c["case"]
    expected_failed=NAMES_NATIVE[1] if native else NAMES_WEB[2]
    if native:
        matches=list(re.finditer(r"^test (r105_quantized_morph_\w+) \.\.\. (?:[^\n]*\n)*?^(ok|FAILED)$",stdout,re.M))
        assert [(m[1],m[2]) for m in matches]==[(name,"FAILED" if old and name==expected_failed else "ok") for name in names],[(m[1],m[2]) for m in matches]
        summary="test result: FAILED. 2 passed; 1 failed;" if old else "test result: ok. 3 passed; 0 failed;"
        assert stdout.count(summary)==1
        assert exitcode==(101 if old else 0)
        assert stderr.count("R105_MORPH_SEMANTIC_REQUIRED")==int(old)
        if old:
            assert re.findall(r"thread '([^']+)'[^\n]*panicked at",stderr)==[expected_failed]
            assert "left: 35" in stderr and "right: 0" in stderr
        else: assert "panicked at" not in stderr
        assert not re.search(r"error\[E\d+\]|could not compile",stderr)
    else:
        assert not stderr
        statuses=re.findall(r"^(ok|not ok) (\d+) - (R105[^\n]+)$",stdout,re.M)
        assert statuses==[("not ok" if old and name==expected_failed else "ok",str(i),name) for i,name in enumerate(names,1)]
        for key,val in {"tests":3,"pass":2 if old else 3,"fail":1 if old else 0,"cancelled":0,"skipped":0,"todo":0}.items():
            assert re.findall(rf"^# {key} (\d+)$",stdout,re.M)==[str(val)]
        assert exitcode==int(old) and stdout.count("R105_MORPH_SEMANTIC_REQUIRED")==int(old)
        if old: assert re.search(r"^    35 !== 0$",stdout,re.M)
    return {"phase":phase,"mode":mode,"cases":len(rows),"admitted":sum(r["result"]["accepted"] for r in rows),"oldTargetCases":35,"passed":2 if old else 3,"failed":1 if old else 0,"rawSha256":digest(("\n".join(lines)).encode()),"rawBytes":len(("\n".join(lines)).encode())},lines
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--repo",required=True,type=Path)
    p.add_argument("--phase",choices=("fixtures","old","new"),required=True)
    p.add_argument("--mode",choices=("native","web"))
    p.add_argument("--stdout",type=Path);p.add_argument("--stderr",type=Path);p.add_argument("--exit",type=Path)
    p.add_argument("--receipt",type=Path);p.add_argument("--raw",type=Path)
    a=p.parse_args();cases=fixtures(a.repo)
    if a.phase=="fixtures":
        print(json.dumps({"corpusSha256":CORPUS,"cases":92,"khronosCommit":KHRONOS_COMMIT,"khronosSha256":KHRONOS_SHA,"status":"fixture oracle verified"},sort_keys=True));return
    assert a.mode and a.stdout and a.stderr and a.exit
    b=a.stdout.read_bytes();e=a.stderr.read_bytes();x=a.exit.read_bytes()
    receipt,lines=check_raw(cases,a.phase,a.mode,b.decode(),e.decode(),int(x))
    receipt.update(corpusSha256=CORPUS,stdoutSha256=digest(b),stdoutBytes=len(b),stderrSha256=digest(e),stderrBytes=len(e),exit=int(x))
    if a.receipt:a.receipt.write_text(json.dumps(receipt,sort_keys=True)+"\n")
    if a.raw:a.raw.write_text("\n".join(lines))
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":main()
