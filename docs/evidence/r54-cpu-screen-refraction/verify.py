#!/usr/bin/env python3
"""Replay complete extracted actual R54 image/depth/control evidence."""
import ast
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RED, BLUE, GREEN = [255,0,0,255], [0,0,255,255], [0,255,0,255]
GLASS = (
    ("ortho_bend",49,RED), ("ortho_reverse",79,BLUE), ("ortho_swap",49,BLUE),
    ("ortho_ior_one",64,BLUE), ("ortho_thin",64,BLUE), ("ortho_exit_blocked",64,BLUE),
    ("ortho_offscreen",64,BLUE), ("ortho_center_blocked",64,GREEN),
    ("perspective_bend",59,RED), ("perspective_reverse",69,BLUE),
    ("perspective_ior_one",64,BLUE), ("perspective_thin",64,BLUE),
)
FALLBACK = (
    ("no_target","NoOpticalDraw"), ("nan_length","InvalidSettings"),
    ("negative_length","InvalidSettings"), ("infinite_length","InvalidSettings"),
    ("combined_only","Camera"), ("jitter","Camera"), ("default_reinhard","Post"),
    ("selected_outline","Post"), ("fxaa","Post"), ("authored_blend","Material"),
    ("explicit_mask_zero","Material"), ("rough","Material"), ("metal","Material"),
    ("double_sided","Material"), ("legacy_ior","Material"), ("two_glass","Scene"),
    ("mixed_blend","Scene"), ("unsorted","Scene"), ("transparent_clear","Post"),
)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def value(line,key):
    m=re.search(r"\b"+re.escape(key)+r"=(\[[^\]]+\]|[^ ]+)",line)
    assert m,(line,key)
    return m.group(1)

def color(line,key):
    return ast.literal_eval(value(line,key))

def groups(rows,kind):
    return [line for line in rows if line.startswith("R54_"+kind+" ")]

def run():
    expected={"README.md","markers.json","source-map.json","baseline-test-only.patch.gz.b64","verify.py"}
    seen=set()
    for line in (HERE/"SHA256SUMS").read_text().splitlines():
        digest,name=line.split("  ",1)
        assert name in expected and name not in seen and sha((HERE/name).read_bytes())==digest
        seen.add(name)
    assert seen==expected
    meta=json.loads((HERE/"source-map.json").read_text())
    for p,row in meta["tested_renderer_source"].items():
        b=(ROOT/p).read_bytes()
        assert len(b)==row["bytes"] and sha(b)==row["sha256"],p
        assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\x00"+b).hexdigest()==row["blob"]
    patch=gzip.decompress(base64.b64decode((HERE/"baseline-test-only.patch.gz.b64").read_bytes()))
    assert sha(patch)==meta["original_private_files"]["test-only.patch"]["sha256"]
    assert len(patch)==meta["original_private_files"]["test-only.patch"]["bytes"]
    records=json.loads((HERE/"markers.json").read_text())
    baseline=records["baseline"]
    fixed=records["corrected_debug"]
    release=records["corrected_release"]
    assert baseline["exit"]==101 and baseline["terminal_pairs"]==[[11,0],[2,0],[2,0]]
    assert "FAILED. 1 passed; 3 failed" in baseline["test_result"]
    assert fixed["exit"]==release["exit"]==0
    assert all("ok. 6 passed; 0 failed" in r["test_result"] for r in (fixed,release))
    assert fixed["markers"]==release["markers"]
    old,new=baseline["markers"],fixed["markers"]
    assert len(old)==35 and len(new)==41
    oldglass,newglass=groups(old,"GLASS"),groups(new,"GLASS")
    assert len(oldglass)==len(newglass)==len(GLASS)
    for a,b,(name,x,want) in zip(oldglass,newglass,GLASS):
        for row in (a,b):
            assert value(row,"name")==name and int(value(row,"source_x"))==x
            assert color(row,"source")==color(row,"wanted")==want
            assert value(row,"depth_exact")==value(row,"worker_exact")=="true"
        assert color(a,"actual")==color(a,"old")==color(b,"old")
        assert color(b,"actual")==want
        assert (color(a,"actual")==want)==(name=="ortho_center_blocked")
        assert value(a,"depth")==value(b,"depth")
        assert value(a,"active")=="false" and value(b,"active")=="true"
    assert len(groups(old,"REFLECT"))==len(groups(new,"REFLECT"))==2
    for a,b,env,legacy,want in zip(groups(old,"REFLECT"),groups(new,"REFLECT"),("false","true"),([54,54,54,255],[7,7,8,255]),([137,137,137,255],[30,32,34,255])):
        assert value(a,"environment")==value(b,"environment")==env
        assert color(a,"legacy")==color(b,"legacy")==color(a,"actual")==legacy
        assert color(a,"expected")==color(b,"expected")==color(b,"actual")==want
        assert value(a,"diff")=="5229" and value(b,"diff")=="0"
        assert value(a,"exact_workers")==value(b,"exact_workers")=="true"
    assert len(groups(old,"ENERGY"))==len(groups(new,"ENERGY"))==2
    for a,b,name,legacy,want in zip(groups(old,"ENERGY"),groups(new,"ENERGY"),("partial_tint","ibl_through"),([76,106,187,255],[63,65,244,255]),([152,99,71,255],RED)):
        assert value(a,"name")==value(b,"name")==name
        assert color(a,"old")==color(b,"old")==color(a,"actual")==legacy
        assert color(a,"desired")==color(b,"desired")==color(b,"actual")==want
        assert value(a,"depth_exact")==value(b,"depth_exact")==value(a,"worker_exact")==value(b,"worker_exact")=="true"
    fallback_old,fallback_new=groups(old,"FALLBACK"),groups(new,"FALLBACK")
    assert len(fallback_old)==len(fallback_new)==len(FALLBACK)
    for a,b,(name,reason) in zip(fallback_old,fallback_new,FALLBACK):
        assert value(a,"name")==value(b,"name")==name and value(a,"reason")==value(b,"reason")==reason
        assert value(a,"rgba")==value(b,"rgba") and value(a,"depth")==value(b,"depth")
        assert a.replace("active=false","active=true")==b
    f=groups(new,"FRESNEL")
    assert len(f)==1 and color(f[0],"old")==[0,0,237,255] and color(f[0],"actual")==color(f[0],"expected")==[0,0,250,255]
    reuse=groups(new,"REUSE")
    assert [value(l,"name") for l in reuse]==["red","blue","red_again","extreme_ray","ordinary_after_opted"]
    for r,g,want in zip(reuse[:4],(newglass[0],newglass[2],newglass[0],newglass[3]),(RED,BLUE,RED,BLUE)):
        assert color(r,"center")==want and value(r,"rgba")==value(g,"rgba") and value(r,"depth")==value(g,"depth") and value(r,"exact")=="true"
    assert value(reuse[4],"exact")=="true"
    assert meta["full_debug"]==meta["full_release"]==[258,0,7]
    assert meta["clippy_exit"]==meta["fmt_exit"]==meta["facade_no_default_check_exit"]==0
    print("PASS: 35 original guarded-red and 41/41 byte-identical corrected debug/release markers; 15 intended red comparisons -> 0; 19 legacy fallback digests exact; extra Fresnel/reuse; exact measured source and baseline fixture")

if __name__=="__main__":
    run()
