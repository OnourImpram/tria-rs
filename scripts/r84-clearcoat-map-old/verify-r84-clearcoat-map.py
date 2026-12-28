#!/usr/bin/env python3
"""Independent prospective R84 full attachment oracle and strict actual guard."""
import argparse, hashlib, json, math, re, struct
from functools import lru_cache
from pathlib import Path

CASES = ("both","amount-only","roughness-only","same-source","split-charts","retained-complement",
    "amount-flip","rough-repeat","amount-mirror","source-view","alpha-zero","white-neutral",
    "zero-amount","clamp-floor","hidden","back","partial","reversed","budget-256","physical",
    "base-layer","two-lights","no-lights","perspective","perspective-complement")
DENIALS = ("invalid-duplicate","invalid-index","invalid-valid-first","invalid-empty-maps","invalid-budget",
    "invalid-double-sided","invalid-unlit","invalid-blend","invalid-mask","invalid-transmission","invalid-normal-mode",
    "invalid-toon-mode","invalid-anisotropy","invalid-sheen","invalid-iridescence","invalid-custom",
    "invalid-base-map","invalid-normal-map","invalid-selected","invalid-caster","invalid-line","invalid-point",
    "invalid-morph","invalid-skin","invalid-reflected","invalid-hidden","invalid-amount-srgb","invalid-amount-linear",
    "invalid-amount-mip","invalid-amount-compressed","invalid-roughness-srgb","invalid-zero-amount-source",
    "invalid-hidden-source","invalid-amount-complement","invalid-roughness-complement","invalid-amount-nan-transform",
    "invalid-roughness-huge-transform","invalid-camera-combined","invalid-jitter","invalid-tone-map","invalid-exposure",
    "invalid-bloom","invalid-ambient","invalid-hemisphere","invalid-sh9","invalid-ibl","invalid-outline",
    "invalid-overlay","invalid-particles","invalid-splats","invalid-fog","invalid-point-light","invalid-spot-light",
    "invalid-area-light","invalid-csm","invalid-shadow-casters","invalid-light-budget","invalid-light-radiance",
    "invalid-light-overflow","invalid-camera")
# Explicit two-dimensional table in top-first authored order, independent of UV implementation.
A = ((0,51),(102,255))
R = ((255,192),(128,224))
PRIOR_RECEIPT = "c541c1fe1c4afd3fa30e91673e02cc9b16ee2d284cf4b7ec10dbc0b0871d5bf3"
PRIOR_ORIGINAL = "212ded96f960676b72cf9dc9d628bcb2ce1a1bcd65352cfc016a72edf4c94f69"
SENTINEL = bytes((13,31,55,79))
UNCHANGED = {"white-neutral","zero-amount","hidden","no-lights"}
PERSPECTIVE = {"perspective","perspective-complement"}
PROFILES,WORKERS = ("debug","release"),(1,4)

def need(ok,msg):
    if not ok:
        raise AssertionError(msg)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def labels(phase):
    old = []
    for case in CASES:
        old.append("legacy-"+case)
        if case not in PERSPECTIVE:
            old.append("legacy-baked-"+case)
    old.append("legacy-invalid-camera")
    new = ["desired-"+c for c in CASES]+["desired-empty","desired-worker-clamp"]+list(DENIALS)
    return old,new if phase=="corrected" else []

def channel(value):
    return 255*min(1,max(0,12.92*value if value<=0.0031308 else 1.055*value**(1/2.4)-0.055))

