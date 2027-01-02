#!/usr/bin/env python3
"""Pure R112 actual evidence verification, no runtime or provider invocation."""
import hashlib
import json
import re
import sys
from pathlib import Path

phase, path = sys.argv[1:]
assert phase in ("old", "new")
root = Path(path)
out, err, exit_raw = ((root / n).read_bytes() for n in ("stdout", "stderr", "exit"))
code = int(exit_raw)
assert code == (101 if phase == "old" else 0)
stdout, stderr = out.decode(), err.decode()
test = "r112_nonpositive_particle_size_must_not_render"
sentinel = "R112_NONPOSITIVE_PARTICLE_SIZE_MUST_NOT_RENDER"
assert re.findall(r"(?m)^running (\d+) tests?$", stdout) == ["1"]
assert len(re.findall(fr"(?m)^test {test} \.\.\. ", stdout)) == 1
assert len(re.findall(r"test result:", stdout)) == 1
assert "error:" not in stdout
if phase == "old":
    assert "test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out" in stdout
    assert len(re.findall(r"(?m)^thread '.*' .*panicked at ", stderr)) == 1
    assert re.search(fr"(?m)^thread '{test}' (?:\(\d+\) )?panicked at ", stderr)
    assert stderr.count(sentinel) == 1
    assert f"test {test} ... FAILED" in stdout or re.search(r"(?m)^FAILED$", stdout)
else:
    assert "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out" in stdout
    assert sentinel not in stderr and "panicked at" not in stderr and "error:" not in stderr
    assert f"test {test} ... ok" in stdout or re.search(r"(?m)^ok$", stdout)
markers = []
for line in stdout.splitlines():
    if line.startswith(f"test {test} ... "):
        line = line[len(f"test {test} ... "):]
    if line.startswith("R112_PARTICLE_SIZE_"):
        markers.append(line)
    else:
        assert "R112_PARTICLE_SIZE_" not in line
assert len(markers) == 68
black = 0xcbf29ce484222325
for byte in bytes([0,0,0,255])*4096:
    black = ((black ^ byte)*0x100000001b3)&0xffffffffffffffff
black = f"{black:016x}"
tiers = ("WebGpuFull", "WebGl2Downlevel")
modes = ("plain-alpha", "plain-additive", "textured-alpha", "textured-additive")
names = ("blank", "positive-left", "positive-right", "zero", "minus-zero", "negative", "mixed", "recovery")
observations = []
target = []
for ti,tier in enumerate(tiers):
    group = markers[ti*34:(ti+1)*34]
    adapter = group[0]
    assert adapter.startswith(f"R112_PARTICLE_SIZE_ADAPTER tier={tier} AdapterInfo {{")
    assert 'name: "llvmpipe' in adapter and "device_type: Cpu" in adapter and "backend: Vulkan" in adapter
    assert group[-1] == f"R112_PARTICLE_SIZE_DENIAL tier={tier} typed=true recovered=true"
    for mi,mode in enumerate(modes):
        rows={}
        for name,line in zip(names,group[1+mi*8:1+(mi+1)*8],strict=True):
            m=re.fullmatch(fr"R112_PARTICLE_SIZE_ROW tier={tier} mode={mode} name={name} cpu_left=(\d+) cpu_right=(\d+) gpu_left=(\d+) gpu_right=(\d+) pick_left=(true|false) pick_right=(true|false) cpu_fnv=([a-f0-9]{{16}}) gpu_fnv=([a-f0-9]{{16}})",line)
            assert m,line
            cl,cr,gl,gr=map(int,m.groups()[:4])
            assert all(0<=v<=2048 for v in (cl,cr,gl,gr))
            pl,pr=m[5]=="true",m[6]=="true"
            cpu,gpu=m[7],m[8]
            assert (pl,pr)==(name=="positive-left",name in ("positive-right","mixed","recovery"))
            if name in ("blank","zero","minus-zero"):
                assert (cl,cr,gl,gr)==(0,0,0,0) and cpu==gpu==black
            elif name=="positive-left":
                assert cl>0 and gl>0 and cr==gr==0 and cpu!=black and gpu!=black
            elif name in ("positive-right","recovery"):
                assert cl==gl==0 and cr>0 and gr>0 and cpu!=black and gpu!=black
            elif name=="negative":
                assert cl==cr==gr==0 and cpu==black
                if phase=="old":assert gl>0 and gpu!=black
                else:assert gl==0 and gpu==black
            else:
                assert cl==0 and cr>0 and gr>0
                if phase=="old":assert gl>0
                else:assert gl==0
            rows[name]=(cl,cr,gl,gr,pl,pr,cpu,gpu)
        assert rows["positive-right"]==rows["recovery"]
        mix=rows["mixed"];pos=rows["positive-right"];neg=rows["negative"]
        assert (mix[0],mix[1],mix[3],mix[6])==(pos[0],pos[1],pos[3],pos[6])
        if phase=="new":assert mix==pos
        else:
            assert mix[2]==neg[2] and mix[7]!=pos[7]
            target.append(f"(false, false, {neg[2]}, {mix[2]})")
        observations.append({"tier":tier,"adapter":adapter,"mode":mode,"rows":rows})
if phase=="old":
    assert len(target)==8
    assert "left: ["+", ".join(target)+"]" in stderr
    assert "right: ["+", ".join(["(true, true, 0, 0)"]*8)+"]" in stderr
print(json.dumps({"phase":phase,"exit":code,"stdout_sha256":hashlib.sha256(out).hexdigest(),
    "stderr_sha256":hashlib.sha256(err).hexdigest(),"exit_sha256":hashlib.sha256(exit_raw).hexdigest(),
    "native_software_only":True,"targets":16,"expected_old_visible":16 if phase=="old" else 0,
    "healthy_rows":48,"typed_denials":2,"rows":observations},sort_keys=True))
