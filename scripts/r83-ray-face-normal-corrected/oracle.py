#!/usr/bin/env python3
"""Independent exact represented-position oracle for R83; no Tria execution."""
from fractions import Fraction as F
import json,math,struct

L=2**127
T=F(1,2**100)
N=2**14
Z=(0.,0.,1.)
ZERO=(0.,0.,0.)
X=(1.,0.,0.)
Y=(0.,1.,0.)
B=(F(1,2),F(1,4),F(1,4))
UV=[(0.,0.),(1.,0.),(0.,1.)]
ROUTES=['brute-near','borrow-near','owned-near','brute-all','borrow-all','owned-all','world-brute','world-borrow','world-owned','world-borrow-both','world-owned-both','world-borrow-inverse','world-owned-inverse']

def words(v):
 return ','.join(struct.pack('>f',float(x)).hex() for x in v)
def vec(a):
 return tuple(F(x) for x in a)
def sub(a,b):
 return tuple(x-y for x,y in zip(a,b))
def cross(a,b):
 return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def exact_f32(v):
 return tuple(F(struct.unpack('>f',struct.pack('>f',float(x)))[0]) for x in v)
def face(v):
 a,b,c=map(vec,v);n=cross(sub(b,a),sub(c,a));assert any(n)
 magnitude=math.sqrt(sum(float(x)**2 for x in n))
 return [float(x)/magnitude for x in n],list(n)
def payload(v,uv,bary,origin,direction,triangle=0):
 v=list(map(vec,v));point=tuple(sum(bary[j]*v[j][i] for j in range(3)) for i in range(3))
 assert exact_f32(point)==point
 # Independent projected XY edge-weight certificate, no library ray.
 projected=[(p[0]-point[0],p[1]-point[1]) for p in v]
 edge=lambda a,b:a[0]*b[1]-a[1]*b[0]
 a,b,c=projected;weights=[edge(b,c),edge(c,a),edge(a,b)];den=sum(weights);assert den and [w/den for w in weights]==list(bary)
 distance=(point[2]-F(origin[2]))/F(direction[2]);assert distance>=0 and exact_f32((distance,))==(distance,)
 assert tuple(F(o)+distance*F(d) for o,d in zip(origin,direction))==point
 assert exact_f32(origin)==tuple(map(F,origin))
 sample=tuple(sum(bary[j]*F(uv[j][i]) for j in range(3)) for i in range(2))
 normal,area=face(v)
 return {'triangle':triangle,'distance':words([distance]),'point':words(point),'bary':words(bary),'normal':normal,'uv':words(sample)}, {'vertices':[list(map(float,p)) for p in v],'origin':list(map(float,origin)),'direction':list(map(float,direction)),'point':list(map(float,point)),'normal':normal,'crossExact':[str(x) for x in area]}
def geom(shape):
 if shape=='sliver':return [(0,0,0),(N,N-1,0),(N-1,N-2,0)],1
 if shape=='huge':return [(-L,-L,0),(L,-L,0),(-L,L,0)],1
 if shape=='tilted-huge':return [(-L,-L,-L),(L,-L,L),(-L,L,-L)],L//2
 if shape=='ordinary':return [(0,0,0),(2,0,0),(0,2,0)],1
 if shape=='tiny':return [(0,0,0),(T,0,0),(0,T,0)],1
 if shape=='ordinary-tilted':return [(0,0,0),(2,0,2),(0,2,0)],1
 raise ValueError(shape)
def source(v,i,topology='TriangleList',decorate=False):
 positions=[x[0] for x in v]
 bounds='none' if not positions else words([min(p[a] for p in positions) for a in range(3)])+'/'+words([max(p[a] for p in positions) for a in range(3)])
 return ' '.join([
  'topology='+topology,
  'vertices='+';'.join('/'.join(words(a) for a in row) for row in v),
  'indices='+','.join(map(str,i)),
  'colors='+(';'.join(words((.25,.5,.75,1.)) for _ in v) if decorate else 'none'),
  'uv1='+(';'.join(words((.5,-0.)) for _ in v) if decorate else 'none'),
  'bounds='+bounds])
