#!/usr/bin/env python3
"""Independent prospective R85 full attachment oracle and strict actual guard."""
import argparse, hashlib, json, math, re, struct
from functools import lru_cache
from pathlib import Path

CASES = ('both', 'intensity-only', 'srgb-only', 'linear-only', 'same-source', 'shared-views', 'decoy-channels', 'zero-alpha', 'zero-strength', 'white-neutral', 'grazing', 'full-metal', 'mixed-metal', 'clamp-order', 'ior-one', 'extreme', 'split-charts', 'retained-complement', 'source-view', 'flip-rotate', 'wrap', 'negative-tiny', 'hidden', 'partial', 'reversed', 'budget-256', 'shared-ordinal', 'back', 'physical', 'unbound-coat', 'perspective', 'perspective-complement')
DENIALS = ('invalid-duplicate', 'invalid-index', 'invalid-valid-first', 'invalid-empty-maps', 'invalid-budget', 'invalid-double-sided', 'invalid-unlit', 'invalid-blend', 'invalid-mask', 'invalid-transmission', 'invalid-normal-mode', 'invalid-toon-mode', 'invalid-anisotropy', 'invalid-sheen', 'invalid-iridescence', 'invalid-clearcoat', 'invalid-emissive', 'invalid-legacy-ior', 'invalid-alpha', 'invalid-custom', 'invalid-base-map', 'invalid-normal-map', 'invalid-mr-map', 'invalid-ao-map', 'invalid-emissive-map', 'invalid-matcap-map', 'invalid-selected', 'invalid-caster', 'invalid-line', 'invalid-point', 'invalid-morph', 'invalid-skin', 'invalid-reflected', 'invalid-hidden', 'invalid-intensity-srgb', 'invalid-intensity-linear', 'invalid-intensity-mip', 'invalid-intensity-active-mip', 'invalid-intensity-compressed', 'invalid-color-linear-filter', 'invalid-color-mip', 'invalid-color-active-mip', 'invalid-color-compressed', 'invalid-zero-strength-source', 'invalid-metal-source', 'invalid-hidden-source', 'invalid-slot-after-valid', 'invalid-intensity-complement', 'invalid-color-complement', 'invalid-intensity-nan-transform', 'invalid-color-huge-transform', 'invalid-intensity-infinite-offset', 'invalid-color-huge-offset', 'invalid-selected-color-uv-domain', 'invalid-strength-nan', 'invalid-strength-negative', 'invalid-strength-above-unit', 'invalid-tint-infinite', 'invalid-ior-nan', 'invalid-ior-low', 'invalid-tint-negative', 'invalid-camera-combined', 'invalid-jitter', 'invalid-tone-map', 'invalid-exposure', 'invalid-bloom', 'invalid-ambient', 'invalid-hemisphere', 'invalid-sh9', 'invalid-ibl', 'invalid-outline', 'invalid-overlay', 'invalid-particles', 'invalid-splats', 'invalid-fog', 'invalid-point-light', 'invalid-spot-light', 'invalid-area-light', 'invalid-csm', 'invalid-shadow-casters', 'invalid-light-budget', 'invalid-light-radiance', 'invalid-light-overflow', 'invalid-camera')
I = ((17,222,91,64),(201,4,55,192),(38,13,247,255),(80,190,8,128),(237,111,19,0),(5,65,215,32))
C = ((255,0,128,0),(128,255,0,203),(64,192,255,71),(201,51,128,255),(0,128,192,31),(192,64,255,0))
MAX = float.fromhex('0x1.fffffep127')
UNCHANGED = {'zero-strength','white-neutral','full-metal','ior-one','hidden'}
PERSPECTIVE = {'perspective','perspective-complement'}
def channel(v):
    return 255*min(1,max(0,12.92*v if v<=0.0031308 else 1.055*v**(1/2.4)-.055))
def decode(u,linear):
    u=u/255
    return u if linear else u/12.92 if u<=.04045 else ((u+.055)/1.055)**2.4
def nearest(q,n,mode):
    if mode=='repeat':q=q-math.floor(q)
    elif mode=='mirror':q=1-abs(1-(q-2*math.floor(q/2)))
    else:q=min(1,max(0,q))
    return min(n-1,math.floor(q*n))
