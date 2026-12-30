#!/usr/bin/env python3
"""R98 frozen pure receipt verifier, no native/Web/official runtime."""
import argparse,hashlib,io,json,re,struct,tarfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(x,m):
    if not x:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
ENTRIES=("CPU","GPU-capable CPU")
TITLES=("existing local matrix route is not a world edit","atomic desired world and complete retained authored state","native budget and represented transform denials are atomic","bounded intrinsic owned transport and disposal gates")
CASES=("control","atomic","denials","transport")
MARK="R98_WORLD_MATRIX_WEB "
SENTINEL="R98_WORLD_MATRIX_REQUIRED"
NAMES={
 "core":("r98_world_matrix_core_existing_local_control","r98_world_matrix_core_atomic_identity_and_represented_shear","r98_world_matrix_core_denials_before_mutation","r98_world_matrix_core_exact_visit_cap"),
 "raw":("r98_world_matrix_native_existing_local_control","r98_world_matrix_native_atomic_state","r98_world_matrix_native_denials")}
def gd(x):return H(C(x))
def unhex(x):
    need(isinstance(x,str)and len(x)%2==0 and re.fullmatch("[0-9a-f]+",x),"exact raw hex")
    return bytes.fromhex(x)
def wm(x=0,y=0,z=0):return [1,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1]
def expected_frame(moved,peer=True):
    b=bytearray(b"\0\0\0\xff"*(96*72))
    rows=[(72 if moved else 24,54,b"\xff\0\0\xff")]
    if peer:rows.append((72,18,b"\0\xff\0\xff"))
    for cx,cy,c in rows:
        count=0
        for y in range(cy-6,cy+6):
            for x in range(cx-6,cx+6):
                if 2*abs(2*x+1-2*cx)<2*y+1-2*cy+12:
                    i=(y*96+x)*4;b[i:i+4]=c;count+=1
        need(count==72,"independent exact triangle count")
    return bytes(b)
def frame(x,moved,peer=True):
    b=expected_frame(moved,peer);colors=[b"\0\0\0\xff",b"\xff\0\0\xff",b"\0\xff\0\xff"];runs=[]
    for i in range(0,len(b),4):
        c=colors.index(b[i:i+4])
        if runs and runs[-1][0]==c:runs[-1][1]+=1
        else:runs.append([c,1])
    need(x==dict(bytes=len(b),sha256=H(b),runs=runs),"complete independent frame and RLE")
def glb(x,moved,imported=False):
    b=unhex(x);need(len(b)>=28 and b[:12]==struct.pack("<4sII",b"glTF",2,len(b)),"exact GLB header")
    n,t=struct.unpack_from("<I4s",b,12);need(t==b"JSON"and n%4==0 and 28+n<=len(b),"bounded GLB JSON")
    j=L(b[20:20+n]);m,t=struct.unpack_from("<I4s",b,20+n);need(t==b"BIN\0"and m%4==0 and m==len(b)-28-n,"complete GLB BIN")
    need(j["asset"]["version"]=="2.0"and len(j["buffers"])==1 and 0<=m-j["buffers"][0]["byteLength"]<=3,"literal embedded GLB")
    nodes=j["nodes"];data=b[28+n:]
    def named(n):
        found=[(i,x)for i,x in enumerate(nodes)if x.get("name")==n];need(len(found)==1,"unique named export "+n);return found[0]
    prefix="import-"if imported else ""
    pn,p=named(prefix+"parent");ti,target=named(prefix+"target")
    need(p.get("translation",[0,0,0])==[1,-.75,0]and ti in p.get("children",[]) and target.get("translation",[0,0,0])==[0 if moved else -2,0,0],"literal local translation and unchanged parent")
    need(target.get("rotation",[0,0,0,1])==[0,0,0,1] and target.get("scale",[1,1,1])==[1,1,1],"literal local rotation and scale")
    if imported:
        ci,c=named("import-child");need(ci in target.get("children",[])and c.get("translation",[0,0,0])==[0,2,0],"imported unchanged child local")
    else:
        need(not any(v.get("name")in("hidden","sibling")for v in nodes),"hidden omitted by existing export")
    meshes=[(target,[1.,0.,0.,1.])]
    if not imported:
        _,peer=named("peer");need(peer.get("translation")==[1,.75,0],"unchanged peer local");meshes.append((peer,[0.,1.,0.,1.]))
    for node,color in meshes:
        ps=j["meshes"][node["mesh"]]["primitives"];need(len(ps)==1,"one static triangle")
        r=ps[0];a=j["accessors"][r["attributes"]["POSITION"]];v=j["bufferViews"][a["bufferView"]];off=v.get("byteOffset",0)+a.get("byteOffset",0)
        start=v.get("byteOffset",0)
        need(a["componentType"]==5126 and a["type"]=="VEC3" and a["count"]==3 and v["buffer"]==0 and v.get("byteStride",12)==12 and off%4==0 and 0<=start<=off and off+36<=start+v["byteLength"]<=len(data),"bounded authored position")
        need(list(struct.unpack_from("<9f",data,off))==[-.25,-.25,0.,.25,-.25,0.,0.,.25,0.],"literal independent triangle wire")
        need(j["materials"][r["material"]]["pbrMetallicRoughness"]["baseColorFactor"]==color,"literal material factor")
    return M(b)
