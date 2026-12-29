#!/usr/bin/env python3
"""Frozen independent R93 geometry/mapping analytic witnesses. No renderer import."""
import argparse, functools, hashlib, json, math, pathlib, struct

CASES = (
    "front", "zero-red", "negative", "bias-only", "neutral-signed", "lateral",
    "scale-model", "vertex-chart", "decoys", "complementary", "retained-complement",
    "flip", "quarter-turn", "repeat", "negative-tiny-repeat", "negative-tiny-mirror",
    "clamp", "shared-ordinal", "hidden", "perspective", "streams", "two-requests",
    "limit-requests", "standard", "physical",
)
DENIALS = (
    "ordinal", "duplicate", "request-cap", "missing-secondary",
    "scale-nan", "bias-nan", "scale-inf", "bias-inf", "scale-negative-inf", "bias-negative-inf",
    "scale-high", "bias-high", "scale-low", "bias-low", "nan-rotation", "inf-offset", "huge-scale",
    "huge-offset", "huge-uv", "srgb", "linear-filter", "mip-chain", "cpu-mip", "compressed",
    "large-source", "zero-normal", "unreferenced-zero-normal", "large-position", "output-position",
    "lines", "reflected", "blend", "morph", "skin-streams", "active-skin", "shadow-only", "caster-bounds",
    "taa", "outline", "frame-cap", "vertex-cap", "index-cap", "total-source-cap", "frame-first",
    "hidden-zero", "late-invalid",
)
UV = ((.25,.75),(.75,.75),(.75,.25),(.25,.25))
INDS = (0,1,2,0,2,3)
IDENTITY=(1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.)
RED=(255,0,0,255)
BLUE=(0,0,255,255)
CLEAR=(0,0,0,255)
BLUE_CASES={"front","zero-red","negative","bias-only","neutral-signed"}
LATERAL={"lateral","scale-model","shared-ordinal","two-requests"}
SHARED={"shared-ordinal","two-requests"}
ZERO={"zero-red","neutral-signed","negative-tiny-mirror","limit-requests"}
def need(ok,msg):
    if not ok:
        raise AssertionError(msg)
