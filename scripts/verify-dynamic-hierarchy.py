#!/usr/bin/env python3
"""Independent raw dynamic hierarchy verifier; no renderer execution."""
import base64, hashlib, importlib.util, json, math, statistics, struct, subprocess, sys, tarfile
from pathlib import Path
spec=importlib.util.spec_from_file_location("static_ab",Path(__file__).with_name("verify-tria-ab.py"))
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
BASE="a64fd6cbff30736834f962eb561f031b357f71bb"
BASE_ACCEPTED=True
W,H=800,600
ROUTES=("gpu","three")
CYCLE=(1,2,3,0)
ORDER=(("gpu","three","three","gpu"),("three","gpu","gpu","three"))
TIMINGS=("updateMs","submitMs","nativeFenceWaitMs","submitToFenceMs","updateToFenceMs")
PALETTE=v.PALETTE
LINEAR=((.12,.42,.92),(.92,.34,.12),(.12,.7,.48),(.78,.68,.95))
f32=lambda x:struct.unpack("<f",struct.pack("<f",x))[0]
LINEAR=tuple(tuple(f32(x) for x in rgb) for rgb in LINEAR)
HALF=f32(math.sqrt(.5))
ROT=((0,0,0,1),(0,0,HALF,HALF),(0,0,1,0),(0,0,HALF,-HALF))
def rotate(q,x,y):return ((x,y),(-y,x),(-x,-y),(y,-x))[q]
def pose(side,gx,gy,phase):
    c=2/side
    return (phase+gx+2*gy)%4,(f32(f32(-1+(gx+.5)*4*c)+(-1 if phase%2==0 else 1)*c/16),f32(1-(gy+.5)*4*c),0)
def leaf(side,gx,gy,lx,ly,phase):
    q,p=pose(side,gx,gy,phase);c=2/side;s=f32(.8*c)
    local=(f32((lx-1.5)*c),f32((1.5-ly)*c),0)
    x,y=rotate(q,*local[:2])
    return q,p,local,s,(p[0]+x,p[1]+y,0),(gx+2*gy+ly+2*lx)%4
def close(a,b):
    return isinstance(a,list) and len(a)==len(b) and all(math.isfinite(x) and abs(x-y)<=2e-6 for x,y in zip(a,b))
def quat(a,b):return close(a,b) or close(a,[-x for x in b])
def world_matrix(q,p,s=1):
    x,y=rotate(q,s,0);u,w=rotate(q,0,s)
    return [x,y,0,0,u,w,0,0,0,0,s,0,*p,1]
def state_guard(state,side,phase,route):
    axis=side//4;n=side*side;g=axis*axis
    gn=[f"group-{gx}-{gy}" for gy in range(axis) for gx in range(axis)]
    assert state["route"]==route and state["phase"]==phase and state["nodeCount"]==(2*g if route=="three" else n+g)
    assert state["geometry"]=={"vertices":8,"indices":12} and len(state["groups"])==g and sorted(state["rootNames"])==sorted(gn)
    for i,r in enumerate(state["groups"]):
        gx=i%axis;gy=i//axis;q,p=pose(side,gx,gy,phase)
        assert r["name"]==gn[i] and r["parent"] is None and close(r["position"],p) and quat(r["rotation"],ROT[q]) and close(r["scale"],[1,1,1]) and close(r["world"],world_matrix(q,p))
        names=[f"glyph-{gx}-{gy}-{lx}-{ly}" for ly in range(4) for lx in range(4)]
        assert sorted(r["children"])==sorted(names) and len(r["leaves"])==16
        for j,l in enumerate(r["leaves"]):
            lx=j%4;ly=j//4;q,p,local,s,center,color=leaf(side,gx,gy,lx,ly,phase)
            assert l["name"]==names[j] and l["parent"]==gn[i] and close(l["world"],world_matrix(q,center,s))
            if route=="three":assert close(l["local"],world_matrix(0,local,s)) and close(l["color"],LINEAR[color])
            else:assert close(l["local"]["position"],local) and quat(l["local"]["rotation"],[0,0,0,1]) and close(l["local"]["scale"],[s]*3) and l["material"]==color

