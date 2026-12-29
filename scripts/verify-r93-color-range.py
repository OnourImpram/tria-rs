#!/usr/bin/env python3
"""R93 test-first strict independent raw guard, no producer/runtime."""
import argparse,hashlib,io,json,re,struct,tarfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(v,m):
    if not v:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
ENTRIES=("CPU","GPU-capable CPU")
TITLES=("existing whole-color update and independent complete reference","same-ID RGBA range and exact independent alpha reference","direct raw RGBA range, finite representation and static topology","strict transport and native atomic denials")
CASES=("control","range","raw","denials")
MARK="R93_COLOR_RANGE_WEB "
SENTINEL="R93_COLOR_RANGE_REQUIRED"
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
NAMES=("r93_color_range_native_existing_whole_update_reference","r93_color_range_native_same_id_raw_reference","r93_color_range_native_static_policy_and_signed_zero","r93_color_range_native_atomic_denials")
P=[-.5,-.625,0,-.25,-.625,0,-.375,-.375,0,.25,-.625,0,.5,-.625,0,.375,-.375,0]
I=list(range(6));R=[1,0,0,1];G=[0,1,0,1];B=[0,0,1,1];MASK=[0,0,1,0];HI=[2,-.25,-0.,1]
COLORS={"before":G,"blue":B,"mask":MASK};PALETTE=[bytes([0,0,0,255]),bytes([255,0,0,255]),bytes([0,255,0,255]),bytes([0,0,255,255])]
def rgba(x):return R*3+x*3
def packet(c,native=False):
    # Independent explicit little-endian stored stream layout (flags 13 or 15).
    a=P+[0,0,1]*6+[.75,.5]*6+[.25,.5]*6
    if native:a+=[.125,.25]*6
    a+=rgba(c)+[1,0,0,1]*6
    out=struct.pack("<5I",1,0,6,6,15 if native else 13)+struct.pack("<"+"f"*len(a),*a)+struct.pack("<6I",*I)
    need(len(out)==(524 if native else 476),"exact independent packet size")
    return out
def expected_frame(c):
    # Independent analytic projection: three nodes, two triangles each,
    # viewport 96x72, 24 pixels/world; no edge ties at half-pixel centers.
    out=bytearray(PALETTE[0]*96*72);other=2 if c==G else 3 if c==B else 0
    for tx in (-24,0,24):
        for x0,col in ((36,1),(54,2 if tx==0 else other)):
            for y in range(45,51):
                for x in range(x0+tx,x0+tx+6):
                    if 2*abs(2*x+1-2*(x0+tx+3))<2*y+1-90:
                        i=(y*96+x)*4;out[i:i+4]=PALETTE[col]
    return bytes(out)
def frame(w,c):
    need(set(w)=={"bytes","sha256","runs"}and w["bytes"]==27648 and isinstance(w["runs"],list),"lossless raw full RGBA inventory")
    out=bytearray();prev=-1
    for pair in w["runs"]:
        need(isinstance(pair,list)and len(pair)==2 and all(type(x)is int for x in pair),"exact integer RLE row")
        k,n=pair;need(0<=k<4 and k!=prev and n>0 and len(out)+n*4<=27648,"canonical bounded RGBA run")
        prev=k;out.extend(PALETTE[k]*n)
    need(bytes(out)==expected_frame(c)and H(out)==w["sha256"],"full independent RGBA, exact no tolerances")
    return bytes(out)
def unhex(s):
    need(isinstance(s,str)and len(s)%2==0 and len(s)<=60000 and re.fullmatch(r"[0-9a-f]+",s),"bounded complete lowercase hex raw")
    return bytes.fromhex(s)
