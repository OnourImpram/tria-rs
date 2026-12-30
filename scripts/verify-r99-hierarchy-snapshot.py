#!/usr/bin/env python3
"""Frozen pure R99 authored hierarchy evidence guard; no product runtime."""
import argparse,hashlib,io,json,re,struct,tarfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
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
TITLES=("existing equivalent manual authored hierarchy","full and selected owned hierarchy and exact raw packet","visited and byte limits and isolated invalid authored world","intrinsic packet validation and liveness boundaries")
CASES=("control","owned","denials","transport")
MARK="R99_HIERARCHY_WEB "
SENTINEL="R99_HIERARCHY_SNAPSHOT_REQUIRED"
NAME="\ufeff雪\0😀"
NAMES={
 "core":("r99_hierarchy_core_existing_manual_control","r99_hierarchy_core_owned_preorder_and_scope","r99_hierarchy_core_bounds_and_forward_world","r99_hierarchy_core_private_integrity_and_maximum"),
 "raw":("r99_hierarchy_native_existing_manual_control","r99_hierarchy_native_packet_and_ownership","r99_hierarchy_native_limits_and_registry","r99_hierarchy_native_exact_maximum")}
def unhex(x):
    need(isinstance(x,str)and len(x)%2==0 and re.fullmatch("[0-9a-f]+",x),"nonempty exact raw hex")
    return bytes.fromhex(x)
def gd(x):return H(C(x))
def wm(x=0,y=0,z=0,sx=1):return [sx,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1]
def row(id,parent,visible,effective,name,p,w,scale=(1,1,1)):
    return dict(id=id,parent=parent,visible=visible,effective=effective,name=name,local=[*p,0,0,0,1,*scale],world=w)
def authored():
    return [
        row(0,None,True,True,"dup",[1,-.75,-0.0],wm(1,-.75,-0.0)),
        row(2,0,True,True,NAME,[-2,0,0],wm(-1,-.75)),
        row(3,2,False,False,"",[0,2,0],wm(-1,1.25)),
        row(4,3,True,False,"",[0,0,1],wm(-1,1.25,1)),
        row(5,0,False,False,"dup",[0,3,0],wm(1,2.25,0,0),[0,1,1]),
        row(6,None,True,True,"dup",[1,.75,0],wm(1,.75))]
def packet(rows,visited):
    names=[r["name"].encode()for r in rows];n=sum(map(len,names))
    data=bytearray(struct.pack("<4sIII",b"THS1",len(rows),n,visited));o=0
    for r,name in zip(rows,names,strict=True):
        flags=(r["parent"]is not None)+2*int(r["visible"])+4*int(r["effective"])
        data.extend(struct.pack("<5I26f",r["id"],0 if r["parent"]is None else r["parent"],flags,o,len(name),*r["local"],*r["world"]));o+=len(name)
    data.extend(b"".join(names));need(len(data)==16+124*len(rows)+n,"exact independent wire extent")
    return bytes(data)
def expected_packets():
    rows=authored();result={"PACKET_FULL":packet(rows,6)}
    for tag,a,b,k in (("ROOT0",0,5,5),("CHILD",1,4,4),("HIDDEN",2,4,4),("LEAF",3,4,4),("SIDE",4,5,2),("PEER",5,6,1)):
        result["PACKET_"+tag]=packet(rows[a:b],k)
    result["PACKET_AFTER"]=packet([rows[5],row(4,6,True,True,"renamed",[0,0,1],wm(1,.75,1))],2)
    result["PACKET_EMPTY"]=packet([],0)
    result["PACKET_DEEP"]=packet([row(127,126,True,False,"",[1,0,0],wm(127))],128)
    return result
def expected_frame(peer=True):
    b=bytearray(b"\0\0\0\xff"*(96*72));positions=[(24,54,b"\xff\0\0\xff")]
    if peer:positions.append((72,18,b"\0\xff\0\xff"))
    for cx,cy,c in positions:
        count=0
        for y in range(cy-6,cy+6):
            for x in range(cx-6,cx+6):
                if 2*abs(2*x+1-2*cx)<2*y+1-2*cy+12:
                    o=(y*96+x)*4;b[o:o+4]=c;count+=1
        need(count==72,"independent full triangle raster")
    return bytes(b)
def frame(r,peer=True):
    b=expected_frame(peer);runs=[];colors=[b"\0\0\0\xff",b"\xff\0\0\xff",b"\0\xff\0\xff"]
    for i in range(0,len(b),4):
        x=colors.index(b[i:i+4])
        if runs and runs[-1][0]==x:runs[-1][1]+=1
        else:runs.append([x,1])
    need(r==dict(bytes=len(b),sha256=H(b),runs=runs),"complete independent frame literal")
