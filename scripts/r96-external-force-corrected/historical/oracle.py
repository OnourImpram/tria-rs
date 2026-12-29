#!/usr/bin/env python3
"""Independent exact binary32/fraction oracle for the bounded R96 force contract.
Pure model only: it does not run Rust or a physics simulation.
"""
import argparse,hashlib,json,re,struct
from fractions import Fraction as F
from pathlib import Path

NAN=0x7fc00000;INF=0x7f800000;SIGN=0x80000000;H=0x7f000000;NZ=SIGN
ZERO=(0,0,0)
def power(e):return F(2)**e
def finite_word(w):return (w&INF)!=INF
def nan(w):return (w&INF)==INF and bool(w&0x007fffff)
def negative(w):return bool(w&SIGN)
def fraction(w):
    assert finite_word(w)
    e=(w>>23)&255;m=w&0x7fffff
    v=F(m if e==0 else (1<<23)+m)*power(-149 if e==0 else e-127-23)
    return -v if negative(w) else v
def ties_even(r):
    q,s=divmod(r.numerator,r.denominator);return q+int(s*2>r.denominator or s*2==r.denominator and q&1)
def rounded(v,negative_zero=False):
    v=F(v)
    if v==0:return SIGN if negative_zero else 0
    sign=SIGN if v<0 else 0;m=abs(v)
    e=m.numerator.bit_length()-m.denominator.bit_length()
    if m<power(e):e-=1
    if e<-126:
        n=ties_even(m/power(-149));assert n<=1<<23
        return sign|n
    n=ties_even(m/power(e-23))
    if n==1<<24:n>>=1;e+=1
    if e>127:return sign|INF
    assert (1<<23)<=n<(1<<24)
    return sign|((e+127)<<23)|(n-(1<<23))
def w(x):return rounded(F(x))
def v(*values):return tuple(w(x) for x in values)
def add(a,b):
    if nan(a)or nan(b):return NAN
    if not finite_word(a)or not finite_word(b):
        if not finite_word(a)and not finite_word(b)and a!=b:return NAN
        return a if not finite_word(a)else b
    return rounded(fraction(a)+fraction(b),a==NZ and b==NZ)
def sub(a,b):return add(a,b^SIGN)
def mul(a,b):
    if nan(a)or nan(b):return NAN
    sign=negative(a)^negative(b)
    if not finite_word(a)or not finite_word(b):
        if (a&~SIGN)==0 or (b&~SIGN)==0:return NAN
        return (SIGN if sign else 0)|INF
    return rounded(fraction(a)*fraction(b),sign)
def vector_add(a,b):return tuple(add(x,y)for x,y in zip(a,b,strict=True))
def cross(a,b):return tuple(sub(mul(a[(i+1)%3],b[(i+2)%3]),mul(a[(i+2)%3],b[(i+1)%3]))for i in range(3))
def good(xs):return all(finite_word(x)for x in xs)
def obs(force,torque,sleeping,timer):return {'force':list(force),'torque':list(torque),'sleeping':sleeping,'timer':timer}
def case(name,method='Point',position=ZERO,point=ZERO,value=ZERO,force=ZERO,torque=ZERO,role='Dynamic',sleeping=True,timer=w(F(3,4)),red=False,recovery=False):
    return dict(name=name,method=method,role=role,position=list(position),point=list(point),value=list(value),before=obs(force,torque,sleeping,timer),red=red,recovery=recovery)
