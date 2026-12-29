#!/usr/bin/env python3
"""Independent R92 full attachment and represented chart oracle; no Rust execution."""
import argparse, functools, hashlib, json, math, struct
from pathlib import Path
CASES="diffuse-chart diffuse-quarter diffuse-half diffuse-three-quarter neutral-zero-strength neutral-white zero-red decoys complementary retained-complement flip quarter-turn wrap negative-tiny-repeat negative-tiny-mirror shared-ordinal hidden back budget perspective perspective-complement spec-front-smooth spec-mid-smooth spec-grazing-smooth spec-front-rough spec-grazing-rough spec-zero spec-unoccluded mixed direct-only emission-only diffuse-direct no-light hdr-constant".split()
RED=[0,85,170,255,170,85]
def f32(x):return struct.unpack("<f",struct.pack("<f",x))[0]
def persp(c):return c in ("perspective","perspective-complement")
def metal_only(c):return c.startswith("spec-") or c=="hdr-constant"
def red(c,i):
 if c in ("neutral-white","spec-unoccluded"):return 255
 if c in ("diffuse-quarter","diffuse-half","diffuse-three-quarter","zero-red","spec-zero","mixed","direct-only","emission-only","diffuse-direct","no-light") or metal_only(c):return 0
 return [85,170][i]if persp(c)else RED[i]
def strength(c):
 if c in ("diffuse-quarter","spec-front-smooth","spec-mid-smooth","spec-grazing-smooth","spec-front-rough","spec-grazing-rough","mixed","hdr-constant","diffuse-direct"):return .75
 return {"diffuse-half":.5,"diffuse-three-quarter":.25,"neutral-zero-strength":0}.get(c,1.)
def idx(q,n,mode):
 if mode=="repeat":q=q-math.floor(q)
 elif mode=="mirror":r=q-2*math.floor(q/2);q=min(r,2-r)
 else:q=min(1,max(0,q))
 return min(n-1,int(q*n))
def ao(c,p,x,y):
 if persp(c):s=(x-24)/16;u=3*s/(5-2*s);v=.5
 elif c in ("negative-tiny-repeat","negative-tiny-mirror"):u=-2**-30;v=.25
 else:u=(x-8-24*p)/24;v=(y-20)/24
 if c in ("complementary","retained-complement","flip"):u=1-u
 elif c=="quarter-turn":u,v=1-v,u
 elif c=="wrap":u+=.5;v+=.5
 mode="repeat"if c in ("wrap","negative-tiny-repeat")else"mirror"if c=="negative-tiny-mirror"else"clamp"
 w,h=(2,1)if persp(c)else(3,2)
 return 1+strength(c)*(red(c,idx(u,w,mode)+w*idx(v,h,"repeat"if c=="wrap"else"clamp"))/255-1)
def mat(c):
 al=(.25,.5,.75)if metal_only(c)or c=="mixed"else(.875,.5,.125)
 metal=1. if metal_only(c)else .25 if c=="mixed"else 0.
 rough=f32(.75 if c.endswith("-rough")else .045 if metal_only(c)else .5)
 spec=1. if metal_only(c)or c=="mixed"else 0.
 return al,metal,rough,spec
def nv(c):return .8 if c=="spec-mid-smooth"else .28 if c in ("spec-grazing-smooth","spec-grazing-rough")else 1.
def radiance(c):return (1.,.75,.5)if metal_only(c)or c=="mixed"else(0.,0.,0.)
def sh(c):return (0.,0.,0.)if metal_only(c)or c in ("direct-only","emission-only","no-light")else(2.,1.,.5)
def light(c):return .25 if c in ("direct-only","diffuse-direct")else 0.
def emission(c):return (.0625,.125,.25)if c in ("emission-only","diffuse-direct")else(0.,0.,0.)
def multi(v,a):
 if v in (0.,1.):return v
 return min(1,max(v,((v*(2.0404*a-.3324)+(.6417-4.7951*a))*v+(2.7552*a+.6903))*v))
def sv(n,a,r):
 if a in (0.,1.):return a
 return min(1,max(0,(n+a)**math.exp2(-16*r-1)-1+a))
@functools.lru_cache(maxsize=None)
def integrate(row,col):
 r=max((row+.5)/64,.02);v=max((col+.5)/64,.01);x=math.sqrt(1-v*v);k=r*r*.5
 def openness(t):return t/max(t*(1-k)+k,1e-5)
 result=[0.,0.]
 for j in range(64):
  # Flip the six-bit binary word; independent implementation of radical inverse.
  q=int(f"{j:06b}"[::-1],2)/64
  z2=max(0,(1-q)/(1+(r**4-1)*q));z=math.sqrt(z2)
  hx=math.cos(math.tau*j/64)*math.sqrt(max(0,1-z2));vh=max(0,x*hx+v*z);nl=2*vh*z-v
  if nl>0:
   w=openness(v)*openness(nl)*vh/max(z*v,1e-5);g=(1-vh)**5
   result[0]+=(1-g)*w/64;result[1]+=g*w/64
 return result