def lookup(case, color, panel, x, y):
    if case in PERSPECTIVE:
        s=(2*x+1-32)/64
        u=3*s/(5-2*s)
        v=(2*y+1-56)/16  # Rows agree, deliberately independent of projective V.
    else:
        u=(2*x+1-16-48*panel)/48
        v=(2*y+1-40)/48
    if case=='negative-tiny':u,v=-2**-30,.25
    if color and case in ('split-charts','retained-complement'):v=1-v
    if case=='flip-rotate':
        u,v=(1-v,u) if color else (1-u,v)
    if case=='wrap':u,v=(u+1,v+.5) if color else (u+.5,v)
    if case=='reversed' and color and panel==1:u=1-u
    shared=case in ('same-source','shared-views')
    w,h=(3,2) if not color or shared else (2,3)
    mode='mirror' if color and case in ('wrap','negative-tiny') else 'repeat' if not color and case in ('wrap','negative-tiny') else 'clamp'
    row=nearest(v,h,'repeat' if color and case=='wrap' else 'clamp')
    col=nearest(u,w,mode)
    idx=row*w+col
    tex=I if not color or shared else C
    if case in PERSPECTIVE:idx=col
    a=list(tex[idx])
    if case=='decoy-channels':
        if color:a[3]=255-a[3]
        else:a[:3]=[255,0,17]
    if case=='zero-alpha' and not color:a[3]=0
    if case=='white-neutral':a=[255,255,255,0] if color else [5,61,201,255]
    if case=='grazing':a=[0,0,0,197] if color else [17,222,91,(0,64,255,64,0,255)[idx]]
    if case=='clamp-order':a=[128,128,128,0] if color else [5,91,201,255]
    return tuple(a)
def sample(case,mapped,x,y):
    perspective=case in PERSPECTIVE
    panel=int(x>=32)
    if not ((16<=x<48 and 28<=y<36) if perspective else (8<=x<56 and 20<=y<44 and (case!='back' or panel))):
        return (0.,0.,0.,0.),1.
    strength=0 if case=='zero-strength' or (case=='unbound-coat' and panel) else 1/8 if case in ('clamp-order','extreme') else 9/16 if perspective else 1/2
    tint=(0,0,0) if case=='grazing' else (16,4,1) if case=='clamp-order' else (MAX,)*3 if case in ('ior-one','extreme') else (1,.5,.25)
    metallic=1 if case=='full-metal' else .5 if case=='mixed-metal' else 0
    ior=3 if case=='clamp-order' else 1 if case=='ior-one' else MAX if case=='extreme' else 1.5
    albedo=(1/32,1/16,1/8) if case in ('zero-alpha','full-metal','mixed-metal') else (0,0,0)
    if mapped and case!='hidden' and not(case in ('partial','shared-ordinal','unbound-coat') and panel):
        if case not in ('srgb-only','linear-only'):strength*=lookup(case,False,panel,x,y)[3]/255
        if case!='intensity-only':
            c=lookup(case,True,panel,x,y)
            linear=case in ('linear-only','same-source','clamp-order','extreme')
            tint=tuple(v*decode(c[k],linear) for k,v in enumerate(tint))
    f0=((ior-1)/(ior+1))**2
    f90=metallic+(1-metallic)*strength
    if case=='grazing':
        nl=nv=vh=5/13
        nh=1
    elif perspective:
        nv=1/math.sqrt(1+((2*x+1-64)/64)**2+((2*y+1-64)/64)**2)
        nh=vh=math.sqrt((1+nv)/2)
        nl=1
    else:nl=nv=nh=vh=1
    geom=lambda q:q/(q*(1-9/32)+9/32)
    D=(1/16)/(math.pi*(1+nh*nh*(1/16-1))**2)
    spec=D*geom(nl)*geom(nv)/(4*nl*nv)
    grazing=(1-vh)**5
    light=math.pi*(1/4 if case in ('clamp-order','extreme') else 1)
    values=[]
    for base,color in zip(albedo,tint):
        head=min(1,f0*color)*strength*(1-metallic)+base*metallic
        f=head+(f90-head)*grazing
        diffuse=(1-f)*(1-metallic)*base/math.pi
        v=(diffuse+spec*f)*nl*light
        if case=='unbound-coat' and panel:v=.04
        values.append(channel(v))
    return tuple(values)+(255.,),0.5+(2*x+1-32)/160 if perspective else 0.5

