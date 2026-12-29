#!/usr/bin/env python3
"""R95 independent represented-f32 old evaluation and exact Hermite basis audit."""
import argparse, json, math, re, struct
from fractions import Fraction as Q
from pathlib import Path

H=0x7f000000
L=0x7d800000
N=0xff000000
HALF=0x7e800000
TINY=1
ZERO=0
NZ=0x80000000
T05=0x3f000000
T025=0x3e800000
T0125=0x3e000000
T0875=0x3f600000
ONE=0x3f800000
TWO=0x40000000
THREE=0x40400000
FOUR=0x40800000
INF=0x7f800000
NAN=0x7fc00000

def x(w):
    return struct.unpack('<f',struct.pack('<I',w))[0]

def f(v):
    try:
        return struct.unpack('<f',struct.pack('<f',v))[0]
    except OverflowError:
        return math.copysign(math.inf,v)

def w(v):
    if math.isnan(v):
        return NAN
    return struct.unpack('<I',struct.pack('<f',v))[0]

def round32(v):
    """Exact nearest-even binary32, including the finite/overflow halfway."""
    if not v:
        return ZERO
    sign=NZ if v<0 else ZERO
    v=abs(v)
    def p2(e):
        return Q(2)**e
    e=v.numerator.bit_length()-v.denominator.bit_length()
    if v<p2(e):
        e-=1
    if e>127:
        return sign|INF
    k=max(e-23,-149)
    units=v/p2(k)
    q,r=divmod(units.numerator,units.denominator)
    q+=int(2*r>units.denominator or (2*r==units.denominator and q%2==1))
    if k==-149 and q<2**23:
        return sign|q
    if k==-149 and q==2**23:
        e=-126
    if q>=2**24:
        q//=2
        e+=1
    if e>127:
        return sign|INF
    return sign|((e+127)<<23)|(q-(1<<23))

def p(a,b=ZERO,c=ZERO):return [a,b,c]
def line(a,b):return [p(a),p(b)]
def closed_rows(a,b,c,d):return [p(a),p(b),p(c),p(d)]
def row(name,points,t,tension=T05,closed=False,kind='Uniform',policy='recover'):
    return dict(name=name,points=points,t=t,tension=tension,closed=closed,kind=kind,policy=policy)
CASES=[
    row('constant_positive_start',line(H,H),ZERO),
    row('constant_positive_middle',line(H,H),T05),
    row('constant_positive_end',line(H,H),ONE),
    row('constant_negative_middle',line(N,N),T05),
    row('opposite_endpoints_midpoint',line(N,H),T05),
    row('opposite_endpoints_quarter',line(N,H),T025),
    row('closed_first_half',closed_rows(H,HALF,N,HALF),T0125,closed=True),
    row('closed_wrap_half',closed_rows(H,HALF,N,HALF),T0875,closed=True),
    row('closed_custom_tension',closed_rows(H,HALF,N,HALF),T0125,tension=T025,closed=True),
    row('closed_max_boundary',closed_rows(H,H,N,N),T0125,tension=0x3ffffffe,closed=True),
    row('mixed_retained_signed_zero', [p(H,NZ,ONE),p(H,TINY,THREE)],NZ,tension=ONE),
    row('ordinary_linear',[p(ONE,ONE|NZ,ZERO),p(THREE,TWO,FOUR)],T025,policy='retain'),
    row('ordinary_start',[p(ONE,ONE|NZ,ZERO),p(THREE,TWO,FOUR)],ZERO,policy='retain'),
    row('ordinary_end',[p(ONE,ONE|NZ,ZERO),p(THREE,TWO,FOUR)],ONE,policy='retain'),
    row('ordinary_closed',closed_rows(ZERO,FOUR,0x41000000,FOUR),T0125,closed=True,policy='retain'),
    row('ordinary_closed_join',closed_rows(ZERO,FOUR,0x41000000,FOUR),ONE,closed=True,policy='retain'),
    row('ordinary_zero_tension',line(ZERO,FOUR),T025,tension=ZERO,policy='retain'),
    row('ordinary_negative_tension',line(ZERO,FOUR),T025,tension=T05|NZ,policy='retain'),
    row('ordinary_signed_zero_subnormal',line(NZ,TINY),NZ,tension=ONE,policy='retain'),
    row('ordinary_clamp_low',line(ONE,THREE),ONE|NZ,policy='retain'),
    row('ordinary_clamp_high',line(ONE,THREE),TWO,policy='retain'),
    row('ordinary_infinite_t_low',line(ONE,THREE),INF|NZ,policy='retain'),
    row('ordinary_infinite_t_high',line(ONE,THREE),INF,policy='retain'),
    row('ordinary_prior_finite_endpoint_loss',line(0x4e800000,ONE),ONE,policy='retain'),
    row('centripetal_linear',line(ZERO,FOUR),T025,kind='Centripetal',policy='retain'),
    row('centripetal_ignored_tension',line(ZERO,FOUR),T025,tension=FOUR,kind='Centripetal',policy='retain'),
    row('chordal_linear',line(ZERO,FOUR),T05,kind='Chordal',policy='retain'),
    row('chordal_closed_wrap',closed_rows(ZERO,FOUR,0x41000000,FOUR),T0875,closed=True,kind='Chordal',policy='retain'),
    row('closed_true_overflow',closed_rows(H,H,N,N),T0125,tension=FOUR,closed=True,policy='range'),
    row('closed_true_overflow_negative',closed_rows(N,N,H,H),T0125,tension=FOUR,closed=True,policy='range'),
    row('closed_larger_true_overflow',closed_rows(H,H,N,N),T0125,tension=0x41800000,closed=True,policy='range'),
    row('closed_halfway_overflow',closed_rows(H,H,N,N),T0125,tension=0x3fffffff,closed=True,policy='range'),
    row('uncertified_open_ghost',line(H,TINY),T05,policy='uncertain'),
    row('mixed_uncertified_whole_point',[p(H,H,ONE),p(H,TINY,THREE)],T05,policy='uncertain'),
    row('nonfinite_t_nan',line(ONE,THREE),NAN,policy='nonfinite'),
    row('nonfinite_t_high_on_extreme',line(H,H),INF,policy='nonfinite'),
    row('centripetal_extreme_unchanged',line(N,H),T05,kind='Centripetal',policy='nonuniform'),
    row('chordal_extreme_unchanged',line(N,H),T05,kind='Chordal',policy='nonuniform'),
]

