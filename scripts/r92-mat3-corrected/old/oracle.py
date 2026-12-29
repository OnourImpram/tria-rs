#!/usr/bin/env python3
"""Exact rational R92 Mat3 known answers. This is not a native execution."""
import argparse
import json
import math
import re
import struct
from fractions import Fraction as F
from pathlib import Path
MAX = 0x7f7fffff
ZERO = 0
ONE = 0x3f800000
SIGN = 0x80000000
NAN = 0x7fc00000

def finite(w):
    return w & 0x7f800000 != 0x7f800000

def value(w):
    return struct.unpack('>f', struct.pack('>I', w))[0]

def word(v):
    if math.isnan(v):
        return NAN
    try:
        return struct.unpack('>I', struct.pack('>f', v))[0]
    except OverflowError:
        return 0xff800000 if v < 0 else 0x7f800000

def fraction(w):
    assert finite(w), w
    e = (w >> 23) & 255
    s = w & 0x7fffff
    if e:
        s += 1 << 23
        e -= 150
    else:
        e = -149
    return F(-s if w & SIGN else s) * F(2) ** e

def round32(x):
    """Nearest-even by exact comparisons of finite adjacent f32 values."""
    if x < 0:
        return round32(-x) | SIGN
    if x == 0:
        return 0
    if x >= fraction(MAX) + F(2) ** 103:
        return 0x7f800000
    lo, hi = 0, MAX
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if fraction(mid) <= x:
            lo = mid
        else:
            hi = mid - 1
    return min(range(lo, min(lo + 1, MAX) + 1), key=lambda k: (abs(fraction(k) - x), k & 1))

def op(a, b, fn):
    """Independently exact finite f32 op; signed zeros/NaN only via IEEE float."""
    if finite(a) and finite(b):
        q = fn(fraction(a), fraction(b))
        if q:
            return round32(q)
    return word(fn(value(a), value(b)))

def add(a, b): return op(a, b, lambda x, y: x + y)
def sub(a, b): return op(a, b, lambda x, y: x - y)
def mul(a, b): return op(a, b, lambda x, y: x * y)
def div(a, b): return op(a, b, lambda x, y: x / y)

def cross(a, b, mul, sub):
    return [sub(mul(a[i], b[j]), mul(a[j], b[i])) for i, j in [(1, 2), (2, 0), (0, 1)]]

def transpose(a):
    return [a[3 * r + c] for c in range(3) for r in range(3)]

def old(words):
    x, y, z = [words[i:i+3] for i in (0, 3, 6)]
    d = add(sub(mul(x[0], sub(mul(y[1], z[2]), mul(z[1], y[2]))),
                mul(y[0], sub(mul(x[1], z[2]), mul(z[1], x[2])))),
            mul(z[0], sub(mul(x[1], y[2]), mul(y[1], x[2]))))
    if not all(map(finite, words)):
        return {'det': d, 'inverse': 'nonfinite', 'reciprocal': None, 'cofactors': None}
    if not finite(d) or abs(value(d)) <= value(word(1e-8)):
        return {'det': d, 'inverse': 'singular', 'reciprocal': None, 'cofactors': None}
    rec = div(ONE, d)
    # Explicit row-major legacy adjugate entries in source order, preserving
    # exact product/subtraction order even when a signed-zero result is present.
    c = [x, y, z]
    cof = [sub(mul(c[1][1],c[2][2]),mul(c[2][1],c[1][2])),
           sub(mul(c[2][1],c[0][2]),mul(c[0][1],c[2][2])),
           sub(mul(c[0][1],c[1][2]),mul(c[1][1],c[0][2])),
           sub(mul(c[2][0],c[1][2]),mul(c[1][0],c[2][2])),
           sub(mul(c[0][0],c[2][2]),mul(c[2][0],c[0][2])),
           sub(mul(c[1][0],c[0][2]),mul(c[0][0],c[1][2])),
           sub(mul(c[1][0],c[2][1]),mul(c[2][0],c[1][1])),
           sub(mul(c[2][0],c[0][1]),mul(c[0][0],c[2][1])),
           sub(mul(c[0][0],c[1][1]),mul(c[1][0],c[0][1]))]
    return {'det': d, 'inverse': [mul(q, rec) for q in cof], 'reciprocal': rec, 'cofactors': cof}