def oracle(side,phase):
    # Independent screen-space rectangle projection and outer segment distance,
    # not the fixture's inverse coordinate classifier.
    ppu=H/(6*math.tan(f32(math.pi/3)/2));cut=f32(-.1);axis=side//4
    ideal=bytearray(W*H);allowed=bytearray([1])*(W*H);owner=bytearray(W*H)
    bounds=((-0.5,-0.5,cut,.5),(cut,-.5,.5,cut))
    outline=((-0.5,-.5),(.5,-.5),(.5,cut),(cut,cut),(cut,.5),(-.5,.5))
    for gy in range(axis):
        for gx in range(axis):
            for ly in range(4):
                for lx in range(4):
                    q,_,_,s,center,color=leaf(side,gx,gy,lx,ly,phase);cl=color+1
                    def project(x,y):
                        rx,ry=rotate(q,x*s,y*s)
                        return W/2+(center[0]+rx)*ppu,H/2-(center[1]+ry)*ppu
                    for x0,y0,x1,y1 in bounds:
                        pts=[project(x,y) for x in (x0,x1) for y in (y0,y1)]
                        xs=[x for x,y in pts];ys=[y for x,y in pts]
                        for y in range(max(0,math.ceil(min(ys)-.5)),min(H,math.ceil(max(ys)-.5))):
                            for x in range(max(0,math.ceil(min(xs)-.5)),min(W,math.ceil(max(xs)-.5))):
                                i=y*W+x;assert not ideal[i];ideal[i]=cl;allowed[i]=1<<cl;owner[i]=cl
                    pts=[project(x,y) for x,y in outline]
                    for (ax,ay),(bx,by) in zip(pts,pts[1:]+pts[:1]):
                        dx,dy=bx-ax,by-ay;den=dx*dx+dy*dy
                        for y in range(max(0,math.floor(min(ay,by)-.04)),min(H,math.ceil(max(ay,by)+.04))):
                            for x in range(max(0,math.floor(min(ax,bx)-.04)),min(W,math.ceil(max(ax,bx)+.04))):
                                px,py=x+.5,y+.5;t=max(0,min(1,((px-ax)*dx+(py-ay)*dy)/den))
                                if math.hypot(px-ax-t*dx,py-ay-t*dy)<=.04:
                                    i=y*W+x;assert owner[i] in (0,cl);owner[i]=cl;allowed[i]=(1<<cl)|1
    rgba=bytearray(bytes([0,0,0,255])*(W*H))
    for i,c in enumerate(ideal):
        if c:rgba[4*i:4*i+4]=bytes((*PALETTE[c-1],255))
    edge=sum(bool(x&(x-1)) for x in allowed)
    return ideal,allowed,bytes(rgba),edge

