#!/usr/bin/env python3
"""Literal R94 test-first texture material-use observations. No renderer or runtime in this guard."""
import argparse,base64,hashlib,io,json,re,struct,tarfile,zlib
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(v,m):
    if not v:raise ValueError(m)
def L(b):
    def unique(xs):
        a={}
        for k,v in xs:need(k not in a,"duplicate key "+k);a[k]=v
        return a
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
ENTRIES=("CPU","GPU-capable CPU")
TITLES=("existing material texture identities and removal controls","ordered bounded material-use rows without draw or pixel access","live material rebinding imported ownership and retirement","strict primitive cap and packet transport atomic denials")
MARK="R94_TEXTURE_USES_WEB "
SENTINEL="R94_TEXTURE_MATERIAL_USES_REQUIRED"
NAMES=("r94_texture_material_uses_native_existing_lifetime_controls","r94_texture_material_uses_native_ordered_owned_and_bounded","r94_texture_material_uses_native_live_edits_and_retirement","r94_texture_material_uses_native_atomic_denials_and_sparse_limit")
SLOTS=("texture","normalTexture","metallicRoughnessTexture","occlusionTexture","emissiveTexture","matcapTexture")
INITIAL=[[0]*6,[0]*6,[0,-1,-1,-1,-1,-1],[1,-1,-1,-1,-1,-1],[2,-1,-1,-1,-1,-1]]
T0=[0,63,1,63,2,1];T1=[3,1];T2=[5,1];REB=[0,63,1,52,2,1];PEER=[1,1,3,1];AFTER=[1,52,2,1]
RED=b"\xff\x00\x00\xff";GREEN=b"\x00\xff\x00\xff";BLACK=b"\x00\x00\x00\xff"
def records(words):
    need(len(words)%2==0,"literal pair stride")
    return [dict(materialId=words[i],slots=[v for k,v in enumerate(SLOTS)if words[i+1]&(1<<k)])for i in range(0,len(words),2)]
def frame(color):
    b=bytearray(BLACK*96*72)
    for left in (24,60):
        for y in range(30,42):
            for x in range(left,left+12):
                h=4*(96*y+x);b[h:h+4]=color
    return bytes(b)
def pixel(color,space=1):
    return struct.pack("<7I",1,1,space,2,2,1,0)+color
def decode(s):
    need(isinstance(s,str),"canonical base64 string")
    b=base64.b64decode(s,validate=True)
    need(base64.b64encode(b).decode()==s,"literal canonical base64")
    return b
def inflated(s):
    b=decode(s);d=zlib.decompressobj()
    v=d.decompress(b,96*72*4+1)
    need(d.eof and not d.unused_data and not d.unconsumed_tail and len(v)==96*72*4,"complete bounded lossless raw updated frame")
    return v
def glb(s):
    b=decode(s);need(20<=len(b)<65536 and b[:4]==b"glTF"and struct.unpack_from("<II",b,4)==(2,len(b)),"literal supported GLB header")
    at=12;chunks=[]
    while at<len(b):
        need(at+8<=len(b),"complete GLB chunk header")
        size,kind=struct.unpack_from("<I4s",b,at);at+=8
        need(size%4==0 and at+size<=len(b),"complete aligned GLB chunk")
        chunks.append((kind,b[at:at+size]));at+=size
    need(at==len(b)and [k for k,_ in chunks]==[b"JSON",b"BIN\x00"],"complete one GLB JSON/BIN pair")
    j=L(chunks[0][1]);binary=chunks[1][1];need(j["asset"]["version"]=="2.0","actual glTF 2")
    selected=[]
    for name in ("left","right"):
        nodes=[n for n in j["nodes"]if n.get("name")==name]
        need(len(nodes)==1 and "mesh"in nodes[0],"both exact visible exported nodes")
        primitives=j["meshes"][nodes[0]["mesh"]]["primitives"]
        need(len(primitives)==1,"one retained visible primitive")
        selected.append(primitives[0]["material"])
    need(selected[0]==selected[1],"same material used by both visible nodes")
    mat=j["materials"][selected[0]];tex=mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    img=j["images"][j["textures"][tex]["source"]];v=j["bufferViews"][img["bufferView"]];a=v.get("byteOffset",0);n=v["byteLength"]
    need(v.get("buffer",0)==0 and a>=0 and n>0 and a+n<=len(binary),"complete exact embedded image extent")
    png=binary[a:a+n];need(png[:8]==b"\x89PNG\r\n\x1a\n"and struct.unpack_from(">II",png,16)==(1,1),"ordinary embedded 1x1 image")
    return b
