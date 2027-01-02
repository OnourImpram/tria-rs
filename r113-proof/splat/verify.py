"""Pure R113 targeted proof: raw CPU pixels/depth, packed GPU rows, EWA markers."""
import argparse, hashlib, json, re, struct
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("phase",choices=["old","new"])
p.add_argument("route",choices=["cpu","ewa","gpu"])
p.add_argument("evidence",type=Path)
a=p.parse_args()
D=a.evidence
old=a.phase=="old"
s=(D/"stdout").read_text()
e=(D/"stderr").read_text()
assert (D/"exit").read_text().strip()==("101" if old else "0")
route=a.route
names={"cpu":("r113_cpu_offscreen_splat_footprints_render","r113_cpu_splat_healthy_controls"),"ewa":("r113_ewa_offscreen_splat_footprints_project","r113_ewa_splat_healthy_controls"),"gpu":("r113_gpu_raw_splat_footprints_pack","r113_gpu_splat_healthy_controls")}[route]
sentinel=f"R113_{route.upper()}_SPLAT_TARGET: intersecting raw footprints culled"
assert s.count("running 2 tests")==1
assert len(re.findall(r"^test result: FAILED\. 1 passed; 1 failed;",s,re.M))==int(old)
assert len(re.findall(r"^test result: ok\. 2 passed; 0 failed;",s,re.M))==int(not old)
blocks=list(re.finditer(r"^test ((?:[\w:]+::)?[\w]+) \.\.\. (.*?)(?=^test |^failures:|^test result:|\Z)",s,re.M|re.S))
assert len(blocks)==2
for i,name in enumerate(names):
    status="FAILED" if old and i==0 else "ok"
    matches=[m for m in blocks if m[1].split("::")[-1]==name]
    assert len(matches)==1 and matches[0][2].strip().splitlines()[-1]==status
assert e.count(sentinel)==int(old)
assert len(re.findall(r"panicked at",e))==int(old)
assert len(re.findall(r"thread '(?:[\w:]+::)?"+names[0]+r"'[^\n]*panicked at",e))==int(old)
edges={"left":(-1.5,0.0,0,15),"right":(1.5,0.0,31,15),"top":(0.0,1.5,15,0),"bottom":(0.0,-1.5,15,31)}
def marker(prefix):
    return re.findall(re.escape(prefix)+r"[^\r\n]*",s)
def sha(b):return hashlib.sha256(b).hexdigest()
files={}
def read(name,size):
    b=(D/"raw"/name).read_bytes()
    assert len(b)==size
    files[name]=sha(b)
    return b
if route=="cpu":
    rows=marker("R113_CPU case=")
    assert len(rows)==12
    assert marker("R113_CPU_HEALTHY ")==["R113_CPU_HEALTHY rows=3 far_first=true tie_stable=true"]
    for (case,(_,_,x,y)) in edges.items():
        references=[]
        for w in [1,4,16]:
            ar=read(f"{case}-raw-w{w}.rgba",4096)
            br=read(f"{case}-projected-w{w}.rgba",4096)
            for kind in ["raw","projected"]:
                assert read(f"{case}-{kind}-w{w}.depth",4096)==struct.pack("<f",1.0)*1024
            idx=(y*32+x)*4
            assert br[idx]>0 and br[idx+1:idx+4]==bytes([0,0,255])
            assert all(br[i+1:i+4]==bytes([0,0,255]) for i in range(0,4096,4))
            assert ar==(bytes([0,0,0,255])*1024 if old else br)
            assert f"R113_CPU case={case} workers={w} rows={0 if old else 1} raw_edge={ar[idx]} projected_edge={br[idx]} equal={str(not old).lower()}" in rows
            references.append(br)
        assert references[0]==references[1]==references[2]
elif route=="ewa":
    rows=marker("R113_EWA case=")
    assert len(rows)==4
    assert marker("R113_EWA_HEALTHY ")==["R113_EWA_HEALTHY rows=3 source_order=2,0,1"]
    for case,(x,y,_,_) in edges.items():
        if old: assert f"R113_EWA case={case} rows=0" in rows
        else:
            (r,)= [r for r in rows if r.startswith(f"R113_EWA case={case} ")]
            m=re.fullmatch(r"R113_EWA case=\w+ rows=1 source=0 center=\[([^]]+)\] radius=20 conic=\[([^]]+)\]",r)
            assert m and list(map(float,m[1].split(", ")))==[x,y,2.0]
            c=[1/16.3,0,1/43.34] if x==0 else [1/43.34,0,1/16.3]
            assert all(abs(v-t)<1e-6 for v,t in zip(map(float,m[2].split(", ")),c,strict=True))
else:
    assert marker("R113_GPU_HEALTHY ")==["R113_GPU_HEALTHY perspective=false rows=3 far_first=true tie_stable=true","R113_GPU_HEALTHY perspective=true rows=3 far_first=true tie_stable=true"]
    rows=marker("R113_GPU route=")
    assert len(rows)==8
    for r in ["fallback","ewa"]:
        for case,(x,y,_,_) in edges.items():
            ar=read(f"{r}-{case}-raw.rows",0 if old else 48)
            br=read(f"{r}-{case}-projected.rows",48)
            v=struct.unpack("<12f",br)
            assert v[:4]==(x,y,0.5 if r=="fallback" else 0.9375,struct.unpack("<f",bytes.fromhex("1173c041"))[0] if r=="fallback" else 20.)
            assert v[7:]==(0.5,1.,0.,0.,1.)
            c=[1/64.3,0,1/64.3] if r=="fallback" else ([1/16.3,0,1/43.34] if x==0 else [1/43.34,0,1/16.3])
            assert all(abs(q-t)<1e-6 for q,t in zip(v[4:7],c,strict=True))
            if not old:
                u=struct.unpack("<12f",ar)
                assert u[:4]==v[:4] and u[7:]==v[7:]
                if r=="fallback": assert ar==br
                else: assert all(abs(q-t)<1e-6 for q,t in zip(u[4:7],v[4:7],strict=True))
            assert f"R113_GPU route={r} case={case} raw={0 if old else 1} projected=1 equal={str(not old).lower()}" in rows
if route!="ewa": assert {f.name for f in (D/"raw").iterdir()}==set(files)
print(json.dumps({"phase":a.phase,"route":route,"rows":len(rows),"raw_sha256":files},sort_keys=True))
