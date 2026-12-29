"""Independent R95 complete expected pixel/depth inventory. No product execution."""
import hashlib,json,math,struct,re,pathlib

CASES="smooth-below smooth-near smooth-quarter smooth-mid smooth-three-quarter smooth-far smooth-above exp2-near exp2-mid exp2-far exp2-saturated zero-density negative-zero-density replace-near radial-linear radial-exp radial-exp2 legacy-unlit ortho-equal-depth perspective-equal-depth perspective-slope ortho-slope rotated-camera scaled-model two-bindings hidden cap vertex-color hdr lit-standard lit-ggx unbound-legacy".split()
A=(.125,.5,.25); F=(.75,.25,.5); G=(.203125,.140625,.890625)
RADIAL={"zero-density","negative-zero-density","replace-near","radial-linear","legacy-unlit","ortho-equal-depth","perspective-equal-depth","unbound-legacy"}
STD=RADIAL-{"legacy-unlit"}|{"radial-exp","radial-exp2","rotated-camera","hdr","lit-standard","lit-ggx"}
UNBAKED={"perspective-slope","ortho-slope"}
PERSPECTIVE={"perspective-equal-depth","perspective-slope"}

def profile(case, side, desired):
    if not desired or case=="hidden":return None
    if side==1:
        if case=="two-bindings": return ("exp",G,.25)
        if case not in {"ortho-equal-depth","perspective-equal-depth"}:return None
    if case in {"exp2-near","exp2-mid","exp2-far","radial-exp2"}:return ("exp",F,.25)
    if case=="exp2-saturated":return ("exp",F,16.)
    if case in {"zero-density","negative-zero-density"}:return ("exp",F,0.)
    return ("smooth",F,2.,6.)

def depth(case,side,x):
    if case in UNBAKED and side==0:
        t=(x-3.5)/8
        return 6/(3-2*t) if case in PERSPECTIVE else 2+4*t
    return {"smooth-below":1.5,"exp2-near":1.5,"replace-near":1.5,"smooth-near":2.,
            "smooth-quarter":3.,"exp2-mid":3.,"smooth-three-quarter":5.,"smooth-far":6.,
            "smooth-above":7.,"exp2-far":7.}.get(case,4.)

def transfer(v):
    return 12.92*v if v<=.0031308 else 1.055*math.pow(v,1/2.4)-.055

def surface(case):
    if case=="hdr":return (2,.5,.25)
    if case in {"lit-standard","lit-ggx"}:
        f=.04 if case=="lit-ggx" else 0
        return tuple(e+l*((1-f)*b+4*f)/math.pi for e,b,l in zip((.0625,.125,.25),(.25,.5,.125),(.5,.25,.125)))
    return A

def color(case,side,x,y,desired):
    a=surface(case);d=depth(case,side,x);p=profile(case,side,desired)
    if p:
        if p[0]=="smooth":
            t=max(0,min(1,(d-p[2])/(p[3]-p[2])))
            f=3*t*t-2*t*t*t
        else:f=1-math.exp(-(p[2]*d)**2)
        return tuple(transfer(x)+(transfer(y)-transfer(x))*f for x,y in zip(a,p[1]))
    if case not in STD or (case=="unbound-legacy" and side==1):return tuple(map(transfer,a))
    span=d if case in PERSPECTIVE else 4
    r=math.hypot(d,((x+.5)/32-1)*span,(1-(y+.5)/32)*span)
    if case in RADIAL:f=min(1,r/8)
    elif case=="radial-exp":f=1-math.exp(-r/8)
    elif case=="radial-exp2":f=1-math.exp(-(r/8)**2)
    else:f=0
    return tuple(transfer(x+(y-x)*f) for x,y in zip(a,G))

def frame(case,desired):
    rgba=bytearray();dep=bytearray();mask=bytearray();min_margin=.5
    for y in range(64):
      for x in range(64):
        side=0 if 4<=x<12 and 28<=y<36 else 1 if 32<=x<40 and 28<=y<36 else None
        if side is None:
          rgba.extend((0,0,0,255));dep.extend(struct.pack("<f",1.));mask.append(0)
        else:
          rgb=[255*max(0,min(1,v)) for v in color(case,side,x,y,desired)]
          min_margin=min(min_margin,*(abs(v-math.floor(v)-.5) for v in rgb))
          rgba.extend([*(math.floor(v+.5) for v in rgb),255]);d=depth(case,side,x)
          z=(9/8-9/(8*d)) if case in PERSPECTIVE else (d-1)/8
          dep.extend(struct.pack("<f",z));mask.append(1)
    return bytes(rgba),bytes(dep),bytes(mask),min_margin

def digest(b):return hashlib.sha256(b).hexdigest()
def plan():
    rows={};old={};new={};near=[]
    for case in CASES:
        for want,group in [(False,old),(True,new)]:
            c,z,mask,m=frame(case,want);group[case]=(c,z,mask)
            k=("desired" if want else "old")+"-"+case
            rows[k]={"rgba":digest(c),"analyticDepth":digest(z),"coverage":sum(mask),
                     "margin":m,"left":list(c[(32*64+8)*4:(32*64+8)*4+4]),"right":list(c[(32*64+36)*4:(32*64+36)*4+4])}
            if m<.002:near.append((k,m))
        if case not in UNBAKED:rows["baked-"+case]=rows["desired-"+case]
    rows["desired-empty"]=rows["old-smooth-mid"]
    sent=bytes([37,19,71,43])*4096
    sz=struct.pack("<I",0x7fc02345)*4096
    rows["atomic-sentinel"]={"rgba":digest(sent),"analyticDepth":digest(sz),"coverage":0}
    changed=[c for c in CASES if old[c][0]!=new[c][0]]
    return {"cases":CASES,"rows":rows,"changed":changed,"unchanged":[c for c in CASES if c not in changed],
            "nearHalfCode":near,"rawBytesEach":16384,"oldRawPerProfile":len(CASES)*4+(len(CASES)-len(UNBAKED))*4,
            "desiredRawPerProfile":(len(CASES)+2)*4}
if __name__=="__main__":
    p=plan()
    print(json.dumps(p,sort_keys=True,indent=2))
