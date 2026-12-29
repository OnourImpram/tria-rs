#!/usr/bin/env python3
"""R96 test-first pure verifier; no native/Web/official runtime."""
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
TITLES=("existing whole tree reverse reference and in-use retirement","one bounded native reverse packet includes hidden and zero masks","live resource rebind duplicate and imported retirement retain owned rows","global counts and strict no-coercion intrinsic transport denials")
CASES=("control","identity","lifetime","denials")
MARK="R96_RESOURCE_USES_WEB "
SENTINEL="R96_RESOURCE_USES_REQUIRED"
NAMES=("r96_resource_uses_native_existing_reference","r96_resource_uses_native_identity_order_and_visibility","r96_resource_uses_native_live_rebind_retire_and_empty","r96_resource_uses_native_exact_caps_and_stale")
ALL=4294967295;HIGH=2147483648
G0=[1,0,1,2,0,2,4,0,0,4,1,HIGH];G1=[1,1,HIGH,2,1,2];M0=[1,0,1,2,0,2,4,1,HIGH,7,0,0];M1=[1,1,HIGH,2,1,2,4,0,0,6,0,2]
NATIVE=[G0,G1,M0,M1,[],[],[6,0,2],[7,0,0]]
def row(n,p,mask):return dict(nodeId=n,partIndex=p,layerMask=mask)
WEB=[[row(1,0,1),row(4,0,0)],[row(2,0,2)],[row(1,0,1),row(7,0,0)],[row(2,0,2),row(4,0,0),row(6,0,2)],[],[],[row(6,0,2)],[row(7,0,0)]]
def words(rows):return [r[k]for r in rows for k in ("nodeId","partIndex","layerMask")]
def gd(x):return H(json.dumps(x,separators=(",",":"),ensure_ascii=False).encode())
def unhex(x):
    need(isinstance(x,str)and len(x)%2==0 and re.fullmatch("[0-9a-f]+",x),"exact raw hexadecimal field")
    return bytes.fromhex(x)
def expected_frame(bits):
    colors=[bytes((0,0,0,255)),bytes((255,0,0,255)),bytes((0,255,0,255))]
    b=bytearray(colors[0]*96*72)
    for i,(cx,cy)in enumerate(((24,54),(72,54),(24,18),(72,18))):
        if not bits&(1<<i):continue
        n=0
        for y in range(cy-6,cy+6):
            for x in range(cx-6,cx+6):
                if 2*abs(2*x+1-2*cx)<2*y+1-2*cy+12:
                    b[(y*96+x)*4:(y*96+x)*4+4]=colors[1+i%2];n+=1
        need(n==72,"independent integer pixel count")
    return bytes(b)
def frame(x,bits):
    b=expected_frame(bits);p=[b"\0\0\0\xff",b"\xff\0\0\xff",b"\0\xff\0\xff"]
    runs=[]
    for i in range(0,len(b),4):
        c=p.index(b[i:i+4])
        if runs and runs[-1][0]==c:runs[-1][1]+=1
        else:runs.append([c,1])
    need(x==dict(bytes=len(b),sha256=H(b),runs=runs),"full independent literal frame/RLE")
def glb(x,parts):
    b=unhex(x);need(len(b)>=28 and b[:12]==struct.pack("<4sII",b"glTF",2,len(b)),"full exact GLB header")
    n,typ=struct.unpack_from("<I4s",b,12);need(typ==b"JSON"and n%4==0 and 20+n+8<=len(b),"one bounded JSON chunk")
    j=L(b[20:20+n]);m,t=struct.unpack_from("<I4s",b,20+n)
    need(t==b"BIN\0"and m%4==0 and m==len(b)-(28+n),"one full bounded BIN chunk")
    need(j["asset"]["version"]=="2.0"and len(j["buffers"])==1 and 0<=m-j["buffers"][0]["byteLength"]<=3,"complete embedded asset")
    data=b[28+n:]
    # The two visible authored nodes are exact old-reference triangles; the
    # entire GLB is retained literally across old/current, including hidden nodes.
    nodes=[v for v in j["nodes"]if v.get("name")in ("panel","peer")]
    need(sorted(v["name"]for v in nodes)==["panel","peer"],"literal named visible old nodes")
    for node in nodes:
        pr=j["meshes"][node["mesh"]]["primitives"];need(len(pr)==parts,"actual authored visible primitive count")
        for i,r in enumerate(pr):
            a=j["accessors"][r["attributes"]["POSITION"]];v=j["bufferViews"][a["bufferView"]]
            o=v.get("byteOffset",0)+a.get("byteOffset",0)
            need(a["type"]=="VEC3"and a["componentType"]==5126 and a["count"]==3 and v["buffer"]==0 and v.get("byteStride",12)==12 and o%4==0 and 0<=o<=len(data)-36,"bounded real authored POSITION")
            side=(-1 if i==0 else 1)if parts==2 else(-1 if node["name"]=="panel"else 1)
            need(list(struct.unpack_from("<9f",data,o))==[side-.25,-.25,0.,side+.25,-.25,0.,side,.25,0.],"literal authored triangle coordinates")
    return M(b)
