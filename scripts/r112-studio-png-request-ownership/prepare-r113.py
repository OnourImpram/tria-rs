#!/usr/bin/env python3
"""Same-job current Pages build, exact frozen R112 PNG evidence inputs."""
import hashlib,json,os,pathlib,subprocess,sys
PINS = {'scripts/r112-studio-png-request-ownership.test.cjs': '03f4300e750c0453449567b62af9f6b786084886da37c7efbcb910b31770333c', 'scripts/r112-studio-png-request-ownership/verify-pair.py': '44682535eeb211654157cace7b4ef420429813eaab9a1e9403b403bf27b5e747', 'scripts/r112-studio-png-request-ownership/browser.cjs': '20d0c29f9169e5d15b71e3a063ba5f421199521ca26d26bdea845978199d6d97', 'scripts/r112-studio-png-request-ownership/verify-browser.py': '69b1ae89589efec4295dbef9166a7dc1537f2bfee66f49c9d6b1f58d9e72910e', 'scripts/r112-studio-png-request-ownership/verify-source.py': '6f7b8519adcb9fa64bcef6e1c29521bb1df92a8d9d169fd6c18e699c9ccfd3b9', 'scripts/r112-studio-png-request-ownership/old-pair-pin.json': '0a1cfdf82f6f7b7c74d0ce26e12c3018df1b557a6dc116d3fb7f39525b762ad1'}
TEMPLATE = "a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246"
PINS.update({'scripts/r112-studio-png-request-ownership/prepare-ordinary.py':'e41f204152254eeb2532ddcdf23efd5817be0d4f418168d0d50f6eb53a93e41c','scripts/r112-studio-png-request-ownership/run-ordinary.sh':'52b05bae173cd2dcefe762e98ee5774a4a8ee208b42c45da2e608943853a2fb5','scripts/r112-studio-png-request-ownership/source-check-r113.cjs':'335f83e7e6e643bdb550923f33a7b134c4611a7039584b3449f97bef8f243462','scripts/r113-studio-timeline-gizmo/template-current.py':'cc06f90b591da8674be57adfbc0479d6551e087641426f6237e3ba150071ec31'})
H=lambda b: hashlib.sha256(b).hexdigest()
M=lambda b: {"bytes":len(b),"sha256":H(b)}
root,pages,binding,prepare=(pathlib.Path(x).resolve() for x in sys.argv[1:])
git=lambda *a: subprocess.check_output(["git","-C",str(root),*a])
commit,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
assert commit==os.environ["GITHUB_SHA"] and os.environ["GITHUB_JOB"]=="build"
assert not git("status","--porcelain","--untracked-files=no")
folder=pathlib.Path(__file__).resolve().parent
assert folder==root/"scripts/r112-studio-png-request-ownership"
pins={}
for n in (*PINS,"scripts/r112-studio-png-request-ownership/prepare-r113.py","scripts/r112-studio-png-request-ownership/run-r113-current.sh","apps/studio/index.html"):
    f=root/n
    assert f.is_file() and f.resolve()==f and not f.is_symlink()
    b=f.read_bytes();assert b==git("show","HEAD:"+n),n
    if n in PINS: assert H(b)==PINS[n],n
    if n=="apps/studio/index.html":
        assert H(b)==TEMPLATE and H((root/'scripts/r113-studio-timeline-gizmo/template-current.py').read_bytes())==PINS['scripts/r113-studio-timeline-gizmo/template-current.py']
        __import__("runpy").run_path(str(root/'scripts/r113-studio-timeline-gizmo/template-current.py'))["previous_template"](b)
    pins[n]=M(b)
record=json.loads(prepare.read_bytes())
assert record["schema"]=="tria-r109-studio-metallic-ordinary-v1"
runner={"run":int(os.environ["GITHUB_RUN_ID"]),"attempt":int(os.environ["GITHUB_RUN_ATTEMPT"]),"job":"build"}
assert record["source"]=={"commit":commit,"tree":tree} and record["runner"]==record["compileOrigin"]==runner
assert runner["run"]>0 and runner["attempt"]>0 and record["reusedCurrentPagesBuild"] is True
assert record["binding"]==M(binding.read_bytes()) and record["studio"]==M((pages/"studio/index.html").read_bytes())
assert len(record["pagesFiles"])==37 and record["pagesFiles"]["studio/index.html"]==record["studio"]
print(json.dumps({"schema":"tria-r112-studio-png-ordinary-r113-v1","source":record["source"],"runner":runner,"compileOrigin":runner,"prepare":M(prepare.read_bytes()),"binding":record["binding"],"studio":record["studio"],"inputCount":record["inputCount"],"inputSHA256":record["inputSHA256"],"embeddedWasmSHA256":record["embeddedWasmSHA256"],"sourcePins":pins,"reusedCurrentPagesBuild":True},sort_keys=True,indent=2))