def glb(b,c):
    need(b[:4]==b"glTF" and len(b)>=28 and struct.unpack_from("<II",b,4)==(2,len(b)),"complete actual GLB header")
    n,k=struct.unpack_from("<II",b,12);need(k==0x4e4f534a and n%4==0 and 20+n+8<=len(b),"complete GLB JSON")
    doc=L(b[20:20+n]);m,k=struct.unpack_from("<II",b,20+n);data=b[28+n:];need(k==0x004e4942 and m==len(data),"complete GLB BIN")
    nodes={x["name"]:x for x in doc["nodes"]if x.get("name")in ("left","right","clone")}
    need(set(nodes)=={"left","right","clone"},"actual authored node names")
    spans={}
    for name,node in nodes.items():
        mesh=doc["meshes"][node["mesh"]];need(len(mesh["primitives"])==1,"one ordinary static primitive")
        idx=mesh["primitives"][0]["attributes"]["COLOR_0"];a=doc["accessors"][idx];view=doc["bufferViews"][a["bufferView"]]
        need(a["componentType"]==5126 and a["type"]=="VEC4"and a["count"]==6 and "sparse"not in a and not a.get("normalized",False)and view.get("byteStride",16)==16 and view["buffer"]==0,"actual complete float RGBA accessor")
        off=view.get("byteOffset",0)+a.get("byteOffset",0);need(off%4==0 and off+96<=len(data) and a.get("byteOffset",0)+96<=view["byteLength"],"bounded actual color byte span")
        want=rgba(G if name=="clone"else c);need(data[off:off+96]==struct.pack("<24f",*want),"actual exact GLB COLOR_0 "+name)
        spans[name]=(off,off+96)
    return b[20:20+n],data,spans
def sample(x,c):
    need(set(x)=={"packet","frame","glb"}and unhex(x["packet"])==packet(c),"actual exact little-endian raw attributes")
    frame(x["frame"],c);return glb(unhex(x["glb"]),c)
def gold(x):
    need(set(x)==set(COLORS),"exact old three authored states")
    # Validate all whole RGBA packets, lossless raw frames and GLB color accessors.
    a=[sample(x[k],c)for k,c in COLORS.items()]
    need(len({x[k]["glb"]for k in COLORS})==3,"actual distinct complete exported GLBs")
    # Only existing color attributes may change; independent full export JSON and
    # every non-color byte retained across these identical authored fixtures.
    b0,d0,sp0=a[0]
    for b,d,sp in a[1:]:
        need(b==b0 and sp==sp0 and len(d)==len(d0),"literal all GLB structure and COLOR_0 spans")
        keep=bytearray(d);prior=bytearray(d0)
        for name in ("left","right"):
            lo,hi=sp[name];keep[lo:hi]=bytes(hi-lo);prior[lo:hi]=bytes(hi-lo)
        need(keep==prior,"all nonedited GLB BIN bytes exact")
    return x
