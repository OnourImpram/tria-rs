#!/usr/bin/env python3
"""Pure independent R109 NEW particle coverage and unchanged legacy witnesses."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

P=argparse.ArgumentParser()
P.add_argument("evidence", type=Path)
a=P.parse_args()
root=a.evidence
CASES={"radial":9,"textured":16,"hole":12,"perspective":16,"orthographic":16,
       "near-tie":16,"cutoff":0,"above-cutoff":16,"zero-size":0,"far":0,"blocked":16}
def H(b): return hashlib.sha256(b).hexdigest()
def pin(b): return {"bytes":len(b),"sha256":H(b)}
def read(p):
    assert p.is_file() and not p.is_symlink(),p
    return p.read_bytes()

def oracle(case):
    rgba=bytearray();depth=bytearray();picks=bytearray()
    for y in range(64):
        for x in range(64):
            yes=False;red=0;alpha=1.0
            if case=="radial":
                d=(x-32)**2+(y-32)**2
                if d in (0,1,2):red,alpha={0:(255,1.0),1:(198,.5625),2:(137,.25)}[d];yes=True
            elif case not in ("cutoff","zero-size","far") and 30<=x<34 and 30<=y<34:
                yes=not(case=="hole" and x>=32 and y<32)
                if yes:red=255
                if case=="above-cutoff":alpha=struct.unpack("<f",struct.pack("<I",0x38d1b718))[0]
            rgba.extend((0,0,255,255)if case=="blocked"else(red,0,0,255))
            depth.extend(struct.pack("<f",.125 if case=="blocked"else 1.0))
            if not yes:picks.extend(bytes(37));continue
            pos=(1/32,-1/32,-2)if case=="perspective"else(1/64,-1/64,-2 if case=="orthographic"else .25 if case=="near-tie"else .5)
            z=.75 if case=="perspective"else .25 if case=="near-tie"else .5
            picks.extend(struct.pack("<BII7f",1,0,int(case=="near-tie"),*pos,z,(x-30)/4,(y-30)/4,alpha))
    assert sum(picks[i] for i in range(0,len(picks),37))==CASES[case]
    return {case+".rgba":bytes(rgba),case+".depth-f32le":bytes(depth),case+".oracle-picks":bytes(picks)}

def evidence(profile):
    d=root/profile;raw=d/"raw"
    assert read(d/"legacy.exit")==b"0\n"
    log=read(d/"legacy.log").decode()
    assert re.findall(r"(?m)^running (\d+) tests?$",log)==["2"]
    assert re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; 0 measured; (\d+) filtered out;",log)==[("2","0","0","0")]
    assert not re.search(r"panicked at|could not compile|error\[E\d+\]",log)
    assert all(log.count(f"test {n} ... ")==1 for n in ("r109_particle_visible_coverage_and_legacy_picking_scope","r109_particle_legacy_invalid_query_controls"))
    lines=[s[s.index("R109_PARTICLE_"):] for s in log.splitlines()if "R109_PARTICLE_"in s]
    expected=["R109_PARTICLE_LEGACY_INVALID outside=2 bad_size=6 invalid_camera=1 raw_point=1 raw_ray=1"]
    expected.extend(f"R109_PARTICLE_LEGACY case={c} analytic_coverage={n} mesh_hits={4096 if c=='blocked' else 0} raw_point_hits=0 workers_exact=true" for c,n in CASES.items())
    expected.append("R109_PARTICLE_LEGACY_DONE cases=11 existing_api_preserved=true")
    assert lines==expected,(profile,lines)
    wanted={}
    for c in CASES:wanted.update(oracle(c))
    assert len(wanted)==33
    actual={c+".actual-picks":wanted[c+".oracle-picks"] for c in CASES}
    assert set(wanted)|set(actual)=={p.name for p in raw.iterdir()}
    assert all(read(raw/n)==b for n,b in actual.items()),f"{profile} actual selector raw mismatch"
    assert all(read(raw/n)==b for n,b in wanted.items()),f"{profile} literal raw mismatch"
    assert read(d/"api.exit")==b"0\n"
    api=read(d/"api.log");api_log=api.decode()
    assert re.findall(r"(?m)^running (\d+) tests?$",api_log)==["1"]
    assert re.findall(r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; 0 measured; (\d+) filtered out;",api_log)==[("1","0","0","0")]
    assert not re.search(r"panicked at|could not compile|error\[E\d+\]",api_log)
    assert api_log.count("test r109_particle_additive_query_contract ... ")==1
    markers=[line[line.index("R109_PARTICLE_"):] for line in api_log.splitlines() if "R109_PARTICLE_" in line]
    expected=[f"R109_PARTICLE_API case={c} exact_coverage={n} identity_exact=true" for c,n in CASES.items()]
    expected.append("R109_PARTICLE_API_DONE cases=11 outside=2 bad_size=3 invalid_camera=1")
    assert markers==expected,(profile,markers)
    return {"profile":profile,"legacy_runtime_pass":2,"new_query_runtime_pass":1,"actual_oracle_raw":{n:pin(b)for n,b in sorted(wanted.items())},"actual_query_raw":{n:pin(b)for n,b in sorted(actual.items())},"coverage_cases":CASES,"actual_legacy_log":pin(log.encode()),"actual_query_log":pin(api)}

results=[evidence(p)for p in ("debug","release")]
assert results[0]["actual_oracle_raw"]==results[1]["actual_oracle_raw"]
assert results[0]["actual_query_raw"]==results[1]["actual_query_raw"]
assert sum(CASES.values())==117
print(json.dumps({"status":"PASS","source_contract":"additive native local particle coverage selector actual; existing renderer and old mesh APIs positive","exact_raw_per_profile":44,"legacy_raw_per_profile":33,"new_query_raw_per_profile":11,"analytic_coverage_total":117,"visible_particle_only_coverage":101,"profiles":results},sort_keys=True))
