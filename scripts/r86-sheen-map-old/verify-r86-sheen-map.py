#!/usr/bin/env python3
"""Independent analytic full RGBA/depth and exact actual old/corrected proof gate."""
import argparse, hashlib, json, math, re, struct
from functools import lru_cache
from pathlib import Path
# Literal fixture definition, independent Python implementation; no renderer imports.
CASES=(
 "both","color-linear","color-srgb","roughness-only","same-source-linear","cloned-color-view",
 "rgb-decoy-roughness","alpha-decoy-color","zero-authored-tint","black-map","neutral-white",
 "zero-authored-roughness","zero-map-alpha","floor-near","roughness-upper","complementary",
 "retained-source-uv0","source-view","transform-flip","rotation-quarter","wrap","negative-tiny",
 "perspective","perspective-complement","shared-ordinal","partial-binding","hidden-first","backface",
 "budget-256","standard","physical","legacy-ior-zero","base-ggx","sun-and-directionals",
 "no-positive-light","mixed-unbound-coat",
)
UNCHANGED={"zero-authored-tint","neutral-white","zero-authored-roughness","floor-near","hidden-first","no-positive-light"}
PERSPECTIVE={"perspective","perspective-complement"}
ROUGH_ONLY={"roughness-only","zero-authored-roughness","zero-map-alpha","floor-near","roughness-upper"}
COLOR_ONLY={"color-linear","color-srgb","black-map"}
ROUGH=[(17,222,91,64),(201,4,55,192),(38,13,247,255),(80,190,8,128),(237,111,19,0),(5,65,215,32)]
COLOR=[(255,0,128,0),(128,255,0,203),(64,192,255,71),(201,51,128,255),(0,128,192,31),(192,64,255,0)]
PROFILES=("debug","release")
WORKERS=(1,4)
SENTINEL=bytes((13,31,55,79))
PRIOR_ORACLE_BYTES=422656
PRIOR_ORACLE_SHA="908ef2f441b55410dd55b1b575bd96aacdb6a5f53430102b1680b952a65c46ed"
PRIOR_ORIGINAL_SHA="5f564a45a904c5a96a0b760da895e4dfb8534176967b6e93768f6d56271767e8"
PRIOR_RECEIPT_SHA="d82f3a4a4a0a6b67ac79e1e075def939f4269cb8baebf5320402e368a4a92afb"
DENIALS = ('invalid-over-budget', 'invalid-ordinal-out-of-range', 'invalid-duplicate-ordinal', 'invalid-empty-map-binding', 'invalid-valid-first-invalid-later', 'invalid-both-slots-second-invalid', 'invalid-double-sided', 'invalid-legacy-unlit-flag', 'invalid-authored-unlit', 'invalid-normal-model', 'invalid-depth-model', 'invalid-matcap-model', 'invalid-toon-model', 'invalid-blend', 'invalid-mask', 'invalid-coverage-alpha', 'invalid-transmission', 'invalid-anisotropy', 'invalid-iridescence', 'invalid-clearcoat', 'invalid-emission', 'invalid-authored-custom', 'invalid-ordinary-base-map', 'invalid-ordinary-normal-map', 'invalid-ordinary-MR-map', 'invalid-ordinary-AO-map', 'invalid-ordinary-emission-map', 'invalid-ordinary-matcap-map', 'invalid-selected', 'invalid-caster', 'invalid-line', 'invalid-point', 'invalid-morph', 'invalid-skin', 'invalid-reflected-model', 'invalid-normal-matrix-mismatch', 'invalid-hidden-unsupported-surface', 'invalid-roughness-srgb', 'invalid-roughness-filter', 'invalid-roughness-mips', 'invalid-roughness-cpu-mip', 'invalid-roughness-cpu-nearest-mip', 'invalid-roughness-compressed', 'invalid-color-filter', 'invalid-color-mips', 'invalid-color-cpu-mip', 'invalid-color-cpu-nearest-mip', 'invalid-color-compressed', 'invalid-zero-authored-tint-invalid-source', 'invalid-zero-authored-roughness-invalid-source', 'invalid-hidden-invalid-source', 'invalid-roughness-complement-missing', 'invalid-color-complement-missing', 'invalid-roughness-transform-nan', 'invalid-color-transform-inf', 'invalid-roughness-scale-bound', 'invalid-color-offset-bound', 'invalid-roughness-selected-uv-domain', 'invalid-color-selected-uv-domain', 'invalid-primary-vs-comp-invalid-domain', 'invalid-sheen-tint-nan', 'invalid-sheen-tint-negative', 'invalid-sheen-tint-above-unit', 'invalid-sheen-roughness-nan', 'invalid-sheen-roughness-negative', 'invalid-sheen-roughness-above-unit', 'invalid-combined-camera', 'invalid-jitter', 'invalid-tone-map', 'invalid-exposure', 'invalid-bloom', 'invalid-ambient', 'invalid-hemisphere', 'invalid-environment-SH', 'invalid-IBL', 'invalid-outline', 'invalid-overlay', 'invalid-particles', 'invalid-splats', 'invalid-fog', 'invalid-point-light', 'invalid-spot-light', 'invalid-area-light', 'invalid-CSM', 'invalid-shadow-casters', 'invalid-light-budget', 'invalid-radiance-bound', 'invalid-radiance-overflow', 'invalid-camera')