R=[
 case('center_force_overflow','Force',value=(H,w(5),0),force=(H,NZ,w(3)),torque=v(1,2,3),red=True),
 case('center_torque_overflow','Torque',value=(H|SIGN,w(5),0),torque=(H|SIGN,NZ,w(3)),force=v(1,2,3),red=True),
 case('wide_arm',position=(H|SIGN,0,0),point=(H,0,0),value=v(0,F(1,2),0),red=True,recovery=True),
 case('wide_arm_mirror',position=(H,0,0),point=(H|SIGN,0,0),value=v(0,F(1,2),0),red=True,recovery=True),
 case('cross_cancel',point=(H,H,0),value=v(2,2,0),force=v(3,-2,1),torque=v(5,-7,3),red=True,recovery=True),
 case('prior_torque_cancel',point=(H,0,0),value=v(0,2,0),torque=(0,0,H|SIGN),red=True,recovery=True),
 case('max_boundary',point=(H,0,0),value=v(0,2,0),torque=(0,0,w(-power(104))),red=True,recovery=True),
 case('overflow_midpoint',point=(H,0,0),value=v(0,2,0),torque=(0,0,w(-power(103))),red=True),
 case('uncertified_residual',position=(H|SIGN,0,0),point=v(1,0,0),value=v(0,2,0),torque=(0,0,H|SIGN),red=True),
 case('torque_true_overflow',point=(H,0,0),value=v(0,2,0),red=True),
 case('force_true_overflow',point=v(0,1,0),value=(H,w(1),0),force=(H,0,0),torque=v(4,5,6),red=True),
 case('wide_zero_force',position=(H|SIGN,0,0),point=(H,0,0),force=v(1,2,3),torque=v(4,5,6),red=True,recovery=True),
 case('ordinary_point',position=v(3,4,5),point=v(5,3,7),value=v(1,2,3),force=v(-2,4,0),torque=v(2,-4,8)),
 case('ordinary_force','Force',value=v(2,-1,4),force=v(-3,6,-2),torque=v(5,-7,2),sleeping=False,timer=w(F(1,4))),
 case('ordinary_torque','Torque',value=v(2,-1,4),force=v(5,-7,2),torque=v(-3,6,-2),sleeping=False,timer=w(F(1,4))),
 case('ordinary_finite_lost_arm',position=v(1,0,0),point=(H,H,0),value=v(1,1,0),torque=v(1,2,3)),
 case('signed_force','Force',value=(NZ,0,NZ),force=(NZ,NZ,0),torque=(NZ,0,NZ)),
 case('signed_torque','Torque',value=(NZ,0,NZ),torque=(NZ,NZ,0),force=(NZ,0,NZ)),
 case('signed_point',position=(NZ,0,NZ),point=(NZ,0,NZ),value=(NZ,0,NZ),force=(NZ,NZ,0),torque=(NZ,0,NZ)),
 case('zero_point',position=v(3,4,5),point=v(3,4,5),value=v(2,-1,4),force=v(1,2,3),torque=v(4,5,6)),
 # Original one-body fixed/kinematic non-wake and invalid input behavior.
 *[case(role.lower()+'_'+method.lower(),method=method,role=role,position=v(1,2,3),point=v(2,3,4),value=v(3,4,5),force=(NZ,w(2),w(3)),torque=v(4,5,6))for role in ('Fixed','Kinematic')for method in ('Force','Torque','Point')],
 case('invalid_force_nan','Force',value=(NAN,w(1),0),force=(NZ,w(2),w(3))),
 case('invalid_force_inf','Force',value=(INF,0,0),force=(NZ,w(2),w(3))),
 case('invalid_torque_inf','Torque',value=(INF|SIGN,0,0),torque=(NZ,w(2),w(3))),
 case('invalid_torque_nan','Torque',value=(0,NAN,0),torque=(NZ,w(2),w(3))),
 case('invalid_point_nan',point=(0,NAN,0),value=v(1,2,3),force=(NZ,w(2),w(3)),torque=v(4,5,6)),
 case('invalid_point_inf',point=(INF,0,0),value=v(1,2,3),force=(NZ,w(2),w(3)),torque=v(4,5,6)),
 case('invalid_point_force_nan',point=v(1,2,3),value=(NAN,0,0),force=(NZ,w(2),w(3)),torque=v(4,5,6)),
 case('invalid_point_force_inf',point=v(1,2,3),value=(0,INF|SIGN,0),force=(NZ,w(2),w(3)),torque=v(4,5,6)),
]
def legacy(c):
    b=c['before'];f,t=tuple(b['force']),tuple(b['torque']);a=tuple(c['value']);p=c['point'];pos=c['position'];method=c['method']
    if c['role']!='Dynamic'or not good(a)or method=='Point'and not good(p):return b
    if method!='Torque':f=vector_add(f,a)
    if method=='Torque':t=vector_add(t,a)
    if method=='Point':t=vector_add(t,cross(tuple(sub(x,y)for x,y in zip(p,pos,strict=True)),a))
    return obs(f,t,False,0)