PRIOR_RECEIPT = "85d82937e7ef1eb17d8fc8678371feac414c2c6cebca50df977c56594f1b0ea3"
PRIOR_ORIGINAL = "8e0ecc816ba9820576e3788d04c99de234d6c506ea9d2d0236c00ac2ae4e0ae6"
SENTINEL = bytes((13,31,55,79))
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
    need(len(CASES)==len(set(CASES))==32 and len(DENIALS)==len(set(DENIALS))==84,"case counts")
    need(len(old)==63 and len(new)==118,"inventory")
    changed={c:diff_pixels(oracle("legacy-"+c)[0],oracle("desired-"+c)[0]) for c in CASES}
    need({c for c,n in changed.items() if not n}==UNCHANGED,"intended differences")
    pix=lambda label,x,y:oracle(label)[0][4*(64*y+x):4*(64*y+x)+4]
    need(pix("legacy-both",12,24)==bytes((80,56,39,255)),"literal old")
    need(pix("desired-both",12,24)==bytes((39,0,4,255)),"literal new")
    need(oracle("desired-both")[0]==oracle("desired-decoy-channels")[0]==oracle("desired-source-view")[0]==oracle("desired-budget-256")[0],"nuisance and ordinal")
    need(oracle("desired-split-charts")[0]==oracle("desired-retained-complement")[0],"retained complement")
    need(oracle("desired-perspective")[0]==oracle("desired-perspective-complement")[0],"perspective")
    need(pix("desired-grazing",12,24)==bytes((0,0,0,255)),"F90 zero alpha")
    need(pix("desired-grazing",20,24)==bytes((66,66,66,255)),"F90 alpha64")
    need(pix("desired-grazing",28,24)==bytes((129,129,129,255)),"F90 alpha255")
    need(pix("desired-clamp-order",12,24)[0]==99,"F0 clamp before strength")
    minimum=min(oracle(label)[3] for label in old+new)
    need(minimum>0.005,"non-boundary encoded color margin")
    rejected=0
    for label,a in (("legacy-both","rgba"),("desired-split-charts","rgba"),("desired-grazing","rgba"),("desired-perspective","depth"),("invalid-camera","depth"),("invalid-metal-source","rgba")):
        data=bytearray(oracle(label)[0 if a=="rgba" else 1]);check(label,a,data)
        data[0]^=1
        if label=="desired-perspective":data[:4]=struct.pack("<f",0.)
        try:check(label,a,data)
        except AssertionError:rejected+=1
        else:raise AssertionError("mutation accepted "+label)
    return {"prospectiveOnly":True,"charts":32,"baked":30,"denialsPerWorker":84,"literalMathChangedPixels":changed,"minDistanceToHalfCode":minimum,"oldRawAcrossProfiles":len(old)*8,"newRawAcrossProfiles":len(new)*8,"retainedR84R83Raw":2184,"syntheticNegativeSelfTests":rejected}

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
                rows.append(f"R85_SPECULAR_DENIAL case={label} workers={worker} typed=exact atomic=exact")
    return rows+[terminal]

