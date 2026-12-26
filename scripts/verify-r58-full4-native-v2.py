#!/usr/bin/env python3
"""Strict native R58 Full4 panorama receipt verifier; no renderer invocation."""
import argparse
import hashlib
import json
import pathlib
import re
import sys


SIZE = (129, 97)
CENTER = (64, 48)
LABELS = ("old4", "reference4", "target4", "old1", "reference1", "target1")
RED = (255, 0, 0, 255)
GREEN = (0, 255, 0, 255)
BLUE = (0, 0, 255, 255)
BLACK = (0, 0, 0, 255)
ROW = re.compile(
    r"^R58_GPU_ROW name=(\S+) kind=(\S+) size=(\[[^]]+\]) probe=(\[[^]]+\]) whole=(true|false) edges=(true|false) glass=(true|false) applied=(true|false) bytes=(\d+) old4=(\[[^]]+\]) actual4=(\[[^]]+\]) expected4=(\[[^]]+\]) expected1=(\[[^]]+\]) actual1=(\[[^]]+\]) ideal=(\[[^]]+\]) diff4=(\d+) diff1=(\d+) old_exact=(true|false) mixed4=(\d+) mixed1=(\d+) stats_exact=true correct=(true|false)$"
)


def srgb(rgb):
    def channel(x):
        x = max(0, min(1, x))
        y = 12.92*x if x <= .0031308 else 1.055*x**(1/2.4)-.055
        return int(255*y + .5)
    return tuple(channel(x) for x in rgb) + (255,)


def expected_rows():
    out = {}
    def entry(name, kind, ideal, whole, bytes_, edges=False, glass=False,
              probe=(0, 0), size=SIZE, center=None):
        assert name not in out
        out[name] = dict(kind=kind, ideal=ideal, whole=whole, bytes=bytes_,
                         edges=edges, glass=glass, probe=probe, size=size,
                         center=center)
    for name, rgb in {
        "plus-x": (1,0,0), "plus-z": (0,1,0), "minus-x": (1,1,0),
        "minus-z": (0,0,1), "zenith": (1,0,1), "ground": (0,1,1),
        "seam-negative": (1,0,0), "seam-positive": (1,0,0),
        "translated": (0,0,1), "hdr-before-scale": (.5,0,0),
        "independent-ibl": (0,0,1),
    }.items():
        entry(name, "direction", srgb(rgb), name=="hdr-before-scale",
              64 if name=="hdr-before-scale" else 384, probe=CENTER)
    table = {
        "linear": [(255,188,99), (255,255,137), (255,255,188)],
        "reinhard": [(188,156,94), (213,188,124), (231,213,156)],
        "aces": [(232,206,115), (245,232,165), (252,245,206)],
        "cineon": [(216,188,109), (233,216,150), (244,233,188)],
        "neutral": [(240,174,84), (250,193,128), (253,209,166)],
    }
    for mode, rgb in table.items():
        for suffix, ideal in zip(("half","unit","double"), rgb):
            rgba = ideal+(255,)
            entry(f"tone-{mode}-{suffix}", "tone", rgba, True, 32, center=rgba)
    agx = (254,191,152,255)
    entry("tone-agx-unit","tone",agx,True,32,center=agx)
    for mode, sky, cases in [
        ("reinhard",(213,188,124,255), [GREEN,(213,188,124,255),(156,225,89,255)]),
        ("aces",(252,245,206,255), [(0,245,0,255),(252,245,206,255),(245,245,165,255)]),
    ]:
        for suffix, center in zip(("opaque","mask","blend"),cases):
            entry(f"tone-{mode}-{suffix}","tone",sky,True,32,center=center)
    for name, center, edges in [
        ("edge-opaque",GREEN,True),
        ("edge-mask-pass",GREEN,True),
        ("edge-mask-discard",RED,False),
        ("edge-blend",srgb((.5,.5,0)),False),
    ]:
        entry(name,"foreground",RED,True,32,edges=edges,center=center)
    for name in ("depth-ordinary","depth-reversed"):
        entry(name,"depth",RED,True,32,center=GREEN)
    entry("glass-independent-fallback","glass",RED,True,32,
          glass=True,size=(129,129))
    assert len(out)==40
    return out


def require(v, err):
    if not v:
        raise ValueError(err)


def pixel(raw,size,p):
    w,h=size
    x,y=p
    require(0<=x<w and 0<=y<h, "pixel bounds")
    i=(y*w+x)*4
    return tuple(raw[i:i+4])


