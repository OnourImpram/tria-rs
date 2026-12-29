#!/usr/bin/env python3
"""R90 frozen independent expected texture metadata, native/Node/TS/official raw guards.
No product execution. All positive and historical red slots are explicit."""
import argparse
import hashlib
import io
import json
import re
import struct
import tarfile
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

ENTRIES=("CPU","GPU-capable CPU")
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
TITLES=("existing stored pixels current sampler clone and imported controls",
        "fixed twelve word current metadata without copying pixels",
        "metadata follows current edits and previous copies survive",
        "strict primitive liveness and malformed fixed raw metadata denials")
NAMES=("r90_texture_metadata_native_existing_controls","r90_texture_metadata_native_decoded_current",
       "r90_texture_metadata_native_storage_families","r90_texture_metadata_native_denials_and_ownership")
MARK="# R90_TEXTURE_META_WEB "
SENTINEL="R90_TEXTURE_METADATA_REQUIRED"

PIXELS=bytes([255,0,0,255,0,0,255,255,0,255,0,255,255,255,255,255])
VARY=bytes([17,83,193,19,71,39,113,87,207,43,99,161,5,149,223,239])
ZERO=bytes([1,2,3,0,4,5,6,0])
A=[2,2,0,1,2,1,0,1,2,0,1,255];B=[2,2,1,0,1,0,0,1,2,0,0,0]
WRAP=[2,2,0,2,0,1,0,1,2,0,1,255]
EDIT=[2,1,0,2,0,1,0,1,2,0,1,0];LINEAR=[2,1,1,2,0,0,0,1,2,0,1,0]
IMPORTED=[2,2,0,1,2,0,1,1,2,0,1,255];IMPORTED_WRAP=[2,2,0,2,2,0,1,1,2,0,1,255]
IMPORTED_ORDINARY=[2,2,0,2,2,0,0,1,2,0,1,255]
MIPPED=[3,5,0,0,0,1,0,3,3,0,1,37]
COMPRESSED=[[8,4,1,2,1,0,1,2,4,1,0,0],[8,4,0,2,1,0,1,3,4,2,0,0],[8,4,0,2,1,0,1,4,4,3,0,0]]
def wire(words):return struct.pack("<"+"I"*len(words),*words)
def pixel(words,rgba):return wire(words[:7])+rgba
def row(name,words):return dict(name=name,words=words)
def gold():
    # Independent perspective projection: H/(2*distance)=4.5 px/world,
    # square half-size1.25 spans exactly twelve interior pixel centers.
    b=bytearray([0,0,0,255]*96*72)
    for y in range(30,42):
        for x in range(42,54):b[4*(y*96+x):4*(y*96+x+1)]=bytes([255,0,0,255])
    return dict(rgba=M(b),basePacket=M(pixel(A,PIXELS)),varyPacket=M(pixel(B,VARY)),metadataWire=M(wire(A)))