def glb(x,peer=True):
    b=unhex(x);need(len(b)>=28 and b[:12]==struct.pack("<4sII",b"glTF",2,len(b)),"exact GLB header")
    n,kind=struct.unpack_from("<I4s",b,12);need(kind==b"JSON"and n%4==0 and 28+n<=len(b),"exact GLB JSON extent")
    j=L(b[20:20+n]);m,kind=struct.unpack_from("<I4s",b,20+n);data=b[28+n:];need(kind==b"BIN\0"and m%4==0 and m==len(data),"exact GLB BIN extent")
    need(j["asset"]["version"]=="2.0"and len(j["buffers"])==1 and 0<=m-j["buffers"][0]["byteLength"]<=3,"complete current GLB")
    need(len(j["meshes"])==(2 if peer else 1),"exact visible primitive meshes")
    names=[v.get("name","")for v in j["nodes"]];need(names.count(NAME if peer else "dup")==1,"actual authored visible mesh name")
    colors=[]
    for mesh in j["meshes"]:
        need(len(mesh["primitives"])==1,"one triangle primitive")
        p=mesh["primitives"][0];need(p.get("mode",4)==4,"triangle GLB topology")
        a=j["accessors"][p["attributes"]["POSITION"]];v=j["bufferViews"][a["bufferView"]];o=v.get("byteOffset",0)+a.get("byteOffset",0);stride=v.get("byteStride",12)
        need(a["componentType"]==5126 and a["count"]==3 and a["type"]=="VEC3" and stride>=12 and o+2*stride+12<=v.get("byteOffset",0)+v["byteLength"]<=m,"exact POSITION accessor")
        need([struct.unpack_from("<3f",data,o+i*stride)for i in range(3)]==[(-.25,-.25,0),(.25,-.25,0),(0,.25,0)],"actual authored triangle vertices")
        mat=j["materials"][p["material"]];colors.append(mat["pbrMetallicRoughness"]["baseColorFactor"])
        need("KHR_materials_unlit"in mat.get("extensions",{}),"actual unlit GLB primitive")
    need(sorted(colors)==sorted([[1,0,0,1],[0,1,0,1]]if peer else[[1,0,0,1]]),"exact authored material factors")
    return M(b)
def imp(x):
    rows=[row(3,2,False,False,"dup",[0,2,0],wm(-1,1.25)),row(4,3,True,False,"leaf",[0,0,1],wm(-1,1.25,1))]
    need(set(x)=={"reference","ids","rgba","glb","sidecars","hiddenAncestor","noRender"}and unhex(x["reference"])==packet(rows,5)and x["ids"]==[0,1,2,3,4]and x["sidecars"]==0 and x["hiddenAncestor"]is True and x["noRender"]is True,"actual asset-only selected legacy authored tree")
    frame(x["rgba"],False);glb(x["glb"],False)
def gold(g):
    need(set(g)=={"reference","rgba","glb"}and unhex(g["reference"])==expected_packets()["PACKET_FULL"],"literal independent old manual wire reference")
    frame(g["rgba"]);glb(g["glb"])
