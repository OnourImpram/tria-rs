#!/usr/bin/env python3
"""R85 independent integer oracle and exact actual-output classifiers; no product invoked."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

def need(ok, message):
    if not ok:
        raise ValueError(message)

def unique(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate marker key " + k)
        out[k] = v
    return out

def sha(b):
    return hashlib.sha256(b).hexdigest()

def load(s):
    return json.loads(s, object_pairs_hook=unique)

CROSS=[(0,0),(1,1),(0,1),(1,0),(2,3)]
FORWARD=[4,0,1,1,2,3,1,3,4]
REVERSE=[1,2,3,0,1,3,0,3,4]
HEALTHY={
    "convex": ([(0,0),(2,0),(2,1),(0,1)],[3,0,1,1,2,3]),
    "concave": ([(0,0),(2,0),(2,2),(1,1),(0,2)],REVERSE),
    "collinear": ([(0,0),(1,0),(2,0),(2,1),(0,1)],[4,0,1,4,1,2,2,3,4]),
    "endpoint": ([(0,0),(2,0),(2,2),(1,0),(0,2)],[1,2,3,3,4,0,0,1,3]),
}
GOOD=("mtllib palette.mtl\no Patch\nv 0 0 0 1 0 0\nv 2 0 0 0 1 0\nv 2 1 0 0 0 1\nv 0 1 0 1 1 1\n"
      "vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1 4/4/1\nl 1/1 3/3 2/2\np 2 4 2\n").encode()
MTL=b"newmtl Ink\nKd 0.25 0.5 0.75\nmap_Kd ./tile name.tga\n"
TGA=bytes([0,0,2,0,0,0,0,0,0,0,0,0,1,0,1,0,24,32,16,32,64])
LATE=("mtllib palette.mtl\no Before\nv 0 0 0\nv 2 0 0\nv 0 1 0\nusemtl Ink\nf 1 2 3\no Cross\n"
      "v 0 0 0\nv 1 1 0\nv 0 1 0\nv 1 0 0\nv 2 3 0\n"
      "vt 0 0\nvt 0.25 0.25\nvt 0.5 0.5\nvt 0.75 0.75\nvt 1 1\nvn 0 0 1\n"
      "f -5/-5/1 -4/-4/1 \\\n -3/-3/1 -2/-2/1 -1/-1/1\n").encode()
WIRE={"source":GOOD.hex(),"mtl":MTL.hex(),"tga":TGA.hex()}
def point(p,axis):
    v=[0,0,0];v[(axis+1)%3],v[(axis+2)%3]=p
    return v
def polygon(points,axis):
    return ("".join("v %d %d %d\n"%tuple(point(p,axis))for p in points)
            +"f "+" ".join(map(str,range(1,len(points)+1)))+"\n").encode()
BAD=polygon(CROSS,2)
def turn(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def crossings(p):
    out=[];n=len(p)
    for i in range(n):
        for j in range(i+1,n):
            if j in (i,(i+1)%n)or i==(j+1)%n:
                continue
            a,b,c,d=p[i],p[(i+1)%n],p[j],p[(j+1)%n]
            vals=[turn(a,b,c),turn(a,b,d),turn(c,d,a),turn(c,d,b)]
            if vals[0]*vals[1]<0 and vals[2]*vals[3]<0:
                out.append([i,j,*vals])
    return out
def area(p):
    return sum(turn(p[0],p[i],p[i+1])for i in range(1,len(p)-1))
def analytic():
    want=[[0,2,1,-1,-1,1],[1,4,-2,1,1,-2],[2,4,4,-1,-2,3]]
    need(crossings(CROSS)==want and area(CROSS)==3 and area(CROSS[::-1])==-3,"independent strict proper crossings")
    for p,ix in [(CROSS,FORWARD),(CROSS[::-1],REVERSE)]:
        w=1 if area(p)>0 else -1
        turns=[turn(*(p[j]for j in ix[i:i+3]))for i in range(0,len(ix),3)]
        need(all(t*w>0 for t in turns) and sum(turns)==area(p),"old invalid boundary has nonzero area and positive signed ears")
    for name,(points,ix)in HEALTHY.items():
        need(not crossings(points) and sum(turn(*(points[j]for j in ix[i:i+3]))for i in range(0,len(ix),3))==area(points),"valid/legacy projected policy "+name)
    large=[(i,i*i)for i in range(256)]
    need(not crossings(large) and area(large)>0 and len(LATE.splitlines())==21 and LATE.splitlines()[19].endswith(b"\\"),"cap and physical continuation fixture")
    for n in range(4,257):
        need(n*(n-3)//2<sum(range(4,n+1)),"pair budget old successful ear lower-bound")
    return {"crossings":want,"area":3,"reversedArea":-3,"maxFaceCorners":256,"maxPairs":256*253//2,
            "sourceSha256":{"good":sha(GOOD),"bad":sha(BAD),"late":sha(LATE),"mtl":sha(MTL),"tga":sha(TGA)},
            "latePhysicalLine":20,"healthyStrictCrossings":0,"legacyMinChargedEarWorkExceedsPairCount":True}

def valid_glb(s):
    b=bytes.fromhex(s)
    need(len(b)>=20 and b[:4]==b"glTF" and struct.unpack_from("<II",b,4)==(2,len(b)),"full GLB container")
    return b
def valid_rgba(s,n):
    b=bytes.fromhex(s);need(len(b)==n and any(b[i]>0 for i in range(len(b))if i%4!=3),"complete RGBA bytes")
    return b
def mesh_check(s,positions,indices,normal=None,uv=None):
    b=bytes.fromhex(s);n=len(positions)
    need(len(b)==8+32*n+4*len(indices)and struct.unpack_from("<II",b)==(n,len(indices)),"complete native mesh wire length")
    for i,p in enumerate(positions):
        row=struct.unpack_from("<8f",b,8+32*i)
        need(list(row[:3])==list(p),"exact native position")
        if normal is not None:need(list(row[3:6])==list(normal),"exact native normal")
        if uv is not None:need(list(row[6:])==list(uv[i]),"exact native UV")
    need(list(struct.unpack_from("<%dI"%len(indices),b,8+32*n))==list(indices),"exact native indices")

TEST_NATIVE=("r85_obj_crossing_axes_and_reversed_winding","r85_obj_crossing_facade_import","r85_obj_crossing_late_continued_negative_references",
             "r85_obj_healthy_limits_finite_and_legacy_degeneracy","r85_obj_healthy_sidecar_topology_and_wire","r85_obj_healthy_simple_collinear_and_endpoint_contact")
TEST_RAW=("r85_obj_raw_crossing_rejects_before_adoption","r85_obj_raw_healthy_prior_sidecar_and_owner")
def named_result(stdout,stderr,rc,phase,names,wanted_fail,sentinels):
    old=phase=="old";failed=set(wanted_fail)if old else set()
    need(rc==(101 if old else 0),"exact completed native exit; not a compiler omission")
    need(not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)",stderr),"no unrelated compile or tool error")
    testnames=re.findall(r"(?m)^test (?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]+) \.\.\. ",stdout)
    need(len(testnames)==len(names)and set(testnames)==set(names),"exact native named test set")
    want=f"test result: {'FAILED' if old else 'ok'}. {len(names)-len(failed)} passed; {len(failed)} failed; 0 ignored;"
    need(stdout.count(want)==1,"exact native completed test counts")
    for name in names:
        finalfail=len(re.findall(r"(?m)^[ \t]+(?:[A-Za-z0-9_]+::)*"+re.escape(name)+r"$",stdout))
        need(finalfail==(1 if name in failed else 0),"precise failed-list name "+name)
    for sent in sentinels:
        need((stdout+"\n"+stderr).count(sent)==(1 if old else 0),"exact intended native assertion only "+sent)
    return {"passed":len(names)-len(failed),"failed":len(failed),"names":sorted(names),"failedNames":sorted(failed)}
def tagged(text,tag):
    # Rust --nocapture may place an initial marker after a libtest progress prefix.
    rows=[]
    for line in text.splitlines():
        if tag+" " in line:
            prefix,row=line.split(tag+" ",1)
            need(not prefix or re.fullmatch(r"(?:test [A-Za-z0-9_:]+ \.\.\. |# )",prefix),"exact marker origin")
            rows.append(row)
    return rows
def native(stdout,stderr,rc,phase):
    result=named_result(stdout,stderr,rc,phase,TEST_NATIVE,TEST_NATIVE[:3],["R85_OBJ_CROSSING_REQUIRED axes","R85_OBJ_CROSSING_REQUIRED facade","R85_OBJ_CROSSING_REQUIRED late"])
    rows=tagged(stdout,"R85_OBJ_NATIVE");need(len(rows)==17,"every native marker present")
    by={}
    for row in rows:
        key=row.split(" outcome=",1)[0]if " outcome="in row else row.split(" ",1)[0]
        need(key not in by,"duplicate native marker "+key);by[key]=row
    old=phase=="old"
    for axis in range(3):
        for rev in (False,True):
            p=CROSS[::-1]if rev else CROSS;label=f"axis={axis} reverse={str(rev).lower()}";source=polygon(p,axis).hex()
            prefix=f"{label} outcome={'accepted' if old else 'denied line=6'} source={source}"
            row=by.pop(label)
            if old:
                need(row.startswith(prefix+" mesh="),"old exact accepted native source")
                n=[0,0,0];n[axis]=-1 if rev else 1
                mesh_check(row.split(" mesh=",1)[1],[point(x,axis)for x in p],REVERSE if rev else FORWARD,n,[[0,0]]*5)
            else:need(row==prefix,"exact corrected native denial")
    row=by.pop("late")
    prefix=f"late outcome={'accepted' if old else 'denied line=20'} requests=2 source={LATE.hex()}"
    if old:
        need(row.startswith(prefix+" before="),"exact old late source")
        b,m=row.removeprefix(prefix+" before=").split(" cross=")
        mesh_check(b,[[0,0,0],[2,0,0],[0,1,0]],[0,1,2],[0,0,1],[[0,0]]*3)
        mesh_check(m,[point(x,2)for x in CROSS],FORWARD,[0,0,1],[[i*.25,1-i*.25]for i in range(5)])
    else:need(row==prefix,"exact physical line continuation denial")
    row=by.pop("facade")
    if old:
        need(row.startswith("facade outcome=accepted mesh="),"exact old facade accepted")
        mesh_check(row.split(" mesh=",1)[1],[point(x,2)for x in CROSS],FORWARD,[0,0,1],[[0,0]]*5)
    else:need(row=="facade outcome=denied line=6","exact facade denial")
    healthy=[]
    for name,(p,ix)in HEALTHY.items():
        row=by.pop("healthy="+name);prefix="healthy="+name+" source="+polygon(p,2).hex()+" mesh="
        need(row.startswith(prefix),"exact healthy source")
        mesh_check(row.removeprefix(prefix),[point(x,2)for x in p],ix,[0,0,1],[[0,0]]*len(p));healthy.append(row)
    p=HEALTHY["convex"][0];uv=[[0,1],[1,1],[1,0],[0,0]]
    for name,ids,ix,n,u in [("TriangleList",[0,1,2,3],HEALTHY["convex"][1],[0,0,1],uv),("LineList",[0,2,1],[0,1,1,2],[0,0,0],[uv[i]for i in [0,2,1]]),("PointList",[1,3],[0,1,0],[0,0,0],[[0,0]]*2)]:
        row=by.pop("healthy=sidecar-"+name);prefix="healthy=sidecar-"+name+" mesh="
        need(row.startswith(prefix),"exact healthy topology")
        mesh_check(row.removeprefix(prefix),[point(p[i],2)for i in ids],ix,n,u);healthy.append(row)
    row=by.pop("healthy=sidecar-wire")
    need(row=="healthy=sidecar-wire source="+GOOD.hex()+" mtl="+MTL.hex()+" tga="+TGA.hex()+" decoded=402010ff","literal sidecar wire and decoded pixel")
    healthy.append(row)
    row=by.pop("healthy=limits");prefix="healthy=limits vertex256 index762 face257 bytes vertices indices finite zero-area triangle-legacy mesh="
    need(row.startswith(prefix),"complete prior exact cap/finite controls")
    mesh_check(row.removeprefix(prefix),[[i,i*i,0]for i in range(256)],[x for i in range(254)for x in ([255,i,i+1]if i<253 else [253,254,255])])
    healthy.append(row);need(not by,"no extra native rows")
    return {**result,"healthy":healthy,"markers":rows}

def raw(stdout,stderr,rc,phase):
    result=named_result(stdout,stderr,rc,phase,TEST_RAW,TEST_RAW[:1],["R85_OBJ_CROSSING_REQUIRED raw"])
    rows=tagged(stdout,"R85_OBJ_RAW");need(len(rows)==3,"all raw native markers")
    by={r.split(" ",1)[0]:r for r in rows};need(set(by)=={"plain","late","healthy"},"exact raw marker keys")
    h=by["healthy"];m=re.fullmatch(r"healthy sidecars=6 owned=true rgba=([0-9a-f]+) glb=([0-9a-f]+)",h)
    need(m is not None,"actual healthy sidecar full RGBA/GLB");valid_rgba(m[1],96*80*4);valid_glb(m[2]);baseline=m[2]
    for name,line in [("plain",6),("late",20)]:
        r=by[name]
        if phase=="old":
            m=re.fullmatch(re.escape(name)+r" outcome=accepted model=\d+ root=\d+ node=\d+ geometry=\d+ indices=\[4, 0, 1, 1, 2, 3, 1, 3, 4\] before_glb=([0-9a-f]+) after_glb=([0-9a-f]+)",r)
            need(m is not None and m[1]==baseline and valid_glb(m[1])!=valid_glb(m[2]),"old raw actual changed GLB"+name)
        else:
            m=re.fullmatch(re.escape(name)+f" outcome=denied line={line} atomic=true next_ids="+r"\(\d+, \d+, \[[0-9, ]*\], \[[0-9, ]*\], \[[0-9, ]*\]\) before_glb=([0-9a-f]+)",r)
            need(m is not None and m[1]==baseline,"corrected exact raw denied and next IDs "+name);valid_glb(m[1])
    return {**result,"healthy":h,"markers":rows}

TITLES=["R85 base entry remains model-free and local geometry healthy","R85 existing caller-owned sidecars topology and raw exactness","R85 wrapper proper crossings deny before adoption","R85 raw proper crossings deny before adoption"]
def web_rows(rows,phase):
    need(len(rows)==6 and [r["case"]for r in rows]==["base","healthy","wrapper-plain","wrapper-late","raw-plain","raw-late"],"exact six Web marker rows")
    b,h,*desired=rows;need(b["assetOnly"]and h["rawExact"]and h["wire"]==WIRE and h["owned"]["pixels"]==[64,32,16,255],"scoped existing Base and asset wire")
    valid_rgba(b["rgba"],48*40*4);valid_glb(b["glb"]);valid_rgba(h["rgba"],48*40*4);valid_glb(h["glb"])
    p=[[0,0,0],[2,0,0],[2,1,0],[0,1,0]];u=[[0,1],[1,1],[1,0],[0,0]];c=[[1,0,0,1],[0,1,0,1],[0,0,1,1],[1,1,1,1]]
    expected=[]
    for i,(t,ids,ix)in enumerate([("triangles",[0,1,2,3],[3,0,1,1,2,3]),("lines",[0,2,1],[0,1,1,2]),("points",[1,3],[0,1,0])]):
        flat=lambda a:[v for row in a for v in row]
        expected.append(dict(topology=t,positions=flat([p[j]for j in ids]),normals=flat([[0,0,1]if i==0 else [0,0,0]for j in ids]),uvs=flat([u[j]if i!=2 else [0,0]for j in ids]),rgba=flat([c[j]for j in ids]),indices=ix))
    need(h["owned"]["rows"]==expected,"independent exact healthy Web vertex and index streams")
    for marker,name,wire,line in zip(desired,["plain","late"]*2,[BAD,LATE]*2,[6,20]*2):
        need(marker["wire"]==wire.hex(),"literal malformed source")
        valid_glb(marker["before"]["glb"]);valid_rgba(marker["rgba"],48*40*4)
        need(marker["before"]["glb"]==h["glb"] and marker["rgba"]==h["rgba"],"exact retained same fresh seeded Web state")
        if phase=="old":
            need(marker["outcome"]=="accepted"and marker["mesh"]=={"positions":[v for p in CROSS for v in [*p,0]],"indices":FORWARD} and valid_glb(marker["after"]["glb"])!=valid_glb(marker["before"]["glb"]),"genuine admitted malformed Web mesh and changed scene "+name)
        else:
            need(marker["outcome"]=="denied"and marker["line"]==line and marker["atomic"]is True and isinstance(marker["next"],dict) and isinstance(marker["next"]["root"],int),"corrected exact preadoption denial and identity control "+name)
    return {"markers":rows,"healthy":rows[:2]}
def web(stdout,stderr,rc,phase):
    old=phase=="old";need(rc==(1 if old else 0)and not stderr,"exact Node completed test status")
    rows=list(re.finditer(r"(?m)^(ok|not ok) (\d+) - (R85 [^\r\n]+)$",stdout))
    need([(int(m[2]),m[3])for m in rows]==list(enumerate(TITLES,1))and [m[1]for m in rows]==(["ok","ok","not ok","not ok"]if old else ["ok"]*4),"precise actual TAP classifications")
    need(re.findall(r"(?m)^1\.\.(\d+)$",stdout)==["4"],"TAP plan")
    for k,v in [("tests",4),("suites",0),("pass",2 if old else 4),("fail",2 if old else 0),("cancelled",0),("skipped",0),("todo",0)]:
        need(re.findall(r"(?m)^# "+k+r" (\d+)$",stdout)==[str(v)],"exact TAP count "+k)
    if old:
        for i,case in [(2,"wrapper"),(3,"raw")]:
            block=stdout[rows[i].end():rows[i+1].start()if i+1<len(rows)else len(stdout)]
            for k,v in [("failureType","testCodeFailure"),("code","ERR_ASSERTION"),("name","AssertionError")]:
                need(len(re.findall(r"(?m)^[ \t]+"+k+r": ['\"]?"+v+r"['\"]?[ \t]*$",block))==1,"exact intended Node diagnostic "+k)
            need(len(re.findall(r"(?m)^[ \t]+error: ['\"]?R85_OBJ_CROSSING_REQUIRED "+case+r"['\"]?[ \t]*$",block))==1,"exact intended old Node assertion")
    return web_rows([load(r)for r in tagged(stdout,"R85_OBJ_WEB")],phase)

def official(stdout,stderr,rc):
    need(rc==0 and not stderr,"actual official positive comparator exit")
    rows=tagged(stdout,"R85_OBJ_OFFICIAL");need(len(rows)==1,"sole official marker")
    actual=load(rows[0]);p=[[0,0,0],[2,0,0],[2,1,0],[0,1,0]];u=[[0,0],[1,0],[1,1],[0,1]]
    want=[]
    for name,n,ix,area2 in [("triangle",3,[0,1,2],2),("convex-quad",4,[0,1,2,0,2,3],4)]:
        source=("".join("v %d %d %d\n"%tuple(v)for v in p[:n])+"".join("vt %d %d\n"%tuple(v)for v in u[:n])+"vn 0 0 1\nf "+" ".join(f"{i}/{i}/1"for i in range(1,n+1))+"\n").encode()
        want.append(dict(name=name,source=source.hex(),sourceSha256=sha(source),positions=[x for i in ix for x in p[i]],normals=[x for _ in ix for x in [0,0,1]],fileUV=[x for i in ix for x in u[i]],twiceArea=area2,unindexed=True))
    need(actual==dict(revision=188,scope="authored normal and file UV, positive triangle/convex planar fan; no malformed rejection claim",results=want),"exact independent official supported semantic wire")
    return actual

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lane",choices=["analytic","native","raw","web","official"])
    p.add_argument("--phase",choices=["old","corrected"],default="old")
    p.add_argument("--stdout",type=Path);p.add_argument("--stderr",type=Path);p.add_argument("--exit",type=Path)
    a=p.parse_args()
    if a.lane=="analytic":result=analytic()
    else:
        need(a.stdout and a.stderr and a.exit,"actual complete input required")
        args=(a.stdout.read_text(),a.stderr.read_text(),int(a.exit.read_text()))
        result=official(*args)if a.lane=="official"else globals()[a.lane](*args,a.phase)
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
