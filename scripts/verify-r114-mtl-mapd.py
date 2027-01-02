#!/usr/bin/env python3
"""Replay actual R114 standalone dissolve-map old/new raw, no execution."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
CORPUS = "crates/tria/tests/r114-mtl-mapd.tsv"
NATIVE = "crates/tria/tests/r114_mtl_mapd.rs"
WEB = "packages/tria-web/test/r114-mtl-mapd.test.mjs"
CORPUS_SHA = "31fc2448caf6d6d9cf68c67c526ad2977ed862ff7a4f16466c4be8053f4346db"
NATIVE_SHA = "d93baeb2083c390b8fbd5b8ed6bb7a2359baaf96b8b4d2e17edac00456337f6e"
SOURCE_SHA = "182a0d2d7059a7f4d6bb9b6427d2938997aa89605246e0f8a197ecc75bf1e0fa"
INSTALLED_SHA = "f126484060d9b943e9181ffb6b265bea7ebcef94cc65dbe69b803d5243a46bee"
REPLACE = (
    (b"../src/index.ts", b"@tria-rs/web"),
    (b"../src/gpu.ts", b"@tria-rs/web/gpu"),
    (b"../wasm/tria_wasm_bg.wasm", b"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"),
    (b"../wasm/tria_wasm_gpu_bg.wasm", b"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"),
    (b"../../../crates/tria/tests/r114-mtl-mapd.tsv", b"./r114-mtl-mapd.tsv"),
)
REFERENCE = {
    "release": "r188",
    "loader": "https://raw.githubusercontent.com/mrdoob/three.js/r188/examples/jsm/loaders/MTLLoader.js",
    "shader": "https://raw.githubusercontent.com/mrdoob/three.js/r188/src/renderers/shaders/ShaderChunk/alphamap_fragment.glsl.js",
    "scope": "source semantics only: standalone map_d selects alphaMap and green coverage; no reference runtime or physical renderer parity",
}
SOURCE = bytes([12,0,231,255,13,64,145,191,245,128,0,127,0,255,8,0])
MASK = bytes(v for g in SOURCE[1::4] for v in (255,255,255,g))
TESTS = ("r114_mapd_controls", "r114_mapd_prior_denials", "r114_mapd_required")
TITLES = (
    "R114 standalone opacity base entry remains model-free",
    "R114 standalone opacity retained map controls",
    "R114 standalone opacity prior denials",
    "R114 standalone opacity required",
)
SENTINEL = "R114_MAPD_REQUIRED"
LIB, IMG = "opacity.mtl", "./mask image.png"
SUCCESS = {"none","base","emissive","normal","mask"}
ERROR = {"missing","encoding","syntax","encoded","decoded"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique_json(text):
    def object_(pairs):
        result = {}
        for k, v in pairs:
            assert k not in result
            result[k] = v
        return result
    return json.loads(text, object_pairs_hook=object_)


def transform(data):
    assert sha(data) == SOURCE_SHA
    for old, new in REPLACE:
        assert data.count(old + b'"') == 1
        data = data.replace(old + b'"', new + b'"')
    assert sha(data) == INSTALLED_SHA
    inverse = data
    for old, new in reversed(REPLACE):
        assert inverse.count(new + b'"') == 1
        inverse = inverse.replace(new + b'"', old + b'"')
    assert sha(inverse) == SOURCE_SHA
    return data


def png_rgba(raw):
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    at = 8
    stream = bytearray()
    ihdr = end = False
    while at < len(raw):
        length = struct.unpack_from(">I", raw, at)[0]
        typ = raw[at+4:at+8]
        data = raw[at+8:at+8+length]
        assert len(data) == length
        crc = struct.unpack_from(">I",raw,at+8+length)[0]
        assert zlib.crc32(typ + data) & 0xffffffff == crc
        at += 12 + length
        if typ == b"IHDR":
            assert not ihdr and struct.unpack(">IIBBBBB",data)==(2,2,8,6,0,0,0)
            ihdr = True
        elif typ == b"IDAT":
            assert ihdr and not end
            stream += data
        elif typ == b"IEND":
            assert ihdr and not end and not data and at == len(raw)
            end = True
        else:
            assert False, typ
    assert end
    data = zlib.decompress(stream)
    assert len(data) == 18
    previous = [0]*8
    result = []
    for y in range(2):
        filt, *row = data[y*9:y*9+9]
        assert 0 <= filt <= 4
        decoded = []
        for x, value in enumerate(row):
            a, b = decoded[x-4] if x >= 4 else 0, previous[x]
            c = previous[x-4] if x >= 4 else 0
            p = a+b-c
            pa,pb,pc = abs(p-a),abs(p-b),abs(p-c)
            predictor = (0,a,b,(a+b)//2,a if pa<=pb and pa<=pc else b if pb<=pc else c)[filt]
            decoded.append((value+predictor)&255)
        result.extend(decoded)
        previous=decoded
    return bytes(result)


def fixtures(root):
    raw=(root/CORPUS).read_bytes(); assert sha(raw)==CORPUS_SHA
    header, *lines=raw.decode("ascii").splitlines()
    keys=tuple(header.split("\t"))
    assert keys==("case","group","old","new","opacity","uv","budget","web","mtl","image")
    rows=[dict(zip(keys,line.split("\t"),strict=True)) for line in lines]
    assert len(rows)==len({r["case"] for r in rows})==23
    assert [r["group"] for r in rows]==["healthy"]*6+["deny"]*5+["target"]*12
    assert sum(r["web"]=="1" for r in rows)==17
    for r in rows:
        assert (r["old"]!=r["new"])==(r["group"]=="target")
        assert r["old"] in SUCCESS|ERROR and r["new"] in SUCCESS|ERROR
        mtl=bytes.fromhex(r["mtl"]).decode("ascii")
        assert mtl.startswith("newmtl Ink\nKd 1 1 1\nKe .25 .125 .0625\nPm 0\nPr 1\n")
        assert float(r["opacity"]) in (0.5,0.75,1.0)
        uv=list(map(float,r["uv"].split(",")));assert uv in ([1,1,0,0],[2,0.5,0.25,-0.125])
        if r["image"]!="-":
            wire=bytes.fromhex(r["image"])
            if r["new"]=="encoding":assert wire==b"not-an-image"
            else:assert png_rgba(wire)==SOURCE
        if r["new"]=="mask":assert r["old"]=="none" and "map_d " in mtl and "map_Kd " not in mtl
        if r["new"] in ("encoded","decoded"):assert r["web"]=="0"
    assert len({SOURCE[i+1] for i in range(0,16,4)})==4
    assert all(SOURCE[i+3]==255-SOURCE[i+1] for i in range(0,16,4))
    return rows


def check_glb(raw, row, kind):
    assert raw[:4]==b"glTF"
    version,total,jlen=struct.unpack_from("<III",raw,4)
    assert version==2 and total==len(raw) and jlen%4==0 and raw[16:20]==b"JSON"
    doc=unique_json(raw[20:20+jlen]); blen=struct.unpack_from("<I",raw,20+jlen)[0]
    assert blen%4==0 and raw[24+jlen:28+jlen]==b"BIN\0" and 28+jlen+blen==len(raw)
    nodes=[n for n in doc["nodes"] if n.get("name")=="MaskQuad"]
    assert len(nodes)==1
    primitive=doc["meshes"][nodes[0]["mesh"]]["primitives"][0]
    assert primitive.get("mode",4)==4
    m=doc["materials"][primitive["material"]]
    p=m["pbrMetallicRoughness"]
    opacity=float(row["opacity"])
    assert p["baseColorFactor"]==[1,1,1,opacity] and p["metallicFactor"]==0 and p["roughnessFactor"]==1
    assert m.get("alphaMode","OPAQUE")==("BLEND" if kind=="mask" or opacity<1 else "OPAQUE")
    assert "alphaCutoff" not in m
    assert m["emissiveFactor"]==[0.25,0.125,0.0625]
    assert "metallicRoughnessTexture" not in p and "occlusionTexture" not in m
    slots=[p.get("baseColorTexture"),m.get("emissiveTexture"),m.get("normalTexture")]
    expected={"none":None,"base":0,"mask":0,"emissive":1,"normal":2}[kind]
    assert [i for i,s in enumerate(slots) if s is not None]==([] if expected is None else [expected])
    if expected is None:
        return
    slot=slots[expected]
    uv=list(map(float,row["uv"].split(",")))
    transform=slot.get("extensions",{}).get("KHR_texture_transform")
    assert transform==({"offset":uv[2:],"scale":uv[:2],"rotation":0} if uv!=[1,1,0,0] else None)
    assert slot.get("texCoord",0)==0
    t=doc["textures"][slot["index"]]
    sampler=doc["samplers"][t["sampler"]]
    assert sampler=={"magFilter":9729,"minFilter":9987,"wrapS":10497,"wrapT":10497}
    im=doc["images"][t["source"]];assert im["mimeType"]=="image/png"
    v=doc["bufferViews"][im["bufferView"]];off=v.get("byteOffset",0);length=v["byteLength"]
    assert 0<=off<off+length<=blen
    image=raw[28+jlen+off:28+jlen+off+length]
    assert png_rgba(image)==(MASK if kind=="mask" else SOURCE)


def check_rows(records, rows, old, web):
    if web:
        rows=[r for r in rows if r["web"]=="1"]
        before=records.pop(0)
        assert before=={"case":"base-entry","group":"healthy","observed":"base-entry","owned":True,"rgba":MASK.hex()}
        cap=records.pop(9)
        assert cap=={"case":"sidecar-count","group":"deny","observed":"count","typed":True,"atomic":True,"recovered":True}
    assert len(records)==len(rows)
    for record,r in zip(records,rows,strict=True):
        kind=r["old"] if old else r["new"]
        assert (record["case"],record["group"],record["observed"])==(r["case"],r["group"],kind)
        if kind in ERROR:
            want={"case":r["case"],"group":r["group"],"observed":kind,"typed":True}
            if web:want.update(atomic=True,recovered=True)
            else:want["calls"]=[LIB] if kind=="syntax" else [LIB,IMG]
            assert record==want
            continue
        assert kind in SUCCESS
        keys={"case","group","observed","owned","frame","reference","glb"}
        if not web:
            keys.add("calls");assert record["calls"]==([LIB] if kind=="none" else [LIB,IMG])
        assert set(record)==keys and record["owned"] is True
        frame=bytes.fromhex(record["frame"]);ref=bytes.fromhex(record["reference"])
        assert len(frame)==24*20*4 and frame==ref and any(frame[3::4])
        if kind=="mask":assert any(0<a<255 for a in frame[3::4])
        check_glb(bytes.fromhex(record["glb"]),r,kind)
    return sum(r["group"]=="target" for r in rows)


def raw_records(stdout,tag,native):
    literal=[]
    for line in stdout.splitlines():
        if tag in line:
            pre,row=line.split(tag,1)
            if native:assert not pre or re.fullmatch(r"test [A-Za-z0-9_]+ \.\.\. ",pre)
            else:assert pre=="# "
            literal.append(row)
    return literal,[unique_json(r) for r in literal]


def native(root,stdout,stderr,rc,old):
    assert sha((root/NATIVE).read_bytes())==NATIVE_SHA
    assert rc==(101 if old else 0)
    combined=stdout+"\n"+stderr
    assert re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ",stdout)==list(TESTS)
    summaries=re.findall(r"(?m)^test result: (.*)$",stdout)
    summary=f"{'FAILED' if old else 'ok'}. {2 if old else 3} passed; {1 if old else 0} failed; 0 ignored; 0 measured; 0 filtered out;"
    assert len(summaries)==1 and summaries[0].startswith(summary)
    assert re.findall(r"(?m)^thread '([^']+)'(?: \(\d+\))? panicked at ",combined)==([TESTS[-1]] if old else [])
    assert combined.count(SENTINEL)==int(old)
    for name in TESTS:assert len(re.findall(r"(?m)^\s+"+name+r"$",stdout))==int(old and name==TESTS[-1])
    if old:
        assert re.findall(r"(?m)^\s*left: (\d+)\s*$",combined)==["12"]
        assert re.findall(r"(?m)^\s*right: (\d+)\s*$",combined)==["0"]
    assert not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr)
    literal,records=raw_records(stdout,"R114_MAPD_NATIVE ",True)
    assert check_rows(records,fixtures(root),old,False)==12
    return {"tests":3,"passed":2 if old else 3,"failed":int(old),"rows":23,"divergences":12 if old else 0,"retained":11,
            "markerSha256":sha("\n".join(literal).encode()),"reference":REFERENCE}


def web(root,stdout,stderr,rc,old,route,executed):
    source=(root/WEB).read_bytes();transformed=transform(source)
    assert executed.read_bytes()==(source if route=="source" else transformed)
    assert rc==(1 if old else 0) and stderr==""
    assert re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$",stdout)==[("not ok" if old and i==4 else "ok",str(i),title) for i,title in enumerate(TITLES,1)]
    assert re.findall(r"(?m)^1\.\.(\d+)$",stdout)==["4"]
    for k,v in {"tests":4,"suites":0,"pass":3 if old else 4,"fail":int(old),"cancelled":0,"skipped":0,"todo":0}.items():
        assert re.findall(rf"(?m)^# {k} (\d+)$",stdout)==[str(v)]
    assert stdout.count(SENTINEL)==int(old)
    if old:
        assert re.findall(r"(?m)^  expected: (.+)$",stdout)==["0"]
        assert re.findall(r"(?m)^  actual: (.+)$",stdout)==["8"]
    literal,records=raw_records(stdout,"R114_MAPD_WEB ",False)
    assert len(literal)==19 and check_rows(records,fixtures(root),old,True)==8
    return {"tests":4,"passed":3 if old else 4,"failed":int(old),"rows":19,"divergences":8 if old else 0,"retained":11,
            "markerSha256":sha("\n".join(literal).encode()),"canonicalMarkerSha256":sha("\n".join(literal).encode()),
            "sourceFixtureSha256":SOURCE_SHA,"executedFixtureSha256":sha(executed.read_bytes()),"literalReplacements":5 if route=="installed" else 0,"route":route,"reference":REFERENCE}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    p.add_argument("--mode",choices=("old","new"),required=True)
    p.add_argument("--route",choices=("native","source","installed"),required=True)
    for name in ("stdout","stderr","exit","executed-fixture"):
        p.add_argument("--"+name,type=Path,required=name!="executed-fixture")
    a=p.parse_args()
    stdout=a.stdout.read_bytes().decode("utf8",errors="strict");stderr=a.stderr.read_bytes().decode("utf8",errors="strict")
    code=a.exit.read_text(encoding="ascii");assert re.fullmatch(r"(?:0|1|101)\n",code)
    if a.route=="native":
        assert a.executed_fixture is None
        out=native(a.root,stdout,stderr,int(code),a.mode=="old")
    else:
        assert a.executed_fixture is not None
        out=web(a.root,stdout,stderr,int(code),a.mode=="old",a.route,a.executed_fixture)
    print(json.dumps(out,sort_keys=True))


if __name__=="__main__":
    main()