def rows_validate(rows,mode,prior=None):
    need(mode in STATUS and len(rows)==8,"complete eight own observations")
    p=expected_packets();controls=[]
    selected=[dict(name=n,wire=p["PACKET_"+k].hex())for n,k in (("root0","ROOT0"),("child","CHILD"),("hidden","HIDDEN"),("leaf","LEAF"),("side","SIDE"),("peer","PEER"))]
    for i,entry in enumerate(ENTRIES):
        r=rows[4*i];g=r["gold"];gold(g)
        if i:imp(r["importControl"])
        else:need(r["importControl"]is None,"base entry no model route")
        need(r==dict(entry=entry,case="control",gold=g,oldRawCalls=19,manualReferenceNotNewWire=True,leaf=p["PACKET_LEAF"].hex(),importControl=r["importControl"],noRender=True),"actual existing manual equivalent, 19 real crossings")
        controls.append(r)
        for j,case in enumerate(CASES[1:],1):
            x=rows[4*i+j];b=dict(entry=entry,goldDigest=gd(g))
            if mode=="red":
                want=b|dict(case=case+"-absent",types=["undefined","undefined"],unchanged=True,errorClass="TypeError",rawErrorClass="TypeError")
            elif case=="owned":
                if i:imp(x["importCurrent"])
                want=b|dict(case=case,actual=p["PACKET_FULL"].hex(),selected=selected,after=p["PACKET_AFTER"].hex(),rawCalls=1,oldEquivalent=True,ownedAfterEditDeleteDispose=True,noRender=True,importCurrent=r["importControl"])
            elif case=="denials":
                want=b|dict(case=case,wrapperDenials=6,rawDenials=7,empty=p["PACKET_EMPTY"].hex(),actualRawPositive=True,isolatedInvalidWorld=True,legacyVisibility=True,nextId=True,noReadMutation=True)
            else:
                want=b|dict(case=case,invalidArgs=49,invalidRawCalls=0,coercions=0,malformed=42,malformedStubCalls=42,metadataReads=0,foreignOffsetOwned=True,parentZeroAlias=True,prePostDispose=True,unchanged=True)
            need(x==want,"exact actual row "+entry+" "+case)
    if mode=="green":
        need(prior is not None and prior["classification"]==STATUS["red"] and prior["positive"]==2 and prior["guardedRed"]==6 and prior["controls"]==controls,"same exact genuinely passed old healthy rows")
        rows_validate(prior["witnesses"],"red")
    return controls
