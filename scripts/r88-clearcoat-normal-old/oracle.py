#!/usr/bin/env python3
"""Independent R88 clearcoat normal full-attachment oracle (prospective source, no native run).
Integer/Fraction texture-cell addressing and closed-form scalar coat/luminance.
"""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import struct

CASES=["pattern","alpha-decoy","horizon","lower-z","base-positive","dual-x","dual-y","dual-hand","scale-negative-x","scale-zero","scale-boundary","coat-quarter","zero-coat","complementary","retained-complement","source-view","flip","wrap","negative-tiny","perspective","perspective-complement","shared-ordinal","hidden","back","budget","model-quarter","model-scale","sun-directionals","no-light","physical"]
DENIALS=["invalid-over-budget","invalid-ordinal","invalid-duplicate","invalid-valid-then-ordinal","invalid-second-source","invalid-double-sided","invalid-legacy-unlit","invalid-authored-unlit","invalid-normal-model","invalid-toon-model","invalid-blend","invalid-mask","invalid-alpha","invalid-transmission","invalid-anisotropy","invalid-iridescence","invalid-sheen","invalid-emission","invalid-custom","invalid-base-map","invalid-mr-map","invalid-ao-map","invalid-emission-map","invalid-matcap-map","invalid-base-normal-srgb","invalid-base-normal-filter","invalid-base-normal-mips","invalid-base-normal-secondary","invalid-base-normal-scale","invalid-base-normal-transform","invalid-selected","invalid-caster","invalid-line","invalid-point","invalid-morph","invalid-skin","invalid-reflection","invalid-normal-matrix","invalid-hidden-surface","invalid-missing-tangent","invalid-zero-tangent","invalid-parallel-tangent","invalid-zero-hand","invalid-nonunit-hand","invalid-mixed-hand","invalid-tangent-domain","invalid-cancelling-tangent","invalid-hidden-tangent","invalid-zero-coat-tangent","invalid-srgb-source","invalid-filter","invalid-stored-mips","invalid-active-linear-mip","invalid-active-nearest-mip","invalid-compressed","invalid-zero-coat-source","invalid-zero-scale-source","invalid-hidden-source","invalid-complement-missing","invalid-scale-nan","invalid-scale-inf","invalid-scale-positive-bound","invalid-scale-negative-bound","invalid-map-rotation-nan","invalid-map-offset-inf","invalid-map-scale-bound","invalid-map-offset-bound","invalid-selected-uv-domain","invalid-coat-nan","invalid-coat-negative","invalid-coat-above-unit","invalid-coat-roughness-inf","invalid-tone-map","invalid-exposure","invalid-bloom","invalid-ambient","invalid-hemisphere","invalid-sh","invalid-ibl","invalid-fog","invalid-point-light","invalid-radiance","invalid-many-lights","invalid-overlay","invalid-camera"]
PALETTE=((255,128,255,0),(0,128,255,255),(128,255,255,17),(128,0,255,37),(191,191,255,201),(128,128,255,127))
PI32=struct.unpack("<f",struct.pack("<f",math.pi))[0]
UNCHANGED={"dual-hand","scale-zero","zero-coat","hidden","no-light"}
NO_BAKED={"lower-z","base-positive","dual-x","dual-y","dual-hand","zero-coat","perspective","perspective-complement"}
BAKED=set(CASES)-NO_BAKED
H=lambda b:hashlib.sha256(b).hexdigest()
SENTINEL_RGBA=bytes((19,29,53,83))*4096
SENTINEL_DEPTH=struct.pack("<I",0x7fc02345)*4096
def dot(a,b):
    return math.fsum(x*y for x,y in zip(a,b,strict=True))
def normalize(v):
    n=math.sqrt(dot(v,v))
    assert n>0
    return tuple(x/n for x in v)
def perspect(c):
    return c in ("perspective","perspective-complement")
def sample(c,p,x,y):
    if c.startswith("dual-"):return (128,255,255,37)
    if perspect(c):
        s=(x-24)/16
        # Exact reciprocal-W interpolation, independent of camera/raster code.
        u=3*s/(5-2*s)
        return (255,128,255,0) if u<Q(1,2) else (0,128,255,255)
    u=(x-(8+24*p))/24
    v=(y-20)/24
    if c in ("complementary","retained-complement"):v=1-v
    if c=="flip":u=1-u
    if c=="wrap":
        # Only one added U period and one half V period; mirrored U and repeated V.
        u=2-(u+1)
        v=(v+Q(1,2))%1
    if c=="negative-tiny":u=1-Q(1,2**30);v=Q(1,4)
    i=min(2,max(0,int(u*3)))+3*min(1,max(0,int(v*2)))
    q=list(PALETTE[i])
    if c=="alpha-decoy":q[3]=255-q[3]
    if c=="lower-z":q[2]=0
    return tuple(q)
