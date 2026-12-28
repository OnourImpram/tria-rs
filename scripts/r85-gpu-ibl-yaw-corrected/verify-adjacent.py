#!/usr/bin/env python3
"""R85 current-host R83/R84 targeted adjacent gates, historical exact full raw anchors."""
import hashlib, json, re, sys
from pathlib import Path
import verify_r84

proof=Path(sys.argv[1]).resolve()
pins=json.loads(Path(sys.argv[2]).read_bytes())["adjacent"]
primary=json.loads((proof/"desired-verified.json").read_bytes())
assert pins["adapter"]==primary["trace"]["adapter"]
result={}
def sha(b): return hashlib.sha256(b).hexdigest()
def test(name):
    assert (proof/(name+".status")).read_text()=="0\n"
    log=(proof/(name+".log")).read_text()
    assert log.count("running 1 test")==1 and len(re.findall(r"test result: ok\. 1 passed; 0 failed;",log))==1
    assert "panicked at " not in log and "test result: FAILED" not in log
    return log
def adapter(info):
    assert all(s in info for s in ('name: "llvmpipe (','device_type: Cpu','backend: Vulkan','driver: "llvmpipe"'))
    return info
def info_lines(log,marker):
    return [adapter(s) for s in re.findall(marker+r"[^\n]*?(AdapterInfo \{[^\n]+\})",log)]
def collector(folder):
    seen={}
    def get(leaf):
        assert leaf not in seen and ".." not in Path(leaf).parts
        f=proof/folder/leaf
        assert f.is_file() and not f.is_symlink()
        b=f.read_bytes()
        assert len(b)==16384,leaf
        seen[leaf]={"bytes":len(b),"sha256":sha(b)}
        return b
    def finish(count):
        actual={f.relative_to(proof/folder).as_posix() for f in (proof/folder).rglob("*") if f.is_file()}
        assert actual==set(seen) and len(seen)==count
        assert seen==pins["members"][folder],folder
        result[folder]=seen
    return get,finish
# R84 full independently derived reference/denial/terminal and exact prior raw.
r84log=test("r84")
raw,events,changes=verify_r84.collect(proof/"r84","corrected")
r84adapter=verify_r84.check_runtime(proof/"r84.log","corrected",0,events)
assert r84adapter==pins["adapter"] and len(raw)==237 and len(changes)==18
assert raw==pins["members"]["r84"]
result["r84"]=raw
adapters=[r84adapter]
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
assert len(result["r83"])==222 and len(result["r84"])==237
result.update(adapter=adapters[0],historical_raw_hash_exact=459,r83_current_charts=50,r83_current_typed_denials=33,r84_current_charts=14,r84_current_healthy=22,r84_current_typed_denials=37,prior={k:v for k,v in pins.items() if k!="members"})
(proof/"adjacent-verified.json").write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
print("R85_ADJACENT_PASS R83=222 R84=237 historical_full_raw_sha_exact=459")