def sample(case,mapped,x,y):
    perspective = case in PERSPECTIVE
    if not (16<=x<48 and ((28<=y<36) if perspective else 16<=y<48)) or (case=="back" and x<32):
        return (0.,0.,0.,0.),1.
    # Actual old scalar factors are fixed on every visible draw.
    amount = 0 if case=="zero-amount" else 1/4
    rough = 1/2
    if mapped and case!="hidden" and not(case=="partial" and x>=32):
        if perspective:
            # W1.5/2.5, authored U={0,1}. Screen column split is exactly x=36.
            col = int(x>=36)
            ra,rg = (51,224)[col],(224,208)[col]
        else:
            # Per panel independently, two columns by two rows. UV transforms
            # either invert the column or the retained complementary row.
            col,row = int(x%16>=8),int(y>=32)
            a_col = 1-col if case in ("amount-flip","amount-mirror") else col
            r_col = 1-col if case=="rough-repeat" or (case=="reversed" and x>=32) else col
            r_row = 1-row if case in ("same-source","split-charts","retained-complement") else row
            ra,rg = A[row][a_col],R[r_row][r_col]
        if case=="white-neutral":
            ra=rg=255
        if case=="clamp-floor":
            rg=0
        if case!="roughness-only":
            amount*=ra/255
        if case!="amount-only":
            rough*=rg/255
    rough=min(1,max(.045,rough))
    # At +Z light/normal, view/view-half cosine is analytical from camera ray.
    if perspective:
        q=((2*x+1-64)/64)**2+((2*y+1-64)/64)**2
        h2=(1+1/math.sqrt(1+q))/2
        vh=math.sqrt(h2)
        depth=1/2+(2*x+1-32)/160
    else:
        h2=vh=1.
        depth=1/2
    alpha2=rough**4
    D=alpha2/max(math.pi*(1+h2*(alpha2-1))**2,10**-5)
    F=.04+.96*(1-vh)**5
    spec=amount*D*F*math.pi/4
    attenuation=1-amount*F
    base=(.25,.125,.0625) if case=="base-layer" else (0,0,0)
    lights=(1,.5,1) if case=="two-lights" else ((0,0,0) if case=="no-lights" else (1,1,1))
    return tuple(channel((v*attenuation+spec)*l) for v,l in zip(base,lights))+(255.,),depth

def mode(label):
    if label=="desired-empty": return "both",False
    if label=="desired-worker-clamp": return "both",True
    if label.startswith("legacy-baked-"): return label[13:],True
    if label.startswith("legacy-"): return label[7:],False
    if label.startswith("desired-"): return label[8:],True
    raise AssertionError("unknown "+label)

@lru_cache(maxsize=None)
def oracle(label):
    if label.startswith("invalid-") or label=="legacy-invalid-camera":
        return SENTINEL*4096,struct.pack("<I",0x7fc02345)*4096,False,0.5
    case,mapped=mode(label)
    need(case in CASES,label)
    rgba=bytearray(); depth=bytearray(); minimum=.5
    for y in range(64):
        for x in range(64):
            color,z=sample(case,mapped,x,y)
            rgba.extend(math.floor(v+0.5) for v in color)
            depth.extend(struct.pack("<f",z))
            minimum=min(minimum,*(abs(v-math.floor(v)-.5) for v in color[:3]))
    return bytes(rgba),bytes(depth),case in PERSPECTIVE,minimum

def check(label,a,data):
    color,depth,perspective,_=oracle(label)
    need(len(data)==16384,label+" complete buffer")
    if a=="rgba":
        need(data==color,label+" exact analytic color")
    elif perspective:
        # Explicit prior represented varying-W depth oracle. Old and desired
        # actual depth must additionally be byte-identical (below).
        for i,(v,) in enumerate(struct.iter_unpack("<f",data)):
            y,x=divmod(i,64)
            w=sample(mode(label)[0],mode(label)[1],x,y)[1]
            need((v==1 if w==1 else math.isfinite(v) and abs(v-w)<2e-7),f"{label} depth {i}")
    else:
        need(data==depth,label+" exact depth/sentinel words")

def diff_pixels(a,b):
    return sum(x!=y for x,y in zip(struct.iter_unpack("<I",a),struct.iter_unpack("<I",b)))