def gold(g,asset):
    need(set(g)=={"rows","frame","glb","picks","imported"}and g["rows"]==WEB and g["picks"]==[1,2],"exact owned old reverse gold")
    frame(g["frame"],9);glb(g["glb"],1)
    imp=g["imported"]
    if not asset:need(imp is None,"no unsupported asset route")
    else:
        need(set(imp)=={"ids","g","m","rows","frame","glb"}and sorted(imp["ids"])==[0,1,2]and imp["g"]==imp["m"]==[0,1],"exact imported registered closure")
        _,a,b=imp["ids"]
        want=[sorted([row(a,0,1),row(b,0,2)],key=lambda r:r["nodeId"]),sorted([row(a,1,HIGH),row(b,1,2)],key=lambda r:r["nodeId"])]
        need(imp["rows"]==want,"independent imported multi-part masks and IDs");frame(imp["frame"],15);glb(imp["glb"],2)
def rows_validate(rows,mode,prior=None):
    need(mode in STATUS and len(rows)==8,"complete eight source/installed rows");controls=[]
    for i,entry in enumerate(ENTRIES):
        r=rows[4*i];g=r["gold"];gold(g,i==1)
        imp=None if i==0 else dict(external=3,rows=[row(3,0,ALL)],removed=True)
        need(r==dict(entry=entry,case="control",gold=g,geometryUsers=2,materialUsers=2,importedOld=imp,unboundClones=True,unchanged=True),"literal old healthy control and external imported lifetime")
        controls.append(r)
        for j,case in enumerate(CASES[1:],1):
            z=rows[4*i+j];base=dict(entry=entry,goldDigest=gd(g))
            if mode=="red":want=base|dict(case=case+"-absent",types=["undefined","undefined"],errorClass="TypeError",rawErrorClass="TypeError",unchanged=True)
            elif case=="identity":
                frame(z["black"],0)
                want=base|dict(case=case,rows=WEB,raw=[words(x)for x in WEB],rawCalls=8,black=z["black"],importedRows=None if i==0 else g["imported"]["rows"],owned=True,hiddenAndZero=True,sortedIds=True,noMutation=True)
            elif case=="lifetime":
                frame(z["final"],8)
                life=None if i==0 else dict(external=3,prior=g["imported"]["rows"][0],surviving=[row(3,0,ALL)],ownedAfterDispose=True)
                want=base|dict(case=case,held=WEB[0],heldM=WEB[2],after=[row(4,0,0)],afterM=[row(7,0,0)],more=[row(4,0,0),row(8,0,0)],final=z["final"],importedLife=life,retired=True,ownedAfterDispose=True)
            else:
                want=base|dict(case=case,invalidJs=48,rawCalls=0,coercions=0,malformedPackets=17,metadataReads=0,rawDenials=10,emptyZeroCaps=True,disposedPrePost=True,offsetOwned=True,noIdConsumed=True,unchanged=True)
            need(z==want,"exact desired versus sole absence row "+entry+" "+case)
    need({k:v for k,v in controls[0]["gold"].items()if k!="imported"}=={k:v for k,v in controls[1]["gold"].items()if k!="imported"},"both CPU-capable common authored raw states exact")
    if mode=="green":
        need(prior and prior["classification"]==STATUS["red"]and prior["positive"]==2 and prior["guardedRed"]==6 and prior["controls"]==controls,"literal complete prior healthy control")
        rows_validate(prior["witnesses"],"red")
    return controls
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();p=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"exact actual focused Node status")
    for k,v in (("tests",8),("suites",0),("pass",p),("fail",8-p),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"exact TAP "+k)
    want=[("ok"if mode=="green"or i%4==0 else"not ok",str(i+1),e+": R96 "+t)for i,(e,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==want,"exact eight actual named tests")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(blocks)==8-p,"only six intended missing API sentinel failures")
    for b in blocks:
        ll=b.splitlines()
        need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole guarded absence")
    rows=[L(l[len("# "+MARK):])for l in lines if l.startswith("# "+MARK)]
    controls=rows_validate(rows,mode,prior)
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=p,guardedRed=8-p,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"actual strict no diagnostics")
    else:
        need(rc==2,"old exact compiler exit")
        regex=re.compile(r"(?:.*[/\\])?r96-resource-uses\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'resourceUses' does not exist on type 'Scene'\.")
        ms=[regex.fullmatch(x)for x in raw.decode().splitlines()];need(len(ms)==2 and all(ms),"sole two missing-method positives")
        for m,(line,col)in zip(ms,[(4, 107), (5, 109)],strict=True):
            need((int(m[1]),int(m[2]))==(line,col),"exact old positive method span")
            ds.append(dict(line=line,column=col,code="TS2339",method="resourceUses"))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"actual missing native method compiler exit")
    a=[L(x)for x in raw.splitlines()];need(a[-1]==dict(reason="build-finished",success=False),"actual failed Cargo build")
    errors=[x["message"]for x in a if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    coded=[x for x in errors if x["code"]is not None];other=[x for x in errors if x["code"]is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599"and (not other or len(other)==1 and other[0]["message"]=="aborting due to 1 previous error"),"sole exact E0599")
    m=coded[0];sp=[x for x in m["spans"]if x["is_primary"]]
    need(m["message"]=="no method named `resource_node_uses` found for reference `&TriaEngine` in the current scope"and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith("src/graph/r96_resource_uses_tests.rs")and (sp[0]["line_start"],sp[0]["line_end"],sp[0]["column_start"],sp[0]["column_end"])==(8,8,7,25),"exact deliberate missing native method and span")
    need(sp[0]["byte_end"]-sp[0]["byte_start"]==18 and sp[0]["text"]==[dict(text="    e.resource_node_uses(kind,id,nodes,parts)",highlight_start=7,highlight_end=25)],"exact full primary source line and token")
    need("could not compile `tria-wasm`"in err.decode()and "due to 1 previous error"in err.decode()and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no unrelated compiler error")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=8,column=7,method="resource_node_uses",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
CONTROL="R96_RESOURCE_USES_NATIVE CONTROL nodes=8 parts=8 geometry_users=3 geometry_occurrences=4 material_users=4 full_frame=true hidden=true clones_unbound=true"
IDENTITY="R96_RESOURCE_USES_NATIVE IDENTITY handle_not_arc=true sorted_ids=true repeated_parts=true hidden_and_zero_masks=true line_point=true deforming_authored=true no_render_or_mutation=true owned=true"
EDIT="R96_RESOURCE_USES_NATIVE EDIT rebind=true duplicate=true remove=true unbound=true retired=true owned=true exact_zero_caps=true"
DENY="R96_RESOURCE_USES_NATIVE DENIAL typed=19 global_counts_include_nonmatches=true duplicate_or_missing_reverse=true stale_node=true stale_target_and_counterpart=true unselected_stale_not_resolved=true no_id_consumed=true"
def native_host(raw,err,rc,mode):
    s=raw.decode();need(rc==0 and not re.search(r"^error",err.decode(),re.M),"actually successful selected native tests")
    names=NAMES[:1]if mode=="red"else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact selected count")
    found=re.findall(r"^test [^\n]*::(r96_resource_uses_native_[^ ]+) \.\.\. ok$",s,re.M);need(sorted(found)==sorted(names),"actual exact native names")
    pat=r"^R96_RESOURCE_USES_NATIVE (CONTROL_ROWS|CONTROL_RGBA|CONTROL_GLB|IDENTITY_ROWS|DEFORM_ROWS|EDIT_ROWS) ([^\n]+)$";data={}
    for n,b in re.findall(pat,s,re.M):
        need(n not in data,"unique native raw row");data[n]=L(b)if n.endswith("_ROWS")else b
    need(unhex(data["CONTROL_RGBA"])==expected_frame(15),"complete native frame oracle");glb(data["CONTROL_GLB"],2)
    controls=dict(CONTROL_ROWS=NATIVE,CONTROL_RGBA=expected_frame(15).hex(),CONTROL_GLB=data["CONTROL_GLB"])
    want=dict(controls)
    if mode=="green":want.update(IDENTITY_ROWS=NATIVE,DEFORM_ROWS=[[8,1,0],[9,0,HIGH],[8,1,0,9,0,HIGH]],EDIT_ROWS=[G0,M0,G0[3:],[2,0,2,4,0,0,4,1,HIGH,8,0,0,8,1,HIGH]])
    need(data==want,"all complete literal native controls/rows")
    markers=sorted(l for l in s.splitlines()if l.startswith("R96_RESOURCE_USES_NATIVE ")and not re.fullmatch(pat,l));need(markers==sorted([CONTROL]if mode=="red"else[CONTROL,IDENTITY,EDIT,DENY]),"exact native terminal markers")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=controls,packets=data,markers=markers,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"actual positive official comparison only")
    before=[[["hidden clone",HIGH],["line",2],["panel",1]],[["hidden clone",HIGH],["panel",1],["point",0]],[["point",0]],[["line",2]],[["independent",7]],[["independent",7]]]
    visible=[[["line",2],["panel",1]],[["panel",1],["point",0]]]
    after=[[["panel",1]],[["panel",1],["point",0]],[["hidden clone",HIGH],["independent",7]],[["hidden clone",HIGH],["independent",7]],[]]
    want=dict(scope="r188 authored Object3D traversal and exact geometry/material reference equality",revision="188",before=before,visible=visible,after=after,hiddenAndZeroMasks=True,cloneIdentity=True,reassignDetach=True,noRenderer=True,noTriaPartIdBudgetOrDisposalParity=True)
    need(L(raw)==want,"literal positive authored Three.js reference rows")
    return dict(classification="official_positive_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),reference=want)
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact pinned original r188 tar")
    pins={
      "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
      "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
      "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
      "package/src/core/Object3D.js":(44065,"14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7"),
      "package/src/objects/Mesh.js":(14315,"420c1074414ad2473d19bbcdca064fb47124ca552364019ebd7efe64b3419e4d"),
      "package/src/objects/Line.js":(9040,"b9dcb1f7d269e4a954dcfbf89a86aef49e6e607eaa1f231760ba8e9adfd3b268"),
      "package/src/objects/Points.js":(6398,"7d9dd5dd46aa654cd1a660bbb5a93f0d6169bdf6c65573bb1fac8fca29765360"),
      "package/src/core/BufferGeometry.js":(34902,"79c0b84ed8b320aedad9b3a2e64e114d774989a605c7845fe830d7d09432132d"),
      "package/src/materials/Material.js":(44330,"f9693fb139a7bb39b4416818c5c3e3304fb7b8ff47c23434871c2ec1026caf2d"),
      "package/src/core/Layers.js":(2258,"a90037cd68fd934c8e5ec756e78bf9ce3a3b0eedab156e26aaf7b7be8e540a41")}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
        names=t.getnames();need(len(names)==len(set(names)),"unique official source members")
        for n,(size,h)in pins.items():
            m=t.getmember(n);need(m.isfile()and M(t.extractfile(m).read())==dict(bytes=size,sha256=h),"literal official reference source "+n)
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
    elif x.kind=="official":need(not err,"actual official stderr");r=official(b,x.rc)
    else:need(x.rc==0 and not err,"literal source reference");r=verify_tar(b)
    data=C(r)+b"\n"
    if x.out:x.out.write_bytes(data)
    else:print(data.decode(),end="")
if __name__=="__main__":main()
