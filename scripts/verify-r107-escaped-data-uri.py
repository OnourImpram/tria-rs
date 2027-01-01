#!/usr/bin/env python3
"""Independent literal R107 strict glTF percent-escape witnesses; no product replay."""
import argparse,base64,binascii,csv,hashlib,json,math,re,struct,zlib
from collections import Counter
from pathlib import Path
from urllib.parse import unquote_to_bytes

CORPUS_SHA="f08695458233986bacffdac4d2ebb2f0e073f181c304209258b89cea72e99d29"
SOURCE_SHA="41b5d626a3a6e82f2c01c92ecc9a3024e4dfc7255504b4bebe851f66e5842654"
INSTALLED_SHA="4cae5a81b3ecf261e690d6a308d9d64b0cd008a1f072a8004592ff6b38d434da"
NATIVE_SHA="f27814b7b932eb8f570778d934e59cbf5b5a24ac1e3348cf9ecd9c9b9e5177a9"
REFERENCE_SHA="16241ef2e5c66fc9ce966a963ee8b5186d522c7dfeeef7d148c0aca09c91af05"
OLD_WEB_SHA="1727252f882ba39f6bbeba29c9f81853f66c333523ea8ece8dbbbcf6d37d5b83"
BUFFER=bytes.fromhex("0000000000000000000000000000803f0000000000000000000000000000803f00000000fbffff2b")
PNG=bytes.fromhex("89504e470d0a1a0a0000000d4948445200000002000000010806000000f4227f8a0000001149444154789c63e01291fbfffbbf3603000dd30361e0eed0200000000049454e44ae426082")
PIXELS=bytes.fromhex("0a141efffbff2b00")
POS=[0,0,0,1,0,0,0,1,0]
EB="./shape%20one.bin"
EP="./color%2Braw.png"
NATIVE_NAMES=("r107_data_uri_controls","r107_data_uri_invalid","r107_data_uri_valid")
WEB_NAMES=("R107 escaped data URI base entry remains model-free",
           "R107 escaped data URI retained ordinary and typed controls",
           "R107 escaped data URI legal mixed-case percent body and owned resources",
           "R107 escaped data URI malformed single-pass body is typed and atomic")
REPLACE=(
    (b"../src/index.ts",b"@tria-rs/web"),
    (b"../src/gpu.ts",b"@tria-rs/web/gpu"),
    (b"../wasm/tria_wasm_bg.wasm",b"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"),
    (b"../wasm/tria_wasm_gpu_bg.wasm",b"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"),
    (b"../../../crates/tria/tests/r107-escaped-data-uri.tsv",b"./r107-escaped-data-uri.tsv"),
)
sha=lambda b:hashlib.sha256(b).hexdigest()

def unique_json(s):
    def pairs(v):
        d={}
        for k,x in v:
            assert k not in d
            d[k]=x
        return d
    return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))

def convert(data,transforms):
    for a,b in transforms:
        assert data.count(a)==1 and b not in data
        data=data.replace(a,b,1)
    return data

def installed(data):
    assert sha(data)==SOURCE_SHA
    out=convert(data,REPLACE)
    assert sha(out)==INSTALLED_SHA and convert(out,[(b,a) for a,b in reversed(REPLACE)])==data
    return out

def decoded(uri,cap,desired):
    head,sep,payload=uri.partition(",")
    if not sep:raise ValueError("I:data URI")
    if not head.endswith(";base64"):raise ValueError("U:non-base64 data URI")
    if desired:
        if re.search(r"%(?![0-9a-fA-F]{2})",payload):raise ValueError("I:data URI escape")
        data=unquote_to_bytes(payload)
    else:data=payload.encode()
    if len(data)%4:raise ValueError("I:base64 length")
    size=len(data)//4*3-int(data.endswith(b"="))-int(data.endswith(b"=="))
    if size>cap:raise ValueError("L:decoded resource bytes")
    try:
        out=base64.b64decode(data,validate=True)
        if base64.b64encode(out)!=data:raise ValueError
    except (binascii.Error,ValueError):raise ValueError("I:data URI base64") from None
    assert len(out)==size
    return out,cap-size

