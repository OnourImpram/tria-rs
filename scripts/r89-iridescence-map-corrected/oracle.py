#!/usr/bin/env python3
"""Pure independent test oracle and exact complete attachment inventory. No renderer invocation."""
import argparse, hashlib, json, math, struct
from pathlib import Path

CASES = ["both","intensity-only","thickness-only","shared-source","shared-views","decoys","neutral","zero-intensity","red-zero","zero-thickness","negative-zero-thickness","positive-tiny","range-equal","endpoints","upper-ior","lower-ior","complementary","retained-complement","source-view","flip","quarter-turn","wrap","negative-tiny","perspective","perspective-complement","shared-ordinal","partial","hidden","back","budget","physical","base-ggx","sun-directionals","no-light","unbound-coat"]
DENIALS = ["invalid-over-budget","invalid-ordinal","invalid-duplicate","invalid-missing-maps","invalid-valid-first-invalid-later","invalid-valid-first-second-source","invalid-hidden-source","invalid-zero-strength-source","invalid-zero-thickness-source","invalid-invalid-later-nonuniform","invalid-hidden-range","invalid-scalar-too-large","invalid-scalar-too-large-with-map","invalid-ior-too-large","invalid-hidden-ior-too-large","invalid-range-negative-minimum","invalid-range-negative-maximum","invalid-range-reversed","invalid-range-nan-minimum","invalid-range-nan-maximum","invalid-range-inf-minimum","invalid-range-inf-maximum","invalid-range-above-limit","invalid-intensity-srgb","invalid-intensity-filter","invalid-intensity-mips","invalid-intensity-cpu-mip","invalid-intensity-cpu-nearest-mip","invalid-intensity-compressed","invalid-intensity-missing-complement","invalid-intensity-nan-transform","invalid-intensity-inf-offset","invalid-intensity-scale-bound","invalid-intensity-offset-bound","invalid-intensity-selected-complement-domain","invalid-intensity-selected-primary-domain","invalid-thickness-srgb","invalid-thickness-filter","invalid-thickness-mips","invalid-thickness-cpu-mip","invalid-thickness-cpu-nearest-mip","invalid-thickness-compressed","invalid-thickness-missing-complement","invalid-thickness-nan-transform","invalid-thickness-inf-offset","invalid-thickness-scale-bound","invalid-thickness-offset-bound","invalid-thickness-selected-complement-domain","invalid-thickness-selected-primary-domain","invalid-double-sided","invalid-legacy-unlit","invalid-authored-unlit","invalid-normal","invalid-depth","invalid-matcap","invalid-toon","invalid-blend","invalid-mask","invalid-alpha","invalid-transmission","invalid-anisotropy","invalid-sheen","invalid-clearcoat","invalid-emissive","invalid-custom","invalid-custom-legacy-unlit","invalid-base-texture","invalid-normal-texture","invalid-mr-texture","invalid-ao-texture","invalid-emissive-texture","invalid-matcap-texture","invalid-selected","invalid-caster","invalid-lines","invalid-points","invalid-morph","invalid-skin","invalid-reflected","invalid-normal-mismatch","invalid-hidden-unsupported","invalid-combined-camera","invalid-jitter","invalid-tone-map","invalid-exposure","invalid-bloom","invalid-ambient","invalid-hemisphere","invalid-environment-sh","invalid-five-directional","invalid-radiance-overflow","invalid-sun-overflow","invalid-camera","invalid-strength-nan","invalid-strength-negative","invalid-strength-over","invalid-ior-nan","invalid-ior-below","invalid-thickness-nan","invalid-thickness-negative","invalid-thickness-inf"]
UNCHANGED = {"neutral","zero-intensity","hidden","no-light"}
PERSPECTIVE = {"perspective","perspective-complement"}
BAKED = set(CASES) - PERSPECTIVE
SENTINEL_RGBA = bytes([37,19,71,43])*4096
SENTINEL_DEPTH = struct.pack("<I",0x7fc02345)*4096
R = [(0,144,11,255),(85,255,92,0),(170,80,231,37),(255,0,203,11),(170,144,7,190),(85,80,119,83)]
G = [(19,255,111,0),(237,0,77,255),(51,80,29,17),(250,144,195,37),(80,144,14,201),(192,255,121,127)]
H=lambda b:hashlib.sha256(b).hexdigest()
def f32(x):
    return struct.unpack("<f",struct.pack("<f",x))[0]
def code(v):
    p=12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
    p=min(1,max(0,p))*255
    return math.floor(p+.5),abs(p-math.floor(p)-.5)
def texel(c,slot,i):
    if c in PERSPECTIVE:
        return ([(255,144,11,0),(255,80,222,255)] if slot==0 else [(19,0,91,255),(237,255,12,0)])[i]
    if c in {"neutral","negative-zero-thickness"}:
        return (255,17,83,0) if slot==0 else (17,255,103,0)
    a=list((R if slot==0 else G)[i])
    if c=="decoys":
        for ch in ((1,2,3) if slot==0 else (0,2,3)): a[ch]=255-a[ch]
    if c=="red-zero" and slot==0:a[0]=0
    return a
