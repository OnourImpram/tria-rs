#!/usr/bin/env python3
"""Exact direct-M test-only lane and actual fresh standalone Studio build."""
import hashlib
import json
import pathlib
import subprocess
import sys

B = "6d7f1c722cfc0820a4e9d3ae88d59a197d1b08ec"
T = "be5ea1bea3672035bb818654218ecd0817ca530b"
SOURCE = "8fd3e213bb5dd48ab51506f6296b9219ba15ed5ec3ffff44fa5ec24d337d445d"
CLOSURE = "48ce15ef790c26755d67c3f69cb3606b01bd9a888744687eb10e0cec1a2217cc"
h = lambda b: hashlib.sha256(b).hexdigest()
m = lambda b: {"bytes":len(b),"sha256":h(b)}
root,html,binding = (pathlib.Path(x).resolve() for x in sys.argv[1:])
git = lambda *a: subprocess.check_output(["git","-C",str(root),*a])
commit,tree,parent = git("rev-parse","HEAD","HEAD^{tree}","HEAD^").decode().splitlines()
assert tree == T and parent == B and not git("status","--porcelain","--untracked-files=no")
assert h((root/"apps/studio/index.html").read_bytes()) == SOURCE
sys.path.insert(0,str(root/"scripts"))
from artifact_inputs import input_snapshot,verify_binding
from package import STUDIO,validate_studio
names=set(git("ls-files","-z").decode().rstrip("\0").split("\0"))
current=input_snapshot(root,names,"studio")
assert len(current["files"])==361 and current["sha256"]==CLOSURE
assert all(h((root/n).read_bytes())==v and (root/n).read_bytes()==git("show","HEAD:"+n) for n,v in current["files"].items())
data=binding.read_bytes()
record=json.loads(data)
assert record["mode"]=="fresh_build" and record["inputs"]==current
verify_binding(root,names,"studio",record,{STUDIO:html})
assert record["embedded_wasm_sha256"]==validate_studio(html)
print(json.dumps({"scope":"actual fresh ordinary standalone Studio compile on exact accepted product template; browser still separate",
 "commit":commit,"tree":tree,"parent":parent,"templateSha256":SOURCE,"compilerInputs":361,"compilerInputSha256":CLOSURE,
 "studio":m(html.read_bytes()),"binding":m(data),"embeddedWasmSha256":record["embedded_wasm_sha256"],"reusedAcceptedMain":False},sort_keys=True,indent=2))
