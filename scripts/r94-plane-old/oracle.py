#!/usr/bin/env python3
"""R94 independent represented Plane finite-operation oracle; no Rust/JS execution."""
import argparse, json, math, re, struct
from fractions import Fraction as F
from pathlib import Path
S=0x80000000; INF=0x7f800000; NAN=0x7fc00000; MAX=0x7f7fffff; ONE=0x3f800000; M=0x7f600000; H=0x71800000; Q=0x3f13cd3a
X=[ONE,0,0]; Y=[0,ONE,0]; Z=[0,0,ONE]; ZERO=[0,0,0]; N=[Q,Q,Q|S]; AUTH=[ONE,ONE,ONE|S]; POS=[M,M,M]; NEG=[M|S]*3; OFF=[M,M,0]; NOFF=[M|S,M|S,0]; EPS=0x358637bd
def val(w):return struct.unpack('>f',struct.pack('>I',w))[0]
def finite(w):return w&INF!=INF
def frac(w):assert finite(w);return F.from_float(val(w))
def word(x):
    if math.isnan(x): return NAN
    try:return struct.unpack('>I',struct.pack('>f',x))[0]
    except OverflowError:return INF|(S if x<0 else 0)
def rn(x):
    if x<0:return rn(-x)|S
    if x==0:return 0
    if x>=frac(MAX)+F(2)**103:return INF
    lo,hi=0,MAX
    while lo<hi:
        m=(lo+hi+1)//2
        if frac(m)<=x:lo=m
        else:hi=m-1
    return min(range(lo,min(lo+1,MAX)+1),key=lambda w:(abs(frac(w)-x),w&1))
def op(a,b,fn):
    if finite(a)and finite(b):
        if fn=='/':q=frac(a)/frac(b)
        elif fn=='+':q=frac(a)+frac(b)
        else:q=frac(a)*frac(b)
        if q:return rn(q)
    x,y=val(a),val(b)
    if fn=='/':
        if y==0.0:return NAN if x==0.0 or math.isnan(x)else INF|((a^b)&S)
        return word(x/y)
    return word(x+y if fn=='+'else x*y)
def neg(a):return NAN if a==NAN else a^S
def dot(a,b):
    p=[op(x,y,'*')for x,y in zip(a,b,strict=True)]
    return op(op(p[0],p[1],'+'),p[2],'+')
def wide(a,b,d=0):
    if not all(map(finite,[*a,*b,d])):return None
    return sum((frac(i)*frac(j)for i,j in zip(a,b,strict=True)),F(0))+frac(d)
def cert(x):return x is not None and math.isfinite(float(x))and F.from_float(float(x))==x
def norm(a):
    if not all(map(finite,a))or all(x&~S==0 for x in a):return None
    squared=dot(a,a);assert 0<val(squared)<math.inf
    length=word(math.sqrt(val(squared)));assert val(length)>0
    return [op(x,length,'/')for x in a]
assert norm(AUTH)==N
def err(variant,context):return dict(error=variant,context=context)
def pv(n,d):return dict(plane=[*n,d])
def ctor(point,n):
    context='Plane::from_point_normal'
    if not all(map(finite,[*point,*n])):return err('NonFiniteInput',context),None,None
    n=norm(n)
    if n is None:return err('DegenerateInput',context),None,None
    d=neg(dot(n,point));old=pv(n,d);exact=-wide(n,point)
    if finite(d):return old,old,str(exact)
    r=rn(exact)
    return old,pv(n,r)if cert(exact)and finite(r)else err('InvalidRange',context),str(exact)
def new(n,d):
    context='Plane::new'
    if not all(map(finite,[*n,d])):return err('NonFiniteInput',context)
    n=norm(n)
    return pv(n,d)if n is not None else err('DegenerateInput',context)
def dist(n,d,p):
    old=op(dot(n,p),d,'+');q=wide(n,p,d);valid=all(map(finite,[*n,d,*p]))and any(w&~S for w in n)
    r=rn(q)if q is not None else old
    want=r if not finite(old)and valid and cert(q)and finite(r)else old
    return old,want,None if q is None else str(q),cert(q)