@functools.lru_cache(maxsize=None)
def split(n,r):
 def loc(t):
  p=max(0,min(63,t*64-.5));k=min(int(p),62);return k,p-k
 x,a=loc(n);y,b=loc(r)
 corners=[integrate(y,x),integrate(y,x+1),integrate(y+1,x),integrate(y+1,x+1)]
 return [sum(q[i]*w for q,w in zip(corners,[(1-a)*(1-b),a*(1-b),(1-a)*b,a*b]))for i in range(2)]
def linear(c,p,x,y,want):
 v=nv(c);al,m,r,s=mat(c);a=ao(c,p,x,y);f90=s*(1-m)+m
 t,z=split(v,r)if s or m else(0,0);g=(1-v)**5
 enable=want and c!="hidden" and (c!="shared-ordinal"or p==0)
 out=[]
 for i,rho in enumerate(al):
  f0=.04*s*(1-m)+rho*m;f=f0+(max(f90*(1-r),f0)-f0)*g
  di=(1-f)*(1-m)*sh(c)[i]*.282095*rho;sp=radiance(c)[i]*(f*t+f90*z)
  out.append((di*multi(a,rho*(1-m))+sp*multi(sv(v,a,r),f0)if enable else(di+sp)*a)+rho*light(c)+emission(c)[i])
 return out
def code(c):
 s=min(1,max(0,12.92*c if c<=.0031308 else 1.055*c**(1/2.4)-.055))*255
 return math.floor(s+.5),abs(s-math.floor(s)-.5)
def chart(c,want):
 out=[];depth=[];margin=1.
 for y in range(64):
  for x in range(64):
   p=int(x>=32)
   hit=24<=x<40 and 24<=y<40 if persp(c)else 8<=x<56 and 20<=y<44 and (c!="back"or p!=0)
   if hit:
    rgb=[code(v)for v in linear(c,p,x+.5,y+.5,want)]
    out.extend([*(v for v,_ in rgb),255]);margin=min(margin,*(q for _,q in rgb))
    depth.append(.5+.4*(x+.5-24)/16 if persp(c)else .5)
   else:out.extend([0]*4);depth.append(1.)
 return bytes(out),depth,margin
H=lambda b:hashlib.sha256(b).hexdigest()
def model():
 out={}
 for c in CASES:
  old,d,m=chart(c,False);new,e,n=chart(c,True);assert d==e
  out[c]={"old":H(old),"new":H(new),"changed":old!=new,"baked":not persp(c),"physicalBaked":c in ("diffuse-quarter","spec-grazing-smooth"),"margin":min(m,n),"depth":"analytic-perspective" if persp(c)else H(b"".join(struct.pack("<f",v)for v in d))}
 return out

INVALID="ordinal duplicate budget no-source source-srgb source-filter source-mips source-cpu-mip source-cpu-nearest source-compressed hidden-source zero-strength-source metal-source missing-complement transform-nan transform-inf transform-scale-bound transform-offset-bound primary-domain complement-domain retained-domain double legacy-unlit unlit toon normal depth matcap blend mask alpha transmission anisotropy sheen clearcoat iridescence ior-sentinel emission-over-limit base-texture normal-texture mr-texture emissive-texture matcap-texture selected caster lines points morph skin reflected vertex-alpha vertex-color hidden-surface normal-transform strength hidden-strength combined-camera jitter no-ibl tonemap exposure bloom fxaa ambient hemisphere environment-sh point fog too-many-lights sun-over-limit radiance-over-limit radiance-overflow ibl-intensity ibl-map-range ibl-sh-range ibl-product-range hdr-range hdr-budget ibl-nan camera camera-precedence later-nonuniform".split()
SENT_RGBA=bytes([37,19,71,43])*4096
SENT_DEPTH=struct.pack("<I",0x7fc02345)*4096
def no_ibl():
 out=[]
 for y in range(64):
  for x in range(64):
   if 8<=x<56 and 20<=y<44:
    a=ao("diffuse-chart",int(x>=32),x+.5,y+.5)
    out.extend([*(code(r*.25*a)[0]for r in (.875,.5,.125)),255])
   else:out.extend([0]*4)
 return bytes(out)
def labels(desired):
 if desired:
  rows=["desired-"+c for c in CASES]+["desired-empty","desired-reuse-no-ibl","desired-workers-zero","desired-workers-max"]+["invalid-"+n for n in INVALID]
 else:
  rows=["legacy-"+c for c in CASES]+["legacy-baked-"+c for c in CASES if not persp(c)]+["legacy-physical-baked-"+c for c in CASES if c in ("diffuse-quarter","spec-grazing-smooth")]+["legacy-no-ibl","legacy-invalid-camera"]
 assert len(rows)==len(set(rows))==(120 if desired else 70)
 return rows
