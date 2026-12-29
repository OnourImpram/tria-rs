#!/usr/bin/env python3
"""R95 literal stored vertex-range test-first guard. Archive-only, no rendering or runtime."""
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
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
ENTRIES=("CPU","GPU-capable CPU")
TITLES=("existing whole attributes and independent small-range reference","exact bounded selected vertex streams and owned bits","small topologies optional streams and live shared lifetime","strict primitive selected cap and intrinsic transport denials")
CASES=("control","ranges","lifetime","denials")
MARK="R95_VERTEX_RANGE_WEB "
SENTINEL="R95_VERTEX_RANGE_REQUIRED"
NAMES=("r95_vertex_attribute_range_native_existing_whole_read","r95_vertex_attribute_range_native_exact_selected_streams","r95_vertex_attribute_range_native_topologies_and_lifetime","r95_vertex_attribute_range_native_exact_atomic_denials")
P=[-.5,-.625,-0.,-.25,-.625,0.,-.375,-.375,0.,.25,-.625,0.,.5,-.625,0.,.375,-.375,-0.]
I=[0,1,2,3,4,5]
N=[-0.,0.,2.,0.,-0.,3.,0.,0.,4.,0.,0.,5.,0.,0.,6.,-0.,0.,7.]
U=[-0.,.125,.25,.375,.5,.625,.75,.875,1.,.25,.125,-0.]
U1=[.875,.75,.625,.5,.375,.25,.125,-0.,.25,.5,.75,1.]
U0=[.0625,.125,.1875,.25,.3125,.375,.4375,.5,.5625,.625,-0.,.75]
T=[2.,-0.,0.,1.,3.,0.,0.,1.,4.,0.,0.,-1.,5.,0.,0.,-1.,6.,0.,-0.,1.,7.,0.,0.,-1.]
RED=[1.,0.,0.,1.];GREEN=[0.,1.,0.,1.];BLUE=[0.,0.,1.,1.]
IU=[.125,.875,.5,.875,.125,.25];IU1=[.25,.75,.75,.75,.25,.25]
def colors(c):return RED*3+c*3
def words(x):return list(struct.unpack("<"+"I"*len(x),struct.pack("<"+"f"*len(x),*x)))
def ranges(x,w):return [words(x[:w]),words(x[w:3*w]),words(x[5*w:])]
def streams(native=False):
    r=[(P,3),(N,3),(U,2),(U1,2)]
    if native:r.append((U0,2))
    return r+[(colors(GREEN),4),(T,4)]
def packet(c,native=False):
    data=P+N+U+U1+(U0 if native else [])+colors(c)+T
    return struct.pack("<5I",1,0,6,6,15 if native else 13)+struct.pack("<"+"f"*len(data),*data)+struct.pack("<6I",*I)
def expected_frame(blue):
    black=b"\x00\x00\x00\xff";r=b"\xff\x00\x00\xff";g=b"\x00\xff\x00\xff";b=b"\x00\x00\xff\xff"
    out=bytearray(black*96*72)
    for shift in (-24,0,24):
        for left,color in ((36,r),(54,b if blue and shift else g)):
            for y in range(45,51):
                for x in range(left+shift,left+shift+6):
                    if 2*abs(2*x+1-2*(left+shift+3))<2*y+1-90:
                        at=(y*96+x)*4;out[at:at+4]=color
    need(sum(out[i:i+3]!=b"\x00\x00\x00"for i in range(0,len(out),4))==108,"independent 6 triangles, 18 pixels each")
    return bytes(out)
