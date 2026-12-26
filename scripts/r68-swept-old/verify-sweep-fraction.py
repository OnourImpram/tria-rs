#!/usr/bin/env python3
"""Pure independent exact Fraction search over the finite dyadic fixture."""
import argparse, hashlib, json, re, struct
from fractions import Fraction as F
from pathlib import Path

SHAPES={"BOX":("box",[1,1,1],0,False),"SPHERE":("sphere",[0,0,0],F(1,2),False),"CAP":("capsule",[0,1,0],F(1,2),False),"ZERO_CAP":("capsule",[0,0,0],F(1,2),False),"ROT_BOX":("box",[1,F(1,2),F(1,4)],0,True),"ROT_CAP":("capsule",[0,1,0],F(1,2),True)}

def f32(value):return F.from_float(struct.unpack('<f',struct.pack('<f',float(value)))[0])
def scalar(text):
    s=text.strip(); sign=-1 if s.startswith('-') else 1
    if sign<0:s=s[1:]
    m=re.fullmatch(r'(next|prev)\(([^()]+)\)',s)
    if m:
        bits=struct.unpack('<I',struct.pack('<f',float(F(m[2]))))[0]
        return sign*F.from_float(struct.unpack('<f',struct.pack('<I',bits+(1 if m[1]=='next' else -1)))[0])
    terms=s.split('/')
    assert len(terms)<=2
    v=F(terms[0]);v=v/F(terms[1]) if len(terms)==2 else v
    return sign*f32(v)
def vec(s):return tuple(scalar(v) for v in s.split(','))
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def at(s,e,t):return tuple(a+t*(b-a) for a,b in zip(s,e))
def dist2(q,h):return sum(max(abs(v)-a,0)**2 for v,a in zip(q,h))
def world(q,center,cyclic):
    x,y,z=q
    return tuple(f32(a+b) for a,b in zip((z,x,y) if cyclic else q,center))
def local(q,center,cyclic):
    x,y,z=sub(q,center)
    return (y,z,x) if cyclic else (x,y,z)
def exact_min(s,e,h):
    # An independent feature-interval enumeration, not the Rust test's
    # hand-authored derivative certificate. Each fixed active set is a
    # quadratic; evaluate its closed endpoints and interior extremum.
    d=sub(e,s); cuts={F(0),F(1)}
    for a,b,v in zip(s,h,d):
        if v:
            for edge in {-b,b}:
                t=(edge-a)/v
                if 0<t<1:cuts.add(t)
    cuts=sorted(cuts);values=[]
    for x,y in zip(cuts,cuts[1:]):
        mid=at(s,e,(x+y)/2)
        slope=[];intercept=[]
        for a,b,v,m in zip(s,h,d,mid):
            if m>b:slope.append(v);intercept.append(a-b)
            elif m< -b:slope.append(v);intercept.append(a+b)
        aa=sum(v*v for v in slope); bb=sum(a*b for a,b in zip(slope,intercept))
        for t in [x,y]+([min(y,max(x,-bb/aa))] if aa else []):values.append(dist2(at(s,e,t),h))
    return min(values)
def parse(path):
    text=path.read_text();rows=[]
    pattern=r'case\("([^"]+)", (\w+), \[([^\]]+)\], \[([^\]]+)\], ([^,]+), \[(\d+),(\d+)\], (true|false)\)'
    for line in text.splitlines():
        m=re.search(pattern,line)
        if not m:continue
        name,shape,a,b,r,n,d,want=m.groups();label,h,dilation,cyclic=SHAPES[shape]
        h=tuple(map(F,h));dilation=F(dilation);s,e=vec(a),vec(b);r=scalar(r);t=F(int(n),int(d));want=want=='true'
        c=re.search(r'center:\[([^\]]+)\]',line);center=vec(c[1]) if c else (F(0),)*3
        sw,ew=world(s,center,cyclic),world(e,center,cyclic)
        assert local(sw,center,cyclic)==s and local(ew,center,cyclic)==e
        m2=exact_min(s,e,h);limit2=(r+dilation)**2
        assert dist2(at(s,e,t),h)==m2 and (m2<=limit2)==want,(name,m2,limit2)
        assert exact_min(e,s,h)==m2
        # Match the f32 public test midpoint arithmetic; verify it lies
        # on the represented segment and the actual split union equals.
        mw=tuple(f32(f32(x/2)+f32(y/2)) for x,y in zip(sw,ew));ml=local(mw,center,cyclic)
        params={(m-x)/(y-x) for x,y,m in zip(s,e,ml) if x!=y}
        assert len(params)==1 and 0<=next(iter(params))<=1 and all(x==y==m or x!=y for x,y,m in zip(s,e,ml))
        assert min(exact_min(s,ml,h),exact_min(ml,e,h))==m2
        old_endpoint_miss=dist2(s,h)>limit2 and dist2(e,h)>limit2
        old_center_ray_miss=m2>dilation*dilation
        rows.append(dict(name=name,shape=label,minimum_squared=str(m2),limit_squared=str(limit2),witness=f'{n}/{d}',expected=want,old_endpoint_pair_miss=old_endpoint_miss,old_center_ray_miss=old_center_ray_miss,reversal_exact=True,represented_midpoint_union_exact=True))
    assert len(rows)==24 and len({r['name'] for r in rows})==24
    by={r['name']:r for r in rows}
    for name,m,l in [('box-edge-crossing','1/8','1/4'),('box-inflated-corner-miss','9/32','1/4'),('box-interior-minimizer','9/8','289/256'),('box-edge-tangent','25/64','25/64'),('box-end-tangent','1/4','1/4'),('sphere-rational-tangent','9/16','9/16'),('capsule-cap-tangent','25/64','25/64')]:
        assert by[name]['minimum_squared']==m and by[name]['limit_squared']==l
    for name in ['box-edge-crossing','box-interior-minimizer','sphere-rational-tangent']:
        assert by[name]['expected'] and by[name]['old_center_ray_miss'] and by[name]['old_endpoint_pair_miss']
    for name in ['box-edge-ulp-out','box-end-ulp-out','point-box-ulp-out','sphere-ulp-out','capsule-cap-ulp-out']:
        assert F(by[name]['minimum_squared'])>F(by[name]['limit_squared']) and not by[name]['expected']
    return {'classification':'pure_exact_fraction_fixture_only_no_native_execution','support_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'row_count':len(rows),'hits':sum(r['expected'] for r in rows),'misses':sum(not r['expected'] for r in rows),'rows':rows}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('support',type=Path);a=p.parse_args();print(json.dumps(parse(a.support),sort_keys=True,indent=2))