def exact(words):
    """Independent Fraction cofactors plus both exact inverse products."""
    if not all(map(finite, words)):
        return None
    cols = [[fraction(w) for w in words[i:i+3]] for i in (0,3,6)]
    rows = [list(row) for row in zip(*cols)]
    det = sum(rows[0][i] * (rows[1][(i+1)%3] * rows[2][(i+2)%3] - rows[1][(i+2)%3] * rows[2][(i+1)%3]) for i in range(3))
    volume2 = math.prod(sum(v*v for v in col) for col in cols)
    relative_ok = det != 0 and det*det > F(2)**-94 * volume2  # (32*2^-52)^2
    if det == 0:
        return {'det': str(det), 'volumeSquared': str(volume2), 'relativeAdmitted': False, 'inverse': None, 'rounded': None}
    # Gaussian elimination on exact represented rows, independently of the
    # legacy/cofactor implementation, including a nonzero pivot row swap.
    aug = [row[:] + [F(i==j) for j in range(3)] for i,row in enumerate(rows)]
    for i in range(3):
        pivot = next(j for j in range(i,3) if aug[j][i])
        aug[i],aug[pivot]=aug[pivot],aug[i]
        q=aug[i][i];aug[i]=[v/q for v in aug[i]]
        for j in range(3):
            if i!=j:
                q=aug[j][i];aug[j]=[a-q*b for a,b in zip(aug[j],aug[i])]
    inv=[row[3:] for row in aug]
    identity=[[F(i==j) for j in range(3)] for i in range(3)]
    for a,b in [(rows,inv),(inv,rows)]:
        assert [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]==identity
    flat=[inv[r][c] for c in range(3) for r in range(3)]
    rounded=[round32(v) for v in flat]
    return {'det': str(det), 'volumeSquared': str(volume2), 'relativeAdmitted': relative_ok, 'inverse': list(map(str,flat)), 'rounded': rounded}

def cases():
    p=lambda e: 2.**e
    diag=lambda a,b,c: (a,0.,0.,0.,b,0.,0.,0.,c)
    sliver=lambda k,swap=False: ((16383*k,16382*k,0.,16384*k,16383*k,0.,0.,0.,k) if swap else (16384*k,16383*k,0.,16383*k,16382*k,0.,0.,0.,k))
    result=[]
    def row(name, cls, values, official=False):
        words=list(map(word,values));legacy=old(words);ex=exact(words)
        ov=legacy['inverse'];old_finite=isinstance(ov,list) and all(map(finite,ov))
        if cls=='recover':
            assert not old_finite and ex and ex['relativeAdmitted'] and all(map(finite,ex['rounded'])),name
            required=ex['rounded']
            # Every new row here is exactly representable, not a general f64
            # correct-rounding guarantee. Also verify both products of the
            # represented required inverse equal I in rational arithmetic.
            assert list(map(fraction,required))==list(map(F,ex['inverse'])),name
        elif cls=='healthy':
            assert old_finite,name
            required=ov
        else:
            assert not old_finite,name
            assert ex is None or not ex['relativeAdmitted'] or not all(map(finite,ex['rounded'])),name
            required='nonfinite' if ex is None else 'singular'
        if official:
            assert ex and ex['relativeAdmitted'] and all(map(finite,ex['rounded'])),name
            assert list(map(fraction,ex['rounded']))==list(map(F,ex['inverse'])),name
            assert cls=='healthy' and [v if v & 0x7fffffff else 0 for v in required]==ex['rounded'],name
        result.append({'name':name,'classification':cls,'input':words,'old':legacy,'exact':ex,'required':required,'official':official})
    row('uniform_small_absolute_cutoff','recover',diag(p(-12),p(-12),p(-12)))
    row('uniform_tiny_det_underflow','recover',diag(p(-100),p(-100),p(-100)))
    row('uniform_large_det_overflow','recover',diag(p(50),p(50),p(50)))
    row('uniform_huge_cofactor_overflow','recover',diag(p(100),p(100),p(100)))
    row('finite_det_nonfinite_inverse','recover',diag(p(100),p(-100),p(100)))
    row('reflected_nonfinite_inverse','recover',diag(p(100),p(-100),-p(100)))
    row('integer_sliver','recover',sliver(1.))
    row('tiny_integer_sliver','recover',sliver(p(-40)))
    row('large_swapped_sliver','recover',sliver(p(40),True))
    k=p(-30)
    row('nonsymmetric_small_shear','recover',(k,0.,0.,2*k,k,0.,0.,k,k))
    row('subnormal_scale_finite_reciprocal','recover',diag(p(-127),1.,1.))
    row('identity','healthy',diag(1.,1.,1.),True)
    row('ordinary_diagonal','healthy',diag(2.,4.,8.),True)
    row('ordinary_shear','healthy',(2.,0.,0.,1.,4.,0.,0.,2.,8.),True)
    row('ordinary_reflection','healthy',(-2.,0.,0.,1.,4.,0.,0.,-2.,8.),True)
    row('ordinary_signed_zero','healthy',(0.,-1.,-0.,1.,-0.,0.,-0.,0.,1.),True)
    row('ordinary_rounded_inverse','healthy',(3.,0.,0.,2.,7.,0.,0.,1.,5.))
    row('retained_large_anisotropy','healthy',diag(p(40),p(-40),1.))
    row('retained_below_relative_guard','healthy',(1.,0.,0.,1.,p(-60),0.,0.,0.,p(60)))
    row('zero_matrix','deny',diag(0.,0.,0.))
    row('zero_axis','deny',diag(1.,0.,2.))
    row('duplicate_axis','deny',(1.,2.,3.,1.,2.,3.,0.,0.,1.))
    row('large_duplicate_axis','deny',(p(100),p(100),0.,p(100),p(100),0.,0.,0.,1.))
    row('inverse_outside_f32','deny',diag(p(-149),1.,1.))
    row('near_relative_denial','deny',(1.,0.,0.,1.,p(-60),0.,0.,0.,1.))
    row('nonfinite_nan','deny',diag(math.nan,1.,1.))
    row('nonfinite_positive_inf','deny',diag(1.,math.inf,1.))
    row('nonfinite_negative_inf','deny',diag(1.,1.,-math.inf))
    assert len(result)==28
    assert [sum(r['classification']==k for r in result) for k in ('recover','healthy','deny')]==[11,8,9]
    assert sum(isinstance(r['old']['inverse'],list) and not all(map(finite,r['old']['inverse'])) for r in result)==2
    return result

