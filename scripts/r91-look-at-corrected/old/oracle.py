#!/usr/bin/env python3
"""Pure independent R91 look-at known-answer arithmetic; not native runtime."""
import argparse, decimal, json, math, re, struct
from fractions import Fraction as F
from pathlib import Path
D=decimal.Decimal; decimal.getcontext().prec=100
MAX=0x7f7fffff

def f(w):return struct.unpack('>f',struct.pack('>I',w))[0]
def f32(x):
    try:return struct.unpack('>f',struct.pack('>f',x))[0]
    except OverflowError:return math.copysign(math.inf,x)
def w(x):return 0x7fc00000 if math.isnan(x) else struct.unpack('>I',struct.pack('>f',f32(x)))[0]
def finite(w0):return w0&0x7f800000!=0x7f800000

def frac(w0):
    assert finite(w0);e=(w0>>23)&255;s=w0&0x7fffff
    if e:s+=1<<23;e-=150
    else:e=-149
    return F(-s if w0>>31 else s)*F(2)**e

def round_dec(v):
    # Independent nearest-even against adjacent represented finite words.
    if v<0:return round_dec(-v)|0x80000000
    if v==0:return 0
    if v>=D(frac(MAX).numerator)/D(frac(MAX).denominator)+D(2)**103:
        return 0x7f800000
    n=w(float(v));n=min(n,MAX)
    ds=lambda z:D(frac(z).numerator)/D(frac(z).denominator)
    return min((k for k in (n-1,n,n+1)if 0<=k<=MAX),key=lambda k:(abs(ds(k)-v),k&1))

def dec(v):return D(v.numerator)/D(v.denominator)
def round_frac(v):return round_dec(dec(v))
def add(a,b):return f32(a+b)
def sub(a,b):return f32(a-b)
def mul(a,b):return f32(a*b)
def dot(a,b):return add(add(mul(a[0],b[0]),mul(a[1],b[1])),mul(a[2],b[2]))
def cross32(a,b):return tuple(sub(mul(a[i],b[j]),mul(a[j],b[i]))for i,j in ((1,2),(2,0),(0,1)))
def normal(v):
    sq=dot(v,v);normal=lambda x:math.isfinite(x)and abs(x)>=2.**-126
    length=f32(math.sqrt(sq)) if normal(sq)or all(x==0 for x in v) else f32(math.hypot(f32(math.hypot(v[0],v[1])),v[2]))
    if normal(length):return tuple(f32(x/length)for x in v)
    if all(map(math.isfinite,v))and any(v):
        m=max(map(abs,v));s=tuple(f32(x/m)for x in v);l=f32(math.sqrt(dot(s,s)));return tuple(f32(x/l)for x in s)
    return None

def towords(v):return None if v is None else list(map(w,v))
def legacy(case):
    eye,target,up=(tuple(map(f,case[k]))for k in ('eye','target','up'));delta=tuple(sub(a,b)for a,b in zip(target,eye));a=normal(delta);b=normal(up)if a is not None else None;c=cross32(a,b)if b is not None else None;s=normal(c)if c is not None else None;y=cross32(s,a)if s is not None else None;t=None if y is None else (-dot(s,eye),-dot(y,eye),dot(a,eye))
    mat=None if t is None else [s[0],y[0],-a[0],0.,s[1],y[1],-a[1],0.,s[2],y[2],-a[2],0.,*t,1.]
    return dict(delta=towords(delta),forward=towords(a),up=towords(b),cross=towords(c),side=towords(s),corrected_up=towords(y),translation=towords(t),raw=towords(mat),result=towords(mat)if mat is not None and all(map(math.isfinite,mat))else None)

def exact_cross(a,b):return [a[i]*b[j]-a[j]*b[i]for i,j in ((1,2),(2,0),(0,1))]
def exact_rows(case):
    if not all(finite(x)for k in ('eye','target','up')for x in case[k]):return None
    eye,target,up=[[frac(x)for x in case[k]]for k in ('eye','target','up')];delta=[a-b for a,b in zip(target,eye)];side=exact_cross(delta,up)
    if not any(delta)or not any(side):return dict(delta=list(map(str,delta)),cross=list(map(str,side)),zero=True)
    norm=lambda x:[dec(v)/sum(dec(t*t)for t in x).sqrt()for v in x]
    forward=norm(delta);right=norm(side);corrected=exact_cross(right,forward)
    axes=[[round_dec(v)for v in q]for q in (right,corrected,forward)];s,y,a=axes
    tv=[-sum(frac(x)*v for x,v in zip(s,eye)),-sum(frac(x)*v for x,v in zip(y,eye)),sum(frac(x)*v for x,v in zip(a,eye))];t=list(map(round_frac,tv))
    c=lambda u:0 if u&0x7fffffff==0 else u
    matrix=[s[0],y[0],a[0]^0x80000000,0,s[1],y[1],a[1]^0x80000000,0,s[2],y[2],a[2]^0x80000000,0,*t,w(1.)]
    certify_delta=all(F(float(x))==x for x in delta);certify_cross=all(F(float(x))==x for x in side)
    return dict(delta=list(map(str,delta)),cross=list(map(str,side)),zero=False,certify_delta=certify_delta,certify_cross=certify_cross,axes=axes,translation=list(map(str,tv)),required=[c(u)for u in matrix]if all(finite(x)for x in matrix)else None)

