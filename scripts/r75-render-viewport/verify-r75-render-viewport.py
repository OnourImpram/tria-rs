#!/usr/bin/env python3
"""Strict R75 old API absence and independent full native viewport attachment oracle."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

ATLAS = (24, 18)
SENTINEL = (bytes((19, 37, 73, 101)), 0x7fc01234)
LEGACY = "r75_legacy_full_viewport_charts_and_replace"
DESIRED = "r75_desired_render_viewport_and_atomic_rejections"
PANELS = (
    ("a", (2, 3), (8, 6), "A"),
    ("b", (16, 1), (6, 8), "B"),
    ("overlap", (5, 4), (8, 6), "C"),
    ("edge", (18, 12), (6, 6), "C"),
    ("odd-clear", (11, 13), (3, 1), "Clear"),
    ("one-pixel", (0, 0), (1, 1), "Clear"),
    ("full", (0, 0), ATLAS, "A"),
)
DENIALS = (
    ("width-zero", "invalid_size"), ("height-zero", "invalid_size"),
    ("start-right", "invalid_size"), ("start-bottom", "invalid_size"),
    ("right-over", "invalid_size"), ("bottom-over", "invalid_size"),
    ("x-overflow", "invalid_size"), ("y-overflow", "invalid_size"),
    ("extent-max", "invalid_size"), ("origin-max", "invalid_size"),
    ("bad-clear", "invalid_lighting"), ("bad-camera", "invalid_camera"),
    ("bad-material", "invalid_material"),
)
NEAR, FAR, CLEAR = 0x3e800000, 0x3f400000, 0x3f800000


def need(value, message):
    if not value:
        raise AssertionError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def row(data):
    return {"bytes": len(data), "sha256": sha(data)}


def unique(pairs):
    result = dict(pairs)
    need(len(result) == len(pairs), "duplicate JSON key")
    return result


def literal(chart, size, x, y):
    # Pixel-center tests in rational NDC: numerator x_n=2*x+1-w,
    # y_n=h-2*y-1; test geometric extents independent of Rust divisions.
    w, h = size
    xn, yn = 2*x+1-w, h-2*y-1
    if chart == "A":
        if -w < 2*xn < w and yn > 0:
            return bytes((0,255,0,255)), NEAR
        if xn < 0:
            return bytes((255,0,0,255)), FAR
        return bytes((0,0,255,64)), CLEAR
    if chart == "B":
        if xn > 0 and 2*yn < h:
            return bytes((0,255,255,255)), NEAR
        if yn < 0:
            return bytes((255,255,0,255)), FAR
        return bytes((255,0,255,128)), CLEAR
    if chart == "C":
        if yn > 0:
            return bytes((255,255,255,255)), FAR
        if xn > 0:
            return bytes((255,0,0,255)), NEAR
        return bytes((0,255,0,0)), CLEAR
    need(chart == "Clear", "unknown chart")
    return bytes((137,0,99,191)), CLEAR


def last_panel(history, x, y):
    # Choose the latest containing authored rectangle for every global pixel.
    # No product viewport or sequential attachment-copy algorithm.
    for _, (l,t), (w,h), chart in reversed(history):
        if l <= x < l+w and t <= y < t+h:
            return literal(chart, (w,h), x-l, y-t)
    return SENTINEL


def images(size, pixel):
    w,h = size
    pairs = [pixel(x,y) for y in range(h) for x in range(w)]
    return b"".join(p[0] for p in pairs), b"".join(struct.pack("<I",p[1]) for p in pairs)


def expected(lane):
    raw, markers = {}, []
    def add(name, size, pixel):
        a,b = images(size,pixel)
        raw[name+".rgba"],raw[name+".depth"] = a,b
    if lane == "legacy":
        for worker in (1,4):
            for name,_,size,chart in PANELS:
                add(f"legacy-{name}-w{worker}",size,lambda x,y:literal(chart,size,x,y))
                markers.append(f"R75_VIEWPORT_LEGACY case={name} workers={worker} width={size[0]} height={size[1]} rgba=exact depth_bits=exact whole_replace=true")
        markers.append("R75_VIEWPORT_LEGACY_CAP zero=true oversized=true overflow=true cap_pixels=16777216")
        need((len(raw),sum(map(len,raw.values())),len(markers))==(28,9856,15),"legacy literal inventory")
    else:
        def atlas_case(name, worker, history, reason):
            add(f"desired-{name}-w{worker}",ATLAS,lambda x,y:last_panel(history,x,y))
            markers.append(f"R75_VIEWPORT_DESIRED case={name} workers={worker} width=24 height=18 rgba=exact depth_bits=exact result={reason}")
        for worker in (1,4):
            history=[]
            atlas_case("initial",worker,history,"sentinel")
            for panel in PANELS[:-1]:
                history.append(panel)
                atlas_case(panel[0],worker,history,"replaced")
            for name,reason in DENIALS:
                atlas_case(name,worker,history,reason)
            history.append(PANELS[-1])
            atlas_case("full",worker,history,"replaced")
            markers.append(f"R75_VIEWPORT_FULL workers={worker} ordinary_rgba=exact ordinary_depth_bits=exact")
        for worker in ("zero","max"):
            atlas_case("worker-bound",worker,[PANELS[0]],"replaced")
        need((len(raw),sum(map(len,raw.values())),len(markers))==(88,152064,46),"desired literal inventory")
    return raw,markers


def runtime(bank, log, exit_code, lane):
    want,marks = expected(lane)
    selected = LEGACY if lane == "legacy" else DESIRED
    need(exit_code==0,"actual selected runtime exit")
    need(set(bank)==set(want),"exclusive whole raw inventory")
    for name,data in want.items():
        need(bank[name]==data,"independent whole attachment mismatch: "+name)
    need(log.count("test "+selected+" ... ")==1 and
         len(re.findall(r"(?m)^running 1 test\s*$",log))==1 and
         "error[E" not in log and "panicked at" not in log,"exact actual selected runtime")
    need(len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$",log))==1,
         "exact actual successful runtime terminal")
    observed=[]
    for line in log.splitlines():
        if "R75_VIEWPORT_" not in line:
            continue
        m=re.fullmatch(r"(?:test "+re.escape(selected)+r" \.\.\. )?(R75_VIEWPORT_.+)",line)
        need(m is not None,"malformed marker framing")
        observed.append(m[1])
    need(observed==marks,"exact chronological marker inventory")
    return {"rc":exit_code,"raw_count":len(bank),"raw_bytes":sum(map(len,bank.values())),
            "raw":{n:row(b) for n,b in sorted(bank.items())},
            "markers":len(observed),"marker_sha256":sha("\n".join(observed).encode()),
            "test":selected}


def compile_check(raw, stderr, rc, mode):
    need(rc==(101 if mode=="old" else 0),"actual selected API compile exit")
    rows=[json.loads(line,object_pairs_hook=unique) for line in raw.decode().splitlines()]
    need(rows and rows[-1]=={"reason":"build-finished","success":mode!="old"},"actual build terminal")
    errors=[r["message"] for r in rows if r.get("reason")=="compiler-message" and r["message"]["level"]=="error"]
    diagnostics=[]
    if mode=="old":
        coded=[m for m in errors if m.get("code") is not None]
        uncoded=[m for m in errors if m.get("code") is None]
        need(len(coded)==1 and coded[0]["code"]["code"]=="E0599","sole expected missing additive method")
        need(not uncoded or len(uncoded)==1 and uncoded[0]["message"]=="aborting due to 1 previous error","unrelated compiler error")
        msg=coded[0];spans=[s for s in msg["spans"] if s["is_primary"]]
        need(len(spans)==1 and spans[0]["file_name"].replace("\\","/").endswith("tests/r75_render_viewport_desired.rs")
             and spans[0]["line_start"]==15 and spans[0]["line_end"]==15 and "SoftwareFramebuffer" in msg["message"],
             "exact frozen API call and owner")
        need(re.search(r"no method named `render_viewport`",msg["message"]) is not None,"sole intended method")
        diagnostics.append({"file":spans[0]["file_name"],"line":15,"code":"E0599","method":"render_viewport","message":msg["message"]})
        err=stderr.decode()
        need(re.search(r'could not compile (`tria-render`|"tria-render") \(test (`r75_render_viewport_desired`|"r75_render_viewport_desired")\)',err)
             and not re.search(r"(?m)^error(?!: could not compile)",err),"actual selected compile denial not unrelated setup")
    else:
        need(not errors and not re.search(r"(?m)^error",stderr.decode()),"actual desired API compiler success")
    return {"rc":rc,"diagnostics":diagnostics,"jsonl":row(raw),"stderr":row(stderr)}


def read_run(root,lane):
    d=root/lane
    entries=list((d/"raw").iterdir())
    need(all(p.is_file() and not p.is_symlink() for p in entries),"exclusive regular raw files")
    bank={p.name:p.read_bytes() for p in entries}
    return bank,runtime(bank,(d/"run.log").read_text(),int((d/"run.exit").read_text()),lane)


def crop(raw, origin, size):
    l,t=origin;w,h=size;stride=ATLAS[0]*4
    return b"".join(raw[(t+y)*stride+4*l:(t+y)*stride+4*(l+w)] for y in range(h))


def cross_controls(legacy,desired):
    for workers in (1,4):
        # Each panel equals the actual complete independent current legacy
        # standalone render, in addition to both literal full-image oracles.
        for name,origin,size,_ in PANELS:
            for suffix in ("rgba","depth"):
                want=legacy[f"legacy-{name}-w{workers}.{suffix}"]
                got=desired[f"desired-{name}-w{workers}.{suffix}"]
                need(crop(got,origin,size)==want,"same-profile local whole render: "+name+"/"+suffix)
        for name,_ in DENIALS:
            for suffix in ("rgba","depth"):
                need(desired[f"desired-{name}-w{workers}.{suffix}"]==desired[f"desired-one-pixel-w{workers}.{suffix}"],
                     "whole atlas unchanged after typed rejection: "+name)
        # Outside each admitted rectangle must remain bitwise equal to the
        # immediately preceding atlas even when the new view overlaps it.
        last="initial"
        for name,(l,t),(w,h),_ in PANELS:
            for suffix in ("rgba","depth"):
                before=desired[f"desired-{last}-w{workers}.{suffix}"]
                after=desired[f"desired-{name}-w{workers}.{suffix}"]
                if name=="overlap" and suffix=="depth":
                    # Nonvacuous partial replacement of already nearer pixels.
                    near,far=struct.pack("<I",NEAR),struct.pack("<I",FAR)
                    need(sum(before[i:i+4]==near and after[i:i+4]==far
                             for i in range(0,len(before),4))==6,
                         "six nearer destination depths must be replaced by farther local depths")
                for y in range(ATLAS[1]):
                    for x in range(ATLAS[0]):
                        if not(l<=x<l+w and t<=y<t+h):
                            i=4*(y*ATLAS[0]+x)
                            need(before[i:i+4]==after[i:i+4],"outside atlas changed: "+name)
            last=name
    for suffix in ("rgba","depth"):
        for label in ("zero","max"):
            need(desired[f"desired-worker-bound-w{label}.{suffix}"]==desired[f"desired-a-w1.{suffix}"],
                 "bounded extreme worker result")


def audit(root,mode,prior=None):
    profiles={}
    banks={}
    for profile in ("debug","release"):
        d=root/profile
        old,old_result=read_run(d,"legacy")
        banks[profile]={"legacy":old}
        profiles[profile]={"legacy":old_result,"api":compile_check((d/"api.jsonl").read_bytes(),(d/"api.stderr").read_bytes(),int((d/"api.exit").read_text()),mode)}
        if mode=="corrected":
            new,new_result=read_run(d,"desired")
            banks[profile]["desired"]=new
            profiles[profile]["desired"]=new_result
            cross_controls(old,new)
    need(banks["debug"]==banks["release"],"direct full profile attachment equality")
    out={"mode":mode,"profiles":profiles,"legacy_raw":56,"legacy_bytes":19712,
         "profiles_whole_byte_exact":True,"classification":"actual_old_whole_render_and_guarded_missing_viewport_api" if mode=="old" else "actual_corrected_viewport_replacement_and_atomic_bounds"}
    if mode=="corrected":
        need(prior is not None,"admitted actual immutable old receipt required")
        old_bytes=prior.read_bytes();historical=json.loads(old_bytes,object_pairs_hook=unique)
        need(historical["classification"]=="actual_old_whole_render_and_guarded_missing_viewport_api"
             and historical["mode"]=="old" and historical["legacy_raw"]==56 and historical["legacy_bytes"]==19712
             and historical["profiles_whole_byte_exact"],"exact historical baseline class")
        for profile in ("debug","release"):
            old=historical["profiles"][profile]
            need(old["api"]["rc"]==101 and len(old["api"]["diagnostics"])==1 and
                 old["api"]["diagnostics"][0]["method"]=="render_viewport","historical guarded missing method")
            need(old["legacy"]==profiles[profile]["legacy"],"entire retained old raw and marker receipt")
        out.update({"historical_old":row(old_bytes),"desired_raw":176,"desired_bytes":304128,
                    "all_legacy_raw_retained":True,"all_local_and_outside_controls_exact":True})
    return out


def self_test():
    def sample(lane):
        raw,marks=expected(lane);selected=LEGACY if lane=="legacy" else DESIRED
        log="running 1 test\ntest "+selected+" ... "+"\n".join(marks)+"\nok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
        return raw,log
    error={"reason":"compiler-message","message":{"level":"error","code":{"code":"E0599"},
           "message":"no method named `render_viewport` found for mutable reference `&mut SoftwareFramebuffer` in the current scope",
           "spans":[{"file_name":"crates/tria-render/tests/r75_render_viewport_desired.rs","line_start":15,"line_end":15,"is_primary":True}]}}
    old=(json.dumps(error)+'\n'+json.dumps({"reason":"build-finished","success":False})+'\n').encode()
    stderr=b"error: could not compile `tria-render` (test `r75_render_viewport_desired`) due to 1 previous error\n"
    good=b'{"reason":"build-finished","success":true}\n'
    compile_check(old,stderr,101,"old");compile_check(good,b"",0,"corrected")
    samples={lane:sample(lane) for lane in ("legacy","desired")}
    for lane,(bank,log) in samples.items():
        runtime(bank,log,0,lane)
    cross_controls(samples["legacy"][0],samples["desired"][0])
    rejects=0
    def reject(fn,*args):
        nonlocal rejects
        try:fn(*args)
        except (AssertionError,ValueError,KeyError):rejects+=1;return
        raise AssertionError("malformed synthetic observation accepted")
    for lane,(bank,log) in samples.items():
        bad=dict(bank);name=next(iter(bad));b=bad[name];bad[name]=bytes([b[0]^1])+b[1:]
        reject(runtime,bad,log,0,lane)
        bad=dict(bank);del bad[name];reject(runtime,bad,log,0,lane)
        reject(runtime,bank,log.replace("depth_bits=exact","depth_bits=wrong",1),0,lane)
        reject(runtime,bank,log,101,lane)
        reject(runtime,bank,log.replace("1 passed;","2 passed;",1),0,lane)
    for raw,err,rc,mode in ((old.replace(b"E0599",b"E0308"),stderr,101,"old"),
                            (old.replace(b"render_viewport",b"other_method",1),stderr,101,"old"),
                            (old.replace(b'"line_start": 15',b'"line_start": 16'),stderr,101,"old"),
                            (old,stderr,0,"old"),(old,stderr+b"error: setup\n",101,"old"),(good,b"",101,"corrected")):
        reject(compile_check,raw,err,rc,mode)
    need(rejects==16,"synthetic negative inventory")
    print("Parser-only: five exact positive controls and sixteen malformed observations rejected. No native runtime claim.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode",choices=("old","corrected"))
    p.add_argument("--root",type=Path)
    p.add_argument("--old-receipt",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.mode and a.root and a.out,"actual proof arguments")
    out=audit(a.root,a.mode,a.old_receipt)
    a.out.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
    print(out["classification"])


if __name__=="__main__":
    main()
