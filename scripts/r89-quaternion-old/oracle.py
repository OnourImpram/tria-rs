#!/usr/bin/env python3
"""Independent R89 represented quaternion oracle, no Tria runtime."""
from fractions import Fraction as F
import json
ZERO=0;SGN=0x80000000;INF=0x7f800000;QNAN=0x7fc00000;MAX=0x7f7fffff
def sign(w):return -1 if w&SGN else 1
def nan(w):return w&0x7f800000==0x7f800000 and w&0x7fffff!=0
def inf(w):return w&0x7fffffff==INF
def zero(w):return w&0x7fffffff==0
def finite(w):return w&0x7f800000!=0x7f800000
def normal(w):return finite(w) and w&0x7f800000!=0
def frac(w):
 if not finite(w):return None
 e=(w>>23)&255;sig=w&0x7fffff
 return sign(w)*F((sig|0x800000)if e else sig)*F(2)**(e-150 if e else -149)
def ties(n,d):
 q,r=divmod(n,d)
 return q+(2*r>d or (2*r==d and q%2==1))
def rr(v,negzero=False):
 if not v:return SGN if negzero else 0
 s=SGN if v<0 else 0;v=abs(v);n,d=v.numerator,v.denominator
 e=n.bit_length()-d.bit_length()
 if v<F(2)**e:e-=1
 if e< -126:
  a=v*F(2)**149;q=ties(a.numerator,a.denominator)
  return s|q
 a=v*F(2)**(23-e);q=ties(a.numerator,a.denominator)
 if q==1<<24:q>>=1;e+=1
 if e>127:return s|INF
 assert (1<<23)<=q<(1<<24)
 return s|((e+127)<<23)|(q-(1<<23))
def neg(w):return w^SGN
def add(a,b):
 if nan(a)or nan(b):return QNAN
 if inf(a)or inf(b):
  if inf(a)and inf(b)and sign(a)!=sign(b):return QNAN
  return a if inf(a)else b
 return rr(frac(a)+frac(b),zero(a)and zero(b)and bool(a&SGN)and bool(b&SGN))
def sub(a,b):return add(a,neg(b))
def mul(a,b):
 if nan(a)or nan(b)or(inf(a)and zero(b))or(inf(b)and zero(a)):return QNAN
 s=bool((a^b)&SGN)
 if inf(a)or inf(b):return INF|(SGN if s else 0)
 return rr(frac(a)*frac(b),s)
def div(a,b):
 if nan(a)or nan(b)or(zero(a)and zero(b))or(inf(a)and inf(b)):return QNAN
 s=bool((a^b)&SGN)
 if inf(a)or zero(b):return INF|(SGN if s else 0)
 if inf(b)or zero(a):return SGN if s else 0
 return rr(frac(a)/frac(b),s)
def sqrt(a):
 if nan(a)or sign(a)<0 and not zero(a):return QNAN
 if zero(a)or inf(a):return a
 x=frac(a);l,h=0,MAX
 while l<h:
  m=(l+h+1)//2
  if frac(m)**2<=x:l=m
  else:h=m-1
 if frac(l)**2==x:return l
 r=l+1;mid=(frac(l)+frac(r))/2
 return r if x>mid**2 or (x==mid**2 and r%2==0)else l
def hx(q):return [f"{w:08x}"for w in q]
def ax(s):return rr(F(s))
def dot(q):
 seq=[mul(x,x)for x in q];s=seq[0]
 for x in seq[1:]:s=add(s,x)
 return s
def qnormalize(q):
 squared=dot(q)
 if normal(squared):
  inv=div(0x3f800000,sqrt(squared));return [mul(x,inv)for x in q]
 if nan(squared):return None
 scale=max(x&0x7fffffff for x in q if not nan(x))
 if zero(scale)or not finite(scale):return None
 unit=[div(x,scale)for x in q]
 inv=div(0x3f800000,sqrt(dot(unit)));return [mul(x,inv)for x in unit]
def cross(a,b):
 return [sub(mul(a[1],b[2]),mul(a[2],b[1])),sub(mul(a[2],b[0]),mul(a[0],b[2])),sub(mul(a[0],b[1]),mul(a[1],b[0]))]
def crossq(a,b):
 return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def f64exact(x):
 if not x:return True
 assert x.denominator&(x.denominator-1)==0
 n=abs(x.numerator);tail=(n&-n).bit_length()-1;odd=n>>tail
 exponent=(tail-(x.denominator.bit_length()-1))
 high=exponent+odd.bit_length()-1
 return odd.bit_length()<=53 and high<=1023 and exponent>=-1074