def clamp(v):
    return 0.0 if v<0.0 else 1.0 if v>1.0 else v

def segment(c):
    n=len(c['points']);nseg=n if c['closed']else n-1
    scaled=f(clamp(x(c['t']))*nseg)
    i=min(0 if math.isnan(scaled) else math.floor(scaled),nseg-1)
    return i,clamp(f(scaled-i))

def control(c,i,exact):
    raw=c['points'];n=len(raw)
    a=[[Q.from_float(x(z)) if exact else x(z) for z in q]for q in raw]
    if c['closed']:
        return tuple(a[j%n] for j in (i-1,i,i+1,i+2))
    rnd=(lambda v:v) if exact else f
    b,d=a[i:i+2]
    a0=a[i-1] if i else [rnd(v+rnd(v-w0))for v,w0 in zip(b,d)]
    a3=a[i+2] if i+2<n else [rnd(v+rnd(v-w0))for v,w0 in zip(d,b)]
    return a0,b,d,a3

def old_cardinal(c):
    i,u=segment(c);ps=control(c,i,False);s=x(c['tension'])
    result=[]
    for a,b,d,e in zip(*ps):
        t0=f(f(d-a)*s);t1=f(f(e-b)*s)
        c2=f(f(f(f(b*-3.0)+f(d*3.0))-f(t0*2.0))-t1)
        c3=f(f(f(f(b*2.0)-f(d*2.0))+t0)+t1)
        u2=f(u*u);u3=f(u2*u)
        result.append(w(f(f(f(b+f(t0*u))+f(c2*u2))+f(c3*u3))))
    return result

def old_nonuniform(c):
    i,u=segment(c);ps=control(c,i,False)
    # These selected ordinary controls have exact single-axis distances (4),
    # integer or square-root knots (4 or 2). Extreme controls necessarily
    # yield nonfinite knots; neither libm nor cancellation assumptions needed.
    if c['policy']=='nonuniform':
        assert any(not math.isfinite(v)for q in ps for v in q)
        return [NAN]*3
    alpha=Q(1,2) if c['kind']=='Centripetal'else Q(1)
    t=[0.]
    for a,b in zip(ps,ps[1:]):
        df=[f(y-x0)for x0,y in zip(a,b)]
        assert df[1:]==[0.,0.] and abs(df[0])==4.
        t.append(f(t[-1]+(2. if alpha==Q(1,2)else 4.)))
    t0,t1,t2,t3=t;at=f(t1+f(f(t2-t1)*u))
    def mix(a,b,lo,hi):
        den=max(f(hi-lo),f(1e-6))
        return [f(f(v*f(f(hi-at)/den))+f(q*f(f(at-lo)/den)))for v,q in zip(a,b)]
    a1=mix(ps[0],ps[1],t0,t1);a2=mix(ps[1],ps[2],t1,t2);a3=mix(ps[2],ps[3],t2,t3)
    b1=mix(a1,a2,t0,t2);b2=mix(a2,a3,t1,t3)
    return list(map(w,mix(b1,b2,t1,t2)))