def gold(g):
    need(set(g)=={"ids","slots","packets","rgba","glb","json","oldRemoveCount","oldLinearRequired"} and g["ids"]==[0,1,2,3,5] and g["slots"]==INITIAL and g["packets"]==[pixel(RED).hex()]*4 and g["oldRemoveCount"]==3 and g["oldLinearRequired"]is True,"literal old six authored slot controls and exact legacy count")
    need(decode(g["rgba"])==frame(RED),"complete independent 288 red pixel RGBA frame")
    glb(g["glb"]);j=L(g["json"]);need(isinstance(j,dict)and all(x in g["json"]for x in ('"left"','"right"')),"complete prior canonical JSON scene")
    return g
def gd(g):
    return H(json.dumps(g,separators=(",",":"),ensure_ascii=False).encode())
def imp(entry,current):
    if entry=="CPU":return None
    v=dict(texture=0,material=0,clone=1,oldSourceRemoved=True,cloneProtectedTexture=True,released=True)
    if current:v.update(before=records([0,1,1,1]),after=records([1,1]))
    return v
def rows_validate(rows,mode,prior=None):
    need(len(rows)==8 and mode in STATUS,"exact eight current or old raw marker rows")
    controls=[]
    for i,entry in enumerate(ENTRIES):
        row=rows[4*i];g=gold(row["gold"]);controls.append(row)
        need(inflated(row["updatedDeflate"])==frame(GREEN),"complete actual updated legacy frame")
        want=dict(entry=entry,case="control",gold=g,updatedDeflate=row["updatedDeflate"],importedControl=imp(entry,False),legacyRebind=True,clonePixels=True,retiredDenied=True,nextId=4)
        need(row==want,"genuine complete retained healthy row")
        for j,kind in enumerate(("ordered","edit","deny"),1):
            z=rows[4*i+j];base=dict(entry=entry,goldDigest=gd(g))
            if mode=="red":want=base|dict(case=kind+"-absent",types=["undefined","undefined"],errorClass="TypeError",unchanged=True)
            elif kind=="ordered":want=base|dict(case=kind,rows=[T0,T1,T2,[]],oneRawPerQuery=4,legacyCalls=0,owned=True,noRender=True,unchanged=True)
            elif kind=="edit":
                need(decode(z["updated"])==frame(GREEN),"full actual desired live rebind/edit frame")
                want=base|dict(case=kind,rows=[REB,PEER,AFTER,[2,1],[],PEER],updated=z["updated"],importedCurrent=imp(entry,True),sameId=True,oldOwned=True,clonePixels=True,retiredDenied=True,nextId=4)
            else:want=base|dict(case=kind,invalidJs=37,invalidJsRawCalls=0,coercions=0,nativeDenials=8,malformedPackets=16,metadataReads=0,offsetOwned=True,fullLiveCap=True,emptyZero=True,staleRejected=True,disposedRawCalls=0,postRawDisposal=True,nextId=4,unchanged=True)
            need(z==want,"literal intended old/desired raw "+entry+" "+kind)
    need(controls[0]["gold"]==controls[1]["gold"],"both entries same complete actual old fixture bytes")
    if mode=="green":
        need(prior and prior["classification"]==STATUS["red"]and prior["positive"]==2 and prior["guardedRed"]==6 and prior["controls"]==controls,"literal genuine old two actual full controls")
        rows_validate(prior["witnesses"],"red")
    return controls
