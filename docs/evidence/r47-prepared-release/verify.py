#!/usr/bin/env python3
"""Verify the extracted public numeric receipt; the private raw ZIP is not required."""
import base64
import csv
import hashlib
import json
import math
import statistics
from pathlib import Path

WORKLOADS={
    "dynamic256_shared4": (256,4,64,(4,4)),
    "dynamic1024_shared4": (1024,4,24,(4,4)),
    "dynamic1024_unique_equal4": (1024,4,24,(1024,1024)),
    "dynamic1024_unique1024": (1024,1024,12,(1024,1024)),
    "mixed256": (256,12,48,None),
    "tiny1": (1,1,128,(1,1)),
    "empty0": (0,1,128,(0,0)),
}
TIERS=("full","downlevel")
BLOCKS=24
SAMPLE_HEADER="run,workload,tier,block,slot,route,reps,elapsed_ns".split(",")
CONTROL_HEADER="run,workload,tier,phase,instances,rows,records,batches,color_draws,memo_packs,memo_interns,canonical_packs,canonical_interns,exact_records,exact_materials,exact_batches,exact_stats".split(",")

def records(path, header):
    with path.open(newline="") as f:
        reader=csv.DictReader(f)
        assert reader.fieldnames==header,(path.name,reader.fieldnames)
        out=list(reader)
    assert all(None not in r and all(v is not None for v in r.values()) for r in out)
    return out

def metric(samples):
    ordered=sorted(samples)
    assert len(ordered)==48
    return {"median_us":statistics.median(ordered),
            "p95_batch_average_us":ordered[math.ceil(len(ordered)*.95)-1],
            "min_us":ordered[0],"max_us":ordered[-1]}

def compute(root):
    controls=records(root/"control-rows.csv",CONTROL_HEADER)
    assert len(controls)==112
    seen=set()
    for r in controls:
        run=int(r["run"]);name=r["workload"];tier=r["tier"];phase=int(r["phase"])
        assert run in (1,2) and name in WORKLOADS and tier in TIERS and 0<=phase<4
        key=(run,name,tier,phase)
        assert key not in seen;seen.add(key)
        n,rows,reps,w=WORKLOADS[name]
        assert (int(r["instances"]),int(r["rows"]))==(n,rows)
        a,b,c,d=(int(r[k]) for k in ("memo_packs","memo_interns","canonical_packs","canonical_interns"))
        rec,batch,draws=(int(r[k]) for k in ("records","batches","color_draws"))
        assert all(r[k]=="true" for k in ("exact_records","exact_materials","exact_batches","exact_stats"))
        if name=="mixed256":
            assert (c,d)==(256,272) and rec==272 and draws==batch and draws>1 and 0<a<=c and 0<b<=d
        else:
            assert (c,d)==(n,n) and (a,b)==w
            assert (rec,batch,draws)==((1,0,0) if n==0 else (n,1,1))
    assert seen=={(r,w,t,p) for r in (1,2) for w in WORKLOADS for t in TIERS for p in range(4)}
    samples=records(root/"timing-samples.csv",SAMPLE_HEADER)
    assert len(samples)==2688
    seen={}
    for r in samples:
        run,block,slot,reps,ns=(int(r[k]) for k in ("run","block","slot","reps","elapsed_ns"))
        name,tier,route=(r[k] for k in ("workload","tier","route"))
        assert run in (1,2) and name in WORKLOADS and tier in TIERS and 0<=block<BLOCKS and 0<=slot<4 and reps==WORKLOADS[name][2] and ns>0
        order=("canonical","memo","memo","canonical") if block%2==0 else ("memo","canonical","canonical","memo")
        assert route==order[slot]
        key=(run,name,tier,block,slot)
        assert key not in seen;seen[key]=(route,ns/reps/1000)
    out=[]
    for run in (1,2):
        summary={}
        for name in WORKLOADS:
            for tier in TIERS:
                routes={"canonical":[],"memo":[]};pair=[]
                for block in range(BLOCKS):
                    local={"canonical":[],"memo":[]}
                    for slot in range(4):
                        route,us=seen[(run,name,tier,block,slot)]
                        routes[route].append(us);local[route].append(us)
                    pair.append(statistics.mean(local["canonical"])/statistics.mean(local["memo"]))
                a,b=metric(routes["canonical"]),metric(routes["memo"])
                summary[f"{name}/{tier}"]={"canonical":a,"memo":b,
                    "median_ratio_canonical_over_memo":a["median_us"]/b["median_us"],
                    "median_delta_us":a["median_us"]-b["median_us"],
                    "paired_block_ratio_median":statistics.median(pair),
                    "paired_block_ratio_min":min(pair),"paired_block_ratio_max":max(pair),
                    "paired_blocks_memo_faster":sum(x>1 for x in pair),"n_blocks":BLOCKS}
        out.append({"guard_rows":56,"timing_samples":1344,"summary":summary})
    return out

def same(a,b):
    if isinstance(a,dict):
        assert set(a)==set(b)
        for k in a:same(a[k],b[k])
    elif isinstance(a,float):
        assert math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-9),(a,b)
    else:assert a==b,(a,b)

def verify(root):
    manifest={}
    for line in (root/"SHA256SUMS").read_text().splitlines():
        digest,name=line.split("  ",1)
        assert Path(name).name==name and name not in manifest
        manifest[name]=digest
    assert set(manifest)=={"README.md","control-rows.csv","timing-samples.csv","summary.json","test-only.patch.b64","source-map.json","verify.py"}
    for name,digest in manifest.items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
    source=json.loads((root/"source-map.json").read_text())
    assert source["frozen_tree"]=="ae975554e7b6394892f81ad88edcb13ea3ecc26d"
    assert source["test_only_tree"]=="fd9a3bc73ee1d1460e9cf636e1cc5787e96e2250"
    assert source["extraction"]["private_original_zip_sha256"]=="7722388169d6764b8fe50b82b68484ac798e986efa449251adb9702793073d9b"
    encoded=(root/"test-only.patch.b64").read_bytes()
    patch_info=source["encoded_patch"]
    assert patch_info["file"]=="test-only.patch.b64"
    assert len(encoded)==patch_info["bytes"] and hashlib.sha256(encoded).hexdigest()==patch_info["sha256"]
    lines=encoded.decode("ascii").splitlines()
    assert lines and all(len(line)==76 for line in lines[:-1]) and 1<=len(lines[-1])<=76
    decoded=base64.b64decode("".join(lines),validate=True)
    assert len(decoded)==source["patch"]["bytes"]==patch_info["decoded_bytes"]
    assert hashlib.sha256(decoded).hexdigest()==source["patch"]["sha256"]==patch_info["decoded_sha256"]
    assert source["test_only_scope_audit"]=={"changed_paths_exact":True,"scene_changes_cfg_test_only":True,"prior_test_source_prefix_exact":True,"loader_shader_runtime_manifest_unchanged":True}
    actual=compute(root)
    summary=json.loads((root/"summary.json").read_text())
    assert len(summary["runs"])==2
    for a,b in zip(actual,summary["runs"]):
        same(a,{k:b[k] for k in a})
    for r,b in zip(source["extraction"]["original_runs"],summary["runs"]):
        assert r["sha256"]==b["original_sha256"] and r["bytes"]==b["original_bytes"]
    print("PUBLIC EXTRACT VERIFIED: 112 exact controls, 2688 timed batch averages, two runs; all summaries recomputed")
    print("Derived numeric receipt, not the original raw archive; no GPU, submission, fence or FPS measurement.")
    return actual

if __name__=="__main__":
    verify(Path(__file__).resolve().parent)