def exact_basis(c):
    if c['kind']!='Uniform' or math.isnan(x(c['t'])):
        return None
    i,u=segment(c);u=Q.from_float(u);s=Q.from_float(x(c['tension']));ps=control(c,i,True)
    h00=2*u**3-3*u**2+1;h10=u**3-2*u**2+u
    h01=-2*u**3+3*u**2;h11=u**3-u**2
    return [h00*b+h10*s*(d-a)+h01*d+h11*s*(e-b)for a,b,d,e in zip(*ps)]

def expected(c):
    old=old_cardinal(c)if c['kind']=='Uniform'else old_nonuniform(c)
    ex=exact_basis(c)
    desired=list(old)
    if c['policy']=='recover':
        assert ex is not None
        for j,o in enumerate(old):
            if o&INF==INF:
                desired[j]=round32(ex[j])
                assert desired[j]&INF!=INF
        assert desired!=old and all(z&INF!=INF for z in desired)
    elif c['policy']=='range':
        assert ex is not None and any(round32(v)&INF==INF for v in ex) and any(v&INF==INF for v in old)
    elif c['policy']=='uncertain':
        assert ex is not None and all(round32(v)&INF!=INF for v in ex)
        controls=control(c,segment(c)[0],True)
        assert any(Q.from_float(float(v))!=v for q in controls for v in q)
        assert any(v&INF==INF for v in old)
    elif c['policy']=='retain':
        assert all(v&INF!=INF for v in old)
    elif c['policy'] in ('nonfinite','nonuniform'):
        assert any(v&INF==INF for v in old)
    return dict(**c,legacy=old,required=desired,red=old!=desired,exact=None if ex is None else [str(v)for v in ex],exactRounded=None if ex is None else [round32(v)for v in ex])

def fixture_words(rows):
    def arr(a):return '['+', '.join(f'0x{v:08x}'for v in a)+']'
    blocks=[]
    for r in rows:
        blocks.append('    Case {\n'
            f'        name: "{r["name"]}",\n'
            '        points: &[\n'+''.join('            '+arr(p)+',\n'for p in r['points'])+'        ],\n'
            f'        closed: {str(r["closed"]).lower()},\n'
            f'        kind: CatmullRomType::{r["kind"]},\n'
            f'        tension: 0x{r["tension"]:08x},\n'
            f'        t: 0x{r["t"]:08x},\n'
            f'        legacy: {arr(r["legacy"])},\n'
            f'        required: {arr(r["required"])},\n'
            f'        red: {str(r["red"]).lower()},\n'
            '    },')
    return '// BEGIN INDEPENDENT FIXTURE WORDS\nconst CASES: &[Case] = &[\n'+'\n'.join(blocks)+'\n];\n// END INDEPENDENT FIXTURE WORDS'

def compare_fixture(path,rows,tube):
    src=path.read_text()
    lo='// BEGIN INDEPENDENT FIXTURE WORDS';hi='// END INDEPENDENT FIXTURE WORDS'
    assert src.count(lo)==src.count(hi)==1
    block=src.split(lo,1)[1].split(hi,1)[0]
    # Optional trailing commas and whitespace are formatting only. Tokenization
    # excludes no numeric/string/name tokens; every literal is joined in order.
    def tokens(text):
        return re.findall(r'"[^"\n]*"|0x[0-9a-f]+|\d+|[A-Za-z_][A-Za-z_0-9]*|::|[&\[\]{}:;,=]',re.sub(r',\s*(?=[}\]])','',text))
    expected=fixture_words(rows).split(lo,1)[1].split(hi,1)[0]
    assert tokens(block)==tokens(expected)
    lo='// BEGIN INDEPENDENT TUBE WORDS';hi='// END INDEPENDENT TUBE WORDS'
    assert src.count(lo)==src.count(hi)==1
    assert tokens(src.split(lo,1)[1].split(hi,1)[0])==tokens(tube_words(tube).split(lo,1)[1].split(hi,1)[0])

