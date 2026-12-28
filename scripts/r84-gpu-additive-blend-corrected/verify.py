#!/usr/bin/env python3
"""Fail-closed independent R84 old and corrected native raw-image evidence."""
import argparse
import hashlib
import json
import re
from fractions import Fraction as F
from pathlib import Path

SIZE = 64
MODES = ("full1", "full4", "tier1")
DENIALS = (
    ("ordinal", "InvalidDraw"), ("duplicate", "DuplicateDraw"), ("budget", "TooManyDraws"),
    ("texture", "UnsupportedDraw"), ("mask", "UnsupportedDraw"), ("nonblend", "UnsupportedDraw"),
    ("optical", "UnsupportedDraw"), ("lit", "UnsupportedDraw"),
    ("authored-custom", "UnsupportedDraw"), ("vertex-color", "UnsupportedDraw"),
    ("posed", "UnsupportedDraw"), ("selected", "UnsupportedDraw"), ("caster", "UnsupportedDraw"),
    ("reflected", "UnsupportedDraw"), ("post", "UnsupportedFrame"), ("invalid-frame", "Frame"),
    ("wrong-format", "InvalidTarget"), ("missing-render-usage", "InvalidTarget"),
)
TIER1_DENIALS = (("tier1", "UnsupportedTier"),)
D = (F(1,4), F(1,8), F(0), F(1,4))
S = (F(1,2), F(1,4), F(1,2), F(1,2))
R = (F(1), F(0), F(0), F(1,2))
G = (F(0), F(1), F(0), F(1,2))
Z = (F(1), F(0), F(1), F(0))
O = (F(0), F(1), F(0), F(1))
TIE_D = (F(1,8), F(1,4), F(0), F(1,4))
SHARED_D = (F(1,4), F(1,8), F(1,4), F(1,4))
SHARED_S = (F(1,2), F(1,4), F(0), F(1,2))

def over(dst, src):
    return tuple(src[i] * src[3] + dst[i] * (1-src[3]) for i in range(3)) + (src[3]+dst[3]*(1-src[3]),)

def additive(dst, src):
    return tuple(dst[i]+src[i]*src[3] for i in range(3)) + (dst[3]+src[3],)

# Independent fractions, not Rust literals or candidate shader arithmetic.
# The ordered sources are the whole visible contribution outside the aligned
# nearer opaque patch. Hidden draw and fully occluded draw do not contribute.
def chart(name, instances, base, sources, binding, patch=False, fully_occluded=False):
    before, after = base, base
    for i, src in enumerate(sources):
        before = over(before,src)
        after = (additive if i in binding else over)(after,src)
    if fully_occluded:
        before = after = O
    before = tuple(min(F(1),v) for v in before)
    after = tuple(min(F(1),v) for v in after)
    return dict(name=name, instances=instances, old=before, new=after,
                gap=3072 if patch and before != after else SIZE*SIZE if before != after else 0,
                patch=patch)

CASES = [
    chart("lone",1,D,[S],{0}),
    chart("late-clamp",3,(F(3,4),F(0),F(0),F(1,4)),[R,R,(F(0),F(0),F(0),F(1,2))],{0,1}),
    chart("equal-add-normal",2,TIE_D,[R,G],{0}),
    chart("equal-normal-add",2,TIE_D,[G,R],{1}),
    chart("shared-middle",3,SHARED_D,[SHARED_S]*3,{1}),
    chart("occluded-center",2,D,[S],{0},patch=True),
    chart("perspective",1,D,[S],{0}),
    chart("zero-alpha",1,D,[Z],{0}),
    chart("hidden-bound",1,D,[S],set()),
    chart("occluded-full",2,D,[S],{0},fully_occluded=True),
    chart("empty",1,D,[S],set()),
    chart("ordinary-shared",3,SHARED_D,[Z,SHARED_S,SHARED_S],{0}),
]
assert len(CASES) == 12 and sum(c["gap"]!=0 for c in CASES)==7

def sha(data):
    return hashlib.sha256(data).hexdigest()

def gap(a,b):
    assert len(a)==len(b)==SIZE*SIZE*4
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))

def sentinel():
    return bytes(i*k%251 for i in range(SIZE*SIZE) for k in (3,7,11,13))