def oracle(c,desired):
    cap=int(c["cap"]);n=int(c["declared"])
    try:
        if c["buffer_uri"]==EB:
            assert cap>=n and n==40
            data=BUFFER;cap-=n
        else:
            data,cap=decoded(c["buffer_uri"],cap,desired)
            if len(data)<n:raise ValueError("I:short data URI buffer")
        assert data==BUFFER
        im=c["image_uri"]
        if im==EP:
            assert cap>=len(PNG)
            image=PNG
        elif im=="-":image=None
        else:image,_=decoded(im,cap,desired)
        assert image is None or image==PNG
        return "OK"
    except ValueError as e:return str(e)

def png_rgba(b):
    assert b[:8]==b"\x89PNG\r\n\x1a\n"
    p=8;idata=[];head=None
    while p<len(b):
        n=struct.unpack_from(">I",b,p)[0];tag=b[p+4:p+8];v=b[p+8:p+8+n];assert zlib.crc32(tag+v)==struct.unpack_from(">I",b,p+8+n)[0];p+=12+n
        if tag==b"IHDR":head=struct.unpack(">IIBBBBB",v)
        if tag==b"IDAT":idata.append(v)
        if tag==b"IEND":break
    assert p==len(b) and head
    w,h,depth,color,cm,fm,im=head
    assert depth==8 and color in (2,6) and cm==fm==im==0
    channels=3 if color==2 else 4;size=w*channels;data=zlib.decompress(b"".join(idata));assert len(data)==h*(size+1)
    prev=[0]*size;out=[]
    def paeth(a,b,c):
        p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
        return a if pa<=pb and pa<=pc else b if pb<=pc else c
    for y in range(h):
        f=data[y*(size+1)];row=list(data[y*(size+1)+1:(y+1)*(size+1)]);assert f<=4
        for i in range(size):
            a=row[i-channels] if i>=channels else 0;b=prev[i];c=prev[i-channels] if i>=channels else 0
            row[i]=(row[i]+(0,a,b,(a+b)//2,paeth(a,b,c))[f])&255
        for i in range(0,size,channels):out.extend(row[i:i+channels]+([255] if channels==3 else []))
        prev=row
    return w,h,bytes(out)

def fixtures(repo):
    data=(repo/"crates/tria/tests/r107-escaped-data-uri.tsv").read_bytes();assert sha(data)==CORPUS_SHA
    rows=list(csv.DictReader(data.decode().splitlines(),delimiter="\t"))
    assert len(rows)==len({c["case"] for c in rows})==55
    assert Counter(c["group"] for c in rows)=={"healthy":8,"retained":13,"target-legal":18,"target-denial":16}
    assert Counter(c["group"] for c in rows if c["web"]=="1")=={"healthy":7,"retained":10,"target-legal":15,"target-denial":14}
    assert len(BUFFER)==40 and sha(BUFFER)=="93d1ab7039b12b2bda2b4b8f39baa924a7632eae618edd1a576830b042b95314"
    assert len(PNG)==74 and sha(PNG)=="a34c00f333504ed3dae2ce2bf8b7621361fa66ff980c8c146196bff06ef6b2ba"
    assert list(struct.unpack("<9f",BUFFER[:36]))==POS and png_rgba(PNG)==(2,1,PIXELS)
    for c in rows:
        doc=unique_json(c["doc"])
        assert doc["buffers"]==[{"uri":c["buffer_uri"],"byteLength":int(c["declared"])}]
        assert doc["bufferViews"]==[{"buffer":0,"byteLength":36,"target":34962}]
        assert doc["accessors"]==[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0]}]
        assert doc["nodes"]==[{"mesh":0,"name":"R107"}]
        if c["image"]=="1":assert doc["images"]==[{"uri":c["image_uri"]}] and doc["textures"]==[{"source":0}]
        else:assert "images" not in doc and c["image_uri"]=="-"
        assert c["deps"]==("|".join(v for v in (c["buffer_uri"],c["image_uri"]) if v in (EB,EP)) or "-")
        a,b=oracle(c,False),oracle(c,True)
        assert (a,b)==(c["old_error"],c["new_error"]),c["case"]
        assert c["group"]==(("healthy" if b=="OK" else "retained") if a==b else ("target-legal" if b=="OK" else "target-denial"))
    return rows

