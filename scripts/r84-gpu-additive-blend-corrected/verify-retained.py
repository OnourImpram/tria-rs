#!/usr/bin/env python3
"""Independent current-host retained charts, no historical visual tolerance."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path
import verify

p = argparse.ArgumentParser()
p.add_argument("--proof", type=Path, required=True)
p.add_argument("--prior", type=Path, required=True)
a = p.parse_args()
proof = a.proof
result = {}

def sha(b):
    return hashlib.sha256(b).hexdigest()

def test(name):
    assert (proof / f"{name}.exit").read_text().strip() == "0"
    log = (proof / f"{name}.log").read_text()
    assert log.count("running 1 test") == 1
    assert "panicked at " not in log and "test result: FAILED" not in log
    assert len(re.findall(r"test result: ok\. 1 passed; 0 failed;", log)) == 1
    return log

def adapter(info):
    assert all(s in info for s in ('name: "llvmpipe (', 'device_type: Cpu',
                                    'backend: Vulkan', 'driver: "llvmpipe"'))
    return info

def info_lines(log, marker):
    return [adapter(s) for s in re.findall(marker + r"[^\n]*?(AdapterInfo \{[^\n]+\})", log)]

def collector(folder):
    seen = {}
    def get(leaf):
        assert leaf not in seen and ".." not in Path(leaf).parts
        f = proof / folder / leaf
        assert f.is_file() and not f.is_symlink()
        b = f.read_bytes()
        assert len(b) == 64 * 64 * 4, leaf
        seen[leaf] = {"bytes":len(b), "sha256":sha(b)}
        return b
    def finish(count):
        actual = {f.relative_to(proof / folder).as_posix() for f in (proof/folder).rglob("*") if f.is_file()}
        assert actual == set(seen) and len(seen) == count
        result[folder] = seen
    return get, finish

# Existing legacy test normally succeeds with exactly 14 missing-profile
# charts rather than falsely claiming the ordinary path has become additive.
legacy = test("legacy")
raw, events, changes = verify.collect(proof/"legacy","old")
seen = re.findall(r"R84_GPU_ADDITIVE_([^\r\n]+)", legacy)
assert len(seen) == len(events)
adapters = []
for row, wanted in zip(seen, events):
    if wanted.startswith("ADAPTER "):
        assert row.startswith(wanted + " AdapterInfo { ")
        adapters.append(adapter(row[len(wanted)+1:]))
    else:
        assert row == wanted
assert len(adapters)==6 and len(set(adapters))==1
# All current ordinary legacy buffers, including independently authored new
# reference clears, remain exact to this immutable actual old source.
assert raw == json.loads((a.prior / "verified.json").read_text())["raw"]
for leaf in raw:
    assert (proof/"legacy"/leaf).read_bytes() == (a.prior/"raw"/leaf).read_bytes()
    current = (proof/"raw"/leaf).read_bytes()
    old = (proof/"legacy"/leaf).read_bytes()
    assert (current != old) == (leaf in changes)
    if leaf in changes:
        stem = leaf.removesuffix(".rgba")
        for ending in ("-actual","-warm","-after-clear"):
            if stem.endswith(ending):
                stem = stem.removesuffix(ending)
                break
        assert old == (proof/"legacy"/(stem+"-reference-old.rgba")).read_bytes()
        assert current == (proof/"legacy"/(stem+"-reference-new.rgba")).read_bytes()
result["legacy"] = raw

# R70 independently authored full-frame camera-order references, ordinary
# fallback and exact same-backend requested/repeat joins.
log = test("r70")
aa = info_lines(log, "R70_TRANSPARENCY_ADAPTER")
assert len(aa)==3 and len(set(aa))==1 and aa[0]==adapters[0]
get, finish = collector("r70")
cases = ("axis", "rotated-translated", "jitter", "centered", "depth-tie-offaxis",
         "equal-metrics-tie", "opaque-mask-cover", "combined-only", "compensated-nonrigid",
         "optical-mixed", "posed-mixed", "point-mixed", "custom-mixed", "hidden-custom", "empty")
expected = {(mode, case, order) for mode in ("full1","full4","downlevel1") for case in cases for order in ("blue-red","red-blue")}
rows = re.findall(r"R70_TRANSPARENCY_ROW mode=(\S+) case=(\S+) insertion=(\S+) status=(\S+) active=(\d+) gap=(\d+) requested_diff=(\d+) default_diff=0 coverage=(\d+) old_order=na requested_order=na depth=na repeat=exact unresolved=0", log)
assert len(rows)==90 and {(m,c,o) for m,c,o,*_ in rows}==expected
for m,c,o,status,active,gap,requested_diff,coverage in rows:
    pre = f"{m}--{c}--{o}--"
    ordinary, request, repeat, old, wanted = [get(pre+arm+".rgba") for arm in ("default","request","repeat","legacy-ref","view-ref")]
    assert ordinary==old and request==repeat
    status_expected = ("unsupported-camera" if c in ("combined-only","compensated-nonrigid")
                       else "unsupported-group" if c in ("optical-mixed","posed-mixed","point-mixed","custom-mixed")
                       else "no-transparent" if c=="empty" else "applied")
    assert status==status_expected and active==str(int(status=="applied"))
    assert int(coverage)==(0 if c=="empty" else 640 if c in ("centered","equal-metrics-tie") else 920)
    assert request==(wanted if active=="1" else old)
    assert verify.gap(old,wanted)==int(gap) and verify.gap(request,wanted)==int(requested_diff)
    assert sum(ordinary[i:i+4]!=b"\x00\x00\x00\xff" for i in range(0,len(ordinary),4))==int(coverage)
assert log.count("R70_TRANSPARENCY_DONE backend=gpu rows=90 unresolved=0")==1
finish(450)

# R78 strict native invisible occlusion: actual vs independently drawn
# reference and ordinary vs old, complete CPU color/depth and denial marks.
log = test("r78")
aa = info_lines(log,"R78_GPU_DEPTH_ADAPTER")
assert len(aa)==6 and len(set(aa))==1 and aa[0]==adapters[0]
get, finish = collector("r78")
cases = ("early-proxy","late-proxy","near-first","near-after","equal-depth",
         "backface-single","backface-double","hidden-proxy","fractional-clear",
         "reflected-single","shared-group","packed-chronology")
cpu = re.findall(r"R78_GPU_DEPTH_CPU case=(\S+) gap=(\d+) depth_exact=true packed_distinct=(true|false)",log)
assert len(cpu)==12 and {c for c,*_ in cpu}==set(cases)
for c,g,p in cpu:
    assert p==str(c=="packed-chronology").lower()
    x=get(f"cpu-{c}-ordinary.rgba");y=get(f"cpu-{c}-depth-only.rgba")
    assert verify.gap(x,y)==int(g)
    d=get(f"cpu-{c}-ordinary.f32le");e=get(f"cpu-{c}-depth-only.f32le")
    assert d==e and all(v[0] in (0.125,0.25,0.75,1.0) for v in struct.iter_unpack("<f",d))
rows = re.findall(r"R78_GPU_DEPTH_ROW mode=(\S+) case=(\S+) target=(true|false) gap=0 exact=true empty=true instances=(\d+) batches=(\d+)",log)
assert len(rows)==36 and {(m,c) for m,c,*_ in rows}=={(m,c) for m in ("full1","full4","tier1") for c in cases}
assert sum(t=="true" for _,_,t,*_ in rows)==27
for m,c,t,*_ in rows:
    old,refold,new,empty,actual = [get(f"{m}-{c}-{arm}.rgba") for arm in ("ordinary","reference-old","reference-new","empty","actual")]
    assert old==refold==empty and actual==new and (new!=old)==(t=="true")
    if c=="shared-group":
        for stage in ("warm","after-clear"):
            assert get(f"{m}-shared-group-{stage}.rgba")==actual
denials=re.findall(r"R78_GPU_DEPTH_DENIAL mode=(\S+) case=(\S+) expected=(\S+) observed=(\S+) unchanged=true",log)
denial_kinds = {"ordinal":"InvalidDraw","duplicate":"DuplicateDraw","budget":"TooManyDraws",
                "texture":"UnsupportedDraw","mask":"UnsupportedDraw","blend":"UnsupportedDraw",
                "optical":"UnsupportedDraw","posed":"UnsupportedDraw","selected":"UnsupportedDraw",
                "caster":"UnsupportedDraw","factor-alpha":"UnsupportedDraw","vertex-alpha":"UnsupportedDraw",
                "mixed-group":"UnsupportedDraw","post":"UnsupportedFrame","invalid-frame":"Frame",
                "wrong-target":"InvalidTarget"}
assert len(denials)==48 and {(m,c) for m,c,*_ in denials}=={(m,c) for m in ("full1","full4","tier1") for c in denial_kinds}
sentinel = verify.sentinel()
for m,c,w,got in denials:
    assert w==got==denial_kinds[c]
    assert get(f"{m}-deny-{c}-before.rgba")==get(f"{m}-deny-{c}-after.rgba")==sentinel
for m in ("full1","full4","tier1"):
    assert get(f"{m}-ordinary-after.rgba")== (proof/"r78"/f"{m}-early-proxy-ordinary.rgba").read_bytes()
assert log.count("R78_GPU_DEPTH_DONE phase=desired targets=27 unresolved=0 healthy=9 denials=48 raw=333")==1
finish(333)

# R83 independently shifted same-source panorama, direct/IBL unchanged by
# visible yaw, actual typed denials and source upload chronology.
log = test("r83")
aa = info_lines(log,"R83_ADAPTER")
assert len(aa)==7 and len(set(aa))==1 and aa[0]==adapters[0]
get, finish = collector("r83")
rows = re.findall(r"R83_CASE mode=(\S+) name=(\S+) changed=0 trace=Some\(\((\d+), 1\)\) stats=\((.*?)\) old=0",log)
r83_cases=("zero","negzero","plus45","minus45","plus90","minus90","plus180","minus180",
           "general-plus","general-minus","seam-plus90","offaxis-minus90","zenith","ground",
           "zero-intensity","wide-plus90","wide-minus90","foreground-zero","foreground-plus90",
           "foreground-minus90","foreground-ibl-only","foreground-direct-only","foreground-no-light",
           "changed-source","resume-original")
assert len(rows)==50 and len({(m,c) for m,c,*_ in rows})==50
for m in ("full1","full4"):
    own=[r for r in rows if r[0]==m]
    assert [r[1] for r in own]==list(r83_cases)
    assert sum(int(r[2]) for r in own)==3
    ordinary={}
    for _,c,upload,stats in own:
        assert upload==str(int(c in ("zero","changed-source","resume-original")))
        assert stats==("3, 3, 6, 0" if c.startswith("foreground-") else "0, 0, 0, 0")
        assert get(f"{m}/{c}-actual.rgba")==get(f"{m}/{c}-reference.rgba")
        ordinary[c]=get(f"{m}/{c}-ordinary.rgba")
    assert ordinary["foreground-zero"]==ordinary["foreground-plus90"]==ordinary["foreground-minus90"]
    assert all(ordinary[c]!=ordinary["foreground-zero"] for c in ("foreground-ibl-only","foreground-direct-only","foreground-no-light"))
    assert get(f"{m}/ordinary-clear-actual.rgba")==b"\x00\x00\x00\xff"*4096
    assert get(f"{m}/recovery-actual.rgba")==b"\xff\xff\xff\xff"*4096
    assert log.count(f"R83_FULL mode={m} changes=0 rows=25 recovery=Some((1, 1))")==1
denials=re.findall(r"R83_DENIAL mode=(\S+) name=(\S+) attempted=1 reason=([^\n]+)",log)
r83_denials=("nan-yaw","infinite-yaw","negative-infinite-yaw","too-positive","too-negative",
             "negative-intensity","source-shape","source-radiance","procedural","jitter","orthographic",
             "combined","bloom","nonopaque-clear","wrong-target-format","target-no-attachment")
assert len(denials)==33 and {(m,c) for m,c,*_ in denials}=={(m,c) for m in ("full1","full4") for c in r83_denials}|{("tier1","unsupported-tier")}
for m,c,_ in denials:
    assert get(f"{m}/{c}-before.rgba")==get(f"{m}/{c}-after.rgba")==bytes([19,71,143,197])*4096
assert get("tier1/ordinary-actual.rgba")==get("tier1/legacy-fallback-actual.rgba")==b"\x00\xff\x00\xff"*4096
assert log.count("R83_TERMINAL old_expected_misses=0 healthy=50 atomic_attempts=33")==1
finish(222)
result["adapter"]=adapters[0]
result["legacyRaw"]=237
result["adjacentRaw"]=1005
result["scope"]="Same-host current authored-reference equality and frozen actual test assertions; no independent cross-host R70/R78/R83 old raw comparison."
out=proof/"retained.json"
assert not out.exists()
out.write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
print("R84_GPU_ADDITIVE_RETAINED_PASS legacy=237 adjacent=1005 r70=450 r78=333 r83=222")
