#!/usr/bin/env python3
"""Pure independent R109 OLD capability witness and exact absent selector gate."""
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
    assert set(wanted)=={p.name for p in raw.iterdir()} and len(wanted)==33
    assert all(read(raw/n)==b for n,b in wanted.items()),f"{profile} literal raw mismatch"
    assert read(d/"selector.exit")==b"101\n"
    stdout=read(d/"selector.jsonl")
    rows=[json.loads(s)for s in stdout.decode().splitlines()]
    finals=[r for r in rows if r.get("reason")=="build-finished"]
    assert finals==[{"reason":"build-finished","success":False}]
    errors=[r for r in rows if r.get("reason")=="compiler-message" and r.get("message",{}).get("level")=="error"]
    assert len(errors)==1,(profile,errors)
    e=errors[0]
    assert e["target"]["name"]=="r109_particle_pixel_api" and e["target"]["kind"]==["test"]
    m=e["message"];assert m["code"]["code"]=="E0599" and re.search(r"no method named `pick_particle_pixel`",m["message"]) and "Frame" in m["message"]
    spans=[s for s in m["spans"]if s["is_primary"]]
    assert len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("crates/tria-render/tests/r109_particle_pixel_api.rs") and spans[0]["line_start"]==spans[0]["line_end"]==9
    stderr=read(d/"selector.stderr")
    assert b"could not compile `tria-render` (test \"r109_particle_pixel_api\") due to 1 previous error" in stderr,stderr[-2000:]
    return {"profile":profile,"legacy_runtime_pass":2,"documented_capability_absence":"single exact E0599; not a defect-red on existing API","selector_span":spans[0],"actual_oracle_raw":{n:pin(b)for n,b in sorted(wanted.items())},"coverage_cases":CASES,"actual_legacy_log":pin(log.encode()),"actual_selector_stdout":pin(stdout),"actual_selector_stderr":pin(stderr)}

results=[evidence(p)for p in ("debug","release")]
assert results[0]["actual_oracle_raw"]==results[1]["actual_oracle_raw"]
assert sum(CASES.values())==117
print(json.dumps({"status":"PASS","source_contract":"additive particle coverage selector absent, old renderer and old mesh APIs positive","exact_raw_per_profile":33,"analytic_coverage_total":117,"visible_particle_only_coverage":101,"profiles":results},sort_keys=True))
