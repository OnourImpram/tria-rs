#!/usr/bin/env python3
"""Strict R115 sparse raw-ray logical storage and semantic markers."""
import hashlib,json,re,sys
from pathlib import Path
TARGET="R115_RAY_TARGET: sparse undeformed world ray allocates authored vertex cache"
HEALTHY="raw_ray::r115_sparse_raw_ray_tests::r115_raw_ray_legacy_and_validation_controls"
REQUIRED="raw_ray::r115_sparse_raw_ray_tests::r115_sparse_undeformed_raw_ray_has_no_dense_cache"
WORK=[("above-threshold",1,64),("below-authored-threshold",1,63),("dormant",1,64),("posed",1,64),("cross-draw-tie",2,128),("hidden",0,0),("styled",0,0)]
SPARSE=[("sparse-points",1,262144),("sparse-lines",1,262144),("exact-threshold",1,64),("unused-overflow",1,64),("used-overflow",1,64)]
H=lambda b:hashlib.sha256(b).hexdigest()
def verify(phase,root):
    assert phase in ("old","new")
    exitcode=101 if phase=="old" else 0
    assert (root/"exit").read_text().strip()==str(exitcode)
    stdout=(root/"stdout").read_bytes();stderr=(root/"stderr").read_bytes()
    s=stdout.decode("utf8",errors="strict");e=stderr.decode("utf8",errors="strict")
    assert re.findall(r"(?m)^running (\d+) tests?$",s)==["2"]
    assert re.findall(r"(?m)^test (raw_ray::r115_sparse_raw_ray_tests::\w+) \.\.\. ",s)==[HEALTHY,REQUIRED]
    # Cargo's one expected OLD test-harness trailer is not a compile error.
    trailer = "error: test failed, to rerun pass `-p tria-render --lib`"
    errors = re.findall(r"(?m)^error(?:\[[^]]+\])?:[^\n]*$", e)
    assert errors == ([trailer] if phase == "old" else []), errors
    cases=WORK+(SPARSE if phase=="old" else [(n,0,0) for n,_,_ in SPARSE])
    expected=[f"case={n} buffers={b} slots={v} capacity={v} stride=16" for n,b,v in cases]
    markers=re.findall(r"(?m)^(?:test \S+ \.\.\. )?R115_RAY_WORK (.+)$",s);assert markers==expected,markers
    point="Point { occurrence: 1, vertex: 2 }";line="Line { segment: 1, vertices: [2, 3] }"
    hits=[f"case={n} primitive={point} depth_bits={d:016x} uv=80000000,3f000000 fraction=None" for n,d in [("above-threshold",0x3ff0000000000000),("below-authored-threshold",0x3ff0000000000000),("dormant",0x3ff0000000000000),("posed",0x3ff8000000000000),("cross-draw-tie",0x3ff0000000000000),("sparse-points",0x3ff0000000000000)]]
    hits.append(f"case=sparse-lines primitive={line} depth_bits=4000000000000000 uv=3f000000,3f000000 fraction=Some(4602678819172646912)")
    hits.extend(f"case={n} primitive={point} depth_bits=3ff0000000000000 uv=80000000,3f000000 fraction=None" for n in ("exact-threshold","unused-overflow"))
    assert re.findall(r"(?m)^R115_RAY_HIT (.+)$",s)==hits
    assert re.findall(r"(?m)^R115_RAY_CONTROL (.+)$",s)==["hidden=miss","styled=miss","invalid-settings=denied","used-overflow=Transform"]
    assert re.findall(r"(?m)^R115_RAY_COMPLETE (.+)$",s)==["cases=5 authored_large=262144 references=8"]
    healthy=s.split("test "+HEALTHY+" ... ",1)[1].split("test "+REQUIRED+" ... ",1)[0]
    required=s.split("test "+REQUIRED+" ... ",1)[1]
    assert re.findall(r"(?m)^ok$",healthy)==["ok"] and "FAILED" not in healthy
    summary=re.findall(r"(?m)^test result: (.+)$",s);assert len(summary)==1
    if phase=="old":
        assert re.findall(r"(?m)^FAILED$",required)==["FAILED"] and e.count(TARGET)==1
        assert re.findall(r"(?m)^thread '([^']+)'(?: \(\d+\))? panicked at ",e)==[REQUIRED]
        assert summary[0].startswith("FAILED. 1 passed; 1 failed; 0 ignored; 0 measured;")
        assert re.findall(r"(?m)^    (raw_ray::r115_sparse_raw_ray_tests::\w+)$",required)==[REQUIRED]
    else:
        assert re.findall(r"(?m)^ok$",required)==["ok"] and "FAILED" not in required
        assert "panicked at" not in s+e and TARGET not in s+e
        assert summary[0].startswith("ok. 2 passed; 0 failed; 0 ignored; 0 measured;")
    behavior=[line for line in s.splitlines() if line.startswith(("R115_RAY_HIT ","R115_RAY_CONTROL ","R115_RAY_COMPLETE "))]
    return {"phase":phase,"exit":exitcode,"tests":2,"passed":1 if phase=="old" else 2,"workRows":len(markers),"healthyWorkRows":len(WORK),"targetWorkRows":len(SPARSE),"largeLogicalBytesPerQuery":262144*16 if phase=="old" else 0,"scope":"world-cache capacity only; not allocator RSS, elapsed time or physical memory","behaviorSha256":H("\n".join(behavior).encode()),"workSha256":H("\n".join(markers).encode()),"stdoutSha256":H(stdout),"stderrSha256":H(stderr)}
if __name__=="__main__":
    assert len(sys.argv)==3
    print(json.dumps(verify(sys.argv[1],Path(sys.argv[2])),sort_keys=True))