def check_ref(raw, color, patch):
    assert len(raw)==SIZE*SIZE*4
    first=raw[:4]
    assert first[3]==int(color[3]*255+F(1,2)), ("alpha",first,color)
    for i in range(SIZE*SIZE):
        y,x=divmod(i,SIZE)
        wanted=bytes((0,255,0,255)) if patch and 16<=x<48 and 16<=y<48 else first
        assert raw[4*i:4*i+4]==wanted,("pixel",x,y)
    for i,v in enumerate(color[:3]):
        assert first[i]==0 if v==0 else first[i]==255 if v==1 else 0<first[i]<255
        for j in range(i+1,3):
            assert (first[i]>first[j])-(first[i]<first[j])==(v>color[j])-(v<color[j])
    # The literal output transfer is measured by the same-backend authored
    # reference. We do not widen an RGB tolerance or assume a driver code.

def collect(root,phase):
    old=phase=="old"
    assert root.is_dir()
    expected, receipt, events, changes = set(), {}, [], set()
    def get(mode,name,role):
        leaf=f"{mode}-{name}-{role}.rgba"
        assert leaf not in expected
        expected.add(leaf)
        raw=(root/leaf).read_bytes()
        assert len(raw)==SIZE*SIZE*4,leaf
        receipt[leaf]={"bytes":len(raw),"sha256":sha(raw)}
        return raw
    def e(line): events.append(line)
    for mode in MODES:
        forced=mode=="tier1"; tier="WebGl2Downlevel" if forced else "WebGpuFull"; samples=4 if mode=="full4" else 1
        for role in ("actual","reference"):
            e(f"ADAPTER mode={mode} role={role} tier={tier} samples={samples}")
        before_count=len(expected)
        old_lone=None
        for c in CASES:
            name=c["name"]; count=c["instances"]
            ordinary=get(mode,name,"ordinary")
            a=get(mode,name,"reference-old")
            empty=get(mode,name,"empty")
            check_ref(a,c["old"],c["patch"])
            assert ordinary==a==empty,(mode,name,"ordinary/reference/empty")
            if name=="lone": old_lone=ordinary
            if forced:
                e(f"TIER1 mode={mode} case={name} ordinary=true empty=true instances={count} draws={count}")
                continue
            b=get(mode,name,"reference-new")
            actual=get(mode,name,"actual")
            check_ref(b,c["new"],c["patch"])
            assert gap(a,b)==c["gap"],(mode,name,"reference gap")
            assert actual==(a if old else b),(mode,name,"actual/reference")
            missing=c["gap"] if old else 0
            assert gap(actual,b)==missing
            if c["gap"]:
                changes.add(f"{mode}-{name}-actual.rgba")
            e(f"ROW mode={mode} case={name} target={'true' if c['gap'] else 'false'} gap={missing} expected_gap={c['gap']} exact=true empty=true instances={count} draws={count}")
            if name=="shared-middle":
                for stage in ("warm","after-clear"):
                    again=get(mode,name,stage)
                    assert again==actual,(mode,name,stage)
                    changes.add(f"{mode}-{name}-{stage}.rgba")
                    e(f"REPEAT mode={mode} stage={stage} exact=true instances=3 draws=3")
        for name,kind in (TIER1_DENIALS if forced else DENIALS):
            before=get(mode,name,"deny-before")
            after=get(mode,name,"deny-after")
            assert before==after==sentinel(),(mode,name,"sentinel")
            observed="not-called" if old else kind
            e(f"DENIAL mode={mode} case={name} expected={kind} observed={observed} unchanged=true")
        ordinary_after=get(mode,"ordinary","after")
        assert ordinary_after==old_lone,(mode,"after denials")
        targets=0 if forced else 7
        unresolved=targets if old else 0
        healthy=12 if forced else 5
        denials=1 if forced else 18
        raw=39 if forced else 99
        assert len(expected)-before_count==raw
        e(f"MODE mode={mode} targets={targets} unresolved={unresolved} healthy={healthy} denials={denials} raw={raw}")
    assert len(expected)==237 and len(changes)==18
    assert all(p.is_file() and not p.is_symlink() for p in root.iterdir())
    assert {p.name for p in root.iterdir()}==expected
    e(f"DONE phase={'legacy' if old else 'desired'} targets=14 unresolved={14 if old else 0} healthy=22 denials=37 raw=237")
    return receipt,events,changes

