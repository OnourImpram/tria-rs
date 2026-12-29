#!/usr/bin/env python3
"""Pure independent R90 Beer-Lambert attachment oracle; no renderer or provider."""
import argparse, hashlib, json, math, struct
from pathlib import Path

WHITE=(1.,1.,1.);BLACK=(0.,0.,0.);MEDIA=(.25,.5,1.)
MIN=struct.unpack("<f",b"\x01\x00\x00\x00")[0]
MAX=struct.unpack("<f",b"\xff\xff\x7f\x7f")[0]
def case(name,**kw):
    d=dict(name=name,length=1.,color=MEDIA,distance=1.,source=WHITE,tint=WHITE,transmission=1.,ior=1.,specular=0.,ambient=BLACK,emission=BLACK,perspective=False,baked=True)
    d.update(kw);return d
CHARTS=[
    case("unit"),case("half",length=.5),case("double",length=2.),case("quadruple",length=4.),
    case("ratio-half",length=.5,distance=.5),case("ratio-double",length=2.,distance=2.),
    case("zero-path-black",length=0.,color=BLACK),case("negative-zero-path",length=-0.,color=BLACK),
    case("infinite-distance-black",distance=math.inf,color=BLACK),case("white-medium",color=WHITE,length=MAX,distance=MIN),
    case("black-medium",color=BLACK),case("zero-channel",color=(0.,.5,1.)),
    case("subnormal-distance",distance=MIN),case("extreme-ratio",length=MAX,distance=MIN),
    case("subnormal-ratio",length=MIN,distance=MAX,color=(0.,.5,1.)),
    case("negative-zero-channel",color=(-0.,.5,1.)),
    case("partial-tint",source=(.5,.75,1.),tint=(1.,.5,.25),transmission=.5),
    case("partial-ambient",source=(.5,.75,1.),tint=(1.,.5,.25),transmission=.5,ambient=(.125,)*3,baked=False),
    case("fresnel",ior=1.5,specular=1.),
    case("emission",color=BLACK,emission=(.125,.0625,0.)),
    case("perspective",perspective=True),case("physical"),case("scaled-model"),
]
STRIPES=[
    ("ortho",(255,0,0,255),1.,1.),("ortho-swap",(0,0,255,255),1.,1.),
    ("perspective",(255,0,0,255),1.,1.),("perspective-swap",(0,0,255,255),1.,1.),
    ("blocked",(0,0,255,255),1.,1.),("offscreen",(0,0,255,255),MAX,MAX),
    ("foreground",(0,255,0,255),1.,1.),("zero-path",(0,0,255,255),0.,1.),
    ("straight-ior1",(0,0,255,255),1.,1.),
]
FALLBACKS=["no-target","hidden-target","camera","jitter","reinhard","fxaa","clear","selected","rough","metal","double","blend","mask","legacy-ior","two","unsorted","mixed"]
INVALID=[
    "color-negative","color-over-one","color-nan","color-positive-infinite","color-negative-infinite",
    "color-green-negative","color-blue-over","color-green-nan","color-blue-infinite","distance-zero",
    "distance-negative-zero","distance-negative","distance-nan","distance-negative-infinite",
    "length-negative","length-nan","length-positive-infinite","length-negative-infinite",
    "zero-length-invalid-color","infinite-distance-invalid-color","white-color-invalid-distance",
    "zero-length-invalid-distance","absent-target-color","hidden-target-distance","unsupported-material-length",
    "camera","camera-precedence",
]
REUSE=[case("red",source=(1.,0.,0.)),case("blue",source=(0.,0.,1.),color=(.25,.5,.125)),case("red-again",source=(1.,0.,0.))]
SENTINEL_RGBA=bytes((37,19,71,43))*4096
SENTINEL_DEPTH=struct.pack("<I",0x7fc02345)*4096
H=lambda b:hashlib.sha256(b).hexdigest()

def attenuation(c,d,l):
    if l==0 or d==math.inf: return (1.,)*3
    # f32 inputs exact as f64; normalized exponent cannot overflow binary64.
    ratio=l/d
    return tuple(0. if k==0 else k**ratio for k in c)

def code(c):
    t=12.92*c if c<=.0031308 else 1.055*c**(1/2.4)-.055
    t=max(0,min(1,t))*255
    return math.floor(t+.5),abs(t-math.floor(t)-.5)
def encode(c):
    p=[code(x) for x in c]
    return bytes([*(v for v,_ in p),255]),min(m for _,m in p)

