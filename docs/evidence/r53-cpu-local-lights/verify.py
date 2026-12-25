#!/usr/bin/env python3
"""Replay the complete public-safe R53 numeric evidence using stdlib only."""
import base64
import collections
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import statistics

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
RUNS=("null","final-1","final-2")
WORKLOADS=(("sparse_points","320x180",128,0,1),
           ("sparse_spots","320x180",0,128,1),
           ("mixed_sparse","320x180",64,64,1),
           ("mixed_sparse","480x270",64,64,1),
           ("dense","192x144",16,16,1),("few","320x180",1,1,2),("none","320x180",0,0,2))
FRAME_CONTROLS=(("sparse",16,16),("dense",8,8),("none",0,0),("few",1,1),
                ("shadow_index",2,2),("invalid_boundary",12,14),("toon_blend",8,8))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify():
    expected_files={"README.md","timings.csv","controls.csv","summary.json","source-map.json",
                    "baseline-test-only.patch.gz.b64","verify.py"}
    sums={}
    for line in (HERE/"SHA256SUMS").read_text().splitlines():
        digest,path=line.split("  ",1)
        assert path in expected_files and path not in sums
        assert sha((HERE/path).read_bytes())==digest,path
        sums[path]=digest
    assert set(sums)==expected_files
    meta=json.loads((HERE/"source-map.json").read_text())
    for path,row in meta["measured_source_files"].items():
        body=(ROOT/path).read_bytes()
        assert len(body)==row["corrected_bytes"] and sha(body)==row["corrected_sha256"],path
        assert hashlib.sha1(b"blob "+str(len(body)).encode()+b"\x00"+body).hexdigest()==row["corrected_blob"],path
    patch=gzip.decompress(base64.b64decode((HERE/"baseline-test-only.patch.gz.b64").read_bytes()))
    assert sha(patch)==meta["raw_original_files"]["test-only.patch"]["sha256"]
    assert len(patch)==meta["raw_original_files"]["test-only.patch"]["bytes"]
    with (HERE/"timings.csv").open(newline="") as file:
        timings=list(csv.DictReader(file))
    with (HERE/"controls.csv").open(newline="") as file:
        controls=list(csv.DictReader(file))
    assert len(timings)==1008 and len(controls)==63
    prior=None
    keys=("name","size","workers","points","spots","coverage","rgba","depth")
    for phase in ("baseline-debug","corrected-debug","corrected-release-controls"):
        got=[r for r in controls if r["run"]==phase]
        want=[(n,"129x97",str(w),str(p),str(s),"12513") for n,p,s in FRAME_CONTROLS for w in (1,4)]
        assert len(got)==14 and [tuple(r[k] for k in keys[:6]) for r in got]==want
        assert all(r["active"]==("false" if phase=="baseline-debug" else "true") for r in got)
        compare=[tuple(r[k] for k in keys) for r in got]
        if prior is None: prior=compare
        else: assert compare==prior
        assert all(got[i]["rgba"]==got[i+1]["rgba"] and got[i]["depth"]==got[i+1]["depth"] for i in range(0,14,2))
    result={}
    reference=None
    row_index=0
    for run in RUNS:
        active="false" if run=="null" else "true"
        got=[r for r in controls if r["run"]=="timing-"+run]
        want=[(n,z,"1",str(p),str(s),str(math.prod(map(int,z.split("x"))))) for n,z,p,s,_ in WORKLOADS]
        assert len(got)==7 and [tuple(r[k] for k in keys[:6]) for r in got]==want
        assert all(r["active"]==active for r in got)
        reference_rows=[list(r[k] for k in keys) for r in got]
        if reference is None: reference=reference_rows
        else: assert reference_rows==reference
        result[run]=[]
        for name,size,_,_,reps in WORKLOADS:
            groups=collections.defaultdict(list)
            blocks=[]
            for block in range(12):
                block_rows=collections.defaultdict(list)
                order=("legacy","candidate","candidate","legacy") if block%2==0 else ("candidate","legacy","legacy","candidate")
                for slot,route in enumerate(order):
                    r=timings[row_index]; row_index+=1
                    want=(run,name,size,str(block),str(slot),route,str(reps),active)
                    assert tuple(r[k] for k in ("run","name","size","block","slot","route","reps","active"))==want
                    n=int(r["ns"])
                    assert n>0
                    groups[route].append(n)
                    block_rows[route].append(n)
                blocks.append(sum(block_rows["legacy"])/sum(block_rows["candidate"]))
            assert all(len(v)==24 for v in groups.values())
            medians={k:statistics.median(v) for k,v in groups.items()}
            result[run].append(dict(name=name,size=size,samples_per_route=24,median_ns=medians,
                p95_batch_average_ns={k:sorted(v)[math.ceil(.95*len(v))-1] for k,v in groups.items()},
                min_ns={k:min(v) for k,v in groups.items()},max_ns={k:max(v) for k,v in groups.items()},
                median_ratio=medians["legacy"]/medians["candidate"],paired_block_ratios=blocks,
                candidate_faster_blocks=sum(r>1 for r in blocks)))
    assert row_index==1008
    receipt=json.loads((HERE/"summary.json").read_text())
    assert receipt["rows"]==1008 and receipt["all_21_actual_controls_same_semantic_digest"] is True
    assert receipt["control_rows"]==reference and receipt["runs"]==result
    assert sum(r["candidate_faster_blocks"] for run in RUNS[1:] for r in result[run][:4])==96
    for run in RUNS:
        print(run,[(r["name"],r["size"],round(r["median_ratio"],3)) for r in result[run]])
    print("PASS: 1008 actual timing samples; 63 extracted actual controls; exact source, patch and summary checks")

if __name__=="__main__":
    verify()
