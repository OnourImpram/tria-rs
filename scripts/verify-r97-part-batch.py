#!/usr/bin/env python3
"""R97 test-first pure verifier; no native/Web/official runtime."""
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
TITLES=("existing one-part atomic call cannot transact a sequence","one batch matches the complete manual final state","late bad records and stale resources do not commit","strict primitive and owned packet transport at the raw boundary")
CASES=("control","atomic","denials","transport")
MARK="R97_PART_BATCH_WEB "
SENTINEL="R97_PART_BATCH_REQUIRED"
NAMES=("r97_part_batch_native_existing_partial","r97_part_batch_native_atomic_identity_order","r97_part_batch_native_final_pairs_and_denials","r97_part_batch_native_exact_cap")
ALL=4294967295;HIGH=2147483648
def row(p,g,m,l):return dict(partIndex=p,geometryId=g,materialId=m,layerMask=l)
def use_row(n,p,l):return dict(nodeId=n,partIndex=p,layerMask=l)
def gd(x):return H(C(x))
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
def glb(x, panel, peer):
    b=unhex(x);need(len(b)>=28 and b[:12]==struct.pack("<4sII",b"glTF",2,len(b)),"full GLB header")
    n,typ=struct.unpack_from("<I4s",b,12);need(typ==b"JSON" and n%4==0 and 20+n+8<=len(b),"bounded JSON chunk")
    j=L(b[20:20+n]);m,t=struct.unpack_from("<I4s",b,20+n)
    need(t==b"BIN\0" and m%4==0 and m==len(b)-(28+n),"one full bounded BIN chunk")
    need(j["asset"]["version"]=="2.0" and len(j["buffers"])==1 and 0<=m-j["buffers"][0]["byteLength"]<=3,"complete embedded asset")
    data=b[28+n:]
    for name,sides in (("panel",panel),("peer",peer)):
        nodes=[v for v in j["nodes"] if v.get("name")==name]
        need(len(nodes)<=1 and (not sides or len(nodes)==1),"literal visible named node "+name)
        pr=j["meshes"][nodes[0]["mesh"]]["primitives"] if nodes and "mesh" in nodes[0] else []
        need(len(pr)==len(sides),"authored visible primitive count "+name)
        for r,side in zip(pr,sides,strict=True):
            a=j["accessors"][r["attributes"]["POSITION"]];v=j["bufferViews"][a["bufferView"]]
            o=v.get("byteOffset",0)+a.get("byteOffset",0)
            need(a["type"]=="VEC3" and a["componentType"]==5126 and a["count"]==3 and v["buffer"]==0 and v.get("byteStride",12)==12 and o%4==0 and 0<=o<=len(data)-36,"bounded authored POSITION")
            need(list(struct.unpack_from("<9f",data,o))==[side-.25,-.25,0.,side+.25,-.25,0.,side,.25,0.],"literal triangle coordinates")
            material=j["materials"][r["material"]];need(material["pbrMetallicRoughness"]["baseColorFactor"]==([1.,0.,0.,1.] if side<0 else [0.,1.,0.,1.]),"literal material base color")
    return M(b)
def gold(g, multi):
    need(set(g)=={"ids","panel","peer","rgba","glb"} and sorted(g["ids"])==[0,1,2],"literal authored fixture IDs")
    a=[row(0,0,0,1),row(1,1,1,HIGH)] if multi else [row(0,0,0,1)]
    b=[row(0,0,0,2),row(1,1,1,2)] if multi else [row(0,1,1,2)]
    need(g["panel"]==a and g["peer"]==b,"literal current attachment order")
    frame(g["rgba"],15 if multi else 9);glb(g["glb"],[-1,1] if multi else [-1],[-1,1] if multi else [1])
    _,node,peer=g["ids"]
    uses=sorted([use_row(node,0,1),use_row(peer,0,2)],key=lambda x:x["nodeId"]) if multi else [use_row(node,0,1)]
    return uses,[row(0,2,2,HIGH),row(1,3,3,0)] if multi else [row(0,2,2,0)]
