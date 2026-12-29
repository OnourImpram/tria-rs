#!/usr/bin/env python3
"""Independent authored wire/oracle and exact old-green/corrected reporters, no producer."""
import argparse,hashlib,io,json,re,struct,tarfile
from pathlib import Path
def need(v,m):
    if not v:raise ValueError(m)
def pair(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def unique(rows):
    d={}
    for k,v in rows:need(k not in d,"duplicate field "+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def hx(b):return b.hex()
def unhex(s):
    need(isinstance(s,str)and len(s)%2==0 and re.fullmatch("[0-9a-f]*",s),"complete literal hex")
    return bytes.fromhex(s)

TRI=((0,0,0),(1,0,0),(0,1,0));QUAD=TRI+((1,1,0),);IX=(0,1,2);REV=(0,1,2,0,2,1)
COUNT="PLY connectivity list count must be an integer of its declared type"
INDEX="PLY connectivity vertex index must be an integer of its declared type"
def head(f,n,e,rows,ct,it):
    return f"ply\nformat {f} 1.0\nelement vertex {n}\nproperty float x\nproperty float y\nproperty float z\nelement {e} {rows}\nproperty list {ct} {it} vertex_indices\nend_header\n".encode()
def asc(pos=TRI,e="face",rows=1,ct="uchar",it="int",data="3 0 1 2\n"):
    return head("ascii",len(pos),e,rows,ct,it)+("".join(" ".join(map(str,p))+"\n"for p in pos)+data).encode()
def binary(big=False,fc=False,fi=False):
    ed=">"if big else "<";ct="float"if fc else "uchar";it="float"if fi else "int"
    return head("binary_big_endian"if big else "binary_little_endian",3,"face",1,ct,it)+struct.pack(ed+"9f",*sum(TRI,()))+(struct.pack(ed+"f",3.5)if fc else b"\x03")+(struct.pack(ed+"3f",0,1.5,2)if fi else struct.pack(ed+"3I",*IX))
def packet(pos,ix,top=0):return struct.pack("<3I",top,len(pos),len(ix))+struct.pack("<"+"f"*(len(pos)*3),*sum(pos,()))+struct.pack("<"+"I"*len(ix),*ix)
def model(w,p=TRI,ix=IX,top=0):return dict(wire=hx(w),packet=hx(packet(p,ix,top)))
VALID=dict([
 ("clean-ascii",model(asc())),
 ("clean-le",model(binary())),
 ("clean-be",model(binary(True))),
 ("integral-spelling",model(asc(data="3.0 -0.0 1e0 2.0\n"))),
 ("signed-strip",model(asc(e="tristrips",data="7 0 1 2 -1 0 2 1\n"),TRI,REV)),
 ("strip-winding",model(asc(QUAD,"tristrips",data="10 0 1 2 3 -1 0 0 1 2 2\n"),QUAD,(0,1,2,1,3,2,0,2,1))),
 ("convex-quad",model(asc(QUAD,data="4 0 1 3 2\n"),QUAD,(0,1,3,0,3,2))),
])
WEBVALID=tuple(VALID)
S=asc()
ALIAS=S.replace(b"vertex_indices",b"vertex_index")
IGNORED=S.replace(b"end_header",b"property list uchar float custom\nend_header").replace(b"3 0 1 2\n",b"3 0 1 2 2 .25 .75\n")
EDGE=S.replace(b"element face 1\nproperty list uchar int vertex_indices",b"element edge 2\nproperty int vertex1\nproperty int vertex2").replace(b"3 0 1 2\n",b"0 1\n1 2\n")
POINT=S.replace(b"element face 1\nproperty list uchar int vertex_indices\n",b"").replace(b"3 0 1 2\n",b"")
COLOR=S.replace(b"end_header",b"property list uchar float texcoord\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nend_header").replace(b"3 0 1 2\n",b"3 0 1 2 6 0 0 1 0 0 1 255 0 0 128\n")
VALID.update({"index-alias":model(ALIAS),"unknown-list":model(IGNORED),"edge":model(EDGE,TRI,(0,1,1,2),1),"point":model(POINT,TRI,IX,2),"corner-uv-color":model(COLOR)})
def denial(w,error):return dict(wire=hx(w),error=error)
RETAINED={
 "range":denial(asc(data="3 0 1 3\n"),"a PLY face uses vertex 3, but the file has 3 before its faces"),
 "negative-face":denial(asc(data="3 0 -1 2\n"),"a PLY face uses vertex -1, but the file has 3 before its faces"),
 "negative-count":denial(asc(ct="char",data="-1\n"),"a PLY list has -1 entries"),
 "truncated":denial(asc(data="3 0 1\n"),"the PLY file ends too early"),
}
WEBRETAINED=tuple(RETAINED)
RETAINED.update({
 "corner-index":denial(COLOR.replace(b"3 0 1 2 6",b"3 0 1.5 2 6"),"PLY face texcoord vertex index must be an integer of its declared type"),
 "edge-index":denial(EDGE.replace(b"0 1\n1 2\n",b"0 .5\n1 2\n"),"PLY edge endpoint must be a nonnegative integer of its declared type"),
 "face-color-index":denial(S.replace(b"end_header",b"property uchar red\nproperty uchar green\nproperty uchar blue\nend_header").replace(b"3 0 1 2\n",b"3 0 1.5 2 255 0 0\n"),"PLY face-color vertex index must be an integer of its declared type"),
 "source-cap":denial(S,"PLY source byte limit exceeded"),"scalar-cap":denial(S,"PLY scalar item limit exceeded"),"index-cap":denial(S,"PLY index item limit exceeded"),"corner-cap":denial(S,"PLY polygon corner limit exceeded")
})
MANY=TRI[:2]+(TRI[2],)*127
def desired(w,error,p=TRI,ix=IX,top=0):return dict(**model(w,p,ix,top),error=error)
BAD=dict([
 ("face-fraction-index",desired(asc(data="3 0 1.5 2\n"),INDEX)),
 ("face-fraction-count",desired(asc(data="3.5 0 1 2\n"),COUNT)),
 ("face-float-count-declared",desired(asc(ct="float"),COUNT)),
 ("face-float-index-declared",desired(asc(it="float"),INDEX)),
 ("face-le-float-count",desired(binary(False,True),COUNT)),
 ("face-le-float-index",desired(binary(False,False,True),INDEX)),
 ("face-be-float-count",desired(binary(True,True),COUNT)),
 ("face-be-float-index",desired(binary(True,False,True),INDEX)),
 ("face-schar-index-domain",desired(asc(MANY,it="char",data="3 0 1 128\n"),INDEX,MANY,(0,1,128))),
 ("face-late-fraction-index",desired(asc(rows=2,data="3 0 1 2\n3 0 2.5 1\n"),INDEX,TRI,REV)),
 ("strip-uint-restart",desired(asc(e="tristrips",it="uint",data="7 0 1 2 -1 0 2 1\n"),INDEX,TRI,REV)),
 ("strip-fraction-index",desired(asc(e="tristrips",data="7 0 1.5 2 -1 0 2 1\n"),INDEX,TRI,REV)),
 ("strip-fraction-count",desired(asc(e="tristrips",data="7.5 0 1 2 -1 0 2 1\n"),COUNT,TRI,REV)),
 ("strip-char-count-domain",desired(asc(e="tristrips",ct="char",data="128"+" 0"*128+"\n"),COUNT,TRI,IX,2))
])
GOLD={k:pair(unhex(v["wire"]))for k,v in {**VALID,**BAD}.items()}
need(len(VALID)==12 and len(RETAINED)==11 and len(BAD)==14,"complete independent native case inventory")
need([GOLD[k]["sha256"]for k in ("clean-ascii","clean-le","clean-be","face-fraction-index","face-fraction-count","face-schar-index-domain","strip-uint-restart")]==[
 "63b20ee04952175933ef1fb50ad90c6e1cd47c3f66106e9a0a51d88941e9abd8","7d5de24d2c59cddef20c4863b17b42804dcab225620017016c02a8aa779a29a0","f7dddb053eec29a791d360c54b05d6d9a38f071c335c4d778644842479b368be","d44ee9020b710a477c3eb24aae320a1f293f21b2b72389b2d50ade403ccb62e9","8331b1dbf293a4a1ae3b5a149da25c754f9086ef9b98e6a0a9b52b266e350dd3","a372784d5494781e9797741ca32347f1fdeaee163e31fc96ce8f2cf736b4f617","55664bdd8bdcd99260219c0dcc602f593e7b08464f7af4a712074119a67c0fc1"],"literal predeclared independent fixture hashes")
NATIVE_NAMES=("r91_ply_connectivity_retained_routes_and_limits","r91_ply_connectivity_selected_faces","r91_ply_connectivity_selected_strips")
def native(stdout,stderr,rc,phase):
    old=phase=="old";need(phase in ("old","corrected")and rc==(101 if old else 0),"actual native exit")
    names=[];tags={};pending=None;started=False;tail=[]
    for line in stdout.splitlines():
        if not line:continue
        if pending is not None:
            if line in ("ok","FAILED"):names.append((pending,line));pending=None;continue
            marker=line
        elif len(names)==3:tail.append(line);continue
        elif not started:need(line=="running 3 tests","exact actual native running");started=True;continue
        else:
            m=re.fullmatch(r"test (r91_ply_connectivity_[a-z_]+) \.\.\. (.+)",line);need(m is not None and m[1]in NATIVE_NAMES and m[1]not in {k for k,v in names},"exact unique native test prefix")
            if m[2]in ("ok","FAILED"):names.append((m[1],m[2]));continue
            pending=m[1];marker=m[2]
        t,sep,v=marker.partition(" ");need(sep and t in ("R91_PLY_HEALTHY","R91_PLY_ATTRIBUTES","R91_PLY_RETAINED_DENIAL","R91_PLY_DESIRED","R91_PLY_TERMINAL"),"exact native tagged raw")
        fields=unique(x.split("=",1)for x in v.split());k=fields.get("case",fields.get("group"));need(k is not None and k not in tags.setdefault(t,{}),"unique exact marker");tags[t][k]=fields
    need(started and pending is None and names==list(zip(NATIVE_NAMES,["ok","FAILED","FAILED"]if old else ["ok"]*3,strict=True)),"exact native names and test statuses")
    if old:need(tail[:-1]==["failures:","failures:","    "+NATIVE_NAMES[1],"    "+NATIVE_NAMES[2]],"exact intended native failed list")
    else:need(len(tail)==1,"exact native success tail")
    need(tail and re.fullmatch(r"test result: "+(r"FAILED\. 1 passed; 2"if old else r"ok\. 3 passed; 0")+r" failed; 0 ignored; 0 measured; 0 filtered out; finished in \d+\.\d+s",tail[-1]),"exact actual native final count")
    both=stdout+"\n"+stderr;need(not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr),"no unrelated native compile or test error")
    need(len(re.findall(r"(?m)^thread .* panicked at ",both))==(2 if old else 0),"only exact intended native panic count")
    for k in ("face","strip"):need(both.count("R91_PLY_CONNECTIVITY_REQUIRED "+k)==int(old),"sole intended missing behavior "+k)
    need(set(tags)=={"R91_PLY_HEALTHY","R91_PLY_ATTRIBUTES","R91_PLY_RETAINED_DENIAL","R91_PLY_DESIRED","R91_PLY_TERMINAL"},"all native raw groups")
    need(tags["R91_PLY_HEALTHY"]=={k:dict(case=k,**v,legacy_equal="true")for k,v in VALID.items()},"all12 native healthy exact authored raw")
    need(tags["R91_PLY_ATTRIBUTES"]=={"corner-uv-color":dict(case="corner-uv-color",uv="000000000000803f0000803f0000803f0000000000000000",rgba=struct.pack("<4f",1,0,0,128/255).hex()*3,legacy_equal="true")},"prior authored UV/color values")
    need(tags["R91_PLY_RETAINED_DENIAL"]=={k:dict(case=k,wire=v["wire"],error=hx(v["error"].encode()))for k,v in RETAINED.items()},"all11 literal prior typed denials")
    need(tags["R91_PLY_DESIRED"]=={k:dict(case=k,wire=v["wire"],legacy_packet=v["packet"],old=str(old).lower(),observed=v["packet"]if old else hx(v["error"].encode()))for k,v in BAD.items()},"all14 exact prior malformed acceptance or corrected typed errors, legacy unchanged")
    need(tags["R91_PLY_TERMINAL"]=={k:dict(group=k,total=str(n),missing=str(n if old else 0))for k,n in (("face",10),("strip",4))},"exact old/current terminal count")
    return dict(phase=phase,passed=1 if old else 3,failed=2 if old else 0,oldMissing=14 if old else 0,names=names,markers=tags,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
ENTRIES=("CPU","GPU-capable CPU")
TITLES=("retained PLY typed connectivity and ordinary geometry","wrapper malformed selected connectivity is atomic","raw malformed selected connectivity is atomic")
def control(a):
    frame=unhex(a["frame"]);glb=unhex(a["glb"]);need(a["packet"]==VALID["clean-ascii"]["packet"] and len(frame)==48*40*4 and any(v>40 for i,v in enumerate(frame)if i%4!=3)and re.fullmatch("[0-9a-f]{64}",a["scene"]),"complete independent visible frame and seed packet")
    need(len(glb)>28 and struct.unpack_from("<4sII",glb)==(b"glTF",2,len(glb)),"complete seed GLB")
    jl,jt=struct.unpack_from("<II",glb,12);need(jt==0x4e4f534a and 28+jl<=len(glb),"whole GLB JSON")
    doc=load(glb[20:20+jl]);bl,bt=struct.unpack_from("<II",glb,20+jl);need(bt==0x004e4942 and len(glb)==28+jl+bl,"whole GLB BIN")
    n,=[n for n in doc["nodes"]if n.get("name")=="R91 retained"];p=doc["meshes"][n["mesh"]]["primitives"][0];need(p.get("mode",4)==4,"ordinary triangle GLB")
    def access(i,width,fmt):
        q=doc["accessors"][i];v=doc["bufferViews"][q["bufferView"]];sz=struct.calcsize("<"+fmt);start=28+jl+v.get("byteOffset",0)+q.get("byteOffset",0);stride=v.get("byteStride",sz*width);end=start+(q["count"]-1)*stride+width*sz
        need(v.get("buffer",0)==0 and end<=28+jl+v.get("byteOffset",0)+v["byteLength"]<=len(glb),"bounded accessor extent")
        return tuple(x for j in range(q["count"])for x in struct.unpack_from("<"+fmt*width,glb,start+j*stride))
    need(access(p["attributes"]["POSITION"],3,"f")==sum(TRI,()),"independent GLB position")
    q=doc["accessors"][p["indices"]];need(q["componentType"]in (5123,5125) and access(p["indices"],1,"H"if q["componentType"]==5123 else"I")==IX,"independent GLB indices")
    return {k:a[k]for k in ("packet","frame","glb","scene")}
def web_markers(lines,phase,tap=True):
    old=phase=="old";prefix=("# "if tap else "")+"R91_PLY_WEB "
    ms=[load(l[len(prefix):])for l in lines if l.startswith(prefix)]
    need(len(ms)==84,"all84 exact actual Web marker records")
    i=0;first=None
    for entry in ENTRIES:
        for k in WEBVALID:
            a=ms[i];i+=1;need(a==dict(entry=entry,case="healthy",name=k,**VALID[k],owned=True,rawEqual=True),"all7 current actual healthy plain geometry")
        for k in WEBRETAINED:
            a=ms[i];i+=1;need(a==dict(entry=entry,case="retained-denial",name=k,**RETAINED[k],atomic=True),"four retained typed Web denials")
        a=ms[i];i+=1;s=control(a);need(a==dict(entry=entry,case="control",**s,rawEqual=True,owned=True),"full healthy Web control")
        if first is None:first=s
        else:need(s==first,"complete both entry seed control exact")
        for route in ("wrapper","raw"):
            for k,v in BAD.items():
                a=ms[i];i+=1;want=dict(entry=entry,case="desired",route=route,name=k,wire=v["wire"],old=old)
                want.update(dict(observed=v["packet"],idConsumed=True)if old else dict(error=v["error"],atomic=True))
                need(a==want,"all14 genuine actual selected connectivity old/new "+entry+" "+route+" "+k)
            a=ms[i];i+=1;c=control(a);need(all(c[k]==s[k]for k in ("packet","frame","glb")),"seed full raw rendered bytes retained for desired")
            need(a==dict(entry=entry,case="terminal",route=route,missing=14 if old else 0,total=14,nextDelta=15 if old else 1,noIdConsumed=not old,seedExact=True,renderExact=True,**c),"exact true old ID consumption/current denial atomicity")
    need(i==len(ms),"all marker groups exhausted")
    return ms
def web(stdout,stderr,rc,phase,reporter="tap"):
    old=phase=="old";need(phase in ("old","corrected")and reporter in ("tap","spec")and not stderr and rc==(1 if old else 0),"actual Web process exit")
    names=[e+": R91 "+t for e in ENTRIES for t in TITLES];statuses=["ok","not ok","not ok"]*2 if old else ["ok"]*6
    lines=stdout.splitlines()
    if reporter=="tap":
        rows=list(re.finditer(r"(?m)^(ok|not ok) (\d+) - ((?:CPU|GPU-capable CPU): R91 .+)$",stdout));need([(m[1],int(m[2]),m[3])for m in rows]==[(s,i,n)for i,(s,n)in enumerate(zip(statuses,names,strict=True),1)],"exact6 actual named TAP outcomes")
        need(re.findall(r"(?m)^1\.\.(\d+)$",stdout)==["6"],"exact TAP plan")
        for k,v in (("tests",6),("suites",0),("pass",2 if old else 6),("fail",4 if old else 0),("cancelled",0),("skipped",0),("todo",0)):
            need(re.findall(r"(?m)^# "+k+r" (\d+)$",stdout)==[str(v)],"exact TAP counts "+k)
        if old:
            for i,m in enumerate(rows):
                if m[1]=="ok":continue
                route="wrapper"if " wrapper "in m[3]else "raw";block=stdout[m.end():rows[i+1].start()if i+1<len(rows)else len(stdout)]
                for k,v in (("error","R91_PLY_CONNECTIVITY_REQUIRED "+route),("failureType","testCodeFailure"),("name","AssertionError"),("code","ERR_ASSERTION")):
                    need(len(re.findall(r"(?m)^[ \t]+"+k+r": ['\"]?"+re.escape(v)+r"['\"]?[ \t]*$",block))==1,"exact intended TAP failure "+k)
    else:
        need(not old,"focused old proof uses TAP")
        need([m[1]for l in lines if (m:=re.fullmatch(r"[ \t]*✔ ((?:CPU|GPU-capable CPU): R91 .+?) \([0-9.eE+-]+ms\)",l))]==names,"all6 current spec reporter names")
    return dict(phase=phase,passed=2 if old else 6,failed=4 if old else 0,names=names,markers=web_markers(lines,phase,reporter=="tap"),stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
OFFICIAL_FILES={
 "package/examples/jsm/loaders/PLYLoader.js":dict(bytes=22857,sha256="f6890c15fd623e7aa5130ddff91694771600499225a87f3c45541be6744fcf9f"),
 "package/build/three.module.js":dict(bytes=675006,sha256="39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
 "package/build/three.core.js":dict(bytes=1500994,sha256="d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
 "package/package.json":dict(bytes=3818,sha256="6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196")}
def official_source(tar):
    need(pair(tar)==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact existing official r188 source")
    with tarfile.open(fileobj=io.BytesIO(tar),mode="r:gz")as t:
        names=t.getnames();need(len(names)==len(set(names)),"unique official tar members")
        for n,v in OFFICIAL_FILES.items():need(names.count(n)==1 and t.getmember(n).isfile() and pair(t.extractfile(n).read())==v,"exact official source member "+n)
    return dict(tar=pair(tar),members=OFFICIAL_FILES,revision=188)
def official(stdout,stderr,rc,tar):
    need(rc==0 and not stderr,"actual official Node exit")
    z=official_source(tar);prefix="R91_PLY_OFFICIAL ";lines=stdout.splitlines();need(len(lines)==1 and lines[0].startswith(prefix),"one actual complete official marker")
    a=load(lines[0][len(prefix):]);need(a==dict(revision=188,scope="positive ordinary triangle ASCII/little-endian/big-endian PLY only; exact positions and indices; no malformed, tristrip or renderer parity",results=[dict(case=k,wire=VALID[k]["wire"],positions=list(sum(TRI,())),indices=list(IX))for k in ("clean-ascii","clean-le","clean-be")]),"genuine three positive official source/geometry raw rows")
    return dict(source=z,actual=a,stdout=pair(stdout.encode()),stderr=pair(stderr.encode()))
def main():
    p=argparse.ArgumentParser();p.add_argument("lane",choices=("native","web","official","gold"));p.add_argument("--phase",choices=("old","corrected"),default="old");p.add_argument("--stdout",type=Path);p.add_argument("--stderr",type=Path);p.add_argument("--exit",type=Path);p.add_argument("--tar",type=Path);p.add_argument("--reporter",choices=("tap","spec"),default="tap")
    a=p.parse_args()
    if a.lane=="gold":out=dict(healthy=VALID,retained=RETAINED,desired=BAD,gold=GOLD)
    else:
        s,e,rc=a.stdout.read_text(),a.stderr.read_text(),int(a.exit.read_text())
        out=native(s,e,rc,a.phase)if a.lane=="native"else web(s,e,rc,a.phase,a.reporter)if a.lane=="web"else official(s,e,rc,a.tar.read_bytes())
    print(json.dumps(out,sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