def ray(n,d,p,v):
    denom=dot(n,v);numer=op(dot(n,p),d,'+')
    if abs(val(denom))<=val(EPS):old=None
    else:
        old=op(neg(numer),denom,'/')
        if not finite(old)or val(old)<0:old=None
    exact=wide(n,p,d);valid=all(map(finite,[*n,d,*p,*v]))and any(w&~S for w in n)
    quotient=None if exact is None or not finite(denom)or val(denom)==0 else -exact/frac(denom)
    want=old
    # Deliberate narrow scope: no change to a previously finite Some, raw
    # denominator epsilon or nonfinite-denominator cases.
    if old is None and not finite(numer)and valid and cert(exact)and finite(denom)and abs(val(denom))>val(EPS)and quotient is not None:
        rounded=rn(quotient)
        if quotient>=0 and finite(rounded):
            # Independently verify the selected rational words survive f64
            # quotient and binary32 narrowing, not general exact rounding.
            assert word(float(exact)*-1/val(denom))==rounded
            want=rounded
    return old,want,denom,numer,None if exact is None else str(exact),None if quotient is None else str(quotient),cert(exact)

def cases():
    cc=[
      ('constructor_positive',POS,AUTH,True),('constructor_negative',NEG,AUTH,True),
      ('constructor_positive_out_of_range',[M,M,M|S],AUTH,True),('constructor_negative_out_of_range',[M|S,M|S,M],AUTH,True),
      ('constructor_ordinary_point',[ONE,0x40000000,0x40400000],[0,0,0x40000000],False),
      ('constructor_negative_axis',[ONE,0x40000000,0x40400000],[0,0,0xc0000000],False),
      ('constructor_signed_zero',ZERO,X,False),('constructor_nonfinite_point',[INF,0,0],X,False),
      ('constructor_nonfinite_normal',ZERO,[NAN,0,0],False),('constructor_zero_normal',ZERO,ZERO,False),
    ]
    nc=[('new_offset_with_scaled_normal',[0,0,0x40000000],0xc0800000),('new_signed_zero',X,S),
        ('new_nonfinite_offset',X,NAN),('new_zero_normal',ZERO,0),('new_nonfinite_normal',[INF,0,0],0)]
    dd=[
      ('distance_positive',N,0,POS,True),('distance_negative',N,0,NEG,True),
      ('distance_offset_positive',N,M|S,OFF,True),('distance_offset_negative',N,M,NOFF,True),
      ('distance_true_overflow',N,0,[M,M,M|S],False),('distance_true_negative_overflow',N,0,[M|S,M|S,M],False),
      ('distance_uncertified_tiny_tail',N,1,POS,False),('distance_finite_cancellation_retained',N,0,[H,ONE,H],False),
      ('distance_signed_zero',[ONE|S,0,0],S,[0,S,S],False),('distance_ordinary_positive',Z,0xc0800000,[0,0,0x40c00000],False),
      ('distance_ordinary_negative',Z,0xc0800000,ZERO,False),('distance_invalid_public_normal',[NAN,0,0],0,ZERO,False),
      ('distance_invalid_point',X,0,[INF,0,0],False),('distance_zero_public_normal',ZERO,M|S,POS,False),
    ]
    rr=[
      ('ray_positive',N,0,POS,[ONE|S,0,0],True),('ray_negative',N,0,NEG,X,True),
      ('ray_offset',N,M|S,OFF,[ONE|S,0,0],True),('ray_behind',N,0,POS,X,False),
      ('ray_true_range',N,0,POS,[0xbe800000,0,0],False),('ray_uncertified',N,1,POS,[ONE|S,0,0],False),
      ('ray_parallel',X,0,[ONE|S,0,0],Y,False),('ray_epsilon',X,0,[ONE|S,0,0],[EPS,0,0],False),
      ('ray_just_above_epsilon',X,0,[ONE|S,0,0],[EPS+1,0,0],False),('ray_negative_epsilon',X,0,X,[EPS|S,0,0],False),
      ('ray_ordinary',Z,0xc0800000,[0,0,0x41000000],[0,0,ONE|S],False),
      ('ray_nonunit_direction',Z,0xc0800000,[0,0,0x41000000],[0,0,0xc0000000],False),
      ('ray_signed_zero',X,0,ZERO,X,False),('ray_finite_cancellation_retained',N,0,[H,ONE,H],[ONE|S,0,0],False),
      ('ray_nonfinite_direction_old_some',X,0,[ONE|S,0,0],[INF,0,0],False),
      ('ray_nonfinite_origin',X,0,[NAN,0,0],X,False),
      ('ray_overflowed_denom_old_some',N,0,[ONE|S,0,0],[M,M,M],False),
      ('ray_nonfinite_public_offset',X,INF,[ONE|S,0,0],X,False),
    ]
    out=dict(schema='tria-r94-plane-represented-exact-v1',ctor=[],new=[],distance=[],ray=[])
    for name,p,n,red in cc:
        old,w,x=ctor(p,n);w=old if w is None else w
        assert (old!=w)==red,name
        out['ctor'].append(dict(name=name,point=p,normal=n,legacy=old,required=w,exactOffset=x,red=red))
    for name,n,d in nc:
        x=new(n,d);out['new'].append(dict(name=name,normal=n,d=d,legacy=x,required=x,red=False))
    for name,n,d,p,red in dd:
        old,w,x,exact=dist(n,d,p);assert (old!=w)==red,name
        out['distance'].append(dict(name=name,normal=n,d=d,point=p,legacy=old,required=w,exact=x,certified=exact,red=red))
    for name,n,d,p,v,red in rr:
        old,w,denom,numer,x,t,exact=ray(n,d,p,v);assert (old!=w)==red,name
        out['ray'].append(dict(name=name,normal=n,d=d,origin=p,direction=v,legacyNumerator=numer,legacyDenominator=denom,legacy=old,required=w,exactNumerator=x,exactParameter=t,certified=exact,red=red))
    assert [len(out[k])for k in ('ctor','new','distance','ray')]==[10,5,14,18]
    assert sum(q['red']for kind in ('ctor','new','distance','ray')for q in out[kind])==11
    assert [r['required']for r in out['distance'][:4]]==[0x7f015393,0xff015393,0x7e0a9c96,0xfe0a9c96]
    assert [r['required']for r in out['ray'][:3]]==[M,M,0x7e70151b]
    assert next(x for x in out['distance']if x['name']=='distance_signed_zero')['required']==S
    assert next(x for x in out['ray']if x['name']=='ray_signed_zero')['required']==S
    assert next(x for x in out['ray']if x['name']=='ray_just_above_epsilon')['required']==0x497423fe
    return out
