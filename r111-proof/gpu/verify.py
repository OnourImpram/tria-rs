#!/usr/bin/env python3
"""Pure actual R111 recorded process verifier. No execution or provider calls."""
import hashlib
import json
import re
import sys
from pathlib import Path

phase, path = sys.argv[1:]
assert phase in ("old", "new")
root = Path(path)
out = (root / "stdout").read_bytes()
err = (root / "stderr").read_bytes()
exit_raw = (root / "exit").read_bytes()
code = int(exit_raw)
assert code == (101 if phase == "old" else 0), (phase, code)
stdout = out.decode()
stderr = err.decode()
test = "r111_cold_decoded_empty_particle_texture_has_no_residency_or_upload"
sentinel = "R111_COLD_EMPTY_DECODED_TEXTURE_MUST_NOT_ALLOCATE"
assert re.findall(r"(?m)^running (\d+) tests?$", stdout) == ["1"]
assert len(re.findall(fr"(?m)^test {test} \.\.\. ", stdout)) == 1
assert "error:" not in stdout
assert len(re.findall(r"test result:", stdout)) == 1
if phase == "old":
    assert re.search(r"test result: FAILED\. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out", stdout)
    assert len(re.findall(r"(?m)^thread '.*' .*panicked at ", stderr)) == 1
    assert re.search(fr"(?m)^thread '{test}' (?:\(\d+\) )?panicked at ", stderr)
    assert stderr.count(sentinel) == 1
    assert "[(1, 1), (0, 1), (0, 1), (2, 2), (1, 1), (0, 1), (0, 1), (2, 2)]" in stderr
    assert "[(0, 0), (0, 0), (1, 1), (1, 1), (0, 0), (0, 0), (1, 1), (1, 1)]" in stderr
    assert f"test {test} ... FAILED" in stdout or re.search(r"(?m)^FAILED$", stdout)
else:
    assert re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out", stdout)
    assert sentinel not in stderr and "panicked at" not in stderr and "error:" not in stderr
    assert f"test {test} ... ok" in stdout or re.search(r"(?m)^ok$", stdout)
tiers = ["WebGpuFull", "WebGl2Downlevel"]
names = ["baseline", "cold_empty", "repeat_empty", "activate", "warm", "resident_empty", "active_reference", "mixed_distinct", "b_reference", "shared_source", "recovered"]
expected_old = [(0,0),(1,1),(0,1),(0,1),(0,1),(0,1),(1,1),(2,2),(1,1),(1,1),(1,1)]
expected_new = [(0,0),(0,0),(0,0),(1,1),(0,1),(0,1),(1,1),(1,1),(1,1),(1,1),(1,1)]
markers = []
for line in stdout.splitlines():
    if line.startswith(f"test {test} ... "):
        line = line[len(f"test {test} ... "):]
    if line.startswith("R111_SPRITE_"):
        markers.append(line)
    else:
        assert "R111_SPRITE_" not in line
assert len(markers) == 26, len(markers)
black = 0xcbf29ce484222325
for byte in bytes([0,0,0,255])*4096:
    black = ((black ^ byte)*0x100000001b3)&0xffffffffffffffff
black = f"{black:016x}"
rows=[]
for i,tier in enumerate(tiers):
    group=markers[i*13:(i+1)*13]
    assert group[0].startswith(f"R111_SPRITE_ADAPTER tier={tier} AdapterInfo {{"), group[0]
    assert 'name: "llvmpipe' in group[0] and "device_type: Cpu" in group[0] and "backend: Vulkan" in group[0]
    observed=[]
    for name,line,(u,r) in zip(names,group[1:11]+group[12:13],expected_old if phase=="old" else expected_new,strict=True):
        match=re.fullmatch(fr"R111_SPRITE_ROW tier={tier} name={name} uploads=(\d+) resident=(\d+) pixels=(\d+) fnv=([0-9a-f]{{16}})",line)
        assert match,line
        up,res,pixels=map(int,match.groups()[:3])
        digest=match[4]
        assert (up,res)==(u,r),(tier,name,up,res)
        if name in ("baseline","cold_empty","repeat_empty","resident_empty"):
            assert pixels==0 and digest==black
        else:
            assert 0<pixels<=4096 and digest!=black
        observed.append((name,up,res,pixels,digest))
    extent=re.fullmatch(fr"R111_SPRITE_EXTENT tier={tier} width=(\d+) height=1 max=(\d+) typed=true",group[11])
    assert extent and int(extent[1])==int(extent[2])+1 and int(extent[2])>=1
    byname={x[0]:x[3:] for x in observed}
    assert byname["activate"]==byname["warm"]==byname["active_reference"]==byname["recovered"]
    assert byname["mixed_distinct"]==byname["b_reference"]==byname["shared_source"]
    assert byname["activate"]!=byname["b_reference"]
    rows.append({"tier":tier,"adapter":group[0],"extent":list(map(int,extent.groups())),"rows":observed})
print(json.dumps({"phase":phase,"exit":code,"stdout_sha256":hashlib.sha256(out).hexdigest(),"stderr_sha256":hashlib.sha256(err).hexdigest(),"exit_sha256":hashlib.sha256(exit_raw).hexdigest(),"native_software_only":True,"tiers":rows},sort_keys=True))