def check_runtime(path,phase,exit_code,events):
    t=path.read_text()
    # Cargo output can prefix the first marker with its test name. Every
    # marker nevertheless must match the complete ordered expected event.
    seen=re.findall(r"R84_GPU_ADDITIVE_([^\r\n]+)",t)
    assert len(seen)==len(events),(len(seen),len(events))
    adapters=[]
    for observed,expected in zip(seen,events):
        if expected.startswith("ADAPTER "):
            assert observed.startswith(expected+" AdapterInfo { "),observed
            actual=observed[len(expected)+1:]
            assert 'name: "llvmpipe (' in actual and 'device_type: Cpu' in actual and 'backend: Vulkan' in actual and 'driver: "llvmpipe"' in actual
            adapters.append(actual)
        else:
            assert observed==expected,(observed,expected)
    assert len(adapters)==6 and len(set(adapters))==1
    assert 'running 1 test' in t
    if phase=="old":
        assert exit_code==101
        assert t.count("R84 explicit native straight-alpha additive mesh capability")==1
        assert "left: 14" in t and "right: 0" in t
        assert re.search(r"test result: FAILED\. 0 passed; 1 failed;",t)
        assert len(re.findall(r"panicked at ",t))==1
    else:
        assert exit_code==0
        assert "panicked at " not in t
        assert re.search(r"test result: ok\. 1 passed; 0 failed;",t)
    return adapters[0]

def check_compile(path,exit_code):
    t=path.read_text()
    assert exit_code==101
    assert sorted(re.findall(r"^error\[(E\d+)\]:",t,re.M))==["E0432","E0599"]
    assert "unresolved import" in t and "GpuAdditiveBlendError" in t
    assert "no method named `render_with_additive_blended_draws`" in t
    assert re.search(r"could not compile .+\(test \"r84_gpu_additive_blend_desired\"\) due to 2 previous errors",t)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("old","corrected"),required=True)
    p.add_argument("--raw",type=Path,required=True); p.add_argument("--runtime",type=Path,required=True)
    p.add_argument("--exit",type=int,required=True); p.add_argument("--compile",type=Path)
    p.add_argument("--compile-exit",type=int); p.add_argument("--prior-raw",type=Path); p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    raw, events, changes=collect(a.raw,a.mode)
    adapter=check_runtime(a.runtime,a.mode,a.exit,events)
    prior=None
    if a.mode=="old":
        assert a.compile is not None and a.prior_raw is None
        check_compile(a.compile,a.compile_exit)
    else:
        assert a.prior_raw is not None and a.compile is None and a.compile_exit is None
        prior,_,old_changes=collect(a.prior_raw,"old")
        assert old_changes==changes
        observed={p for p in raw if raw[p]!=prior[p]}
        assert observed==changes,(sorted(observed-changes),sorted(changes-observed))
        # Direct full raw join: hashes alone are not used as a tolerance.
        for leaf in raw:
            before=(a.prior_raw/leaf).read_bytes()
            after=(a.raw/leaf).read_bytes()
            assert (before != after)==(leaf in changes),leaf
            if leaf in changes:
                prefix=leaf.removesuffix(".rgba")
                if prefix.endswith("-warm"): prefix=prefix.removesuffix("-warm")
                elif prefix.endswith("-after-clear"): prefix=prefix.removesuffix("-after-clear")
                else: prefix=prefix.removesuffix("-actual")
                assert after==(a.prior_raw/(prefix+"-reference-new.rgba")).read_bytes()
                assert before==(a.prior_raw/(prefix+"-reference-old.rgba")).read_bytes()
    assert not a.out.exists()
    result={"mode":a.mode,"raw":raw,"adapter":adapter,"runtimeSha256":sha(a.runtime.read_bytes()),
            "compileSha256":sha(a.compile.read_bytes()) if a.compile else None,
            "targets":14,"healthy":22,"atomic":37,"unresolved":14 if a.mode=="old" else 0,
            "expectedChanged":sorted(changes),"retained":219,"priorCompared":prior is not None,
            "typedAttempted":a.mode=="corrected","events":events}
    a.out.write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
    print(f"R84_GPU_ADDITIVE_GUARD_PASS phase={a.mode} raw=237 primary=14 repeated=4 retained=219 healthy=22 denials=37")
if __name__=="__main__":
    main()
