#!/usr/bin/env python3
"""Independent post-only A/B verifier. Reuse pure R44 image/timing decoders;
keep source provenance and actual post target/entry guards separate.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

spec=importlib.util.spec_from_file_location("prior_ab",Path(__file__).with_name("verify-tria-ab.py"))
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
BASE="a64fd6cbff30736834f962eb561f031b357f71bb"
BASELINE_ACCEPTED=True  # exact accepted R44 main
W,H=v.W,v.H
VARIANTS=v.VARIANTS
OUTPUTS={"rgba8unorm","bgra8unorm","rgba8unorm-srgb","bgra8unorm-srgb"}


def draw_guard(raw,variant,n,device):
    assert raw["calls"]==2 and raw["counts"]==[1] and raw["unknown"]==0 and len(raw["draws"])==2
    assert device["format"] in OUTPUTS
    a,b=raw["draws"];scene_format=a["colorTargets"][0]
    assert scene_format in {"rgba16float","rgba8unorm"}
    common={"first":0,"firstInstance":0,"topology":"triangle-list","samples":1,"deviceId":device["deviceId"]}
    post="fs_main" if variant=="baseline" else "fs_post_linear_plain" if device["format"].endswith("-srgb") else "fs_post_linear_plain_encode"
    ea={"method":"drawIndexed","count":36,"instances":n,"baseVertex":0,**common,"vertexEntry":"vs_main","fragmentEntry":"fs_unlit_opaque_untextured","colorTargets":[scene_format]}
    eb={"method":"draw","count":3,"instances":1,**common,"vertexEntry":"vs_fullscreen","fragmentEntry":post,"colorTargets":[device["format"]]}
    assert a["pipelineLabel"] in (None,"Tria untextured opaque unlit cull")
    assert b["pipelineLabel"] in (None,"Tria Post -> target" if variant=="baseline" else "Tria Post plain linear -> target")
    assert {k:x for k,x in a.items() if k!="pipelineLabel"}==ea and {k:x for k,x in b.items() if k!="pipelineLabel"}==eb
    return {"sceneEntry":"fs_unlit_opaque_untextured","postEntry":post,"sceneFormat":scene_format,"outputFormat":device["format"],
            "sceneTriangles":n*12,"outputTriangles":1,"sceneDrawCalls":1,"outputDrawCalls":1}


def source_verify(variant,roots,receipt,candidate):
    root=roots[variant];revision=BASE if variant=="baseline" else candidate
    def git(*args):return subprocess.check_output(["git",*args],cwd=root,text=True).strip()
    assert git("rev-parse","HEAD")==receipt["revision"]==revision and git("rev-parse","HEAD^{tree}")==receipt["tree"]
    assert not git("status","--porcelain","--untracked-files=no")
    pkg="packages/tria-web"
    paths=set(git("ls-files",pkg+"/src",pkg+"/tsconfig.json",pkg+"/package.json",pkg+"/wasm",pkg+"/examples").splitlines())
    assert paths==set(receipt["sourceFiles"])
    for path,row in receipt["sourceFiles"].items():
        f=root/path;assert f.is_file() and not f.is_symlink()
        body=f.read_bytes();assert row=={"bytes":len(body),"sha256":v.digest(body)}
    binding_raw=(root/pkg/"wasm/BUILD_BINDING.json").read_bytes();binding=json.loads(binding_raw)
    assert binding["mode"]=="fresh_build"
    assert receipt["binding"]=={"sha256":v.digest(binding_raw),"inputCount":len(binding["inputs"]["files"]),"outputCount":len(binding["outputs"]),"outputs":binding["outputs"]}
    for path,expected in {**binding["inputs"]["files"],**binding["outputs"]}.items():assert v.digest((root/path).read_bytes())==expected
    for path,row in receipt["served"].items():
        assert path.startswith("/"+pkg+"/")
        key=path[1:]
        if key.startswith(pkg+"/dist/"):assert row==receipt["emitted"][key[len(pkg)+1:]]
        else:assert row==receipt["sourceFiles"][key]


def main(argv):
    assert BASELINE_ACCEPTED, "post-only A/B draft: accepted R44 baseline pin required"
    directory,base,target,candidate,output=map(Path,argv);candidate=str(candidate)
    raw=(directory/"tria-post-ab.json").read_bytes();report=json.loads(raw)
    assert report["schema"]==1 and report["experiment"]=="plain-post-r45" and report["status"]=="VERIFIED"
    assert report["viewport"]=={"width":W,"height":H,"samples":1,"devicePixelRatio":1}
    assert report["config"]=={"sides":[16,32],"warmBlocks":2,"warmPasses":1,"blocks":2,"passes":3}
    profile=report["browser"]
    assert profile["requestedProfile"]=="software-vulkan-headful" and profile["mode"]=="headful-x11" and profile["browserVersion"]
    assert report["tools"]=={"typescript":"6.0.2","playwright":"1.62.1"}
    roots={"baseline":base,"candidate":target}
    for variant in VARIANTS:source_verify(variant,roots,report["variants"][variant],candidate)
    assert set(report["harness"])=={"scripts/benchmark-tria-post-ab.mjs","scripts/tria-post-ab-gate.mjs","scripts/tria-ab-gate.mjs","scripts/same-scene-browser.mjs","scripts/same-scene-gate.mjs","scripts/same-scene-observers.mjs","scripts/browser-launch.cjs"}
    for path,h in report["harness"].items():assert v.digest((target/path).read_bytes())==h
    for filename in ("same-scene.html","same-scene.mjs","same-scene-page.mjs"):
        key="packages/tria-web/examples/"+filename
        assert report["variants"]["baseline"]["sourceFiles"][key]==report["variants"]["candidate"]["sourceFiles"][key]
    seen={"tria-post-ab.json"}
    def read(e):
        name=e["file"];assert Path(name).name==name and name not in seen
        seen.add(name);p=directory/name;assert p.is_file() and not p.is_symlink()
        body=p.read_bytes();assert len(body)==e["bytes"] and v.digest(body)==e["sha256"];return body
    results=[]
    assert [w["side"] for w in report["workloads"]]==[16,32]
    for item in report["workloads"]:
        side=item["side"];n=side*side
        assert item["instances"]==n and item["triangles"]==12*n and item["status"]=="VERIFIED" and item["fixtureSha256"]==v.FIXTURE_SHA[side]
        refs={};cpu={};scenes={};images={};formats={};entries={}
        for variant in VARIANTS:
            route=item[variant];c=route["cpu"];cpu[variant]=read(c["rgba"])
            assert v.png_rgba(read(c["png"]))==cpu[variant]
            scenes[variant]=read(c["scene"])
            assert c["telemetry"]["nodes"]==c["telemetry"]["draws"]==n and c["telemetry"]["triangles"]==12*n
            fg,counts=v.inspect(cpu[variant],side);assert c["visual"]["foreground"]==fg and c["visual"]["paletteCounts"]==counts
            assert route["setup"]["backend"]=="webgpu" and route["setup"]["reused"] is False
            served=report["variants"][variant]["served"]
            for row in route["received"]:assert row["status"]==200 and {"bytes":row["bytes"],"sha256":row["sha256"]}==served[row["path"]]
            for name in ("examples/same-scene.html","examples/same-scene.mjs","examples/same-scene-page.mjs","dist/gpu.js","wasm/tria_wasm_gpu.js","wasm/tria_wasm_gpu_bg.wasm"):
                assert "/packages/tria-web/"+name in {r["path"] for r in route["received"]}
            refs[variant]=route["pre"]["device"]
            for phase in ("pre","post"):
                pic=route[phase];dev=pic["device"];v.verify_device(dev,refs[variant],profile)
                assert pic["stats"]==v.stats(n) and pic["screenshotPhysical"]==[W,H]
                draw=draw_guard(pic["sampleEvidence"],variant,n,dev);assert draw==pic["nativeDrawAccounting"]
                formats[(variant,phase)]=(draw["sceneFormat"],draw["outputFormat"])
                entries[(variant,phase)]=(draw["sceneEntry"],draw["postEntry"])
                body=read(pic["rgba"]);assert v.png_rgba(read(pic["png"]))==body
                fg,counts=v.inspect(body,side);assert pic["visual"]["foreground"]==fg and pic["visual"]["paletteCounts"]==counts
                v.same(v.pair(cpu[variant],body),pic["pairedCpu"]);images[(variant,phase)]=body
        assert len(set(formats.values()))==1
        assert entries[("baseline","pre")]==entries[("baseline","post")] and entries[("candidate","pre")]==entries[("candidate","post")]
        assert cpu["baseline"]==cpu["candidate"] and scenes["baseline"]==scenes["candidate"]
        assert all(body==images[("baseline","pre")] for body in images.values())
        for k in ("adapter","format","features"):assert refs["baseline"][k]==refs["candidate"][k]
        for variant in VARIANTS:v.timing_row(item["first"][variant],1,refs[variant],profile,n)
        v.schedule(item["warm"],1,refs,profile,n);v.schedule(item["measured"],3,refs,profile,n)
        summary=v.summarize(item["measured"])
        summary["blocks"]=[{"block":b,**v.summarize(item["measured"][b*4:b*4+4])} for b in range(2)]
        v.same(summary,item["summary"])
        results.append({"side":side,"rgbaSha256":v.digest(images[("baseline","pre")]),"cpuSha256":v.digest(cpu["baseline"]),
                        "nativeTargets":list(formats[("baseline","pre")]),"sceneEntry":entries[("baseline","pre")][0],
                        "baselinePostEntry":entries[("baseline","pre")][1],"candidatePostEntry":entries[("candidate","pre")][1],"summary":summary})
    assert seen=={p.name for p in directory.iterdir()} and len(seen)==29
    output.write_text(json.dumps({"verified":True,"experiment":"plain-post-r45","reportSha256":v.digest(raw),
      "images":12,"rgba":12,"scenes":4,"workloads":results},indent=2)+"\n")
    print("Independent exact post-only A/B targets, images, timings and source provenance verified.")


if __name__=="__main__":
    if len(sys.argv)!=6:raise SystemExit("verify-tria-post-ab.py RESULT_DIR BASELINE_ROOT CANDIDATE_ROOT CANDIDATE_SHA RECEIPT")
    main(sys.argv[1:])
