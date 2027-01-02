#!/usr/bin/env python3
"""Same-job current Pages build, exact frozen R113 timeline-gizmo evidence inputs."""
import hashlib,json,os,pathlib,subprocess,sys
PINS = {"scripts/r113-studio-timeline-gizmo/verify-current.py":"c1047d4e51fec85c8871b8667acbe2bdd892d9547773a1b61e30a7af9435c973","scripts/r113-studio-timeline-gizmo/old-pair-pin.json":"d5437db9d3702623f1c5b5c42bc53a2cb4a780ca95b2f674462bb71ec64ff2f4","scripts/r113-studio-timeline-gizmo/verify-pair.py":"e398c5e7d69731d00efb49a612c62c1fcb2c9713e38b1744f600bb89f86f6041","scripts/r113-studio-timeline-gizmo.test.cjs":"49575014ab0cac497c3840103a7c7033d04654769a739bcbe8da5dc59d903ad6","scripts/r113-studio-timeline-gizmo/browser.cjs":"a9b1c4dc74a852ba572e282f6cf61ec123604608f0feeda02cc9852a4e2c4e8d","scripts/r113-studio-timeline-gizmo/verify.py":"586fabae125e9b1a67ebeb5178e4f17b556e8cfe876e06299430c90fc89771a9","scripts/r113-studio-timeline-gizmo/template-current.py":"cc06f90b591da8674be57adfbc0479d6551e087641426f6237e3ba150071ec31"}
TEMPLATE = "a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246"
H=lambda b: hashlib.sha256(b).hexdigest()
M=lambda b: {"bytes":len(b),"sha256":H(b)}
root,pages,binding,prepare=(pathlib.Path(x).resolve() for x in sys.argv[1:])
git=lambda *a: subprocess.check_output(["git","-C",str(root),*a])
commit,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
assert commit==os.environ["GITHUB_SHA"] and os.environ["GITHUB_JOB"]=="build"
assert not git("status","--porcelain","--untracked-files=no")
folder=pathlib.Path(__file__).resolve().parent
assert folder==root/"scripts/r113-studio-timeline-gizmo"
pins={}
for n in (*PINS,"scripts/r113-studio-timeline-gizmo/prepare-ordinary.py","scripts/r113-studio-timeline-gizmo/run-ordinary.sh","apps/studio/index.html"):
    f=root/n
    assert f.is_file() and f.resolve()==f and not f.is_symlink()
    b=f.read_bytes();assert b==git("show","HEAD:"+n),n
    if n in PINS: assert H(b)==PINS[n],n
    if n=="apps/studio/index.html": assert H(b)==TEMPLATE
    if n=="apps/studio/index.html":
        import runpy
        previous=runpy.run_path(str(folder/'template-current.py'))['previous_template']
        assert H(previous(b))=="c71d3af966a397e856081234b7c3c72243bc34149bfc8135232e6d7143d41cda"
    pins[n]=M(b)
record=json.loads(prepare.read_bytes())
assert record["schema"]=="tria-r109-studio-metallic-ordinary-v1"
runner={"run":int(os.environ["GITHUB_RUN_ID"]),"attempt":int(os.environ["GITHUB_RUN_ATTEMPT"]),"job":"build"}
assert record["source"]=={"commit":commit,"tree":tree} and record["runner"]==record["compileOrigin"]==runner
assert runner["run"]>0 and runner["attempt"]>0 and record["reusedCurrentPagesBuild"] is True
assert record["binding"]==M(binding.read_bytes()) and record["studio"]==M((pages/"studio/index.html").read_bytes())
assert len(record["pagesFiles"])==37 and record["pagesFiles"]["studio/index.html"]==record["studio"]
print(json.dumps({"schema":"tria-r113-studio-timeline-ordinary-v1","source":record["source"],"runner":runner,"compileOrigin":runner,"prepare":M(prepare.read_bytes()),"binding":record["binding"],"studio":record["studio"],"inputCount":record["inputCount"],"inputSHA256":record["inputSHA256"],"embeddedWasmSHA256":record["embeddedWasmSHA256"],"sourcePins":pins,"reusedCurrentPagesBuild":True},sort_keys=True,indent=2))
