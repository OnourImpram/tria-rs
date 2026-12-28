#!/usr/bin/env python3
"""Pure analytic native anisotropy-map oracle independent of Tria runtime."""
from math import atan2, cos, floor, sin, sqrt, pi
from struct import pack,unpack
CASES=('pattern','alpha-decoy','antipodal','near-center','zero-blue','zero-authored','hand-negative','turn-quarter','turn-negative','complementary','retained-complement','source-view','flip','uv-quarter','wrap','negative-tiny','perspective','perspective-complement','shared-ordinal','hidden','back','budget','physical-metal','legacy-ior','sun-directionals','no-light','unbound-coat','model-quarter')
PALETTE=((255,255,255,0),(255,0,255,255),(0,255,128,17),(128,255,255,37),(255,128,255,201),(127,127,64,127))
PERSPECTIVE=('perspective','perspective-complement')
UNCHANGED=('zero-authored','hidden','no-light')
F32=lambda x:unpack('<f',pack('<f',x))[0]
BASE=(F32(.45),F32(.23),F32(.12))
def dot(a,b):return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def unit(v):
 n=sqrt(dot(v,v));return tuple(x/n for x in v)
def address(x,n,mode):
 if mode=='repeat':x=x-floor(x)
 elif mode=='mirror':
  x=x-2*floor(x/2);x=x if x<=1 else 2-x
 else:x=max(0,min(1,x))
 return min(n-1,floor(x*n))
def texel(case,i):
 if case in PERSPECTIVE:return ((255,255,255,0),(255,0,128,255))[i]
 r,g,b,a=PALETTE[i]
 if case=='alpha-decoy':a=255-a
 if case=='antipodal':r,g=255-r,255-g
 if case=='near-center':r,g=((128,128),(128,127),(127,128),(127,127),(128,128),(127,127))[i]
 if case=='zero-blue':b=0
 return r,g,b,a
def factors(case,panel,x,y,mapped):
 a=0. if case=='zero-authored' or case=='unbound-coat' and panel==1 else .75
 t=pi/2 if case=='turn-quarter' else -pi/4 if case=='turn-negative' else 0.
 bound=mapped and case!='hidden' and not(case in ('shared-ordinal','unbound-coat') and panel==1)
 if not bound:return a,t
 if case in PERSPECTIVE:
  s=(x-24)/16;u=3*s/(5-2*s);v=(y-24)/16;w,hh=2,1
 else:
  u=(x-(8+24*panel))/24;v=(y-20)/24;w,hh=3,2
  if case in ('complementary','retained-complement'):v=1-v
  if case=='negative-tiny':u,v=-2.**-30,.25
 if case=='flip':u=1-u
 if case=='uv-quarter':u,v=1-v,u
 if case=='wrap':u,v=u+1,v+.5
 um='repeat' if case=='negative-tiny' else 'mirror' if case=='wrap' else 'clamp'
 vm='repeat' if case=='wrap' else 'clamp'
 r,g,b,_=texel(case,address(u,w,um)+w*address(v,hh,vm))
 return a*b/255,t+atan2(2*g-255,2*r-255)
def encoded(x):
 y=12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055
 return max(0,min(255,y*255))
def linear(case,panel,x,y,mapped):
 a,t=factors(case,panel,x,y,mapped)
 n=(0.,0.,1.);v=unit((1-x/32,y/32-1,1)) if case in PERSPECTIVE else n
 l=(12/25,16/25,3/5);hh=unit(tuple(a+b for a,b in zip(v,l)))
 nl=l[2];nv=v[2];nh=hh[2];vh=max(0,min(1,dot(v,hh)))
 if case=='no-light':return (0.,0.,0.)
 hand=-1 if case=='hand-negative' else 1
 tx,ty=cos(t),sin(t)*hand
 if case=='model-quarter':tx,ty=-ty,tx
 ax=(tx,ty,0.);bx=(-ty,tx,0.)
 if a:
  at=.25+.75*a*a;ab=.25;aa=at*ab
  f=(ab*dot(ax,hh),at*dot(bx,hh),aa*nh)
  D=aa*(aa/dot(f,f))**2/pi
  mask=lambda n,v:sqrt((at*dot(ax,v))**2+(ab*dot(bx,v))**2+n*n)
  S=D*.5/(nl*mask(nv,v)+nv*mask(nl,l))
 else:
  D=(1/16)/(pi*(nh*nh*(1/16-1)+1)**2);k=9/32
  geo=lambda x:x/(x*(1-k)+k)
  S=D*geo(nl)*geo(nv)/max(.0001,4*nl*nv)
 fp=(1-vh)**5
 if case=='unbound-coat' and panel==1:
  ca2=1/16;cd=nh*nh*(ca2-1)+1
  cc=.25*ca2/max(pi*cd*cd,1e-5)*(.04+.96*fp)*.25*pi*nl
  return cc,cc,cc
 metal=1. if case=='physical-metal' else F32(.8)
 spec=.5 if case=='legacy-ior' else 1.
 f0=(1. if case=='legacy-ior' else .04)*spec
 f90=1-(1-metal)*(1-spec)
 f=[(f0*(1-metal)+c*metal)*(1-fp)+f90*fp for c in BASE]
 light=(1.,.75,.5) if case=='sun-directionals' else ((45/32,)*3 if case in PERSPECTIVE else (1.,1.,1.))
 return tuple(((1-fx)*(1-metal)*c/pi+S*fx)*pi*nl*k for c,fx,k in zip(BASE,f,light))
def expected(case,mapped):
 out=bytearray();depth=[];min_margin=1.
 for yi in range(64):
  for xi in range(64):
   panel=int(xi>=32);x=xi+.5;y=yi+.5
   inside=(24<=xi<40 and 24<=yi<40) if case in PERSPECTIVE else (8<=xi<56 and 20<=yi<44 and(case!='back' or panel!=0))
   if not inside:out.extend((0,0,0,0));depth.append(1.);continue
   if case in PERSPECTIVE:panel=0
   codes=[encoded(q) for q in linear(case,panel,x,y,mapped)]
   min_margin=min(min_margin,*[abs(c-(floor(c)+.5)) for c in codes])
   out.extend([floor(c+.5) for c in codes]+[255]);depth.append(.5+.4*(x-24)/16 if case in PERSPECTIVE else .5)
 return bytes(out),depth,min_margin
def pure():
 rows=[]
 for c in CASES:
  a,z,sa=expected(c,False);b,w,sb=expected(c,True)
  assert z==w
  changed=sum(a[k:k+4]!=b[k:k+4] for k in range(0,len(a),4))
  assert (changed==0)==(c in UNCHANGED),c
  assert min(sa,sb)>0.001,c
  rows.append(dict(case=c,changedPixels=changed,minMargin=min(sa,sb)))
 return rows
if __name__=='__main__':
 import json
 print(json.dumps(pure(),sort_keys=True,indent=2))