def glb_pixels(data,image):
    assert data[:4]==b"glTF" and struct.unpack_from("<II",data,4)==(2,len(data))
    n,t=struct.unpack_from("<I4s",data,12);assert t==b"JSON"
    doc=unique_json(data[20:20+n])
    m,t=struct.unpack_from("<I4s",data,20+n);assert t==b"BIN\0" and len(data)==28+n+m
    buff=data[28+n:]
    assert len(doc["meshes"])==1 and len(doc["meshes"][0]["primitives"])==1
    prim=doc["meshes"][0]["primitives"][0]
    def values(idx,fmt,components):
        a=doc["accessors"][idx];v=doc["bufferViews"][a["bufferView"]];width=struct.calcsize(fmt)*components
        start=v.get("byteOffset",0)+a.get("byteOffset",0)
        return [x for j in range(a["count"]) for x in struct.unpack_from("<"+fmt*components,buff,start+j*v.get("byteStride",width))]
    pos=doc["accessors"][prim["attributes"]["POSITION"]]
    assert pos["componentType"]==5126 and pos["count"]==3 and pos["type"]=="VEC3"
    assert values(prim["attributes"]["POSITION"],"f",3)==POS
    index=doc["accessors"][prim["indices"]];assert index["count"]==3 and index["type"]=="SCALAR"
    assert values(prim["indices"],{5121:"B",5123:"H",5125:"I"}[index["componentType"]],1)==[0,1,2]
    if image:
        tex=doc["materials"][prim["material"]]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        img=doc["images"][doc["textures"][tex]["source"]];assert img["mimeType"]=="image/png"
        v=doc["bufferViews"][img["bufferView"]];assert v["buffer"]==0
        off=v.get("byteOffset",0);assert png_rgba(buff[off:off+v["byteLength"]])==(2,1,PIXELS)
    else:assert not doc.get("images")

def ashex(v):
    b=bytes.fromhex(v);assert b.hex()==v
    return b

def native_rows(stdout,tag):
    out=[]
    for line in stdout.splitlines():
        if tag+" " not in line:continue
        a,b=line.split(tag+" ",1)
        assert not a or re.fullmatch(r"test [A-Za-z0-9_:]+ \.\.\. ",a)
        row={}
        for pair in b.split(" "):
            k,v=pair.split("=",1);assert k not in row;row[k]=v
        out.append(row)
    return out

def keyed(rows):
    d={r["case"]:r for r in rows};assert len(d)==len(rows)
    return d