def part():return [dict(partIndex=0,geometryId=0,materialId=0,layerMask=1)]
def imported(x):
    need(set(x)=={"ids","parts","initial","finalFrame","before","after","childWorld","glb","parent","owned"}and x["ids"]==[0,1,2,3]and x["parts"]==[dict(partIndex=0,geometryId=0,materialId=0,layerMask=4294967295)]and x["before"]==wm(-1,-.75,0)and x["after"]==wm(1,-.75,0)and x["childWorld"]==wm(1,1.25,0)and x["parent"] is True and x["owned"] is True,"literal imported hierarchy/parts")
    frame(x["initial"],False,False);frame(x["finalFrame"],True,False);glb(x["glb"],True,True)
def gold(x):
    need(set(x)=={"ids","world","rgba","glb","parts"}and x["ids"]==[0,1,2,3,4]and x["world"]==wm(-1,-.75,0)and x["parts"]==part(),"literal manual fixture")
    frame(x["rgba"],False);glb(x["glb"],False)
def rows_validate(rows,mode,prior=None):
    need(mode in STATUS and len(rows)==8,"complete eight source/installed rows")
    controls=[]
    for i,entry in enumerate(ENTRIES):
        r=rows[4*i];g=r["gold"];gold(g);frame(r["manualFrame"],True);glb(r["manualGlb"],True)
        if i:imported(r["importControl"])
        else:need(r["importControl"] is None,"base CPU has no model lane")
        need(r==dict(entry=entry,case="control",gold=g,wrong=wm(2,-1.5,0),desired=wm(1,-.75,0),childWorld=wm(1,1.25,0),manualGlb=r["manualGlb"],manualFrame=r["manualFrame"],importControl=r["importControl"],localGap=True,manualReference=True,oldIdentity=True),"literal existing local gap and manual control")
        controls.append(r)
        for k,case in enumerate(CASES[1:],1):
            x=rows[4*i+k];base=dict(entry=entry,goldDigest=gd(g))
            if mode=="red":want=base|dict(case=case+"-absent",types=["undefined","undefined"],unchanged=True,errorClass="TypeError",rawErrorClass="TypeError")
            elif case=="atomic":
                frame(x["desiredFrame"],True);glb(x["glb"],True)
                if i:imported(x["importCurrent"])
                want=base|dict(case=case,updated=wm(1,-.75,0),childWorld=wm(1,1.25,0),glb=r["manualGlb"],desiredFrame=r["manualFrame"],importCurrent=r["importControl"],rawCalls=1,returnThis=True,owned=True,oldIdentity=True,unchangedPeer=True,noRender=True,noOp=True,signedRoot=True)
            elif case=="denials":want=base|dict(case=case,wrapperDenials=9,rawDenials=9,atomic=True,nextId=True,hiddenOverflow=True,largeCancellation=True,rawPositive=True)
            else:want=base|dict(case=case,invalidJs=56,invalidRawCalls=0,coercions=0,metadataReads=0,offsetOwned=True,arrayReadOnce=True,maxTransportCalls=1,noPostDisposeReads=True,disposedPreLengthOwnValuePost=True,unchanged=True)
            need(x==want,"literal desired or sole guarded absence "+entry+" "+case)
    if mode=="green":
        need(prior is not None and prior["classification"]==STATUS["red"]and prior["positive"]==2 and prior["guardedRed"]==6 and prior["controls"]==controls,"exact genuine old healthy literal controls")
        rows_validate(prior["witnesses"],"red")
    return controls
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();p=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"exact actual scoped Node TAP")
    for k,v in (("tests",8),("suites",0),("pass",p),("fail",8-p),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"exact TAP "+k)
    want=[("ok"if mode=="green"or i%4==0 else"not ok",str(i+1),e+": R98 "+t)for i,(e,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==want,"exact named tests")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S);need(len(blocks)==8-p,"only six intended sentinel")
    for b in blocks:
        ll=b.splitlines();need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole absent-method sentinel")
    texts=[l.removeprefix("# "+MARK)for l in lines if l.startswith("# "+MARK)];need(len(texts)==8 and all(len(t.encode())<65536 for t in texts),"eight unsplit bounded marker payloads")
    rows=[L(t)for t in texts];controls=rows_validate(rows,mode,prior)
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=p,guardedRed=8-p,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def node_spec(raw,rc,prior):
    need(rc==0,"actual successful full source")
    s=raw.decode();names=[e+": R98 "+t for e in ENTRIES for t in TITLES]
    observed=[m[1]for l in s.splitlines()if(m:=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",l))and m[1]in names]
    need(observed==names,"exact eight named source positives")
    texts=[l.removeprefix(MARK)for l in s.splitlines()if l.startswith(MARK)]
    need(len(texts)==8 and all(len(l.encode())<65536 for l in texts),"all source marker payloads unsplit")
    rows=[L(l)for l in texts];controls=rows_validate(rows,"green",prior)
    return dict(classification=STATUS["green"],rc=rc,tests=8,positive=8,guardedRed=0,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"strict no diagnostics")
    else:
        need(rc==2,"old strict compiler exit")
        rg=re.compile(r"(?:.*[/\\])?r98-world-matrix\.types\.ts\((\d+),(\d+)\): error (TS2339|TS2551): Property 'setWorldMatrix' does not exist on type 'Scene'\.( Did you mean 'worldMatrix'\?)?")
        ms=[rg.fullmatch(x)for x in raw.decode().splitlines()];need(len(ms)==2 and all(ms),"sole two exact missing-method positives")
        for m,span in zip(ms,[(4,36),(5,40)],strict=True):
            need((int(m[1]),int(m[2]))==span and (m[3]=="TS2551")==bool(m[4]),"literal positive diagnostic span/code")
            ds.append(dict(line=span[0],column=span[1],code=m[3],method="setWorldMatrix",suggestion="worldMatrix"if m[4]else None))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc,kind):
    need(kind in NAMES and rc==101,"old missing compiler exit")
    values=[L(x)for x in raw.splitlines()];need(values[-1]==dict(reason="build-finished",success=False),"actual failed Cargo build")
    errors=[x["message"]for x in values if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    coded=[x for x in errors if x["code"]is not None];other=[x for x in errors if x["code"]is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599"and (not other or len(other)==1 and other[0]["message"]=="aborting due to 1 previous error"),"sole exact E0599")
    m=coded[0];sp=[x for x in m["spans"]if x["is_primary"]]
    meth,typ,path,ln,end,line,crate=(
        ("set_world_matrix_checked","Scene","src/scene/r98_world_matrix_tests.rs",8,31,"    s.set_world_matrix_checked(n, world, cap).is_ok()","tria-scene") if kind=="core" else
        ("set_node_world_matrix","TriaEngine","src/graph/r98_world_matrix_tests.rs",6,28,"    e.set_node_world_matrix(n, m, cap)","tria-wasm"))
    messages=[f"no method named `{meth}` found for mutable reference `&mut {typ}` in the current scope"]
    if kind=="core":messages.append(f"no method named `{meth}` found for mutable reference `&mut scene::{typ}` in the current scope")
    need(m["message"]in messages and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith(path)and (sp[0]["line_start"],sp[0]["line_end"],sp[0]["column_start"],sp[0]["column_end"])==(ln,ln,7,end),"exact missing method and source span")
    need(sp[0]["byte_end"]-sp[0]["byte_start"]==len(meth)and sp[0]["text"]==[dict(text=line,highlight_start=7,highlight_end=end)],"exact primary source text")
    need("could not compile `"+crate+"`"in err.decode()and "due to 1 previous error"in err.decode()and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no other compiler error")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=ln,column=7,method=meth,message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
CORE=["R98_WORLD_CORE CONTROL initial=5 local_as_world=6 desired=2 child_world=2,2 unchanged_links=true hidden_local=true","R98_WORLD_CORE ATOMIC revision_once=true no_op_bits=true root_reflection=true inherited_world_shear=true hidden_local=true unrelated_unchanged=true","R98_WORLD_CORE DENIAL typed=15 atomic=true cap_before_edit=true cancellation=true singular_no_op_denied=true old_and_new_descendants_checked=true","R98_WORLD_CORE CAP visited=16384 deep=true wide=true extra_denied=true no_op_validates=true siblings_outside=true"]
RAW=["R98_WORLD_NATIVE CONTROL initial=-1 local_as_world=2 desired=1 hidden_world=1,1.25 full_frame=true retained_handles=true","R98_WORLD_NATIVE ATOMIC changed=true no_op=true owned=true same_parent=true descendant_local=true reverse_uses=true arc_identity=true no_render=true selection=true manual_glb=true","R98_WORLD_NATIVE DENIAL typed=16 atomic=true next_id=true stale_absent=true reverse_registration=true cancellation=true hidden_overflow=true"]
def native_host(raw,err,rc,kind,mode,prior=None):
    need(kind in NAMES and mode in STATUS and rc==0 and not re.search(r"^error",err.decode(),re.M),"actual native success")
    s=raw.decode();names=NAMES[kind][:1]if mode=="red"else NAMES[kind]
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact selected native count")
    need(sorted(re.findall(r"^test [^\n]*::(r98_world_matrix_(?:core|native)_[^ ]+) \.\.\. ok$",s,re.M))==sorted(names),"exact actual native names")
    if kind=="core":
        markers=sorted(l for l in s.splitlines()if l.startswith("R98_WORLD_CORE "))
        need(markers==sorted(CORE[:1]if mode=="red"else CORE),"exact core terminal markers")
        data={}
    else:
        pat=r"^R98_WORLD_NATIVE (CONTROL_GLB|CONTROL_MANUAL_GLB|CONTROL_RGBA|ATOMIC_GLB|ATOMIC_RGBA) ([0-9a-f]+)$"
        data={}
        for k,v in re.findall(pat,s,re.M):
            need(k not in data,"unique native raw field");data[k]=v
        expected={"CONTROL_GLB","CONTROL_MANUAL_GLB","CONTROL_RGBA"}|({"ATOMIC_GLB","ATOMIC_RGBA"}if mode=="green"else set())
        need(set(data)==expected,"all selected raw packet fields")
        glb(data["CONTROL_GLB"],False);glb(data["CONTROL_MANUAL_GLB"],True)
        need(unhex(data["CONTROL_RGBA"])==expected_frame(True),"complete native manual frame")
        if mode=="green":
            glb(data["ATOMIC_GLB"],True);need(data["ATOMIC_GLB"]==data["CONTROL_MANUAL_GLB"]and unhex(data["ATOMIC_RGBA"])==expected_frame(True),"complete same-host desired/old manual GLB and frame")
        markers=sorted(l for l in s.splitlines()if l.startswith("R98_WORLD_NATIVE ")and not re.fullmatch(pat,l))
        need(markers==sorted(RAW[:1]if mode=="red"else RAW),"exact native terminal markers")
    controls={k:v for k,v in data.items()if k.startswith("CONTROL_")}
    if mode=="green":need(prior is not None and prior["passed"]==1 and prior["controls"]==controls,"literal actual old healthy controls same profile")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=controls,packets=data,markers=markers,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
OFFICIAL=dict(scope="r188 Object3D updateWorldMatrix and Matrix4 inverse/local decompose conventional positive application",revision="188",rows=[
    dict(name="parent retained",initial=[5,0,0],local=[-2,0,0],world=[2,0,0],child=[2,2,0],peer=[4,3,0],identity=True),
    dict(name="root reflection",basis=[-2,3,4]),
    dict(name="inherited world shear",local=[2,2,0],world=[8,6,0],locallyTrs=True)],noRenderer=True,noAtomicBudgetOrSingularParityClaim=True)
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1 and L(raw)==OFFICIAL,"exact genuine r188 positive-only reference")
    return dict(classification="official_positive_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),reference=OFFICIAL)
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact pinned r188 tar")
    pins={
        "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
        "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
        "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
        "package/src/core/Object3D.js":(44065,"14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7"),
        "package/src/math/Matrix4.js":(34076,"895326cfefdfc4e5a48ed3b56b30da3bec8f080be44cbd2a1fa97f13fcbf8380"),
        "package/src/math/Vector3.js":(28286,"93b692a2f82c7d8cb32afa8c9ecee8ab37b3436718708fad100797bdfcba1ca7"),
        "package/src/math/Quaternion.js":(20496,"6c18e09a14f2d2fa7813e23bb257b3a9df542c5f7ad605f79ab8a99fa3bd8497")}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
        names=t.getnames();need(len(names)==len(set(names)),"unique official archive")
        for n,(size,sha)in pins.items():f=t.getmember(n);need(f.isfile()and M(t.extractfile(f).read())==dict(bytes=size,sha256=sha),"exact official file "+n)
    return dict(archive=M(raw),files={n:dict(bytes=s,sha256=h)for n,(s,h)in pins.items()},allExact=True)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("kind",choices=("core-compile","raw-compile","core-host","raw-host","node","types","official","tar"))
    p.add_argument("--mode",choices=tuple(STATUS),default="red");p.add_argument("--stdout",type=Path,required=True);p.add_argument("--stderr",type=Path);p.add_argument("--exit-code",type=int,default=0);p.add_argument("--prior",type=Path)
    a=p.parse_args();b=a.stdout.read_bytes();er=a.stderr.read_bytes()if a.stderr else b"";prior=L(a.prior.read_bytes())if a.prior else None
    if a.kind.endswith("-compile"):v=native_compile(b,er,a.exit_code,a.kind.split("-")[0])
    elif a.kind.endswith("-host"):v=native_host(b,er,a.exit_code,a.kind.split("-")[0],a.mode,prior)
    elif a.kind=="node":need(not er,"empty Node stderr");v=node(b,a.exit_code,a.mode,prior)
    elif a.kind=="types":need(not er,"empty compiler stderr");v=types(b,a.exit_code,a.mode)
    elif a.kind=="official":need(not er,"empty official stderr");v=official(b,a.exit_code)
    else:v=verify_tar(b)
    print(json.dumps(v,sort_keys=True,indent=2))
if __name__=="__main__":main()
