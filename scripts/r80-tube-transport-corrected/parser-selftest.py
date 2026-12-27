#!/usr/bin/env python3
"""Pure model and fail-closed parser exercise only; not a Rust run."""
import ctypes, json, math, runpy, struct
from pathlib import Path
here=Path(__file__).resolve().parent
g=runpy.run_path(str(here/"verify-r80-tube.py"))
o=json.loads((here/"oracle.expected.json").read_bytes())
lib=ctypes.CDLL("libm.so.6")
for name in ("sinf","cosf"):
    fn=getattr(lib,name);fn.argtypes=[ctypes.c_float];fn.restype=ctypes.c_float

def f(x):return struct.unpack(">f",struct.pack(">f",x))[0]
def w(x):return struct.pack(">f",x).hex()
def words(v):return ",".join(map(w,v))
def scale(v,a):return [f(x*a) for x in v]
def sub(a,b):return [f(x-y) for x,y in zip(a,b,strict=True)]
def add(a,b):return [f(x+y) for x,y in zip(a,b,strict=True)]
def dot(a,b):
    p=[f(x*y) for x,y in zip(a,b,strict=True)];return f(f(p[0]+p[1])+p[2])
def cross(a,b):return [f(f(a[i]*b[j])-f(a[j]*b[i])) for i,j in [(1,2),(2,0),(0,1)]]
def unit(v):
    n=f(math.sqrt(dot(v,v)))
    return [f(x/n) for x in v] if n else None

def marker_case(name,mode):
    data=o["cases"][name];S=data["samples"];n=len(S);prev=[-1.,0.,0.]
    marks=[f"R80_TUBE_CASE case={name} samples={n} vertices={n*5} indices={(n-1)*24} point_calls={n} tangent_calls={n+1}"]
    inds=[]
    for i in range(n-1):
        for j in range(4):
            a=i*5+j;b=a+5;inds.extend([a,a+1,b,b,a+1,b+1])
    marks.append(f"R80_TUBE_INDEX case={name} data="+",".join(map(str,inds)));points=[]
    for i,s in enumerate(S):
        c=g["vector"](s["p"]);t=unit(g["vector"](s["t"]))
        if mode=="corrected" and not data["oldPhase"]:
            # Analytic independent ideal frame, explicitly *not* a proposed or
            # executed corrected Rust implementation.
            T=g["unit"](g["vector"](s["t"]))
            prev=[f(-T[2]),0.,f(T[0])];binormal=[0.,-1.,0.]
        else:
            # Source-order represented baseline projection, pure arithmetic
            # model only, libm f32 sin/cos for realistic seam samples.
            prev=unit(sub(prev,scale(t,dot(prev,t)))) or prev
            binormal=unit(cross(t,prev)) or [0.,1.,0.]
        marks.append(f"R80_TUBE_INPUT case={name} ring={i} p="+",".join(s["p"])+" t="+",".join(s["t"]))
        for j in range(5):
            phi=f(f(j/4)*f(math.tau));d=add(scale(prev,lib.cosf(phi)),scale(binormal,lib.sinf(phi)))
            p=add(c,scale(d,.25));normal=unit(d) or [0.,1.,0.];points.append(p)
            marks.append(f"R80_TUBE_VERTEX case={name} ring={i} j={j} p={words(p)} n={words(normal)} uv={w(i/(n-1))},{w(j/4)}")
    mn=[min(p[k] for p in points) for k in range(3)];mx=[max(p[k] for p in points) for k in range(3)]
    marks.append(f"R80_TUBE_BOUNDS case={name} min={words(mn)} max={words(mx)}")
    geometry,phase=(True,True) if mode=="corrected" else (data["oldGeometry"],data["oldPhase"])
    marks.append(f"R80_TUBE_RESULT case={name} geometry={str(geometry).lower()} phase={str(phase).lower()}")
    return marks

def synthetic(kind,mode):
    tests=o[kind];red=kind=="desired" and mode=="old";ls=[f"running {len(tests)} tests"]
    for test,name in sorted(tests.items()):
        if name=="denials":
            marks=[f"R80_TUBE_DENIAL case={n} error={v}" for n,v in o["denials"].items()]+["R80_TUBE_DENIAL_RESULT invalid_preflight_calls=0 center_point_calls=3 center_tangent_calls=4"]
        else:marks=marker_case(name,mode)
        ls.append(f"test {test} ... "+marks[0]);ls += marks[1:]
        if red:ls += [f"R80 intended sampled tube frame mismatch case={name}","FAILED"]
        else:ls.append("ok")
    if red:ls += ["failures:"]+["    "+n for n in sorted(tests)]
    ls.append(f"test result: {'FAILED' if red else 'ok'}. {0 if red else len(tests)} passed; {len(tests) if red else 0} failed; 0 ignored; 0 measured; {5 if kind=='desired' else 6} filtered out; finished in 0.00s")
    return ("\n".join(ls)+"\n").encode()

for kind in ("prior","desired"):
    for mode in ("old","corrected"):
        raw=synthetic(kind,mode);actual=g["phase_log"](raw,101 if mode=="old" and kind=="desired" else 0,o,kind,mode)
        print("PURE_MODEL",kind,mode,actual["markers"],actual["markerSHA256"],{n:(x["geometry"],x["phase"],x["maxTangentResidual"],x["maxPhaseComponentError"]) for n,x in actual["cases"].items()})
raw=synthetic("desired","old")
cases=[
    (raw.replace(b"case=axis90 samples=3",b"case=axis90 samples=4",1),101),
    (raw.replace(b"p=00000000,00000000,00000000 t=",b"p=80000000,00000000,00000000 t=",1),101),
    (raw.replace(b"data=0,1,5,",b"data=0,2,5,",1),101),
    (raw.replace(b"geometry=false phase=false",b"geometry=true phase=false",1),101),
    (raw.replace(b"R80 intended sampled tube frame mismatch case=axis90",b"unexpected panic",1),101),
    (raw.replace(b"6 failed;",b"5 failed;",1),101),
    (raw,0),
    (b"\n".join(l for l in raw.splitlines() if b"R80_TUBE_VERTEX case=axis90 ring=1 j=0" not in l)+b"\n",101),
    (raw.replace(b"R80_TUBE_RESULT case=axis90",b"R80_TUBE_RESULT R80_TUBE_RESULT case=axis90",1),101),
]
for i,(bad,ex) in enumerate(cases):
    try:g["phase_log"](bad,ex,o,"desired","old")
    except AssertionError:pass
    else:raise AssertionError(f"guard admitted synthetic malformed case {i}")
print("PURE parser selftest PASS",len(cases),"negative controls; no actual Rust execution")