def probe_geometry(side,phase):
    axis=side//4;ppu=H/(6*math.tan(f32(math.pi/3)/2));result=[]
    for (gx,gy),li in zip(((0,0),(axis-1,0),(0,axis-1),(axis//2,axis//2)),(0,3,12,15)):
        lx=li%4;ly=li//4;q,_,_,s,center,color=leaf(side,gx,gy,lx,ly,phase)
        for kind,x,y in (("vertical",-.3,.3),("horizontal",.3,-.3),("notch",.3,.3)):
            x,y=rotate(q,x*s,y*s);px=math.floor(W/2+(center[0]+x)*ppu);py=math.floor(H/2-(center[1]+y)*ppu)
            c=0 if kind=="notch" else color+1
            result.append({"node":f"glyph-{gx}-{gy}-{lx}-{ly}","kind":kind,"x":px,"y":py,"expectedClass":c,"rgb":list(PALETTE[c-1]) if c else [0,0,0]})
    return result

def visual_guard(raw,control,reported,side,phase):
    ideal,allowed,expected,edge=control
    assert len(raw)==W*H*4;counts=[0]*4;changed=0
    for i,c in enumerate(ideal):
        r,g,b,a=raw[4*i:4*i+4];assert a==255
        if (r,g,b)==(0,0,0):actual=0
        else:
            matches=[j+1 for j,rgb in enumerate(PALETTE) if max(abs(r-rgb[0]),abs(g-rgb[1]),abs(b-rgb[2]))<=2]
            assert len(matches)==1;actual=matches[0];counts[actual-1]+=1
        assert allowed[i]&(1<<actual)
        changed+=actual!=c
    assert reported["actualForeground"]==sum(counts) and reported["paletteCounts"]==counts and reported["idealForeground"]==sum(bool(x) for x in ideal) and reported["edgePixels"]==edge and reported["boundaryDifferences"]==changed
    v.same(v.pair(expected,raw),reported["pairedOracle"])
    assert len(reported["probes"])==12 and sum(p["kind"]=="notch" for p in reported["probes"])==4
    for p,expected_probe in zip(reported["probes"],probe_geometry(side,phase)):
        assert {k:x for k,x in p.items() if k!="actual"}==expected_probe
        i=p["y"]*W+p["x"];assert allowed[i]==(1<<p["expectedClass"]) and p["actual"]==list(raw[4*i:4*i+4])

def stats_guard(side,route,stats):
    n=side*side;g=n//16
    if route=="gpu":
        assert stats=={"instances":n,"triangles":4*n,"drawCalls":1,"shadowDrawCalls":0,"residentMeshes":1,"residentTextures":0}
    else:
        required={"calls":2,"frameCalls":2,"drawCalls":g+1,"triangles":4*n+1,"points":0,"lines":0}
        assert stats["instances"]==n and stats["triangles"]==4*n and stats["drawCalls"]==g+1 and stats["sceneDrawCalls"]==g and stats["outputDrawCalls"]==1 and stats["totalTriangles"]==4*n+1 and stats["outputTriangles"]==1
        c=stats["referenceCounters"];assert c["delta"]==required
        assert all(c["after"][k]-c["before"][k]==x and c["before"][k]>=0 for k,x in required.items())
def draw_guard(side,route,row):
    n=side*side;count,output=(1,0) if route=="gpu" else (n//16,1);e=row["sampleEvidence"];device=row["device"]["deviceId"]
    assert e["unknown"]==0 and e["counts"]==[1] and len(e["draws"])==count+output and e["calls"]>=count+output
    if route=="gpu":assert e["calls"]==1
    common={"first":0,"firstInstance":0,"topology":"triangle-list","samples":1,"deviceId":device}
    scene={"method":"drawIndexed","count":12,"instances":n if route=="gpu" else 16,"baseVertex":0,**common}
    out={"method":"draw","count":3,"instances":1,**common}
    assert e["draws"]==[scene]*count+[out]*output
    assert row["nativeDrawAccounting"]=={"sceneDrawCalls":count,"outputDrawCalls":output,"sceneTriangles":4*n,"outputTriangles":output}
def timing_guard(row):
    u,s,f,c,t=[row[k] for k in TIMINGS]
    assert all(math.isfinite(x) for x in (u,s,f,c,t)) and min(u,s,f)>=0 and c>0 and t>0 and c+1e-6>=s+f and abs(t-u-c)<=1e-6
def summaries(rows):
    result={r:{k:v.describe([s["timing"][k] for s in rows if s["route"]==r]) for k in TIMINGS} for r in ROUTES}
    result["triaOverThreeUpdateToFence"]=result["gpu"]["updateToFenceMs"]["medianMs"]/result["three"]["updateToFenceMs"]["medianMs"]
    return result

def main(argv):
    assert BASE_ACCEPTED,"draft requires accepted exact R44 base"
    folder,root,revision,official_tar,output=map(Path,argv);revision=str(revision)
    raw=(folder/"dynamic-hierarchy.json").read_bytes();r=json.loads(raw)
    assert r["status"]=="VERIFIED" and r["experiment"]=="dynamic-hierarchy-r188" and r["acceptedBase"]==BASE
    assert r["viewport"]=={"width":W,"height":H,"samples":1,"devicePixelRatio":1}
    assert r["config"]=={"sides":[16,32],"cycle":list(CYCLE),"warmBlocks":2,"measuredBlocks":2,"routeOrder":[list(x) for x in ORDER]}
    profile=r["browser"];assert profile["requestedProfile"]=="software-vulkan-headful" and profile["mode"]=="headful-x11"
    def git(*args):return subprocess.check_output(["git",*args],cwd=root,text=True).strip()
    c=r["candidate"];assert git("rev-parse","HEAD")==revision==c["revision"] and git("rev-parse","HEAD^{tree}")==c["tree"]
    assert not git("status","--porcelain","--untracked-files=no")
    pkg="packages/tria-web";paths=set(git("ls-files",pkg+"/src",pkg+"/tsconfig.json",pkg+"/package.json",pkg+"/wasm",pkg+"/examples").splitlines())
    assert paths==set(c["source"])
    for p,e in c["source"].items():
        body=(root/p).read_bytes();assert e=={"bytes":len(body),"sha256":v.digest(body)}
    binding_raw=(root/pkg/"wasm/BUILD_BINDING.json").read_bytes();b=json.loads(binding_raw)
    assert b["mode"]=="fresh_build" and c["binding"]=={"sha256":v.digest(binding_raw),"inputCount":len(b["inputs"]["files"]),"outputCount":len(b["outputs"]),"outputs":b["outputs"]}
    for p,h in {**b["inputs"]["files"],**b["outputs"]}.items():assert v.digest((root/p).read_bytes())==h
    for p,h in r["harness"].items():assert v.digest((root/p).read_bytes())==h
    for p,row in c["served"].items():
        assert p.startswith("/"+pkg+"/")
        assert row==(c["emitted"][p[len(pkg)+2:]] if p.startswith("/"+pkg+"/dist/") else c["source"][p[1:]])
    pin=r["official"]["archive"];tar=official_tar.read_bytes()
    assert r["official"]["status"]=="VERIFIED" and pin["revision"]=="188" and pin["commit"]=="ef8cc6431ec0caea30aa9326dcf5d55d83f77391"
    assert len(tar)==pin["bytes"]==4490394 and v.digest(tar)==pin["sha256"]=="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
    assert hashlib.sha1(tar).hexdigest()==pin["shasum"] and "sha512-"+base64.b64encode(hashlib.sha512(tar).digest()).decode()==pin["integrity"]
    modules={}
    with tarfile.open(official_tar,"r:gz")as z:
        for name in r["official"]["buildModules"]:
            body=z.extractfile("package/build/"+name).read();modules[name]={"bytes":len(body),"sha256":v.digest(body)}
    assert modules==r["official"]["buildModules"]
    actual_modules={k:modules[k] for k in ("three.core.js","three.nodes.js","three.webgpu.js")}
    ideal_receipt=json.loads((root/"docs/evidence/r45-dynamic-hierarchy-plan/analytic-oracle.json").read_bytes())["rows"]
    seen={"dynamic-hierarchy.json"}
    def read(e):
        name=e["file"];assert Path(name).name==name and name not in seen;seen.add(name)
        f=folder/name;assert f.is_file() and not f.is_symlink()
        body=f.read_bytes();assert len(body)==e["bytes"] and v.digest(body)==e["sha256"];return body
    results=[]
    assert [w["side"] for w in r["workloads"]]==[16,32]
    for item in r["workloads"]:
        side=item["side"];n=side*side;g=n//16
        assert item["status"]=="VERIFIED" and item["instances"]==n and item["groups"]==g and item["triangles"]==4*n
        imp=item["officialImport"];assert imp["revision"]=="188" and imp["verifiedModules"]==actual_modules and imp["external"]==[]
        for key in ("served","received"):
            assert len(imp[key])==3
            for row in imp[key]:assert row["status"]==200 and row["path"].startswith("/reference-release/") and {"bytes":row["bytes"],"sha256":row["sha256"]}==actual_modules[row["path"].split("/")[-1]]
        for row in item["runtimeImport"]:assert row["status"]==200 and {"bytes":row["bytes"],"sha256":row["sha256"]}==c["served"][row["path"]]
        controls={p:oracle(side,p) for p in CYCLE};cpu={};refs={};images={};states={};tokens={}
        for p in CYCLE:
            control=controls[p];ideal,_,rgba,edge=control;expected=next(x for x in ideal_receipt if x["side"]==side and x["phase"]==p)
            assert v.digest(rgba)==expected["idealRgbaSha256"]==item["analytic"][str(p)]["idealRgbaSha256"]
            assert v.digest(bytes(bool(x) for x in ideal))==expected["idealMaskSha256"] and item["analytic"][str(p)]["edgePixels"]==edge
            row=item["cpu"][str(p)];assert row["count"]==g and row["telemetry"]["frame_count"]==row["frameBefore"]+1
            assert row["telemetry"]["nodes"]==n+g and row["telemetry"]["draws"]==n and row["telemetry"]["triangles"]==4*n
            cpu[p]=read(row["rgba"]);assert v.png_rgba(read(row["png"]))==cpu[p]
            state_guard(json.loads(read(row["state"])),side,p,"cpu");read(row["scene"]);visual_guard(cpu[p],control,row["visual"],side,p)
        assert len({v.digest(x) for x in cpu.values()})==4
        for stage in ("pre","warm","measured","post"):
            frames=item[stage];times=item[stage+"Timings"];assert len(frames)==len(times)==(32 if stage in ("warm","measured") else 8)
            order=[(r,p,None,None) for r in ROUTES for p in CYCLE] if stage in ("pre","post") else [(route,p,b,pos) for b,block in enumerate(ORDER) for pos,route in enumerate(block) for p in CYCLE]
            for row,t,(route,p,b,pos) in zip(frames,times,order):
                assert (row["route"],row["phase"],row["block"],row["position"])==(route,p,b,pos)==(t["route"],t["phase"],t["block"],t["position"])
                assert row["updated"]==g and row["tokenAfter"]==row["tokenBefore"]+(1 if route=="gpu" else 2)
                assert route not in tokens or row["tokenBefore"]==tokens[route];tokens[route]=row["tokenAfter"]
                stats_guard(side,route,row["stats"]);timing_guard(t["timing"])
                if route not in refs:refs[route]=row["device"]
                v.verify_device(row["device"],refs[route],profile,True)
                k=route,p
                if stage=="pre":
                    sr=read(row["state"]);assert v.digest(sr)==row["stateSha256"];state_guard(json.loads(sr),side,p,route);states[k]=row["stateSha256"]
                else:assert row["stateSha256"]==states[k]
                if stage!="warm":
                    rgb=read(row["rgba"]);assert v.png_rgba(read(row["png"]))==rgb and row["screenshotPhysical"]==[W,H]
                    if stage=="pre":visual_guard(rgb,controls[p],row["visual"],side,p);images[k]=rgb
                    else:assert rgb==images[k]
                    v.same(v.pair(cpu[p],rgb),row["pairedCpu"])
                if stage in ("pre","post"):draw_guard(side,route,row)
        assert refs["gpu"]["adapter"]==refs["three"]["adapter"] and refs["gpu"]["format"]==refs["three"]["format"]
        assert item["routes"]["three"]["setup"]["canvasFormat"]==refs["three"]["format"]
        for route in ROUTES:assert len({v.digest(images[route,p]) for p in CYCLE})==4
        for p,row in zip(CYCLE,item["prePair"]):assert row["phase"]==p;v.same(v.pair(images["gpu",p],images["three",p]),{k:x for k,x in row.items() if k!="phase"})
        summary=summaries(item["measuredTimings"]);summary["blocks"]=[{"block":i,**summaries([r for r in item["measuredTimings"] if r["block"]==i])} for i in range(2)]
        v.same(summary,item["summary"]);results.append({"side":side,"summary":summary})
    assert seen=={p.name for p in folder.iterdir()} and len(seen)==241
    output.write_text(json.dumps({"verified":True,"scope":"Independent exact raw current-phase hierarchy/visual/native/timing verification; no new render","reportSha256":v.digest(raw),"pngs":104,"rgba":104,"stateFiles":24,"scenes":8,"workloads":results},indent=2)+"\n")
    print("Independent dynamic hierarchy raw controls verified.")
if __name__=="__main__":
    if len(sys.argv)!=6:raise SystemExit("verify-dynamic-hierarchy.py RESULT_DIR ROOT CANDIDATE_SHA THREE_ARCHIVE RECEIPT")
    main(sys.argv[1:])
