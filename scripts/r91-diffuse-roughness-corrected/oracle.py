#!/usr/bin/env python3
"""Prospective pure independent R91 direct diffuse-lobe image and code-margin oracle."""
import argparse, hashlib, json, math, struct
from pathlib import Path
CASES="chart front negative-s scalar-zero scalar-negative-zero scalar-quarter scalar-half scalar-three-quarter scalar-one scalar-tiny scalar-epsilon scalar-above-epsilon red-zero fractional decoys complementary retained-complement source-view flip quarter-turn wrap negative-tiny-repeat negative-tiny-mirror perspective perspective-complement shared-ordinal hidden back budget nonzero-spec full-metal spec-only spec-wide no-light sun-directionals unbound-coat".split()
RED=[0,85,170,255,170,85];PI=math.pi
def f32(x):return struct.unpack("<f",struct.pack("<f",x))[0]
EPS=f32(1e-7);EPS_NEXT=struct.unpack("<f",struct.pack("<I",struct.unpack("<I",struct.pack("<f",EPS))[0]+1))[0]
SCALE=1.
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def norm(v):n=math.sqrt(dot(v,v));return tuple(x/n for x in v)
def color_code(c):
 s=min(1.,max(0.,12.92*c if c<=.0031308 else 1.055*c**(1/2.4)-.055))*255
 return math.floor(s+.5),abs(s-math.floor(s)-.5)
def mapped(case,p):return case!="hidden" and (p==0 or case not in ("shared-ordinal","unbound-coat"))
def persp(case):return case in ("perspective","perspective-complement")
def index(x,count,mode):
 if mode=="repeat":u=x-math.floor(x)
 elif mode=="mirror":
  z=x-2*math.floor(x/2);u=min(z,2-z)
 else:u=min(1,max(0,x))
 return min(count-1,int(u*count))
scalar={"scalar-zero":0.,"scalar-negative-zero":-0.,"scalar-quarter":.25,"scalar-half":.5,"scalar-three-quarter":.75,"scalar-one":1.,"scalar-tiny":2**-30,"scalar-epsilon":EPS,"scalar-above-epsilon":EPS_NEXT}
def rough(case,p,x,y):
 if case in scalar:return scalar[case]
 if case in ("negative-tiny-repeat","negative-tiny-mirror"):u=-2**-30;v=.25
 elif persp(case):s=(x-24)/16;u=3*s/(5-2*s);v=.5
 else:u=(x-(8+24*p))/24;v=(y-20)/24
 if case in ("complementary","retained-complement","flip"):u=1-u
 if case=="quarter-turn":u,v=1-v,u
 if case=="wrap":u+=.5;v+=.5
 mode="repeat"if case in ("wrap","negative-tiny-repeat")else "mirror"if case=="negative-tiny-mirror"else "clamp"
 w,h=(2,1)if persp(case)else(3,2)
 channel=0 if case=="red-zero"else ([0,255]if persp(case)else RED)[index(u,w,mode)+w*index(v,h,"repeat"if case=="wrap"else"clamp")]
 return (.75 if case=="fractional"else 1.)*channel/255
def material(case,p):
 if case=="unbound-coat"and p==1:return (0,0,0),0,.5,0,.25
 if case=="full-metal":return (1/16,1/32,1/64),1,.5,1,0
 if case in ("spec-only","spec-wide"):return (0,0,0),0,(.75 if case=="spec-wide"else .5),1,0
 if case=="nonzero-spec":return (.25,.125,.0625),.125,.5,1,0
 return (.5,.25,.125),0,.5,0,0
def lobe(rho,r,nl,nv,lv,explicit):
 s=lv-nl*nv; a=1/(1+(.5-2/(3*PI))*r)
 if explicit:
  if r<=1e-7:return rho/PI
  q=s/max(nl,nv,1e-7)if s>0 else s
  def d(mu):
   m=1-mu
   return a*(1+r*m*(.0571085289+m*(.491881867+m*(-.332181442+m*.0714429953))))
  av=a*(1+(2/3-28/(15*PI))*r)
  multi=rho*rho*av/max(1e-7,1-rho*(1-av))*max(1e-7,1-d(nv))*max(1e-7,1-d(nl))/max(1e-7,1-av)/PI
  return rho*a*(1+r*q)/PI+multi
 q=s/max(nl,nv,1e-4)if s>0 else s
 return rho*(a*(1+r*q)/PI+rho*(1-a)*.35/PI)