def differing_pixels(a,b):
    require(len(a)==len(b) and len(a)%4==0,"RGBA shape mismatch")
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))


def transfer(actual,ideal):
    require(all((a==i if i in (0,255) else abs(a-i)<=1)
                for a,i in zip(actual,ideal)),
            f"independent ideal transfer {actual} != {ideal}")


def edge_count(raw):
    colors=[srgb((1-f,f,0)) for f in (.25,.5,.75)]
    n=0
    for i in range(0,len(raw),4):
        p=tuple(raw[i:i+4])
        if p in (RED,GREEN):
            continue
        require(any(abs(p[0]-q[0])<=1 and abs(p[1]-q[1])<=1
                    and p[2]==0 and p[3]==255 for q in colors),
                f"not 1/4, 2/4, 3/4 resolved linear coverage {p}")
        n+=1
    return n


def verify(log, raw_dir, exit_code, expectation):
    expected=expected_rows()
    raw_dir=pathlib.Path(raw_dir)
    log=pathlib.Path(log).read_text(encoding="utf-8", errors="strict")
    # libtest writes the first nocapture marker after its selected-test prefix.
    adapters=[]
    for s in log.splitlines():
        if "R56_ADAPTER " in s:
            prefix, marker=s.split("R56_ADAPTER ",1)
            require(prefix in ("","test r58_gpu_full4_independent_hdr_background ... "),
                    "unexpected adapter marker prefix")
            adapters.append("R56_ADAPTER "+marker)
    require(len(adapters)==2,"exact two native adapter markers")
    for n in (1,4):
        match=[s for s in adapters if f"tier=WebGpuFull samples={n} " in s]
        require(len(match)==1 and "device_type: Cpu" in match[0]
                and "backend: Vulkan" in match[0] and "llvmpipe" in match[0].lower(),
                f"real software Vulkan Full{n}")
    names={f"{n}-{label}.rgba" for n in expected for label in LABELS}
    require({p.name for p in raw_dir.iterdir()}==names,"exact 240 raw inventory")
    seen={}
    allraw={}
    for line in log.splitlines():
        if not line.startswith("R58_GPU_ROW"):
            continue
        m=ROW.fullmatch(line)
        require(m is not None,"malformed actual row")
        (name,kind,size,probe,whole,edges,glass,applied,bytes_,old4,actual4,
         expected4,expected1,actual1,ideal,diff4,diff1,old_exact,mixed4,mixed1,correct)=m.groups()
        require(name in expected and name not in seen,f"unexpected/duplicate row {name}")
        e=expected[name]
        def boolean(s): return s=="true"
        def array(s): return tuple(json.loads(s))
        size,probe,ideal,old4,actual4,expected4,expected1,actual1=map(
            array,(size,probe,ideal,old4,actual4,expected4,expected1,actual1))
        whole,edges,glass,applied,old_exact,correct=map(
            boolean,(whole,edges,glass,applied,old_exact,correct))
        bytes_,diff4,diff1,mixed4,mixed1=map(int,(bytes_,diff4,diff1,mixed4,mixed1))
        require((kind,size,probe,whole,edges,glass,bytes_,ideal)==
                tuple(e[k] for k in ("kind","size","probe","whole","edges","glass","bytes","ideal")),
                f"row contract {name}")
        arrays={label:(raw_dir/f"{name}-{label}.rgba").read_bytes() for label in LABELS}
        for label,data in arrays.items():
            require(len(data)==size[0]*size[1]*4,f"raw length {name}/{label}")
            require(all(a==255 for a in data[3::4]),f"opaque image alpha {name}/{label}")
        require(old4==pixel(arrays["old4"],size,probe)
                and actual4==pixel(arrays["target4"],size,probe)
                and expected4==pixel(arrays["reference4"],size,probe)
                and expected1==pixel(arrays["reference1"],size,probe)
                and actual1==pixel(arrays["target1"],size,probe),
                f"logged/raw pixel {name}")
        require(diff4==differing_pixels(arrays["target4"],arrays["reference4"])
                and diff1==differing_pixels(arrays["target1"],arrays["reference1"]),
                f"logged/raw diff {name}")
        require(old_exact==(arrays["target4"]==arrays["old4"]),f"raw old equality {name}")
        transfer(expected4,ideal)
        transfer(expected1,ideal)
        require(old4!=expected4 and pixel(arrays["old1"],size,probe)!=expected1,
                f"healthy independent reference separation {name}")
        require(actual1==expected1 and (not whole or diff1==0),
                f"healthy Full1 reference {name}")
        if kind=="direction":
            for old,reference,expected_pixel in [
                ("old4","reference4",expected4),("old1","reference1",expected1)
            ]:
                require(arrays[old]==bytes(BLACK)*(size[0]*size[1]),f"black direction baseline {name}/{old}")
                require(arrays[reference]==bytes(expected_pixel)*(size[0]*size[1]),f"uniform direction reference {name}/{reference}")
        if e["center"] is not None:
            for label in ("reference4","reference1"):
                transfer(pixel(arrays[label],size,CENTER),e["center"])
        if kind=="depth":
            for label in ("reference4","reference1"):
                require(pixel(arrays[label],size,(78,39))==BLUE,f"far depth control {name}")
        if edges:
            require(mixed4==edge_count(arrays["reference4"])>0
                    and mixed1==edge_count(arrays["reference1"])==0
                    and arrays["reference4"]!=arrays["reference1"],
                    f"actual 4x mixed coverage {name}")
        else:
            require((mixed4,mixed1)==(0,0),f"spurious edge markers {name}")
        classified=applied and actual4==expected4 and (not whole or diff4==0)
        require(correct==classified,f"incorrect terminal row status {name}")
        if expectation=="red":
            require(not applied and old_exact and not correct and diff4>0
                    and actual4==old4 and actual4!=expected4,f"not exact guarded red {name}")
        else:
            require(applied and correct and not old_exact,f"not desired green {name}")
        allraw[name]=arrays
        seen[name]=dict(kind=kind,probe=probe,size=size,whole=whole,edges=edges,
                        glass=glass,bytes=bytes_,ideal=ideal,old4=old4,actual4=actual4,
                        expected4=expected4,actual1=actual1,expected1=expected1,
                        diff4=diff4,diff1=diff1,mixed4=mixed4,mixed1=mixed1,
                        old_exact=old_exact,applied=applied,correct=correct,
                        raw_sha256={k:hashlib.sha256(v).hexdigest() for k,v in arrays.items()})
    require(set(seen)==set(expected),"incomplete 40-row inventory")
    for label in LABELS:
        require(allraw["depth-ordinary"][label]==allraw["depth-reversed"][label],
                f"depth draw-order equality {label}")
    terminals=[s for s in log.splitlines() if s.startswith("R58_GPU_TERMINAL")]
    expected_failed=40 if expectation=="red" else 0
    require(terminals==[f"R58_GPU_TERMINAL rows=40 failed={expected_failed} controls_complete=true"],
            "terminal rows/failed guard")
    if expectation=="red":
        require(exit_code==101 and "R58 Full4 HDR panorama visual witnesses" in log
                and re.search(r"(?m)^\s*left: 40$",log)
                and re.search(r"(?m)^\s*right: 0$",log)
                and "test result: FAILED. 0 passed; 1 failed;" in log,
                "intended assertion RC101 rather than setup/guard failure")
    else:
        require(exit_code==0 and "test result: ok. 1 passed; 0 failed;" in log,
                "actual selected test status")
    return dict(classification="confirmed_guarded_red" if expectation=="red" else "confirmed_green",
                native_adapters=adapters,selected_test_exit=exit_code,rows=len(seen),
                raw_files=len(names),healthy_full1=len(seen),mixed_edge_rows=2,
                controls_complete=True,scope="same-backend software Vulkan; no physical GPU or cross-run RGBA claim",
                row_receipts=seen)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--log",required=True,type=pathlib.Path)
    p.add_argument("--raw",required=True,type=pathlib.Path)
    p.add_argument("--exit-code",required=True,type=int)
    p.add_argument("--expect",required=True,choices=("red","green"))
    p.add_argument("--out",type=pathlib.Path)
    a=p.parse_args()
    try:
        r=verify(a.log,a.raw,a.exit_code,a.expect)
    except (ValueError,OSError,KeyError,TypeError) as e:
        print(f"INCONCLUSIVE: {e}",file=sys.stderr)
        return 1
    output=json.dumps(r,indent=2,sort_keys=True)+"\n"
    if a.out is not None:
        a.out.write_text(output,encoding="utf-8")
    print(r["classification"],r["rows"],r["raw_files"],r["healthy_full1"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
