#!/usr/bin/env python3
"""Exact local official r188 source-only reference (not a renderer benchmark)."""
import hashlib,json,sys,tarfile
from pathlib import Path
archive=Path(sys.argv[1]);pins=json.loads(Path(sys.argv[2]).read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
raw=archive.read_bytes()
assert len(raw)==pins["bytes"] and sha(raw)==pins["sha256"]
with tarfile.open(archive,mode="r:gz") as t:
    meta=json.loads(t.extractfile("package/package.json").read());assert meta["name"]=="three" and meta["version"]=="0.188.0"
    for n,row in pins["members"].items():
        member=t.getmember(n);assert member.isfile()
        b=t.extractfile(member).read();assert len(b)==row["bytes"] and sha(b)==row["sha256"]
        lines=b.decode().splitlines();print(n,len(b),sha(b))
        for lo,hi in row["lineRanges"]:
            assert 1<=lo<=hi<=len(lines)
            for i in range(lo-1,hi):print(f"{i+1:04d}: {lines[i]}")
print("R86_OFFICIAL_R188_SOURCE_ONLY_EXACT; channel and factor semantics, not full BRDF or timing")
