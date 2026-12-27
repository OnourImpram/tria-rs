#!/usr/bin/env python3
"""Independent R82 asymmetric section oracle; no Tria execution or implementation calls."""
import json, math, struct, sys
from pathlib import Path
F=lambda x:struct.unpack('>f',struct.pack('>f',x))[0]
word=lambda x:struct.pack('>f',F(x)).hex()
words=lambda xs:','.join(word(x) for x in xs)
X=(1.,0.,0.);Y=(0.,1.,0.);Z=(0.,0.,1.);O=(0.,0.,0.);E=2.**-20
neg=lambda a:tuple(-x for x in a)
scale=lambda a,k:tuple(F(x*k) for x in a)
S=((-.25,-.125),(.5,-.125),(.5,.25),(-.25,.25));U=(0.,.75,1.125,1.875,2.25);TOL=5e-6
# Literal represented samples; unary axis negation preserves authored signed zeros.
CASES={
 'straight':((O,scale(Z,2),scale(Z,4)),(Z,Z,Z)),
 'zero_tangent':((O,scale(Z,2),scale(Z,4)),(Z,O,Z)),
 'positive_quarter':((O,(0.,2.,2.),(0.,4.,2.)),(Z,Y,Y)),
 'negative_quarter':((O,(0.,-2.,2.),(0.,-4.,2.)),(Z,neg(Y),neg(Y))),
 'x_quarter':((O,(2.,0.,2.),(4.,0.,2.)),(Z,X,X)),
 'antipode':((O,(0.,-4.,0.),(0.,-4.,-2.)),(Z,neg(Z),neg(Z))),
 'near_antipode':((O,(0.,-4.,2*E),(0.,F(-4-2*E),F(-2+2*E))),(Z,(0.,-E,-1.),(0.,-E,-1.))),
 'vertical_up':((O,scale(Y,2),scale(Y,4)),(Y,Y,Y)),
 'vertical_down':((O,scale(neg(Y),2),scale(neg(Y),4)),(neg(Y),neg(Y),neg(Y))),
 'acute_spatial':((O,(.25,.25,1.),(.75,.75,2.)),(Z,(1.,1.,2.),(1.,1.,2.))),
}
REDS={'negative_quarter','near_antipode'}
OFFICIAL=('straight','positive_quarter','negative_quarter','x_quarter','antipode','near_antipode')
TESTS={
 'r82_prior_cardinal_and_antipodal_sections':['straight','positive_quarter','x_quarter','antipode'],
 'r82_prior_initial_vertical_and_zero_tangent':['vertical_up','vertical_down','zero_tangent'],
 'r82_prior_ordinary_acute_spatial_section':['acute_spatial'],
 'r82_prior_typed_denials':[],
 'r82_desired_negative_quarter_section_phase':['negative_quarter'],
 'r82_desired_near_antipodal_section_phase':['near_antipode'],
}
DENIALS={'zero_segments':('InvalidPrimitive',0),'budget':('TooManyVertices',0),'short_contour':('InvalidPrimitive',3),'crossing_contour':('InvalidPrimitive',3),'nonfinite_contour':('InvalidPrimitive',3),'nonfinite_center':('NonFiniteVertex',3)}
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def unit(v):
 l=math.sqrt(dot(v,v));assert l>0;return tuple(x/l for x in v)
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def near(a,b):return all(abs(x-y)<=TOL for x,y in zip(a,b))
def bases(name,t):
 if name in ('positive_quarter','negative_quarter','near_antipode'):return X,(0.,t[2],-t[1])
 if name in ('vertical_up','vertical_down'):return (t[1],0.,0.),(0.,0.,-1.)
 if name=='acute_spatial':
  y=unit(tuple(Y[k]-t[k]*t[1] for k in range(3)));return cross(y,t),y
 return (t[2],0.,-t[0]),Y
def position(c,axes,corner):
 u,v=S[corner];x,y=axes;return tuple(c[k]+x[k]*u+y[k]*v for k in range(3))
def side(axes,edge):
 x,y=axes;return (neg(y),x,y,neg(x))[edge]
def role(i):
 if i<4:return 2,i,None
 if i<8:return 0,i-4,None
 e,j=divmod(i-8,6);return j//2,(e+j%2)%4,e
def indices():
 out=[0,1,2,2,3,0,4,6,5,6,4,7]
 for e in range(4):
  for k in range(2):
   a=8+e*6+k*2;out.extend((a,a+1,a+3,a,a+3,a+2))
 assert len(out)==60;return out
def make_case(name,case):
 centers,inputs=case;ts=[unit(Z if name=='zero_tangent' and t==O else t) for t in inputs];frames=[bases(name,t) for t in ts]
 # Independent predicted old x/y signs; not the production projection code.
 oldframes=[tuple(neg(axis) for axis in a) if name in REDS and i else a for i,a in enumerate(frames)]
 chord=[math.dist(a,b) for a,b in zip(centers,centers[1:])];vs=(sum(chord),chord[1],0.)
 for t,(x,y) in zip(ts,frames):assert near(cross(x,y),t) and abs(dot(x,y))<1e-12 and abs(dot(x,x)-1)<1e-12 and abs(dot(y,y)-1)<1e-12
 rows=[]
 for i in range(32):
  l,k,e=role(i);cap=neg(ts[l]) if l==0 else ts[l]
  rows.append({'i':i,'level':l,'corner':k,'edge':e,'point':position(centers[l],frames[l],k),'normal':cap if e is None else side(frames[l],e),'old_point':position(centers[l],oldframes[l],k),'old_normal':cap if e is None else side(oldframes[l],e),'uv':S[k] if e is None else (U[e+(i-8)%2],vs[l])})
 counts=[sum(not near(r['point'],r['old_point']) for r in rows),sum(not near(r['normal'],r['old_normal']) for r in rows)]
 assert counts==([20,16] if name in REDS else [0,0]),(name,counts)
 assert all(r['point']==r['old_point'] and r['normal']==r['old_normal'] for r in rows if r['level']==0)
 rings=[[position(c,axes,k) for k in range(4)] for c,axes in zip(centers,frames)]
 return {'samples':[{'point':c,'tangent':t,'p_words':words(c),'t_words':words(t)} for c,t in zip(centers,inputs)],'rings':rings,'vertices':rows,'old_mismatches':counts,'corrected_mismatches':[0,0]}
def generate():
 cases={name:make_case(name,s) for name,s in CASES.items()}
 assert len(cases)==10 and sum(len(c['vertices']) for c in cases.values())==320
 p=cases['negative_quarter']['rings'][1];assert [min(x[0] for x in p),max(x[0] for x in p),min(x[2] for x in p),max(x[2] for x in p)]==[-.25,.5,1.875,2.25]
 old=[r['old_point'] for r in cases['negative_quarter']['vertices'] if r['level']==1];assert [min(x[0] for x in old),max(x[0] for x in old),min(x[2] for x in old),max(x[2] for x in old)]==[-.5,.25,1.75,2.125]
 return {'classification':'independent_analytic_represented_geometry_oracle_not_native_runtime','section':S,'u':U,'tolerance':TOL,'indices':indices(),'cases':cases,'tests':TESTS,'denials':{k:{'error':v[0],'calls':v[1]} for k,v in DENIALS.items()},'official_cases':OFFICIAL,'official_phase_align':'shape coordinates (-v,u) for Tria (u,v); +Z seed','old_runtime_defect_prediction_only':sorted(REDS)}
if __name__=='__main__':
 out=Path(sys.argv[1]);assert not out.exists();out.write_text(json.dumps(generate(),sort_keys=True,indent=2)+'\n')