def cases():
    H=2.**127;L=H*1.75;s=2.**124;U=2.**100;zero=(0.,0.,0.);Y=(0.,1.,0.);Z=(0.,0.,1.)
    raw=[]
    def push(name,e,t,u,classification,ray):raw.append(dict(name=name,eye=list(map(w,e)),target=list(map(w,t)),up=list(map(w,u)),classification=classification,ray=ray))
    push('overflow_delta_positive',(H,0.,0.),(-H,0.,0.),Y,'recover',False)
    push('overflow_delta_negative',(-H,0.,0.),(H,0.,0.),Y,'recover',False)
    for name,k,rev in [('near_parallel_unit',2.**-14,False),('near_parallel_reverse',2.**-14,True),('near_parallel_small',2.**-40,False),('near_parallel_large',2.**40,False)]:
        a=(16384*k,16383*k,0.);b=(16383*k,16382*k,0.);push(name,zero,b if rev else a,a if rev else b,'recover',True)
    push('translation_dot_overflow',(L,L,L),(L-2*s,L-2*s,L+s),(-2.,1.,-2.),'recover',False)
    push('translation_dot_mirror',(-L,-L,-L),(-L+2*s,-L+2*s,-L-s),(2.,-1.,2.),'recover',False)
    push('ordinary_z',(0.,0.,5.),zero,Y,'healthy',True)
    push('ordinary_roll',(0.,0.,5.),zero,(1.,0.,0.),'healthy',True)
    push('ordinary_x_translated',(2.,3.,4.),(3.,3.,4.),Y,'healthy',True)
    push('ordinary_oblique',(3.,2.,1.),zero,Y,'healthy',True)
    push('ordinary_scaled_up',(0.,0.,5.),zero,(0.,8.,0.),'healthy',True)
    push('ordinary_signed_zero',(-0.,0.,-0.),(-0.,0.,-1.),(-0.,1.,-0.),'healthy',True)
    push('large_already_finite',(H*0.5,0.,0.),zero,Y,'healthy',False)
    push('near_parallel_already_finite',zero,(1.,1.,0.),(1.,1.+2.**-10,0.),'healthy',True)
    push('same_eye_target',(1.,2.,3.),(1.,2.,3.),Y,'deny',False)
    push('zero_up',zero,Z,zero,'deny',False)
    push('parallel',zero,Y,Y,'deny',False)
    push('antiparallel',zero,Y,(0.,-1.,0.),'deny',False)
    push('prior_exact_parallel',(1.,1.,1.),zero,(1.,1.,1.),'deny',False)
    push('nonfinite_eye',(math.nan,0.,0.),Z,Y,'deny',False)
    push('nonfinite_target',zero,(0.,0.,math.inf),Y,'deny',False)
    push('nonfinite_up',zero,Z,(0.,math.inf,0.),'deny',False)
    push('unrepresentable_translation',(f(MAX),f(MAX),0.),zero,Z,'deny',False)
    push('uncertified_difference',(1.,0.,0.),(U,U,0.),(1.,1.,0.),'deny',False)
    assert len(raw)==26
    return raw

def model(row):
    old=legacy(row);ex=exact_rows(row);kind=row['classification']
    if kind=='recover':
        assert old['result'] is None and ex and not ex['zero']and ex['certify_delta']and ex['certify_cross']and ex['required'] is not None
        want=ex['required']
    elif kind=='healthy':assert old['result']is not None;want=old['result']
    else:
        assert old['result'] is None
        assert ex is None or ex['zero']or ex['required']is None or not ex['certify_delta'] or not ex['certify_cross']
        want=None
    return {**row,'old':old['result'],'required':want,'legacyTrace':old,'exact':ex}

def fixture_literals(rows,rust):
    blocks=re.findall(r'    Case \{\n(.*?)\n    \},',rust,re.S);assert len(blocks)==len(rows)
    for b,row in zip(blocks,rows,strict=True):
        assert f'name: "{row["name"]}",'in b
        for k in ('eye','target','up','old','required'):
            m=re.search(r'^        '+k+r': (.*),$',b,re.M);assert m,(row['name'],k)
            value=row[k];words=[int(x,16)for x in re.findall(r'0x([0-9a-f]{8})',m[1])]
            if value is None:assert m[1]=='None'
            else:assert words==value,(row['name'],k)
        assert 'ray: '+str(row['ray']).lower()+','in b
    names=re.findall(r'^#\[test\]\s*\nfn (r91_\w+)\(',rust,re.M)
    assert names==['r91_'+r['name']for r in rows[:8]]+['r91_retained_finite_views','r91_retained_invalid_views','r91_projection_denials']
    return names

def main():
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path);p.add_argument('--fixture',type=Path);a=p.parse_args()
    current=cases()
    if a.inputs:assert json.loads(a.inputs.read_bytes())['cases']==current
    rows=[model(r)for r in current];assert sum(r['classification']=='recover'for r in rows)==8 and sum(r['classification']=='healthy'for r in rows)==8 and sum(r['classification']=='deny'for r in rows)==10
    names=fixture_literals(rows,a.fixture.read_text())if a.fixture else ['r91_'+r['name']for r in rows[:8]]+['r91_retained_finite_views','r91_retained_invalid_views','r91_projection_denials']
    print(json.dumps(dict(schema='tria-r91-look-at-independent-expected-v1',cases=rows,tests=names,expectedRuntimeOld=dict(recoveryFailures=8,healthyPasses=3),expectedRuntimeCorrected=dict(passed=11,failed=0),raw=dict(lookAtRows=26,cameraRows=26,projectionRows=1),scope='represented finite legacy-failure camera view only; no extreme projection or generalized parity claim'),sort_keys=True,indent=2))
if __name__=='__main__':main()