def world(c,rgba,scale):
    r,g,b,_=rgba
    t=(2*r-255)*scale[0]
    bitangent=(2*g-255)*scale[1]*(-1 if c=="dual-hand" else 1)
    n=2*b-255
    return normalize((-bitangent,t,n) if c=="model-quarter" else (t,bitangent,n))
def shade(c,p,x,y,is_mapped):
    if c=="no-light":return (0.,0.,0.)
    nb=world(c,(255,128,255,17),(1,1)) if c.startswith("dual-") else (0.,0.,1.)
    nc=nb
    if is_mapped and c not in ("hidden","zero-coat") and (c!="shared-ordinal" or p==0):
        scale={"scale-negative-x":(-1,1),"scale-zero":(0,0),"scale-boundary":(8,-8)}.get(c,(1,1))
        nc=world(c,sample(c,p,x,y),scale)
    V=normalize((1-float(x)/32,float(y)/32-1,1.)) if perspect(c) else (0.,0.,1.)
    L=(1.,0.,0.) if c in ("horizon","dual-x") else (0.,1.,0.) if c in ("dual-y","dual-hand","model-quarter") else (0.,0.,1.) if c=="lower-z" else (4/5,0.,3/5)
    half=normalize(tuple(a+b for a,b in zip(V,L,strict=True)))
    clamp=lambda v:min(1.,max(0.,v))
    f=1/25+24/25*(1-clamp(dot(V,half)))**5
    amount=0 if c=="zero-coat" else Q(1,4) if c=="coat-quarter" else 1
    a2=Q(81,256) if c=="coat-quarter" else Q(1,16)
    nh=clamp(dot(nc,half))
    dist=float(a2)/max(math.pi*(1+(float(a2)-1)*nh**2)**2,1e-5)
    coat=float(amount)*dist*f*clamp(dot(nc,L))/4
    base=(Q(1,4),Q(1,8),Q(1,16)) if c.startswith("dual-") or c in ("base-positive","zero-coat") else (0,0,0)
    radiance=(1.,.75,.5) if c=="sun-directionals" else (297/256,)*3 if perspect(c) else (1.,1.,1.)
    return tuple((float(v)/math.pi*(1-f*float(amount))*clamp(dot(nb,L))+coat)*PI32*l for v,l in zip(base,radiance,strict=True))
def srgb(v):
    a=12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
    return 255*min(1.,max(0.,a))
def image(c,mapped):
    rgba=bytearray()
    depth=bytearray()
    minimum=0.5
    visible=0
    for yi in range(64):
        for xi in range(64):
            p=0 if perspect(c) else int(xi>=32)
            inside=(24<=xi<40 and 24<=yi<40) if perspect(c) else (8<=xi<56 and 20<=yi<44 and not(c=="back" and p==0))
            if not inside:
                rgba+=bytes(4);depth+=struct.pack("<f",1.0);continue
            visible+=1
            x,y=Q(2*xi+1,2),Q(2*yi+1,2)
            codes=tuple(srgb(q) for q in shade(c,p,x,y,mapped))
            minimum=min(minimum,*[abs(q-math.floor(q)-.5) for q in codes])
            rgba+=bytes(tuple(math.floor(q+.5) for q in codes)+(255,))
            if perspect(c):
                depth+=struct.pack("<f",float(Q(1,2)+Q(2,5)*(x-24)/16))
            else:
                depth+=struct.pack("<f",0.5)
    assert visible==(256 if perspect(c) else 576 if c=="back" else 1152)
    return bytes(rgba),bytes(depth),minimum,visible
