#!/usr/bin/env python3
"""Frozen independent R91 authored part bindings, old and desired raw receipts."""
import argparse
import hashlib
import io
import json
import re
import tarfile
from pathlib import Path

H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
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
TITLES=("existing parallel authored part getters and exact pixels","one aligned owned part packet includes hidden and zero-mask parts","live attachment edits preserve old owned snapshots","strict primitive caps stale IDs and malformed packet ownership")
NAMES=("r91_part_bindings_native_existing_controls","r91_part_bindings_native_order_and_ownership","r91_part_bindings_native_caps_and_stale","r91_part_bindings_native_registry_integrity")
SENTINEL="R91_PART_BINDINGS_REQUIRED"
MARK="# R91_PART_BINDINGS_WEB "
ALL=4294967295
HIGH=2147483648
def row(i,g,m,l):return dict(partIndex=i,geometryId=g,materialId=m,layerMask=l)
def rgba(bits):
    b=bytearray([0,0,0,255]*96*72)
    for i,(cx,cy)in enumerate(((24,54),(72,54),(24,18),(72,18))):
        if not bits&(1<<i):continue
        n=0
        for y in range(cy-6,cy+6):
            for x in range(cx-6,cx+6):
                if 2*abs(2*x+1-2*cx)<2*y+1-2*cy+12:
                    offset=(y*96+x)*4;b[offset:offset+4]=bytes([0,255,0,255]if i%2 else[255,0,0,255]);n+=1
        need(n==72,"independent triangle pixel count")
    return M(b)
def gold(multi):
    a=[row(0,0,0,1),row(1,1,1,HIGH)]if multi else[row(0,0,0,1)]
    b=[row(0,0,0,2),row(1,1,1,2)]if multi else[row(0,1,1,2)]
    return dict(panel=a,peer=b,rgba=rgba(15 if multi else 9))
