#!/usr/bin/env python3
"""Verify same-job current Pages lineage and exact frozen R114 witnesses."""
import hashlib,json,os,pathlib,subprocess,sys
PINS={"scripts/r114-studio-shader-graph-pointer.test.cjs":"3acfcdbdb0056f46c45b6decf1617f8acd09e149bc8139727c7a7d52ac110113","scripts/r114-studio-shader-graph-pointer/browser.cjs":"46fff846555b0e12f293e47554543df6348514457f6c24ddeb947324cef9c6e9","scripts/r114-studio-shader-graph-pointer/verify.py":"0560f7d3ccc96b29b51ccc1dcc73122398b23696cadb42414da93236532d56c3","scripts/r114-studio-shader-graph-pointer/verify-pair.py":"f9b2b594ed9e968debba8a77f93eb2f2fa5f7f0eaae5a7d6fe45106f8f03dfc3","scripts/r114-studio-shader-graph-pointer/old-pair-pin.json":"ea39404240bd7441f0fc309352ba157a22f5ea996f60b03aef0d323e88656923"}
TEMPLATE="a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246"
EDITOR="b3ed79fb759c3e3f68b08a3ec5627934453548e0fcff38bdf119e3f76e5f185e"
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:{"bytes":len(b),"sha256":H(b)}
root,pages,binding,prepare=(pathlib.Path(x).resolve() for x in sys.argv[1:])
git=lambda *a:subprocess.check_output(["git","-C",str(root),*a])
commit,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
assert commit==os.environ["GITHUB_SHA"] and os.environ["GITHUB_JOB"]=="build"
assert not git("status","--porcelain","--untracked-files=no")
folder=pathlib.Path(__file__).resolve().parent
assert folder==root/"scripts/r114-studio-shader-graph-pointer"
pins={}
for n in (*PINS,"scripts/r114-studio-shader-graph-pointer/prepare-ordinary.py","scripts/r114-studio-shader-graph-pointer/run-ordinary.sh","apps/studio/index.html","apps/studio/node_editor.js"):
    f=root/n;assert f.is_file() and f.resolve()==f and not f.is_symlink()
    b=f.read_bytes();assert b==git("show","HEAD:"+n),n
    if n in PINS:assert H(b)==PINS[n],n
    if n=="apps/studio/index.html":assert H(b)==TEMPLATE
    if n=="apps/studio/node_editor.js":assert H(b)==EDITOR
    pins[n]=M(b)
record=json.loads(prepare.read_bytes())
assert record["schema"]=="tria-r109-studio-metallic-ordinary-v1"
runner={"run":int(os.environ["GITHUB_RUN_ID"]),"attempt":int(os.environ["GITHUB_RUN_ATTEMPT"]),"job":"build"}
assert record["source"]=={"commit":commit,"tree":tree} and record["runner"]==record["compileOrigin"]==runner
assert runner["run"]>0 and runner["attempt"]>0 and record["reusedCurrentPagesBuild"] is True
assert record["binding"]==M(binding.read_bytes()) and record["studio"]==M((pages/"studio/index.html").read_bytes())
assert len(record["pagesFiles"])==37 and record["pagesFiles"]["studio/index.html"]==record["studio"]
print(json.dumps({"schema":"tria-r114-studio-graph-ordinary-v1","source":record["source"],"runner":runner,"compileOrigin":runner,"prepare":M(prepare.read_bytes()),"binding":record["binding"],"studio":record["studio"],"inputCount":record["inputCount"],"inputSHA256":record["inputSHA256"],"embeddedWasmSHA256":record["embeddedWasmSHA256"],"sourcePins":pins,"reusedCurrentPagesBuild":True},sort_keys=True,indent=2))