def tube_words(t):
    def arr(a):return '['+', '.join(f'0x{v:08x}'for v in a)+']'
    def rows(name,values):return f'const {name}: [Words; {len(values)}] = [\n'+''.join('    '+arr(p)+',\n'for p in values)+'];\n'
    return ('// BEGIN INDEPENDENT TUBE WORDS\n'+rows('TUBE_AUTHORED',t['authored'])+f'const TUBE_PARAMETERS: [u32; 5] = {arr(t["parameters"])};\n'+rows('TUBE_POINTS',t['points'])+rows('TUBE_OLD_POINTS',t['legacyPoints'])+rows('TUBE_BOUNDS',t['bounds'])+f'const TUBE_RADIUS: u32 = 0x{t["radius"]:08x};\n'+f'const TUBE_TANGENT: Words = {arr(t["tangent"])};\n'+f'const TUBE_OLD_TANGENT: Words = {arr(t["legacyTangent"])};\n'+'const TUBE_INDICES: [u32; 96] = [\n'+''.join('    '+', '.join(map(str,t['indices'][i:i+6]))+',\n'for i in range(0,96,6))+'];\n// END INDEPENDENT TUBE WORDS')

def result():
    assert round32(Q(2)**-150)==0 and round32(Q(2)**-149)==1
    assert round32(Q(2)**-126-Q(2)**-150)==0x00800000
    assert round32(Q(2)**128-Q(2)**103)==INF

    rows=list(map(expected,CASES));d={r['name']:r for r in rows}
    assert len(rows)==len(d)==38 and sum(r['red']for r in rows)==11
    assert d['closed_max_boundary']['required'][0]==0x7f7fffff
    assert Q(d['closed_max_boundary']['exact'][0])==Q.from_float(x(0x7f7fffff))
    assert Q(d['closed_halfway_overflow']['exact'][0])==Q(2)**128-Q(2)**103
    assert d['closed_halfway_overflow']['exactRounded'][0]==INF
    assert d['mixed_retained_signed_zero']['legacy'][1]==d['mixed_retained_signed_zero']['required'][1]==NZ
    assert d['ordinary_signed_zero_subnormal']['legacy'][0]==NZ
    assert d['ordinary_prior_finite_endpoint_loss']['legacy'][0]!=d['ordinary_prior_finite_endpoint_loss']['exactRounded'][0]
    assert d['mixed_uncertified_whole_point']['legacy'][0:2]==[NAN,NAN] and d['mixed_uncertified_whole_point']['required']==d['mixed_uncertified_whole_point']['legacy']
    tube={'authored':[[H,ZERO,ZERO],[H,L,ZERO]],'radius':w(2.**110),'tubular':4,'radial':4,'vertexCount':25,'indexCount':96}
    tube['parameters']=[ZERO,T025,T05,0x3f400000,ONE]
    tube['points']=[[H,round32(Q.from_float(x(L))*Q.from_float(x(t))),ZERO]for t in tube['parameters']]
    tube['legacyPoints']=[old_cardinal(row('sample',tube['authored'],t))for t in tube['parameters']]
    tube['tangent']=[ZERO,ONE,ZERO];tube['legacyTangent']=[ZERO,ZERO,ONE]
    tube['bounds']=[[round32(Q.from_float(x(H))-Q(2)**110),ZERO,w(-2.**110)],[round32(Q.from_float(x(H))+Q(2)**110),L,w(2.**110)]]
    tube['legacyTubeError']='NonFiniteVertex'
    tube['indices']=[v for i in range(4)for j in range(4)for v in [5*i+j,5*i+j+1,5*(i+1)+j,5*(i+1)+j,5*i+j+1,5*(i+1)+j+1]]
    return dict(schema='tria-r95-uniform-catmull-rom-independent-v1',rows=rows,tube=tube,
                oldRuntimeRed=13,healthyTests=4,pointRows=len(rows),recoveredPointRows=11,topLevelRawMarkers=41,
                notes='Exact real Hermite basis of represented controls and local parameter. Legacy per-operation f32; only NaN payloads canonicalized, exact signed finite words retained. Recovered zero comparison may ignore its sign only where legacy lane nonfinite. Uncertifiable/overflow/NaN/out-of-scope route retains old whole point, no universal curve accuracy. Tube center/tangent/grid/bounds independent; same-host existing generator on separately authored analytic SampleCurve3 supplies full reference ring/trig words.')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--fixture',type=Path);ap.add_argument('--rust-words',action='store_true');a=ap.parse_args()
    d=result()
    if a.fixture:compare_fixture(a.fixture,d['rows'],d['tube'])
    print(fixture_words(d['rows'])+'\n\n'+tube_words(d['tube'])if a.rust_words else json.dumps(d,sort_keys=True,separators=(',',':')))