def decoys(v,i):
 for z in [-8.,-6.,-4.,-2.,2.,4.,6.,8.]:
  start=len(v);v.extend((p,Z,(0.,-0.)) for p in [(-8.,-8.,z),(-7.,-8.,z),(-8.,-7.,z)]);i.extend([start,start+1,start+2])
 return v,i

def main():
 cases={};official={}
 def simple(name,shape,reverse=False,below=False,authored=(ZERO,)*3,shading=None,red=False):
  positions,distance=geom(shape);v=list(zip(positions,authored,UV));i=[0,2,1] if reverse else [0,1,2]
  pv=[positions[k] for k in i];pu=[UV[k] for k in i]
  p=tuple(sum(B[j]*F(pv[j][a]) for j in range(3)) for a in range(3));direction=(0.,0.,1.) if below else (-0.,-0.,-1.)
  origin=tuple(p[a]-F(direction[a])*distance for a in range(3))
  hit,ref=payload(pv,pu,B,origin,direction)
  if shading is not None:hit['normal']=list(shading)
  v,i=decoys(v,i)
  cases[name]={'red':red,'source':source(v,i,decorate=True),'hits':[hit]}
  official[name]=ref
 for shape in ['sliver','huge','tilted-huge']:
  for reverse in [False,True]:simple(shape+('-reverse' if reverse else '-forward'),shape,reverse=reverse,red=True)
 simple('ordinary-front','ordinary')
 simple('ordinary-back','ordinary',below=True)
 simple('ordinary-reverse','ordinary',reverse=True)
 simple('tiny-face','tiny')
 simple('ordinary-tilted','ordinary-tilted')
 simple('sliver-authored','sliver',authored=(Y,)*3,shading=Y)
 simple('huge-authored','huge',authored=(X,)*3,shading=X)
 simple('ordinary-cancel','ordinary',authored=(X,(-1.,-0.,-0.),(-1.,-0.,-0.)))
 v=list(zip([(0,0,0),(2,0,0),(2,2,0),(0,2,0)],(ZERO,)*4,[(0.,0.),(1.,0.),(1.,1.),(0.,1.)]))
 i=[0,1,2,0,2,3,0,2,1];hits=[]
 for t,bary in enumerate([(F(1,2),F(0),F(1,2)),(F(1,2),F(1,2),F(0)),(F(1,2),F(1,2),F(0))]):
  selected=[v[k] for k in i[t*3:t*3+3]]
  hit,ref=payload([x[0] for x in selected],[x[2] for x in selected],bary,(1,1,1),(-0.,-0.,-1.),triangle=t)
  hits.append(hit);official[f'shared-tie-{t}']=ref
 v,i=decoys(v,i);cases['shared-tie']={'red':False,'source':source(v,i,decorate=True),'hits':hits}
 deny={}
 v=[(p,ZERO,(0.,-0.)) for p in [(0,0,0),(1,0,0),(2,0,0)]]
 for name,vs,i,top in [('degenerate',v,[0,1,2,0,1,1],'TriangleList'),('empty',[],[],'TriangleList'),('lines',v,[0,1],'LineList'),('points',v,[0,1,2],'PointList')]:
  deny[name]=source(vs,i,topology=top)
 deny['ordinary-miss']=cases['ordinary-front']['source']
 assert len(cases)==15 and len(official)==17 and sum(x['red'] for x in cases.values())==6
 return {'version':1,'routes':ROUTES,'cases':cases,'official':official,'denied':deny,'invalid_rays':['zero-direction','infinite-origin','nan-direction'],'counts':{'chart_cases':15,'red_cases':6,'healthy_cases':9,'payloads':201,'red_payloads':78,'healthy_payloads':123,'denied_routes':65,'invalid_rays':3,'official_rows':17}}

if __name__=='__main__':
 print(json.dumps(main(),sort_keys=True,indent=2))