def rust_words(v):
    if isinstance(v,str):
        return {'singular':'Err(MathError::SingularMatrix)','nonfinite':'Err(MathError::NonFiniteInput { context: "Mat3::inverse" })'}[v]
    return 'Ok(['+', '.join(f'0x{x:08x}' for x in v)+'])'

def fixture_literals(rows, rust):
    blocks=re.findall(r'    Case \{\n(.*?)\n    \},',rust,re.S)
    assert len(blocks)==len(rows)
    for block,row in zip(blocks,rows,strict=True):
        assert f'name: "{row["name"]}", ' .rstrip() in block
        for k,v in [('input',row['input']),('det',row['old']['det']),('old',row['old']['inverse']),('required',row['required'])]:
            m=re.search(r'^        '+k+r': (.*?),\n        \w+:|^        '+k+r': (.*?),\s*$',block,re.M|re.S)
            assert m,(row['name'],k)
            raw=(m[1] or m[2]);words=[int(x,16)for x in re.findall(r'0x([0-9a-f]{8})',raw)]
            if isinstance(v,str):assert not words and re.sub(r'\s+','',raw).rstrip(',')==re.sub(r'\s+','',rust_words(v)),(row['name'],k,raw)
            else:assert words==([v] if isinstance(v,int)else v),(row['name'],k,words,v)
        assert 'recover: '+str(row['classification']=='recover').lower()+',' in block
    names=re.findall(r'^#\[test\]\s*\nfn (r92_\w+)\(',rust,re.M)
    assert names==[f'r92_{r["name"]}' for r in rows if r['classification']=='recover']+['r92_retained_finite_results','r92_retained_typed_denials']

def main():
    p=argparse.ArgumentParser();p.add_argument('--fixture',type=Path);p.add_argument('--output',type=Path);a=p.parse_args();rows=cases()
    if a.fixture:fixture_literals(rows,a.fixture.read_text())
    b=json.dumps({'format':'r92-mat3-exact-fraction-v1','rows':rows},sort_keys=True,separators=(',',':'))+'\n'
    if a.output:a.output.write_text(b)
    else:print(b,end='')

if __name__=='__main__':main()