def node(raw,rc,mode,prior=None):
    s=raw.decode();lines=s.splitlines();positive=2 if mode=="red"else 8
    need(rc==(1 if mode=="red"else 0)and lines[0]=="TAP version 13"and lines.count("1..8")==1,"actual focused Node plan/exit")
    for k,v in (("tests",8),("suites",0),("pass",positive),("fail",8-positive),("cancelled",0),("skipped",0),("todo",0)):
        need(re.findall(r"^# "+k+r" (\d+)$",s,re.M)==[str(v)],"actual TAP exact "+k)
    want=[("ok"if mode=="green"or i%4==0 else"not ok",str(i+1),e+": R94 "+t)for i,(e,t)in enumerate((e,t)for e in ENTRIES for t in TITLES)]
    need(re.findall(r"^(ok|not ok) (\d+) - (.+)$",s,re.M)==want,"exact eight named TAP outcomes")
    blocks=re.findall(r"^not ok [^\n]+\n(.*?^  \.\.\.$)",s,re.M|re.S);need(len(blocks)==8-positive,"exact six genuine old red")
    for b in blocks:
        ll=b.splitlines()
        need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1 and [x for x in ll if x.startswith("  error:")]==["  error: '"+SENTINEL+"'"],"sole exact intended genuine missing API sentinel")
    rows=[L(x[len("# "+MARK):])for x in lines if x.startswith("# "+MARK)]
    controls=rows_validate(rows,mode,prior)
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=positive,guardedRed=8-positive,controls=controls,witnesses=rows,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    ds=[]
    if mode=="green":need(rc==0 and not raw,"actual current strict zero diagnostics")
    else:
        need(rc==2,"actual old strict exit")
        p=re.compile(r"(?:.*[/\\])?r94-texture-material-uses\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'materialUses' does not exist on type 'Textures'\.")
        ms=[p.fullmatch(x)for x in raw.decode().splitlines()]
        need(len(ms)==2 and all(ms),"sole two missing public methods")
        for m,(line,col)in zip(ms,[(4,30),(5,30)],strict=True):
            need((int(m[1]),int(m[2]))==(line,col),"exact old strict diagnostic span")
            ds.append(dict(line=line,column=col,code="TS2339",method="materialUses"))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=ds,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,"actual missing native method compiler exit")
    a=[L(x)for x in raw.splitlines()]
    need(a[-1]==dict(reason="build-finished",success=False),"actual failed Cargo compiler")
    errors=[x["message"]for x in a if x.get("reason")=="compiler-message"and x["message"]["level"]=="error"]
    coded=[x for x in errors if x["code"]is not None];other=[x for x in errors if x["code"]is None]
    need(len(coded)==1 and coded[0]["code"]["code"]=="E0599"and (not other or len(other)==1 and other[0]["message"]=="aborting due to 1 previous error"),"one exact E0599 only")
    m=coded[0];sp=[x for x in m["spans"]if x["is_primary"]]
    need("no method named `texture_material_uses`"in m["message"]and "TriaEngine"in m["message"]and len(sp)==1 and sp[0]["file_name"].replace("\\","/").endswith("src/textures/r94_texture_material_uses_tests.rs")and (sp[0]["line_start"],sp[0]["line_end"],sp[0]["column_start"],sp[0]["column_end"])==(7,7,7,28),"exact deliberate single missing API native span")
    need("could not compile `tria-wasm`"in err.decode()and "due to 1 previous error"in err.decode()and not re.search(r"^error(?!: could not compile)",err.decode(),re.M),"no unrelated compiler errors")
    return dict(classification=STATUS["red"],rc=rc,diagnostics=[dict(code="E0599",file=sp[0]["file_name"],line=7,column=7,method="texture_material_uses",message=m["message"])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
CONTROL="R94_TEXTURE_USES_NATIVE CONTROL six_slots=true sparse_ids=true unbound_and_hidden=true multi_node_one_material=true outer_arc_not_texels=true old_remove_and_retag=true old_rebind_release=true exact_rgba=true no_query_mutation=true"
ORDER="R94_TEXTURE_USES_NATIVE ORDERED exact_rows=true all_live_budget=true distinct_material_handles=true independent_texture_view=true one_material_multiple_slots=true owned=true no_mutation=true"
EDIT="R94_TEXTURE_USES_NATIVE EDIT current_rebind=true same_id_sampling_pixels=true prior_owned=true real_remove=true retired_denied=true next_id=true compressed_and_mip_references=true no_decode=true"
DENY="R94_TEXTURE_USES_NATIVE DENIALS typed=12 private_stale_and_duplicate=true unrelated_budget=true sparse_cap=true empty_zero=true next_ids_exact=true no_partial=true"
def native_host(raw,err,rc,mode):
    s=raw.decode();need(rc==0 and not re.search(r"^error",err.decode(),re.M),"actual native selected successful")
    names=NAMES[:1]if mode=="red"else NAMES
    need(re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;",s,re.M)==[str(len(names))],"native exact selected pass totals")
    found=re.findall(r"^test [^\n]*::(r94_texture_material_uses_native_[^ ]+) \.\.\. ok$",s,re.M)
    need(sorted(found)==sorted(names),"native exactly all expected named tests")
    p={}
    for n,b in re.findall(r"^R94_TEXTURE_USES_NATIVE (CONTROL_SLOTS|CONTROL_RGBA|INITIAL_PACKET|EDIT_PACKET|LIMIT_PACKET) (\[[^\n]+\])$",s,re.M):
        need(n not in p,"unique native raw marker");p[n]=L(b)
    want=dict(CONTROL_SLOTS=INITIAL,CONTROL_RGBA=list(frame(RED)))
    if mode=="green":want.update(INITIAL_PACKET=[T0,T1,T2,[]],EDIT_PACKET=[REB,PEER,AFTER,[2,1],[],PEER,[0,1],[1,1]],LIMIT_PACKET=[[],[256,1]])
    need(p==want,"complete native observed raw frame and exact ordered/edit/limit packets")
    markers=sorted(x for x in s.splitlines()if x.startswith("R94_TEXTURE_USES_NATIVE ")and not re.match(r"^R94_TEXTURE_USES_NATIVE (?:CONTROL_SLOTS|CONTROL_RGBA|INITIAL_PACKET|EDIT_PACKET|LIMIT_PACKET) ",x))
    need(markers==sorted([CONTROL]if mode=="red"else [CONTROL,ORDER,EDIT,DENY]),"exact genuine native terminal claims")
    return dict(classification="old_healthy_control"if mode=="red"else STATUS["green"],rc=rc,passed=len(names),namedTests=list(names),controls=dict(slots=p["CONTROL_SLOTS"],rgba=p["CONTROL_RGBA"]),packets=p,markers=markers,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"genuine official positive only")
    six=[0]*6
    rows=[dict(name="initial",source=six,clone=six),dict(name="rebound",source=six,clone=[1,-1,0,0,-1,0]),dict(name="detached",source=six,clone=[1,-1,-1,-1,-1,-1]),dict(name="matcap-initial",source=[0]*3,clone=[0]*3),dict(name="matcap-rebound",source=[0]*3,clone=[1,0,-1])]
    want=dict(scope="r188 ordinary material texture reference identity only",revision="188",rows=rows,distinctTexture=True,sharedSource=True,distinctMaterial=True,noRenderer=True,noNativeReverseLookupBudgetOrDisposalParity=True)
    need(L(raw)==want,"exact official five positive identity rows, no reverse lookup/budget/dispose or renderer parity")
    return dict(classification="official_positive_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),reference=want)
def verify_tar(raw):
    need(M(raw)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact shared source official original tar")
    pins={
      "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
      "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
      "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
      "package/src/materials/Material.js":(44330,"f9693fb139a7bb39b4416818c5c3e3304fb7b8ff47c23434871c2ec1026caf2d"),
      "package/src/materials/MeshStandardMaterial.js":(14332,"4a8bfcf2afdf38c00c013e58bee18d2031b1cb35595a367d33ad0b3691b35b2b"),
      "package/src/materials/MeshMatcapMaterial.js":(7564,"b8fbab12e6a04383baeffdf53cfd96b31554d800da9f5d8eea4b0fc8087ab61c"),
      "package/src/textures/Texture.js":(20788,"d179d325016508ce769aec2eadfa3d125950b9bf64659221cfcd8c5d7372e7a3"),
      "package/src/textures/DataTexture.js":(2638,"a10fbc023df1dc0f797911c04b44930d56ced0007f996b3b7528aa7adc2a3dcc")}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as tar:
        rows={}
        for n,(size,sha)in pins.items():
            x=tar.getmember(n);need(x.isfile()and sum(v.name==n for v in tar.getmembers())==1,"exact official source regular member")
            b=tar.extractfile(x).read();need(len(b)==size and H(b)==sha,"exact official source "+n);rows[n]=M(b)
        need(L(tar.extractfile("package/package.json").read())["version"]=="0.188.0","official version")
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
