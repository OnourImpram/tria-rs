#!/usr/bin/env python3
"""Independent full-panel classic lighting prediction. Pure; no renderer execution."""
import hashlib,json,math,struct,sys
from pathlib import Path
CASES='lambert front-phong exponent-one exponent-32 exponent-128 tail-eight tail-32 tail-128 half-strength zero-strength signed-zero spec-only zero-f0-grazing grazing-lambert backlit horizon no-light tilted rotated nonuniform vertex-color ignored-pbr two-bindings hidden cap perspective sun-directionals unbound-legacy unbound-physical'.split()
BASE=(.25,.5,.125); COLOR=(.125,.25,.5); LIGHT=(.5,.25,.125)
def f32(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def unit(a):
 d=math.sqrt(sum(v*v for v in a));return [v/d for v in a]
def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def sat(x):return max(0.,min(1.,x))
def normal(c):
 a={'tilted':(.6,0.,.8),'rotated':(0.,.6,.8),'nonuniform':(.6,0.,.8),'unbound-legacy':(.6,0.,.8),'zero-f0-grazing':(.96,0.,.28),'grazing-lambert':(.96,0.,.28)}.get(c,(0.,0.,1.));return unit(tuple(map(f32,a)))
def lights(c):
 if c=='no-light':return []
 if c=='sun-directionals':return [((0,0,1),(.125,.25,.125)),((.6,0,.8),(.0625,.125,.03125)),((0,.6,.8),(.125,.03125,.0625))]
 d={'tail-eight':(.6,0,.8),'tail-32':(.6,0,.8),'tail-128':(.6,0,.8),'zero-f0-grazing':(.6,0,-.8),'grazing-lambert':(.6,0,-.8),'backlit':(0,0,-1),'horizon':(1,0,0),'tilted':(.6,0,.8),'nonuniform':(.6,0,.8),'unbound-legacy':(-.6,0,.8),'rotated':(0,.6,.8),'perspective':(.6,0,.8)}.get(c,(0,0,1));return [(d,tuple(x*(130/128 if c=='perspective' else 1.) for x in LIGHT))]
def profile(c,side):
 if c=='hidden' or (side==1 and c!='two-bindings'):return None
 if c in ('lambert','grazing-lambert') or side==1:return ('lambert',None,None,None)
 shininess={'exponent-one':1,'exponent-32':32,'tail-32':32,'exponent-128':128,'tail-128':128}.get(c,8)
 strength={'half-strength':.5,'zero-strength':0.,'signed-zero':-0.}.get(c,1.)
 return ('phong',(0,0,0) if c=='zero-f0-grazing' else COLOR,shininess,strength)
def linear(c,side,x,y,new):
 p=profile(c,side) if new else None
 if c=='unbound-physical' and side==1:return [.125,.25,.5]
 n=normal(c);v=unit((1-(x+.5)/32,(y+.5)/32-1,1)) if c=='perspective' else (0,0,1)
 a=(0.,)*3 if c=='spec-only' else BASE;rgb=[0.,0.,0.]
 for direction,i in lights(c):
  l=unit(tuple(map(f32,direction)));nl=sat(dot(n,l))
  if nl==0:continue
  if p is not None:
   b=[u/math.pi for u in a];kind,f0,sh,k=p
   if kind=='phong' and k!=0:
    h=unit([l[j]+v[j] for j in range(3)]);nh=sat(dot(n,h));vh=sat(dot(v,h));f=2**((-5.55473*vh-6.98316)*vh);d=(sh*.5+1)*nh**sh/math.pi
    b=[u+k*(q*(1-f)+f)*.25*d for q,u in zip(f0,b,strict=True)]
   terms=[j*nl*b[jj] for jj,j in enumerate(i)]
  elif side==1 and c=='unbound-legacy':
   band=math.floor(nl*4+.5)/4;terms=[j*band*u/math.pi for j,u in zip(i,a,strict=True)]
  else:
   r,ior,ss,sc=(.875,2,.5,(.25,.5,.75)) if c=='ignored-pbr' else (.5,1.5,1,(1,1,1))
   nv=max(dot(n,v),.0001);h=unit([l[j]+v[j] for j in range(3)]);nh=sat(dot(n,h));vh=sat(dot(v,h));a2=r**4
   dist=a2/(math.pi*(nh*nh*(a2-1)+1)**2);k=(r+1)**2/8;g=lambda z:z/(z*(1-k)+k);spec=dist*g(nl)*g(nv)/max(4*nl*nv,.0001);f0=((ior-1)/(ior+1))**2;ff=(1-vh)**5
   f=[min(1,f0*q)*ss for q in sc];f=[q+(ss-q)*ff for q in f];terms=[j*nl*((1-q)*u/math.pi+spec*q)for j,q,u in zip(i,f,a,strict=True)]
  rgb=[x+y for x,y in zip(rgb,terms,strict=True)]
 return rgb
def code(x):
 x=sat(x);v=(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)*255
 return math.floor(v+.5),abs(v-(math.floor(v)+.5))
def raw(c,new):
 rgba=bytearray(); depth=bytearray(); margin=1.;where=None
 for y in range(64):
  for x in range(64):
   half=4 if c=='perspective' else 8
   side=0 if 32-half<=y<32+half and 16-half<=x<16+half else 1 if 32-half<=y<32+half and 48-half<=x<48+half else None
   if side is None: rgba+=bytes([0,0,0,255]);depth+=struct.pack('<f',1.);continue
   rgb=linear(c,side,x,y,new);codes=[code(v) for v in rgb]
   for j,(_,m) in enumerate(codes):
    if m<margin:margin=m;where=[x,y,j,rgb[j]]
   rgba+=bytes([codes[0][0],codes[1][0],codes[2][0],255]);depth+=struct.pack('<f',.75 if c=='perspective' else .5)
 assert len(rgba)==len(depth)==16384
 return bytes(rgba),bytes(depth),margin,where
def H(b):return hashlib.sha256(b).hexdigest()
def expected():
 cases={};minimum=[1,None]
 for c in CASES:
  a,d,om,ow=raw(c,False);b,e,nm,nw=raw(c,True);assert d==e
  cases[c]={'oldRgba':H(a),'desiredRgba':H(b),'analyticDepth':H(d),'oldMidRGB':list(a[(32*64+16)*4:(32*64+16)*4+3]),'desiredMidRGB':list(b[(32*64+16)*4:(32*64+16)*4+3]),'oldMinMargin':om,'desiredMinMargin':nm,'oldMarginLocation':ow,'desiredMarginLocation':nw,'hasBaked':c!='perspective','changed':a!=b,'coverage':128 if c=='perspective' else 512}
  for tag,m,w in [('old',om,ow),('desired',nm,nw)]:
   if m<minimum[0]:minimum=[m,[c,tag,w]]
 return {'schema':'tria-r94-classic-direct-independent-oracle-v1','cases':cases,'minimumHalfCodeMargin':minimum,'size':[64,64],'depthTolerance':2e-6}
if __name__=='__main__':print(json.dumps(expected(),sort_keys=True,indent=2))
