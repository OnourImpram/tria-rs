#!/usr/bin/env python3
"""Independent exact represented polygon input, shoelace and proper-crossing oracle."""
import argparse,json,struct
from fractions import Fraction as F
from pathlib import Path
CROSS=[(1,2),(4,1),(0,6),(2,0),(5,4),(2,2)]
SQUARE=[(0,0),(6,0),(6,4),(0,4)]
LARGE_SQUARE=[(0,0),(8,0),(8,8),(0,8)]
L=[(0,0),(4,0),(4,1),(1,1),(1,3),(0,3)]
COLLINEAR=[(0,0),(3,0),(6,0),(6,4),(0,4)]
HOLE=[(1,1),(1,2),(3,2),(3,1)]
HOLE_A=[(1,1),(1,3),(3,3),(3,1)]
HOLE_B=[(5,5),(5,7),(7,7),(7,5)]
OLD=[5,0,1,3,4,5,5,1,2,2,3,5]
def f32_bits(x):return struct.pack('>f',float(x)).hex()
def f64_bits(x):return struct.pack('>d',float(x)).hex()
def exact(x):return F(struct.unpack('>f',bytes.fromhex(f32_bits(x)))[0])
def points(seq):return [tuple(exact(v) for v in p) for p in seq]
def turn(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def area(r):return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(r,r[1:]+r[:1]))
def crossing_witnesses(r):
    pairs=[]
    for i in range(len(r)):
        for j in range(i+1,len(r)):
            if j==i+1 or (i,j)==(0,len(r)-1):continue
            a,b,c,d=r[i],r[(i+1)%len(r)],r[j],r[(j+1)%len(r)]
            values=[turn(a,b,c),turn(a,b,d),turn(c,d,a),turn(c,d,b)]
            if values[0]*values[1]<0 and values[2]*values[3]<0:
                sub=lambda x,y:(x[0]-y[0],x[1]-y[1])
                det=lambda x,y:x[0]*y[1]-x[1]*y[0]
                e,f,w=sub(b,a),sub(d,c),sub(c,a);den=det(e,f)
                t,u=det(w,f)/den,det(w,e)/den
                assert 0<t<1 and 0<u<1
                where=[a[k]+t*e[k] for k in (0,1)]
                assert where==[c[k]+u*f[k] for k in (0,1)]
                pairs.append(dict(pair=[i,j],orientations=[str(x) for x in values],t=str(t),u=str(u),point=list(map(str,where))))
    return pairs
def flatten(r):return [f32_bits(v) for p in r for v in p]
def make(c,h,good,api='triangulate',old=None,panic_line=None):
    # Preserve each authored represented word before Fraction canonicalizes -0.0.
    outer_words=flatten(c);hole_words=[flatten(r) for r in h]
    c=points(c);h=[points(q) for q in h];flat=c+[p for r in h for p in r]
    expected=abs(area(c))-sum(abs(area(r)) for r in h)
    case=dict(api=api,outer=outer_words,holes=hole_words,signedArea2Bits=f64_bits(area(c)),area2Bits=f64_bits(expected),area2Exact=str(expected),vertices=len(flat))
    if good:
        case.update(triangles=len(flat)+2*len(h)-2,valid=True)
        assert expected>0
    else:
        cs=crossing_witnesses(c);assert len(cs)==5 and not h
        case.update(valid=False,crossings=cs,oldSourcePredictedIndices=old,oldPanicLine=panic_line)
        assert len(old)==12 and sum(turn(*(flat[i] for i in old[k:k+3])) for k in range(0,12,3))==expected
        assert all(turn(*(flat[i] for i in old[k:k+3]))>0 for k in range(0,12,3))
    return case
def build():
    large=[(x,x*x) for x in range(-512,512)]
    prior={n:make(c,h,True) for n,c,h in [('square',SQUARE,[]),('concave-l',L,[]),('collinear-adjacent',COLLINEAR,[]),('one-hole',SQUARE,[HOLE]),('two-holes',LARGE_SQUARE,[HOLE_A,HOLE_B]),('reverse-one-hole',SQUARE[::-1],[HOLE[::-1]]),('large-parabola',large,[])]}
    assert [prior[n]['area2Exact'] for n in prior]==['48','12','48','44','112','44','356866048']
    # A six-corner crossing has five exact strict interior witnesses; indices
    # below are a separate deterministic source prediction, not native actual.
    desired={
        'cross-base':make(CROSS,[],False,old=OLD,panic_line=262),
        'cross-extrude':make(CROSS,[],False,api='extrude_shape',old=OLD,panic_line=296),
        'cross-mirrored':make([(-float(x),y) for x,y in CROSS],[],False,old=[5,4,3,1,0,5,5,3,2,2,1,5],panic_line=262),
        'cross-reversed':make(CROSS[::-1],[],False,old=[0,5,4,2,1,0,0,4,3,3,2,0],panic_line=262),
        'cross-scaled':make([(F(x,16),F(y,16)) for x,y in CROSS],[],False,old=OLD,panic_line=262),
        'cross-shape':make(CROSS,[],False,api='shape',old=OLD,panic_line=284),
        'cross-translated':make([(x+2**20,y-2**20) for x,y in CROSS],[],False,old=OLD,panic_line=262),
    }
    assert desired['cross-base']['crossings'][0]==dict(pair=[0,2],orientations=['11','-5','-2','14'],t='1/8',u='11/16',point=['11/8','15/8'])
    return dict(prior=prior,desired=desired,priorOrder=['square','concave-l','collinear-adjacent','one-hole','two-holes','reverse-one-hole'],priorDenials=['bow','outside-hole','crossing-boundary-hole','short','line','nonfinite'],counts=dict(priorTests=3,desiredTests=7,priorMarkers=27,desiredMarkers=21,retainedTests=10),scope='Independent exact dyadic crossing and valid area / indexed topology; source predictions are not old hosted observations.')
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.write_text(json.dumps(build(),sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