def colors(c,mode):
    a=attenuation(c["color"],c["distance"],c["length"]) if mode else WHITE
    f=((c["ior"]-1)/(c["ior"]+1))**2*c["specular"]
    t=c["transmission"]
    p=tuple(c["emission"][k]+c["ambient"][k]*c["tint"][k]*(1-t)+c["source"][k]*c["tint"][k]*t*(1-f)*a[k] for k in range(3))
    return encode(c["source"]),encode(p)
def chart_image(c,mode):
    (outer,om),(inner,im)=colors(c,mode)
    image=b"".join((inner if 16<=x<48 and 16<=y<48 else outer) for y in range(64) for x in range(64))
    return image,min(om,im)
def want_depth(b,c):
    if c["perspective"]:
        assert len(b)==16384 and all(abs(v-.75)<2e-7 for v in struct.unpack("<4096f",b))
    else:assert b==struct.pack("<f",.5)*4096

def self_test():
    rows={}
    for c in CHARTS:
        old,m=chart_image(c,False);new,n=chart_image(c,True)
        rows[c["name"]]={"legacy":H(old),"desired":H(new),"changed":old!=new,"baked":c["baked"],"margin":min(m,n),"old_center":list(colors(c,False)[1][0]),"new_center":list(colors(c,True)[1][0])}
    assert len(rows)==23 and sum(v["changed"]for v in rows.values())==19 and sum(v["baked"]for v in rows.values())==22
    assert {n for n in rows if not rows[n]["changed"]}=={"zero-path-black","negative-zero-path","infinite-distance-black","white-medium"}
    assert [rows[n]["new_center"]for n in ("unit","half","double","quadruple")]==[[137,188,255,255],[188,219,255,255],[71,137,255,255],[13,71,255,255]]
    assert rows["partial-tint"]["new_center"]==[71,86,99,255]
    assert rows["fresnel"]["new_center"]==[134,184,250,255]
    assert rows["unit"]["desired"]==rows["ratio-half"]["desired"]==rows["ratio-double"]["desired"]==rows["scaled-model"]["desired"]==rows["physical"]["desired"]
    assert rows["subnormal-ratio"]["new_center"]==[0,255,255,255]
    assert min(v["margin"] for v in rows.values())>.001
    eta=2/3;term=eta*.8-math.sqrt(1-eta*eta*(1-.8**2));x=.6*term;z=.8*term-eta
    assert math.floor((1+x)*32.5)==25 and math.floor((1+x/(4-z))*32.5)==30
    return rows

def labels(mapped):
    role="desired" if mapped else "legacy"
    names=[f"{role}-{c['name']}"for c in CHARTS]
    names += [f"{role}-reflection-{k}"for k in ("direct","ibl")]
    names += [f"{role}-stripe-{c[0]}"for c in STRIPES]
    names += [f"{role}-fallback-{k}"for k in FALLBACKS]
    names += [f"{role}-reuse-{k}"for k in ("red","blue","red-again","ordinary")]
    if mapped:
        names += ["desired-worker-clamp-low","desired-worker-clamp-high"]+[f"desired-invalid-{k}"for k in INVALID]
    else:
        names += [f"legacy-baked-{c['name']}"for c in CHARTS if c["baked"]]
        names += [f"legacy-reflection-reference-{k}"for k in ("direct","ibl")]
        names += [f"legacy-stripe-{k}-{c[0]}"for c in STRIPES for k in ("background","mask")]
        names += ["legacy-invalid-camera"]
    assert len(names)==len(set(names))==(84 if mapped else 98)
    return names

def collect(root,mapped):
    want=labels(mapped);raw={}
    for profile in ("debug","release"):
        f=root/profile
        names={f"{n}-w{w}.{k}" for n in want for w in (1,4) for k in ("rgba","depth")}
        assert {p.name for p in f.iterdir()}==names and all(p.is_file()and not p.is_symlink()for p in f.iterdir())
        for n in names:
            b=(f/n).read_bytes();assert len(b)==(16900 if "-stripe-" in n else 16384),(n,len(b))
            raw[profile+"/"+n]=b
    for n in want:
        for k in ("rgba","depth"):
            v=[raw[f"{p}/{n}-w{w}.{k}"]for p in ("debug","release")for w in (1,4)]
            assert all(x==v[0]for x in v),n
    assert len(raw)==(672 if mapped else 784)
    return raw

