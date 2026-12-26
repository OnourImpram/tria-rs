#!/usr/bin/env python3
"""Independent exact Fraction supporting-plane certificates, no native runtime."""
import argparse, fractions, json, pathlib, struct
F=fractions.Fraction
def v(*a): return tuple(F(x) for x in a)
def add(a,b): return tuple(x+y for x,y in zip(a,b))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def mul(a,k): return tuple(x*k for x in a)
def dot(a,b): return sum((x*y for x,y in zip(a,b)),F(0))
def sq(a): return dot(a,a)
def frac(s): return str(F(s))
def word(v):
 b=struct.pack('>f',float(v));assert F(struct.unpack('>f',b)[0])==v
 return b.hex()
def radius(bits):return F(struct.unpack('>f',bytes.fromhex(bits))[0])
def wordvec(x):return ','.join(word(a) for a in x)
A=v(0,0,0);B=v(4,0,0);C=v(0,4,0);TRI=(A,B,C)
def verify(pair,t,w,r):
 s,e=pair;assert 0<=t<=1
 c=add(s,mul(sub(e,s),t));assert w[2]==0 and min(w[:2])>=0 and w[0]+w[1]<=4
 d=sub(c,w)
 # Global certificate: each segment endpoint is on the non-decreasing
 # residual side and each triangle vertex on the non-increasing side.
 # Convex linearity extends both inequalities to every point of each set.
 seg=[dot(d,sub(p,c)) for p in pair]
 tri=[dot(d,sub(p,w)) for p in TRI]
 assert min(seg)>=0 and max(tri)<=0
 dist2=sq(d)
 return dict(parameter=frac(t),center=list(map(frac,c)),surface=list(map(frac,w)),closestSquared=frac(dist2),radiusSquared=frac(r*r),segmentSupport=list(map(frac,seg)),triangleSupport=list(map(frac,tri)),hit=dist2<=r*r)
def point_distance2(p):
 # Exact independent point-vs-XY simplex closed-boundary search, only
 # used to demonstrate legacy endpoint insufficiency, not a swept search.
 candidates=[]
 if p[0]>=0 and p[1]>=0 and p[0]+p[1]<=4:
  candidates.append(sq(sub(p,(p[0],p[1],F(0)))))
 for u,w in ((A,B),(B,C),(C,A)):
  d=sub(w,u);t=max(F(0),min(F(1),dot(sub(p,u),d)/sq(d)))
  candidates.append(sq(sub(p,add(u,mul(d,t)))))
 return min(candidates)
def center_segment_intersects(pair):
 s,e=pair;assert s[2]!=0 or e[2]!=0
 if s[2]==e[2]:return False
 t=-s[2]/(e[2]-s[2])
 if not 0<=t<=1:return False
 p=add(s,mul(sub(e,s),t));return p[0]>=0 and p[1]>=0 and p[0]+p[1]<=4
def main():
 rows={}
 def item(label,s,e,t,w,rb,expected2):
  p=(s,e);r=radius(rb);cert=verify(p,F(t),w,r)
  assert cert['closestSquared']==frac(expected2)
  # Same certificate valid when endpoints are reversed.
  rev=verify((e,s),1-F(t),w,r)
  assert rev['center']==cert['center'] and rev['closestSquared']==cert['closestSquared']
  marker=f"case={label} start={wordvec(s)} end={wordvec(e)} radius={rb} hit={str(cert['hit']).lower()}"
  rows[label]={**cert,'startWords':wordvec(s),'endWords':wordvec(e),'radiusWord':rb,'markerSuffix':marker}
 def series(stem,s,e,t,w,rad,expected2):
  names=[stem+'-radius-ulp-below',stem+'-tangent',stem+'-radius-ulp-above']
  if stem=='corner':names[1]='corner-rational-tangent'
  for n,b in zip(names,rad):item(n,s,e,t,w,b,expected2)
 one=('3f7fffff','3f800000','3f800001');one25=('3f9fffff','3fa00000','3fa00001')
 face=(v(-2,1,1),v(5,1,1));parallel=(v(-2,'-3/4',1),v(6,'-3/4',1));skew=(v(2,'-19/4',-2),v(2,'13/4',4));corner=(v('-3/4',-1,-1),v('-3/4',-1,48))
 series('face',*face,'3/7',v(1,1,0),one,1)
 item('back-face-tangent',v(-2,1,-1),v(5,1,-1),'3/7',v(1,1,0),'3f800000',1)
 series('parallel-edge',*parallel,'1/2',v(2,0,0),one25,'25/16')
 series('skew-edge',*skew,'1/2',v(2,0,0),one25,'25/16')
 series('corner',*corner,'1/49',A,one25,'25/16')
 for name,x,y in [('zero-interior',1,1),('zero-closed-edge',0,2),('zero-closed-vertex',0,0)]:
  item(name,v(x,y,-1),v(x,y,48),'1/49',v(x,y,0),'00000000',0)
 ulp=F(1,2**22)
 item('zero-diagonal-edge-ulp-miss',v(2,2+ulp,-1),v(2,2+ulp,48),'1/49',v(2-ulp/2,2+ulp/2,0),'00000000',F(1,2**45))
 off=F(-1,2**20)
 item('zero-vertex-offset-miss',v(off,off,-1),v(off,off,48),'1/49',A,'00000000',F(1,2**39))
 item('zero-coplanar-crossing',v(-2,1,0),v(5,1,0),'3/7',v(1,1,0),'00000000',0)
 item('aabb-only-miss',v('11/4',3,'1/4'),v(3,'11/4','1/4'),'1/2',v(2,2,0),'3f800000','51/32')
 for name,b in [('endpoint-tangent','3f800000'),('endpoint-radius-ulp-below','3f7fffff')]:
  item(name,v(1,1,1),v(1,1,4),0,v(1,1,0),b,1)
 assert len(rows)==22
 gaps={}
 for name,pair,r in [('face-tangent',face,F(1)),('parallel-edge-tangent',parallel,F('5/4')),('skew-edge-tangent',skew,F('5/4')),('corner-rational-tangent',corner,F('5/4'))]:
  end2=[point_distance2(p) for p in pair];assert all(d>r*r for d in end2) and not center_segment_intersects(pair);assert rows[name]['hit']
  gaps[name]={'endpointDistanceSquared':list(map(frac,end2)),'centerSegmentIntersectsTriangle':False,'sweptDistanceSquared':rows[name]['closestSquared']}
 # A cube surface: all face planes have |coordinate|=2. Along [-1/2,+1/2]
 # on X, distance to either X face is at least 3/2; at endpoint attained.
 shell_d2=F(3,2)**2;assert radius('3fbfffff')**2<shell_d2==radius('3fc00000')**2
 result={'classification':'independent_exact_Fraction_segment_triangle_support_certificates_no_native_runtime','triangle':[list(map(frac,p)) for p in TRI],'cases':rows,'rowOrder':list(rows),'legacyEndpointRayLimits':gaps,'shell':{'halfExtent':'2','interiorSegmentMinimumSquared':frac(shell_d2),'belowWord':'3fbfffff','tangentWord':'3fc00000','zeroExitParameter':'2/3'}}
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
