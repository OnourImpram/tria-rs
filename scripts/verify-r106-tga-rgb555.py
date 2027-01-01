#!/usr/bin/env python3
"""Independently validate literal R106 RGB555 test witnesses, no renderer execution."""
import argparse,csv,hashlib,json,re,struct,math,zlib
from collections import Counter
from pathlib import Path
H="53abe913bb805cc28ff319dd20e0218b3844055135781846baca2c831d18c037"
W="0c59c9f2df5a99d65ff56788afc612607043a045d07e6ee12dcf944142b05d8f"
NAMES_NATIVE=("r106_rgb555_legacy_and_unselected_controls","r106_rgb555_valid_lattice_and_origins","r106_rgb555_typed_boundaries","r106_rgb555_owned_mtl_stage_glb")
NAMES_WEB=("R106 opaque RGB555 base entry remains model-free","R106 opaque RGB555 retained legacy and unselected sidecar controls","R106 opaque RGB555 actual legal sidecar colors, origins and ownership","R106 opaque RGB555 malformed sidecars are typed and atomic")
UNKNOWN="U:unrecognized image encoding (expected PNG, JPEG, WebP or TGA)"
sha=lambda b:hashlib.sha256(b).hexdigest()
def unique_json(line):
    def pairs(a):
        out={}
        for k,v in a:
            assert k not in out;k0=k;out[k0]=v
        return out
    return json.loads(line,object_pairs_hook=pairs)
def binary(s):
    b=bytes.fromhex(s);assert b.hex()==s;return b
def texthex(s):return s.encode().hex()
def positive_oracle(c):
    b=binary(c["wire"]);w,h=int(c["w"]),int(c["h"]);assert struct.unpack_from("<HH",b,12)==(w,h)
    assert b[1]==0 and b[3:8]==bytes(5) and b[16]==16 and b[17]&0xcf==0
    q=b[18+b[0]:]
    if q.endswith(b"TRUEVISION-XFILE.\0"):
        assert q[-26:-18]==bytes(8);q=q[:-26]
    words=[]
    if b[2]==2:
        assert len(q)==2*w*h;words=[n for n, in struct.iter_unpack("<H",q)]
    else:
        assert b[2]==10;p=0
        while len(words)<w*h:
            packet=q[p];p+=1;n=(packet&127)+1
            assert n<=w*h-len(words)
            if packet&128:
                assert n<=w-len(words)%w
                words.extend([struct.unpack_from("<H",q,p)[0]]*n);p+=2
            else:
                words.extend(k for k, in struct.iter_unpack("<H",q[p:p+2*n]));p+=2*n
        assert p==len(q)
    assert len(words)==w*h
    ordered=[None]*(w*h)
    for i,x in enumerate(words):
        y,col=divmod(i,w);dst_y=y if b[17]&32 else h-y-1;dst_x=w-col-1 if b[17]&16 else col
        ordered[dst_y*w+dst_x]=x
    tr=[];three=[]
    for x in ordered:
        for k in (10,5,0):
            v=(x>>k)&31
            tr.append(round(v*255/31));three.append(v*8)
        tr.append(255);three.append(0 if x>>15 else 255)
    assert bytes(tr).hex()==c["rgba"] and bytes(three).hex()==c["three"]
    return ordered
def fixtures(repo):
    b=(repo/"crates/tria/tests/r106-tga-rgb555.tsv").read_bytes();assert sha(b)==H
    rows=list(csv.DictReader(b.decode().splitlines(),delimiter="\t"));assert len(rows)==47
    assert len({c["case"] for c in rows})==47
    assert Counter(c["group"] for c in rows)=={"target-legal":15,"target-denial":16,"legacy":5,"retained-denial":11}
    assert Counter(c["group"] for c in rows if c["web"]=="1")=={"target-legal":15,"target-denial":13,"legacy":5,"retained-denial":10}
    assert {c["case"] for c in rows if c["model"]=="1"}=={"raw-ul","rle-footer","unused-high-bit","healthy-rgb24","healthy-rgba32"}
    for c in rows:
        b=binary(c["wire"]);assert int(c["byteCap"])<=len(b)
        if c["group"]=="target-legal":
            words=positive_oracle(c)
            if c["case"]=="all-five-bit-levels":
                assert all({(v>>k)&31 for v in words}==set(range(32)) for k in (0,5,10))
            assert c["oldDirect"]=="U:TGA image type "+str(b[2])+" with 16 bpp"
            assert c["oldDetected"]==UNKNOWN and c["newDirect"]==c["newDetected"]=="-"
        elif c["group"]=="legacy":
            assert len(binary(c["rgba"]))==int(c["w"])*int(c["h"])*4
            assert all(c[k]=="-" for k in ("oldDirect","oldDetected","newDirect","newDetected"))
        elif c["group"]=="target-denial":
            assert c["oldDirect"]=="U:TGA image type "+str(b[2])+" with 16 bpp" and c["oldDetected"]==UNKNOWN
            assert c["newDirect"]!=c["oldDirect"]
        else:
            assert c["oldDirect"]==c["newDirect"] and c["oldDetected"]==c["newDetected"]
    return rows