def need(ok,msg):
    if not ok:raise AssertionError(msg)

def sha(data):return hashlib.sha256(data).hexdigest()

def decode(u,srgb):
    v=u/255
    return (v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) if srgb else v

def code(v):
    v=min(max(v,0),1)
    return 255*(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055)

def nearest(q,n,mode):
    if mode=="repeat":q-=math.floor(q)
    elif mode=="mirror":
        q-=2*math.floor(q/2)
        if q>1:q=2-q
    else:q=min(max(q,0),1)
    return min(n-1,math.floor(q*n))

def lookup(case,color,panel,x,y):
    if case in PERSPECTIVE:
        s=(x-16)/32
        u,v=3*s/(5-2*s),(y-16)/32
    else:u,v=(x-8-24*panel)/24,(y-20)/24
    if case=="negative-tiny":u,v=-1/1073741824,.25
    if color and case in {"complementary","retained-source-uv0"}:v=1-v
    if case=="transform-flip" and not color:u=1-u
    if case=="rotation-quarter" and color:u,v=1-v,u
    if case=="wrap":
        u,v=(u+1,v+.5) if color else (u+.5,v)
    w,h=(2,1) if case in PERSPECTIVE else ((3,2) if not color or case in {"same-source-linear","cloned-color-view"} else (2,3))
    au,av="clamp","clamp"
    if case in {"wrap","negative-tiny"} and not color:au="repeat"
    if case=="wrap" and color:au,av="mirror","repeat"
    elif case=="negative-tiny" and color:au="mirror"
    i=nearest(u,w,au)+w*nearest(v,h,av)
    slot=int(color and case not in {"same-source-linear","cloned-color-view"})
    if case in PERSPECTIVE:
        if slot==0:return [(17,222,91,255),(201,4,55,224)][i]
        return ([(36,30,62,0),(219,95,227,197)] if case=="perspective-complement" else [(204,31,78,0),(43,195,156,197)])[i]
    out=list(COLOR[i] if slot else ROUGH[i])
    if case=="rgb-decoy-roughness" and slot==0:out[:3]=[255,0,17]
    if case=="alpha-decoy-color" and slot==1:out[3]=255-out[3]
    if case=="black-map" and slot==1:out[:3]=[0]*3
    if case=="zero-map-alpha" and slot==0:out[3]=0
    if case=="neutral-white":out=[255,255,255,0] if slot else [5,61,201,255]
    return out

def sample(case,mapped,x,y):
    panel=int(x>=32)
    inside=(16<=x<48 and 16<=y<48) if case in PERSPECTIVE else (8<=x<56 and 20<=y<44 and not(case=="backface" and panel==0))
    if not inside:return (0,0,0,0),1.
    depth=.5+.4*(x-16)/32 if case in PERSPECTIVE else .5
    if case=="mixed-unbound-coat" and panel==1:
        v=code(.04)
        return (v,v,v,255),depth
    if case=="no-positive-light":return (0,0,0,255),depth
    tint=[0.,0.,0.] if case=="zero-authored-tint" else ([.5,.75,.25] if case in {"standard","physical"} else [1.,1.,1.])
    rough={"zero-authored-roughness":0.,"floor-near":.03125,"roughness-upper":1.}.get(case,.5)
    bound=mapped and case!="hidden-first" and not(case in {"partial-binding","shared-ordinal","mixed-unbound-coat"} and panel==1)
    if bound:
        if case not in COLOR_ONLY:rough*=lookup(case,False,panel,x,y)[3]/255
        if case not in ROUGH_ONLY:
            srgb=case not in {"color-linear","same-source-linear","perspective"}
            tint=[v*decode(b,srgb) for v,b in zip(tint,lookup(case,True,panel,x,y)[:3])]
    inv=1/max(.04,min(1,rough))
    nh=.8
    if case in PERSPECTIVE:
        sx=x/32-1;sy=1-y/32
        vz=1/math.sqrt(1+sx*sx+sy*sy);vx=-sx*vz;vy=-sy*vz
        nh=(.6*vx+.8*(vz+1))/math.sqrt(vx*vx+vy*vy+(vz+1)**2)
    sheen=.1*(2+inv)*max(1-nh*nh,1e-4)**(.5*inv)
    linear=[v*sheen for v in tint]
    if case=="base-ggx":
        g=.8/(.8*(1-9/32)+9/32)
        d=(1/16)/(math.pi*(.64*(1/16-1)+1)**2)
        for k,(base,spec) in enumerate(zip((.03125,.0625,.125),(1.,.5,.25))):
            f=.04*spec*.5*.75+base*.25
            linear[k]+=((1-f)*.75*base/math.pi+d*g*g*f/(4*.64))*math.pi*.8
    if case=="sun-and-directionals":linear=[v*k for v,k in zip(linear,(1.,.75,.5))]
    return tuple(code(x) for x in linear)+(255,),depth