def frame(row,blue):
    need(set(row)=={"bytes","sha256","runs"}and row["bytes"]==27648,"complete canonical frame receipt")
    palette=[b"\0\0\0\xff",b"\xff\0\0\xff",b"\0\xff\0\xff",b"\0\0\xff\xff"]
    out=bytearray();prev=-1
    for r in row["runs"]:
        need(isinstance(r,list)and len(r)==2 and all(type(x)is int for x in r),"exact integer RLE pair")
        k,n=r;need(0<=k<4 and k!=prev and n>0 and len(out)+4*n<=27648,"bounded canonical runs")
        out.extend(palette[k]*n);prev=k
    need(bytes(out)==expected_frame(blue)and H(out)==row["sha256"],"complete independently authored exact frame bytes")
    return bytes(out)
def unhex(s):
    need(isinstance(s,str)and len(s)%2==0 and 0<len(s)<=60000 and re.fullmatch("[0-9a-f]+",s),"bounded full raw hex")
    return bytes.fromhex(s)
def glb(raw,blue):
    b=unhex(raw);need(b[:4]==b"glTF"and len(b)>=28 and struct.unpack_from("<II",b,4)==(2,len(b)),"complete GLB header")
    n,k=struct.unpack_from("<II",b,12);need(k==0x4e4f534a and n%4==0 and 28+n<=len(b),"complete JSON chunk")
    j=L(b[20:20+n]);m,k=struct.unpack_from("<II",b,20+n);data=b[28+n:];need(k==0x004e4942 and m==len(data),"complete binary chunk")
    names={node["name"]:node for node in j["nodes"]if node.get("name")in ("left","right","clone")};need(set(names)=={"left","right","clone"},"exact three authored nodes")
    def values(index,width,count,typ):
        a=j["accessors"][index];view=j["bufferViews"][a["bufferView"]];c=a["componentType"]
        need(c in (5123,5125)if typ=="SCALAR"else c==5126,"supported actual accessor type")
        size=2 if c==5123 else 4;fmt="H"if c==5123 else "I"if c==5125 else "f"
        need(a["count"]==count and a["type"]==typ and not a.get("normalized",False)and "sparse"not in a and view.get("byteStride",width*size)==width*size and view["buffer"]==0,"exact complete authored accessor")
        local=a.get("byteOffset",0);off=view.get("byteOffset",0)+local;end=off+count*width*size
        need(off%size==0 and end<=len(data)and local+count*width*size<=view["byteLength"],"bounded actual accessor extent")
        return list(struct.unpack_from("<"+fmt*count*width,data,off)),(off,end)
    spans={}
    for name,node in names.items():
        mesh=j["meshes"][node["mesh"]];need(len(mesh["primitives"])==1,"one actual primary primitive")
        pr=mesh["primitives"][0];a=pr["attributes"];need(set(a)=={"POSITION","NORMAL","TEXCOORD_0","TEXCOORD_1","COLOR_0","TANGENT"},"all six exported authored streams")
        need(values(pr["indices"],1,6,"SCALAR")[0]==I,"exact actual explicit indices")
        # GLB normalizes authored non-unit directions and can canonicalize zeros.
        wants=[("POSITION",3,P),("NORMAL",3,[0.,0.,1.]*6),("TEXCOORD_0",2,U),("TEXCOORD_1",2,U1),("COLOR_0",4,colors(BLUE if blue and name!="clone" else GREEN)),("TANGENT",4,[v for i in range(6) for v in (1.,0.,0.,T[i*4+3])])]
        for key,w,want in wants:
            actual,span=values(a[key],w,6,"VEC"+str(w));need(actual==want,"literal ordinary normalized/exported "+name+" "+key)
            if key=="COLOR_0":spans[name]=span
    return b[20:20+n],data,spans
def gold(g,blue=False):
    need(set(g)=={"packet","frame","glb"}and unhex(g["packet"])==packet(BLUE if blue else GREEN),"complete actual stored bits")
    frame(g["frame"],blue)
    return glb(g["glb"],blue)
def edit_glb(g,z):
    a,b,sp=gold(g);c,d,sp1=gold(z,True);need(a==c and len(b)==len(d) and sp==sp1,"exact whole GLB structure with selected colors only changed")
    left=bytearray(b);right=bytearray(d)
    for name in ("left","right"):
        lo,hi=sp[name];left[lo:hi]=right[lo:hi]=bytes(hi-lo)
    need(left==right and b!=d,"all other literal exported BIN bytes")