def idx(q,n,mode):
    if mode=="repeat":q=q%1
    elif mode=="mirror":q=1-abs(1-q%2)
    else:q=max(0,min(1,q))
    return min(n-1,math.floor(q*n))
def sample(c,thickness,panel,x,y):
    if c in PERSPECTIVE:
        q=(x-24)/16;u=3*q/(5-2*q);v=(y-24)/16
        w,h=2,1
    else:
        u=(x-8-24*panel)/24;v=(y-20)/24
        w,h=(3,2) if not thickness or c in {"shared-source","shared-views"} else (2,3)
    if c=="negative-tiny":u,v=-2**-30,.25
    if thickness and c in {"complementary","retained-complement"}:u=1-u
    if c=="flip" and not thickness:u=1-u
    if c=="quarter-turn" and thickness:u,v=1-v,u
    if c=="wrap":
        if thickness:u+=1;v+=.5
        else:u+=.5
    modes=("clamp","clamp")
    if c in {"wrap","negative-tiny"}:
        modes=("mirror","repeat" if c=="wrap" else "clamp") if thickness else ("repeat","clamp")
    slot=int(thickness and c not in {"shared-source","shared-views"})
    return texel(c,slot,idx(u,w,modes[0])+w*idx(v,h,modes[1]))[int(thickness)]/255
def factors(c,panel,x,y,mapped):
    coat=c=="unbound-coat" and panel==1
    strength=0 if c=="zero-intensity" or coat else .75
    t=-0. if c=="negative-zero-thickness" else 400.
    if not mapped or c=="hidden" or (panel==1 and c in {"partial","shared-ordinal","unbound-coat"}):
        return strength,t
    if c not in {"thickness-only",*PERSPECTIVE}:
        strength*=sample(c,False,panel,x,y)
    if c not in {"intensity-only","negative-zero-thickness"}:
        lo,hi={"zero-thickness":(0,0),"positive-tiny":(2**-20,2**-20),"range-equal":(200,200),
               "endpoints":(0,2000),"upper-ior":(2000,2000),"lower-ior":(2000,2000)}.get(c,(100,400))
        t=lo+(hi-lo)*sample(c,True,panel,x,y)
    return (strength if t!=0 else 0),t
def pixel(c,x,y,mapped):
    panel=int(x>=32)
    inside=24<=x<40 and 24<=y<40 if c in PERSPECTIVE else 8<=x<56 and 20<=y<44 and (c!="back" or panel!=0)
    if not inside:return bytes(4),1.,.5
    strength,t=factors(c,panel,x+.5,y+.5,mapped)
    if c=="no-light":return bytes([0,0,0,255]),.5,.5
    if c=="unbound-coat" and panel==1:
        k,m=code(.04/16);return bytes([k,k,k,255]),.5,m
    base=(.25,.125,.0625) if c=="base-ggx" else (0.,0.,0.)
    metal=.25 if c=="base-ggx" else 0.
    specular=.5 if c=="base-ggx" else 0.
    nv=1/math.sqrt(1+((x+.5)/32-1)**2+(1-(y+.5)/32)**2) if c in PERSPECTIVE else 1.
    vh=math.sqrt((1+nv)/2)
    d=(1/16)/(math.pi*(1+(1/16-1)*vh**2)**2)
    g=nv/(nv*(1-9/32)+9/32)
    spec=d*g/(4*nv)
    film_ior=4 if c=="upper-ior" else 1 if c=="lower-ior" else f32(1.3)
    film=tuple(.5+.5*math.cos(2*film_ior*t*vh*k) for k in (.0098,.0114,.0135))
    rgb=[];margin=1
    for k in range(3):
        kd=min(.04*(1,.5,2)[k],1)*specular
        f0=kd*(1-metal)+base[k]*metal
        f90=1-(1-metal)*(1-specular)
        f=f0+(f90-f0)*(1-vh)**5
        fresnel=(1-strength)*f+strength*film[k]
        diff=(1-fresnel)*(1-metal)*base[k]/math.pi
        light=math.pi/16*(225/256 if c in PERSPECTIVE else (1,.75,.5)[k] if c=="sun-directionals" else 1)
        byte,m=code((diff+spec*fresnel)*light)
        rgb.append(byte);margin=min(margin,m)
    depth=.5+.4*(x+.5-24)/16 if c in PERSPECTIVE else .5
    return bytes(rgb+[255]),depth,margin

def expected(c,mapped):
    pixels=bytearray();depth=[];margin=1.
    for y in range(64):
        for x in range(64):
            p,z,m=pixel(c,x,y,mapped);pixels.extend(p);depth.append(z);margin=min(margin,m)
    return bytes(pixels),depth,margin