def native(cs,stdout,stderr,rc,phase):
    old=phase=="old";assert rc==(101 if old else 0)
    assert set(re.findall(r"(?m)^test (r107_data_uri_[a-z]+) \.\.\. ",stdout))==set(NATIVE_NAMES)
    fail=set(NATIVE_NAMES[1:]) if old else set()
    assert stdout.count(f"test result: {'FAILED' if old else 'ok'}. {3-len(fail)} passed; {len(fail)} failed; 0 ignored;")==1
    for name in NATIVE_NAMES:
        assert len(re.findall(r"(?m)^[ \t]+"+name+r"$",stdout))==int(name in fail)
    combined=stdout+"\n"+stderr
    for name in ("valid","denial"):
        assert combined.count("R107_DATA_URI_REQUIRED "+name)==int(old)
    assert len(re.findall(r"(?m)^thread .* panicked at ",combined))==len(fail)
    assert not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr)
    rows=keyed(native_rows(stdout,"R107_DATA_URI_NATIVE"))
    assert len(rows)==55 and set(rows)=={c["case"] for c in cs}
    accepted={}
    for c in cs:
        r=rows[c["case"]];target=c["group"].startswith("target-");error=c["old_error"] if old and target else c["new_error"]
        common={"case":c["case"],"group":c["group"],"old":str(old and target).lower(),
                "wire":c["doc"].encode().hex(),"deps":c["deps"],"calls":c["deps"],"owned":"true"}
        assert all(r[k]==v for k,v in common.items())
        if error!="OK":
            assert r=={**common,"error":error.encode().hex(),"rgba":"-","glb":"-","frame":"-","depth":"-"}
        else:
            assert set(r)==set(common)|{"error","rgba","glb","frame","depth","reference_exact","roundtrip_exact"}
            assert r["error"]=="-" and r["reference_exact"]==r["roundtrip_exact"]=="true"
            assert r["rgba"]==(PIXELS.hex() if c["image"]=="1" else "-")
            glb=ashex(r["glb"]);frame=ashex(r["frame"]);depth=ashex(r["depth"])
            glb_pixels(glb,c["image"]=="1")
            assert len(frame)==len(depth)==32*24*4
            assert any(v for i,v in enumerate(frame) if i%4!=3) and all(math.isfinite(x[0]) for x in struct.iter_unpack("<f",depth))
            data=(r["rgba"],glb,frame,depth)
            if c["image"] in accepted:assert accepted[c["image"]]==data
            else:accepted[c["image"]]=data
    terminal=native_rows(stdout,"R107_DATA_URI_TERMINAL")
    assert len(terminal)==2 and {r["group"]:r for r in terminal}=={g:{"group":g,"total":str(n),"missing":str(n if old else 0)} for g,n in (("valid",18),("denial",16))}
    literal=[l for l in stdout.splitlines() if l.startswith("R107_DATA_URI_") or re.search(r"test [A-Za-z0-9_:]+ \.\.\. R107_DATA_URI_",l)]
    assert len(literal)==57
    return {"status":"PASS","phase":phase,"tests":3,"passed":1 if old else 3,"requiredRed":2 if old else 0,
            "markerRows":57,"nativeRows":55,"oldValues":34 if old else 0,"markerSha256":sha("\n".join(literal).encode()),"rows":rows,"terminalRows":terminal}

def display(s):
    return {"I":"invalid asset","U":"unsupported asset feature","L":"asset limit exceeded"}[s[0]]+": "+s[2:]

def ids(v,image):
    assert set(v)=={"root","node","geometry","material","texture"}
    assert all(type(v[k]) is int and v[k]>=0 for k in ("root","node","geometry","material"))
    if image:assert type(v["texture"]) is int and v["texture"]>=0
    else:assert v["texture"] is None

