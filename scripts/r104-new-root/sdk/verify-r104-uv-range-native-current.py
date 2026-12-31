#!/usr/bin/env python3
"""Strict actual corrected native UV edit witnesses, including frozen legacy."""
import argparse
import hashlib
import json
import re
from pathlib import Path

MARKERS = {
    "geometry::r104_uv_range_controls::r104_uv_range_native_existing_whole_edit_and_hidden_uv0_control":
        "R104_UV_RANGE_NATIVE_LEGACY payload=504 selected=16 full_partial_denied=true complete_cap=true hidden_uv0=true uv1=true owned=true clone=true exact_packet=true",
    "geometry::r104_uv_range_update_tests::r104_uv_range_native_atomic_denials_and_direct_setter":
        "R104_UV_RANGE_NATIVE denials=17 atomic=true skin_morph=true stale_missing=true arcs_retained=true ids_unconsumed=true direct_setter=true",
    "geometry::r104_uv_range_update_tests::r104_uv_range_native_hidden_authored_bits_bindings_and_noop":
        "R104_UV_RANGE_NATIVE hidden_uv0=true uv1=true exact_packet=true signed_zero=true clone=true bindings=true noop_arc=true complete_cap=true no_resources=true",
    "geometry::r104_uv_range_update_tests::r104_uv_range_native_transformed_smooth_and_primitive_cache":
        "R104_UV_RANGE_NATIVE transformed_smooth_bits=true normal_policy=true bounds=true primitive_noop=true changed_cache_only=true point=true line=true",
}
sha=lambda b:hashlib.sha256(b).hexdigest()

def validate(stdout, stderr, exit_code):
    assert exit_code==0 and not re.search(r"(^|\n)error(?:\[|:)",stderr)
    lines=stdout.splitlines()
    assert [l for l in lines if re.fullmatch(r"running [0-9]+ tests?",l)]==["running 4 tests"]
    summary=[l for l in lines if l.startswith("test result:")]
    assert len(summary)==1 and re.fullmatch(r"test result: ok\. 4 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in .+",summary[0])
    # With --nocapture --test-threads=1 the marker belongs to that actual test,
    # not a nearby test or a synthesized aggregate summary.
    actual=[]
    for i,line in enumerate(lines):
        if line.startswith("test ") and not line.startswith("test result:"):
            name,sep,marker=line.removeprefix("test ").partition(" ... ")
            assert sep and name in MARKERS and marker==MARKERS[name]
            assert i+1<len(lines) and lines[i+1]=="ok"
            actual.append(name)
    assert actual==list(MARKERS) and stdout.count("R104_UV_RANGE_NATIVE")==4
    assert all(stdout.count(marker)==1 for marker in MARKERS.values())
    return {"tests":4,"passes":4,"legacyTests":1,"newTests":3,"markers":MARKERS,
            "summary":summary[0],"stdoutSha256":sha(stdout.encode()),"exit":0}

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stdout",type=Path)
    ap.add_argument("stderr",type=Path)
    ap.add_argument("exit",type=int)
    a=ap.parse_args()
    print(json.dumps(validate(a.stdout.read_text(),a.stderr.read_text(),a.exit),sort_keys=True))