def collect(root,desired):
 names=labels(desired);raw={}
 for p in ("debug","release"):
  f=root/p;want={f"{n}-w{w}.{e}"for n in names for w in (1,4)for e in ("rgba","depth")}
  assert {p.name for p in f.iterdir()}==want and all(p.is_file()and not p.is_symlink()for p in f.iterdir())
  for n in want:
   b=(f/n).read_bytes();assert len(b)==16384,(n,len(b));raw[p+"/"+n]=b
 for n in names:
  for e in ("rgba","depth"):
   a=[raw[f"{p}/{n}-w{w}.{e}"]for p in ("debug","release")for w in (1,4)]
   assert all(v==a[0]for v in a),n
 assert len(raw)==(960 if desired else 560)
 return raw
def self_test():
 m=model()
 assert len(m)==34 and sum(v["changed"]for v in m.values())==24 and sum(v["baked"]for v in m.values())==32 and sum(v["physicalBaked"]for v in m.values())==2
 assert min(r["margin"]for r in m.values())>.006
 assert {n for n,v in m.items()if not v["changed"]}=={"neutral-zero-strength","neutral-white","zero-red","hidden","negative-tiny-mirror","spec-zero","spec-unoccluded","direct-only","emission-only","no-light"}
 assert m["diffuse-chart"]["new"]==m["decoys"]["new"]==m["budget"]["new"]
 assert m["complementary"]["new"]==m["retained-complement"]["new"]==m["flip"]["new"]
 assert m["perspective"]["new"]==m["perspective-complement"]["new"]
 assert m["spec-front-smooth"]["new"]==m["hdr-constant"]["new"]
 assert len(INVALID)==len(set(INVALID))==82
 verify_pixel=lambda c,corrected:list(chart(c,corrected)[0][(24*64+12)*4:(24*64+12)*4+4])
 assert verify_pixel("diffuse-quarter",False)==[98,53,14,255]and verify_pixel("diffuse-quarter",True)==[145,69,15,255]
 assert verify_pixel("spec-grazing-smooth",False)==[99,99,90,255]and verify_pixel("spec-grazing-smooth",True)==[63,76,79,255]
 return m
def verify(primary,desired=None):
 m=self_test();a=collect(primary,False);b=collect(desired,True)if desired is not None else None
 depthmax=0
 for p in ("debug","release"):
  for w in (1,4):
   def get(ds,n,e="rgba"):return ds[f"{p}/{n}-w{w}.{e}"]
   for c in CASES:
    old,d,_=chart(c,False);new,e,_=chart(c,True);assert d==e and get(a,"legacy-"+c)==old,c
    z=get(a,"legacy-"+c,"depth")
    if persp(c):
     diff=max(abs(v-t)for v,t in zip(struct.unpack("<4096f",z),d));assert diff<2e-7,c;depthmax=max(depthmax,diff)
    else:assert z==b"".join(struct.pack("<f",v)for v in d),c
    if m[c]["baked"]:assert get(a,"legacy-baked-"+c)==new and get(a,"legacy-baked-"+c,"depth")==z,c
    if m[c]["physicalBaked"]:assert get(a,"legacy-physical-baked-"+c)==new and get(a,"legacy-physical-baked-"+c,"depth")==z,c
    if b is not None:
     assert get(b,"desired-"+c)==new and get(b,"desired-"+c,"depth")==z,c
     assert (old!=new)==m[c]["changed"]
   assert get(a,"legacy-no-ibl")==no_ibl()and get(a,"legacy-no-ibl","depth")==get(a,"legacy-diffuse-chart","depth")
   assert get(a,"legacy-invalid-camera")==SENT_RGBA and get(a,"legacy-invalid-camera","depth")==SENT_DEPTH
   if b is not None:
    for n,k in (("desired-empty","legacy-diffuse-chart"),("desired-reuse-no-ibl","legacy-no-ibl")):
     for e in ("rgba","depth"):assert get(b,n,e)==get(a,k,e),n
    for n in ("desired-workers-zero","desired-workers-max","invalid-later-nonuniform"):
     for e in ("rgba","depth"):assert get(b,n,e)==get(b,"desired-diffuse-chart",e),n
    for n in INVALID:
     if n!="later-nonuniform":assert get(b,"invalid-"+n)==SENT_RGBA and get(b,"invalid-"+n,"depth")==SENT_DEPTH,n
 return {"schema":"tria-r92-ibl-occlusion-raw-v1","actualOldRaw":len(a),"actualDesiredRaw":len(b or {}),"allActualProfilesWorkersExact":True,"analyticModel":m,"actualPerspectiveDepthMax":depthmax,
         "actualOldRawSha256":{n:H(v)for n,v in sorted(a.items())},"actualDesiredRawSha256":{n:H(v)for n,v in sorted((b or {}).items())}}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--primary",type=Path);p.add_argument("--desired",type=Path);a=p.parse_args()
 if a.self_test:print(json.dumps(self_test(),sort_keys=True,indent=2))
 else:
  assert a.primary
  print(json.dumps(verify(a.primary,a.desired),sort_keys=True,indent=2))
