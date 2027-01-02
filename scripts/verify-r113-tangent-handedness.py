#!/usr/bin/env python3
"""Pure observer of exact R113 native and Web original test output; no runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
CORPUS = "crates/tria/tests/r113-tangent-handedness.tsv"
NATIVE = "crates/tria/tests/r113_tangent_handedness.rs"
WEB = "packages/tria-web/test/r113-tangent-handedness.test.mjs"
CORPUS_SHA = "c72edc153cec6322e733bfc17b7a09c11b4f3211c46a3f1e2ca552d163db4aac"
NATIVE_SHA = "b31c6d591526835a987112114125cdb0bb8db5df512398b85fe1c60acfad3acc"
SOURCE_SHA = "7fb7b8e4b76eba3ca99dbd326f457f072149a5c9f3cdc2f87de0427ec5d98e5e"
INSTALLED_SHA = "0e5f25a761160de3bd6b380e300ad40848268ae8e455a395f48cf043fb2b9e86"
SPEC = "https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html"
SPEC_VERSION = "2.0.1"
SPEC_COMMIT = "8e798b02d254cea97659a333cfcb20875b62bdd4"
DRACO_SHA = "02b56462fd51ce25d63ac4578a2a343ec98024595453e182accc98485fb76a3a"
GROUPS = ("healthy", "deny", "target")
COUNTS = (16,7,14)
TESTS = ("r113_tangent_handedness_controls","r113_tangent_handedness_prior_denials","r113_tangent_handedness_required")
TITLES = ("R113 retained tangent controls","R113 retained tangent prior denials","R113 retained tangent required")
REPLACE = (
    (b"../src/gpu.ts", b"@tria-rs/web/gpu"),
    (b"../wasm/tria_wasm_gpu_bg.wasm", b"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"),
    (b"../../../crates/tria/tests/r113-tangent-handedness.tsv", b"./r113-tangent-handedness.tsv"),
)
TAG_NATIVE="R113_TANGENT_NATIVE "
TAG_WEB="R113_TANGENT_WEB "
SENTINEL="R113_TANGENT_SIGN_REQUIRED"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fnv(data):
    h=0xcbf29ce484222325
    for b in data:
        h=((h^b)*0x100000001b3)&((1<<64)-1)
    return f"{h:016x}"


def transform(data):
    assert sha(data)==SOURCE_SHA
    for old,new in REPLACE:
        assert data.count(old)==1
        data=data.replace(old,new)
    assert sha(data)==INSTALLED_SHA
    inverse=data
    for old,new in reversed(REPLACE):
        assert inverse.count(new+b'"')==1
        inverse=inverse.replace(new+b'"',old+b'"')
    assert sha(inverse)==SOURCE_SHA
    return data


def f32bits(value):
    return struct.unpack("<I",struct.pack("<f",value))[0]


def unpack_glb(raw):
    assert raw[:4]==b"glTF"
    version,total,jlen=struct.unpack_from("<III",raw,4)
    assert version==2 and total==len(raw) and jlen%4==0 and raw[16:20]==b"JSON"
    d=json.loads(raw[20:20+jlen])
    (blen,)=struct.unpack_from("<I",raw,20+jlen)
    assert blen%4==0 and raw[24+jlen:28+jlen]==b"BIN\0"
    assert 28+jlen+blen==len(raw)
    return d,raw[28+jlen:]


def source_tangent(doc,data):
    p=doc["meshes"][0]["primitives"][0];a=doc["accessors"][p["attributes"]["TANGENT"]]
    fmt={5126:"f",5120:"b",5122:"h"}[a["componentType"]]
    size=struct.calcsize("<"+fmt);w=4*size
    def vectors(view,off,count,stride):
        v=doc["bufferViews"][view];at=v.get("byteOffset",0)+off
        assert at+stride*(count-1)+w<=v.get("byteOffset",0)+v["byteLength"]
        return [struct.unpack_from("<"+fmt*4,data,at+i*stride) for i in range(count)]
    count=a["count"];assert a["type"]=="VEC4" and count==3
    v=doc["bufferViews"][a["bufferView"]]
    result=vectors(a["bufferView"],a.get("byteOffset",0),count,v.get("byteStride",w))
    if "sparse" in a:
        sparse=a["sparse"];ss=sparse["indices"]
        assert ss["componentType"]==5121
        at=doc["bufferViews"][ss["bufferView"]].get("byteOffset",0)+ss.get("byteOffset",0)
        ids=list(data[at:at+sparse["count"]]);assert ids==sorted(set(ids)) and all(i<count for i in ids)
        vv=sparse["values"];overlay=vectors(vv["bufferView"],vv.get("byteOffset",0),len(ids),w)
        for i,x in zip(ids,overlay,strict=True):result[i]=x
    if fmt!="f":
        assert a["normalized"] and "KHR_mesh_quantization" in doc["extensionsRequired"]
        denom=127 if fmt=="b" else 32767
        result=[tuple(max(-1,x/denom) for x in row) for row in result]
    assert all([f32bits(x) for x in row[:3]]==[0x3f800000,0,0] for row in result)
    return ("NORMAL" in p["attributes"],[f32bits(row[3]) for row in result])


def fixtures(root):
    data=(root/CORPUS).read_bytes();assert sha(data)==CORPUS_SHA
    header,*lines=data.decode("ascii").splitlines()
    keys=("case","group","desired","old","export","morph","json","bin","glb")
    assert header=="\t".join(keys)
    rows=[dict(zip(keys,line.split("\t"),strict=True)) for line in lines]
    assert len(rows)==len({r["case"] for r in rows})==37
    assert tuple(sum(r["group"]==group for r in rows) for group in GROUPS)==COUNTS
    assert [r["group"] for r in rows]==[g for g,n in zip(GROUPS,COUNTS,strict=True) for _ in range(n)]
    original=(root/"crates/tria-assets/fixtures/blender_draco_triangle.glb").read_bytes();assert sha(original)==DRACO_SHA
    source_doc,source_bin=unpack_glb(original);source_view=source_doc["bufferViews"][0]
    draco_blob=source_bin[:source_view["byteLength"]]
    for r in rows:
        doc=json.loads(bytes.fromhex(r["json"]));bin=bytes.fromhex(r["bin"]);raw=bytes.fromhex(r["glb"])
        d,b=unpack_glb(raw);uri=doc["buffers"][0].pop("uri")
        assert uri=="tangent.bin" and d==doc and d["buffers"][0]["byteLength"]==len(bin) and b[:len(bin)]==bin and not any(b[len(bin):]) and len(raw)<8192
        assert d["nodes"][0]["name"]==r["case"] and (r["desired"]!=r["old"])==(r["group"]=="target")
        assert (r["morph"]=="morph")==("targets" in d["meshes"][0]["primitives"][0])
        if r["case"].startswith("draco-"):
            assert bin[:len(draco_blob)]==draco_blob
            p=d["meshes"][0]["primitives"][0]
            assert p["extensions"]["KHR_draco_mesh_compression"]["attributes"]=={"POSITION":0,"NORMAL":1}
            assert "TANGENT" in p["attributes"]  # supplemental core attribute, not compressed TANGENT
        if r["group"]!="deny":
            retained,values=source_tangent(d,bin)
            signs=values if retained else []
            old="ok:"+(",".join(f"{x:08x}" for x in signs) if signs else "-")
            exp="ok:"+(",".join(f"{0xbf800000 if x&0x80000000 and x!=0x80000000 else 0x3f800000:08x}" for x in signs) if signs else "-")
            assert old==r["old"] and exp==r["export"]
            invalid=retained and any(x not in (0x3f800000,0xbf800000) for x in values)
            assert invalid==(r["group"]=="target")
            assert r["desired"]==("deny:invalid tangent handedness" if invalid else old)
        else:
            assert r["desired"]==r["export"] and r["desired"].startswith("deny:")
    return rows


def expected_rows(rows,old,web):
    out=[]
    for r in rows:
        wire=bytes.fromhex(r["glb"])
        decision=r["old"] if old else r["desired"]
        exported=decision if decision.startswith("deny:") else r["export"]
        fields=[r["case"],r["group"],str(len(wire)),fnv(wire)]
        fields += [exported] if web else [decision,exported]
        out.append("\t".join(fields))
    return out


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
    for name in TESTS:
        assert len(re.findall(r"(?m)^\s+"+name+r"$",stdout))==int(old and name==TESTS[-1])
    if old:
        assert re.findall(r"(?m)^\s*left: (\d+)\s*$",combined)==["14"]
        assert re.findall(r"(?m)^\s*right: (\d+)\s*$",combined)==["0"]
    assert not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr)
    rows=fixtures(root);literal=[]
    for line in stdout.splitlines():
        if TAG_NATIVE in line:
            prefix,row=line.split(TAG_NATIVE,1)
            assert not prefix or re.fullmatch(r"test [A-Za-z0-9_]+ \.\.\. ",prefix)
            literal.append(row)
    assert literal==expected_rows(rows,old,False)
    return {"tests":3,"passed":2 if old else 3,"failed":int(old),"rows":37,"divergences":14 if old else 0,"retained":23,"markerSha256":sha("\n".join(literal).encode()),"specCommit":SPEC_COMMIT}


def web(root,stdout,stderr,rc,old,route,executed):
    source=(root/WEB).read_bytes();transformed=transform(source)
    assert executed.read_bytes()==(source if route=="source" else transformed)
    assert rc==(1 if old else 0) and stderr==""
    assert re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$",stdout)==[("not ok" if old and i==3 else "ok",str(i),title) for i,title in enumerate(TITLES,1)]
    assert re.findall(r"(?m)^1\.\.(\d+)$",stdout)==["3"]
    for k,v in {"tests":3,"suites":0,"pass":2 if old else 3,"fail":int(old),"cancelled":0,"skipped":0,"todo":0}.items():
        assert re.findall(rf"(?m)^# {k} (\d+)$",stdout)==[str(v)]
    assert stdout.count(SENTINEL)==int(old)
    if old:
        assert re.findall(r"(?m)^  expected: (.+)$",stdout)==["0"]
        assert re.findall(r"(?m)^  actual: (.+)$",stdout)==["14"]
    literal=[]
    for line in stdout.splitlines():
        if TAG_WEB in line:
            assert line.startswith("# "+TAG_WEB)
            literal.append(line[len("# "+TAG_WEB):])
    expected=expected_rows(fixtures(root),old,True)
    sep=chr(92)*2+"t"
    assert literal==[r.replace("\t",sep) for r in expected]
    canonical=[r.replace(sep,"\t") for r in literal];assert canonical==expected
    return {"tests":3,"passed":2 if old else 3,"failed":int(old),"rows":37,"divergences":14 if old else 0,"retained":23,"markerSha256":sha("\n".join(literal).encode()),"canonicalMarkerSha256":sha("\n".join(canonical).encode()),"sourceFixtureSha256":SOURCE_SHA,"executedFixtureSha256":sha(executed.read_bytes()),"literalReplacements":3 if route=="installed" else 0,"route":route,"specCommit":SPEC_COMMIT}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    p.add_argument("--mode",choices=("old","new"),required=True)
    p.add_argument("--route",choices=("native","source","installed"),required=True)
    for name in ("stdout","stderr","exit","executed-fixture"):
        p.add_argument("--"+name,type=Path,required=name!="executed-fixture")
    a=p.parse_args()
    stdout=a.stdout.read_bytes().decode("utf8",errors="strict")
    stderr=a.stderr.read_bytes().decode("utf8",errors="strict")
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