@lru_cache(maxsize=None)
def oracle(label):
    if label.startswith("invalid-") or label=="legacy-invalid-camera":
        return SENTINEL*4096,struct.pack("<I",0x7fc02345)*4096,False,.5
    if label=="desired-empty":case,mapped="both",False
    elif label in ("desired-worker-clamp","desired-alternating"):case,mapped="both",True
    elif label.startswith("legacy-baked-"):case,mapped=label[13:],True
    elif label.startswith("legacy-"):case,mapped=label[7:],False
    elif label.startswith("desired-"):case,mapped=label[8:],True
    else:raise AssertionError(label)
    need(case in CASES,label)
    rgba=bytearray();depth=bytearray();margin=.5
    for y in range(64):
        for x in range(64):
            c,z=sample(case,mapped,x+.5,y+.5)
            rgba.extend(math.floor(v+.5) for v in c)
            depth.extend(struct.pack("<f",z))
            margin=min(margin,*(abs(v-math.floor(v)-.5) for v in c[:3]))
    return bytes(rgba),bytes(depth),case in PERSPECTIVE,margin

def check(label,kind,data):
    c,z,p,_=oracle(label)
    need(len(data)==16384,label+" complete "+kind)
    if kind=="rgba":need(data==c,label+" exact analytical color")
    elif p:
        for x,y in zip(struct.iter_unpack("<f",data),struct.iter_unpack("<f",z)):
            need(math.isfinite(x[0]) and abs(x[0]-y[0])<2e-7,label+" independent projective depth")
    else:need(data==z,label+" exact represented depth")

def labels(phase):
    old=[]
    for case in CASES:
        old.append("legacy-"+case)
        if case not in PERSPECTIVE:old.append("legacy-baked-"+case)
    old.append("legacy-invalid-camera")
    new=["desired-"+c for c in CASES]+["desired-empty","desired-worker-clamp","desired-alternating"]+list(DENIALS)
    return old,new if phase=="corrected" else []

def pure():
    old,new=labels("corrected")
    need(len(CASES)==len(set(CASES))==36 and len(DENIALS)==len(set(DENIALS))==89 and len(old)==71 and len(new)==128,"frozen inventory")
    margin=.5;changed={}
    for case in CASES:
        a,z,_,m=oracle("legacy-"+case);b,d,_,n=oracle("desired-"+case)
        need(z==d,"geometry depth literal "+case)
        count=sum(a[i:i+4]!=b[i:i+4] for i in range(0,16384,4))
        need((count==0)==(case in UNCHANGED),"intended difference "+case)
        changed[case]=count;margin=min(margin,m,n)
    for case in ("source-view","rgb-decoy-roughness","alpha-decoy-color","budget-256"):
        need(oracle("desired-"+case)[:2]==oracle("desired-both")[:2],"independent decoy "+case)
    need(oracle("desired-complementary")[:2]==oracle("desired-retained-source-uv0")[:2],"retained exact chart")
    need(oracle("legacy-both")[0][4*(24*64+12):4*(24*64+12)+4]==bytes((106,106,106,255)),"scalar literal")
    # Complete negative controls: wrong RGBA length, modified channel, modified alpha,
    # modified nonprojective depth, modified typed sentinel and excessive projective depth.
    negatives=[]
    def expect_reject(label,kind,value):
        try:check(label,kind,value)
        except AssertionError:negatives.append(label+"/"+kind)
        else:raise AssertionError("negative oracle accepted")
    c,z,_,_=oracle("desired-both")
    expect_reject("desired-both","rgba",c[:-1])
    expect_reject("desired-both","rgba",bytes((1,))+c[1:])
    expect_reject("desired-both","rgba",c[:3]+bytes((255,))+c[4:])
    expect_reject("desired-both","depth",struct.pack("<f",.5)+z[4:])
    e,ez,_,_=oracle(DENIALS[0]);expect_reject(DENIALS[0],"depth",struct.pack("<I",0x7fc00000)+ez[4:])
    _,pz,_,_=oracle("desired-perspective");expect_reject("desired-perspective","depth",struct.pack("<f",.5)+pz[4:])
    need(len(negatives)==6 and margin>0,"pure oracle robust distinct values")
    return {"prospectiveOnly":True,"charts":36,"baked":34,"denialsPerWorker":89,"literalMathChangedPixels":changed,
      "minDistanceToHalfCode":margin,"oldOwnRaw":len(old)*8,"newRaw":len(new)*8,"retainedR85R84R83Raw":3632,
      "oldTotalRaw":4200,"correctedTotalRaw":5224,"syntheticNegativeSelfTests":negatives}

