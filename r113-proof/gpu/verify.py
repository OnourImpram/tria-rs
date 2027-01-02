#!/usr/bin/env python3
"""Strict pure R113 isolated raw RGBA verifier; no renderer invocation."""
import hashlib
import json
import re
import sys
from pathlib import Path

phase, directory = sys.argv[1:]
assert phase in ("old", "new")
root = Path(directory)
raw = root / "raw"
out, err, exit_raw = ((root / n).read_bytes() for n in ("stdout", "stderr", "exit"))
stdout, stderr = out.decode(), err.decode()
code = int(exit_raw)
assert code == (101 if phase == "old" else 0)
test = "r113_additive_particle_alpha_preserves_destination"
sentinel = "R113_ADDITIVE_PARTICLE_DESTINATION_ALPHA"
assert re.findall(r"(?m)^running (\d+) tests?$", stdout) == ["1"]
assert len(re.findall(fr"(?m)^test {test} \.\.\. ", stdout)) == 1
assert len(re.findall(r"test result:", stdout)) == 1
assert "error:" not in stdout
if phase == "old":
    assert "test result: FAILED. 0 passed; 1 failed; 0 ignored;" in stdout
    assert len(re.findall(r"(?m)^thread '.*' .*panicked at ", stderr)) == 1
    assert re.search(fr"(?m)^thread '{test}' (?:\(\d+\) )?panicked at ", stderr)
    assert stderr.count(sentinel) == 1
    assert re.search(r"(?m)^\s*left:\s*16\s*$", stderr)
    assert re.search(r"(?m)^\s*right:\s*0\s*$", stderr)
else:
    assert "test result: ok. 1 passed; 0 failed; 0 ignored;" in stdout
    assert sentinel not in stderr and "panicked at" not in stderr and "error:" not in stderr
markers = re.findall(r"R113_PARTICLE_ALPHA_(?:ADAPTER|ROW|TERMINAL) [^\r\n]*", stdout)
assert len(markers) == 27
tiers = ("WebGpuFull", "WebGl2Downlevel")
modes = ("plain", "textured")
clears = (("opaque", 255, 255, 255), ("transparent", 0, 128, 191), ("partial", 64, 159, 207))
backends = ("cpu", "gpu")
cases = ("blank", "ordinary", "ordinary2", "additive", "mixed", "zero", "recovery")
sha = lambda b: hashlib.sha256(b).hexdigest()

def fnv(data):
    h = 0xcbf29ce484222325
    for v in data:
        h = ((h ^ v) * 0x100000001b3) & 0xffffffffffffffff
    return f"{h:016x}"

def rgb(b):
    return tuple(b[i:i+3] for i in range(0, len(b), 4))

def alpha(b):
    return b[3::4]

def diff(a, b):
    return sum(x != y for x, y in zip(alpha(a), alpha(b), strict=True))

expected_files = {f"{tier}-{mode}-{label}-{case}-{backend}.rgba" for tier in tiers for mode in modes
                  for label, *_ in clears for case in cases for backend in backends}
assert len(expected_files) == 168
assert {p.name for p in raw.iterdir()} == expected_files
assert all(p.is_file() and not p.is_symlink() for p in raw.iterdir())
inventory = {}
rows = []
it = iter(markers)
bad = 0
for tier in tiers:
    adapter = next(it)
    fmt = re.match(fr"R113_PARTICLE_ALPHA_ADAPTER tier={tier} hdr=(Rgba16Float|Rgba8Unorm) AdapterInfo \{{", adapter)
    assert fmt
    hdr = fmt[1]
    assert 'name: "llvmpipe' in adapter and "device_type: Cpu" in adapter and "backend: Vulkan" in adapter
    for mode in modes:
        opaque = {}
        for label, base, once, twice in clears:
            for backend in backends:
                bank = {}
                for c in cases:
                    n = f"{tier}-{mode}-{label}-{c}-{backend}.rgba"
                    b = (raw / n).read_bytes()
                    assert len(b) == 64*64*4
                    bank[c] = b
                    inventory[n] = sha(b)
                if label == "opaque":
                    opaque[backend] = bank
                else:
                    assert all(rgb(bank[c]) == rgb(opaque[backend][c]) for c in cases)
                blank, ordinary, ordinary2, additive, mixed, zero, recovery = (bank[c] for c in cases)
                assert blank == bytes([0, 0, 0, base]) * 4096 and zero == blank and recovery == ordinary
                positive = 0
                for i in range(4096):
                    x, y = i % 64, i // 64
                    inside = 24 <= x < 40 and 24 <= y < 40
                    p, q, a, m = (b[i*4:i*4+4] for b in (ordinary, ordinary2, additive, mixed))
                    assert p[0] == p[2] == q[2] == a[1] == a[2] == m[2] == 0
                    if not inside:
                        assert p == q == a == m == bytes([0, 0, 0, base])
                    elif p[1] > 0:
                        positive += 1
                        assert a[0] > 0 and m[0] > 0 and m[1] > 0
                    if mode == "textured":
                        tolerance = int(backend == "gpu" and hdr == "Rgba8Unorm")
                        assert abs(p[3] - (once if inside else base)) <= tolerance
                        assert abs(q[3] - (twice if inside else base)) <= tolerance
                assert positive > 0 and (mode != "textured" or positive == 256)
                if label != "opaque":
                    center = (32*64+32)*4+3
                    assert ordinary2[center] > ordinary[center] > base
                else:
                    assert all(alpha(b) == bytes([255])*4096 for b in bank.values())
                d1, d2 = diff(additive, blank), diff(mixed, ordinary)
                target = backend == "gpu" and label != "opaque"
                if target and phase == "old":
                    assert d1 > 0 and d2 > 0
                    # Same-backend independent ordinary references apply the
                    # exact prior source-over alpha equation, not a tolerance.
                    assert alpha(additive) == alpha(ordinary)
                    assert alpha(mixed) == alpha(ordinary2)
                    bad += 2
                else:
                    assert d1 == d2 == 0
                row = next(it)
                expected = (f"R113_PARTICLE_ALPHA_ROW tier={tier} mode={mode} clear={label} backend={backend} "
                            f"additive_diff={d1} mixed_diff={d2} positive={positive} hashes="
                            + ",".join(fnv(bank[c]) for c in cases))
                assert row == expected
                rows.append({"tier":tier, "mode":mode, "clear":label, "backend":backend, "hdr":hdr, "additiveDiff":d1,
                             "mixedDiff":d2, "positive":positive, "fnv":[fnv(bank[c]) for c in cases]})
assert next(it) == f"R113_PARTICLE_ALPHA_TERMINAL targets=16 bad={bad}"
assert list(it) == []
assert bad == (16 if phase == "old" else 0)
assert len(rows) == 24 and len(inventory) == 168
print(json.dumps({"schema":"tria-r113-particle-additive-alpha-v1","phase":phase,"exit":code,
                  "targets":16,"bad":bad,"rows":rows,"raw":inventory,
                  "stdoutSha256":sha(out),"stderrSha256":sha(err),"exitSha256":sha(exit_raw),
                  "nativeSoftwareOnly":True},sort_keys=True))
