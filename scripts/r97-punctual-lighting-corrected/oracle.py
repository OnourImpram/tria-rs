#!/usr/bin/env python3
"""Independent analytic R97 provisional native CPU punctual-lighting oracle.

No product code, no native or browser execution and no observed values used.
Predicts complete RGBA/depth attachments from a represented authored chart.
"""
import argparse
import hashlib
import json
import math
import struct

MIXED = 2511 / 8192
CASES = [
    "point-floor-near", "point-floor-far", "point-above-floor", "point-half",
    "point-one", "point-near-cutoff", "point-cutoff", "point-outside",
    "point-unbounded", "point-unbounded-negative-zero", "point-tiny-range",
    "spot-quarter", "spot-half", "spot-three-quarter", "spot-inner", "spot-outside",
    "spot-unbounded", "point-zero-intensity", "spot-negative-zero-intensity",
    "point-coincident", "ggx-point", "perspective-point", "rotated-point",
    "mixed", "cap", "empty",
]
MAIN = (30,30,34,34)
CONTROL = (48,30,52,34)
LAMP = (1., .75, .5)
BASE = (.5, .25, .75)
UNLIT = (.25,.5,.75)

def fp32(v):
    return struct.unpack("<f", struct.pack("<f",v))[0]

def unit(a):
    d=math.hypot(*a)
    return tuple(x/d for x in a) if d else None

def light(w,z,r,i,dx=0,color=LAMP):
    return dict(pos=(w/128+dx,-w/128,z),r=r,i=i,color=color)

def cone(w,r,i,c,z=.5):
    d=light(w,z,r,i)
    return {**d,"dir":tuple(map(fp32,(math.sqrt(1-c*c),0,-c))),
            "inner":fp32(math.acos(.9)),"outer":fp32(math.acos(.5))}

def config(case,mixed=MIXED):
    w=.5; spec=0.;vertex=(1.,1.,1.);emission=(0.,0.,0.);persp=case=="perspective-point"
    pts=[];sps=[];drs=[];req=[]
    if case in ("point-floor-near","point-floor-far","point-above-floor"):
        w=.25; z={"point-floor-near":1/32,"point-floor-far":1/16,"point-above-floor":1/8}[case]
        pts=[light(w,z,2,92/8192)]
    elif case in ("point-half","point-one","point-near-cutoff","point-cutoff","point-outside","rotated-point","empty"):
        z={"point-one":1,"point-near-cutoff":1.5,"point-cutoff":2,"point-outside":2.25}.get(case,.5)
        pts=[light(w,z,2,4966/8192)]
    elif case in ("point-unbounded","point-unbounded-negative-zero"):
        pts=[light(w,.5,-0. if case.endswith("negative-zero") else 0.,1142/8192)]
    elif case=="point-tiny-range":
        w=1/256; pts=[light(w,1/2048,1/1024,41/8192)]
    elif case in ("spot-quarter","spot-half","spot-three-quarter","spot-inner","spot-outside"):
        w=.25;cs={"spot-quarter":.6,"spot-half":.7,"spot-three-quarter":.8,"spot-inner":.98,"spot-outside":.4}
        sps=[cone(w,2,2888/8192,cs[case])]
    elif case=="spot-unbounded":
        w=.25;sps=[cone(w,0,601/8192,.7)]
    elif case=="point-zero-intensity":pts=[light(w,.5,2,0.)]
    elif case=="spot-negative-zero-intensity":sps=[cone(w,2,-0.,.7)]
    elif case=="point-coincident":pts=[light(w,0,2,.5)]
    elif case in ("ggx-point","perspective-point"):
        spec=1.;pts=[light(w,.5,2,(2832 if persp else 2831)/8192)]
    elif case=="mixed":
        spec=1.;vertex=(.75,.5,1.);emission=(1/64,1/32,1/128)
        drs=[dict(dir=(0.,0.,1.),color=(.25,.5,1.),i=.125)]
        pts=[light(w,.5,2,mixed),light(w,.75,2,.0625,.125,(.5,1.,.25)),light(w,.25,0,1.)]
        sps=[cone(w,2,.125,.7),cone(w,2,.0625,.98,1.)];req=[("spot",0),("point",0)]
    elif case=="cap":
        pts=[light(w,.5,2,0.)]*63+[light(w,.5,2,4966/8192)]
        req=[("point",j) for j in reversed(range(64))]
    else: raise AssertionError(case)
    if case not in ("empty","mixed","cap"):
        req=[("point" if pts else "spot",0)]
    return dict(w=w,spec=spec,vertex=vertex,emission=emission,persp=persp,pts=pts,sps=sps,drs=drs,req=req)

def inc(light,p,is_spot,selected):
    vec=tuple(a-b for a,b in zip(light["pos"],p));d=math.hypot(*vec)
    if not d or (is_spot and not selected and d<=1e-6):return None
    r=light["r"]
    if (not selected and r==0) or (r>0 and d>=r):return None
    l=tuple(q/d for q in vec)
    # r188 default decay=2, denominator floor .01; old softened inverse square.
    window=(1-(d/r)**4)**2 if r>0 else 1.
    a=window/(max(d*d,.01) if selected else d*d+1.)
    if is_spot:
        source=unit(light["dir"])
        ct=-sum(x*y for x,y in zip(l,source))
        cs=math.cos(light["outer"]);ci=math.cos(light["inner"])
        t=max(0.,min(1.,(ct-cs)/(ci-cs)))
        a*=t*t*(3-2*t) if selected else t*t
    return l,tuple(q*light["i"]*a for q in light["color"])

