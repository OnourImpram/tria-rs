#!/usr/bin/env python3
"""Exact integer/Fraction geometry plus represented IEEE64 weighting at overflow midpoint."""
import argparse,hashlib,json,struct
from fractions import Fraction as F
MAX=F(2**128-2**104)
MID=F(2**103)
CASES=[
 ('negative-winding',[(-7139288,-6425668),(7479997,7692716),(2085094,-4844148)],[-52274248482860,-47981889479416,-6856537663212]),
 ('positive-winding',[(-10411212,-11966479),(10731421,-7550526),(197023,5079569)],[55998620721647,50526798135611,207027450934171]),
]
def word(v):
 try:return struct.pack('>f',float(v)).hex()
 except OverflowError:return '7f800000' if v>0 else 'ff800000'
def model():
 rows=[];markers={p:[] for p in ('legacy','desired')}
 for name,xy,expected in CASES:
  assert all(F(struct.unpack('>f',struct.pack('>f',v))[0])==v for pair in xy for v in pair)
  a,b,c=xy
  edge=lambda p,q:p[0]*q[1]-p[1]*q[0]
  w=[edge(b,c),edge(c,a),edge(a,b)];den=sum(w)
  assert w==expected and (all(x>0 for x in w) or all(x<0 for x in w))
  bary=[F(x,den) for x in w]
  assert sum(bary)==1 and all(x>0 for x in bary)
  assert all(sum(F(x[i])*u for x,u in zip(xy,bary))==0 for i in (0,1))
  exact=MAX+MID
  slab=(float(MID)-float(-MAX))/1.
  assert F(slab)==exact and word(slab)=='7f800000'
  # The actual represented shear t on a horizontal plane is slab for
  # all vertices. Deliberately preserve the three IEEE64 products, two
  # additions, and final division, not exact rational cancellation.
  p=[float(x)*slab for x in w]
  represented=(p[0]+p[1]+p[2])/float(den)
  assert F(represented)==exact-F(2**75)
  point=float(-MAX)+represented
  assert F(point)==MID-F(2**75)
  words=[word(u) for u in bary]
  assert words==[word(float(x)/float(den)) for x in w]
  assert word(represented)=='7f7fffff' and word(point)=='73000000'
  for phase in markers:
   markers[phase].append(f'R76_ALL_RAY_MIDPOINT phase={phase} case={name} triangle=0 distance=7f7fffff point_z=73000000 bary={",".join(words)} prior_bvh=none prior_slab=false')
  rows.append(dict(name=name,xy=xy,weights=w,denominator=den,bary_exact=[str(u) for u in bary],bary_words=words,exact_parameter=str(exact),slab_f64=slab.hex(),slab_distance_word=word(slab),represented_parameter=represented.hex(),represented_parameter_exact=str(F(represented)),point_f64=point.hex(),distance_word=word(represented),point_z_word=word(point),prior_nearest_bvh=False,prior_public_slab=False))
 markers['legacy'].append('R76_ALL_RAY_MIDPOINT_TERMINAL phase=legacy cases=2 prior_nearest_and_slab=exact')
 markers['desired'].append('R76_ALL_RAY_MIDPOINT_TERMINAL phase=desired cases=2 all_brute_borrowed_owned=exact prior_nearest_and_slab=exact')
 return dict(qualification='Exact Fraction point and geometric midpoint; independently modeled binary64 weighted parameter below midpoint. Native runtime must confirm, this model is not native proof. Old public/nearest slab unchanged; new all-hit candidates must not impose a second distance cap.',rows=rows,markers=markers,marker_sha256={k:hashlib.sha256('\n'.join(v).encode()).hexdigest() for k,v in markers.items()})
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);a=p.parse_args()
 with open(a.out,'w') as f:json.dump(model(),f,sort_keys=True,indent=2);f.write('\n')