def exact_tau(c,i):
    p,s,a=map(lambda q:list(map(fraction,q)),(c['point'],c['position'],c['value']))
    j,k=(i+1)%3,(i+2)%3
    # independent exact dyadic distributive expression with original represented coordinates
    return fraction(c['before']['torque'][i])+p[j]*a[k]-s[j]*a[k]-p[k]*a[j]+s[k]*a[j]
def target(c,l):
    b=c['before'];out=tuple(l['force']);t=list(l['torque'])
    if good(out)and good(t):return l
    if not good(out)or c['method']!='Point':return b
    for i,x in enumerate(t):
        if finite_word(x):continue
        q=exact_tau(c,i)
        # For these selected witnesses the exact final sum fits one f64 or deliberately
        # does not; the independent target is not a universal compensated-sum algorithm.
        if F(float(q))!=q:return b
        y=rounded(q)
        if not finite_word(y):return b
        t[i]=y
    return obs(out,t,False,0)
def unrelated(c):
    dyn=c['role']=='Dynamic'
    return c['position']+list(v(F(1,64),F(-1,32),0))+[w(F(-1,64)),w(F(1,32)),NZ]+list(v(3,3,3)if dyn else ZERO)+list(v(F(1,2),F(-1,2),F(1,2),F(-1,2)))+[w(2 if dyn else 0),w(F(1,8)),w(F(1,4)),w(F(1,4)),w(F(1,2))]+list(v(1,1,1))+[int(c['role']=='Kinematic'),0]
def wanted():
    rows=[]
    for c in R:
        l=legacy(c);d=target(c,l)
        assert (d!=l)==c['red'],c['name']
        if c['recovery']:assert d!=l and d['sleeping'] is False and good(d['force'])and good(d['torque'])
        exact=None
        if c['method']=='Point'and c['role']=='Dynamic'and good(c['value'])and good(c['point']):
            q=[exact_tau(c,i)for i in range(3)]
            exact=[{'numerator':str(x.numerator),'denominator':str(x.denominator),'oneF64':F(float(x))==x,'nearestF32':rounded(x)}for x in q]
        rows.append({**c,'legacy':l,'required':d,'other':unrelated(c),'exactTau':exact})
    assert len(rows)==34 and sum(q['red']for q in rows)==12 and sum(q['recovery']for q in rows)==6
    # Explicit independent boundary assertions.
    q={x['name']:x for x in rows}
    assert q['ordinary_finite_lost_arm']['exactTau'][2]['numerator']=='2' and q['ordinary_finite_lost_arm']['required']['torque'][2]==w(3)
    assert q['max_boundary']['required']['torque'][2]==0x7f7fffff
    assert q['overflow_midpoint']['exactTau'][2]['nearestF32']==INF
    assert q['uncertified_residual']['exactTau'][2]['oneF64'] is False
    return rows

def debug_obs(o):
    return 'Accum { force: '+str(o['force'])+', torque: '+str(o['torque'])+', sleeping: '+str(o['sleeping']).lower()+', timer: '+str(o['timer'])+' }'