def gd(x):return H(json.dumps(x,separators=(",",":"),ensure_ascii=False).encode())
def rows_validate(rows,mode,prior=None):
    need(mode in STATUS and len(rows)==8,"complete eight source/installed marker rows")
    controls=[]
    for i,entry in enumerate(ENTRIES):
        r=rows[4*i];g=r["gold"];z=r["after"];edit_glb(g,z)
        imp=None if i==0 else [words(IU1),words(IU1),words(IU)]
        want=dict(entry=entry,case="control",gold=g,after=z,rawBlue=packet(BLUE).hex(),importedControl=imp,wholeBudget=456,wholeSmallCapDenied=True,owned=True,noReadMutation=True)
        need(r==want,"literal independent old healthy control");controls.append(r)
        for j,kind in enumerate(CASES[1:],1):
            row=rows[4*i+j];base=dict(entry=entry,goldDigest=gd(g))
            if mode=="red":want=base|dict(case=kind+"-absent",types=["undefined","undefined"],errorClass="TypeError",rawErrorClass="TypeError",unchanged=True)
            elif kind=="ranges":
                want=base|dict(case=kind,ranges=[ranges(x,w)for x,w in streams()],rawEqual=True,oneRawPerQuery=36,wholeCalls=0,owned=True,unchanged=True)
            elif kind=="lifetime":
                frame(row["updated"],True)
                need(row["updated"]==z["frame"],"exact whole reference re-render")
                want=base|dict(case=kind,topologies=[words(P[3:6]),words(P[6:9]),words([4096.,0.,-0.])],edit=[words(GREEN*3),words(BLUE*3),words(GREEN*3),words(GREEN*3)],updated=z["frame"],importedRanges=None if i==0 else [words(IU1[2:]),words(IU1[2:]),words(IU[2:])],morphDenied=i==1,presentEmpty=True,optionalAbsent=True,wideVertices=4097,ownedAfterDispose=True)
            else:
                want=base|dict(case=kind,invalidJs=62,rawCalls=0,coercions=0,malformedPackets=15,metadataReads=0,offsetCrossRealmOwned=True,rawDenials=9,wrapperNativeDenials=5,disposedPrePost=True,noIdConsumed=True,unchanged=True)
            need(row==want,"literal exact desired or only missing-state marker "+entry+" "+kind)
    need(controls[0]["gold"]==controls[1]["gold"]and controls[0]["after"]==controls[1]["after"],"both CPU-capable entries same complete raw fixture states")
    if mode=="green":
        need(prior and prior["classification"]==STATUS["red"]and prior["positive"]==2 and prior["guardedRed"]==6 and prior["controls"]==controls,"exact old complete controls retained")
        rows_validate(prior["witnesses"],"red")
    return controls
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();p=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"exact old/current focused Node outcome")
    for k,v in (("tests",8),("suites",0),("pass",p),("fail",8-p),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"exact TAP "+k)
    want=[("ok"if mode=="green"or i%4==0 else"not ok",str(i+1),e+": R95 "+t)for i,(e,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==want,"exact eight actual named TAP tests")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S);need(len(blocks)==8-p,"actual sole six feature absence failures")
    for b in blocks:
        ll=b.splitlines()
        need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole intended guarded red")
    rows=[L(l[len("# "+MARK):])for l in lines if l.startswith("# "+MARK)]
    controls=rows_validate(rows,mode,prior)
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=p,guardedRed=8-p,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"actual strict no diagnostics")
    else:
        need(rc==2,"old exact compiler status")
        regex=re.compile(r"(?:.*[/\\])?r95-vertex-attribute-range\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'readAttributeRange' does not exist on type 'Geometries'\.")
        ms=[regex.fullmatch(x)for x in raw.decode().splitlines()];need(len(ms)==2 and all(ms),"exact sole two absent-method positives")
        for m,(line,col)in zip(ms,[(4,38),(5,40)],strict=True):
            need((int(m[1]),int(m[2]))==(line,col),"exact old positive method span")
            ds.append(dict(line=line,column=col,code="TS2339",method="readAttributeRange"))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"actual missing native method compiler exit")
    a=[L(x)for x in raw.splitlines()];need(a[-1]==dict(reason="build-finished",success=False),"actual failed Cargo build")
    errors=[x["message"]for x in a if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    coded=[x for x in errors if x["code"]is not None];other=[x for x in errors if x["code"]is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599"and (not other or len(other)==1 and other[0]["message"]=="aborting due to 1 previous error"),"sole exact E0599")
    m=coded[0];sp=[x for x in m["spans"]if x["is_primary"]]
    need(m["message"]=="no method named \x60geometry_attribute_range\x60 found for reference \x60&TriaEngine\x60 in the current scope"and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith("src/geometry/r95_vertex_attribute_range_tests.rs")and (sp[0]["line_start"],sp[0]["line_end"],sp[0]["column_start"],sp[0]["column_end"])==(7,7,7,31),"exact sole deliberate missing public native method span")
    need(sp[0]["byte_end"]-sp[0]["byte_start"]==24 and sp[0]["text"]==[dict(text="    e.geometry_attribute_range(g, attr, first, count, cap)",highlight_start=7,highlight_end=31)],"exact full intended primary source line and token")
    need("could not compile \x60tria-wasm\x60"in err.decode()and "due to 1 previous error"in err.decode()and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no unrelated compiler error")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=7,column=7,method="geometry_attribute_range",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
CONTROL="R95_VERTEX_RANGE_NATIVE CONTROL full_payload=504 small_whole_caps_denied=true owned=true authored_bits=true clone=true safe_setter_denials=2 no_read_mutation=true"
SELECTED="R95_VERTEX_RANGE_NATIVE SELECTED seven_streams=true selected_budget_only=true signed_bits=true first_last_empty=true owned=true no_frame_or_id_mutation=true"
LIFE="R95_VERTEX_RANGE_NATIVE LIFETIME line_point_empty=true optional_present_empty=true wide_vertices=4097 selected_12=true shared_update=true cloned_and_retired_owned=true"
DENY="R95_VERTEX_RANGE_NATIVE DENIALS typed=20 exact_u32_and_caps=true absent_and_deforming=true stale_stage_handle=true cache_and_arcs=true no_render_or_id_consumed=true"
def native_host(raw,err,rc,mode):
    s=raw.decode();need(rc==0 and not re.search(r"^error",err.decode(),re.M),"actual native selected successful")
    names=NAMES[:1]if mode=="red"else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact selected native test count")
    found=re.findall(r"^test [^\n]*::(r95_vertex_attribute_range_native_[^ ]+) \.\.\. ok$",s,re.M);need(sorted(found)==sorted(names),"actual exact named native tests")
    pat=r"^R95_VERTEX_RANGE_NATIVE (CONTROL_PACKET|CONTROL_BLUE_PACKET|CONTROL_RGBA|CONTROL_BLUE_RGBA|RANGES|TOPOLOGY|EDIT) (\[[^\n]+\])$";data={}
    for n,b in re.findall(pat,s,re.M):need(n not in data,"unique native actual raw row");data[n]=L(b)
    want=dict(CONTROL_PACKET=list(packet(GREEN,True)),CONTROL_BLUE_PACKET=list(packet(BLUE,True)),CONTROL_RGBA=list(expected_frame(False)),CONTROL_BLUE_RGBA=list(expected_frame(True)))
    controls=dict(want)
    if mode=="green":want.update(RANGES=[ranges(x,w)for x,w in streams(True)],TOPOLOGY=[words(P[3:6]),words(P[6:9]),words([4096.,0.,-0.])],EDIT=[words(GREEN*3),words(BLUE*3),words(GREEN*3),words(GREEN*3)])
    need(data==want,"complete actual native raw literal reference and current packets")
    markers=sorted(l for l in s.splitlines()if l.startswith("R95_VERTEX_RANGE_NATIVE ")and not re.fullmatch(pat,l));need(markers==sorted([CONTROL]if mode=="red"else[CONTROL,SELECTED,LIFE,DENY]),"exact native terminal markers")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=controls,packets=data,markers=markers,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"actual positive official reference only")
    names=["position","normal","uv","uv1","color","tangent"]
    rows=[dict(name=n,width=w,ranges=ranges(x,w))for n,(x,w)in zip(names,streams(),strict=True)]
    want=dict(scope="r188 ordinary stored BufferAttribute getters, clone and interleaved getters only",revision="188",rows=rows,edit=[words(GREEN*3),words(BLUE*3),words(GREEN*3)],interleaved=words(P[:9]),noRenderer=True,noTriaBudgetOrPacketParity=True,noArbitraryTriaInterleavingClaim=True)
    need(L(raw)==want,"exact official six ordinary stored stream rows and positive interleaved/clone")
    return dict(classification="official_positive_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),reference=want)
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact original pinned r188 tar")
    pins={
      "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
      "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
      "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
      "package/src/core/BufferAttribute.js":(23581,"b6b1a4c5087e707960a55980f2129939faec6a2dcd07a86faadc43c60d115155"),
      "package/src/core/BufferGeometry.js":(34902,"79c0b84ed8b320aedad9b3a2e64e114d774989a605c7845fe830d7d09432132d"),
      "package/src/core/InterleavedBufferAttribute.js":(13539,"7452f0ee009fed16f011bda79cd37e7a1400b3374122d5dc517e8d30c64d6a3c"),
      "package/src/core/InterleavedBuffer.js":(7802,"32ad9ff49a891bbdc4b896a6725c3c4bdabc182cbde24a8643bcd53e7204b8c4")}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
        names=t.getnames();need(len(names)==len(set(names)),"unique official source members")
        for n,(size,h)in pins.items():
            m=t.getmember(n);need(m.isfile()and M(t.extractfile(m).read())==dict(bytes=size,sha256=h),"literal official source "+n)
        need(L(t.extractfile("package/package.json").read())["version"]=="0.188.0","exact official revision")
    return dict(archive=M(raw),files={n:dict(bytes=sz,sha256=h)for n,(sz,h)in sorted(pins.items())})
def main():
    a=argparse.ArgumentParser()
    a.add_argument("kind",choices=["node","types","native-compile","native-host","official","tar"])
    a.add_argument("stdout",type=Path);a.add_argument("--stderr",type=Path);a.add_argument("--rc",type=int,default=0);a.add_argument("--mode",choices=list(STATUS),default="red");a.add_argument("--prior",type=Path);a.add_argument("--out",type=Path)
    x=a.parse_args();b=x.stdout.read_bytes();err=x.stderr.read_bytes()if x.stderr else b"";p=L(x.prior.read_bytes())if x.prior else None
    if x.kind=="node":need(not err,"focused actual Node stderr");r=node(b,x.rc,x.mode,p)
    elif x.kind=="types":need(not err,"strict actual stderr");r=types(b,x.rc,x.mode)
    elif x.kind=="native-compile":r=native_compile(b,err,x.rc)
    elif x.kind=="native-host":r=native_host(b,err,x.rc,x.mode)
    elif x.kind=="official":need(not err,"official actual stderr");r=official(b,x.rc)
    else:r=verify_tar(b)
    text=json.dumps(r,sort_keys=True,indent=2)+"\n"
    if x.out:need(not x.out.exists(),"do not replace actual receipt");x.out.write_text(text)
    else:print(text,end="")
if __name__=="__main__":main()