def gd(g):return H(json.dumps(g,separators=(",",":"),ensure_ascii=False).encode())
def rows_validate(rows,mode,prior=None):
    need(len(rows)==8,"exact complete eight raw markers")
    common=None
    for i,entry in enumerate(ENTRIES):
        r=rows[i*4];need(r["entry"]==entry and r["case"]=="control","old actual whole-update control identity");g=gold(r["gold"])
        want=dict(entry=entry,case="control",gold=g,rawBlue=packet(B).hex(),oldOwned=True,fullRgba=True,noRender=True);need(r==want,"actual old healthy whole-update exact raw")
        if common is None:common=g
        else:need(g==common,"both CPU-capable entries exact complete raw")
        for j,name in enumerate(CASES[1:],1):
            z=rows[i*4+j]
            base=dict(entry=entry,goldDigest=gd(g))
            if mode=="red":want=base|dict(case=name+"-absent",types=["undefined","undefined"],errorClass="TypeError",unchanged=True)
            elif name=="range":
                want=base|dict(case=name,blue=g["blue"],mask=g["mask"],restored=g["before"],rawCalls=1,reads=[1]*12,ownedSnapshot=True,sameId=True,exactNoop=True,noRender=True)
            elif name=="raw":
                want=base|dict(case=name,rawBlue=packet(B).hex(),rawMask=packet(MASK).hex(),hi=[struct.pack("<4f",*HI).hex()]*2,negativeZero=struct.pack("<4f",0,0,0,-0.).hex(),nativeCapAtomic=True,linePoint=True)
            else:want=base|dict(case=name,invalidJs=53,invalidJsRawCalls=0,coercions=0,nativeDenials=6,reentrantReads=1,disposedRawCalls=0,postRawDisposal=True,nextIdExact=True,unchanged=True)
            need(z==want,"exact intended absent/desired row "+entry+" "+name)
    controls=[rows[0],rows[4]]
    if mode=="green":
        need(prior and prior["classification"]==STATUS["red"]and prior["positive"]==2 and prior["guardedRed"]==6 and prior["controls"]==controls,"literal genuine old two complete controls")
        rows_validate(prior["witnesses"],"red")
    return controls
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();positive=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"actual eight named Node tests and exact process exit")
    for k,v in (("tests",8),("suites",0),("pass",positive),("fail",8-positive),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"actual TAP outcome "+k)
    want=[("ok"if mode=="green"or i%4==0 else"not ok",str(i+1),e+": R93 "+t)for i,(e,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==want,"exact all eight named tests")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(blocks)==8-positive,"six exact intended old absence guards")
    for b in blocks:
        ll=b.splitlines();need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole native/wrapper absent assertion sentinel")
    rows=[L(x[len("# "+MARK):])for x in lines if x.startswith("# "+MARK)]
    controls=rows_validate(rows,mode,prior)
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=positive,guardedRed=8-positive,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"strict TypeScript zero diagnostics")
    else:
        need(rc==2,"actual old two strict missing methods exit2")
        p=re.compile(r"(?:.*[/\\])?r93-color-range\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'updateColorsRange' does not exist on type 'Geometries'\.")
        ms=[p.fullmatch(x)for x in raw.decode().splitlines()]
        need(len(ms)==2 and all(ms),"sole two old missing methods")
        for m,(line,col)in zip(ms,[(4,39),(5,40)],strict=True):
            need((int(m[1]),int(m[2]))==(line,col),"precise old missing-method span")
            ds.append(dict(line=line,column=col,code="TS2339",method="updateColorsRange"))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"actual sole intended compile-red process")
    lines=[L(x)for x in raw.splitlines()]
    need(lines[-1]==dict(reason="build-finished",success=False),"actual cargo compiler failure")
    errors=[x["message"]for x in lines if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    c=[x for x in errors if x["code"]is not None];other=[x for x in errors if x["code"]is None]
    need(len(c)==1 and c[0]["code"]["code"]=="E0599"and (not other or len(other)==1 and other[0]["message"]=="aborting due to 1 previous error"),"sole exact missing native method")
    m=c[0];sp=[x for x in m["spans"]if x["is_primary"]]
    need("no method named `update_geometry_colors_range`"in m["message"]and "TriaEngine"in m["message"]and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith("src/geometry/r93_color_range_tests.rs")and (sp[0]["line_start"],sp[0]["line_end"],sp[0]["column_start"],sp[0]["column_end"])==(8,8,7,35),"precise frozen native desired compile span")
    need("could not compile `tria-wasm`"in err.decode()and "due to 1 previous error"in err.decode()and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no unrelated compiler failures")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=8,column=7,method="update_geometry_colors_range",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
CONTROL="R93_COLOR_RANGE_NATIVE CONTROL whole_update=true exact_rgba=true exact_glb=true hidden_uv0=true alpha_cache=true shared_users=true independent_clone=true no_edit_render=true"
RANGE="R93_COLOR_RANGE_NATIVE RANGE same_id=true exact_rgba=true exact_glb=true literal_other_streams=true hidden_uv0=true alpha_cache=true exact_noop=true all_users=true independent_clone=true no_edit_render=true"
POLICY="R93_COLOR_RANGE_NATIVE POLICY smooth_retained=true line_point=true finite_hdr=true signed_zero=true alpha_bit_cache=true primitive_noop=true changed_cache_only=true"
DENIAL="R93_COLOR_RANGE_NATIVE DENIALS typed=18 no_partial=true existing_color_only=true finite=true no_deformation=true stale=true ids_unconsumed=true exact_arcs=true"
def bits(a):return [struct.unpack("<I",struct.pack("<f",x))[0]for x in a]
def native_host(raw,err,rc,mode):
    need(rc==0 and not re.search(r"^error",err.decode(),re.M),"actual selected native tests succeeded")
    text=raw.decode();names=NAMES[:1]if mode=="red"else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(names))],"actual exact selected native count")
    for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native outcome "+n)
    p={}
    for n,b in re.findall(r"^R93_COLOR_RANGE_NATIVE (CONTROL_PACKET|RANGE_PACKET|POLICY_PACKET) (\[[^\n]+\])$",text,re.M):
        need(n not in p,"duplicate native packet");p[n]=L(b)
    want={"CONTROL_PACKET":[list(packet(x,True))for x in (G,B,MASK)]}
    if mode=="green":want.update(RANGE_PACKET=[list(packet(x,True))for x in (B,MASK,G)],POLICY_PACKET=[bits(HI),bits(HI),bits([0,0,0,0]),bits([0,0,0,-0.])])
    need(p==want,"all literal complete native raw packet and bit rows")
    markers=sorted(x for x in text.splitlines()if x.startswith("R93_COLOR_RANGE_NATIVE ")and not re.match(r"^R93_COLOR_RANGE_NATIVE (?:CONTROL_PACKET|RANGE_PACKET|POLICY_PACKET) ",x))
    need(markers==sorted([CONTROL]if mode=="red"else [CONTROL,RANGE,POLICY,DENIAL]),"exact actual native terminal observations")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=p["CONTROL_PACKET"],packets=p,markers=markers,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"genuine official positive only")
    rows=[dict(name="before",colors=rgba(G),clone=rgba(G),range=[],version=0),dict(name="blue",colors=rgba(B),clone=rgba(G),range=[dict(start=12,count=12)],version=1),dict(name="mask",colors=rgba(MASK),clone=rgba(G),range=[dict(start=12,count=12)],version=2)]
    want=dict(scope="r188 ordinary BufferGeometry RGBA attribute range and clone only",revision="188",rows=rows,negativeZero=True,vertexColors=True,noRenderer=True,noNativeBudgetOrTransportParity=True)
    need(L(raw)==want,"literal official three positive rows, no claimed native budget/renderer parity")
    return dict(classification="official_positive_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),reference=want)
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact shared official r188 original tar")
    pins={"package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
          "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
          "package/src/core/BufferAttribute.js":(23581,"b6b1a4c5087e707960a55980f2129939faec6a2dcd07a86faadc43c60d115155"),
          "package/src/core/BufferGeometry.js":(34902,"79c0b84ed8b320aedad9b3a2e64e114d774989a605c7845fe830d7d09432132d"),
          "package/src/materials/Material.js":(44330,"f9693fb139a7bb39b4416818c5c3e3304fb7b8ff47c23434871c2ec1026caf2d"),
          "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
          "package/src/materials/MeshBasicMaterial.js":(7241,"df36eb0f2463b7e6dae67dbfe9b7f30ea6943cdcc63d1de9eec8c717ab4ea8d1")}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as tar:
        rows={}
        for n,(size,sha)in pins.items():
            x=tar.getmember(n);need(x.isfile()and sum(m.name==n for m in tar.getmembers())==1,"exact official regular unique member")
            b=tar.extractfile(x).read();need(len(b)==size and H(b)==sha,"exact official source "+n);rows[n]=M(b)
        need(L(tar.extractfile("package/package.json").read())["version"]=="0.188.0","official source version")
    return dict(archive=M(raw),members=rows,version="0.188.0")
def main():
    a=argparse.ArgumentParser();a.add_argument("lane",choices=("native-compile","native","node","types","official","tar"));a.add_argument("--mode",choices=("red","green"),default="red");a.add_argument("--stdout",type=Path,required=True);a.add_argument("--stderr",type=Path);a.add_argument("--exit",type=int,default=0);a.add_argument("--prior",type=Path)
    x=a.parse_args();b=x.stdout.read_bytes();e=x.stderr.read_bytes()if x.stderr else b""
    if x.lane=="native-compile":v=native_compile(b,e,x.exit)
    elif x.lane=="native":v=native_host(b,e,x.exit,x.mode)
    elif x.lane=="node":need(not e,"actual Node stderr empty");v=node(b,x.exit,x.mode,L(x.prior.read_bytes())if x.prior else None)
    elif x.lane=="types":need(not e,"actual strict stderr empty");v=types(b,x.exit,x.mode)
    elif x.lane=="official":need(not e,"actual official stderr empty");v=official(b,x.exit)
    else:v=verify_tar(b)
    print(json.dumps(v,sort_keys=True))
if __name__=="__main__":main()
