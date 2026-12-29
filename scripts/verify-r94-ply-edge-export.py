#!/usr/bin/env python3
"""Strict R94 test-first PLY edge export raw evidence guard, no product runtime."""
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
HERE=Path(__file__).resolve().parent
RAW=(HERE/"r94-ply-edge-export-expected.json").read_bytes()
need(pair(RAW)==dict(bytes=7143,sha256="9d83d134856effe2a62e37eb54b4d5870b6eff355af2a611f1fbac444a3687fc"),"exact independent wire and packet oracle")
Q=load(RAW)
WIRE={k:v["hex"]for k,v in Q["wires"].items()}
GOLD={k:{z:v[z]for z in ("bytes","sha256")}for k,v in Q["wires"].items()}
for k,v in WIRE.items():need(pair(unhex(v))==GOLD[k],"each complete authored wire")
def packet(color,edit=False):return unhex(Q["packets"]["edited"if edit else"colored"if color else"plain"]["hex"])
def values(b):
    need(len(b)%4==0,"complete f32 array");return struct.unpack("<"+"f"*(len(b)//4),b)
def frame(b,w,h):need(len(b)==w*h*4 and any(v>40 for i,v in enumerate(b)if i%4!=3),"complete visible CPU RGBA")
def glb(b):
    need(len(b)>28 and struct.unpack_from("<4sII",b)==(b"glTF",2,len(b)),"whole GLB header")
    jl,jt=struct.unpack_from("<II",b,12);need(jt==0x4e4f534a and 28+jl<=len(b),"complete GLB JSON");j=load(b[20:20+jl])
    bl,bt=struct.unpack_from("<II",b,20+jl);need(bt==0x004e4942 and 28+jl+bl==len(b),"complete GLB BIN")
    data=b[28+jl:];n,=[n for n in j["nodes"]if n.get("name")=="PLY edge graph"]
    p,=j["meshes"][n["mesh"]]["primitives"];need(p["mode"]==1,"GLB LineList topology")
    def get(i,count,width,fmt,ctype):
        a=j["accessors"][i];v=j["bufferViews"][a["bufferView"]];s=struct.calcsize("<"+fmt)
        start=v.get("byteOffset",0)+a.get("byteOffset",0);stride=v.get("byteStride",s*width)
        need(a["count"]==count and a["componentType"]==ctype and v.get("buffer",0)==0 and start+(count-1)*stride+s*width<=v.get("byteOffset",0)+v["byteLength"]<=len(data),"complete GLB accessor extent")
        return b"".join(data[start+k*stride:start+k*stride+s*width]for k in range(count))
    q=packet(True);attrs=p["attributes"]
    need(get(attrs["POSITION"],5,3,"f",5126)==q[20:80],"all GLB positions including unused row and signed zero")
    need(values(get(attrs["NORMAL"],5,3,"f",5126))==values(q[80:128])+(0.,0.,1.),"existing GLB zero-normal fallback, other authored normals retained")
    need(get(attrs["TEXCOORD_0"],5,2,"f",5126)==q[140:180]and get(attrs["COLOR_0"],5,4,"f",5126)==q[180:260],"all GLB UV and linear RGBA")
    i=p["indices"];ct=j["accessors"][i]["componentType"];need(ct in (5123,5125),"ordinary GLB unsigned indices")
    fmt="H"if ct==5123 else"I";need(struct.unpack("<"+fmt*10,get(i,10,1,fmt,ct))==struct.unpack("<10I",q[260:]),"exact ordered repeated/reversed/self edge index records")
def native_words(stdout,tag):
    a=[]
    for l in stdout.splitlines():
        if l.startswith(tag+" "):
            fields=[v.split("=",1)for v in l.removeprefix(tag+" ").split()]
            need(all(len(x)==2 for x in fields),"exact native marker syntax");a.append(unique(fields))
    need(len(a)==len({x["case"]for x in a}),"unique native cases")
    return {x["case"]:x for x in a}
CORE_HEALTHY=("r94_ply_edges_native_existing_import_and_export_controls",)
CORE_DESIRED=("r94_ply_edges_native_owned_exact_wire","r94_ply_edges_native_typed_loss_and_caps","r94_ply_edges_native_complete_file_and_item_boundaries")
RAW_HEALTHY=("r94_ply_edges_raw_existing_import_and_legacy",)
RAW_DESIRED=("r94_ply_edges_raw_owned_roundtrip","r94_ply_edges_raw_exact_atomic_denials")
def native(stdout,stderr,rc,lane):
    need(rc==0 and not re.search(r"(?m)^error",stderr) and not re.search(r"(?m)^thread .* panicked at ",stdout+"\n"+stderr),"actual all successful native records")
    expected={"core-healthy":CORE_HEALTHY,"core-desired":CORE_DESIRED,"raw-old":RAW_HEALTHY,"raw-current":RAW_HEALTHY+RAW_DESIRED}[lane]
    names=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*(r94_ply_edges_(?:native|raw)_[a-z0-9_]+) \.\.\. ok$",stdout)
    need(len(names)==len(expected) and set(names)==set(expected)and re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured;",stdout)==[str(len(expected))],"exact native test names and count")
    d=native_words(stdout,"R94_PLY_EDGES_"+("CORE"if lane.startswith("core")else"RAW"));need(len(d)==len(expected),"complete native marker count")
    if lane=="core-healthy":
        need(d["healthy"]==dict(case="healthy",**WIRE,legacy_denials="true",ordered_obj="true",point_triangle_retained="true"),"literal valid core old wires and legacy refusal")
    if lane=="core-desired":
        need(d["owned"]==dict(case="owned",**WIRE,owned="true",immutable="true",reopened="true",exact_caps="2"),"complete current new golden output")
        need(d["denials"]==dict(case="denials",lossy="13",invalid_construction="2",empty="1",caps="2",immutable="true",exact_errors="true"),"exact native loss/typed caps")
        need(d["boundary"]==dict(case="boundary",vertices="250000",edges="48540",bytes=str(Q["boundary"]["file"]["bytes"]),fnv=Q["boundary"]["file"]["fnv"],index_items="750000",index_file=str(Q["boundary"]["index"]["bytes"]),index_fnv=Q["boundary"]["index"]["fnv"],over_file="true",over_vertices="true",over_indices="true",reopened="true"),"exact two independently authored large boundary wires")
    if lane.startswith("raw"):
        x=d["healthy"]
        need(set(x)=={"case","plain","colored","packet","frame","depth","glb","clone","old_ply_denied","old_stl_denied"}and x["plain"]==WIRE["plain"]and x["colored"]==WIRE["colored"]and x["clone"]==x["old_ply_denied"]==x["old_stl_denied"]=="true","complete real old healthy raw")
        need(unhex(x["packet"])==packet(True),"exact stored separate position/normal/UV/RGBA/index arrays")
        frame(unhex(x["frame"]),96,80);glb(unhex(x["glb"]))
        depth=values(unhex(x["depth"]));need(len(depth)==96*80 and all(math.isfinite(v)and 0<=v<=1 for v in depth)and any(v<1 for v in depth),"complete actual normalized depth")
        if lane=="raw-current":
            need(d["owned"]==dict(case="owned",**WIRE,owned="true",immutable="true",reopened="true",clone="true"),"complete raw new owned export")
            need(d["denials"]==dict(case="denials",lossy="5",caps="4",stale="2",exact_errors="true",unchanged="true",no_id_consumed="true"),"exact raw typed loss and caps")
    return dict(lane=lane,passed=len(names),names=sorted(names),rows=d,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def missing(stdout,stderr,rc,lane):
    need(rc==101 and stdout.strip(),"actual old API missing compile status")
    msgs=[load(l)for l in stdout.splitlines()if l];errs=[x["message"]for x in msgs if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    root=HERE.parent
    if lane=="core":
        code="E0432";token="tria_geometry::to_ply_edges_bounded";msg="unresolved import "+chr(96)+token+chr(96);path="crates/tria-geometry/tests/r94_ply_edge_export.rs"
    else:
        code="E0599";token="export_geometry_ply_edges";msg="no method named "+chr(96)+token+chr(96)+" found for reference "+chr(96)+"&TriaEngine"+chr(96)+" in the current scope";path="crates/tria-wasm/src/geometry/r94_ply_edge_export_tests.rs"
    text=(root/path).read_text().splitlines()
    candidates=[(i,l)for i,l in enumerate(text,1)if token in l];need(len(candidates)==1,"exact authored missing API source line")
    line,source=candidates[0];col=source.index(token)+1
    need(len(errs)==1 and errs[0]["code"]["code"]==code and errs[0]["message"]==msg,"sole exact missing API diagnostic")
    s,=[v for v in errs[0]["spans"]if v["is_primary"]]
    need(s["file_name"].endswith(path)or(lane=="raw"and s["file_name"].endswith(path.removeprefix("crates/tria-wasm/"))),"exact missing API file")
    need(s["line_start"]==s["line_end"]==line and s["column_start"]==col and s["column_end"]==col+len(token)and s["byte_end"]-s["byte_start"]==len(token)and len(s["text"])==1 and s["text"][0]["text"]==source,"exact whole source line and primary token span")
    need([x.get("success")for x in msgs if x.get("reason")=="build-finished"]==[False]and not any(l.startswith("error:")and "could not compile"not in l for l in stderr.splitlines()),"sole failed build and no unrelated error")
    return dict(lane=lane,phase="old-missing",diagnostic=errs[0],stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
ENTRIES=("CPU","GPU-capable CPU");CASES=("healthy","owned","caps","denials")
TITLES=("existing PLY edge imports and legacy exports","owned bounded PLY edge exact file roundtrip","PLY edge exact colored and uncolored caps","PLY edge typed loss and hostile primitive denials")
def marked(stdout,tag,tap=False):
    p=("# "if tap else"")+tag+" ";return [load(l[len(p):])for l in stdout.splitlines()if l.startswith(p)]
def web(stdout,stderr,rc,phase,reporter="tap"):
    old=phase=="old";need(phase in ("old","corrected")and reporter in ("tap","spec")and not stderr and rc==(1 if old else 0),"actual scoped Web exit")
    names=[e+": R94 "+t for e in ENTRIES for t in TITLES];statuses=["ok","not ok","not ok","not ok"]*2 if old else["ok"]*8
    if reporter=="tap":
        ms=list(re.finditer(r"(?m)^(ok|not ok) (\d+) - (.+)$",stdout))
        need([(m[1],int(m[2]),m[3])for m in ms]==[(s,i,n)for i,(s,n)in enumerate(zip(statuses,names,strict=True),1)],"exact eight named TAP results")
        need(re.findall(r"(?m)^1\.\.(\d+)$",stdout)==["8"],"exact TAP plan")
        for k,v in (("tests",8),("suites",0),("pass",2 if old else 8),("fail",6 if old else 0),("cancelled",0),("skipped",0),("todo",0)):
            need(re.findall(r"(?m)^# "+k+r" (\d+)$",stdout)==[str(v)],"exact TAP "+k)
        if old:
            for i,m in enumerate(ms):
                if m[1]=="ok":continue
                b=stdout[m.end():ms[i+1].start()if i+1<len(ms)else len(stdout)];case=CASES[i%4]
                for k,v in (("error","R94_PLY_EDGES_REQUIRED "+case),("failureType","testCodeFailure"),("name","AssertionError"),("code","ERR_ASSERTION")):
                    need(len(re.findall(r"(?m)^[ \t]+"+k+r": ['\"]?"+re.escape(v)+r"['\"]?[ \t]*$",b))==1,"exact genuine old absence sentinel "+k)
    else:
        need(not old,"old uses isolated TAP")
        observed=[m[1]for l in stdout.splitlines()if (m:=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",l))]
        need([n for n in observed if n in names]==names,"exact own eight success names; global counts separately")
    rows=marked(stdout,"R94_PLY_EDGES_WEB",reporter=="tap");need(len(rows)==8,"complete eight raw marker rows")
    prior=None
    for i,entry in enumerate(ENTRIES):
        a=rows[4*i]
        need(set(a)=={"entry","case","gold","control","wire","frame","glb","packet","cloneExact","rawEqual","oldPlyDenied"}and a["entry"]==entry and a["case"]=="healthy"and a["gold"]==GOLD and a["wire"]=={k:WIRE[k]for k in ("plain","colored")}and a["cloneExact"]is a["rawEqual"]is a["oldPlyDenied"]is True,"exact full healthy control")
        need(a["control"]=={k:pair(unhex(a[k]))for k in ("frame","glb","packet")}and unhex(a["packet"])==packet(True),"complete raw fingerprints and exact stored attributes")
        frame(unhex(a["frame"]),48,40);glb(unhex(a["glb"]))
        aa={k:v for k,v in a.items()if k!="entry"}
        if prior is None:prior=aa
        else:need(aa==prior,"both CPU-capable entries exact full healthy raw")
        common=dict(entry=entry,gold=GOLD,control=a["control"])
        for j,case in enumerate(CASES[1:],1):
            if old:want=common|dict(case=case+"-absent",types=["undefined","undefined"],errorClass="TypeError",unchanged=True)
            elif case=="owned":want=common|dict(case=case,wire={k:WIRE[k]for k in ("colored","edited")},owned=True,immutable=True,rawExact=True,clone=True,reopened=True,retiredCopy=True)
            elif case=="caps":want=common|dict(case=case,wire={k:WIRE[k]for k in ("plain","colored")},exactCaps=2,oneUnder=2,rawExact=True,unchanged=True)
            else:want=common|dict(case=case,lossy=7,invalidJs=14,coercions=0,rawCalls=0,stale=2,rawDenials=3,unchanged=True,noIdConsumed=True)
            need(rows[4*i+j]==want,"literal actual scope marker "+entry+" "+case)
    return dict(phase=phase,passed=2 if old else 8,failed=6 if old else 0,names=names,markers=rows,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def types(stdout,stderr,rc,phase):
    need(not stderr,"exact TS diagnostics transport")
    if phase=="old":
        need(rc==2,"actual strict missing declaration")
        rows=stdout.splitlines();need(len(rows)==2,"exact two positive missing declarations")
        for l,n,c in zip(rows,(5,6),(39,40),strict=True):
            need(re.fullmatch(r"(?:.*[/\\])?r94-ply-edge-export\.types\.ts\("+str(n)+","+str(c)+r"\): error TS2339: Property 'exportPlyEdges' does not exist on type 'Geometries'\.",l),"exact missing public method diagnostic")
    else:need(phase=="corrected"and rc==0 and not stdout,"actual strict typed source/installed pass")
    return dict(phase=phase,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()),exit=rc)
OFFICIAL_FILES={
"package/examples/jsm/loaders/PLYLoader.js":dict(bytes=22857,sha256="f6890c15fd623e7aa5130ddff91694771600499225a87f3c45541be6744fcf9f"),
"package/examples/jsm/exporters/PLYExporter.js":dict(bytes=20705,sha256="3459f884884b21051e122ae25c7c7ba744825f9adc1449818ce42f565db14151"),
"package/build/three.module.js":dict(bytes=675006,sha256="39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
"package/build/three.core.js":dict(bytes=1500994,sha256="d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
"package/package.json":dict(bytes=3818,sha256="6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196")}
def official(stdout,stderr,rc,tar):
    need(rc==0 and not stderr and pair(tar)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"genuine official pinned source")
    with tarfile.open(fileobj=io.BytesIO(tar),mode="r:gz")as t:
        n=t.getnames();need(len(n)==len(set(n)),"unique official source paths")
        for k,v in OFFICIAL_FILES.items():need(n.count(k)==1 and t.getmember(k).isfile()and pair(t.extractfile(k).read())==v,"literal official source "+k)
    b=unhex(WIRE["colored"]);decl=b"element edge 5\nproperty uint vertex1\nproperty uint vertex2\n";need(b.count(decl)==1,"exact authored edge declaration")
    vertices=b[:-40].replace(decl,b"",1);obs=[]
    for k,w,c in (("edge-plain",WIRE["plain"],False),("edge-colored",WIRE["colored"],True),("vertex-only-colored",vertices.hex(),True)):
        obs.append(dict(case=k,wire=w,positions=Q["official"]["positionBits"],normals=Q["official"]["normalBits"],fileUV=Q["official"]["fileUvBits"],linearRgb=Q["official"]["linearRgbBits"]if c else None,index=None,vertices=5))
    rows=marked(stdout,"R94_PLY_EDGES_OFFICIAL");need(len(stdout.splitlines())==1 and rows==[dict(revision=188,scope="ordinary valid PLY vertex streams only; r188 ignores edge connectivity; no edge exporter, alpha or renderer parity",results=obs)],"exact genuine reference positive vertex streams only, no edge parity")
    return dict(actual=rows[0],source=dict(tar=pair(tar),members=OFFICIAL_FILES),stdout=pair(stdout.encode()))
def main():
    a=argparse.ArgumentParser();a.add_argument("kind",choices=("native","missing","web","types","official"));a.add_argument("--lane");a.add_argument("--phase",choices=("old","corrected"),default="old");a.add_argument("--reporter",choices=("tap","spec"),default="tap")
    for k in ("stdout","stderr","exit","tar"):a.add_argument("--"+k,type=Path,required=k!="tar")
    x=a.parse_args();s=x.stdout.read_text();e=x.stderr.read_text();rc=int(x.exit.read_text())
    if x.kind=="native":v=native(s,e,rc,x.lane)
    elif x.kind=="missing":v=missing(s,e,rc,x.lane)
    elif x.kind=="web":v=web(s,e,rc,x.phase,x.reporter)
    elif x.kind=="types":v=types(s,e,rc,x.phase)
    else:v=official(s,e,rc,x.tar.read_bytes())
    print(json.dumps(v,sort_keys=True,indent=2))
if __name__=="__main__":main()