def expected_cases(mode):
    out=[];g=gold()
    for e in ENTRIES:
        asset=e==ENTRIES[1]
        out.append(dict(entry=e,case="control",gold=g,old=[g["basePacket"],g["basePacket"],g["varyPacket"]],
                        updated=M(pixel([2,1,1,0,1,0,0],ZERO)),assetPrior=M(pixel(IMPORTED,PIXELS))if asset else None,
                        ownedClone=True,liveBinding=True,retiredDenied=True,nextId=3,fullRgba=True,noMetadataRuntime=True))
        if mode=="red":
            out.extend(dict(entry=e,case=k+"-absent",gold=g,types=["undefined","undefined"],
                            legacy=[g["basePacket"],g["varyPacket"]],unchanged=True,errorClass="TypeError")for k in ("bridge","edits","denials"))
        else:
            out.extend([
                dict(entry=e,case="bridge",gold=g,rows=[row("initial",A),row("clone",A),row("vary",B)],oneRawPerQuery=3,legacyPixelOrSizeCalls=0,ownedRecord=True,rawExact=True,fullRgba=True,noRender=True),
                dict(entry=e,case="edits",gold=g,rows=[row("wrap",WRAP),row("uniform-zero",EDIT),row("linear",LINEAR),row("clone",A)],
                     importedRows=[row("imported",IMPORTED),row("imported-wrap",IMPORTED_WRAP),row("imported-ordinary",IMPORTED_ORDINARY)]if asset else None,
                     currentAlpha=True,oldOwned=True,retiredDenied=True,unchangedBindings=True,fullRgba=True),
                dict(entry=e,case="denials",gold=g,invalidJs=12,invalidJsRawCalls=0,coercions=0,nativeDenials=2,malformedPackets=30,
                     metadataReads=0,offsetOwned=True,maxUint32Id=True,representedStorageMocks=COMPRESSED+[MIPPED],disposedRawCalls=0,postRawDisposal=True,
                     unchanged=True,fullRgba=True,noCompressedRuntimeClaim=True)])
    return out
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();positive=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"exact eight named actual TAP and exit")
    for k,v in (("tests",8),("suites",0),("pass",positive),("fail",8-positive),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"complete TAP outcome "+k)
    want=[("ok"if mode=="green"or i%4==0 else "not ok",str(i+1),e+": R90 "+t)for i,(e,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==want,"all eight exact named tests")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(blocks)==8-positive,"sole six intended old runtime sentinel failures")
    for b in blocks:
        ll=b.splitlines();need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and
            [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"exact sole missing API sentinel")
    rows=[L(x[len(MARK):])for x in lines if x.startswith(MARK)]
    need(rows==expected_cases(mode),"all actual complete raw marker rows and independent expected shape")
    controls=[x for x in rows if x["case"]=="control"]
    if mode=="green":need(prior and prior["classification"]==STATUS["red"]and prior["witnesses"]==expected_cases("red")and prior["controls"]==controls,"literal two previous actual healthy markers")
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=positive,guardedRed=8-positive,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"corrected strict TypeScript mode no diagnostics")
    else:
        need(rc==2,"old actual strict compiler exit2")
        p=re.compile(r"(?:.*[/\\])?r90-texture-metadata\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'getMetadata' does not exist on type 'Textures'\.")
        ms=[p.fullmatch(x)for x in raw.decode().splitlines()]
        need(len(ms)==2 and all(ms),"sole exact missing SDK method diagnostic")
        for m,(line,col) in zip(ms,[(5,31),(6,33)],strict=True):
            need((int(m[1]),int(m[2]))==(line,col),"exact missing method span")
            ds.append(dict(line=line,column=col,code="TS2339",method="getMetadata"))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"actual intended old native compile failure")
    lines=[L(x)for x in raw.splitlines()]
    need(lines[-1]==dict(reason="build-finished",success=False),"genuine Cargo missing method failure")
    errors=[x["message"]for x in lines if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    coded=[x for x in errors if x["code"]is not None];extra=[x for x in errors if x["code"]is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599"and(not extra or len(extra)==1 and extra[0]["message"]=="aborting due to 1 previous error"),"sole native E0599")
    m=coded[0];sp=[x for x in m["spans"]if x["is_primary"]]
    need("no method named `texture_metadata_snapshot`"in m["message"]and "TriaEngine"in m["message"]and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith("src/textures/r90_texture_metadata_tests.rs")and
         sp[0]["line_start"]==sp[0]["line_end"]==7 and sp[0]["column_start"]==7 and sp[0]["column_end"]==32,"exact sole intended native missing-method span")
    need("could not compile `tria-wasm`"in err.decode()and "due to 1 previous error"in err.decode()and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no unrelated compiler failure")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=7,column=7,method="texture_metadata_snapshot",message=m["message"])],
                stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def native_controls():
    return [dict(name=n,bytes=list(pixel(w,p)))for n,w,p in (
        ("initial",[2,2,1,1,2,0,1],PIXELS),
        ("varying",[2,2,1,0,2,0,1],VARY),
        ("zero",[2,1,1,0,2,1,0],ZERO),
        ("mip",[3,5,0,0,0,1,0],bytes([7,11,19,37]*15)))]
def native_desired():
    return [row(n,w)for n,w in (
       ("initial",[2,2,1,1,2,0,1,1,2,0,1,255]),("clone",[2,2,1,1,2,0,1,1,2,0,1,255]),
       ("wrap",[2,2,1,0,2,0,1,1,2,0,1,255]),("vary",[2,2,1,0,2,0,1,1,2,0,0,0]),
       ("nearest",[2,2,1,0,2,1,0,1,2,0,0,0]),("uniform-zero",[2,1,1,0,2,1,0,1,2,0,1,0]),
       ("srgb",[2,1,0,0,2,1,0,1,2,0,1,0]),("decoded-mips",MIPPED),
       ("bc7-linear",COMPRESSED[0]),("bc7-srgb",[8,4,0,2,1,0,1,4,4,1,0,0]),
       ("etc2-linear",[8,4,1,2,1,0,1,1,4,2,0,0]),("etc2-srgb",COMPRESSED[1]),
       ("astc-linear",[8,4,1,2,1,0,1,4,4,3,0,0]),("astc-srgb",[8,4,0,2,1,0,1,2,4,3,0,0]),
       ("zero-alpha",[2,1,0,0,0,0,0,1,2,0,1,0]),("fresh",[2,1,0,0,0,0,0,1,2,0,1,0]))]
def native_host(raw,err,rc,mode):
    need(rc==0 and not re.search(r"^error",err.decode(),re.M),"selected actual native tests succeeded")
    s=raw.decode();names=NAMES[:1]if mode=="red"else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact actual selected native count")
    for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",s,re.M))==1,"exact named native test "+n)
    c=[dict(name=n,bytes=L(b))for n,b in re.findall(r"^R90_TEXTURE_META_NATIVE CONTROL_PACKET ([^ ]+) bytes=(\[[^\n]*\])$",s,re.M)]
    w=[row(n,L(b))for n,b in re.findall(r"^R90_TEXTURE_META_NATIVE PACKET ([^ ]+) words=(\[[^\n]*\])$",s,re.M)]
    need(c==native_controls(),"actual four complete old native pixel packet rows")
    byname=lambda x:sorted(x,key=lambda v:v["name"])
    need(byname(w)==(byname(native_desired())if mode=="green"else []),"exact desired16 current native packets, zero old")
    expected=["R90_TEXTURE_META_NATIVE CONTROL old_pixels=true owned_clone=true live_material=true alpha255_none_zero=true explicit_linear_zero=true stored_mips3=true compressed2_of4=true placeholder_denied=true monotone_ids=true no_render=true"]
    if mode=="green":expected.extend([
        "R90_TEXTURE_META_NATIVE decoded=true owned_words=true old_pixel_wire=true independent_clone=true current_alpha=true current_sampler=true current_size=true material_identity=true no_render=true",
        "R90_TEXTURE_META_NATIVE stored_decoded_mips=true compressed_families6=true partial_full_mips=true encoding_exact=true no_placeholder_alpha=true no_decode=true no_render=true",
        "R90_TEXTURE_META_NATIVE stale_denied=true missing_denied=true max_id_denied=true atomic=true next_id=true owned_after_remove_and_drop=true"])
    markers=sorted(x for x in s.splitlines()if x.startswith("R90_TEXTURE_META_NATIVE ")and not x.startswith(("R90_TEXTURE_META_NATIVE CONTROL_PACKET ","R90_TEXTURE_META_NATIVE PACKET ")))
    need(markers==sorted(expected),"all exact native terminal markers")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=c,packets=w,markers=markers,
                stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"actual genuine official positive reference output")
    base=dict(name="decoded",width=2,height=2,wrapU="mirror",wrapV="clamp",minFilter="nearest",magFilter="nearest",colorSpace="srgb",storageFormat="rgba8",explicitMips=0,compressed=False,generateMips=False)
    rows=[base,dict(base,name="wrap",wrapU="clamp",wrapV="repeat"),dict(base,name="updated",height=1,wrapU="clamp",wrapV="repeat",colorSpace="linear",minFilter="linear",magFilter="linear")]
    for name,fmt,color,mips in (("bc7","bc7-rgba","linear",2),("etc2","etc2-rgba8","srgb",3),("astc","astc-4x4-rgba","srgb",4)):
        rows.append(dict(name=name,width=8,height=4,wrapU="clamp",wrapV="mirror",minFilter="linear",magFilter="linear",colorSpace=color,storageFormat=fmt,explicitMips=mips,compressed=True,generateMips=False))
    expected=dict(scope="r188 ordinary DataTexture and explicit CompressedTexture authored metadata only",revision="188",rows=rows,noRenderer=True,noDecode=True,noAlphaProofParityClaim=True,noGpuMipOrDeviceParityClaim=True)
    j=L(raw);need(j==expected,"all six genuine positive metadata rows only")
    return dict(classification="official_positive_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),reference=j)
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact genuine official archive")
    expected={"package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
              "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
              "package/src/textures/Texture.js":(20788,"d179d325016508ce769aec2eadfa3d125950b9bf64659221cfcd8c5d7372e7a3"),
              "package/src/textures/DataTexture.js":(2638,"a10fbc023df1dc0f797911c04b44930d56ced0007f996b3b7528aa7adc2a3dcc"),
              "package/src/textures/CompressedTexture.js":(2607,"c99109bee7941815fc0dd78b3546039a217d5e232880388fb4b56072f0dca47c")}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as tar:
        found={}
        for n,(z,h)in expected.items():
            ms=[m for m in tar.getmembers()if m.name==n];need(len(ms)==1 and ms[0].isfile(),"exact official source "+n)
            b=tar.extractfile(ms[0]).read();need(M(b)==dict(bytes=z,sha256=h),"exact raw authentic source "+n);found[n]=M(b)
            if n=="package/package.json":need(L(b)["version"]=="0.188.0","exact official version")
    return dict(version="0.188.0",archive=M(raw),members=found)
def main():
    p=argparse.ArgumentParser();p.add_argument("--lane",choices=("native-compile","native-host","node","types","official","tar","pure"),required=True)
    p.add_argument("--mode",choices=("red","green"),default="red")
    for k in ("stdout","stderr","exit","prior","tar"):p.add_argument("--"+k,type=Path)
    a=p.parse_args()
    if a.lane=="pure":
        need(len(native_controls())==4 and len(native_desired())==16 and len(expected_cases("red"))==len(expected_cases("green"))==8,"pure expected inventory")
        v=dict(classification="pure_expected_only",gold=gold(),oldNativeControlPackets=4,newNativePackets=16,oldNodeExpected=[2,6],correctedNodeExpected=[8,0])
    elif a.lane=="tar":v=verify_tar(a.tar.read_bytes())
    else:
        b,e,c=a.stdout.read_bytes(),a.stderr.read_bytes(),int(a.exit.read_text())
        if a.lane=="native-compile":v=native_compile(b,e,c)
        elif a.lane=="native-host":v=native_host(b,e,c,a.mode)
        elif a.lane=="node":need(not e,"actual Node stderr");v=node(b,c,a.mode,L(a.prior.read_bytes())if a.prior else None)
        elif a.lane=="types":need(not e,"actual TypeScript stderr");v=types(b,c,a.mode)
        else:need(not e,"actual official stderr");v=official(b,c)
    print(json.dumps(v,sort_keys=True,indent=2))
if __name__=="__main__":main()
