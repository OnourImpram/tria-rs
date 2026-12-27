#!/usr/bin/env python3
"""Independent exact Fraction geometry and IEEE32 legacy sign model, not native runtime."""
import argparse,hashlib,json,math,struct
from fractions import Fraction as F
SMALL=F(1,2**50);THIN=F(1,2**75);LARGE=F(2**65)
CASES=[
 ('ordinary',[[-1,0,0],[0,1,0],[0,0,1]]),
 ('tiny-uniform',[[-SMALL,0,0],[0,SMALL,0],[0,0,SMALL]]),
 ('anisotropic',[[-THIN,0,0],[0,THIN,0],[0,0,1]]),
 ('dense',[[-LARGE,-LARGE,-LARGE],[LARGE,LARGE,-2*LARGE],[-LARGE,LARGE,0]]),
]
TARGETS={
 'healthy':'r77_healthy_ordinary_and_positive_extreme_bakes',
 'tiny-uniform':'r77_tiny_uniform_reflection_preserves_outward_orientation',
 'anisotropic':'r77_anisotropic_reflection_preserves_outward_orientation',
 'dense':'r77_dense_reflection_preserves_outward_orientation',
}
TOPOS=[('triangle',[0,1,2]),('line',[2,0,1,2]),('point',[2,0,1,0])]
def f32(v):
 try:return struct.unpack('>f',struct.pack('>f',float(v)))[0]
 except OverflowError:return math.copysign(math.inf,float(v))
def word(v):return struct.pack('>f',f32(v)).hex()
def words(rows):return ','.join(word(v) for row in rows for v in row)
def cross(a,b):return [a[(i+1)%3]*b[(i+2)%3]-a[(i+2)%3]*b[(i+1)%3] for i in range(3)]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross32(a,b):return [f32(f32(a[(i+1)%3]*b[(i+2)%3])-f32(a[(i+2)%3]*b[(i+1)%3])) for i in range(3)]
def dot32(a,b):
 p=[f32(x*y) for x,y in zip(a,b)];return f32(f32(p[0]+p[1])+p[2])
def unit(v):
 length=math.sqrt(float(dot(v,v)))
 return [float(x)/length for x in v]