def radiance(c,x,y,desired):
    # Orthographic and a conventional perspective plane have independently
    # authored width w at positive eye depth 4.
    p=(c["w"]*((x+.5)/64-.5),c["w"]*(.5-(y+.5)/64),0.)
    v=unit((-p[0],-p[1],4.)) if c["persp"] else (0.,0.,1.)
    out=list(c["emission"]);albedo=tuple(a*b for a,b in zip(BASE,c["vertex"]))
    sources=[(unit(q["dir"]),tuple(c*q["i"] for c in q["color"])) for q in c["drs"]]
    sel=set(c["req"]) if desired else set()
    for kind in ("point","spot"):
        for ordinal,q in enumerate(c["pts" if kind=="point" else "sps"]):
            item=inc(q,p,kind=="spot",(kind,ordinal) in sel)
            if item:sources.append(item)
    for l,rgb in sources:
        if l[2]<=0:continue
        h=unit(tuple(a+b for a,b in zip(l,v)));nl=l[2];nv=v[2]
        nh=h[2];vh=sum(a*b for a,b in zip(v,h))
        # Existing Tria Standard analytic BRDF, not Three.js BRDF parity.
        f=c["spec"]*(.04+.96*(1-vh)**5)
        rough=.5;d=rough**4/(math.pi*(nh*nh*(rough**4-1)+1)**2)
        k=(rough+1)**2/8;G=(nl/(nl*(1-k)+k))*(nv/(nv*(1-k)+k))
        s=d*G*f/max(4*nl*nv,.0001)
        for j in range(3):out[j]+=((1-f)*albedo[j]/math.pi+s)*nl*rgb[j]
    return out

def continuous(v):
    x=12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
    return 255*max(0.,min(1.,x))
def code(v):return math.floor(continuous(v)+.5)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def within(rect,x,y):return rect[0]<=x<rect[2] and rect[1]<=y<rect[3]
def render(c,desired):
    p=bytearray();z=bytearray();margin=.5;lit=[]
    for y in range(64):
        for x in range(64):
            if within(MAIN,x,y):
                val=radiance(c,x,y,desired)
                depth=.75 if c["persp"] else .5
                margin=min(margin,*(abs(continuous(v)-math.floor(continuous(v))-.5) for v in val))
                lit.append([code(v) for v in val])
            elif within(CONTROL,x,y):
                val=UNLIT;depth=.75 if c["persp"] else .5
            else:val=(0.,0.,0.);depth=1.
            p.extend([*(code(v) for v in val),255]);z.extend(struct.pack("<f",depth))
    return bytes(p),bytes(z),margin,lit
def search():
    # Pure prefreeze high-margin dyadic intensity choice for the mixed frame.
    best=None
    for k in range(512,4097):
        c=config("mixed",k/8192);m=.5
        for state in (False,True):
            for y in range(MAIN[1],MAIN[3]):
                for x in range(MAIN[0],MAIN[2]):
                    m=min(m,*(abs(continuous(v)-math.floor(continuous(v))-.5) for v in radiance(c,x,y,state)))
        if best is None or m>best[0]:best=(m,k)
    return best

def main():
    a=argparse.ArgumentParser();a.add_argument("--search-mixed",action="store_true");args=a.parse_args()
    if args.search_mixed:
        print(json.dumps({"margin":search()[0],"numerator":search()[1],"denominator":8192}));return
    cases={};global_margin=.5
    for name in CASES:
        c=config(name);old,depth,mo,ol=render(c,False);new,dn,mn,nl=render(c,True);assert depth==dn
        changed=sum(old[i:i+4]!=new[i:i+4] for i in range(0,len(old),4))
        expected_neutral={"point-cutoff","point-outside","spot-outside","point-zero-intensity","spot-negative-zero-intensity","point-coincident","empty"}
        assert (changed==0)==(name in expected_neutral),name
        global_margin=min(global_margin,mo,mn)
        off=(32*64+32)*4
        cases[name]={"old":pin(old),"desired":pin(new),"depth":pin(depth),"oldLitPixels":ol,"desiredLitPixels":nl,
            "oldAxis":list(old[off:off+4]),"desiredAxis":list(new[off:off+4]),"changedPixels":changed,
            "marginOld":mo,"marginDesired":mn,"selection":c["req"]}
    assert global_margin>=.03,global_margin
    assert cases["point-floor-near"]["desiredAxis"]==cases["point-floor-far"]["desiredAxis"]==[117,73,102,255]
    assert cases["point-above-floor"]["desiredAxis"]==[95,58,83,255]
    assert cases["point-unbounded"]["desiredAxis"]==cases["point-unbounded-negative-zero"]["desiredAxis"]
    assert cases["point-half"]["old"]==cases["rotated-point"]["old"] and cases["point-half"]["desired"]==cases["rotated-point"]["desired"]
    assert cases["point-half"]["old"]==cases["cap"]["old"] and cases["point-half"]["desired"]==cases["cap"]["desired"]
    old,depth,_,_=render(config("point-half"),False)
    sentinel=bytes((37,19,71,43))*4096;sd=struct.pack("<I",0x7fc02345)*4096
    print(json.dumps(dict(schema="tria-r97-punctual-lighting-provisional-independent-model-v1",cases=cases,
        minimumHalfCodeMargin=global_margin,counts=dict(cases=len(CASES),changed=sum(v["changedPixels"]>0 for v in cases.values()),neutral=sum(v["changedPixels"]==0 for v in cases.values()),fullPixelsEach=4096,litPanelPixels=16,unlitControlPixels=16),
        nonCalledSentinel=dict(rgba=pin(sentinel),depth=pin(sd)),nonCalledPopulated=dict(rgba=pin(old),depth=pin(depth)),
        emptyMixed=dict(rgba=pin(render(config("mixed"),False)[0]),depth=pin(depth)),
        actualRuntime=False),sort_keys=True,indent=2))
if __name__=="__main__":main()