def expected():
    assert len(CASES)==len(set(CASES))==30 and len(BAKED)==22 and len(DENIALS)==len(set(DENIALS))==85
    out={}
    for c in CASES:
        a,ad,am,n=image(c,False);b,bd,bm,_=image(c,True)
        assert ad==bd and (a==b)==(c in UNCHANGED)
        changed=sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))
        out[c]={"legacyRgba":H(a),"desiredRgba":H(b),"orthographicDepth":None if perspect(c) else H(ad),
                "analyticPerspectiveDepth":H(ad) if perspect(c) else None,"depthTolerance":2e-7 if perspect(c) else 0,
                "changedPixels":changed,"visiblePixels":n,"minimumHalfCodeDistance":min(am,bm),"baked":c in BAKED}
    for a,b in (("alpha-decoy","pattern"),("source-view","pattern"),("budget","pattern"),("physical","pattern"),("model-scale","pattern"),("retained-complement","complementary"),("perspective-complement","perspective"),("model-quarter","horizon")):
        assert out[a]["desiredRgba"]==out[b]["desiredRgba"]
    def spot(c,mapped,x,y):return tuple(image(c,mapped)[0][(y*64+x)*4:(y*64+x+1)*4])
    assert spot("horizon",False,12,24)==(0,0,0,255) and spot("horizon",True,12,24)==(97,97,97,255) and spot("horizon",True,20,24)==(0,0,0,255)
    assert spot("base-positive",True,12,24)==(114,88,70,255) and spot("base-positive",True,20,24)==(106,76,53,255)
    assert spot("dual-x",False,12,24)==(146,125,112,255) and spot("dual-x",True,12,24)==(114,82,58,255)
    assert spot("dual-y",False,12,24)==(2,1,1,255) and spot("dual-y",True,12,24)==(97,97,97,255)
    assert min(x["minimumHalfCodeDistance"] for x in out.values())>0.009
    return {"schema":"tria-r88-independent-clearcoat-normal-plan-v1","runtime":"NOT_RUN","cases":out,"denialLabels":DENIALS,
            "oldImagesEachWorker":53,"desiredImagesEachWorker":119,"typedDenialsEachWorker":85,
            "oldRawBothProfiles":424,"desiredRawBothProfiles":952,"completeOwnRaw":1376,
            "sentinel": {"rgba":H(SENTINEL_RGBA),"depth":H(SENTINEL_DEPTH)}}
def roles(phase):
    out={f"legacy-{c}":(c,False) for c in CASES}
    out.update({f"legacy-baked-{c}":(c,True) for c in BAKED})
    out["legacy-invalid-camera"]=("sentinel",False)
    if phase=="corrected":
        out.update({f"desired-{c}":(c,True) for c in CASES})
        out.update({n:("pattern",m) for n,m in (("desired-empty",False),("desired-empty-ordinary-profile",False),("desired-worker-clamp",True),("desired-alternating-prior-anisotropy",True))})
        out.update({n:("sentinel",False) for n in DENIALS})
    return out
def check_profile(raw,phase):
    r=roles(phase);want={f"{n}-w{w}.{e}" for n in r for w in (1,4) for e in ("rgba","depth")}
    got={p.name for p in raw.iterdir()};assert got==want and all(p.is_file() and not p.is_symlink() for p in raw.iterdir())
    pins={}
    def read(n,w,e):
        p=raw/f"{n}-w{w}.{e}";b=p.read_bytes();assert len(b)==16384,p
        pins[p.name]=H(b);return b
    for n,(c,m) in r.items():
        for w in (1,4):
            col,dep=read(n,w,"rgba"),read(n,w,"depth")
            if c=="sentinel":assert col==SENTINEL_RGBA and dep==SENTINEL_DEPTH
            else:
                a,b,_,_=image(c,m);assert a==col,n
                if not perspect(c):assert dep==b,n
                else:
                    for i,(d,) in enumerate(struct.iter_unpack("<f",dep)):
                        x,y=i%64,i//64
                        if 24<=x<40 and 24<=y<40:assert abs(d-float(Q(1,2)+Q(2,5)*Q(2*x+1-48,32)))<2e-7,(n,x,y,d)
                        else:assert dep[4*i:4*i+4]==struct.pack("<f",1.)
            if w==4:
                assert col==(raw/f"{n}-w1.rgba").read_bytes() and dep==(raw/f"{n}-w1.depth").read_bytes(),n
        if phase=="corrected" and n.startswith("desired-") and n.removeprefix("desired-") in CASES:
            for w in (1,4):
                c=n.removeprefix("desired-")
                assert (raw/f"{n}-w{w}.depth").read_bytes()==(raw/f"legacy-{c}-w{w}.depth").read_bytes(),n
                if c in BAKED:assert (raw/f"{n}-w{w}.rgba").read_bytes()==(raw/f"legacy-baked-{c}-w{w}.rgba").read_bytes(),n
    return {"phase":phase,"completeRaw":len(pins),"rawSha256":dict(sorted(pins.items()))}
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--raw",type=Path);p.add_argument("--phase",choices=("old","corrected"));a=p.parse_args()
    if a.self_test:print(json.dumps(expected(),sort_keys=True,indent=2))
    else:
        assert a.raw and a.phase
        print(json.dumps(check_profile(a.raw,a.phase),sort_keys=True,indent=2))
if __name__=="__main__":main()
