#!/usr/bin/env python3
"""Narrow exact V1 strict source projection; prior GPU success is not a new current process."""
import hashlib,sys
from pathlib import Path
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"scripts/r98-fresh-host"))
from proof import check_carry
P=ROOT/"scripts/r98-fresh-host/strict.py";original=P.read_bytes()
assert len(original)==17268 and hashlib.sha256(original).hexdigest()=="f5a87258cc0dc5636e00ebd947278d51896e082567ddb3e3ccb6cf972835675c"
pairs=((b'"notices","gpu-clippy","standalone-fmt","standalone-clippy"',b'"notices","standalone-fmt","standalone-clippy"'),(b'newGpuStrictRun=True,newStandaloneStrictRun=True',b'newGpuStrictRun=False,priorActualGpuStrictCarry=True,newStandaloneStrictRun=True'))
projected=original
for a,b in pairs:
    assert projected.count(a)==1
    projected=projected.replace(a,b,1)
inverse=projected
for a,b in reversed(pairs):
    assert inverse.count(b)==1
    inverse=inverse.replace(b,a,1)
assert inverse==original
# This proof is checked before the current strict post; no current GPU files
# are created and no current GPU process exit is claimed.
if sys.argv[1]=="post":
    carry=check_carry()
    assert carry["allExact"] and carry["priorActualGpuStrictCarry"] is True and carry["newGpuStrictRun"] is False
n={"__name__":"r98_strict_v3_projected","__file__":str(P)}
exec(compile(projected,str(P),"exec"),n)
assert n["HERE"]==ROOT/"scripts/r98-fresh-host"
assert Path(sys.modules["prior_parser"].__file__).resolve()==ROOT/"scripts/r98-fresh-host/prior_parser.py"
import scene_join
assert Path(scene_join.__file__).resolve()==ROOT/"scripts/r98-fresh-host/scene_join.py"
n["main"]()
