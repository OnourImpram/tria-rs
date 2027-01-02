#!/usr/bin/env python3
"""Bind unchanged R111 frozen controls to explicit R112 current template; preserve historical R111."""
import hashlib
import json
import os
import pathlib
import subprocess
import sys

PINS = {"scripts/r111-studio-scene-pointer-ownership/prepare-ordinary.py":"4f50ea2a0ee0c3250c432459136a97dee45067376beacf905eb934bc06be69d4","scripts/r111-studio-scene-pointer-ownership/run-ordinary.sh":"9576dcb6af00e936e2cebba1f7fc19ca82599c66cf8d533a4b15812aee519a12",'scripts/r111-studio-scene-pointer-ownership.test.cjs': 'b7e9ace01fec0c9e690fa2c734dc6053e67169115cbcc2fddfb29bcc849df8bb', 'scripts/r111-studio-scene-pointer-ownership/README.md': '0111443e7818fd28b1714565cf048ea3a06aefb5b619c454b33eb16c0eac64af', 'scripts/r111-studio-scene-pointer-ownership/browser.cjs': 'ed307f17adff7a8bce96e4a2c2fafa790dbb538e1f42ad3f2e74d415560dbab7', 'scripts/r111-studio-scene-pointer-ownership/browser-v2.cjs': '3a77038fe122d0b23d1533c09074d2b00fe3cabfcbb9c128f9004225fed7d175', 'scripts/r111-studio-scene-pointer-ownership/verify-browser.py': '146df63da55a6bd6b345f3d19836d966187311e0cd13b8668a5945bac854c04a', 'scripts/r111-studio-scene-pointer-ownership/verify-source.py': '0ab0f181005133115dbbbbaa72b0fa1eaeb4afbe9b153c45539067cd08de60aa', 'scripts/r111-studio-scene-pointer-ownership/verify-browser-v2.py': 'b621e5d2d0715a09ef687a3dda0a8e0f5c3f558e0a5062ecd256a8970cd05e19'}
PINS.update({'scripts/r111-studio-scene-pointer-ownership/prepare-r112.py':'d3e70b7174ed086d061efdbf161e07980af434dd50814811e3ac7681adf0e0ac','scripts/r111-studio-scene-pointer-ownership/run-r112-current.sh':'7f5ece48f56304a80616b5b5a998ac10a2aa8a80d00aeb4999efc45d521fe387','scripts/r113-studio-timeline-gizmo/template-current.py':'cc06f90b591da8674be57adfbc0479d6551e087641426f6237e3ba150071ec31'})
HISTORICAL_TEMPLATE = "079229b3542a9a4ee5e6cd0d53ef9da58b1d11350220673ed355684f5a544c47"
TEMPLATE = "a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246"
R112_LINE = b"  shot = false; // A pending PNG request belongs to the previous Exhibit.\n"
H=lambda b: hashlib.sha256(b).hexdigest()
M=lambda b: {"bytes":len(b),"sha256":H(b)}
root,pages,binding,prepare=(pathlib.Path(x).resolve() for x in sys.argv[1:])
git=lambda *a: subprocess.check_output(["git","-C",str(root),*a])
commit,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
assert commit==os.environ["GITHUB_SHA"] and os.environ["GITHUB_JOB"]=="build"
assert not git("status","--porcelain","--untracked-files=no")
folder=pathlib.Path(__file__).resolve().parent
assert folder==root/"scripts/r111-studio-scene-pointer-ownership"
pins={}
for n in (*PINS,"scripts/r111-studio-scene-pointer-ownership/prepare-r113.py","scripts/r111-studio-scene-pointer-ownership/run-r113-current.sh","apps/studio/index.html"):
    f=root/n
    assert f.is_file() and f.resolve()==f and not f.is_symlink()
    b=f.read_bytes();assert b==git("show","HEAD:"+n),n
    if n in PINS: assert H(b)==PINS[n],n
    if n=="apps/studio/index.html":
        assert H(b)==TEMPLATE and H((root/'scripts/r113-studio-timeline-gizmo/template-current.py').read_bytes())==PINS['scripts/r113-studio-timeline-gizmo/template-current.py']
        prior=__import__("runpy").run_path(str(root/'scripts/r113-studio-timeline-gizmo/template-current.py'))["previous_template"](b)
        assert prior.count(R112_LINE)==1 and H(prior.replace(R112_LINE,b""))==HISTORICAL_TEMPLATE
    pins[n]=M(b)
record=json.loads(prepare.read_bytes())
assert record["schema"]=="tria-r109-studio-metallic-ordinary-v1"
runner={"run":int(os.environ["GITHUB_RUN_ID"]),"attempt":int(os.environ["GITHUB_RUN_ATTEMPT"]),"job":"build"}
assert record["source"]=={"commit":commit,"tree":tree} and record["runner"]==record["compileOrigin"]==runner
assert runner["run"]>0 and runner["attempt"]>0 and record["reusedCurrentPagesBuild"] is True
assert record["binding"]==M(binding.read_bytes()) and record["studio"]==M((pages/"studio/index.html").read_bytes())
assert len(record["pagesFiles"])==37 and record["pagesFiles"]["studio/index.html"]==record["studio"]
print(json.dumps({"schema":"tria-r111-studio-pointer-ordinary-r113-v1","historicalTemplateSha256":HISTORICAL_TEMPLATE,"currentTemplateSha256":TEMPLATE,"source":record["source"],"runner":runner,"compileOrigin":runner,"prepare":M(prepare.read_bytes()),"binding":record["binding"],"studio":record["studio"],"inputCount":record["inputCount"],"inputSHA256":record["inputSHA256"],"embeddedWasmSHA256":record["embeddedWasmSHA256"],"sourcePins":pins,"reusedCurrentPagesBuild":True},sort_keys=True,indent=2))