def actual(args):
    summary=pure()
    old,new=labels(args.phase)
    prior=json.loads(args.retained_pins.read_bytes())
    need(prior["receiptSha256"]==PRIOR_RECEIPT and prior["originalSha256"]==PRIOR_ORIGINAL and len(prior["raw"])==2184,"prior actual identity")
    raw={};own={};retained={}
    for profile in PROFILES:
        root=args.root/profile
        o=one_test(root,"legacy","r85_legacy_specular_scalar_and_baked_controls")
        need([l for l in o.splitlines() if l.startswith("R85_SPECULAR_")]==markers("R85_SPECULAR_LEGACY",old,"R85_SPECULAR_LEGACY_TERMINAL cases=32 baked=30 images=126 raw_buffers=252 constructors=10 uv=4 sampler=3"),profile+" exact legacy markers")
        api=output(root,"api","stderr")
        if args.phase=="old":
            need(status(root,"api")==101 and re.findall(r"(?m)^error\[(E\d+)\]:",api)==["E0599"],profile+" sole API diagnostic")
            need("no method named `render_with_specular_maps`" in api and re.search(r"r85_specular_map_api\.rs:6:\d+",api) is not None and len(re.findall(r"(?m)^error: ",api))==1,profile+" exact sentinel")
        else:
            need(status(root,"api")==0 and "error[" not in api and "error:" not in api,profile+" corrected API")
            d=one_test(root,"desired","r85_desired_specular_maps_and_atomic_admission")
            need([l for l in d.splitlines() if l.startswith("R85_SPECULAR_")]==markers("R85_SPECULAR_DESIRED",new,"R85_SPECULAR_DESIRED_TERMINAL cases=32 images=236 raw_buffers=472 denials=168",True),profile+" exact desired markers")
        for name,needle in (("direct","directional_lights_add_up_on_every_lit_model"),("specular","specular_scales_and_tints_only_the_dielectric_reflection"),
                            ("r83-legacy","r83_legacy_toon_gradient_authoring_and_ordinary_controls"),
                            ("r84-legacy","r84_legacy_clearcoat_scalar_and_baked_controls"),("r84-desired","r84_desired_clearcoat_maps_and_atomic_admission"),("r83-desired","r83_desired_toon_gradients_and_atomic_admission")):
            one_test(root,name,needle)
        paths={f"{label}-w{worker}.{a}" for label in old+new for worker in WORKERS for a in ("rgba","depth")}
        need({p.name for p in (root/"specular").iterdir()}==paths,profile+" exact own inventory")
        for label in old+new:
            for worker in WORKERS:
                for a in ("rgba","depth"):
                    n=f"{label}-w{worker}.{a}"; path=f"{profile}/specular/{n}"
                    data=(root/"specular"/n).read_bytes()
                    check(label,a,data)
                    own[path]=raw[path]=sha(data)
        for previous,folder,expected_count in (("coat","r84",544),("r83","r83",548)):
            wanted={k.split("/",2)[-1]:h for k,h in prior["raw"].items() if k.startswith(profile+"/"+previous+"/")}
            need(len(wanted)==expected_count and {p.name for p in (root/folder).iterdir()}==set(wanted),profile+" exact retained "+folder)
            for n,digest in wanted.items():
                data=(root/folder/n).read_bytes()
                need(len(data)==16384 and sha(data)==digest,profile+"/"+folder+"/"+n)
                path=f"{profile}/{folder}/{n}";retained[path]=raw[path]=digest
    for label in old+new:
        for a in ("rgba","depth"):
            keys=[f"{p}/specular/{label}-w{w}.{a}" for p in PROFILES for w in WORKERS]
            need(len({own[k] for k in keys})==1,label+" exact profile/worker equality")
    for case in CASES:
        for p in PROFILES:
            for w in WORKERS:
                prior_color=own[f"{p}/specular/legacy-{case}-w{w}.rgba"]
                if case not in PERSPECTIVE:
                    for a in ("rgba","depth"):
                        k=f"{p}/specular/legacy-baked-{case}-w{w}.{a}"
                        if a=="depth":
                            need(own[k]==own[f"{p}/specular/legacy-{case}-w{w}.{a}"],case+" scalar depth")
                        if args.phase=="corrected":
                            need(own[k]==own[f"{p}/specular/desired-{case}-w{w}.{a}"],case+" actual scalar join")
                    want_color=own[f"{p}/specular/legacy-baked-{case}-w{w}.rgba"]
                    need((want_color==prior_color)==(case in UNCHANGED),case+" old scalar separation")
                if args.phase=="corrected":
                    need(own[f"{p}/specular/desired-{case}-w{w}.depth"]==own[f"{p}/specular/legacy-{case}-w{w}.depth"],case+" exact unchanged actual depth")
                    need((own[f"{p}/specular/desired-{case}-w{w}.rgba"]==prior_color)==(case in UNCHANGED),case+" actual separation")
    if args.phase=="corrected":
        need(args.old_pins is not None,"admitted actual old required")
        before=json.loads(args.old_pins.read_bytes())
        old_raw={k:v for k,v in raw.items() if "/r83/" in k or "/r84/" in k or "/specular/legacy-" in k}
        need(before["phase"]=="old" and before["rawSha256"]==old_raw,"all actual old complete raw exact")
    need(len(own)==(504 if args.phase=="old" else 1448) and len(retained)==2184,"complete raw inventory")
    print(json.dumps({"schema":"tria-r85-specular-map-actual-v1","phase":args.phase,"actualRaw":len(raw),"rawSha256":raw,
        "allRgbaExact":True,"allDepthAnalytic":True,"actualCorrectedOldJoin":args.phase=="corrected","retainedR84R83Raw":len(retained),"ownRaw":len(own),
        "bytes":16384*len(raw),"priorReceipt":PRIOR_RECEIPT,"desiredDenials":0 if args.phase=="old" else 336,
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
