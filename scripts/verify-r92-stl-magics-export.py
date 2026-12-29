#!/usr/bin/env python3
"""Independent R92 Magics STL wire oracle and exact old/current reporter guards."""
import argparse,hashlib,io,json,math,re,struct,tarfile
from pathlib import Path
def need(v,m):
    if not v:raise ValueError(m)
def pair(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,"duplicate field "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def unhex(s):
    need(isinstance(s,str)and len(s)%2==0 and re.fullmatch("[0-9a-f]*",s),"literal complete raw hex")
    return bytes.fromhex(s)
def fnv(b):
    h=0xcbf29ce484222325
    for x in b:h=((h^x)*0x100000001b3)&0xffffffffffffffff
    return f"{h:016x}"
F=((0,0,0,1,0,0,0,1,0),(1,0,0,1,1,0,0,1,0),(2,0,0,3,0,0,2,1,0));A=(13,97,222,173);W=(31,0x8000,0x7623);E=(*F[:2],(2,0,0,3.25,0,0,2,1,0))
def wire(faces,words,rgba):
    h=bytearray(80);h[:14]=b"Tria.rs binary"
    if rgba is not None:h[14:24]=b"COLOR="+bytes(rgba)
    return bytes(h)+struct.pack("<I",len(faces))+b"".join(struct.pack("<12fH",0,0,1,*p,w)for p,w in zip(faces,words,strict=True))
LAYOUTS=dict(colored=(F,W,A),transparent=(F[:2],(31,0x7623),(0,0,0,0)),repeated=((*F,F[1]),(31,0x8000,0x7623,0x8000),A),edited=(E,W,A),lattice=((F[0],)*32,tuple(i|((31-i)<<5)|(((i*7)%32)<<10)for i in range(32)),(0,0,0,255)))
WIRE={k:wire(*v)for k,v in LAYOUTS.items()};GOLD={k:pair(v)for k,v in WIRE.items()}
need(GOLD==dict(colored=dict(bytes=234,sha256="f4315b61d112ff3cbe604409c34e51e698e2fe22090ea0e04137efc9cb3ee50f"),transparent=dict(bytes=184,sha256="1335d2fba97a5beb2048be2f2b49426061c08480e06f00f8c568f853a5398136"),repeated=dict(bytes=284,sha256="2f9eb6828925135c9fcc094bbbb94f772f1defb4bb3e2b1f7ea839862970ccab"),edited=dict(bytes=234,sha256="bef677eadc6594fec2f7a54a9326b8effc4b76a211b19c6f7c7350b785726f4c"),lattice=dict(bytes=1684,sha256="ce9fcf4ab8f2060a626a35e5bff7e4378a888442942f11a9a355488a2f1dbef8")),"five complete authored wire exact digests")
def legacy_wire(faces):
    need(len(faces) in (2,3) and faces[1]==F[1],"literal selected legacy faces")
    b=bytearray(wire(faces,(0,)*len(faces),None))
    need(b[138:142]==bytes(4),"literal old Y zero word location")
    b[141]=128
    return bytes(b)
need(pair(legacy_wire(F))==dict(bytes=234,sha256="985b5902c528ce54249d4e97239236d384076b6634c8a9bd4c4f23250c18e259") and pair(legacy_wire(F[:2]))==dict(bytes=184,sha256="01ab8d1ee2bded1b424f3b396656c8b6b8b98c564c2d484a6899a9f0d7a275eb"),"exact actual legacy signed-zero wire")
def maximum():
    b=bytearray(wire((F[0],),(31,),(0,0,0,255)));record=bytes(b[84:]);b[80:84]=struct.pack("<I",167770);b.extend(record*167769)
    p=dict(**pair(b),fnv=fnv(b));need(p==dict(bytes=8388584,sha256="664833fa84931f081476026ff3a780bf2befd6021405b03b1beb2abef624411b",fnv="c009e25bc1a00b1d"),"complete boundary independent wire")
    return p
def values(b):need(len(b)%4==0,"whole floats");return struct.unpack("<"+"f"*(len(b)//4),b)
def linear(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def rgb(w,rgba):
    x=tuple(t/255 for t in rgba[:3])if w&0x8000 else ((w&31)/31,((w>>5)&31)/31,((w>>10)&31)/31)
    return tuple(map(linear,x))
def check_colors(cs,words=W,rgba=A,alpha=True):
    stride=4 if alpha else 3;need(len(cs)==len(words)*3*stride,"complete color array extent")
    for i,w in enumerate(words):
        for j in range(3):
            row=cs[stride*(3*i+j):stride*(3*i+j+1)]
            need(all(math.isfinite(v)and abs(v-t)<1e-6 for v,t in zip(row[:3],rgb(w,rgba),strict=True)),"independent linear RGB")
            if alpha:need(row[3]==struct.unpack("<f",struct.pack("<f",rgba[3]/255))[0],"literal alpha8 represented")
def validate_packet(b):
    need(len(b)==488 and struct.unpack_from("<5I",b)==(1,0,9,9,4),"exact triangle color packet extent and header")
    need(values(b[20:128])==sum(F,()) and b[128:236]==struct.pack("<27f",*((0,0,1)*3+(0,-0.0,1)*3+(0,0,1)*3)) and b[236:308]==bytes(72)and struct.unpack("<9I",b[452:])==tuple(range(9)),"exact stored positions/normals/UV/indices")
    check_colors(values(b[308:452]))
def validate_glb(b):
    need(len(b)>28 and struct.unpack_from("<4sII",b)==(b"glTF",2,len(b)),"whole GLB header")
    jl,jt=struct.unpack_from("<II",b,12);need(jt==0x4e4f534a and 28+jl<=len(b),"whole JSON chunk");d=load(b[20:20+jl])
    bl,bt=struct.unpack_from("<II",b,20+jl);need(bt==0x004e4942 and 28+jl+bl==len(b),"whole BIN chunk")
    n,=[n for n in d["nodes"]if n.get("name")=="Magics facets"];p=d["meshes"][n["mesh"]]["primitives"][0];need(p.get("mode",4)==4,"triangle GLB scope")
    def access(i,width,kind):
        a=d["accessors"][i];v=d["bufferViews"][a["bufferView"]];size=struct.calcsize("<"+kind);start=28+jl+v.get("byteOffset",0)+a.get("byteOffset",0);stride=v.get("byteStride",size*width);end=start+(a["count"]-1)*stride+size*width
        need(a["count"]==9 and v.get("buffer",0)==0 and end<=28+jl+v.get("byteOffset",0)+v["byteLength"]<=len(b),"bounded full accessor extent")
        return tuple(x for j in range(a["count"])for x in struct.unpack_from("<"+kind*width,b,start+j*stride))
    need(access(p["attributes"]["POSITION"],3,"f")==sum(F,()),"complete GLB ordered positions")
    c=p["attributes"]["COLOR_0"];need(d["accessors"][c]["type"]=="VEC4","complete retained GLB RGBA");check_colors(access(c,4,"f"))
    ix=d["accessors"][p["indices"]]["componentType"];need(ix in (5123,5125)and access(p["indices"],1,"H"if ix==5123 else"I")==tuple(range(9)),"complete triangle index accessor")
def validate_frame(b,w,h):
    need(len(b)==w*h*4 and any(v>40 for i,v in enumerate(b)if i%4!=3),"complete visible CPU RGBA")
def validate_ply(b):need(b.startswith(b"ply\nformat binary_little_endian 1.0\n")and b"end_header\n"in b,"existing complete binary PLY")
def native_words(stdout,tag):
    out=[]
    for line in stdout.splitlines():
        if line.startswith(tag+" "):
            fields=[v.split("=",1)for v in line.removeprefix(tag+" ").split()];need(all(len(x)==2 for x in fields),"native marker syntax");out.append(unique(fields))
    need(len(out)==len({x["case"]for x in out}),"unique native marker cases")
    return {x["case"]:x for x in out}
CORE_HEALTHY=("r92_stl_magics_native_existing_colored_import",)
CORE_DESIRED=("r92_stl_magics_native_owned_exact_wire","r92_stl_magics_native_typed_atomic_denials","r92_stl_magics_native_complete_extent_and_stored_vertices")
RAW_HEALTHY=("r92_stl_magics_raw_existing_import_and_legacy",)
RAW_DESIRED=("r92_stl_magics_raw_owned_roundtrip","r92_stl_magics_raw_exact_atomic_denials")
def native(stdout,stderr,rc,lane):
    need(rc==0 and not re.search(r"(?m)^error",stderr)and not re.search(r"(?m)^thread .* panicked at ",stdout+"\n"+stderr),"actual all successful native records")
    expect={"core-healthy":CORE_HEALTHY,"core-desired":CORE_DESIRED,"raw-old":RAW_HEALTHY,"raw-current":RAW_HEALTHY+RAW_DESIRED}[lane]
    names=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*(r92_stl_magics_(?:native|raw)_[a-z0-9_]+) \.\.\. ok$",stdout)
    need(len(names)==len(expect)and set(names)==set(expect)and re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured;",stdout)==[str(len(expect))],"exact current native names/count")
    d=native_words(stdout,"R92_STL_MAGICS_"+("CORE"if lane.startswith("core")else"RAW"));need(len(d)==len(expect),"exact one complete marker per native test")
    if lane=="core-healthy":
        need(d["healthy"]==dict(case="healthy",colored=WIRE["colored"].hex(),transparent=WIRE["transparent"].hex(),legacy=legacy_wire(F).hex(),alpha_zero_rgb="true",old_bounded_denied="true",ply_retained="true"),"all independent old native raw")
    if lane=="core-desired":
        need(d["owned"]==dict(case="owned",**{k:WIRE[k].hex()for k in ("colored","transparent","lattice")},defaultrepeat=WIRE["repeated"].hex(),lattice_entries="32",owned="true",immutable="true",exact_caps="4"),"literal current complete file and lattice")
        need(d["denials"]==dict(case="denials",lossy="21",empty="1",caps="2",immutable="true",exact_errors="true"),"exact native typed losses")
        need(d["boundary"]==dict(case="boundary",facets="167770",bytes="8388584",over="167771",fnv=maximum()["fnv"],stored="250000",over_stored="250001",complete="true"),"literal current limits")
    if lane.startswith("raw"):
        x=d["healthy"];need(set(x)=={"case","colored","transparent","packet","ply","frame","depth","glb","clone","old_stl_denied"} and x["colored"]==WIRE["colored"].hex()and x["transparent"]==WIRE["transparent"].hex()and x["clone"]==x["old_stl_denied"]=="true","complete raw healthy literal")
        validate_packet(unhex(x["packet"]));validate_ply(unhex(x["ply"]));validate_frame(unhex(x["frame"]),96,80);validate_glb(unhex(x["glb"]))
        depth=values(unhex(x["depth"]));need(len(depth)==96*80 and all(math.isfinite(v)and 0<=v<=1 for v in depth)and any(v<1 for v in depth),"complete normalized depth")
        if lane=="raw-current":
            need(d["owned"]==dict(case="owned",**{k:WIRE[k].hex()for k in ("colored","transparent","edited")},immutable="true",owned="true",reopened="true",clone="true"),"exact current raw owned output")
            need(d["denials"]==dict(case="denials",lossy="5",caps="3",stale="2",exact_errors="true",unchanged="true",no_id_consumed="true"),"exact raw denials")
    return dict(lane=lane,passed=len(names),names=sorted(names),rows=d,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def missing(stdout,stderr,rc,lane):
    # Capture complete cargo JSON with message-format=json; accept only a single
    # exact primary compiler error and source span, not a generic build failure.
    need(rc==101 and stdout.strip(),"actual old missing compile status")
    msgs=[load(l)for l in stdout.splitlines()if l]
    errors=[x["message"]for x in msgs if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    want=("E0432","unresolved import `tria_geometry::to_stl_magics_bounded`","crates/tria-geometry/tests/r92_stl_magics_export.rs",2,"use tria_geometry::to_stl_magics_bounded;","tria_geometry::to_stl_magics_bounded")if lane=="core"else("E0599","no method named `export_geometry_stl_magics` found for reference `&TriaEngine` in the current scope","src/geometry/r92_stl_magics_export_tests.rs",7,"    e.export_geometry_stl_magics(id,cap)","export_geometry_stl_magics")
    code,msg,path,line,source,token=want;need(len(errors)==1 and errors[0]["code"]["code"]==code and errors[0]["message"]==msg,"sole exact missing API diagnostic")
    primary=[s for s in errors[0]["spans"]if s["is_primary"]];need(len(primary)==1,"sole primary source diagnostic")
    s=primary[0];need(s["file_name"].endswith(path)and s["line_start"]==s["line_end"]==line and len(s["text"])==1 and s["text"][0]["text"]==source and source[s["column_start"]-1:s["column_end"]-1]==token and s["byte_end"]-s["byte_start"]==len(token),"exact original primary source line and byte span")
    need(not any(l.startswith("error:")and "could not compile"not in l for l in stderr.splitlines()),"no unrelated build errors")
    need([x.get("success")for x in msgs if x.get("reason")=="build-finished"]==[False],"actual sole failed build terminal")
    return dict(lane=lane,phase="old-missing",diagnostic=errors[0],stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
ENTRIES=("CPU","GPU-capable CPU");CASES=("healthy","owned","caps","denials")
TITLES=("existing STL Magics colored import and legacy export","owned STL Magics local facet roundtrip and copy","exact STL Magics alpha default lattice and complete caps","typed STL Magics loss and hostile primitive denials")
def marked(stdout,tag,tap=False):
    prefix=("# "if tap else "")+tag+" ";return [load(l[len(prefix):])for l in stdout.splitlines()if l.startswith(prefix)]
def web(stdout,stderr,rc,phase,reporter="tap"):
    old=phase=="old";need(phase in ("old","corrected")and reporter in ("tap","spec") and not stderr and rc==(1 if old else 0),"actual scoped Web exit")
    names=[e+": R92 "+t for e in ENTRIES for t in TITLES];status=["ok","not ok","not ok","not ok"]*2 if old else["ok"]*8
    if reporter=="tap":
        matches=list(re.finditer(r"(?m)^(ok|not ok) (\d+) - (.+)$",stdout));need([(m[1],int(m[2]),m[3])for m in matches]==[(s,i,n)for i,(s,n)in enumerate(zip(status,names,strict=True),1)],"exact8 focused named TAP")
        need(re.findall(r"(?m)^1\.\.(\d+)$",stdout)==["8"],"exact TAP scope plan")
        for k,v in (("tests",8),("suites",0),("pass",2 if old else 8),("fail",6 if old else 0),("cancelled",0),("skipped",0),("todo",0)):
            need(re.findall(r"(?m)^# "+k+r" (\d+)$",stdout)==[str(v)],"exact TAP count "+k)
        if old:
            for i,m in enumerate(matches):
                if m[1]=="ok":continue
                b=stdout[m.end():matches[i+1].start()if i+1<len(matches)else len(stdout)];case=CASES[i%4]
                for k,v in (("error","R92_STL_MAGICS_REQUIRED "+case),("failureType","testCodeFailure"),("name","AssertionError"),("code","ERR_ASSERTION")):
                    need(len(re.findall(r"(?m)^[ \t]+"+k+r": ['\"]?"+re.escape(v)+r"['\"]?[ \t]*$",b))==1,"exact genuine old missing sentinel "+k)
    else:
        need(not old,"old proof uses focused TAP")
        observed=[m[1]for l in stdout.splitlines()if (m:=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",l))]
        need([n for n in observed if n in names]==names,"exact eight own success names; global verifier separately proves whole source suite")
    rows=marked(stdout,"R92_STL_MAGICS_WEB",reporter=="tap");need(len(rows)==8,"exact8 complete current/old marker rows")
    prior=None
    for i,entry in enumerate(ENTRIES):
        a=rows[4*i];keys={"entry","case","gold","control","wire","frame","glb","packet","ply","cloneExact","rawEqual","oldStlDenied"}
        need(set(a)==keys and a["entry"]==entry and a["case"]=="healthy"and a["gold"]==GOLD and a["wire"]=={k:WIRE[k].hex()for k in ("colored","transparent")}and a["cloneExact"]and a["rawEqual"]and a["oldStlDenied"],"exact healthy old/current full raw")
        for k in ("frame","glb","packet","ply"):need(pair(unhex(a[k]))==a["control"][k],"complete actual "+k+" digest")
        validate_frame(unhex(a["frame"]),48,40);validate_glb(unhex(a["glb"]));validate_packet(unhex(a["packet"]));validate_ply(unhex(a["ply"]))
        if prior is None:prior={k:v for k,v in a.items()if k!="entry"}
        else:need({k:v for k,v in a.items()if k!="entry"}==prior,"both CPU-capable entries exact healthy raw")
        common=dict(entry=entry,gold=GOLD,control=a["control"])
        for j,case in enumerate(CASES[1:],1):
            r=rows[4*i+j]
            if old:want=common|dict(case=case+"-absent",types=["undefined","undefined"],errorClass="TypeError",unchanged=True)
            elif case=="owned":want=common|dict(case=case,wire={k:WIRE[k].hex()for k in ("colored","edited")},owned=True,immutable=True,rawExact=True,clone=True,reopened=True,retiredCopy=True)
            elif case=="caps":want=common|dict(case=case,wire={k:WIRE[k].hex()for k in ("transparent","repeated","lattice")},latticeEntries=32,exactCaps=4,oneUnder=4,rawExact=True,unchanged=True)
            else:want=common|dict(case=case,lossy=9,invalidJs=14,coercions=0,rawCalls=0,stale=2,rawDenials=3,unchanged=True,noIdConsumed=True)
            need(r==want,"literal actual own scoped marker "+entry+" "+case)
    return dict(phase=phase,passed=2 if old else 8,failed=6 if old else 0,names=names,markers=rows,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def types(stdout,stderr,rc,phase):
    need(not stderr,"exact TS diagnostics transport")
    if phase=="old":
        need(rc==2,"actual strict missing declaration")
        rows=stdout.splitlines();need(len(rows)==2,"exact two positive missing declarations")
        for line,n,c in zip(rows,(5,6),(39,40),strict=True):
            need(re.fullmatch(r"(?:.*[/\\])?r92-stl-magics-export\.types\.ts\("+str(n)+","+str(c)+r"\): error TS2339: Property 'exportStlMagics' does not exist on type 'Geometries'\.",line),"exact missing public method diagnostic")
    else:need(rc==0 and not stdout,"actual corrected strict declarations")
    return dict(phase=phase,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()),exit=rc)
OFFICIAL_FILES={"package/examples/jsm/loaders/STLLoader.js":dict(bytes=10788,sha256="a07441b8cd812faf8049741fe5e95373b19547e4038694753dfec26fe230a7eb"),"package/build/three.module.js":dict(bytes=675006,sha256="39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),"package/build/three.core.js":dict(bytes=1500994,sha256="d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),"package/package.json":dict(bytes=3818,sha256="6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196")}
def official(stdout,stderr,rc,tar):
    need(rc==0 and not stderr and pair(tar)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"actual official positive and immutable tar")
    with tarfile.open(fileobj=io.BytesIO(tar),mode="r:gz")as t:
        names=t.getnames();need(len(names)==len(set(names)),"unique official source members")
        for n,p in OFFICIAL_FILES.items():need(names.count(n)==1 and t.getmember(n).isfile()and pair(t.extractfile(n).read())==p,"literal exact official member "+n)
    rows=marked(stdout,"R92_STL_MAGICS_OFFICIAL");need(len(rows)==1 and len(stdout.splitlines())==1,"one official positive marker")
    m=rows[0];need(set(m)=={"revision","scope","results"}and m["revision"]==188 and m["scope"]=="positive Magics-style binary STL parser only; exact ordered positions/normals, scoped sRGB to linear RGB and global alpha; no exporter, other conventions or renderer parity","narrow official actual claim")
    need([r["case"]for r in m["results"]]==["colored","transparent"],"two exact positive cases")
    for r in m["results"]:
        f,w,a=LAYOUTS[r["case"]];need(set(r)=={"case","wire","positions","normals","linearRgb","alpha","nonIndexed"}and r["wire"]==WIRE[r["case"]].hex()and r["positions"]==list(sum(f,()))and r["normals"]==[0,0,1]*(3*len(f))and r["alpha"]==a[3]/255 and r["nonIndexed"],"all official positive positions/normals and alpha")
        check_colors(r["linearRgb"],w,a,False)
    return dict(actual=m,source=dict(tar=pair(tar),members=OFFICIAL_FILES),stdout=pair(stdout.encode()))
def main():
    p=argparse.ArgumentParser();p.add_argument("lane",choices=("core-healthy","core-desired","core-missing","raw-old","raw-current","raw-missing","web","types","official","gold"));p.add_argument("--phase",choices=("old","corrected"),default="old");p.add_argument("--reporter",choices=("tap","spec"),default="tap")
    for n in ("stdout","stderr","exit","tar"):p.add_argument("--"+n,type=Path)
    a=p.parse_args()
    if a.lane=="gold":v=dict(gold=GOLD,maximum=maximum())
    else:
        s,e,rc=a.stdout.read_text(),a.stderr.read_text(),int(a.exit.read_text())
        if a.lane.endswith("-missing"):v=missing(s,e,rc,a.lane.split("-")[0])
        elif a.lane.startswith(("core-","raw-")):v=native(s,e,rc,a.lane)
        elif a.lane=="web":v=web(s,e,rc,a.phase,a.reporter)
        elif a.lane=="types":v=types(s,e,rc,a.phase)
        else:v=official(s,e,rc,a.tar.read_bytes())
    print(json.dumps(v,sort_keys=True,indent=2))
if __name__=="__main__":main()