def status(root,name):return int((root/(name+".exit")).read_text().strip())
def output(root,name,kind):return (root/(name+"."+kind)).read_text()
def one_test(root,name,needle):
    need(status(root,name)==0,name+" exit")
    o,e=output(root,name,"stdout"),output(root,name,"stderr")
    need(re.search(r"(?m)^running 1 test$",o) is not None and re.search(r"(?m)^test (?:[^ ]*::)?"+re.escape(needle)+r" \.\.\. ok$",o) is not None,name+" actual named test")
    need("test result: ok. 1 passed; 0 failed; 0 ignored;" in o and "error[" not in e and "error:" not in e,name+" actual result")
    return o

def markers(phase,keys):
    rows=[]
    for worker in WORKERS:
        for key in keys:
            rows.append(f"R86_SHEEN_{phase} case={key} workers={worker} attachments=exact")
            if phase=="DESIRED" and key in DENIALS:rows.append(f"R86_SHEEN_DENIAL case={key} workers={worker} typed=exact atomic=exact")
    rows.append("R86_SHEEN_LEGACY_TERMINAL cases=36 baked=34 images=142 raw_buffers=284 constructors=4 uv=2" if phase=="LEGACY" else "R86_SHEEN_DESIRED_TERMINAL cases=36 images=256 raw_buffers=512 denials=178")
    return rows