def node(raw,rc,mode,prior=None):
    s=raw.decode();ls=s.splitlines();p=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and ls[0]=="TAP version 13" and ls.count("1..8")==1,"exact actual own Node TAP")
    for k,v in (("tests",8),("suites",0),("pass",p),("fail",8-p),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"exact TAP "+k)
    want=[("ok"if mode=="green"or i%4==0 else"not ok",str(i+1),e+": R99 "+t)for i,(e,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==want,"exact named tests")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S);need(len(blocks)==8-p,"sole six intended absence sentinels")
    for b in blocks:
        l=b.splitlines();need(l.count("  failureType: 'testCodeFailure'")==l.count("  code: 'ERR_ASSERTION'")==l.count("  name: 'AssertionError'")==1 and [x for x in l if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole absent-method sentinel")
    txt=[l.removeprefix("# "+MARK)for l in ls if l.startswith("# "+MARK)];need(len(txt)==8 and all(len(t.encode())<65536 for t in txt),"eight unsplit exact own markers")
    rows=[L(t)for t in txt];controls=rows_validate(rows,mode,prior)
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=p,guardedRed=8-p,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def node_spec(raw,rc,prior):
    need(rc==0,"actual full source succeeds");s=raw.decode();ls=s.splitlines()
    names=[m[1]for l in ls if(m:=re.fullmatch(r"^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$",l))and ": R99 "in m[1]and m[1] in [e+": R99 "+t for e in ENTRIES for t in TITLES]]
    need(names==[e+": R99 "+t for e in ENTRIES for t in TITLES],"exact eight own current source names")
    txt=[l.removeprefix(MARK)for l in ls if l.startswith(MARK)];need(len(txt)==8 and all(len(t.encode())<65536 for t in txt),"actual eight own logical source")
    rows=[L(t)for t in txt];controls=rows_validate(rows,"green",prior)
    return dict(classification=STATUS["green"],rc=rc,tests=8,positive=8,guardedRed=0,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"actual strict success no diagnostics")
    else:
        need(rc==2,"actual old strict compiler exit")
        rg=re.compile(r"(?:.*[/\\])?r99-hierarchy-snapshot\.types\.ts\((\d+),(\d+)\): error (TS2339|TS2551): Property 'hierarchySnapshot' does not exist on type 'Scene'\.( Did you mean 'visibilitySnapshot'\?)?")
        ms=[rg.fullmatch(x)for x in raw.decode().splitlines()];need(len(ms)==2 and all(ms),"sole exact two genuine missing-method positives")
        for m,span in zip(ms,[(6,24),(7,26)],strict=True):
            need((int(m[1]),int(m[2]))==span and (m[3]=="TS2551")==bool(m[4]),"literal positive diagnostic span and code")
            ds.append(dict(line=span[0],column=span[1],code=m[3],method="hierarchySnapshot",suggestion="visibilitySnapshot"if m[4]else None))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc,kind):
    need(kind in NAMES and rc==101,"old missing native compiler exit")
    v=[L(x)for x in raw.splitlines()];need(v[-1]==dict(reason="build-finished",success=False),"actual failed Cargo build")
    errors=[x["message"]for x in v if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    coded=[x for x in errors if x["code"]is not None];other=[x for x in errors if x["code"]is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599"and(not other or len(other)==1 and other[0]["message"]=="aborting due to 1 previous error"),"sole exact E0599")
    m=coded[0];sp=[x for x in m["spans"]if x["is_primary"]]
    meth,typ,path,ln,src,crate=(("authored_world_snapshot","Scene","src/scene/r99_hierarchy_tests.rs",10,"    s.authored_world_snapshot(under, cap)","tria-scene")if kind=="core"else("node_hierarchy_snapshot","TriaEngine","src/graph/r99_hierarchy_tests.rs",9,"    e.node_hierarchy_snapshot(visited,bytes,under)","tria-wasm"))
    end=7+len(meth)
    messages=[f"no method named `{meth}` found for reference `&{typ}` in the current scope"]
    if kind=="core":messages.append(f"no method named `{meth}` found for reference `&scene::{typ}` in the current scope")
    need(m["message"]in messages and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith(path)and(sp[0]["line_start"],sp[0]["line_end"],sp[0]["column_start"],sp[0]["column_end"])==(ln,ln,7,end),"exact missing method and primary span")
    need(sp[0]["byte_end"]-sp[0]["byte_start"]==len(meth)and sp[0]["text"]==[dict(text=src,highlight_start=7,highlight_end=end)],"exact primary source line")
    need("could not compile `"+crate+"`"in err.decode()and "due to 1 previous error"in err.decode()and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no other compiler error")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=ln,column=7,method=meth,message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
CORE=["R99_HIERARCHY_CORE CONTROL rows=6 preorder=true signed_root=true duplicates_empty_utf8=true hidden_ancestor=true finite_singular=true local_only_survives_bad_world=true no_read_edit=true",
"R99_HIERARCHY_CORE OWNED full=6 subtree=6 outside_ancestry_exact=true ordered=true signed_root=true no_mutation=true retained_after_reparent_delete=true",
"R99_HIERARCHY_CORE BOUNDS typed=7 empty=true finite_world_shear=true singular_forward=true isolated_invalid_world=true local_snapshot_retained=true",
"R99_HIERARCHY_CORE LIMIT private_denials=4 restored=true wide=16384 extra_denied=true sparse=true deep=128 hidden_ancestor_counted=true"]
RAW=["R99_HIERARCHY_NATIVE CONTROL rows=6 manual_reference_not_new_packet=true sparse=true parent_zero=true hidden_ancestor=true signed_root=true full_frame=true no_mutation=true",
"R99_HIERARCHY_NATIVE OWNED full=6 scopes=6 one_short=6 owned=true parent_zero=true names=true retained_after_edit_delete=true no_read_mutation=true",
"R99_HIERARCHY_NATIVE DENIAL bounded=10 registry=6 overflow=2 restored=true sparse=true empty16=true next_id=true legacy_visibility=true no_read_mutation=true",
"R99_HIERARCHY_NATIVE WIDE rows=16384 bytes=2031632 fnv=25be1fb30f74d0a5",
"R99_HIERARCHY_NATIVE BYTE_CAP rows=1 bytes=16777216 fnv=dbfbef0a5dfd2823",
"R99_HIERARCHY_NATIVE MAX work=16384 bytes=16777216 wide=true deep=128 extra_denied=true sparse=true exact_high_byte_cap=true"]
def native_host(raw,err,rc,kind,mode,prior=None):
    need(kind in NAMES and mode in STATUS and rc==0 and not re.search(r"^error",err.decode(),re.M),"actual native success")
    s=raw.decode();names=NAMES[kind][:1]if mode=="red"else NAMES[kind]
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact selected native counts")
    need(sorted(re.findall(r"^test [^\n]*::(r99_hierarchy_(?:core|native)_[^ ]+) \.\.\. ok$",s,re.M))==sorted(names),"actual exact native test names")
    data={}
    if kind=="core":
        markers=sorted(l for l in s.splitlines()if l.startswith("R99_HIERARCHY_CORE "))
        need(markers==sorted(CORE[:1]if mode=="red"else CORE),"exact native core markers")
    else:
        pat=r"^R99_HIERARCHY_NATIVE (CONTROL_REFERENCE|CONTROL_GLB|CONTROL_RGBA|CURRENT_GLB|CURRENT_RGBA|PACKET_[A-Z0-9]+) ([0-9a-f]+)$"
        for k,v in re.findall(pat,s,re.M):need(k not in data,"unique actual raw field");data[k]=v
        expected=expected_packets();fields={"CONTROL_REFERENCE","CONTROL_GLB","CONTROL_RGBA"}| (set(expected)|{"CURRENT_GLB","CURRENT_RGBA"}if mode=="green"else set())
        need(set(data)==fields,"all exact selected raw fields")
        need(unhex(data["CONTROL_REFERENCE"])==expected["PACKET_FULL"]and unhex(data["CONTROL_RGBA"])==expected_frame(),"actual old manual reference and complete independent frame")
        glb(data["CONTROL_GLB"])
        if mode=="green":
            need(all(unhex(data[k])==v for k,v in expected.items())and data["CONTROL_GLB"]==data["CURRENT_GLB"]and data["CONTROL_RGBA"]==data["CURRENT_RGBA"],"every current actual raw packet and same-host GLB/frame literal")
            glb(data["CURRENT_GLB"])
        markers=sorted(l for l in s.splitlines()if l.startswith("R99_HIERARCHY_NATIVE ")and not re.fullmatch(pat,l))
        need(markers==sorted(RAW[:1]if mode=="red"else RAW),"exact raw native markers and full large checks")
    controls={k:v for k,v in data.items()if k.startswith("CONTROL_")}
    if mode=="green":need(prior is not None and prior["passed"]==1 and prior["controls"]==controls,"genuine exact old healthy control raw same profile")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=controls,packets=data,markers=markers,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def expected_official():
    rs=authored();rows=[]
    for i,r in enumerate(rs):
        p=r["parent"];rows.append(dict(ordinal=i,parent=None if p is None else [0,2,3,4,5,6].index(p),name=r["name"],position=r["local"][:3],scale=r["local"][7:],world=r["world"][12:15],visible=r["visible"],effective=r["effective"]))
    return dict(scope="r188 authored Object3D preorder and updateWorldMatrix positive reference only",revision="188",all=rows,selected=rows[2:4],worldShear=True,hiddenTraverseVisiblePrunes=True,noRenderer=True,noWireBudgetIdentityOrTimingParityClaim=True)
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1 and L(raw)==expected_official(),"actual exact positive r188 reference; no raw wire parity")
    return dict(classification="official_positive_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),reference=L(raw))
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact admitted pinned r188 tar")
    pins={
      "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
      "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
      "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
      "package/src/core/Object3D.js":(44065,"14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7"),
      "package/src/math/Matrix4.js":(34076,"895326cfefdfc4e5a48ed3b56b30da3bec8f080be44cbd2a1fa97f13fcbf8380"),
      "package/src/math/Vector3.js":(28286,"93b692a2f82c7d8cb32afa8c9ecee8ab37b3436718708fad100797bdfcba1ca7"),
      "package/src/math/Quaternion.js":(20496,"6c18e09a14f2d2fa7813e23bb257b3a9df542c5f7ad605f79ab8a99fa3bd8497")}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
        names=t.getnames();need(len(names)==len(set(names)),"unique official names")
        for n,(size,h)in pins.items():f=t.getmember(n);need(f.isfile()and M(t.extractfile(f).read())==dict(bytes=size,sha256=h),"exact official selected file "+n)
    return dict(archive=M(raw),files={n:dict(bytes=s,sha256=h)for n,(s,h)in pins.items()},allExact=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("kind",choices=("core-compile","raw-compile","core-host","raw-host","node","types","official","tar"))
    p.add_argument("--mode",choices=tuple(STATUS),default="red");p.add_argument("--stdout",type=Path,required=True);p.add_argument("--stderr",type=Path);p.add_argument("--exit-code",type=int,default=0);p.add_argument("--prior",type=Path)
    a=p.parse_args();b=a.stdout.read_bytes();er=a.stderr.read_bytes()if a.stderr else b"";prior=L(a.prior.read_bytes())if a.prior else None
    if a.kind.endswith("-compile"):v=native_compile(b,er,a.exit_code,a.kind.split("-")[0])
    elif a.kind.endswith("-host"):v=native_host(b,er,a.exit_code,a.kind.split("-")[0],a.mode,prior)
    elif a.kind=="node":need(not er,"empty actual Node stderr");v=node(b,a.exit_code,a.mode,prior)
    elif a.kind=="types":need(not er,"empty actual TS stderr");v=types(b,a.exit_code,a.mode)
    elif a.kind=="official":need(not er,"empty actual official stderr");v=official(b,a.exit_code)
    else:v=verify_tar(b)
    print(json.dumps(v,sort_keys=True,indent=2))
if __name__=="__main__":main()
