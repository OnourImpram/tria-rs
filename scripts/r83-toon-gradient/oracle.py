#!/usr/bin/env python3
"""Independent Fraction/Decimal oracle and exact primary r188 input receipt."""
import hashlib, importlib.util, io, json, sys, tarfile, zipfile
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
p=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("guard",p/"verify-r83-toon-gradient.py")
g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
red=(32,224,96,160);alt=tuple(reversed(red))
dots=(F(-4,5),F(-5,13),F(5,13),F(4,5))
def sample(d,width,texels):
    u=(d+1)/2
    i=min(width-1,max(0,int(u*width)))
    return F(texels[i],255)
wide=[17]*256
for i,r in zip((25,78,177,230),red):wide[i]=r
assert [int((d+1)*128) for d in dots]==[25,78,177,230]
assert [sample(d,256,wide) for d in dots]==[F(r,255) for r in red]
margin=Decimal(1)
def code(x):
    global margin
    with localcontext() as c:
        c.prec=65
        v=Decimal(x.numerator)/Decimal(x.denominator)
        y=255*(v*Decimal("12.92") if v<=Decimal("0.0031308") else Decimal("1.055")*v**(Decimal(1)/Decimal("2.4"))-Decimal("0.055"))
        margin=min(margin,abs(y-int(y)-Decimal("0.5")))
        return int(y+Decimal("0.5"))
changed=0; px=0; images=0
for case in g.CASES:
    for desired,mode in ((False,"old"),(True,"desired")):
        for panel,d in enumerate(dots):
            if case=="end-positive":d=F(1)
            elif case=="end-negative":d=F(-1)
            elif case=="zero-dot":d=F(0)
            u=desired and case!="hidden" and (case!="partial" or panel in (0,2))
            def factor(d):
                if case=="no-lights":return F(0)
                if not u:
                    n=1 if case=="steps-one" else 3
                    return F(int(max(d,0)*n+F(1,2)),n)
                palette=(137,) if case=="one-texel" else (0,) if case=="zero-red" else (255,) if case=="full-red" else wide if case=="width-256" else alt if case=="reversed" and panel in (1,3) else red
                return sample(d,len(palette),palette)
            c=(F(1,2),F(1,2),F(1,8)) if case=="vertex-tint" else (F(1),F(1,2),F(1,4))
            fs=(factor(d),factor(-d),factor(-d)) if case=="two-lights" else (factor(-d if case=="reverse-light" else d),)*3
            assert [code(x*f) for x,f in zip(c,fs)]==g.CODES[case][mode][panel],(case,mode,panel)
        image=g.expected(("legacy-baked-" if desired else "legacy-")+case,"rgba")
        depth=g.expected(("legacy-baked-" if desired else "legacy-")+case,"depth")
        assert len(image)==len(depth)==16384
        images+=1
    a=g.expected("legacy-"+case,"rgba");b=g.expected("legacy-baked-"+case,"rgba")
    n=sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))
    assert (n==0)==(case in ("hidden","no-lights"))
    changed+=bool(n);px+=n
assert changed==23
assert g.expected("legacy-ramp","depth")==g.expected("desired-ramp","depth")
assert g.expected("legacy-ramp","rgba")!=g.expected("desired-ramp","rgba")
assert g.expected("invalid-budget","rgba")==g.SENTINEL*4096
assert len(g.DENIALS)==len(set(g.DENIALS))==59
# Verify the existing root-restored official r188 archive; no network.
path=Path(sys.argv[1])
if path.suffix==".zip":
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None and z.namelist()==["three-0.188.0.tgz"]
        source=z.read(z.namelist()[0])
else:
    source=path.read_bytes()
assert len(source)==4490394 and sha(source)=="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
members={
 "package/src/materials/MeshToonMaterial.js":(9900,"b948f4370f1884fe731748895f4dbb5b1ff3c4efaee166b91379f2cd5fe6b3f8"),
 "package/src/renderers/shaders/ShaderChunk/gradientmap_pars_fragment.glsl.js":(518,"176d082a1a16d2be494648cab27370298f28b389987e52f62b5d09e018bb7a85"),
 "package/src/renderers/shaders/ShaderChunk/lights_toon_pars_fragment.glsl.js":(1002,"31ef0879bd75db20937b994328ef5b880053043224d1c801a6e30bf75aa075e8"),
}
with tarfile.open(fileobj=io.BytesIO(source),mode="r:gz") as t:
    assert json.load(t.extractfile("package/package.json"))["version"]=="0.188.0"
    for n,(size,digest) in members.items():
        data=t.extractfile(n).read()
        assert len(data)==size and sha(data)==digest,n
print(json.dumps(dict(testOnly=True,actualRustOrBrowser=False,officialArchive=dict(bytes=len(source),sha256=sha(source)),members=members,analyticImages=images,oldDistinctCases=changed,changedPixelsUnique=px,minimumDistanceToHalfCode=str(margin),denialsPerWorker=len(g.DENIALS)),sort_keys=True,indent=2))
