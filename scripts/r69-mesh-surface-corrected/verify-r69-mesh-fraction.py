#!/usr/bin/env python3
"""Independent exact rational right-triangle and closed-edge oracle for draft fixtures."""
from fractions import Fraction as F
import argparse, hashlib, json, re, struct
from pathlib import Path

def represented(s):
    s=s.strip()
    m=re.fullmatch(r'f32::from_bits\((0x[0-9a-f]+|[0-9]+)\)',s)
    if m:
        return F.from_float(struct.unpack('!f',struct.pack('!I',int(m[1],0)))[0])
    return F.from_float(struct.unpack('!f',struct.pack('!f',float(s)))[0])

def dot(a,b): return sum(x*y for x,y in zip(a,b))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def at(a,e,t): return tuple(x+t*y for x,y in zip(a,e))

def exact_distance(extent,q):
    # The authored local triangle is exactly [(0,0,0),(X,0,0),(0,Y,0)].
    # Projection onto its plane is feasible iff both coordinates are positive
    # and x/X+y/Y<=1; alternatively minimize along each closed boundary.
    x,y,z=q; sx,sy=extent
    a=(F(0),)*3; b=(sx,F(0),F(0)); c=(F(0),sy,F(0))
    candidates=[]
    if x>=0 and y>=0 and x/sx+y/sy<=1:
        candidates.append(('plane',z*z))
    for name,u,v in [('ab',a,b),('bc',b,c),('ca',c,a)]:
        edge=sub(v,u); t=max(F(0),min(F(1),dot(sub(q,u),edge)/dot(edge,edge)))
        delta=sub(q,at(u,edge,t)); candidates.append((name,dot(delta,delta)))
    return min(candidates,key=lambda row:row[1])

def main():
    p=argparse.ArgumentParser();p.add_argument('--support',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    raw=a.support.read_bytes()
    grammar=r'case\("([^"]+)",\s*\[([^\]]+)\],\s*\[([^\]]+)\],\s*(f32::from_bits\([^)]+\)|[-0-9.]+),\s*(true|false)\)'
    results=[]
    for name,ext,point,radius,expected in re.findall(grammar,raw.decode()):
        extent=tuple(map(represented,ext.split(',')));q=tuple(map(represented,point.split(',')));r=represented(radius)
        assert len(extent)==2 and len(q)==3 and min(extent)>0 and r>=0
        feature,d2=exact_distance(extent,q)
        hit=d2<=r*r
        assert hit==(expected=='true'),(name,d2,r*r)
        results.append({'name':name,'extent':[str(x) for x in extent],'center':[str(x) for x in q],'radius':str(r),'distance_squared':str(d2),'feature':feature,'expected':hit})
    assert len(results)==17 and len({r['name'] for r in results})==17
    # Exact translated cyclic witness: q_local→(8+z,-16+x,32+y),
    # inverse returns original dyadics exactly. Distances invariant under signed
    # axis permutation. Verify the six authored values independently.
    poses=[]
    for q,r,hit in [((1,1,1),1,True),((1,1,-1),1,True),((3,2,0),1,True),((3,2,0),F(1,2),False),((F(-3,4),-1,0),F(5,4),True),((1,1,0),0,True)]:
        q=tuple(map(F,q));r=F(r);world=(8+q[2],-16+q[0],32+q[1])
        local=(world[1]+16,world[2]-32,world[0]-8)
        assert local==q and (exact_distance((F(4),F(3)),local)[1]<=r*r)==hit
        poses.append({'world':[str(v) for v in world],'local':[str(v) for v in local],'radius':str(r),'expected':hit})
    out={'classification':'pure_exact_fraction_fixture_only_no_native_execution','support_sha256':hashlib.sha256(raw).hexdigest(),'rows':results,'hits':sum(r['expected'] for r in results),'misses':sum(not r['expected'] for r in results),'pose_rows':poses,'scope':'Closed triangle surface of represented right triangles, not a mesh solid, raycast or solver.'}
    a.out.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')

if __name__=='__main__':main()
