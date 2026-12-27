#!/usr/bin/env python3
"""Independent exact dyadic + IEEE binary32 boundary model; not native runtime."""
import argparse,hashlib,json,struct
from fractions import Fraction as F
MAX=F(2**128-2**104)
SHIFT=F(2**100)
MID=F(2**103)
BELOW=MID-F(2**79)
def word(v):
 try:return struct.pack('>f',float(v)).hex()
 except OverflowError:return '7f800000' if v>0 else 'ff800000'
def model():
 rows=[];markers={phase:[] for phase in ('legacy','desired')}
 for sign in (1,-1):
  label='positive' if sign>0 else 'negative'
  for name,deltas in [('at-max',[F(0)]),('above-max-finite',[SHIFT]),('below-overflow-midpoint',[BELOW]),('overflow-midpoint',[MID]),('above-overflow-midpoint',[2*MID]),('split',[SHIFT,-SHIFT])]:
   exact=[]
   for i,d in enumerate(deltas):
    t=MAX+d;distance=word(t);z=sign*d
    # Independent exact Fraction coordinate: z = -sign*MAX + sign*t.
    assert -sign*MAX+sign*t==z
    # On these horizontal triangles, widened represented projection has
    # exact subtraction and weighted t=(t+t+2t)/4 in binary64.
    o=float(-sign*MAX);p=(float(z)-o)/sign
    represented=(p+p+2*p)/4
    assert F(represented)==t and F(o+sign*represented)==z
    zw=word(z) # rational zero canonically positive; binary cancellation +0.
    assert word(o+sign*represented)==zw
    finite=distance=='7f7fffff'
    assert finite==(d<MID)
    prior_slab=t<=MAX
    exact.append(dict(triangle=i,delta=str(d),true_parameter=str(t),point_z_word=zw,distance_word=distance,admitted=finite,prior_slab=prior_slab,all_hit_slab=finite))
   hits=sorted([x for x in exact if x['admitted']],key=lambda x:(F(x['true_parameter']),x['triangle']))
   if name=='split':
    # Eight off-axis decoy triangles divide the Z centers at 0.
    assert [x['triangle'] for x in hits]==[1,0]
    assert exact[0]['prior_slab'] is False and exact[1]['prior_slab'] is True
    bvh=1;public=True
   else:
    bvh=0 if hits and exact[0]['prior_slab'] else None;public=exact[0]['prior_slab']
   contact=','.join(f"{x['triangle']}:{x['distance_word']}:{x['point_z_word']}" for x in hits) or 'none'
   for phase in markers:
    markers[phase].append(f"R76_ALL_RAY_MAX phase={phase} sign={label} case={name} contacts={contact} prior_bvh={'none' if bvh is None else bvh} prior_slab={'true' if public else 'false'}")
   rows.append(dict(sign=label,case=name,exact_parameters=exact,expected_ordinals=[x['triangle'] for x in hits],prior_bvh=bvh,prior_slab=public))
 markers['legacy'].append('R76_ALL_RAY_MAX_TERMINAL phase=legacy cases=12 prior_nearest_and_slab=exact')
 markers['desired'].append('R76_ALL_RAY_MAX_TERMINAL phase=desired cases=12 all_brute_borrowed_owned=exact prior_nearest_and_slab=exact')
 assert len(rows)==12 and sum(len(x['expected_ordinals']) for x in rows)==10 and all(len(m)==13 and len(set(m))==13 for m in markers.values())
 return dict(qualification='Independent exact rational parameter and binary32 narrowing; no native runtime. The existing strict nearest/public slab criterion remains unchanged. Only new all-hit completeness differs.',rows=rows,markers=markers,marker_sha256={k:hashlib.sha256('\n'.join(v).encode()).hexdigest() for k,v in markers.items()})
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);a=p.parse_args()
 with open(a.out,'w') as f:json.dump(model(),f,sort_keys=True,indent=2);f.write('\n')