def native_rows(raw,tag):
    out=[]
    for line in raw.splitlines():
        if tag+" " not in line:continue
        a,b=line.split(tag+" ",1)
        assert not a or re.fullmatch(r"test [A-Za-z0-9_:]+ \.\.\. ",a)
        p={}
        for item in b.split(" "):
            k,v=item.split("=",1);assert k not in p;p[k]=v
        out.append(p)
    return out
def keyed(rows):
    mapped={r["case"]:r for r in rows};assert len(mapped)==len(rows);return mapped
def png_rgba(b):
    assert b[:8]==b"\x89PNG\r\n\x1a\n";p=8;idat=[];header=None
    while p<len(b):
        n=struct.unpack_from(">I",b,p)[0];tag=b[p+4:p+8];v=b[p+8:p+8+n];crc=struct.unpack_from(">I",b,p+8+n)[0]
        assert zlib.crc32(tag+v)==crc;p+=12+n
        if tag==b"IHDR":header=struct.unpack(">IIBBBBB",v)
        if tag==b"IDAT":idat.append(v)
        if tag==b"IEND":break
    assert p==len(b) and header
    w,h,depth,color,cm,fm,im=header;assert depth==8 and color in (2,6) and cm==fm==im==0
    q=3 if color==2 else 4;size=w*q;r=zlib.decompress(b"".join(idat));assert len(r)==h*(size+1)
    previous=[0]*size;rgba=[]
    def paeth(a,b,c):
        p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
        return a if pa<=pb and pa<=pc else b if pb<=pc else c
    for y in range(h):
        f=r[y*(size+1)];row=list(r[y*(size+1)+1:(y+1)*(size+1)]);assert 0<=f<=4
        for i in range(size):
            a=row[i-q] if i>=q else 0;b=previous[i];c=previous[i-q] if i>=q else 0
            row[i]=(row[i]+(0,a,b,(a+b)//2,paeth(a,b,c))[f])&255
        for i in range(0,size,q):rgba.extend(row[i:i+q]+([255] if q==3 else []))
        previous=row
    return w,h,bytes(rgba)
def model_glb(b,c):
    assert b[:4]==b"glTF" and struct.unpack_from("<II",b,4)==(2,len(b))
    n,kind=struct.unpack_from("<I4s",b,12);assert kind==b"JSON"
    j=json.loads(b[20:20+n]);start=28+n;length,kind=struct.unpack_from("<I4s",b,20+n)
    assert kind==b"BIN\0" and start+length==len(b)
    assert len(j["materials"])==1
    m=j["materials"][0];t=j["textures"][m["pbrMetallicRoughness"]["baseColorTexture"]["index"]];image=j["images"][t["source"]]
    assert image["mimeType"]=="image/png"
    view=j["bufferViews"][image["bufferView"]];assert view["buffer"]==0
    off=view.get("byteOffset",0);p=b[start+off:start+off+view["byteLength"]]
    w,h,pixels=png_rgba(p)
    assert (w,h,pixels.hex())==(int(c["w"]),int(c["h"]),c["rgba"])
    return sha(b)
def native(cs,stdout,stderr,rc,old):
    assert rc==(101 if old else 0)
    assert set(re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ",stdout))==set(NAMES_NATIVE)
    failed=set(NAMES_NATIVE[1:]) if old else set()
    assert stdout.count("test result: "+("FAILED" if old else "ok")+". "+str(4-len(failed))+" passed; "+str(len(failed))+" failed; 0 ignored;")==1
    for name in NAMES_NATIVE:
        assert len(re.findall(r"(?m)^[ \t]+"+name+r"$",stdout))==(name in failed)
    combined=stdout+"\n"+stderr
    for group in ("valid","denial","model"):
        assert combined.count("R106_TGA_RGB555_REQUIRED "+group)==int(old)
    assert len(re.findall(r"(?m)^thread .* panicked at ",combined))==len(failed)
    assert not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr)
    a=keyed(native_rows(stdout,"R106_TGA_NATIVE"));assert set(a)=={c["case"] for c in cs}
    for c in cs:
        historical=old and c["group"].startswith("target")
        positive=c["group"]=="legacy" or c["group"]=="target-legal" and not old
        exact={"case":c["case"],"group":c["group"],"old":str(historical).lower(),"width":c["w"],"height":c["h"],"bytes_cap":c["byteCap"],"dim_cap":c["dimensionCap"],"pixels_cap":c["pixelCap"],"wire":c["wire"],"rgba":c["rgba"] if positive else "-","direct":"-" if positive else texthex(c["oldDirect"] if historical else c["newDirect"]),"detected":"-" if positive else texthex(c["oldDetected"] if historical else c["newDetected"]),"source_owned":"true"}
        assert a[c["case"]]==exact,c["case"]
    models=keyed(native_rows(stdout,"R106_TGA_MODEL"));assert set(models)=={c["case"] for c in cs if c["model"]=="1"}
    for c in cs:
        if c["model"]!="1":continue
        r=models[c["case"]];historical=old and c["group"]=="target-legal"
        if historical:
            assert r=={"case":c["case"],"old":"true","wire":c["wire"],"error":texthex(UNKNOWN),"reference_rgba":c["rgba"],"owned":"true"}
        else:
            assert set(r)=={"case","old","wire","rgba","frame","depth","glb","owned","reference_exact","roundtrip_exact"}
            assert all(r[k]==v for k,v in {"case":c["case"],"old":"false","wire":c["wire"],"rgba":c["rgba"],"owned":"true","reference_exact":"true","roundtrip_exact":"true"}.items())
            frame,depth,glb=[binary(r[k]) for k in ("frame","depth","glb")]
            assert len(frame)==len(depth)==32*24*4 and any(frame[i] for i in range(len(frame)) if i%4!=3)
            assert all(math.isfinite(v[0]) for v in struct.iter_unpack("<f",depth))
            model_glb(glb,c)
    terminals=native_rows(stdout,"R106_TGA_TERMINAL")
    assert {r["group"]:r for r in terminals}=={g:{"group":g,"total":str(total),"missing":str(missing if old else 0)} for g,total,missing in [("valid",15,15),("denial",16,16),("model",5,3)]} and len(terminals)==3
    return {"status":"PASS","phase":"old" if old else "green","nativeRows":47,"modelRows":5,"oldValues":34 if old else 0,"markerSha256":sha("\n".join(l for l in stdout.splitlines() if l.startswith("R106_TGA_") or re.search(r"test [A-Za-z0-9_:]+ \.\.\. R106_TGA_",l)).encode()),"rows":a,"modelRowsRaw":models,"terminalRows":terminals}
def err(s):
    return "asset: "+{"U":"unsupported asset feature","D":"decoding failed","L":"asset limit exceeded"}[s[0]]+": "+s[2:]
def web(cs,stdout,stderr,rc,old):
    assert rc==(1 if old else 0) and stderr==""
    names=re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$",stdout)
    assert names==[("not ok" if old and i>=3 else "ok",str(i),n) for i,n in enumerate(NAMES_WEB,1)]
    for k,n in (("tests",4),("pass",2 if old else 4),("fail",2 if old else 0),("cancelled",0),("skipped",0),("todo",0)):
        assert re.findall(r"(?m)^# "+k+r" (\d+)$",stdout)==[str(n)]
    for s in ("valid","denial"):
        assert stdout.count("R106_TGA_RGB555_WEB_REQUIRED "+s)==int(old)
    raw=[l[15:] for l in stdout.splitlines() if l.startswith("# R106_TGA_WEB ")]
    # prefix length is exactly 15; reject unrecognized marker-prefix variants.
    assert len(raw)==44
    raw=[l.removeprefix("# R106_TGA_WEB ") for l in stdout.splitlines() if l.startswith("# R106_TGA_WEB ")]
    a=keyed([unique_json(x) for x in raw]);want={c["case"]:c for c in cs if c["web"]=="1"};assert set(a)==set(want)|{"base"}
    assert a["base"]=={"case":"base","group":"base","old":False,"modelFree":True,"owned":True,"rgba":want["healthy-rgb24"]["rgba"]}
    for name,c in want.items():
        r=a[name];historical=old and c["group"].startswith("target")
        positive=c["group"]=="legacy" or c["group"]=="target-legal" and not old
        assert all(r[k]==v for k,v in {"case":name,"group":c["group"],"old":historical,"wire":c["wire"],"owned":True}.items())
        if positive:
            assert set(r)=={"case","group","old","wire","ids","frameSha256","glbSha256","glbBytes","rgba","referenceExact","owned"}
            assert r["rgba"]==c["rgba"] and r["referenceExact"] is True
            assert type(r["glbBytes"])==int and r["glbBytes"]>100
            for k in ("frameSha256","glbSha256"):assert re.fullmatch(r"[0-9a-f]{64}",r[k])
            assert set(r["ids"])=={"root","node","geometry","material","texture"} and all(type(v)==int and v>=0 for v in r["ids"].values())
        else:
            assert set(r)=={"case","group","old","wire","error","before","after","next","atomic","recovered","owned"}
            assert r["error"]==err(c["oldDetected"] if historical else c["newDetected"])
            assert r["atomic"] is r["recovered"] is True and r["before"]==r["after"] and re.fullmatch(r"[0-9a-f]{64}",r["before"])
            assert set(r["next"])=={"root","node","geometry","material","texture"} and all(type(v)==int and v>=0 for v in r["next"].values())
    digest=sha("\n".join(raw).encode())
    if old:assert digest==W
    return {"status":"PASS","phase":"old" if old else "green","webRows":44,"oldValues":28 if old else 0,"markerSha256":digest,"rows":a,"rawMarkerRows":raw}
def official(cs,stdout,stderr,rc):
    assert rc==0 and stderr==""
    raw=[l.removeprefix("R106_TGA_OFFICIAL ") for l in stdout.splitlines() if l.startswith("R106_TGA_OFFICIAL ")]
    assert len(raw)==15 and len(stdout.splitlines())==15
    actual=keyed([unique_json(x) for x in raw]);expected={c["case"]:c for c in cs if c["group"]=="target-legal"}
    assert set(actual)==set(expected)
    for name,c in expected.items():
        a,b=binary(c["rgba"]),binary(c["three"])
        rgb=sum(x!=y for i,(x,y) in enumerate(zip(a,b)) if i%4!=3)
        alpha=sum(x!=y for i,(x,y) in enumerate(zip(a,b)) if i%4==3)
        assert actual[name]=={"case":name,"revision":188,"wire":c["wire"],"width":int(c["w"]),"height":int(c["h"]),"rawRgba":c["three"],"rgb5Exact":True,"rgbByteDifferences":rgb,"alphaByteDifferences":alpha,"rawParity":rgb==alpha==0}
    return {"status":"PASS","officialRows":15,"rawParityClaim":False,"rows":actual,"markerSha256":sha("\n".join(raw).encode())}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",required=True,type=Path);p.add_argument("--scope",choices=["native","web","official"],required=True);p.add_argument("--phase",choices=["old","green"],required=True)
    p.add_argument("--stdout",type=Path,required=True);p.add_argument("--stderr",type=Path,required=True);p.add_argument("--exit",type=Path,required=True)
    a=p.parse_args();cs=fixtures(a.repo);stdout=a.stdout.read_bytes();stderr=a.stderr.read_bytes();rc=int(a.exit.read_text());old=a.phase=="old"
    args=(cs,stdout.decode(),stderr.decode(),rc)
    r=official(*args) if a.scope=="official" else (native if a.scope=="native" else web)(*args,old)
    print(json.dumps({**r,"stdoutSHA256":sha(stdout),"stderrSHA256":sha(stderr),"stdoutBytes":len(stdout),"stderrBytes":len(stderr),"exit":rc},sort_keys=True,separators=(",",":")))
