#!/usr/bin/env python3
"""Exact Fraction torque plus independent IEEE-f32 legacy staging model."""
import argparse
from fractions import Fraction as F
import json, math, struct

def f32(x):
    try:
        return struct.unpack("<f", struct.pack("<f", float(x)))[0]
    except OverflowError:
        return math.copysign(math.inf, x)

def bits(x):
    if math.isnan(x):
        return 'nan'
    if math.isinf(x):
        return 'inf' if x > 0 else '-inf'
    return f'{int.from_bytes(struct.pack("<f",x),"little"):08x}'

def vbits(v):
    return ','.join(bits(x) for x in v)

def vec(x=0.,y=0.,z=0.):
    return tuple(map(float,(x,y,z)))

Z=vec()
CROSS=((1,2),(2,0),(0,1))

def cross(u,v):
    return tuple(u[i]*v[j]-u[j]*v[i] for i,j in CROSS)

def cross32(u,v):
    return tuple(f32(f32(u[i]*v[j])-f32(u[j]*v[i])) for i,j in CROSS)

def case(label,group,p,point,j,*,mass=3.,world=None,velocity=Z,angular=Z,sleeping=True,sensor=False):
    return dict(label=label, group=group, p=p, point=point, j=j, mass=mass,
                world=world, v=velocity, w=angular, sleeping=sleeping,
                timer=.75 if sleeping else .125, sensor=sensor)

def cases():
    yield case('ordinary','ordinary',vec(8,-4,2),vec(9,-2,-1),vec(3,-6,0),
               velocity=vec(1,2,-1),angular=vec(.25,.5,-.25),sleeping=False)
    # Unit quaternion (.5,.5,.5,.5) cycles x->y->z->x, so world principal
    # inverses for box half-extents (1,2,4), mass 3 are (1/5,1/20,1/17).
    yield case('rotated','ordinary',Z,vec(1,2,3),vec(4,-1,2),
               world=(F(1,5),F(1,20),F(1,17)), velocity=vec(-.25,.125,2),
               angular=vec(.5,1,-.5), sleeping=False)
    yield case('center','wake',vec(8,2,-1),vec(8,2,-1),vec(3,0,-6))
    yield case('parallel','wake',Z,vec(2,4,6),vec(3,6,9))
    yield case('zero','wake',Z,vec(2,-3,4),Z)
    yield case('static','noop',Z,vec(1,2,-3),vec(3,-6,0),mass=0.)
    yield case('kinematic','noop',Z,vec(1,2,-3),vec(3,-6,0),mass=0.,
               velocity=vec(1,2,3),angular=vec(.25,0,0),sleeping=False)
    yield case('invalid-impulse','noop',Z,vec(1,2,3),vec(math.inf,1,0))
    yield case('invalid-point','noop',Z,vec(math.nan,1,0),vec(1,2,3))
    yield case('sliver','cancellation',Z,vec(8192,8191,0),vec(8193,8192,0))
    yield case('partial','cancellation',Z,vec(8192,8191,1),vec(8193,8192,0))
    yield case('mirror-translated','cancellation',vec(128,-256,4),vec(-8064,7935,4),vec(-8193,8192,0))
    yield case('wide-arm','wide',vec(-2.**127,0,0),vec(2.**127,0,0),vec(0,2.**-120,0))
    yield case('wide-cross','wide',Z,vec(2.**80,0,0),vec(0,2.**80,0),mass=3.*2.**100)
    # The public inverse inertia docs specifically permit ZERO to lock rotation.
    yield case('locked','lock',Z,vec(2.**100,0,0),vec(0,2.**100,0),world=(F(0),)*3)
    yield case('unrepresentable','atomic',Z,vec(2.**100,0,0),vec(0,2.**100,0))

def row(c,v,w,sleep,timer):
    return (f'R73_IMPULSE_ROW case={c["label"]} linear={vbits(v)} '
            f'angular={vbits(w)} sleeping={str(sleep).lower()} '
            f'timer={bits(timer)} other_state_exact=true')

def model():
    out={}
    for c in cases():
        p,point,j,v,w=(c[n] for n in ('p','point','j','v','w'))
        sleeping,timer=c['sleeping'],c['timer']
        if c['mass']==0. or not all(map(math.isfinite,point+j)):
            old=new=row(c,v,w,sleeping,timer);exact_cross=None;wide_w=None
        else:
            # Independent solid-box mass moments I_i=m(h_j²+h_k²)/3.
            # The values used here are exactly represented except reciprocals,
            # which are rounded exactly once to match the public f32 state.
            inv_mass=f32(1./c['mass'])
            world=c['world']
            if world is None:
                inverse=F(3)/(2*F(c['mass']))
                world=(inverse,)*3
            d=tuple(map(f32,world))
            arm32=tuple(f32(a-b) for a,b in zip(point,p))
            torque32=cross32(arm32,j)
            a32=tuple(f32(sum_with_fixed_order([f32(d[i]*torque32[i]) if i==k else f32(0.*torque32[i]) for i in range(3)])) for k in range(3))
            # Preserve ordinary legacy multiplication then addition rounding.
            old_v=tuple(f32(a+f32(b*inv_mass)) for a,b in zip(v,j))
            old_w=tuple(f32(a+b) for a,b in zip(w,a32))
            old=row(c,old_v,old_w,False,0.)
            exact_arm=tuple(F(a)-F(b) for a,b in zip(point,p))
            exact_cross=cross(exact_arm,tuple(map(F,j)))
            exact_w=tuple(F(a)+F(b)*t for a,b,t in zip(w,d,exact_cross))
            wide_w=tuple(map(f32,exact_w))
            if c['group'] in ('ordinary','wake'):
                # Independent expected legacy exact f32 order. The ordinary
                # rotated case is not a claim of exact-real reciprocal math.
                new=old
            elif not all(map(math.isfinite,wide_w)):
                new=row(c,v,w,sleeping,timer)
            else:
                assert all(map(math.isfinite,old_v))
                new=row(c,old_v,wide_w,False,0.)
        out[c['label']]={'group':c['group'],'old':old,'corrected':new,
                          'exact_torque':None if exact_cross is None else list(map(str,exact_cross)),
                          'wide_angular':None if wide_w is None else vbits(wide_w)}
    assert out['sliver']['exact_torque']==['0','0','1']
    assert out['partial']['exact_torque']==['-8192','8193','1']
    assert out['mirror-translated']['exact_torque']==['0','0','-1']
    assert out['wide-arm']['exact_torque']==['0','0','256']
    assert out['wide-cross']['exact_torque']==['0','0',str(2**160)]
    assert out['locked']['wide_angular']=='00000000,00000000,00000000'
    assert out['unrepresentable']['wide_angular']=='00000000,00000000,inf'
    assert all((v['old']==v['corrected'])==(v['group'] in ('ordinary','wake','noop')) for v in out.values())
    return {'classification':'independent_fraction_and_ieee_f32_model_no_native_runtime','cases':out,
            'scope':'Exact represented off-center impulse fixtures; f32 prior operation order modeled, no native runtime, no CCD, force, center impulse, solver or broad exact arithmetic claim.'}

def sum_with_fixed_order(x):
    return f32(f32(x[0]+x[1])+x[2])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
    with open(a.out,'w') as f:
        json.dump(model(),f,sort_keys=True,indent=2);f.write('\n')