def verify(primary,desired=None):
    model=self_test()
    old=collect(primary,False)
    new=collect(desired,True)if desired else None
    for p in ("debug","release"):
        for w in (1,4):
            def get(ds,n,k):return ds[f"{p}/{n}-w{w}.{k}"]
            for c in CHARTS:
                n=c["name"]
                prior,_=chart_image(c,False);mapped,_=chart_image(c,True)
                d=get(old,"legacy-"+n,"depth")
                assert get(old,"legacy-"+n,"rgba")==prior,n
                want_depth(d,c)
                if c["baked"]:
                    assert get(old,"legacy-baked-"+n,"rgba")==mapped and get(old,"legacy-baked-"+n,"depth")==d,n
                if new:
                    assert get(new,"desired-"+n,"rgba")==mapped and get(new,"desired-"+n,"depth")==d,n
                    assert (get(new,"desired-"+n,"rgba")!=prior)==model[n]["changed"]
            for n in ("direct","ibl"):
                a=get(old,"legacy-reflection-"+n,"rgba")
                assert a==get(old,"legacy-reflection-reference-"+n,"rgba")
                off=(32*64+32)*4
                assert a[off:off+4]!=bytes((0,0,0,255))
                if new:
                    assert get(new,"desired-reflection-"+n,"rgba")==a and get(new,"desired-reflection-"+n,"depth")==get(old,"legacy-reflection-"+n,"depth")
            for name,center,length,distance in STRIPES:
                rgba=get(old,"legacy-stripe-"+name,"rgba")
                bg=get(old,"legacy-stripe-background-"+name,"rgba")
                mask=get(old,"legacy-stripe-mask-"+name,"rgba")
                d=get(old,"legacy-stripe-"+name,"depth")
                assert get(old,"legacy-stripe-background-"+name,"depth")==d
                assert rgba[(32*65+32)*4:(32*65+33)*4]==bytes(center)
                assert (mask[(32*65+32)*4:(32*65+33)*4]==bytes((255,0,255,255)))==(name!="foreground")
                a=attenuation((.25,.5,.125),distance,length);wanted=bytearray();count=0
                for q in range(0,len(rgba),4):
                    pix=rgba[q:q+4]
                    if mask[q:q+4]==bytes((255,0,255,255)):
                        count+=1;assert pix in (bytes((255,0,0,255)),bytes((0,0,255,255)),bytes((0,255,0,255)))
                        wanted+=encode(tuple(pix[k]/255*a[k]for k in range(3)))[0]
                    else:
                        assert pix==bg[q:q+4];wanted+=pix
                assert 0<count<4225
                if new:
                    assert get(new,"desired-stripe-"+name,"rgba")==wanted and get(new,"desired-stripe-"+name,"depth")==d,name
            if new:
                for n in FALLBACKS:
                    for k in ("rgba","depth"):
                        assert get(new,"desired-fallback-"+n,k)==get(old,"legacy-fallback-"+n,k),n
            for c in REUSE:
                n=c["name"];prior,_=chart_image(c,False);mapped,_=chart_image(c,True)
                assert get(old,"legacy-reuse-"+n,"rgba")==prior
                d=get(old,"legacy-reuse-"+n,"depth");want_depth(d,c)
                if new:assert get(new,"desired-reuse-"+n,"rgba")==mapped and get(new,"desired-reuse-"+n,"depth")==d
            assert get(old,"legacy-invalid-camera","rgba")==SENTINEL_RGBA and get(old,"legacy-invalid-camera","depth")==SENTINEL_DEPTH
            if new:
                for k in ("rgba","depth"):
                    assert get(new,"desired-reuse-ordinary",k)==get(old,"legacy-reuse-ordinary",k)
                    for n in ("worker-clamp-low","worker-clamp-high"):
                        assert get(new,"desired-"+n,k)==get(new,"desired-unit",k)
                for n in INVALID:
                    assert get(new,"desired-invalid-"+n,"rgba")==SENTINEL_RGBA and get(new,"desired-invalid-"+n,"depth")==SENTINEL_DEPTH,n
    return {"schema":"tria-r90-screen-absorption-raw-v1","oldRaw":len(old),"newRaw":0 if new is None else len(new),"allRaw":len(old)+(len(new)if new else 0),"analyticModel":model,"allActualProfilesWorkersExact":True,"oldRawSha256":{k:H(v)for k,v in sorted(old.items())},"desiredRawSha256":{} if new is None else {k:H(v)for k,v in sorted(new.items())}}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--primary",type=Path);p.add_argument("--desired",type=Path);a=p.parse_args()
    if a.self_test: print(json.dumps(self_test(),sort_keys=True))
    else:
        assert a.primary
        print(json.dumps(verify(a.primary,a.desired),sort_keys=True))