def linear(case,p,x,y,bound):
 n=(0,0,1)if case in ("front","full-metal","spec-only","spec-wide","nonzero-spec","perspective","perspective-complement")or(case=="unbound-coat"and p==1)else(.6,0,.8)
 v=norm((1-x/32,y/32-1,1))if persp(case)else(0,0,1)
 l=(.8,0,.6)if case=="negative-s"else(0,0,1)
 nl=max(0,min(1,dot(n,l)));nv=max(.0001,min(1,dot(n,v)));lv=dot(l,v)
 h=norm(tuple(a+b for a,b in zip(l,v)));nh=max(0,min(1,dot(n,h)));vh=max(0,min(1,dot(v,h)))
 albedo,metal,r,spec,coat=material(case,p)
 a2=r**4;k=(r+1)**2/8;d=a2/(PI*(nh*nh*(a2-1)+1)**2);g=nl/(nl*(1-k)+k)*nv/(nv*(1-k)+k);ss=d*g/max(.0001,4*nl*nv)
 f90=spec*(1-metal)+metal
 explicit=bound and mapped(case,p);rd=rough(case,p,x,y)if explicit else r
 light=tuple(PI*x*SCALE if persp(case)else PI*x for x in ((0,0,0)if case=="no-light"else(1.,.75,.5)if case=="sun-directionals"else(1.,1.,1.)))
 out=[]
 for j,rho in enumerate(albedo):
  f0=.04*spec*(1-metal)+rho*metal
  f=f0+(f90-f0)*(1-vh)**5
  diffuse=lobe(rho,rd,nl,nv,lv,explicit)*(1-metal)*(1-f if explicit else 1)
  coat_f=.04+.96*(1-vh)**5;cc=coat*(1/16)/max(1e-5,PI*(nh*nh*(1/16-1)+1)**2)*coat_f*.25
  out.append(((diffuse+ss*f)*(1-coat*coat_f)+cc)*nl*light[j])
 return out
def pixel(case,x,y,bound):
 p=int(x>=32)
 inside=24<=x<40 and 24<=y<40 if persp(case)else 8<=x<56 and 20<=y<44 and (case!="back"or p==1)
 if not inside:return bytes(4),1.,.5
 v=[color_code(c)for c in linear(case,p,x+.5,y+.5,bound)]
 return bytes([*(k for k,_ in v),255]), (.5+.4*(x+.5-24)/16 if persp(case)else .5),min(m for _,m in v)
def chart(case,bound):
 data=[];depth=[];margin=1
 for y in range(64):
  for x in range(64):
   p,z,m=pixel(case,x,y,bound);data.append(p);depth.append(z);margin=min(margin,m)
 return b"".join(data),depth,margin
def self_test():
 rows={}
 for case in CASES:
  a,d,m=chart(case,False);b,e,n=chart(case,True);assert d==e
  rows[case]={"old":hashlib.sha256(a).hexdigest(),"new":hashlib.sha256(b).hexdigest(),"changed":a!=b,"baked":not persp(case),"margin":min(m,n),"depth":hashlib.sha256(b"".join(struct.pack("<f",x)for x in d)).hexdigest() if not persp(case)else "analytic-perspective"}
 return rows

INVALID=["ordinal","duplicate","budget","scalar-negative","scalar-over-one","scalar-nan","scalar-pos-inf","scalar-neg-inf","scalar-max","scalar-negative-tiny","hidden-scalar","source-srgb","source-filter","source-mips","source-cpu-mip","source-cpu-nearest","source-compressed","hidden-source","zero-source","full-metal-source","missing-complement","transform-nan","transform-inf","transform-scale-bound","transform-offset-bound","complement-domain","primary-domain","retained-domain","standard","double","legacy-unlit","unlit","toon","normal","depth","matcap","blend","mask","alpha","transmission","anisotropy","sheen","clearcoat","iridescence","emissive","ior-sentinel","base-texture","normal-texture","mr-texture","ao-texture","emissive-texture","matcap-texture","selected","caster","lines","points","morph","skin","reflected","hidden-standard","normal-transform","material-roughness","combined-camera","jitter","tonemap","exposure","bloom","fxaa","ambient","hemisphere","environment-sh","ibl","point","fog","too-many-lights","radiance-overflow","sun-over-limit","radiance-over-limit","camera","camera-precedence","later-nonuniform"]
SENT_RGBA=bytes((37,19,71,43))*4096
SENT_DEPTH=struct.pack("<I",0x7fc02345)*4096
H=lambda b:hashlib.sha256(b).hexdigest()
def labels(desired):
 if desired:
  q=["desired-"+n for n in CASES]+["desired-empty","desired-reuse-ordinary-ibl","desired-workers-zero","desired-workers-max"]+["invalid-"+n for n in INVALID]
 else:
  q=["legacy-"+n for n in CASES]+["legacy-baked-"+n for n in CASES if not persp(n)]+["legacy-standard-lambert","legacy-ordinary-ibl","legacy-invalid-camera"]
 assert len(q)==len(set(q))==(121 if desired else 73)
 return q