def self_test():
    assert len(CASES)==len(set(CASES))==35 and len(BAKED)==33 and len(DENIALS)==len(set(DENIALS))==101
    rows={}
    for c in CASES:
        old,depth,old_m=expected(c,False);new,nd,new_m=expected(c,True)
        assert depth==nd and (old==new)==(c in UNCHANGED)
        rows[c]={"ordinary":H(old),"mapped":H(new),"depth_analytic":H(b"".join(struct.pack("<f",v) for v in depth)),"color_margin":min(old_m,new_m)}
    assert rows["both"]["mapped"]==rows["decoys"]["mapped"]==rows["source-view"]["mapped"]==rows["budget"]["mapped"]
    assert rows["shared-source"]["mapped"]==rows["shared-views"]["mapped"]
    assert rows["complementary"]["mapped"]==rows["retained-complement"]["mapped"]
    assert pixel("negative-zero-thickness",12,24,False)[0]==bytes([120,120,120,255])
    assert pixel("negative-zero-thickness",12,24,True)[0]==bytes([0,0,0,255])
    assert pixel("both",12,24,False)[0]==bytes([45,113,90,255])
    assert min(r["color_margin"] for r in rows.values())>0.001
    return rows

def want_depth(raw,z,case):
    a=struct.unpack("<4096f",raw)
    if case in PERSPECTIVE:
        assert all((math.isfinite(p) and abs(p-q)<2e-7) if q!=1 else p==1 for p,q in zip(a,z))
    else:assert raw==b"".join(struct.pack("<f",v) for v in z)

def verify(primary,desired=None):
    """primary/desired each have debug/ and release/ directories; no historical archive invention."""
    legacy_labels=["legacy-"+c for c in CASES]+["legacy-baked-"+c for c in CASES if c in BAKED]+["legacy-invalid-camera"]
    desired_labels=["desired-"+c for c in CASES]+["desired-empty","desired-worker-clamp","desired-alternating"]+DENIALS
    def collect(root,labels):
        raw={}
        for profile in ("debug","release"):
            folder=root/profile
            names={f"{label}-w{w}.{kind}" for label in labels for w in (1,4) for kind in ("rgba","depth")}
            assert {p.name for p in folder.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in folder.iterdir())
            for n in names:
                b=(folder/n).read_bytes();assert len(b)==16384
                raw[profile+"/"+n]=b
        for label in labels:
            for k in ("rgba","depth"):
                q=[raw[f"{pr}/{label}-w{w}.{k}"] for pr in ("debug","release") for w in (1,4)]
                assert all(v==q[0] for v in q)
        return raw
    old=collect(primary,legacy_labels)
    assert len(old)==552
    new=collect(desired,desired_labels) if desired else None
    if new is not None:assert len(new)==1112
    for c in CASES:
        prior,z,_=expected(c,False);want,nz,_=expected(c,True)
        for pr in ("debug","release"):
            for w in (1,4):
                l=f"{pr}/legacy-{c}-w{w}"
                assert old[l+".rgba"]==prior
                want_depth(old[l+".depth"],z,c)
                if c in BAKED:
                    b=f"{pr}/legacy-baked-{c}-w{w}"
                    assert old[b+".rgba"]==want
                    assert old[b+".depth"]==old[l+".depth"]
                if new is not None:
                    n=f"{pr}/desired-{c}-w{w}"
                    assert new[n+".rgba"]==want
                    want_depth(new[n+".depth"],nz,c)
                    assert new[n+".depth"]==old[l+".depth"]
                    if c in BAKED:assert new[n+".rgba"]==old[b+".rgba"] and new[n+".depth"]==old[b+".depth"]
    for pr in ("debug","release"):
        for w in (1,4):
            l=f"{pr}/legacy-invalid-camera-w{w}"
            assert old[l+".rgba"]==SENTINEL_RGBA and old[l+".depth"]==SENTINEL_DEPTH
            if new is not None:
                p=f"{pr}/desired-both-w{w}"
                for k in ("rgba","depth"):
                    assert new[f"{pr}/desired-empty-w{w}.{k}"]==old[f"{pr}/legacy-both-w{w}.{k}"]
                    assert new[f"{pr}/desired-worker-clamp-w{w}.{k}"]==new[p+"."+k]
                    assert new[f"{pr}/desired-alternating-w{w}.{k}"]==new[p+"."+k]
                for label in DENIALS:
                    n=f"{pr}/{label}-w{w}"
                    if label=="invalid-invalid-later-nonuniform":
                        assert new[n+".rgba"]==new[p+".rgba"] and new[n+".depth"]==new[p+".depth"]
                    else:assert new[n+".rgba"]==SENTINEL_RGBA and new[n+".depth"]==SENTINEL_DEPTH
    return {"schema":"tria-r89-iridescence-map-raw-analytic-v1","oldOwn":len(old),
            "desiredOwn":0 if new is None else len(new),"analyticAndCompleteRawExact":True,
            "oldRawSha256":{k:H(v) for k,v in sorted(old.items())},
            "desiredRawSha256":{} if new is None else {k:H(v) for k,v in sorted(new.items())}}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true")
    p.add_argument("--old",type=Path);p.add_argument("--desired",type=Path);a=p.parse_args()
    if a.self_test:print(json.dumps(self_test(),sort_keys=True))
    else:
        assert a.old
        self_test()
        print(json.dumps(verify(a.old,a.desired),sort_keys=True))