def pure():
    old,new=labels("corrected")
    need(len(CASES)==25 and len(set(CASES))==25,"25 charts")
    need(len(DENIALS)==60 and len(set(DENIALS))==60,"60 denials")
    need(len(old)==49 and len(new)==87,"inventory")
    result={c:diff_pixels(oracle("legacy-"+c)[0],oracle("desired-"+c)[0]) for c in CASES}
    need({c for c,n in result.items() if n==0}==UNCHANGED,"intended differences")
    need(oracle("legacy-both")[0][(20*64+20)*4:(20*64+20)*4+4]==bytes([56]*3+[255]),"literal old")
    need(oracle("desired-both")[0][(20*64+20)*4:(20*64+20)*4+4]==bytes([0,0,0,255]),"literal desired")
    need(oracle("desired-both")[0]==oracle("desired-source-view")[0]==oracle("desired-alpha-zero")[0]==oracle("desired-budget-256")[0],"independent source metadata")
    need(oracle("desired-same-source")[0]==oracle("desired-split-charts")[0]==oracle("desired-retained-complement")[0],"independent chart selection")
    need(oracle("desired-perspective")[0]==oracle("desired-perspective-complement")[0],"perspective chart")
    minimum=min(oracle(label)[3] for label in old+new)
    need(minimum>0.005,"non-boundary color margin")
    rejected=0
    for label,a in (("legacy-both","rgba"),("desired-split-charts","rgba"),("desired-perspective","depth"),("invalid-camera","depth"),("invalid-zero-amount-source","rgba")):
        data=bytearray(oracle(label)[0 if a=="rgba" else 1])
        check(label,a,data)
        data[0]^=1 if a=="rgba" or label.startswith("invalid") else 255
        # A change to the clear depth is always detectable.
        if label=="desired-perspective" and a=="depth":
            data[:4]=struct.pack("<f",0.)
        try: check(label,a,data)
        except AssertionError: rejected+=1
        else: raise AssertionError("mutation accepted "+label)
    return {"prospectiveOnly":True,"charts":25,"baked":23,"denialsPerWorker":60,
            "literalMathChangedPixels":result,"minDistanceToHalfCode":minimum,
            "oldRawAcrossProfiles":len(old)*8,"newRawAcrossProfiles":len(new)*8,
            "retainedR83Raw":1096,"syntheticNegativeSelfTests":rejected}

def status(root,name):
    return int((root/(name+".exit")).read_text().strip())

def output(root,name,kind):
    return (root/(name+"."+kind)).read_text()

def one_test(root,name,needle):
    need(status(root,name)==0,name+" exit")
    out,err=output(root,name,"stdout"),output(root,name,"stderr")
    need(re.search(r"(?m)^running 1 test$",out) is not None,name+" one actual test")
    need(re.search(r"(?m)^test (?:[^ ]*::)?"+re.escape(needle)+r" \.\.\. ok$",out) is not None,name+" exact test")
    need("test result: ok. 1 passed; 0 failed; 0 ignored;" in out,name+" result")
    need("error[" not in err and "error:" not in err,name+" compiler")
    return out

def markers(prefix,labels,terminal,desired=False):
    rows=[]
    for worker in WORKERS:
        for label in labels:
            rows.append(f"{prefix} case={label} workers={worker} attachments=exact")
            if desired and label in DENIALS:
                rows.append(f"R84_COAT_DENIAL case={label} workers={worker} typed=exact atomic=exact")
    return rows+[terminal]