def collect(root,desired):
 names=labels(desired);raw={}
 for p in ("debug","release"):
  f=root/p;want={f"{n}-w{w}.{e}"for n in names for w in (1,4)for e in ("rgba","depth")}
  assert {p.name for p in f.iterdir()}==want and all(p.is_file() and not p.is_symlink()for p in f.iterdir())
  for n in want:
   b=(f/n).read_bytes();assert len(b)==16384,(n,len(b));raw[p+"/"+n]=b
 for n in names:
  for e in ("rgba","depth"):
   v=[raw[f"{p}/{n}-w{w}.{e}"]for p in ("debug","release")for w in (1,4)]
   assert all(x==v[0]for x in v),n
 assert len(raw)==(968 if desired else 584)
 return raw
def verify(primary,desired=None):
 model=self_test()
 assert len(model)==36 and sum(x["changed"]for x in model.values())==31 and sum(x["baked"]for x in model.values())==34
 assert {n for n,r in model.items()if not r["changed"]}=={"full-metal","hidden","no-light","spec-only","spec-wide"}
 assert min(x["margin"]for x in model.values())>.001
 assert len(INVALID)==len(set(INVALID))==81
 for k in ("decoys","source-view","budget"):assert model[k]["new"]==model["chart"]["new"]
 for k in ("scalar-negative-zero","scalar-tiny","scalar-epsilon","scalar-above-epsilon","red-zero"):assert model[k]["new"]==model["scalar-zero"]["new"]
 assert model["spec-only"]["new"]!=model["spec-wide"]["new"]
 a=collect(primary,False);b=collect(desired,True) if desired is not None else None
 for p in ("debug","release"):
  for w in (1,4):
   def get(ds,n,e="rgba"):return ds[f"{p}/{n}-w{w}.{e}"]
   for n in CASES:
    old,d,_=chart(n,False);new,other,_=chart(n,True);assert d==other
    depth=get(a,"legacy-"+n,"depth");assert get(a,"legacy-"+n)==old,n
    if persp(n):
     actual=struct.unpack("<4096f",depth)
     assert all(abs(z-want)<2e-7 for z,want in zip(actual,d)),n
    else:assert depth==b"".join(struct.pack("<f",x)for x in d),n
    if model[n]["baked"]:assert get(a,"legacy-baked-"+n)==new and get(a,"legacy-baked-"+n,"depth")==depth,n
    if b:
     assert get(b,"desired-"+n)==new and get(b,"desired-"+n,"depth")==depth,n
     assert (old!=new)==model[n]["changed"]
   std=get(a,"legacy-standard-lambert")
   assert H(std)==model["scalar-zero"]["new"] and get(a,"legacy-standard-lambert","depth")==get(a,"legacy-scalar-zero","depth")
   ibl=get(a,"legacy-ordinary-ibl")
   assert H(ibl)!=model["chart"]["old"] and get(a,"legacy-ordinary-ibl","depth")==get(a,"legacy-chart","depth")
   assert get(a,"legacy-invalid-camera")==SENT_RGBA and get(a,"legacy-invalid-camera","depth")==SENT_DEPTH
   if b:
    for n,k in (("desired-empty","legacy-chart"),("desired-reuse-ordinary-ibl","legacy-ordinary-ibl")):
     for e in ("rgba","depth"):assert get(b,n,e)==get(a,k,e),n
    for n in ("desired-workers-zero","desired-workers-max","invalid-later-nonuniform"):
     for e in ("rgba","depth"):assert get(b,n,e)==get(b,"desired-chart",e),n
    for n in INVALID:
     if n=="later-nonuniform":continue
     assert get(b,"invalid-"+n)==SENT_RGBA and get(b,"invalid-"+n,"depth")==SENT_DEPTH,n
 return {"schema":"tria-r91-diffuse-roughness-raw-v1","actualOldRaw":len(a),"actualDesiredRaw":len(b or {}),"allActualProfilesWorkersExact":True,
         "analyticModel":model,"actualOldRawSha256":{n:H(v)for n,v in sorted(a.items())},
         "actualDesiredRawSha256":{n:H(v)for n,v in sorted((b or {}).items())}}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");p.add_argument("--primary",type=Path);p.add_argument("--desired",type=Path);a=p.parse_args()
 if a.self_test:
  rows=self_test();assert len(rows)==36 and sum(x["changed"]for x in rows.values())==31 and sum(x["baked"]for x in rows.values())==34 and min(x["margin"]for x in rows.values())>.001
  assert len(labels(False))==73 and len(labels(True))==121
  assert [list(pixel(k,12,24,True)[0])for k in ("scalar-zero","scalar-quarter","scalar-half","scalar-three-quarter","scalar-one")]==[[170,124,89,255],[175,127,91,255],[180,129,93,255],[183,131,94,255],[187,133,95,255]]
  print(json.dumps(rows,sort_keys=True,indent=2))
 else:
  assert a.primary
  print(json.dumps(verify(a.primary,a.desired),sort_keys=True,indent=2))
