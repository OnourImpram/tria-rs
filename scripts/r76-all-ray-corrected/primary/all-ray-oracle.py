#!/usr/bin/env python3
"""Independent exact Fraction determinant oracle, not the product shear algorithm."""
import argparse,hashlib,json,struct
from fractions import Fraction as F
def f(x):return F(x)
def v(*p):return tuple(map(F,p))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def mul(a,t):return tuple(x*t for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):
 return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def word(x):return struct.pack('>f',float(x)).hex() if x else '00000000'
def words(x):return ','.join(map(word,x))
def face(i,p,rev=False):
 b=F(i,16);normal=[v(1,0,0),v(0,1,0),v(0,0,1)][i%3];u=[v(b,0),v(b+F(1,4),0),v(b,F(1,4))]
 rows=[dict(p=x,n=normal,uv=y) for x,y in zip(p,u)]
 if rev:rows[1],rows[2]=rows[2],rows[1]
 return rows
def layer(i,z,x=0,rev=False):return face(i,[v(x-1,-1,z),v(x+1,-1,z),v(x,1,z)],rev)
def cases():
 for name,sign in [('layers-positive',1),('layers-negative',-1)]:
  near=1+F(1,65536)
  verts=[u for i,(z,rev) in enumerate([(1,False),(near,False),(near,True),(4,False),(2048,False),(-2,False)]) for u in layer(i,sign*z,0,rev)]
  verts+=[u for i,z in enumerate([-64,-48,-32,-16,16,32,48,64],6) for u in layer(i,sign*z,4)]
  yield (name,verts,list(range(len(verts))),v(0,0,1024*sign),v(0,0,-sign),'triangles')
 verts=[dict(p=v(x,y,2),n=v(0,0,1),uv=v(F(x+1,2),F(y+1,2))) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 for name,x,y in [('shared-diagonal',0,0),('shared-vertex',1,1),('outer-edge',1,0),('ulp-outside',1+F(1,8388608),0)]:
  yield (name,verts,[0,1,2,0,2,3],v(x,y,5),v(0,0,-1),'triangles')
 p=[v(-1,-1,-1),v(1,-1,1),v(0,1,0)];verts=face(0,p)+face(1,p,True)+layer(2,2)
 yield ('origin-tie',verts,list(range(9)),v(0,0,0),v(0,0,1),'triangles')
 verts=layer(0,-1)+face(1,[v(1,-1,0),v(1,1,0),v(1,0,1)])+face(2,[v(0,0,1)]*3)+layer(3,2,4)
 yield ('miss',verts,list(range(12)),v(0,0,0),v(0,0,1),'triangles')
 yield ('empty',[],[],v(0,0,0),v(0,0,1),'triangles')
 yield ('lines',layer(0,1)[:2],[0,1],v(0,0,0),v(0,0,1),'lines')
 yield ('points',layer(0,1)[:1],[0],v(0,0,0),v(0,0,1),'points')
def exact_intersection(a,b,c,o,d):
 # Möller–Trumbore determinant in rational arithmetic, independently of the
 # represented production shear. Closed boundaries and nonnegative t.
 e1=sub(b,a);e2=sub(c,a);p=cross(d,e2);det=dot(e1,p)
 if not det:return None
 s=sub(o,a);u=dot(s,p)/det;q=cross(s,e1);w=dot(d,q)/det;t=dot(e2,q)/det
 if t<0 or u<0 or w<0 or u+w>1:return None
 return t,(1-u-w,u,w)
def make_model():
 expected_orders={'layers-positive':[3,1,2,0,5],'layers-negative':[3,1,2,0,5],'shared-diagonal':[0,1],'shared-vertex':[0,1],'outer-edge':[0],'ulp-outside':[],'origin-tie':[0,1,2],'miss':[],'empty':[],'lines':[],'points':[]}
 out=[];markers={phase:[] for phase in ('legacy','desired')}
 for name,verts,idx,o,d,top in cases():
  hits=[]
  for i in range(len(idx)//3 if top=='triangles' else 0):
   tri=[verts[idx[3*i+k]] for k in range(3)];h=exact_intersection(*(x['p'] for x in tri),o,d)
   if h is None:continue
   t,bary=h;pos=add(o,mul(d,t));uv=tuple(sum(row['uv'][k]*w for row,w in zip(tri,bary)) for k in range(2))
   normal=tuple(sum(row['n'][k]*w for row,w in zip(tri,bary)) for k in range(3))
   assert dot(normal,normal)==1
   distance_bits='80000000' if name=='origin-tie' and i==1 else word(t)
   hits.append(dict(triangle=i,t=t,bary=bary,position=pos,normal=normal,uv=uv,distance_bits=distance_bits))
  hits.sort(key=lambda x:(x['t'],x['triangle']));assert [x['triangle'] for x in hits]==expected_orders[name]
  if name.startswith('layers-'):
   assert hits[1]['t']==hits[2]['t']==F(67043327,65536) and hits[3]['t']==1023
   assert hits[1]['distance_bits']==hits[2]['distance_bits']==hits[3]['distance_bits']=='447fc000'
  for phase in markers:
   markers[phase].append(f'R76_ALL_RAY phase={phase} case={name} count={len(hits)}')
   for rank,h in enumerate(hits):
    markers[phase].append(f'R76_ALL_RAY_HIT phase={phase} case={name} rank={rank} triangle={h["triangle"]} distance={h["distance_bits"]} position={words(h["position"])} bary={words(h["bary"])} normal={words(h["normal"])} uv={words(h["uv"])}')
  def numbers(r):return [float(x) for x in r]
  out.append(dict(name=name,topology=top,origin=numbers(o),direction=numbers(d),vertices=[{k:numbers(row[k]) for k in ('p','n','uv')} for row in verts],indices=idx,hits=[dict(triangle=h['triangle'],t=str(h['t']),distance=float(h['t']),distance_bits=h['distance_bits'],bary=numbers(h['bary']),position=numbers(h['position']),normal=numbers(h['normal']),uv=numbers(h['uv'])) for h in hits]))
 assert len(out)==11 and sum(len(x['hits']) for x in out)==18
 markers['legacy'].append('R76_ALL_RAY_TERMINAL phase=legacy cases=11 hits=18 nearest=exact invalid=exact')
 markers['desired'].append('R76_ALL_RAY_TERMINAL phase=desired cases=11 hits=18 brute_borrowed_owned=exact unchanged=exact nearest=exact')
 assert all(len(x)==30 and len(set(x))==30 for x in markers.values())
 return {'qualification':'Independent exact determinant oracle on represented dyadic axis-ray cases; signed zero expected from existing represented per-triangle arithmetic, not Fraction sign. No native execution.', 'cases':out,'markers':markers,'marker_sha256':{p:hashlib.sha256('\n'.join(r).encode()).hexdigest() for p,r in markers.items()}}
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);a=p.parse_args()
 with open(a.out,'w',encoding='utf8') as f:json.dump(make_model(),f,sort_keys=True,indent=2);f.write('\n')