def w(x):return f'0x{x:08x}'
def v(x):return '['+', '.join(map(w,x))+']'
def b(x):return 'true'if x else 'false'
def obs(x):
    if 'plane'in x:return 'PlaneObservation::Plane('+v(x['plane'])+')'
    return f'PlaneObservation::Error(MathError::{x["error"]} {{ context: "{x["context"]}" }})'
def opt(x):return 'None'if x is None else 'Some('+w(x)+')'
def render(e):
    groups=[]
    for kind,typ,name in [('ctor','CtorCase','CTORS'),('new','NewCase','NEWS'),('distance','DistanceCase','DISTANCES'),('ray','RayCase','RAYS')]:
        lines=[f'const {name}: [{typ}; {len(e[kind])}] = [']
        for r in e[kind]:
            fields=[f'name: "{r["name"]}"',f'normal: {v(r["normal"])}']
            if kind in ('new','distance','ray'):fields.append('d: '+w(r['d']))
            if kind in ('ctor','distance'):fields.append('point: '+v(r['point']))
            if kind=='ray':fields.extend(['origin: '+v(r['origin']),'direction: '+v(r['direction']),'legacy_numerator: '+w(r['legacyNumerator']),'legacy_denominator: '+w(r['legacyDenominator'])])
            cv=obs if kind in ('ctor','new')else opt if kind=='ray'else w
            fields.extend(['legacy: '+cv(r['legacy']),'required: '+cv(r['required']),'red: '+b(r['red'])])
            lines.append('    '+typ+' { '+', '.join(fields)+' },')
        lines.append('];');groups.append('\n'.join(lines))
    return '\n\n'.join(groups)+'\n'
def tokens(text):
    ts=re.findall(r'"(?:\\.|[^"\\])*"|0x[0-9a-f]+|[A-Za-z_]\w*|\d+|[^\s]',text)
    # Only Rustfmt optional array/struct trailing commas; no tuple syntax
    # is normalized; all exact field names, words, strings and order remain.
    return [x for i,x in enumerate(ts)if not(x==','and i+1<len(ts)and ts[i+1]in (']','}'))]
def main():
    p=argparse.ArgumentParser();p.add_argument('--emit-rust',action='store_true');p.add_argument('--fixture',type=Path);a=p.parse_args();e=cases();expected=render(e)
    if a.emit_rust:print(expected,end='');return
    if a.fixture:
        s=a.fixture.read_text();a0='// BEGIN INDEPENDENT FIXTURE WORDS\n';a1='// END INDEPENDENT FIXTURE WORDS'
        assert s.count(a0)==s.count(a1)==1
        assert tokens(s.split(a0,1)[1].split(a1,1)[0])==tokens(expected)
    print(json.dumps(e,sort_keys=True,indent=2))
if __name__=='__main__':main()
