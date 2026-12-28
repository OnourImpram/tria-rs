#!/usr/bin/env python3
"""R89 independent authored ordinary PCD wire and exact actual classifiers."""
import argparse,hashlib,json,math,re,struct
from pathlib import Path

def need(x,m):
    if not x:raise ValueError(m)
def pair(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def unique(ps):
    d={}
    for k,v in ps:need(k not in d,"duplicate field "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def fnv(b):
    h=0xcbf29ce484222325
    for x in b:h=((h^x)*0x100000001b3)&0xffffffffffffffff
    return f"{h:016x}"
ROWS=(((-0.,0.,.25),(-0.,2.,-1.),0x0080ff),((.75,-.5,.25),(1.,0.,-0.),0xff7f01),((-0.,0.,.25),(0.,0.,0.),0x1140f0),((-.5,.75,.25),(.25,.5,.75),0x010203))
def header(n,colored,mode="binary"):
    tail=(" rgb"," 4"," U"," 1")if colored else ("","","","")
    return ("# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z"+tail[0]+"\nSIZE 4 4 4 4 4 4"+tail[1]+"\nTYPE F F F F F F"+tail[2]+"\nCOUNT 1 1 1 1 1 1"+tail[3]+f"\nWIDTH {n}\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS {n}\nDATA {mode}\n").encode()
def wire(rows,colored):
    return header(len(rows),colored)+b"".join(struct.pack("<6f",*p,*n)+(struct.pack("<I",rgb)if colored else b"")for p,n,rgb in rows)
EDIT=list(ROWS);EDIT[1]=((.5,-.5,.25),ROWS[1][1],ROWS[1][2])
LATTICE=[((float(i),0.,.25),(0.,0.,1.),(i<<16)|((255-i)<<8)|((53*i)%256))for i in range(256)]
WIRE=dict(colored=wire(ROWS,True),plain=wire(ROWS,False),edited=wire(EDIT,True),lattice=wire(LATTICE,True))
def compressed():
    body=WIRE["colored"][len(header(4,True)):]
    cols=b"".join(body[28*r+4*f:28*r+4*f+4]for f in range(7)for r in range(4))
    encoded=b"".join(bytes([len(cols[i:i+32])-1])+cols[i:i+32]for i in range(0,len(cols),32))
    need(len(cols)==112 and len(encoded)==116,"literal LZF field-major source")
    return header(4,True,"binary_compressed")+struct.pack("<II",len(encoded),len(cols))+encoded
WIRE["compressedInput"]=compressed()
GOLD={k:pair(b)for k,b in WIRE.items()}
need(GOLD==dict(colored=dict(bytes=297,sha256="c3023ddd23f641b3aa8c3eb3f5bc9efd7d5f94976ff4a4576262f87c577a13e8"),plain=dict(bytes=271,sha256="50c2da6011ab48bd95ecc66e081045c158053fbb53e253d40c4a7595e81af1d0"),edited=dict(bytes=297,sha256="3f0629b32401337d70ad66bb2aab6545eb693659cac3bc08cefe79ba492d0fa0"),lattice=dict(bytes=7357,sha256="db3e886c2beb1f7fb717fd407668670dd14228d3fffdf3754558793fbb02558b"),compressedInput=dict(bytes=320,sha256="402d02d07ab54b8e3b741d1f9a619216aed79444193defd65644e0caea08a851")),"independent literal five complete wire digests")
MAX=dict(bytes=7000195,sha256="633526cceb09a01b008cbbac9efe00b2d68c5c8e7789c8faf6d996f87b697283",fnv="3651dc1c15e29344")
def max_oracle():
    b=header(250000,True)+struct.pack("<6fI",-0.,0.,.25,-0.,0.,1.,0x0080ff)*250000
    need({**pair(b),"fnv":fnv(b)}==MAX,"all complete 250k maximum represented records")
    return MAX
def hbytes(s):
    need(re.fullmatch("[0-9a-f]*",s)and len(s)%2==0,"literal lowercase complete hex")
    return bytes.fromhex(s)
def floats(b):return struct.unpack("<"+"f"*(len(b)//4),b)
def packed3(which):
    return b"".join(struct.pack("<3f",*(row[which]))for row in ROWS)
def linear(c):
    s=c/255
    return s/12.92 if s<=.04045 else ((s+.055)/1.055)**2.4
def validate_packet(b):
    need(len(b)==228 and struct.unpack_from("<5I",b)==(1,2,4,4,4),"exact point attributes packet header and length")
    need(b[20:68]==packed3(0)and b[68:116]==packed3(1)and b[116:148]==bytes(32)and b[212:228]==struct.pack("<4I",0,1,2,3),"full signed-zero position/normal/UV/identity index packet")
    colors=floats(b[148:212])
    need(all(abs(colors[i*4+j]-linear((ROWS[i][2]>>shift)&255))<1e-6 for i in range(4)for j,shift in enumerate((16,8,0)))and all(colors[i*4+3]==1 for i in range(4)),"complete represented linear RGB lattice and alpha")
    return pair(b)
def validate_glb(b):
    need(len(b)>24 and struct.unpack_from("<4sII",b)==(b"glTF",2,len(b)),"complete GLB header")
    jl,jt=struct.unpack_from("<II",b,12);need(jt==0x4e4f534a and 20+jl+8<=len(b),"exact JSON chunk")
    doc=load(b[20:20+jl]);bl,bt=struct.unpack_from("<II",b,20+jl)
    need(bt==0x004e4942 and 28+jl+bl==len(b),"exact binary chunk")
    need(any(p.get("mode",4)==0 for mesh in doc["meshes"]for p in mesh["primitives"]),"same local PointList GLB")
    return pair(b)
def validate_frame(b):
    need(len(b)==96*80*4 and any(x>40 for i,x in enumerate(b)if i%4!=3),"complete visible 96x80 CPU RGBA")
    return pair(b)
def validate_depth(b):
    need(len(b)==96*80*4,"complete depth bytes")
    d=floats(b);need(all(math.isfinite(v)and 0<=v<=1 for v in d)and any(v<1 for v in d),"finite covered normalized depth")
    return pair(b)
def validate_mesh_exports(d):
    ply,stl,obj=(hbytes(d[k])for k in ("ply","stl","obj"))
    need(ply.startswith(b"ply\nformat binary_little_endian 1.0\n")and b"end_header\n"in ply,"existing binary PLY")
    need(len(stl)==684 and struct.unpack_from("<I",stl,80)[0]==12,"existing complete binary STL cube")
    need(obj.startswith(b"# Tria.rs\n")and sum(x.startswith(b"f ")for x in obj.splitlines())==12,"existing ordered OBJ cube")
def words(s,tag):
    rows=[]
    for l in s.splitlines():
        if l.startswith(tag+" "):
            fields=[x.split("=",1)for x in l.removeprefix(tag+" ").split()]
            need(all(len(x)==2 for x in fields),"raw field syntax");rows.append(unique(fields))
    need(len(rows)==len({r["case"]for r in rows}),"unique native cases")
    return {r["case"]:r for r in rows}
CORE_HEALTHY=("r89_pcd_export_native_existing_import_wire","r89_pcd_export_native_existing_mesh_exports")
CORE_DESIRED=("r89_pcd_export_native_wire_roundtrip_and_lattice","r89_pcd_export_native_typed_loss_and_caps","r89_pcd_export_native_exact_250000_boundary")
RAW_HEALTHY=("r89_pcd_export_raw_existing_import_and_scene",)
RAW_DESIRED=("r89_pcd_export_raw_local_owned_roundtrip","r89_pcd_export_raw_typed_atomic_denials")
def native_missing(stdout,stderr,rc,lane):
    need(rc==101 and not stdout.strip(),"actual sole compile-time missing API")
    errs=re.findall(r"(?m)^error\[(E\d{4})\]: (.+)$",stderr)
    if lane=="core":
        need(errs==[("E0432","unresolved import `tria_geometry::to_pcd_bounded`")],"exact missing native writer")
        file,span="r89_pcd_export.rs","2:20"
        crate="tria-geometry"
    else:
        need(errs==[("E0599","no method named `export_geometry_pcd` found for reference `&TriaEngine` in the current scope")],"exact missing raw writer")
        file,span="r89_pcd_export_tests.rs","10:7"
        crate="tria-wasm"
    loc=re.findall(r"(?m)^\s*--> [^\n]*"+re.escape(file)+r":(\d+:\d+)\s*$",stderr)
    need(loc==[span],"exact primary span for missing writer")
    need(not any(l.startswith("error:")and f"could not compile `{crate}`"not in l for l in stderr.splitlines()),"no other unnumbered compiler error")
    return dict(lane=lane,phase="old-missing",diagnostics=errs,span=span)
def native(stdout,stderr,rc,lane,phase):
    need(rc==0 and not re.search(r"(?m)^error",stderr),"actual completed native tests")
    expected={"core-healthy":CORE_HEALTHY,"core-desired":CORE_DESIRED,"raw-old":RAW_HEALTHY,"raw-current":RAW_HEALTHY+RAW_DESIRED}[lane]
    names=re.findall(r"(?m)^test (?:[^\n ]+::)?(r89_pcd_export_(?:native|raw)_[a-z0-9_]+) \.\.\. ok$",stdout)
    need(len(names)==len(expected)and set(names)==set(expected),"exact completed native names")
    need(re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",stdout)==[str(len(expected))],"native exact pass count")
    rows=words(stdout,"R89_PCD_EXPORT_"+("CORE"if lane.startswith("core")else"RAW"));need(len(rows)==len(expected),"one complete actual marker per test")
    if lane=="core-healthy":
        need(rows["healthy-pcd"]==dict(case="healthy-pcd",colored=WIRE["colored"].hex(),plain=WIRE["plain"].hex(),compressed=WIRE["compressedInput"].hex(),exact_order="true",authored_normals="true",rgb_lattice="true"),"all independent old literal PCD wire controls")
        d=rows["healthy-mesh"];need(set(d)=={"case","ply","stl","obj","roundtrip"}and d["roundtrip"]=="true","healthy ordinary file controls");validate_mesh_exports(d)
    if lane=="core-desired":
        need(rows["roundtrip"]==dict(case="roundtrip",colored=WIRE["colored"].hex(),plain=WIRE["plain"].hex(),lattice=WIRE["lattice"].hex(),lattice_entries="256",source_unchanged="true",owned="true",complete_roundtrip="true"),"exact actual complete native file bytes and full lattice")
        need(rows["denials"]==dict(case="denials",lossy="20",empty="1",caps="3",nonfinite_constructor="true",immutable="true"),"exact native typed loss/cap/finite denial")
        need(rows["boundary"]==dict(case="boundary",points="250000",over="250001",bytes="7000195",one_under="7000194",fnv=max_oracle()["fnv"],whole_wire_exact="true"),"all boundary record bytes")
    if lane.startswith("raw"):
        d=rows["healthy"];need(set(d)=={"case","wire","packet","ply","obj","frame","depth","glb","clone","stl_denied"}and d["wire"]==WIRE["colored"].hex()and d["clone"]==d["stl_denied"]=="true","actual native raw healthy controls")
        validate_packet(hbytes(d["packet"]));validate_glb(hbytes(d["glb"]));validate_frame(hbytes(d["frame"]));validate_depth(hbytes(d["depth"]))
        need(hbytes(d["ply"]).startswith(b"ply\nformat binary_little_endian 1.0\n")and sum(x.startswith(b"p ")for x in hbytes(d["obj"]).splitlines())==4,"complete retained PLY/OBJ")
        if lane=="raw-current":
            need(rows["owned"]==dict(case="owned",colored=WIRE["colored"].hex(),plain=WIRE["plain"].hex(),edited=WIRE["edited"].hex(),local="true",immutable="true",copied="true",reopened="true"),"exact current raw export ownership and wire")
            need(rows["denials"]==dict(case="denials",lossy="4",caps="3",stale="2",exact_errors="true",immutable="true",no_id_consumed="true"),"exact raw typed and stale denials")
    return dict(lane=lane,phase=phase,passed=len(names),names=sorted(names),rows=rows,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
ENTRIES=("CPU","GPU-capable CPU")
CASES=("healthy","owned","caps","denials")
TITLES=("existing PCD and ordinary mesh export controls","owned local binary PCD and clone range","exact complete color lattice and byte caps","typed lossy inputs and hostile primitive denials")
def markers(text,tag):
    out=[]
    for l in text.splitlines():
        if l.startswith("# "):l=l[2:]
        if l.startswith(tag+" "):out.append(load(l[len(tag)+1:]))
    return out
def web(stdout,stderr,rc,phase):
    old=phase=="old"
    need(not stderr and rc==(1 if old else 0),"actual Node stderr and exact exit")
    rows=list(re.finditer(r"(?m)^(ok|not ok) (\d+) - ((?:CPU|GPU-capable CPU): R89 .+)$",stdout))
    names=[entry+": R89 "+title for entry in ENTRIES for title in TITLES]
    need([(int(m[2]),m[3])for m in rows]==list(enumerate(names,1))and [m[1]for m in rows]==(["ok","not ok","not ok","not ok"]*2 if old else ["ok"]*8),"all exact eight named actual TAP cases")
    need(re.findall(r"(?m)^1\.\.(\d+)$",stdout)==["8"],"exact TAP plan")
    for k,v in (("tests",8),("suites",0),("pass",2 if old else 8),("fail",6 if old else 0),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"(?m)^# "+k+r" (\d+)$",stdout)==[str(v)],"exact TAP counts "+k)
    ms=markers(stdout,"R89_PCD_EXPORT_WEB");need(len(ms)==8,"all8 actual raw Web markers")
    for i,(entry,kind) in enumerate((e,k)for e in ENTRIES for k in CASES):
        a=ms[i];control=a["control"];need(a["gold"]==GOLD and control==ms[0]["control"],"independent all five gold and cross-route exact healthy digests")
        b=dict(entry=entry,case=kind,gold=GOLD,control=control)
        if kind=="healthy":
            need(set(a)==set(b)|{"rawEqual","cloneExact","stlDenied","wire","packet","ply","obj","frame","glb"},"healthy complete marker schema")
            need(all(a[k]is True for k in ("rawEqual","cloneExact","stlDenied")) and a["wire"]==dict(colored=WIRE["colored"].hex(),plain=WIRE["plain"].hex(),compressed=WIRE["compressedInput"].hex()),"exact complete healthy input wires")
            need(control==dict(packet=validate_packet(hbytes(a["packet"])),glb=validate_glb(hbytes(a["glb"])),frame=validate_frame(hbytes(a["frame"])),ply=pair(hbytes(a["ply"])),obj=pair(hbytes(a["obj"]))),"literal actual packet, GLB, RGBA and prior wire digests")
            need(hbytes(a["ply"]).startswith(b"ply\nformat binary_little_endian 1.0\n")and sum(x.startswith(b"p ")for x in hbytes(a["obj"]).splitlines())==4,"prior Web mesh export exact")
        elif old:
            need(a==dict(entry=entry,case=kind+"-absent",gold=GOLD,control=control,types=["undefined","undefined"],errorClass="TypeError",unchanged=True),"actual absent wrapper and raw only")
            block=stdout[rows[i].end():rows[i+1].start()if i+1<len(rows)else len(stdout)]
            for tag,value in (("error","R89_PCD_EXPORT_REQUIRED "+kind),("failureType","testCodeFailure"),("name","AssertionError"),("code","ERR_ASSERTION")):
                need(len(re.findall(r"(?m)^[ \t]+"+tag+r": ['\"]?"+re.escape(value)+r"['\"]?[ \t]*$",block))==1,"exact intentional old terminal "+kind+" "+tag)
        elif kind=="owned":
            need(a==dict(**b,wire=dict(colored=WIRE["colored"].hex(),edited=WIRE["edited"].hex()),owned=True,immutable=True,rawExact=True,clone=True,reopened=True,retiredCopy=True),"complete current authored local wire and ownership")
        elif kind=="caps":
            need(a==dict(**b,plain=WIRE["plain"].hex(),lattice=WIRE["lattice"].hex(),latticeEntries=256,exactCaps=3,oneUnder=3,rawExact=True,unchanged=True),"all256 exact color lattice and complete caps")
        else:
            need(a==dict(**b,lossy=11,invalidJs=14,coercions=0,rawCalls=0,stale=2,rawDenials=3,unchanged=True,noIdConsumed=True),"all hostile/lossy/stale atomic denied")
    return dict(phase=phase,passed=2 if old else 8,failed=6 if old else 0,names=names,markers=ms,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def types(stdout,stderr,rc,phase):
    old=phase=="old";need(not stderr and rc==(2 if old else 0),"exact TypeScript exit")
    if old:
        lines=[l for l in stdout.splitlines() if l.strip()]
        need(len(lines)==2,"sole two missing type methods")
        for l,span in zip(lines,("5,39","6,40")):
            need(re.fullmatch(r"[^\n]*r89-pcd-export\.types\.ts\("+span+r"\): error TS2339: Property 'exportPcd' does not exist on type 'Geometries'\.",l) is not None,"exact absent type method/line/column")
    else:need(not stdout.strip(),"actual corrected strict noEmit")
    return dict(phase=phase,diagnostics=2 if old else 0,exit=rc,stdout=pair(stdout.encode()))
def official(stdout,stderr,rc):
    need(rc==0 and not stderr,"actual r188 positive parser-only terminal")
    ms=markers(stdout,"R89_PCD_EXPORT_OFFICIAL");need(len(ms)==1,"one complete official positive marker")
    m=ms[0];need(m["revision"]==188 and m["scope"]=="positive binary PCD parser only; ordered F32 positions and authored normals, optional linear RGB; no exporter, alpha or renderer parity","exact scoped r188 claim")
    need([x["case"]for x in m["results"]]==["plain","colored"],"exact two genuine positive parser cases")
    for r in m["results"]:
        need(set(r)=={"case","wire","positions","normals","linearRgb","nonIndexed"}and r["wire"]==WIRE[r["case"]].hex()and hbytes(r["positions"])==packed3(0)and hbytes(r["normals"])==packed3(1)and r["nonIndexed"]is True,"complete independent positive wire and represented arrays")
        if r["case"]=="plain":need(r["linearRgb"]is None,"no implicit color")
        else:
            c=r["linearRgb"];need(len(c)==12 and all(math.isfinite(c[i*3+j])and abs(c[i*3+j]-linear((ROWS[i][2]>>shift)&255))<1e-6 for i in range(4)for j,shift in enumerate((16,8,0))),"actual official positive linear RGB scoped numeric comparison")
    return dict(status="PASS",sourceOnlyExporterClaim=False,actualParserPositive=m,stdout=pair(stdout.encode()))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("lane",choices=("core-healthy","core-desired","core-missing","raw-old","raw-current","raw-missing","web","types","official"));p.add_argument("--phase",choices=("old","corrected"),default="old");p.add_argument("--stdout",type=Path,required=True);p.add_argument("--stderr",type=Path,required=True);p.add_argument("--exit",type=int,required=True);a=p.parse_args()
    o,e,c=a.stdout.read_text(),a.stderr.read_text(),a.exit
    if a.lane.endswith("-missing"):r=native_missing(o,e,c,a.lane.split("-")[0])
    elif a.lane.startswith(("core-","raw-")):r=native(o,e,c,a.lane,a.phase)
    elif a.lane=="web":r=web(o,e,c,a.phase)
    elif a.lane=="types":r=types(o,e,c,a.phase)
    else:r=official(o,e,c)
    print(json.dumps(r,sort_keys=True,indent=2))