def rows_validate(rows,mode,prior=None):
    need(mode in STATUS and len(rows)==8,"complete eight source/installed marker rows")
    controls=[]
    for i,entry in enumerate(ENTRIES):
        r=rows[4*i];g=r["gold"];multi=i==1;uses,manual=gold(g,multi)
        partial=[row(0,2,2,HIGH)]+g["panel"][1:]
        frame(r["manualFrame"],13 if multi else 8)
        glb(r["manualGlb"],[-1] if multi else [],[-1,1] if multi else [1])
        need(r==dict(entry=entry,case="control",gold=g,oldUses=uses,partial=partial,manual=manual,manualGlb=r["manualGlb"],manualFrame=r["manualFrame"],oldLateFailurePartial=True,oldSingleAtomic=True,wholeNodePartCountRetained=True,peer=True,oldOwned=True),"literal old healthy and partial sequence/reference")
        controls.append(r)
        for k,case in enumerate(CASES[1:],1):
            x=rows[4*i+k];base=dict(entry=entry,goldDigest=gd(g))
            if mode=="red":
                want=base|dict(case=case+"-absent",types=["undefined","undefined"],unchanged=True,errorClass="TypeError",rawErrorClass="TypeError")
            elif case=="atomic":
                frame(x["changed"],13 if multi else 8);frame(x["hidden"],0)
                want=base|dict(case=case,updated=manual,glb=r["manualGlb"],changed=r["manualFrame"],hidden=x["hidden"],rawCalls=1,returnThis=True,oldOwned=True,exactPeer=True,reverseUses=True,hiddenRestore=True,subsetRetained=multi,noRender=True,noOp=True)
            elif case=="denials":
                want=base|dict(case=case,nativeDenials=13 if multi else 10,rawDenials=6,lateRawCalls=1,atomic=True,noIdConsumed=True,rawPositive=True,frameUnchanged=True)
            else:
                want=base|dict(case=case,invalidJs=97,invalidRawCalls=0,coercions=0,metadataReads=0,offsetOwned=True,arrayReadOnce=True,maxTransportWords=16384,maxTransportCalls=1,disposedPreMidPost=True,unchanged=True)
            need(x==want,"exact desired or sole guarded absence "+entry+" "+case)
    if mode=="green":
        need(prior and prior["classification"]==STATUS["red"] and prior["positive"]==2 and prior["guardedRed"]==6 and prior["controls"]==controls,"literal complete genuine old healthy rows")
        rows_validate(prior["witnesses"],"red")
    return controls
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();p=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"exact actual focused Node status")
    for k,v in (("tests",8),("suites",0),("pass",p),("fail",8-p),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"exact TAP "+k)
    want=[("ok"if mode=="green"or i%4==0 else"not ok",str(i+1),e+": R97 "+t)for i,(e,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==want,"exact eight actual named tests")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(blocks)==8-p,"only six intended missing API sentinel failures")
    for b in blocks:
        ll=b.splitlines()
        need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole guarded absence")
    rows=[L(l[len("# "+MARK):])for l in lines if l.startswith("# "+MARK)]
    controls=rows_validate(rows,mode,prior)
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=p,guardedRed=8-p,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def node_spec(raw,rc,prior):
    """Read-only exact focused projection of a successful full source spec log.
    The caller separately verifies whole-suite aggregate counts and prior paths.
    """
    s=raw.decode();need(rc==0,"actual successful full source spec")
    names=[e+": R97 "+t for e in ENTRIES for t in TITLES]
    observed=[m[1] for l in s.splitlines() if (m:=re.fullmatch(r"[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)",l)) and m[1] in names]
    need(observed==names,"exact eight named selected source spec tests")
    lines=[l[len(MARK):] for l in s.splitlines() if l.startswith(MARK)]
    need(len(lines)==8 and all(len(l.encode())<65536 for l in lines),"complete bounded raw source spec markers")
    rows=[L(l) for l in lines];controls=rows_validate(rows,"green",prior)
    return dict(classification=STATUS["green"],rc=rc,tests=8,positive=8,guardedRed=0,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"actual strict no diagnostics")
    else:
        need(rc==2,"actual old compiler exit")
        rg=re.compile(r"(?:.*[/\\])?r97-part-batch\.types\.ts\((\d+),(\d+)\): error (TS2339|TS2551): Property 'replaceParts' does not exist on type 'Scene'\.( Did you mean 'replacePart'\?)?")
        mt=[rg.fullmatch(s) for s in raw.decode().splitlines()]
        need(len(mt)==2 and all(mt),"sole two literal missing-method positives (optional exact adjacent-name suggestion)")
        for m,span in zip(mt,[(4,36),(5,40)],strict=True):
            need((int(m[1]),int(m[2]))==span and (m[3]=="TS2551")==bool(m[4]),"exact missing method positive span/code")
            ds.append(dict(line=span[0],column=span[1],code=m[3],method="replaceParts",suggestion="replacePart" if m[4] else None))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"actual missing native method compiler exit")
    a=[L(x) for x in raw.splitlines()];need(a[-1]==dict(reason="build-finished",success=False),"actual failed Cargo build")
    errors=[x["message"] for x in a if x.get("reason")=="compiler-message" and x["message"]["level"]=="error"]
    coded=[x for x in errors if x["code"] is not None];other=[x for x in errors if x["code"] is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599" and (not other or len(other)==1 and other[0]["message"]=="aborting due to 1 previous error"),"sole E0599")
    m=coded[0];sp=[x for x in m["spans"] if x["is_primary"]]
    need(m["message"]=="no method named `replace_node_part_bindings` found for mutable reference `&mut TriaEngine` in the current scope" and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith("src/graph/r97_part_batch_tests.rs") and (sp[0]["line_start"],sp[0]["line_end"],sp[0]["column_start"],sp[0]["column_end"])==(10,10,7,33),"exact deliberate missing native method and span")
    need(sp[0]["byte_end"]-sp[0]["byte_start"]==26 and sp[0]["text"]==[dict(text="    e.replace_node_part_bindings(n, packet, cap)",highlight_start=7,highlight_end=33)],"exact source line and token")
    need("could not compile `tria-wasm`" in err.decode() and "due to 1 previous error" in err.decode() and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no unrelated compiler failure")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=10,column=7,method="replace_node_part_bindings",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
CONTROL="R97_PART_BATCH_NATIVE CONTROL old_late_failure_partial=true old_single_atomic=true manual_reference=true peer=true reverse_uses=true"
ATOMIC="R97_PART_BATCH_NATIVE ATOMIC unsorted=true late_failure_atomic=true no_op=true owned=true arc_identity=true hidden=true zero_mask=true high_mask=true subset=true peer=true reverse_uses=true no_render=true"
DENY="R97_PART_BATCH_NATIVE DENIAL typed=28 complementary_uv=true selected_topology=true static_line_sibling_retained=true deformation=true stale_unselected=true no_id_consumed=true no_op_validates=true"
CAP="R97_PART_BATCH_NATIVE CAP parts=4096 words=16384 typed=3 all_ordinals=true no_op=true"
def native_host(raw,err,rc,mode):
    s=raw.decode();need(rc==0 and not re.search(r"^error",err.decode(),re.M),"actual successful native tests")
    names=NAMES[:1] if mode=="red" else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"exact selected native count")
    need(sorted(re.findall(r"^test [^\n]*::(r97_part_batch_native_[^ ]+) \.\.\. ok$",s,re.M))==sorted(names),"actual exact native names")
    pat=r"^R97_PART_BATCH_NATIVE (CONTROL_ROWS|CONTROL_RGBA|CONTROL_MANUAL_GLB|CONTROL_GLB|ATOMIC_ROWS|ATOMIC_RGBA|ATOMIC_GLB|MAX_PACKET) ([^\n]+)$"
    data={}
    for key,val in re.findall(pat,s,re.M):
        need(key not in data,"unique full native raw field")
        data[key]=L(val) if key.endswith("_ROWS") or key=="MAX_PACKET" else val
    before=[0,0,0,1,1,1,1,HIGH];partial=[0,2,2,HIGH,1,1,1,HIGH];final=[0,2,2,HIGH,1,3,3,0];peer=[0,0,0,2,1,1,1,2];uses=[1,0,1,2,0,2]
    need(unhex(data["CONTROL_RGBA"])==expected_frame(13),"complete old manual frame")
    glb(data["CONTROL_GLB"],[-1,1],[-1,1]);glb(data["CONTROL_MANUAL_GLB"],[-1],[-1,1])
    controls=dict(CONTROL_ROWS=[before,partial,final,peer,uses],CONTROL_RGBA=expected_frame(13).hex(),CONTROL_GLB=data["CONTROL_GLB"],CONTROL_MANUAL_GLB=data["CONTROL_MANUAL_GLB"])
    want=dict(controls)
    if mode=="green":
        need(unhex(data["ATOMIC_RGBA"])==expected_frame(13),"complete desired batch frame")
        glb(data["ATOMIC_GLB"],[-1],[-1,1]);need(data["ATOMIC_GLB"]==data["CONTROL_MANUAL_GLB"],"same-host complete old manual versus atomic GLB")
        want.update(ATOMIC_ROWS=[before,final,uses],ATOMIC_RGBA=expected_frame(13).hex(),ATOMIC_GLB=data["ATOMIC_GLB"],MAX_PACKET=[x for i in range(4096) for x in (i,2,2,0 if i%2==0 else HIGH)])
    need(data==want,"all literal native complete raw rows and 4096 boundary")
    markers=sorted(l for l in s.splitlines() if l.startswith("R97_PART_BATCH_NATIVE ") and not re.fullmatch(pat,l))
    need(markers==sorted([CONTROL] if mode=="red" else [CONTROL,ATOMIC,DENY,CAP]),"exact terminal marker set")
    return dict(classification="old_healthy_control" if mode=="red" else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=controls,packets=data,markers=markers,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"actual positive official reference only")
    groups=[[0,3,0],[3,3,1]];peer=[0,[0,1],HIGH]
    want=dict(scope="r188 BufferGeometry groups and separate Mesh material/geometry/layer assignments",revision="188",rows=[
        dict(name="initial",groups=groups,panel=[0,[0,1],1],peer=peer),
        dict(name="independent assignments",groups=groups,panel=[1,[2,0],0],peer=peer),
        dict(name="hidden rebind",groups=groups,panel=[1,[1,2],HIGH],peer=peer)],noRenderer=True,independentReferenceIdentity=True,noAtomicMultipartBudgetParityClaim=True)
    need(L(raw)==want,"literal official groups and assignment rows")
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
