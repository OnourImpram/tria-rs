#!/usr/bin/env python3
"""R85 independent raw hull oracle. Native/official original records only."""
import argparse,collections,hashlib,json,math,re,struct
from fractions import Fraction as F
from pathlib import Path
if not __debug__:raise RuntimeError("strict assertions required")
H=Path(__file__).resolve().parent
O=json.loads((H/"oracle.json").read_bytes())
TESTS=O["tests"]
RETAIN=("tools::tests::hulls_hold_every_point_and_are_closed","tools::tests::hulls_are_closed_and_hold_every_point","tools::tests::large_hulls_take_little_more_than_linear_work","tools::tests::hulls_far_from_the_origin_face_outward")
sha=lambda b:hashlib.sha256(b).hexdigest()
word=lambda v:struct.pack(">f",float(v)).hex()
def f(w):
    assert re.fullmatch("[0-9a-f]{8}",w)
    x=struct.unpack(">f",bytes.fromhex(w))[0];assert math.isfinite(x)
    return F(x)
def unpack(s,count):
    a=[x.split("/") for x in s.split(",")] if s!="-" else []
    assert all(len(r)==count and all(re.fullmatch("[0-9a-f]{8}",v) for v in r) for r in a)
    return a
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def solid(p,triangles):
    # p records the exact authored represented chart from independent
    # Fraction source, not a mesh or a product-selected vertex order.
    origin=tuple(map(f,p["origin"]));side=f(p["side"]);assert side>0
    corners={tuple(v) for v in p["corners"]};src={tuple(v) for v in unpack(p["input"],3)}
    inputs=[tuple(2*(f(v)-o)/side for v,o in zip(q,origin)) for q in src]
    assert corners<=src and len(triangles)==p["triangles"]
    seen=set();edges=collections.Counter();volume=F(0)
    for tri in triangles:
        vs=[]
        for pos,norm in tri:
            assert tuple(pos) in corners and tuple(pos) in src
            seen.add(tuple(pos))
            q=tuple(2*(f(v)-o)/side for v,o in zip(pos,origin));assert all(v in (0,2) for v in q)
            vs.append(q)
        a,b,c=vs;n=cross(sub(b,a),sub(c,a));nn=dot(n,n);assert nn>0
        assert all(dot(n,sub(x,a))<=0 for x in inputs)
        for pos,normal in tri:
            ns=tuple(map(f,normal));assert abs(float(dot(ns,ns))-1)<=2e-7
            assert all(abs(float(g)-float(w)/math.sqrt(float(nn)))<=1e-7 for g,w in zip(ns,n))
        volume+=dot(a,cross(b,c))
        for i in range(3):edges[(vs[i],vs[(i+1)%3])]+=1
    assert seen==corners and volume==p["volume6x8"]
    assert len(edges)==2*p["closed_edges"] and all(v==1 and edges[(b,a)]==1 for (a,b),v in edges.items())
    return {"vertices":len(triangles)*3,"triangles":len(triangles),"coordinate_edges":len(edges)//2,"scaled_volume6":int(volume),"exact_support":True,"closed_outward":True,"normal_orientation":True}
def native_mesh(row,p):
    bmin,bmax,indices,vertices=row["payload"].split(";")
    assert bmin=="/".join(p["origin"])
    assert bmax=="/".join(word(f(v)+f(p["side"])) for v in p["origin"])
    idx=[int(n,16) for n in indices.split("/")]
    verts=unpack(vertices,8)
    assert len(verts)==3*p["triangles"] and idx==list(range(len(verts)))
    assert all(v[6:]==["00000000","00000000"] for v in verts)
    data=solid(p,[[(v[:3],v[3:6]) for v in verts[i:i+3]] for i in range(0,len(verts),3)])
    assert row["triangles"]==str(data["triangles"]) and row["edges"]==str(data["coordinate_edges"]) and row["volume6x8"]==str(data["scaled_volume6"])
    return data
def fields(s):
    t=s.split();assert all(x.count("=")==1 for x in t);q=dict(x.split("=",1) for x in t);assert len(q)==len(t);return q
def read_test(root,profile,test,phase):
    stem=root/f"{profile}-{test}"
    command=Path(str(stem)+".command").read_text().strip();rc=Path(str(stem)+".exit").read_text().strip();b=Path(str(stem)+".log").read_bytes();s=b.decode()
    rel=" --release" if profile=="release" else ""
    want=f"cargo test --locked -p tria-geometry --all-features{rel} --test r85_convex_hull_grid_translation -- {test} --exact --nocapture --test-threads=1"
    assert command==want
    red=phase=="old" and test in O["red"]
    assert rc==("101" if red else "0")
    assert s.count("running 1 test")==1 and re.search(r"(?m)^test "+re.escape(test)+r" \.\.\.",s)
    expected={p["case"]:p for p in TESTS[test]};actual={}
    for line in s.splitlines():
        prefix="R85_CONVEX_GRID " if "R85_CONVEX_GRID " in line else "R85_CONVEX_DENY " if "R85_CONVEX_DENY " in line else None
        if prefix is None:continue
        q=fields(line.split(prefix,1)[1]);case=q["case"];assert case in expected and case not in actual;p=expected[case]
        assert q["input"]==p["input"] and q["state"]=="true"
        if prefix=="R85_CONVEX_GRID ":
            assert p["kind"]=="solid" and set(q)=={"case","expect","result","input","triangles","edges","volume6x8","payload","state","deterministic","ok"}
            assert q["expect"]=="solid" and q["result"]==p["old" if phase=="old" else "desired"]
            if red:
                assert q["result"]=="InvalidPrimitive" and q["triangles"]==q["edges"]==q["volume6x8"]=="0" and q["payload"]=="-" and q["deterministic"]==q["ok"]=="false"
                assert s.count("R85_CONVEX_GRID_EXPECTED_OLD_REJECTION "+case)==1
            else:
                assert q["deterministic"]==q["ok"]=="true" and q["result"]=="Ok"
                native_mesh(q,p)
        else:
            assert p["kind"]=="deny" and set(q)=={"case","expected","result","input","state","ok"}
            assert q["expected"]==q["result"]==p["desired"] and q["ok"]=="true"
        actual[case]=q
    assert set(actual)==set(expected)
    assert not re.search(r"error\[E[0-9]+\]|could not compile|SIG(?:SEGV|ABRT|KILL)",s)
    if red:
        assert s.count("panicked at")==1 and re.search(r"test result: FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; 11 filtered out;",s)
    else:
        assert "panicked at" not in s and "R85_CONVEX_GRID_EXPECTED_OLD_REJECTION" not in s and re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 11 filtered out;",s)
    return {"exit":int(rc),"rows":actual,"raw_sha256":sha(b)}
def retained(root,profile,test):
    stem=root/f"{profile}-retained-{test.rsplit('::',1)[1]}"
    cmd=Path(str(stem)+".command").read_text().strip();rc=Path(str(stem)+".exit").read_text().strip();b=Path(str(stem)+".log").read_bytes();s=b.decode()
    rel=" --release" if profile=="release" else ""
    assert cmd==f"cargo test --locked -p tria-geometry --all-features{rel} --lib -- {test} --exact --nocapture --test-threads=1"
    assert rc=="0" and "panicked at" not in s and re.search(r"(?m)^test "+re.escape(test)+r" \.\.\. ok$",s)
    assert s.count("running 1 test")==1 and re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured;",s)
    body=s.split("running 1 test",1)[1].split("\ntest result:",1)[0]
    return {"name":test,"actual_test_stdout":body,"raw_sha256":sha(b)}
def profile(root,p,phase):
    rows={t:read_test(root,p,t,phase) for t in TESTS}
    ctrl={t:retained(root,p,t) for t in RETAIN}
    assert sum(len(v["rows"]) for v in rows.values())==26
    assert sum(v["exit"]==101 for v in rows.values())==(8 if phase=="old" else 0)
    return {"rows":rows,"retained":ctrl}
def semantic(q):
    return {k:{t:{x:v for x,v in p.items() if x!="raw_sha256"} for t,p in v.items()} for k,v in q.items()}
def official(root):
    j=json.loads((root/"official.json").read_bytes())
    assert j["revision"]=="188" and j["scope"]=="actual official ConvexGeometry, geometry only; no exact face-order or denial parity"
    expected={p["case"]:p for cases in TESTS.values() for p in cases if p["kind"]=="solid"}
    assert len(expected)==15 and len(j["rows"])==15
    actual={}
    for r in j["rows"]:
        assert r["case"] not in actual;p=expected[r["case"]];assert r["input"]==p["input"] and r["indexed"] is False
        v=unpack(r["vertices"],6)
        report=solid(p,[[(x[:3],x[3:6]) for x in v[i:i+3]] for i in range(0,len(v),3)])
        actual[r["case"]]={"vertices_wire":r["vertices"],"analytic":report}
    assert set(actual)==set(expected)
    return actual
def main():
    p=argparse.ArgumentParser();p.add_argument("--phase",choices=("old","corrected"),required=True);p.add_argument("--root",type=Path,required=True);p.add_argument("--prior",type=Path);a=p.parse_args()
    result={v:profile(a.root,v,a.phase) for v in ("debug","release")}
    assert semantic(result["debug"])==semantic(result["release"])
    if a.phase=="corrected":
        assert a.prior
        for v in ("debug","release"):
            old=semantic(profile(a.prior,v,"old"));new=semantic(result[v])
            assert old["retained"]==new["retained"]
            assert all(old["rows"][t]==new["rows"][t] for t in O["healthy"])
    else:assert a.prior is None
    ref=official(a.root)
    print(json.dumps({"classification":"strict_actual_"+a.phase,"profiles":result,"official":ref,"per_profile":{"named_tests":12,"intended_old_rejections":8 if a.phase=="old" else 0,"success_solids":7 if a.phase=="old" else 15,"typed_denials":11,"total_rows":26,"retained_named_tests":4,"official_geometric_reference_charts":15}},sort_keys=True,indent=2))
if __name__=="__main__":main()
