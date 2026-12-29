#!/usr/bin/env python3
"""Independent analytic f64 model, no Rust/product code, no runtime claim."""
import hashlib,json,math,struct
from pathlib import Path
C=('normal-wedge','lit-wedge','ggx-wedge','texture-linear','texture-srgb',
   'perspective-wedge','rotated-camera','nonuniform-model','reverse-culled',
   'reverse-double','lateral-clip','already-flat','zero-authored','shared-one',
   'shared-both','hidden','cap')
NEUTRAL={'reverse-culled','already-flat','zero-authored','hidden'}
LIT={'lit-wedge','ggx-wedge','texture-linear','texture-srgb'}
TEX={'texture-linear','texture-srgb'}
BASE=(.5,.25,.125); RGB=((255,128,64),(64,192,255))
H=lambda b:hashlib.sha256(b).hexdigest()
def encode(x):
    return 12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055
def decode(x):
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def byte(x):
    return math.floor(255*max(0.,min(1.,x))+.5)
def bounds(case):
    if case=='reverse-culled':return ()
    if case in ('shared-one','shared-both'):return ((1,4,16,28,24,40),(2,36,48,60,24,40))
    if case=='lateral-clip':return ((1,-8,16,40,16,48),)
    return ((1,8,32,56,16,48),)
def selected(case,draw,corrected):
    return corrected and case!='hidden' and (draw==1 or case=='shared-both')
def normal(case,side,wanted):
    # Independently derive represented chart plane through endpoints.
    if case=='already-flat' or not wanted and case!='zero-authored':return (0.,0.,1.)
    run,rise=(2.25,1.) if case=='perspective-wedge' else (.75,.25 if case=='nonuniform-model' else .5)
    length=math.hypot(run,rise)
    return ((-1 if side==0 else 1)*rise/length,0.,run/length)
def direct(case,n,u,side):
    nl=max(0.,.6*n[0]+.8*n[2]); nv=max(.0001,n[2])
    a=list(BASE)
    if case in TEX:
        tex=[b/255 for b in RGB[1-side]]
        if case=='texture-srgb':tex=list(map(decode,tex))
        vc=(.5+.25*u,.875-.25*u,.625+.125*u)
        a=[a[i]*tex[i]*vc[i] for i in range(3)]
    vh=1.8/math.hypot(.6,1.8); nh=max(0.,min(1.,(.6*n[0]+1.8*n[2])/math.hypot(.6,1.8)))
    f=(.04+.96*(1.-vh)**5) if case=='ggx-wedge' else 0.
    a2=1/16; distrib=a2/(math.pi*(1+(a2-1)*nh**2)**2)
    g=lambda x:x/(x*(1-9/32)+9/32)
    ggx=f*distrib*g(nl)*g(nv)/max(.0001,4*nl*nv)
    return tuple(encode(2*nl*((1-f)*v/math.pi+ggx)) for v in a)
def sample(case,x,y,corrected):
    for draw,left,mid,right,top,bottom in bounds(case):
        if left<=x<right and top<=y<bottom:
            xc=x+.5; side=int(xc>=mid)
            fraction=(xc-left)/(mid-left) if side==0 else (right-xc)/(right-mid)
            u=(xc-left)/(right-left)
            n=normal(case,side,selected(case,draw,corrected))
            c=direct(case,n,u,side) if case in LIT else tuple(.5+.5*v for v in n)
            # Ordinary depth for identical positions, independent of normal policy.
            if case=='perspective-wedge':d=9/8-9/8*((1-fraction)/3+fraction/2)
            else:
                lift=0. if case=='already-flat' else .25 if case in ('shared-one','shared-both','nonuniform-model') else .5
                d=(3-lift*fraction)/8
            return (*map(byte,c),255),d,tuple(c) if case in LIT else ()
    return (0,0,0,255),1.,()
def frame(case,corrected):
    rgba=bytearray(); depths=bytearray(); margin=1.
    for y in range(64):
        for x in range(64):
            c,d,continuous=sample(case,x,y,corrected);rgba.extend(c);depths.extend(struct.pack('<f',d))
            for v in continuous:
                f=255*max(0,min(1,v)); margin=min(margin,abs((f-math.floor(f))-.5))
    return bytes(rgba),bytes(depths),margin
def plan():
    out={}; changed=[]; margin=1.
    for case in C:
        a,z,m=frame(case,False);b,q,n=frame(case,True); assert z==q
        margin=min(margin,m,n)
        diff=sum(i!=j for i,j in zip(struct.iter_unpack('4B',a),struct.iter_unpack('4B',b),strict=True))
        if diff:changed.append(case)
        expected_covered=0 if case=='reverse-culled' else 1280 if case=='lateral-clip' else 768 if case in ('shared-one','shared-both') else 1536
        assert sum(v[0]!=1. for v in struct.iter_unpack('<f',z))==expected_covered
        assert bool(diff)==(case not in NEUTRAL)
        out[case]={'oldColorSha256':H(a),'desiredColorSha256':H(b),'analyticDepthSha256':H(z),'coverage':expected_covered,'changedPixels':diff,'oldCenterLeft':list(a[4*(32*64+16):4*(32*64+17)]),'desiredCenterLeft':list(b[4*(32*64+16):4*(32*64+17)]),'oldCenterRight':list(a[4*(32*64+48):4*(32*64+49)]),'desiredCenterRight':list(b[4*(32*64+48):4*(32*64+49)])}
    assert margin>0.001,margin
    assert out['normal-wedge']['desiredCenterLeft']==[57,128,234,255] and out['normal-wedge']['desiredCenterRight']==[198,128,234,255]
    assert out['lit-wedge']['desiredCenterLeft']==[92,65,45,255] and out['lit-wedge']['desiredCenterRight']==[153,111,80,255]
    return {'schema':'tria-r96-indexed-flat-shading-analytic-v1','cases':list(C),'changed':changed,'neutral':sorted(NEUTRAL),'panels':out,'minLitHalfByteMargin':margin,'formula':'original index geometry, camera-facing face cross, independent plane slope and existing direct lighting; no new native actual'}
if __name__=='__main__':print(json.dumps(plan(),sort_keys=True,indent=2))