def actual(args):
    summary=pure()
    old,new=labels(args.phase)
    prior=json.loads(args.retained_pins.read_bytes())
    need(prior["receiptSha256"]==PRIOR_RECEIPT and prior["originalSha256"]==PRIOR_ORIGINAL and len(prior["raw"])==1096,"prior actual identity")
    raw={};own={};retained={}
    for profile in PROFILES:
        root=args.root/profile
        o=one_test(root,"legacy","r84_legacy_clearcoat_scalar_and_baked_controls")
        need([l for l in o.splitlines() if l.startswith("R84_COAT_")]==markers("R84_COAT_LEGACY",old,"R84_COAT_LEGACY_TERMINAL cases=25 baked=23 images=98 raw_buffers=196"),profile+" exact legacy markers")
        api=output(root,"api","stderr")
        if args.phase=="old":
            need(status(root,"api")==101 and re.findall(r"(?m)^error\[(E\d+)\]:",api)==["E0599"],profile+" sole API diagnostic")
            need("no method named `render_with_clearcoat_maps`" in api and re.search(r"r84_clearcoat_map_api\.rs:6:\d+",api) is not None and len(re.findall(r"(?m)^error: ",api))==1,profile+" exact sentinel")
        else:
            need(status(root,"api")==0 and "error[" not in api and "error:" not in api,profile+" corrected API")
            d=one_test(root,"desired","r84_desired_clearcoat_maps_and_atomic_admission")
            need([l for l in d.splitlines() if l.startswith("R84_COAT_")]==markers("R84_COAT_DESIRED",new,"R84_COAT_DESIRED_TERMINAL cases=25 images=174 raw_buffers=348 denials=120",True),profile+" exact desired markers")
        for name,needle in (("direct","directional_lights_add_up_on_every_lit_model"),("specular","specular_scales_and_tints_only_the_dielectric_reflection"),
                            ("r83-legacy","r83_legacy_toon_gradient_authoring_and_ordinary_controls"),("r83-desired","r83_desired_toon_gradients_and_atomic_admission")):
            one_test(root,name,needle)
        paths={f"{label}-w{worker}.{a}" for label in old+new for worker in WORKERS for a in ("rgba","depth")}
        need({p.name for p in (root/"coat").iterdir()}==paths,profile+" exact own inventory")
        for label in old+new:
            for worker in WORKERS:
                for a in ("rgba","depth"):
                    n=f"{label}-w{worker}.{a}"; path=f"{profile}/coat/{n}"
                    data=(root/"coat"/n).read_bytes()
                    check(label,a,data)
                    own[path]=raw[path]=sha(data)
        wanted={k.split("/",2)[-1]:h for k,h in prior["raw"].items() if k.startswith(profile+"/toon/")}
        need(len(wanted)==548 and {p.name for p in (root/"r83").iterdir()}==set(wanted),profile+" exact retained inventory")
        for n,digest in wanted.items():
            data=(root/"r83"/n).read_bytes()
            need(len(data)==16384 and sha(data)==digest,profile+"/r83/"+n)
            path=f"{profile}/r83/{n}";retained[path]=raw[path]=digest
    for label in old+new:
        for a in ("rgba","depth"):
            keys=[f"{p}/coat/{label}-w{w}.{a}" for p in PROFILES for w in WORKERS]
            need(len({own[k] for k in keys})==1,label+" exact profile/worker equality")
    for case in CASES:
        for p in PROFILES:
            for w in WORKERS:
                prior_color=own[f"{p}/coat/legacy-{case}-w{w}.rgba"]
                if case not in PERSPECTIVE:
                    for a in ("rgba","depth"):
                        k=f"{p}/coat/legacy-baked-{case}-w{w}.{a}"
                        if a=="depth":
                            need(own[k]==own[f"{p}/coat/legacy-{case}-w{w}.{a}"],case+" scalar depth")
                        if args.phase=="corrected":
                            need(own[k]==own[f"{p}/coat/desired-{case}-w{w}.{a}"],case+" actual scalar join")
                    want_color=own[f"{p}/coat/legacy-baked-{case}-w{w}.rgba"]
                    need((want_color==prior_color)==(case in UNCHANGED),case+" old scalar separation")
                if args.phase=="corrected":
                    need(own[f"{p}/coat/desired-{case}-w{w}.depth"]==own[f"{p}/coat/legacy-{case}-w{w}.depth"],case+" exact unchanged actual depth")
                    need((own[f"{p}/coat/desired-{case}-w{w}.rgba"]==prior_color)==(case in UNCHANGED),case+" actual separation")
    if args.phase=="corrected":
        need(args.old_pins is not None,"admitted actual old required")
        before=json.loads(args.old_pins.read_bytes())
        old_raw={k:v for k,v in raw.items() if "/r83/" in k or "/coat/legacy-" in k}
        need(before["phase"]=="old" and before["rawSha256"]==old_raw,"all actual old complete raw exact")
    need(len(own)==(392 if args.phase=="old" else 1088) and len(retained)==1096,"complete raw inventory")
    print(json.dumps({"schema":"tria-r84-clearcoat-map-actual-v1","phase":args.phase,"actualRaw":len(raw),"rawSha256":raw,
        "allRgbaExact":True,"allDepthAnalytic":True,"actualCorrectedOldJoin":args.phase=="corrected","retainedR83Raw":len(retained),"ownRaw":len(own),
        "bytes":16384*len(raw),"priorReceipt":PRIOR_RECEIPT,"desiredDenials":0 if args.phase=="old" else 240,
        "oldSoleMissingAPI":args.phase=="old","math":summary},sort_keys=True,indent=2))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--phase",choices=("old","corrected"))
    p.add_argument("--root",type=Path)
    p.add_argument("--retained-pins",type=Path)
    p.add_argument("--old-pins",type=Path)
    args=p.parse_args()
    if args.self_test:
        print(json.dumps(pure(),sort_keys=True,indent=2))
    else:
        need(args.phase and args.root and args.retained_pins,"actual input required")
        actual(args)
if __name__=="__main__":
    main()