def expected_cases(mode):
    out=[]
    for entry in ENTRIES:
        multi=entry==ENTRIES[1];g=gold(multi)
        out.append(dict(entry=entry,case="control",gold=g,ownedLegacyArrays=True,groupEmpty=True,sharedMultipart=multi,completeRgba=True,noSnapshotRuntime=True))
        if mode=="red":
            out.extend(dict(entry=entry,case=c+"-absent",gold=g,types=["undefined","undefined"],unchanged=True,errorClass="TypeError")for c in ("bridge","edits","denials"))
        else:
            n=len(g["panel"])-1
            hidden=[dict(x,layerMask=0)if i==n else x for i,x in enumerate(g["panel"])]
            updated=[row(i,2,2,0)if i==n else x for i,x in enumerate(g["panel"])]
            out.extend([dict(entry=entry,case="bridge",gold=g,hidden=hidden,peer=g["peer"],rawCalls=4,owned=True,emptyGroup=True,zeroActive=True,completeRgba=True,noRender=True),
                        dict(entry=entry,case="edits",gold=g,updated=updated,peer=g["peer"],oldOwned=True,exactResources=True,completeRgba=True,noRender=True),
                        dict(entry=entry,case="denials",gold=g,invalidJs=43,invalidJsRawCalls=0,coercions=0,nativeDenials=4 if multi else 3,malformedPackets=17,metadataReads=0,ownedOffset=True,maxUint32Ids=True,disposedRawCalls=0,postRawDisposal=True,atomic=True,completeRgba=True)])
    return out
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();positive=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"actual eight named Node tests and exact process exit")
    for k,v in (("tests",8),("suites",0),("pass",positive),("fail",8-positive),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"actual TAP outcome "+k)
    want=[("ok"if mode=="green"or i%4==0 else"not ok",str(i+1),e+": R91 "+t)for i,(e,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==want,"exact all eight named tests")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S)
    need(len(blocks)==8-positive,"six exact intended old runtime absence guards")
    for b in blocks:
        ll=b.splitlines();need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole native/wrapper absent assertion sentinel")
    rows=[L(x[len(MARK):])for x in lines if x.startswith(MARK)];need(rows==expected_cases(mode),"all complete independent expected rows")
    controls=[x for x in rows if x["case"]=="control"]
    if mode=="green":need(prior and prior["classification"]==STATUS["red"]and prior["witnesses"]==expected_cases("red")and prior["controls"]==controls,"literal prior both actual healthy controls")
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=positive,guardedRed=8-positive,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"current strict TypeScript no diagnostics")
    else:
        need(rc==2,"actual old two strict missing methods exit2")
        p=re.compile(r"(?:.*[/\\])?r91-part-bindings\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'partBindings' does not exist on type 'Scene'\.")
        ms=[p.fullmatch(x)for x in raw.decode().splitlines()]
        need(len(ms)==2 and all(ms),"sole two old strict missing methods")
        for m,(line,col)in zip(ms,[(5,38),(6,40)],strict=True):
            need((int(m[1]),int(m[2]))==(line,col),"exact missing TypeScript method span")
            ds.append(dict(line=line,column=col,code="TS2339",method="partBindings"))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"actual sole old compile red")
    lines=[L(x)for x in raw.splitlines()]
    need(lines[-1]==dict(reason="build-finished",success=False),"actual Cargo compiler failure")
    errors=[x["message"]for x in lines if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    c=[x for x in errors if x["code"]is not None];other=[x for x in errors if x["code"]is None]
    need(len(c)==1 and c[0]["code"]["code"]=="E0599"and(not other or len(other)==1 and other[0]["message"]=="aborting due to 1 previous error"),"only desired method absent; no other compiler errors")
    m=c[0];sp=[x for x in m["spans"]if x["is_primary"]]
    need("no method named \x60node_part_bindings_snapshot\x60"in m["message"]and "TriaEngine"in m["message"] and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith("src/graph/r91_part_bindings_tests.rs")and(sp[0]["line_start"],sp[0]["line_end"],sp[0]["column_start"],sp[0]["column_end"])==(7,7,7,34),"exact sole native method span")
    need("could not compile \x60tria-wasm\x60"in err.decode()and "due to 1 previous error"in err.decode()and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no unrelated compiler failure")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=7,column=7,method="node_part_bindings_snapshot",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
PANEL=[0,0,0,1,1,1,1,HIGH]
PEER=[0,0,0,2,1,1,1,2]
UPDATED=[0,0,0,1,1,2,2,0]
CONTROL="R91_PART_BINDINGS_NATIVE CONTROL panel=[0,0,0,1,1,1,1,2147483648] peer=[0,0,0,2,1,1,1,2] membership=15,1,2,12,0,15 full_rgba=true glb=true picks=true unregistered_old_material_omitted=true"
ORDER="R91_PART_BINDINGS_NATIVE ORDER original=[0,0,0,1,1,1,1,2147483648] updated=[0,0,0,1,1,2,2,0] peer=[0,0,0,2,1,1,1,2] owned=true hidden=true zero_active=true group_empty=true exact_rgba=true glb_unchanged=true no_render=true"
CAPS="R91_PART_BINDINGS_NATIVE CAPS denials=12 maximum=4096 words=16384 over=4097 resources=4 max_resources=65536 exact_rows=true atomic=true stale=true"
REG="R91_PART_BINDINGS_NATIVE REGISTRY ambiguous_material=true ambiguous_geometry=true missing_registration=true stale_handle=true no_partial=true no_mutation=true"
def native_host(raw,err,rc,mode):
    need(rc==0 and not re.search(r"^error",err.decode(),re.M),"actual selected native tests succeeded")
    text=raw.decode();names=NAMES[:1]if mode=="red"else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",text,re.M)==[str(len(names))],"exact actual selected native test count")
    for n in names:need(len(re.findall(r"^test [^\n]*::"+n+r" \.\.\. ok$",text,re.M))==1,"exact named native outcome "+n)
    p={}
    for n,b in re.findall(r"^R91_PART_BINDINGS_NATIVE (CONTROL_PACKET|ORDER_PACKET|MAX_PACKET) (\[[^\n]+\])$",text,re.M):
        need(n not in p,"duplicate current native raw packet");p[n]=L(b)
    want={"CONTROL_PACKET":[PANEL,PEER]}
    if mode=="green":want.update(ORDER_PACKET=[PANEL,UPDATED,PEER],MAX_PACKET=[w for i in range(4096)for w in (i,0,0,1)])
    need(p==want,"all literal old raw/desired ordered and complete 16384-word cap packet")
    markers=sorted(x for x in text.splitlines()if x.startswith("R91_PART_BINDINGS_NATIVE ")and not re.match(r"^R91_PART_BINDINGS_NATIVE (?:CONTROL_PACKET|ORDER_PACKET|MAX_PACKET) ",x))
    need(markers==sorted([CONTROL]if mode=="red"else[CONTROL,ORDER,CAPS,REG]),"exact all native terminal observations")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=p["CONTROL_PACKET"],packets=p,markers=markers,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"actual genuine official source positive")
    want=dict(scope="r188 ordinary explicitly authored Mesh geometry/material and Object3D traversal/layer masks only",revision="188",rows=[dict(name="initial",rows=[[0,0,0,1],[1,1,1,HIGH]]),dict(name="hidden-zero",rows=[[0,0,0,1],[1,1,1,0]]),dict(name="rebound",rows=[[0,0,0,1],[1,0,0,ALL]])],noRenderer=True,noMultipartOrBudgetParityClaim=True)
    v=L(raw);need(v==want,"three literal genuine r188 positive concept rows, no broader parity")
    return dict(classification="official_positive_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),reference=v)
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact shared r188 tar")
    pins={"package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
          "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
          "package/src/objects/Mesh.js":(14315,"420c1074414ad2473d19bbcdca064fb47124ca552364019ebd7efe64b3419e4d"),
          "package/src/core/Layers.js":(2258,"a90037cd68fd934c8e5ec756e78bf9ce3a3b0eedab156e26aaf7b7be8e540a41"),
          "package/src/core/Object3D.js":(44065,"14475d546f106537a84204e4088f3c9b556742e0831b9142bfe383846ec01af7"),
          "package/src/core/BufferGeometry.js":(34902,"79c0b84ed8b320aedad9b3a2e64e114d774989a605c7845fe830d7d09432132d")}
    found={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as z:
        for n,(size,sha)in pins.items():
            a=[x for x in z.getmembers()if x.name==n];need(len(a)==1 and a[0].isfile(),"exact official regular member "+n);b=z.extractfile(a[0]).read()
            need(M(b)==dict(bytes=size,sha256=sha),"literal official source "+n);found[n]=M(b)
            if n=="package/package.json":need(L(b)["version"]=="0.188.0","exact official version")
    return dict(archive=M(raw),version="0.188.0",members=found)
def main():
    p=argparse.ArgumentParser();p.add_argument("--lane",choices=("native-compile","native-host","node","types","official","tar","pure"),required=True);p.add_argument("--mode",choices=("red","green"),default="red")
    for n in ("stdout","stderr","exit","prior","tar"):p.add_argument("--"+n,type=Path)
    a=p.parse_args()
    if a.lane=="pure":v=dict(classification="oracle_only",gold=[gold(False),gold(True)],old=expected_cases("red"),desired=expected_cases("green"),maxPacketWords=16384,noRuntime=True)
    elif a.lane=="tar":v=verify_tar(a.tar.read_bytes())
    else:
        b=a.stdout.read_bytes();rc=int(a.exit.read_text());err=a.stderr.read_bytes()if a.stderr else b""
        if a.lane=="native-compile":v=native_compile(b,err,rc)
        elif a.lane=="native-host":v=native_host(b,err,rc,a.mode)
        elif a.lane=="node":need(not err,"actual Node stderr");v=node(b,rc,a.mode,L(a.prior.read_bytes())if a.prior else None)
        elif a.lane=="types":need(not err,"strict compiler stderr");v=types(b,rc,a.mode)
        else:need(not err,"official positive stderr");v=official(b,rc)
    print(json.dumps(v,sort_keys=True,indent=2))
if __name__=="__main__":main()