def p(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def geom_shape(c):
    if c=="scale-model":
        return .25,.5,0.
    if c=="perspective":
        return 1.75,1.75,0.
    if c in SHARED:
        return .25,.25,-.5
    return .5,.5,0.
def height(c):
    if c in ZERO:
        return (0.,)*4
    if c=="negative":
        return (-.5,)*4
    if c in LATERAL or c in {"streams","negative-tiny-repeat","clamp"}:
        return (.25,)*4
    if c in {"vertex-chart","decoys","repeat"}:
        return .5,.75,.25,0.
    if c in {"complementary","retained-complement","flip"}:
        return .75,.5,0.,.25
    if c=="quarter-turn":
        return 0.,.5,.75,.25
    return (.5,)*4
def mesh(c, pos):
    hx,hy,center=geom_shape(c)
    # Independent four literal local authored corners; cardinal unit axes.
    vertices=[]
    for i,(x,y) in enumerate(((-hx,-hy),(hx,-hy),(hx,hy),(-hx,hy))):
        x+=center
        z=-0. if c=="neutral-signed" and i==0 else 0.
        if pos[i]!=0:
            if c in LATERAL:
                x+=pos[i]
            else:
                z=pos[i]
        n=(2.,-0.,0.) if c in LATERAL else (-0.,0.,2.)
        if c in {"complementary","retained-complement"}:
            uv=(.25,.25)
        elif c in {"negative-tiny-repeat","negative-tiny-mirror"}:
            uv=(-2**-30,.25)
        elif c=="clamp":
            uv=(2.,-1.)
        else:
            uv=UV[i]
        vertices.append(((x,y,z),n,uv))
    complement=tuple((1-u,v) for u,v in UV)
    streams=[(),(),(),()]
    if c=="complementary":
        streams[1]=complement
    elif c=="retained-complement":
        streams[1]=((.25,.25),)*4
        streams[2]=complement
    elif c=="streams":
        streams=[((1.,-0.,0.,-1.),)*4,complement,UV,((1.,-0.,0.,1.),)*4]
    return vertices,streams
def draws(c,baked):
    model=list(IDENTITY)
    if c=="scale-model":
        model[0]=2.
    m0=mesh(c,(0.,)*4)
    m1=mesh(c,height(c)) if baked else m0
    # Original ordinal zero always hidden, not a skipped index.
    rows=[(0,model,m1 if c=="hidden" else m0,RED),(1,model,m0 if c=="hidden" else m1,RED)]
    if c in BLUE_CASES:
        rows.append((1,IDENTITY,mesh("front",(.25,)*4),BLUE))
    elif c in SHARED:
        t=list(IDENTITY);t[12]=1.
        rows.append((1,t,m1 if c=="two-requests" else m0,RED))
    if c=="limit-requests":
        rows.extend([rows[0]]*254)
    return rows
def u32(x):return struct.pack("<I",x)
def fl(xs):return struct.pack("<"+"f"*len(xs),*xs)
def geom_bytes(rows):
    out=bytearray(u32(len(rows))+u32(1))
    for layer,model,(vertices,streams),_ in rows:
        out.extend(u32(layer)+fl(model)+u32(len(vertices)))
        for xyz,n,uv in vertices:out.extend(fl(xyz+n+uv))
        out.extend(u32(len(INDS)))
        for i in INDS:out.extend(u32(i))
        for stream in streams:
            out.extend(u32(len(stream)))
            for row in stream:out.extend(fl(row))
    return bytes(out)
def project(c,xyz,model):
    x,y,z=xyz
    x=model[0]*x+model[12]
    y=model[5]*y+model[13]
    z=model[10]*z+model[14]
    if c=="perspective":
        w=4.-z
        return 32.+32.*x/w,32.-32.*y/w,1.5-3./w
    return 32.+32.*x,32.-32.*y,.5-z/4.
def tri_z(x,y,a,b,c):
    # Analytical affine window-depth plane, independently at pixel center.
    q=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
    u=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/q
    v=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/q
    w=1-u-v
    if min(u,v,w)<-1e-12:return None
    return u*a[2]+v*b[2]+w*c[2]
def image(c,rows):
    # No rasterizer implementation sampled. Constant colors and all complete
    # projected triangles; all exterior boundaries here are integral pixels.
    triangles=[]
    for layer,model,(verts,_),color in rows:
        if not layer:continue
        pp=[project(c,v[0],model) for v in verts]
        triangles.extend((color,pp[a],pp[b],pp[d]) for a,b,d in ((0,1,2),(0,2,3)))
    rgba=bytearray();depth=[]
    for y in range(64):
        for x in range(64):
            z=1.;color=CLEAR
            for rgb,a,b,c0 in triangles:
                nz=tri_z(x+.5,y+.5,a,b,c0)
                if nz is not None and 0<=nz<z:
                    z=nz;color=rgb
            rgba.extend(color);depth.append(z)
    return bytes(rgba),tuple(depth)
@functools.lru_cache(maxsize=None)
def analytic(case,baked):
    rows=draws(case,baked)
    color,depth=image(case,rows)
    dg=geom_bytes(rows)
    return {"rgba":color,"depth":depth,"geom":dg}
def expected():
    result={}
    for c in CASES:
        result[c]={}
        for b in (False,True):
            q=analytic(c,b)
            result[c]["baked" if b else "old"]={
                "rgba":p(q["rgba"]),"geometry":p(q["geom"]),
                "depthAnalyticF32":p(fl(q["depth"])),
                "centerRGBA":list(q["rgba"][4*(32*64+32):4*(32*64+32)+4]),
                "centerDepth":q["depth"][32*64+32],
                "redPixels":sum(q["rgba"][i:i+4]==bytes(RED) for i in range(0,len(q["rgba"]),4)),
                "bluePixels":sum(q["rgba"][i:i+4]==bytes(BLUE) for i in range(0,len(q["rgba"]),4)),
            }
    return result
def expected_names(phase):
    if phase=="legacy":
        labels=[f"{k}-{c}" for c in CASES for k in ("old","baked")]
    else:
        labels=[f"desired-{c}" for c in CASES]+["desired-empty","atomic-after"]
    return {f"{n}-w{w}.{ext}" for n in labels for w in (1,4) for ext in ("rgba","depth","geom")}
def phase_row(n):
    label=n.split("-w",1)[0]
    if label in {"desired-empty","atomic-after"}:
        return "front",False
    c=label.split("-",1)[1]
    need(c in CASES,("unknown case",n))
    return c,label.startswith(("baked-","desired-"))
def observed(path,phase):
    names=expected_names(phase)
    need({q.name for q in path.iterdir()}==names,"complete raw member names")
    result={}
    for n in sorted(names):
        q=path/n
        need(q.is_file() and not q.is_symlink(),("regular file",n))
        data=q.read_bytes();c,baked=phase_row(n)
        exp=analytic(c,baked)
        ext=n.rsplit(".",1)[1]
        if ext!="depth":
            need(data==exp[ext],("independent whole byte witness",n,p(data),p(exp[ext])))
            result[n]=p(data)
        else:
            need(len(data)==16384,("depth size",n))
            got=struct.unpack("<4096f",data)
            need(all(math.isfinite(v) for v in got),("finite depth",n))
            delta=max(abs(x-y) for x,y in zip(exp["depth"],got))
            need(delta<=2e-6,("independent depth plane",n,delta))
            need(all(x!=1. or y==1. for x,y in zip(exp["depth"],got)),("literal clear depth",n))
            result[n]={**p(data),"maximumAnalyticDifference":delta}
        if "-w4." in n:
            need(data==(path/n.replace("-w4.","-w1.")).read_bytes(),("literal worker parity",n))
    return result
def join(legacy,desired):
    for c in CASES:
        for w in (1,4):
            for ext in ("rgba","depth","geom"):
                n=f"desired-{c}-w{w}.{ext}"
                need((desired/n).read_bytes()==(legacy/f"baked-{c}-w{w}.{ext}").read_bytes(),
                     ("complete actual independent baked raw",n))
    for k in ("desired-empty","atomic-after"):
        for w in (1,4):
            for ext in ("rgba","depth","geom"):
                n=f"{k}-w{w}.{ext}"
                need((desired/n).read_bytes()==(legacy/f"old-front-w{w}.{ext}").read_bytes(),("neutral/atomic",n))
def self_test():
    rows=expected()
    need(len(rows)==25 and len(DENIALS)==46 and len(set(DENIALS))==46,"frozen counts")
    need(rows["front"]["old"]["centerRGBA"]==list(BLUE)
         and rows["front"]["baked"]["centerRGBA"]==list(RED),"real occlusion crossing")
    need(rows["front"]["old"]["centerDepth"]==.4375 and rows["front"]["baked"]["centerDepth"]==.375,"exact front depth")
    need(rows["lateral"]["old"]["rgba"]!=rows["lateral"]["baked"]["rgba"]
         and rows["scale-model"]["old"]["rgba"]!=rows["scale-model"]["baked"]["rgba"],"real silhouettes")
    need(rows["hidden"]["old"]["rgba"]==rows["hidden"]["baked"]["rgba"]
         and rows["hidden"]["old"]["geometry"]!=rows["hidden"]["baked"]["geometry"],"original hidden ordinal")
    need(rows["vertex-chart"]["baked"]==rows["decoys"]["baked"]==rows["repeat"]["baked"],"red only / wrap")
    need(rows["complementary"]["baked"]["rgba"]==rows["flip"]["baked"]["rgba"]
         and rows["complementary"]["baked"]["depthAnalyticF32"]==rows["flip"]["baked"]["depthAnalyticF32"],"independent selected chart")
    need(rows["negative-tiny-mirror"]["old"]==rows["negative-tiny-mirror"]["baked"],"mirror neutral")
    need(rows["perspective"]["old"]["redPixels"]==784 and rows["perspective"]["baked"]["redPixels"]==1024,"actual perspective silhouette model")
    need(len(expected_names("legacy"))==300 and len(expected_names("desired"))==162,"all frozen raw names")
    return rows
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--legacy",type=pathlib.Path);ap.add_argument("--desired",type=pathlib.Path)
    ap.add_argument("--expected",action="store_true")
    a=ap.parse_args()
    rows=self_test()
    if a.expected:
        print(json.dumps(rows,sort_keys=True,separators=(",",":")))
        return
    need(a.legacy is not None,"legacy required")
    report={"legacy":observed(a.legacy,"legacy")}
    if a.desired is not None:
        report["desired"]=observed(a.desired,"desired");join(a.legacy,a.desired)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