def rational(x):return [str(x.numerator),str(x.denominator)]
def model(q,v):
 qn=qnormalize(q)
 o=None;tc=None;old=None;cert=None;exact=None
 if qn is not None:
  tc=[mul(x,ax(2))for x in cross(qn[1:],v)]
  o=[add(add(a,mul(b,qn[0])),c)for a,b,c in zip(v,tc,cross(qn[1:],tc))]
  old=o if all(map(finite,o))else None
 if qn is not None and all(map(finite,v)) and all(map(finite,qn)):
  w,x,y,z=map(frac,qn);a=list(map(frac,v));u=[x,y,z]
  # Independent rational derivations: explicit coefficient matrix and
  # represented original algebra, not an ideal real-valued re-normalization.
  c=[[1-2*y*y-2*z*z,2*x*y-2*w*z,2*x*z+2*w*y],[2*x*y+2*w*z,1-2*x*x-2*z*z,2*y*z-2*w*x],[2*x*z-2*w*y,2*y*z+2*w*x,1-2*x*x-2*y*y]]
  ct=[x*2 for x in crossq(u,a)];lhs=[aa+w*bb+cc for aa,bb,cc in zip(a,ct,crossq(u,ct))]
  terms=[[k*b for k,b in zip(row,a)]for row in c];r=[sum(row,F(0))for row in terms]
  assert r==lhs
  for x0 in [*r,*[k for row in c+terms for k in row]]:
   assert f64exact(x0)==(F(float(x0))==x0)
  cert={"coefficientsExactF64":all(f64exact(k)for row in c for k in row),"productsExactF64":all(f64exact(k)for row in terms for k in row),"rowsExactF64":all(f64exact(k)for k in r),"narrowedFinite":all(finite(rr(k))for k in r)}
  exact={"coefficients":[[rational(k)for k in row]for row in c],"terms":[[rational(k)for k in row]for row in terms],"rowSums":[rational(k)for k in r],"narrowedReference":hx(rr(k)for k in r),"certificate":cert}
  if old is not None:desired=old;classification="old_finite_retained"
  elif all(cert.values()):desired=[rr(k)for k in r];classification="recover_exact_rows"
  else:
   desired=None;classification="unrepresentable_narrow"if not cert["narrowedFinite"]else "uncertified_coefficient"if not cert["coefficientsExactF64"]else "uncertified_product"if not cert["productsExactF64"]else "uncertified_row"
 else:
  desired=old;classification="invalid_quaternion"if qn is None else "nonfinite_vector"
 return dict(qInput=hx(q),vInput=hx(v),normalized=None if qn is None else hx(qn),legacyTwiceCross=None if tc is None else hx(tc),legacyRaw=None if o is None else hx(o),old=None if old is None else hx(old),desired=None if desired is None else hx(desired),classification=classification,exact=exact)
H=1<<127;T=1
CASES=[
 ("z_half",[0,0,0,ax(1)],[ax(H),ax(1),ax(2)]),
 ("x_half",[0,ax(1),0,0],[ax(1),ax(-H),ax(2)]),
 ("negative_subnormal_y_half",[0,0,SGN|T,0],[ax(H),ax(1),ax(-H)]),
 ("cycle",[ax(F(1,2))]*4,[ax(H),ax(-H),ax(H//2)]),
 ("negative_scaled_cycle",[ax(-H)]*4,[ax(H),ax(-H//2),ax(-H)]),
 ("quarterish_x",[ax(1),ax(1),0,0],[ax(1),ax(F(5,4)*H),ax(F(5,4)*H)]),
 ("quarterish_z",[ax(1),0,0,ax(1)],[ax(-F(5,4)*H),ax(F(5,4)*H),ax(1)]),
 ("identity_huge_signed_zero",[ax(1),0,0,0],[ax(H),SGN,ax(1)]),
 ("ordinary_cycle",[ax(F(1,2))]*4,[ax(1),ax(2),ax(3)]),
 ("retained_finite_loss",[ax(F(1,2))]*4,[ax(1<<30),ax(1),ax(2)]),
 ("ordinary_half_signed_zero",[0,0,0,ax(1)],[ax(1),SGN,ax(2)]),
 ("subnormal_vector_half",[0,0,SGN|T,0],[T,SGN|T,0]),
 ("identity_subnormal_vector",[ax(1),0,0,0],[T,SGN|T,SGN]),
 ("zero_vector",[ax(F(1,2))]*4,[0,0,0]),
 ("true_narrow_overflow",[ax(1),0,0,ax(F(1,2))],[ax(F(3,2)*H),ax(F(3,2)*H),0]),
 ("unresolved_far_low_row",[ax(1),ax(1),0,0],[ax(1),ax(F(7,4)*H),ax(F(2)**-100)]),
 ("nearzero_quaternion_low_row",[T,0,0,ax(1)],[ax(H),ax(1),ax(2)]),
 ("unresolved_dense_product",[ax(1),ax(1),0,0],[ax(1),0x7f200001,0x7f200002]),
 ("unresolved_coefficient",[0,T,0,ax(1)],[ax(H),ax(1),ax(2)]),
 ("zero_quaternion",[0,SGN,0,SGN],[ax(1),ax(2),ax(3)]),
 ("nan_quaternion",[ax(1),QNAN,0,0],[ax(1),ax(2),ax(3)]),
 ("infinite_quaternion",[INF,0,0,0],[ax(1),ax(2),ax(3)]),
 ("nan_vector",[ax(1),0,0,0],[QNAN,ax(1),ax(2)]),
 ("infinite_vector",[ax(1),0,0,0],[INF,ax(1),ax(2)])
]
result=[dict(name=n,**model(q,v))for n,q,v in CASES]
assert all(x["classification"]=="recover_exact_rows" for x in result[:7])
assert [x["classification"]for x in result[7:14]]==["old_finite_retained"]*7
assert [x["classification"]for x in result[14:19]]==["unrepresentable_narrow","uncertified_row","uncertified_row","uncertified_product","uncertified_coefficient"]
assert [x["classification"]for x in result[19:]]==["invalid_quaternion"]*3+["nonfinite_vector"]*2
print(json.dumps({"schema":"tria-r89-quaternion-rotation-exact-reference-v1","source":"6ed7ff8397fcfb49ac061867947e83d28545a8fa","sourceTree":"44542958b40ee8b7e568b28ce1d5b079bb2ef201","scope":"Pure rational exact dyadic reference and exact binary32 rounding simulation only; no engine runtime. Old finite bits are preserved. Actual old and corrected execution is mandatory.","rows":result},sort_keys=True,indent=2))