def actual(args):
    summary=pure();old,new=labels(args.phase)
    prior_bytes=args.retained_pins.read_bytes()
    need(len(prior_bytes)==PRIOR_ORACLE_BYTES and sha(prior_bytes)==PRIOR_ORACLE_SHA,"actual admitted R85 prior receipt identity")
    prior=json.loads(prior_bytes)
    need(prior["phase"]=="corrected" and prior["actualRaw"]==3632 and len(prior["rawSha256"])==3632 and prior["actualCorrectedOldJoin"] is True,"prior complete actual")
    raw={};own={};retained={}
    for profile in PROFILES:
        root=args.root/profile
        o=one_test(root,"legacy","r86_legacy_sheen_scalar_and_baked_controls")
        need([l for l in o.splitlines() if l.startswith("R86_SHEEN_")]==markers("LEGACY",old),profile+" exact legacy markers")
        api=output(root,"api","stderr")
        if args.phase=="old":
            need(status(root,"api")==101 and re.findall(r"(?m)^error\[(E\d+)\]:",api)==["E0599"],profile+" sole missing method code")
            need("no method named `render_with_sheen_maps`" in api and re.search(r"r86_sheen_map_api\.rs:6:\d+",api) and len(re.findall(r"(?m)^error: ",api))==1,profile+" exact missing API sentinel")
        else:
            need(status(root,"api")==0 and "error[" not in api and "error:" not in api,profile+" additive API compiled")
            d=one_test(root,"desired","r86_desired_sheen_maps_and_atomic_admission")
            need([l for l in d.splitlines() if l.startswith("R86_SHEEN_")]==markers("DESIRED",new),profile+" exact desired markers")
        for name,needle in (
            ("direct","directional_lights_add_up_on_every_lit_model"),
            ("specular","specular_scales_and_tints_only_the_dielectric_reflection"),
            ("r85-legacy","r85_legacy_specular_scalar_and_baked_controls"),
            ("r85-desired","r85_desired_specular_maps_and_atomic_admission"),
            ("r84-legacy","r84_legacy_clearcoat_scalar_and_baked_controls"),
            ("r84-desired","r84_desired_clearcoat_maps_and_atomic_admission"),
            ("r83-legacy","r83_legacy_toon_gradient_authoring_and_ordinary_controls"),
            ("r83-desired","r83_desired_toon_gradients_and_atomic_admission"),
        ):one_test(root,name,needle)
        expected={f"{label}-w{worker}.{a}" for label in old+new for worker in WORKERS for a in ("rgba","depth")}
        need({p.name for p in (root/"sheen").iterdir()}==expected,profile+" exact current inventory")
        for n in sorted(expected):
            label,tail=n.rsplit("-w",1);kind=tail.split(".")[1]
            data=(root/"sheen"/n).read_bytes();check(label,kind,data)
            path=f"{profile}/sheen/{n}";own[path]=raw[path]=sha(data)
        for previous,folder,count in (("specular","r85",724),("r84","r84",544),("r83","r83",548)):
            want={k.split("/",2)[-1]:h for k,h in prior["rawSha256"].items() if k.startswith(profile+"/"+previous+"/")}
            need(len(want)==count and {p.name for p in (root/folder).iterdir()}==set(want),profile+"/"+folder+" exact prior raw inventory")
            for n,h in want.items():
                data=(root/folder/n).read_bytes()
                need(len(data)==16384 and sha(data)==h,profile+"/"+folder+"/"+n+" exact prior raw")
                path=f"{profile}/{folder}/{n}";retained[path]=raw[path]=h
    for label in old+new:
        for kind in ("rgba","depth"):
            keys=[f"{p}/sheen/{label}-w{w}.{kind}" for p in PROFILES for w in WORKERS]
            need(len({own[k] for k in keys})==1,label+" exact profile/worker equality")
    for case in CASES:
        for p in PROFILES:
            for w in WORKERS:
                def h(label,kind="rgba"):return own[f"{p}/sheen/{label}-w{w}.{kind}"]
                prior_color=h("legacy-"+case)
                if case not in PERSPECTIVE:
                    need(h("legacy-baked-"+case,"depth")==h("legacy-"+case,"depth"),case+" independent baked depth")
                    need((h("legacy-baked-"+case)==prior_color)==(case in UNCHANGED),case+" old scalar separation")
                    if args.phase=="corrected":
                        for kind in ("rgba","depth"):need(h("legacy-baked-"+case,kind)==h("desired-"+case,kind),case+" exact ordinary baked match")
                if args.phase=="corrected":
                    need(h("desired-"+case,"depth")==h("legacy-"+case,"depth"),case+" literal old/new unchanged depth")
                    need((h("desired-"+case)==prior_color)==(case in UNCHANGED),case+" actual separation")
    if args.phase=="corrected":
        need(args.old_pins is not None,"actual admitted R86 old required")
        before=json.loads(args.old_pins.read_bytes())
        actual_old={k:v for k,v in raw.items() if "/r85/" in k or "/r84/" in k or "/r83/" in k or "/sheen/legacy-" in k}
        need(before["phase"]=="old" and before["rawSha256"]==actual_old and len(actual_old)==4200,"all old raw literal")
    need(len(retained)==3632 and len(own)==(568 if args.phase=="old" else 1592),"complete own/prior raw")
    print(json.dumps({"schema":"tria-r86-sheen-map-actual-v1","phase":args.phase,"actualRaw":len(raw),"rawSha256":raw,
      "allRgbaExact":True,"allDepthAnalytic":True,"actualCorrectedOldJoin":args.phase=="corrected","retainedR85R84R83Raw":len(retained),
      "ownRaw":len(own),"bytes":16384*len(raw),"priorReceipt":PRIOR_RECEIPT_SHA,"priorOriginal":PRIOR_ORIGINAL_SHA,
      "desiredDenials":0 if args.phase=="old" else 356,"oldSoleMissingAPI":args.phase=="old","math":summary},sort_keys=True,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--phase",choices=("old","corrected"))
    p.add_argument("--root",type=Path);p.add_argument("--retained-pins",type=Path);p.add_argument("--old-pins",type=Path)
    a=p.parse_args()
    if a.self_test:print(json.dumps(pure(),sort_keys=True,indent=2))
    else:
        need(a.phase and a.root and a.retained_pins,"actual proof inputs")
        actual(a)