def add(a,b):return [x+y for x,y in zip(a,b)]
def scale(a,s):return [x*s for x in a]
def model():
 bases={};groups={k:[] for k in TARGETS}
 for name,cols0 in CASES:
  for reflected in (True,False):
   a,b,c=[[F(v) for v in col] for col in cols0]
   if not reflected:a=scale(a,-1)
   assert all(f32(v)==v for col in (a,b,c) for v in col)
   assert dot(a,b)==dot(a,c)==dot(b,c)==0
   det=dot(cross(a,b),c)
   assert bool(det<0)==reflected and det*det==dot(a,a)*dot(b,b)*dot(c,c)
   fcols=[[f32(x) for x in col] for col in (a,b,c)]
   old=dot32(cross32(fcols[0],fcols[1]),fcols[2]);legacy_reflection=old<0
   if name in ('tiny-uniform','anisotropic'):assert old==0 and word(old)=='00000000' and abs(det)==F(1,2**150)
   if name=='dense':assert math.isnan(old) and abs(det)==6*LARGE**3
   if name=='ordinary':assert legacy_reflection==reflected and abs(det)==1
   # Orthogonal inverse rows a/|a|², b/|b|², c/|c|² admit finite represented coefficients, including translation.
   inverse=[[float(x/dot(col,col)) for x in col] for col in (a,b,c)]
   assert all(math.isfinite(f32(v)) for row in inverse for v in row)
   t=scale(c,F(1,4));pos=[t,add(t,a),add(t,b)];delta=[scale(a,F(1,2)),scale(b,F(1,4)),scale(c,F(1,8))]
   assert all(f32(v)==v for row in pos+delta for v in row)
   key=f'{name}/{"true" if reflected else "false"}'
   bases[key]=dict(case=name,reflected=reflected,columns=[[float(v) for v in col] for col in (a,b,c)],translation=[float(v) for v in t],exact_determinant=str(det),determinant=float(det),old_f32_sign=('nan' if math.isnan(old) else word(old)),old_reflected=legacy_reflection,positions=[[float(v) for v in row] for row in pos],positions_words=words(pos),delta_words=words(delta),normal=unit(c),tangent=unit(a))
 def observe(name,reflected):
  base=bases[f'{name}/{"true" if reflected else "false"}'];out=[]
  for api in ('base','morph'):
   for topology,indices in TOPOS:
    common=dict(case=name,reflected=str(reflected).lower(),api=api,topology=topology,pos=base['positions_words'],delta=base['delta_words'] if api=='morph' else 'none',fields_exact='1')
    phases={}
    for phase,mirror in [('old',base['old_reflected']),('corrected',reflected)]:
     ix=indices.copy()
     if topology=='triangle' and mirror:ix[1],ix[2]=ix[2],ix[1]
     hands=[-1,1,-1] if mirror else [1,-1,1]
     facing=('positive' if mirror==reflected else 'negative') if topology=='triangle' else 'na'
     phases[phase]=dict(indices=','.join(map(str,ix)),hands=words([hands]),facing=facing,orientation='1' if mirror==reflected else '0')
    out.append(dict(common=common,old=phases['old'],corrected=phases['corrected'],normal=base['normal'],tangent=base['tangent']))
  return out
 groups['healthy']=observe('ordinary',True)
 for name,_ in CASES:groups['healthy']+=observe(name,False)
 for name in ('tiny-uniform','anisotropic','dense'):groups[name]=observe(name,True)
 assert len(groups['healthy'])==30 and all(len(groups[k])==6 for k in ('tiny-uniform','anisotropic','dense'))
 assert all(x['old']['orientation']=='1' for x in groups['healthy']) and all(x['old']['orientation']=='0' for k in TARGETS if k!='healthy' for x in groups[k])
 rejects=[f'R77_AFFINE_REJECT case={n} api={api} atomic=1' for api in ('base','morph') for n in ('singular','projective','nonfinite')]
 # Exact prior R61 literal dyadic base/morph values and retained markers.
 r61=[]
 for reflected in (False,True):
  ref=str(reflected).lower()
  if reflected:
   pos=[[.25,-.375,.25],[-.25,-.375,.25],[.5,.125,.25]]
   delta=[[-.0625,0,.0625]]*3+[[.03125,.0625,0],[-.0625,0,0],[-.03125,-.0625,.0625]]
  else:
   pos=[[-.25,-.375,.25],[.25,-.375,.25],[0,.125,.25]]
   delta=[[.0625,0,.0625]]*3+[[.03125,.0625,0],[.0625,0,0],[-.03125,-.0625,.0625]]
  r61.extend(f'R61_AFFINE_POSE reflected={ref} state={s} exact=true conservative=true' for s in range(4))
  r61.append(f'R61_AFFINE_WORDS reflected={ref} base={words(pos)} deltas={words(delta)}')
 legacy=sorted(r61+['R61_AFFINE_LEGACY manual=true old_base_exact=true source_exact=true','R61_AFFINE_OLD_REJECT position=true named_empty=true unchanged=true'])
 desired=sorted(r61+['R61_AFFINE_DESIRED rich=true old_base_exact=true source_exact=true']+[f'R61_AFFINE_REJECT skin_joints={j} skin_weights={w} exact=true' for j,w in [('true','false'),('false','true'),('true','true')]]+[f'R61_AFFINE_REJECT normal_delta={n} zero_present=true exact=true' for n in ('true','false')]+[f'R61_AFFINE_REJECT empty_skin_joints={j} exact=true' for j in ('false','true')]+[f'R61_AFFINE_REJECT transform={n} exact=true' for n in ('projective','nonfinite','singular')]+['R61_AFFINE_REJECT delta_overflow=true base_finite=true exact=true','R61_AFFINE_REJECT base_overflow=true exact=true','R61_AFFINE_RAW topology=LineList exact=true','R61_AFFINE_RAW topology=PointList exact=true','R61_AFFINE_EMPTY named_empty=true streams_exact=true'])
 assert len(legacy)==12 and len(desired)==26
 return dict(qualification='Exact represented orthogonal basis, Fraction determinant/positions/deltas and independent normalized ideal direction. Old f32 emulation is predicted, not native evidence. Three.js comparator determinant and base attributes only; no winding/hand or morph parity.',bases=bases,groups=groups,targets=TARGETS,rejects=rejects,retained_r61={'legacy':legacy,'desired':desired},retained_r61_sha256={p:hashlib.sha256('\n'.join(x).encode()).hexdigest() for p,x in [('legacy',legacy),('desired',desired)]})
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);a=p.parse_args()
 with open(a.out,'w') as f:json.dump(model(),f,sort_keys=True,indent=2);f.write('\n')