def web(cs,stdout,stderr,rc,phase):
    old=phase=="old";assert rc==(1 if old else 0) and stderr==""
    lines=stdout.splitlines();assert lines.count("TAP version 13")==lines.count("1..4")==1
    assert [l.removeprefix("# Subtest: ") for l in lines if l.startswith("# Subtest: ")]==list(WEB_NAMES)
    outcomes=[(i,l) for i,l in enumerate(lines) if re.match(r"^(ok|not ok) [1-9][0-9]* - ",l)]
    assert [l for _,l in outcomes]==[f"{'not ok' if old and i>=3 else 'ok'} {i} - {n}" for i,n in enumerate(WEB_NAMES,1)]
    for j,(i,l) in enumerate(outcomes):
        block=lines[i:outcomes[j+1][0] if j+1<len(outcomes) else len(lines)]
        if old and j>=2:
            sentinel="valid" if j==2 else "denial"
            assert sum("R107_DATA_URI_WEB_REQUIRED "+sentinel in x for x in block)==1
            assert "  failureType: 'testCodeFailure'" in block and "  code: 'ERR_ASSERTION'" in block and "  name: 'AssertionError'" in block
        else:assert not any("failureType:" in x for x in block)
    assert [l for l in lines if l.startswith(("# tests ","# suites ","# pass ","# fail ","# cancelled ","# skipped ","# todo "))]==[
        "# tests 4","# suites 0",f"# pass {2 if old else 4}",f"# fail {2 if old else 0}","# cancelled 0","# skipped 0","# todo 0"]
    raw=[l.removeprefix("# R107_DATA_URI_WEB ") for l in lines if l.startswith("# R107_DATA_URI_WEB ")]
    assert len(raw)==sum("R107_DATA_URI_WEB " in l for l in lines)==47
    rows=keyed([unique_json(l) for l in raw]);want={c["case"]:c for c in cs if c["web"]=="1"}
    assert set(rows)==set(want)|{"base"}
    assert rows["base"]=={"case":"base","group":"base","old":False,"modelFree":True,"owned":True,"rgba":PIXELS.hex()}
    positive_ref={};negative_ref=None
    for name,c in want.items():
        target=c["group"].startswith("target-");historical=old and target;error=c["old_error"] if historical else c["new_error"];r=rows[name]
        common={"case":name,"group":c["group"],"old":historical,"wire":c["doc"].encode().hex(),"deps":c["deps"],"owned":True}
        assert all(r[k]==v for k,v in common.items()) and r["old"] is historical
        if error=="OK":
            assert set(r)==set(common)|{"ids","frameSha256","glbSha256","glbBytes","rgba","referenceExact","roundtripExact"}
            assert r["referenceExact"] is r["roundtripExact"] is True
            assert r["rgba"]==(PIXELS.hex() if c["image"]=="1" else "-");ids(r["ids"],c["image"]=="1")
            assert type(r["glbBytes"]) is int and r["glbBytes"]>100
            assert all(re.fullmatch(r"[0-9a-f]{64}",r[k]) for k in ("frameSha256","glbSha256"))
            rest={k:v for k,v in r.items() if k not in common}
            if c["image"] in positive_ref:assert rest==positive_ref[c["image"]]
            else:positive_ref[c["image"]]=rest
        else:
            assert set(r)==set(common)|{"error","before","after","next","atomic","recovered"}
            assert r["error"]==display(error) and r["before"]==r["after"] and re.fullmatch(r"[0-9a-f]{64}",r["before"])
            assert r["atomic"] is r["recovered"] is True;ids(r["next"],True)
            rest=(r["before"],r["next"])
            if negative_ref is None:negative_ref=rest
            else:assert negative_ref==rest
    digest=sha("\n".join(raw).encode())
    if old:assert digest==OLD_WEB_SHA
    assert sum("R107_DATA_URI_WEB_REQUIRED " in l for l in lines)==(2 if old else 0)
    return {"status":"PASS","phase":phase,"tests":4,"passed":2 if old else 4,"requiredRed":2 if old else 0,
            "markerRows":47,"webRows":46,"oldValues":29 if old else 0,"markerSha256":digest,"rows":rows,"rawMarkerRows":raw}

def official(cs,stdout,stderr,rc):
    assert rc==0 and stderr==""
    raw=[l.removeprefix("R107_DATA_URI_OFFICIAL ") for l in stdout.splitlines() if l.startswith("R107_DATA_URI_OFFICIAL ")]
    assert len(raw)==len(stdout.splitlines())==18
    actual=keyed([unique_json(l) for l in raw]);want={c["case"]:c for c in cs if c["web"]=="1" and c["deps"]=="-" and c["new_error"]=="OK"}
    assert set(actual)==set(want)
    for name,c in want.items():
        assert actual[name]=={"case":name,"revision":188,"wire":c["doc"].encode().hex(),
            "buffer":{"bytes":len(BUFFER),"sha256":sha(BUFFER)},
            "imageBody":{"bytes":len(PNG),"sha256":sha(PNG)} if c["image"]=="1" else None,
            "positions":POS,"officialBufferGeometry":True,"officialFileLoaderBody":True}
    return {"status":"PASS","rows":actual,"officialRows":18,"markerSha256":sha("\n".join(raw).encode()),"imageDecodeOrRendererParity":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True,type=Path);p.add_argument("--scope",required=True,choices=["native","web","official"])
    p.add_argument("--phase",required=True,choices=["old","green"])
    for name in ("stdout","stderr","exit"):p.add_argument("--"+name,required=True,type=Path)
    a=p.parse_args();cs=fixtures(a.repo);stdout=a.stdout.read_bytes();stderr=a.stderr.read_bytes();rc=int(a.exit.read_text())
    args=(cs,stdout.decode(),stderr.decode(),rc)
    r=official(*args) if a.scope=="official" else (native if a.scope=="native" else web)(*args,a.phase)
    r.update(exit=rc,stdoutBytes=len(stdout),stdoutSHA256=sha(stdout),stderrBytes=len(stderr),stderrSHA256=sha(stderr))
    print(json.dumps(r,sort_keys=True,separators=(",",":")))
