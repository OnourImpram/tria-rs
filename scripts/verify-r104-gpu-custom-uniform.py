#!/usr/bin/env python3
"""Independent proposed R104 raw oracle; use only after actual original OLD/NEW job."""
import argparse
import hashlib
import json
import stat
import pathlib
import re
import struct

P=argparse.ArgumentParser()
P.add_argument("raw", type=pathlib.Path)
P.add_argument("log", type=pathlib.Path)
P.add_argument("exit", type=pathlib.Path)
P.add_argument("--old", action="store_true")
a=P.parse_args()

def rows(n,unique=False):
    return [(i if unique else i%2,i,i%4>=2,False) for i in range(n)]

pair=rows(1024)
cases=[
    ("single",pair[:1],False),
    ("alternating",pair,False),
    ("warm",pair,False),
    ("edited",pair,True),
    ("reversed",list(reversed(pair)),True),
    ("masked",[(l,c,b,l==0) for l,c,b,m in pair],False),
    ("distinct",rows(16,True),False),
    ("empty",[],False),
    ("clear-recovery",pair,False),
]
def param(label,variant):
    p=[0.0]*16
    p[label%3]=1.0
    p[3]=1.0
    for i in range(4,16):
        p[i]=(i+label)/64
    if variant and label==0:
        p[0]=0.0
        p[2]=1.0
        p[15]=-0.0
    return p

def expected(ts,variant,dedup):
    buf=bytearray()
    seen={}
    draws=[]
    for i,(l,c,b,m) in enumerate(t for t in ts if not t[3]):
        if dedup and l in seen:
            slot=seen[l]
        else:
            slot=len(buf)//256
            seen[l]=slot
            buf.extend(struct.pack("<16f",*param(l,variant)))
            buf.extend(bytes(192))
        draws.append((int(b),i,slot*256,6))
    draws.sort(key=lambda r:r[0])
    draw=b"".join(struct.pack("<4I",*r) for r in draws)
    return bytes(buf),draw

def pixels(img,ts,variant):
    assert len(img)==256*256*4
    for l,c,b,m in ts:
        x=c%32*8+4;y=c//32*8+4
        off=(y*256+x)*4
        p=param(l,variant)
        want=bytes((0,0,0,255) if m else [round(p[0]*255),round(p[1]*255),round(p[2]*255),255])
        assert img[off:off+4]==want,(l,c,img[off:off+4],want)

def regular(path):
    assert path.absolute()==path.resolve(),path
    assert stat.S_ISREG(path.lstat().st_mode),path
    return path.read_bytes()

log_bytes=regular(a.log)
exit_bytes=regular(a.exit)
assert exit_bytes==b"0\n", exit_bytes
log=log_bytes.decode("utf-8")
lines=log.splitlines()
TEST="gpu::r104_custom_uniform_tests::r104_actual_custom_uniform_slots"
assert lines.count("running 1 test")==1
# libtest may place the first nocapture line on the same line as the name.
test_prefix=f"test {TEST} ... "
starts=[i for i,line in enumerate(lines) if line.startswith(test_prefix)]
assert len(starts)==1
start=starts[0]
assert lines.count("ok")==1 or lines.count(test_prefix+"ok")==1
result_pattern=r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; finished in \d+(?:\.\d+)?s"
results=[i for i,line in enumerate(lines) if line.startswith("test result:")]
assert len(results)==1 and re.fullmatch(result_pattern,lines[results[0]])
assert results[0]>start
assert not any("FAILED" in line or "panicked at" in line for line in lines)
markers=[]
for i,line in enumerate(lines):
    if "R104_" not in line:
        continue
    assert start<=i<results[0]
    if i==start and line.startswith(test_prefix):
        line=line.removeprefix(test_prefix)
    assert line.startswith("R104_"),line
    markers.append(line)
index=0
def marker(pattern):
    global index
    assert index<len(markers),pattern
    line=markers[index]
    match=re.fullmatch(pattern,line)
    assert match is not None,(index,pattern,line)
    index+=1
    return match
def exact(line):
    marker(re.escape(line))

assert a.raw.absolute()==a.raw.resolve() and a.raw.is_dir() and not a.raw.is_symlink()
expected_names=set()
raw_hashes={}
def raw_member(name):
    assert name not in expected_names
    expected_names.add(name)
    data=regular(a.raw/name)
    raw_hashes[name]=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
    return data

mode_reports=[]
for mode in ("full1","full4","tier1"):
    adapter=marker(rf"R104_ADAPTER mode={mode} (.*)").group(1)
    assert re.search(r"\bbackend: Vulkan\b",adapter) and re.search(r"\bdevice_type: Cpu\b",adapter) and "llvmpipe" in adapter.lower(),adapter
    sum_old=0;sum_new=0;targets=0
    for name,ts,v in cases:
        # The fixture executes the preflight immediately before clear recovery.
        if name=="clear-recovery":
            exact(f"R104_PREFLIGHT mode={mode} rejected=true upload=0 draw=0")
        legacy=expected(ts,v,False)
        desired=expected(ts,v,True)
        target=int(legacy!=desired)
        targets+=target
        sum_old+=len(legacy[0]);sum_new+=len(desired[0])
        images=[]
        for role,want in (("candidate",legacy if a.old else desired),("reference",legacy)):
            base=f"{mode}-{name}-{role}"
            for suffix,content in (("uniform",want[0]),("draw",want[1])):
                if suffix=="uniform" and not content:
                    assert not (a.raw/f"{base}.{suffix}").exists()
                    continue
                fn=f"{base}.{suffix}"
                assert raw_member(fn)==content,fn
            img=raw_member(f"{base}.rgba")
            pixels(img,ts,v);images.append(img)
            match=marker(rf"R104_UPLOAD case={re.escape(base)} count=(\d+) capacity=(\d+) bytes=(\d+)")
            count,cap,size=map(int,match.groups())
            assert (count,size)==(int(bool(want[0])),len(want[0]))
            assert cap>=size and (size>0 or cap==0), (base,cap,size)
        assert images[0]==images[1],(mode,name)
        n=sum(not t[3] for t in ts)
        exact(f"R104_CASE case={mode}-{name} visible={n} legacy_bytes={len(legacy[0])} desired_bytes={len(desired[0])} old={str(a.old).lower()} target={target} exact=true")
    assert (targets,sum_old,sum_new)==(6,1446144,7168)
    exact(f"R104_MODE mode={mode} target_cases=6 old={str(a.old).lower()} healthy=4")
    mode_reports.append(dict(mode=mode,adapter=adapter,legacyBytes=sum_old,desiredBytes=sum_new,targetCases=targets,healthy=4))
assert index==len(markers)==90,(index,len(markers))
assert len(expected_names)==156
assert {p.name for p in a.raw.iterdir()}==expected_names
print(json.dumps(dict(schema="tria-r104-custom-uniform-raw-independent-v2",phase="OLD" if a.old else "NEW",
    actualExit=0,logSha256=hashlib.sha256(log_bytes).hexdigest(),logBytes=len(log_bytes),
    markerCount=index,requiredTargetCases=18,oldExpectedRed=18 if a.old else 0,healthy=12,
    modes=mode_reports,rawFiles=raw_hashes,scope="actual native software Vulkan queue writes and draw bindings; no physical or speed claim"),sort_keys=True,indent=2))
