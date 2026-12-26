#!/usr/bin/env python3
"""Strict R64 native CPU world cutaway test-first and corrected raw guard."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

# name, cut, surface, perspective
CASES=[
 ("positive-x","right","red",False),("negative-x","left","red",False),
 ("tilted","diagonal","red",False),("translated-world","shifted","red",False),
 ("perspective","right","red",True),("texture-chart","right","texture",False),
 ("mask","right","mask",False),("blend","right","blend",False),
 ("selected","right","selected",False),("foreground","right","foreground",False),
 ("all-outside","outside","red",False),("positive-scale","right","red",False),
 ("positive-y","top","red",False),("all-inside","inside","red",False),
 ("empty-bindings","empty","red",False),
]
INVALID={
 "out-of-range":("InvalidDraw",99),"duplicate":("DuplicateDraw",2),
 **{n:("InvalidPlane",2) for n in ("zero-normal","nan-normal","infinite-normal","nan-constant","infinite-constant")},
 **{n:("UnsupportedTopology",2) for n in ("line-list","point-list")},
}
assert len(CASES)==15 and len(INVALID)==9
H=lambda b:hashlib.sha256(b).hexdigest()
RED=(255,0,0,255);BLUE=(0,0,255,255);GREEN=(0,255,0,255);BLACK=(0,0,0,255);MAGENTA=(255,0,255,255)
def ideal(case,clip):
    name,cut,surface,perspective=case
    rgba=bytearray();depth=bytearray()
    for y in range(64):
        for x in range(64):
            left=24 if cut=="shifted" else 16
            inside=left<=x<left+32 and 16<=y<48
            col,d=(BLUE,.75) if inside and not perspective else (BLACK,1.)
            if 4<=x<12 and 4<=y<12:col,d=MAGENTA,.75 if perspective else .25
            elif surface=="foreground" and 28<=x<36 and 20<=y<44:col,d=GREEN,.25
            else:
                # Exact pixel-center inequalities independent of the authored polygon.
                keep=not clip or {"right":x>=32,"left":x<32,"diagonal":x>y,"shifted":x>=40,
                    "top":y<32,"inside":True,"empty":True,"outside":False}[cut]
                if inside and keep and not(surface=="mask" and y>=32):
                    if surface=="texture":
                        col={(False,False):RED,(True,False):GREEN,(False,True):(0,255,255,255),(True,True):(255,255,0,255)}[x>=32,y>=32]
                    elif surface=="blend":col=(188,0,188,255)
                    else:col=RED
                    d=.75 if perspective or surface=="blend" else .5
            rgba.extend(col);depth.extend(struct.pack("<f",d))
    return bytes(rgba),bytes(depth)
def diff(a,b):
    assert len(a)==len(b)==16384
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))
def fields(s):
    pairs=[t.split("=",1) for t in s.split()]
    out=dict(pairs);assert len(out)==len(pairs);return out
def runtime(a):
    assert a.exit.read_bytes()==b"0\n"
    log=a.log.read_text()
    assert re.findall(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",log)==[("ok","1","0","0","0","0")]
    selector="r64_legacy_world_cutaway_gap" if a.phase=="legacy" else "r64_desired_world_cutaway_profile"
    assert re.findall(r"(?m)^test (r64_[a-z0-9_]+) \.\.\.",log)==[selector]
    rows={}
    for s in re.findall(r"R64_WORLD_CLIP_ROW ([^\r\n]+)",log):
        r=fields(s);assert r["case"] not in rows;rows[r["case"]]=r
    assert set(rows)=={c[0] for c in CASES}
    seen={};diffs={}
    def raw(name,ext):
        p=a.raw/f"{name}.{ext}";assert p.is_file() and not p.is_symlink() and p.name not in seen
        b=p.read_bytes();assert len(b)==16384;seen[p.name]=H(b);return b
    for case in CASES:
        n,_,surface,_=case
        old_ideal=ideal(case,False);new_ideal=ideal(case,True)
        arms={label:(raw(n+"-"+label,"rgba"),raw(n+"-"+label,"depth-f32le"))for label in ("old","target","worker","reference")}
        old,ref=arms["old"],arms["reference"]
        assert old[1]==old_ideal[1] and ref[1]==new_ideal[1]
        expected=old if a.phase=="legacy" else ref
        assert arms["target"]==arms["worker"]==expected
        if surface!="selected":
            assert old==old_ideal and ref==new_ideal,n
        else:
            for y in range(64):
                for x in range(64):
                    i=(y*64+x)*4
                    distant=not(12<=x<52 and 12<=y<52)
                    plateau=20<=y<44 and (20<=x<28 or 36<=x<44)
                    if distant or plateau:
                        assert old[0][i:i+4]==old_ideal[0][i:i+4]
                        assert ref[0][i:i+4]==new_ideal[0][i:i+4]
        od,dd=diff(old[0],ref[0]),diff(old[1],ref[1])
        tc,td=diff(arms["target"][0],ref[0]),diff(arms["target"][1],ref[1])
        exp={"tilted":528,"mask":256,"foreground":416,"all-outside":1024,"all-inside":0,"empty-bindings":0}.get(n,512)
        assert diff(old_ideal[0],new_ideal[0])==exp
        assert dd==(0 if surface=="blend" else exp)
        if surface=="selected":assert 400<=od<=800
        else:assert od==exp
        assert (tc,td)==((od,dd) if a.phase=="legacy" else (0,0))
        assert rows[n]=={"phase":a.phase,"case":n,"old_color":str(od),"old_depth":str(dd),"target_color":str(tc),"target_depth":str(td),"worker":"exact","picker":"unchanged"},rows[n]
        diffs[n]={"old_color":od,"old_depth":dd}
    assert sum(row["old_color"]>0 for row in diffs.values())==13
    assert re.findall(r"R64_WORLD_CLIP_TERMINAL ([^\r\n]+)",log)==[f"phase={a.phase} rows=15 targets=13 controls=2 gaps={13 if a.phase=='legacy' else 0}"]
    invalid={}
    for s in re.findall(r"R64_WORLD_CLIP_INVALID ([^\r\n]+)",log):
        r=fields(s);assert r["case"] not in invalid;invalid[r["case"]]=r
    term=re.findall(r"R64_WORLD_CLIP_INVALID_TERMINAL ([^\r\n]+)",log)
    if a.phase=="legacy":assert not invalid and not term
    else:
        assert set(invalid)==set(INVALID) and term==["rows=9 atomic=exact"]
        for name,(reason,draw) in INVALID.items():
            assert invalid[name]=={"case":name,"reason":reason,"draw":str(draw),"atomic":"exact"}
            assert raw("invalid-"+name,"rgba")==bytes((11,22,33,44))*4096
            assert raw("invalid-"+name,"depth-f32le")==struct.pack("<f",.375)*4096
    markers=16 if a.phase=="legacy" else 26
    count=120 if a.phase=="legacy" else 138
    assert len(re.findall(r"R64_WORLD_CLIP_",log))==markers
    assert len(seen)==count and {p.name for p in a.raw.iterdir()}==set(seen)
    return {"classification":"legacy_world_cutaway_capability_gap" if a.phase=="legacy" else "explicit_cpu_world_cutaway_applied","phase":a.phase,"exit":0,"targets":13,"controls":2,"gaps":13 if a.phase=="legacy" else 0,"rows":15,"invalid_rows":0 if a.phase=="legacy" else 9,"raw_count":count,"marker_count":markers,"actual_log_sha256":H(a.log.read_bytes()),"raw_sha256":seen,"old_differences":diffs,"scope":"Independent dyadic CPU pixel center/depth, authored clipped references and selection outline; original picker unchanged; no cap, shadow, GPU, Web or Three.js image parity."}
def missing(a):
    assert a.exit.read_bytes()==b"101\n"
    lines=a.fixture.read_text().splitlines()
    method=[i for i,s in enumerate(lines,1)if ".render_with_world_clipping(" in s]
    assert len(method)==1
    log=a.log.read_text()
    errors=re.findall(r"(?m)^error\[(E\d+)\]: ([^\r\n]+)\r?\n\s*-->\s*([^\r\n]+)",log)
    assert len(errors)==2 and [r[0]for r in errors]==["E0432","E0599"],errors
    assert errors[0][1].startswith("unresolved imports ")
    assert set(re.findall(r"`tria_render::(\w+)`",errors[0][1]))=={"CpuDrawClipPlane","CpuWorldClipError"}
    assert re.search(r"r64_cpu_world_clip_desired\.rs:\d+:\d+$",errors[0][2])
    assert "no method named `render_with_world_clipping` found" in errors[1][1]
    loc=re.search(r"r64_cpu_world_clip_desired\.rs:(\d+):\d+$",errors[1][2]);assert loc and int(loc[1])==method[0]
    assert len(re.findall(r"(?m)^error:",log))==1
    assert 'could not compile `tria-render` (test "r64_cpu_world_clip_desired") due to 2 previous errors' in log
    assert "R64_WORLD_CLIP_" not in log and "test result:" not in log
    return {"classification":"missing_native_cpu_world_cutaway_api","exit":101,"diagnostics":errors,"fixture_sha256":H(a.fixture.read_bytes()),"actual_log_sha256":H(a.log.read_bytes()),"runtime_executed":False}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=("legacy","desired","compile"),required=True);p.add_argument("--log",type=Path,required=True);p.add_argument("--exit",type=Path,required=True);p.add_argument("--raw",type=Path);p.add_argument("--fixture",type=Path);p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args();r=missing(a) if a.phase=="compile" else runtime(a);r["schema"]="tria-r64-native-cpu-world-cutaway-independent-v1"
    a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n");print(json.dumps({k:v for k,v in r.items() if k!="raw_sha256"},sort_keys=True))
if __name__=="__main__":main()
