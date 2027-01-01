#!/usr/bin/env python3
"""Strict frozen R112 native evidence oracle; does not run the renderer."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

P = "raster::r112_line_clip_tests::"
TESTS = ["extreme_outside_first_clips_to_plane", "extreme_outside_first_raster_preserves_visible_segment", "healthy_clipping_and_direction_controls"]
SENTINELS = ["R112_LINE_CLIP_TARGET: finite outside-first segment lost its boundary", "R112_LINE_RASTER_TARGET: visible finite line coverage lost"]
ROUTES = ["raw", "debug-scene", "debug-overlay"]
WORKERS = [1, 4, 16]
H = lambda v: hashlib.sha256(v).hexdigest()

def verify(phase, directory):
    old = phase == "old"
    stdout = (directory / "stdout").read_text()
    stderr = (directory / "stderr").read_text()
    assert (directory / "exit").read_text().strip() == ("101" if old else "0")
    raw = directory / "raw"
    assert len(re.findall(r"(?m)^running 3 tests$", stdout)) == 1
    for test in TESTS:
        assert len(re.findall(r"(?m)^test "+re.escape(P+test)+r" \.\.\. ", stdout)) == 1
    expected_summary = "FAILED. 1 passed; 2 failed; 0 ignored" if old else "ok. 3 passed; 0 failed; 0 ignored"
    assert re.findall(r"(?m)^test result: (.*?); 0 measured; \d+ filtered out; finished in .*s$", stdout) == [expected_summary]
    assert not re.search(r"(?im)^error(?:\[E\d+\]|: (?!test failed))", stderr)
    for i, sentinel in enumerate(SENTINELS):
        assert stderr.count(sentinel) == (1 if old else 0)
        assert bool(re.search(r"thread '"+re.escape(P+TESTS[i])+r"'(?: \(\d+\))? panicked at", stderr)) == old
    assert len(re.findall(r"(?m)^thread '.*'\s*(?:\(\d+\))? panicked at", stderr)) == (2 if old else 0)
    if old:
        for name in TESTS[:2]:
            assert len(re.findall(r"(?m)^    "+re.escape(P+name)+r"$",stdout)) == 1
    else:
        assert "FAILED" not in stdout

    # libtest can put the first emitted marker on the test-title line.
    marker_lines = []
    for line in stdout.splitlines():
        line = re.sub(r"^test "+re.escape(P)+r"(?:"+"|".join(map(re.escape,TESTS))+r") \.\.\. ", "", line)
        if line.startswith(("R112_CLIP ","R112_RASTER ","R112_CLIP_HEALTHY ")):
            marker_lines.append(line)
    assert len(marker_lines) == 62
    assert len(marker_lines) == len(set(marker_lines))
    markers = set(marker_lines)
    expected = set()
    def hex32(value): return struct.pack(">f",value).hex()
    def clip(case, a,b,aw=1.0,bw=1.0):
        expected.add("R112_CLIP case="+case+" "+" ".join(k+"="+hex32(v) for k,v in
            zip(("ax","bx","aw","bw","az","bz","world_a","world_b"),(a,b,aw,bw,0.5*aw,0.5*bw,a,b),strict=True)))
    for side,sign in [("left",-1.0),("right",1.0)]:
        clip("target-"+side,0.0 if old else sign,0.0)
        clip("reverse-"+side,0.0,sign)
        clip("ordinary-"+side,sign,0.0)
    clip("unequal-w",-1.5,0.0,1.5,2.0)
    expected.add("R112_CLIP_HEALTHY fully_outside=2 unequal_w=1")
    raw_names=set();raw_receipt={}
    for kind in ["target","reverse","ordinary"]:
        for side in ["left","right"]:
            for route in ROUTES:
                case=f"{kind}-{side}-{route}"
                columns=[16] if old and kind=="target" else list(range(17) if side=="left" else range(16,32))
                rgba=bytearray(bytes((0,0,0,255))*1024)
                depth=bytearray(struct.pack("<f",1.0)*1024)
                for x in columns:
                    off=(16*32+x)*4
                    rgba[off]=255
                    if route=="raw":depth[off:off+4]=struct.pack("<f",0.5)
                for workers in WORKERS:
                    expected.add(f"R112_RASTER case={case} workers={workers} red={len(columns)} written={len(columns) if route=='raw' else 0}")
                    for ext,data in [("rgba",rgba),("depth",depth)]:
                        name=f"{case}-w{workers}.{ext}";raw_names.add(name)
                        actual=(raw/name).read_bytes();assert actual==data, name
                        raw_receipt[name]=H(actual)
    assert markers==expected,(markers-expected,expected-markers)
    assert len(raw_names)==108 and {p.name for p in raw.iterdir()}==raw_names
    return {"phase":phase,"nativeExit":101 if old else 0,"namedTests":3,"passed":1 if old else 3,
            "intendedFailed":2 if old else 0,"directRows":7,"rasterRows":54,"rawFiles":108,
            "rawBytes":442368,"rawSHA256":dict(sorted(raw_receipt.items())),"literalIndependentPixelDepthOracle":True}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=["old","new"])
    p.add_argument("directory",type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.phase,a.directory),sort_keys=True))