def marker(c,a,comp):
    return ('R96_FORCE_ROW case='+c['name']+' method='+c['method']+' role='+c['role']+
      ' position='+str(c['position'])+' point='+str(c['point'])+' value='+str(c['value'])+
      ' before='+debug_obs(c['before'])+' legacy='+debug_obs(c['legacy'])+' actual='+debug_obs(a)+
      ' compared='+debug_obs(comp)+' required='+debug_obs(c['required'])+
      ' other_before='+str(c['other'])+' other_after='+str(c['other']))
def reference(rows):
    old=[marker(c,c['legacy'],c['legacy'])for c in rows]
    desired=[marker(c,c['required'],c['required'])for c in rows]
    ordinary='R96_FORCE_WORLD case=ordinary_step position='+str(list(v(F(9,8),F(9,4),F(27,8))))+' velocity='+str(list(v(F(1,2),1,F(3,2))))+' accum='+debug_obs(obs(ZERO,ZERO,False,0))+' contacts=0 triggers=0 control_exact=true'
    c=next(c for c in rows if c['name']=='torque_true_overflow')
    rejected='R96_FORCE_WORLD case=rejected_step accum='+debug_obs(c['before'])+' other='+str(c['other'])+' contacts=0 triggers=0 control_exact=true'
    return {'oldRows':old,'desiredCanonicalRows':desired,'ordinaryWorld':ordinary,'desiredOnlyRejectedWorld':rejected,'oldRawRows':35,'desiredRawRows':36,'oldNamedRed':12,'oldNamedHealthy':5,'desiredNamedPass':17}

def rust_words(xs):return '['+', '.join(f'0x{x:08x}' for x in xs)+']'
def rust_obs(o):
    return 'Accum { force: '+rust_words(o['force'])+', torque: '+rust_words(o['torque'])+', sleeping: '+str(o['sleeping']).lower()+', timer: '+f'0x{o["timer"]:08x}'+' }'
def fixture_cases(rows):
    lines=['// BEGIN FROZEN R96 CASES']
    for c in rows:
        lines += ['    Case {',
           f'        name: "{c["name"]}", method: Method::{c["method"]}, role: Role::{c["role"]},',
           f'        position: {rust_words(c["position"])}, point: {rust_words(c["point"])},',
           f'        value: {rust_words(c["value"])}, before: {rust_obs(c["before"])},',
           f'        legacy: {rust_obs(c["legacy"])},',
           f'        required: {rust_obs(c["required"])}, recovery: {str(c["recovery"]).lower()},',
           '    },']
    lines+=['// END FROZEN R96 CASES']
    return '\n'.join(lines)
def check_fixture(path,rows):
    actual=path.read_text();m=re.search(r'(?s)// BEGIN FROZEN R96 CASES.*?// END FROZEN R96 CASES',actual);assert m
    # Whitespace and syntactically optional closing comma only. Independent
    # literal tokens remain fixed; actual formatter byte proof is separate.
    norm=lambda s:re.sub(r',(?=[}\]])','',re.sub(r'\s+','',s))
    assert norm(m[0])==norm(fixture_cases(rows))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--fixture',type=Path);a.add_argument('--emit-cases',action='store_true');x=a.parse_args();rows=wanted()
    if x.fixture:check_fixture(x.fixture,rows)
    if x.emit_cases:print(fixture_cases(rows))
    else:print(json.dumps({'schema':'tria-r96-external-force-exact-dyadic-v1','scope':'Pure authored f32 model, no Rust runtime','rows':rows,'rowCount':len(rows),'oldRed':12,'healthyRows':len(rows)-12,'recoveryRows':6,'typedOrRoleNoOpRows':14,'rawReferences':reference(rows),'worldOrdinary':{'position':list(v(F(9,8),F(9,4),F(27,8))),'velocity':list(v(F(1,2),1,F(3,2))),'accumulatorsAfter':obs(ZERO,ZERO,False,0)}},sort_keys=True,indent=2))
