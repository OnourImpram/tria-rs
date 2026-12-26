#!/usr/bin/env python3
"""R71 independent exact Fraction oracle for represented affine triangle fixtures.
No Rust runtime, no GPU and no external implementation used.
"""
import argparse, json, math, struct
from fractions import Fraction as F
V=lambda *x:tuple(F(v) for v in x)
sub=lambda a,b:tuple(x-y for x,y in zip(a,b))
dot=lambda a,b:sum(x*y for x,y in zip(a,b))
def point(tri,w):return tuple(sum(v[i]*t for v,t in zip(tri,w)) for i in range(3))
def candidate(tri,q,w):
 p=point(tri,w);r=sub(q,p);return (dot(r,r),p,w)
def closest_triangle(tri,q):
 # Independent Gram-system solution plus closed edges. Exact fractions;
 # no rounded distance comparison or numerical threshold.
 a,b,c=tri;u=sub(b,a);v=sub(c,a);w=sub(q,a)
 uu=dot(u,u);uv=dot(u,v);vv=dot(v,v);uw=dot(u,w);vw=dot(v,w)
 edges=[]
 for i,j in ((0,1),(1,2),(2,0)):
  edge=sub(tri[j],tri[i]);d=dot(edge,edge)
  t=min(F(1),max(F(0),dot(sub(q,tri[i]),edge)/d)) if d else F(0)
  weights=[F(0)]*3;weights[i]=1-t;weights[j]=t
  edges.append(candidate(tri,q,tuple(weights)))
 determinant=uu*vv-uv*uv
 if determinant:
  s=(uw*vv-vw*uv)/determinant;t=(vw*uu-uw*uv)/determinant
  if s>=0 and t>=0 and s+t<=1:edges.append(candidate(tri,q,(1-s-t,s,t)))
 return min(edges,key=lambda hit:hit[0])
def closest(tris,q):
 return min(((i,*closest_triangle(t,q)) for i,t in enumerate(tris)),key=lambda hit:hit[1])
def triangle_groups(vertices,order):return tuple(tuple(vertices[i] for i in order[j:j+3]) for j in range(0,len(order),3))
C=(V(1,-1,-1),V(1,1,-1),V(1,0,1),V(-1,2,-1),V(1,2,-1),V(0,2,1))
O=(0,1,2,3,4,5);R=(3,4,5,0,1,2);origin=V(0,0,0);bary=V(F(1,4),F(1,4),F(1,2))
scaled=lambda xyz:V(4*xyz[0],xyz[1],2*xyz[2])
reflected=lambda xyz:V(8+xyz[1],-3+4*xyz[0],1+2*xyz[2])
shear=lambda xyz:V(xyz[0]+2*xyz[1],xyz[1],xyz[2])
cases=[]
def check(label,vertices,order,q,expected):
 actual=closest(triangle_groups(vertices,order),q)
 assert actual==expected,(label,actual,expected)
 i,d,p,b=actual
 cases.append({'case':label,'triangle':i,'distance_squared':str(d),'position':[str(x) for x in p],'barycentric':[str(x) for x in b]})
 return actual
check('local',C,O,origin,(0,F(1),V(1,0,0),bary))
S=tuple(map(scaled,C));assert S==(V(4,-1,-2),V(4,1,-2),V(4,0,2),V(-4,2,-2),V(4,2,-2),V(0,2,2))
check('nonuniform',S,O,origin,(1,F(4),V(0,2,0),bary))
tie=tuple(V(2*x,y,z) for x,y,z in C)
check('tie-forward',tie,O,origin,(0,F(4),V(2,0,0),bary))
check('tie-reordered',tie,R,origin,(0,F(4),V(0,2,0),bary))
A=tuple(map(reflected,C));assert A==(V(7,1,-1),V(9,1,-1),V(8,1,3),V(10,-7,-1),V(10,1,-1),V(10,-3,3))
check('rotation-reflection-translation',A,O,V(8,-3,1),(1,F(4),V(10,-3,1),bary))
sheet=tuple(map(shear,(V(0,0,0),V(2,0,0),V(0,2,0))))
check('shear-face',sheet,(0,1,2),V(F(3,2),F(1,2),3),(0,F(9),V(F(3,2),F(1,2),0),V(F(1,2),F(1,4),F(1,4))))
check('collapsed-BC', (origin,origin,V(0,0,4)),(0,1,2),V(1,0,1),(0,F(1),V(0,0,1),V(0,F(3,4),F(1,4))))
check('collapsed-point',(origin,origin,origin),(0,1,2),origin,(0,F(0),origin,V(1,0,0)))
rational=(origin,V(49,0,0),V(0,49,0));q=V(1,1,0);rb=V(F(47,49),F(1,49),F(1,49))
check('rational-zero',rational,(0,1,2),q,(0,F(0),q,rb));check('rational-reverse',rational,(0,2,1),q,(0,F(0),q,rb))
e=F(1,2**23);check('rational-adjacent',rational,(0,1,2),V(1,1,e),(0,e*e,q,rb))
def below32(value):
 n=int.from_bytes(struct.pack('<f',value),'little');return F(struct.unpack('<f',(n-1).to_bytes(4,'little'))[0])
for radius in (1.,2.,3.,float(e)):
 assert below32(radius)**2<F(radius)**2
out=F(struct.unpack('<f',(int.from_bytes(struct.pack('<f',49.),'little')+1).to_bytes(4,'little'))[0]);assert closest(triangle_groups(rational,(0,1,2)),V(out,0,0))[1]>0
largest=F(struct.unpack('<f',(0x7f7fffff).to_bytes(4,'little'))[0]);assert math.isfinite(float(largest));assert F(2)*largest>largest
try:struct.pack('<f',float(F(2)*largest));raise AssertionError('expected represented overflow')
except OverflowError:pass
assert closest(triangle_groups((V(0,-1,-1),V(0,1,-1),V(0,0,1)),(0,1,2)),origin)==(0,F(0),origin,bary)
out={'classification':'independent_exact_fraction_oracle_pass_no_native_runtime','cases':cases,'strict_controls':{'inclusive_radii_squared':[str(F(r)**2) for r in (1.,2.,3.,float(e))],'one_ulp_below_squared':[str(below32(r)**2) for r in (1.,2.,3.,float(e))],'outside_rational_positive':True,'finite_referenced_transform_overflow':True,'unused_overflow_excluded_from_surface':True},'scope':'Only the static represented transformed triangle fixtures; no broad world BVH, pose, GPU, or exact real-arithmetic claim.'}
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);a=p.parse_args()
with open(a.out,'w') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
